import json, os, sys, urllib.request, base64

UID = "ag5r3592aou0wf"
OLD_DS_UID = "P951FEA4DE68E13C5"
NEW_DS_UID = "influxdb-iot"

user = os.environ["GRAFANA_USER"]
pwd = os.environ["GRAFANA_PASSWORD"]
req = urllib.request.Request("http://localhost:3000/api/dashboards/uid/" + UID)
req.add_header("Authorization", "Basic " + base64.b64encode((user + ":" + pwd).encode()).decode())
dash = json.load(urllib.request.urlopen(req))["dashboard"]
dash["id"] = None
text = json.dumps(dash, indent=2, ensure_ascii=False).replace(OLD_DS_UID, NEW_DS_UID)
sys.stdout.write(text + "\n")
