#!/usr/bin/env python3
"""Génère le dashboard Grafana « IoT Climat » (provisioning).

Usage : python3 tools/build_dashboard.py
Écrit : backend/grafana/provisioning/dashboards/iot-climat.json
Seuils : contrat d'interface, section 8. Point de rosée : section 9 (Magnus).
"""
import json
from pathlib import Path

OUT = (Path(__file__).resolve().parents[1]
       / "backend/grafana/provisioning/dashboards/iot-climat.json")
DS = {"type": "influxdb", "uid": "influxdb-iot"}
NODE = "|> filter(fn: (r) => contains(value: r.node, set: ${node:json}))"
CLIMATE = '|> filter(fn: (r) => r._measurement == "climate")'
RANGE = "|> range(start: v.timeRangeStart, stop: v.timeRangeStop)"
AGG = "|> aggregateWindow(every: v.windowPeriod, fn: mean, createEmpty: false)"

# Seuils du contrat : (valeur de départ, couleur)
T_STEPS = [(None, "red"), (16, "orange"), (20, "green"), (26, "orange"), (30, "red")]
H_STEPS = [(None, "red"), (30, "orange"), (40, "green"), (60, "orange"), (70, "red")]
DEW_STEPS = [(None, "blue"), (10, "green"), (16, "orange"), (20, "red")]
SEEN_STEPS = [(None, "green"), (30, "red")]

DEW_MAP = """
  |> map(fn: (r) => {
      rh = if r.humidity < 1.0 then 1.0 else if r.humidity > 100.0 then 100.0 else r.humidity
      g = math.log(x: rh / 100.0) + a * r.temperature / (b + r.temperature)
      return {_time: r._time, node: r.node, _value: b * g / (a - g)}
  })"""
DEW_HEAD = 'import "math"\na = 17.62\nb = 243.12\n'
PIVOT = ('|> keep(columns: ["_time", "_field", "_value", "node"])\n'
         '  |> pivot(rowKey: ["_time", "node"], columnKey: ["_field"], valueColumn: "_value")')

_id = 0


def steps(lst):
    return [{"color": c, "value": v} for v, c in lst]


def base(kind, title, x, y, w, h, query, defaults, options, extra=None):
    global _id
    _id += 1
    p = {
        "id": _id, "type": kind, "title": title, "datasource": DS,
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "targets": [{"refId": "A", "datasource": DS, "query": query}],
        "fieldConfig": {"defaults": defaults, "overrides": []},
        "options": options,
    }
    if extra:
        p.update(extra)
    return p


def defaults(unit, st, mn=None, mx=None, mappings=None, dec=1):
    d = {"unit": unit, "decimals": dec, "color": {"mode": "thresholds"},
         "thresholds": {"mode": "absolute", "steps": steps(st)},
         "displayName": "${__field.labels.node}", "mappings": mappings or []}
    if mn is not None:
        d["min"] = mn
    if mx is not None:
        d["max"] = mx
    return d


def reduce(calcs=("lastNotNull",), fields=""):
    return {"values": False, "calcs": list(calcs), "fields": fields}


def last_query(field):
    return f"""from(bucket: "iot")
  |> range(start: -1h)
  {CLIMATE}
  |> filter(fn: (r) => r._field == "{field}")
  {NODE}
  |> last()
  |> keep(columns: ["_time", "_value", "node"])"""


def series_query(field):
    return f"""from(bucket: "iot")
  {RANGE}
  {CLIMATE}
  |> filter(fn: (r) => r._field == "{field}")
  {NODE}
  {AGG}
  |> keep(columns: ["_time", "_value", "node"])"""


def raw_query(field):
    return f"""from(bucket: "iot")
  {RANGE}
  {CLIMATE}
  |> filter(fn: (r) => r._field == "{field}")
  {NODE}
  |> keep(columns: ["_time", "_value", "node"])"""


def gauge(title, x, y, w, h, field, unit, st, mn, mx):
    return base("gauge", title, x, y, w, h, last_query(field),
                defaults(unit, st, mn, mx),
                {"reduceOptions": reduce(), "showThresholdMarkers": True,
                 "showThresholdLabels": False, "orientation": "auto"})


def timeseries(title, x, y, w, h, query, unit, st, mn=None, mx=None, extra=None, name="${__field.labels.node}", points="never"):
    d = defaults(unit, st, mn, mx)
    d["color"] = {"mode": "palette-classic"}
    d["displayName"] = name
    d["custom"] = {"lineWidth": 2, "fillOpacity": 10, "showPoints": points,
                   "spanNulls": 120000, "thresholdsStyle": {"mode": "dashed"}}
    return base("timeseries", title, x, y, w, h, query, d,
                {"legend": {"displayMode": "list", "placement": "bottom"},
                 "tooltip": {"mode": "multi", "sort": "none"}}, extra)


def build():
    panels = []

    # --- Ligne 1 : valeurs actuelles -------------------------------------
    panels.append(gauge("Température actuelle", 0, 0, 6, 6, "temperature", "celsius", T_STEPS, 0, 50))
    panels.append(gauge("Humidité actuelle", 6, 0, 6, 6, "humidity", "humidity", H_STEPS, 0, 100))

    dew_now = (DEW_HEAD + f"""
from(bucket: "iot")
  |> range(start: -1h)
  {CLIMATE}
  |> filter(fn: (r) => r._field == "temperature" or r._field == "humidity")
  {NODE}
  |> last()
  {PIVOT}""" + DEW_MAP)
    panels.append(base("stat", "Point de rosée", 12, 0, 4, 6, dew_now,
                       defaults("celsius", DEW_STEPS),
                       {"reduceOptions": reduce(), "colorMode": "value",
                        "graphMode": "none", "textMode": "value_and_name"}))

    comfort = f"""from(bucket: "iot")
  |> range(start: -1h)
  {CLIMATE}
  |> filter(fn: (r) => r._field == "temperature" or r._field == "humidity")
  {NODE}
  |> last()
  {PIVOT}
  |> map(fn: (r) => {{
      code = if r.temperature < 16.0 or r.temperature > 30.0 or r.humidity < 30.0 or r.humidity > 70.0 then 2.0
             else if r.temperature >= 20.0 and r.temperature <= 26.0 and r.humidity >= 40.0 and r.humidity <= 60.0 then 0.0
             else 1.0
      return {{_time: r._time, node: r.node, _value: code}}
  }})"""
    cmap = [{"type": "value", "options": {
        "0": {"text": "Confortable", "color": "green", "index": 0},
        "1": {"text": "Attention", "color": "orange", "index": 1},
        "2": {"text": "Critique", "color": "red", "index": 2}}}]
    panels.append(base("stat", "Confort", 16, 0, 4, 6, comfort,
                       defaults(None, [(None, "green")], mappings=cmap, dec=0),
                       {"reduceOptions": reduce(), "colorMode": "background",
                        "graphMode": "none", "textMode": "value_and_name"}))

    status = """from(bucket: "iot")
  |> range(start: -7d)
  |> filter(fn: (r) => r._measurement == "node_status" and r._field == "status")
  |> filter(fn: (r) => contains(value: r.node, set: ${node:json}))
  |> last()
  |> map(fn: (r) => ({node: r.node, _time: r._time, _value: if r._value == "online" then 1.0 else 0.0}))"""
    smap = [{"type": "value", "options": {
        "1": {"text": "EN LIGNE", "color": "green", "index": 0},
        "0": {"text": "HORS LIGNE", "color": "red", "index": 1}}}]
    panels.append(base("stat", "Statut des nœuds", 20, 0, 4, 6, status,
                       defaults(None, [(None, "red"), (1, "green")], mappings=smap, dec=0),
                       {"reduceOptions": reduce(), "colorMode": "background",
                        "graphMode": "none", "textMode": "value_and_name"}))

    # --- Ligne 2 : courbes -------------------------------------------------
    panels.append(timeseries("Température", 0, 6, 12, 8, series_query("temperature"),
                             "celsius", T_STEPS, 0, 50))
    panels.append(timeseries("Humidité", 12, 6, 12, 8, series_query("humidity"),
                             "humidity", H_STEPS, 0, 100))

    # --- Ligne 3 : rosée, stats, dernière réception ----------------------
    dew_series = (DEW_HEAD + f"""
from(bucket: "iot")
  {RANGE}
  {CLIMATE}
  |> filter(fn: (r) => r._field == "temperature" or r._field == "humidity")
  {NODE}
  {AGG}
  {PIVOT}""" + DEW_MAP)
    panels.append(timeseries("Point de rosée", 0, 14, 12, 8, dew_series, "celsius", DEW_STEPS))

    for i, (field, unit, st, title) in enumerate([
            ("temperature", "celsius", T_STEPS, "Température : min / moyenne / max"),
            ("humidity", "humidity", H_STEPS, "Humidité : min / moyenne / max")]):
        panels.append(base("stat", title, 12 + 6 * i, 14, 6, 4, raw_query(field),
                           defaults(unit, st),
                           {"reduceOptions": reduce(("min", "mean", "max")),
                            "colorMode": "value", "graphMode": "none",
                            "textMode": "value_and_name"}))

    seen = f"""from(bucket: "iot")
  |> range(start: -1d)
  {CLIMATE}
  |> filter(fn: (r) => r._field == "temperature")
  {NODE}
  |> last()
  |> map(fn: (r) => ({{node: r.node, _time: r._time, _value: float(v: int(v: now()) - int(v: r._time)) / 1000000000.0}}))"""
    panels.append(base("stat", "Dernière réception (secondes)", 12, 18, 12, 4, seen,
                       defaults("s", SEEN_STEPS, dec=0),
                       {"reduceOptions": reduce(), "colorMode": "background",
                        "graphMode": "none", "textMode": "value_and_name"}))

    # --- Ligne 4 : moyennes horaires (bucket iot_hourly) ------------------
    hourly = f"""from(bucket: "iot_hourly")
  {RANGE}
  {CLIMATE}
  |> filter(fn: (r) => r._field == "temperature" or r._field == "humidity")
  {NODE}
  |> keep(columns: ["_time", "_value", "_field", "node"])"""
    panels.append(timeseries("Moyennes horaires (bucket iot_hourly)", 0, 22, 24, 8, hourly,
                             None, [(None, "green")],
                             extra={"timeFrom": "7d"},
                             name="${__field.labels._field} ${__field.labels.node}", points="always"))

    return {
        "uid": "ag5r3592aou0wf", "title": "IoT Climat", "tags": ["iot", "climat"],
        "timezone": "browser", "schemaVersion": 40, "version": 1,
        "refresh": "10s", "time": {"from": "now-30m", "to": "now"},
        "editable": True, "graphTooltip": 1, "annotations": {"list": []},
        "templating": {"list": [{
            "name": "node", "label": "Nœud", "type": "query", "datasource": DS,
            "query": 'import "influxdata/influxdb/schema"\nschema.tagValues(bucket: "iot", tag: "node")',
            "refresh": 2, "multi": True, "includeAll": True, "sort": 1,
            "current": {"text": "All", "value": "$__all"}, "options": []}]},
        "panels": panels,
    }


if __name__ == "__main__":
    OUT.write_text(json.dumps(build(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"écrit : {OUT}")