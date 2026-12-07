#!/bin/sh
# Initialisation d'InfluxDB : buckets, rétention, tâche de sous-échantillonnage.
# Lancé automatiquement au premier démarrage, relançable à la main (idempotent).
ORG="$DOCKER_INFLUXDB_INIT_ORG"
TOKEN="$DOCKER_INFLUXDB_INIT_ADMIN_TOKEN"

ensure_bucket() {   # $1 = nom, $2 = rétention
  if influx bucket list -o "$ORG" -t "$TOKEN" --hide-headers | grep -qw "$1"; then
    echo "[init] bucket $1 : déjà présent"
  else
    influx bucket create -n "$1" -r "$2" -o "$ORG" -t "$TOKEN" >/dev/null && echo "[init] bucket $1 : créé"
  fi
}

ensure_bucket iot_hourly 8760h   # moyennes horaires, conservées 1 an
ensure_bucket iot_test 24h       # fausses données du simulateur, conservées 1 jour

if influx task list -o "$ORG" -t "$TOKEN" --hide-headers | grep -q downsample_climate_hourly; then
  echo "[init] tâche downsample_climate_hourly : déjà présente"
else
  influx task create -f /init/downsample_hourly.flux -o "$ORG" -t "$TOKEN" >/dev/null \
    && echo "[init] tâche downsample_climate_hourly : créée"
fi
