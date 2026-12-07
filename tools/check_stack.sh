#!/usr/bin/env bash
# Vérifie que toute la chaîne fonctionne (conteneurs, MQTT, InfluxDB, Grafana, alertes).
# Usage : bash tools/check_stack.sh        (depuis la racine du dépôt)
cd "$(dirname "$0")/../backend" || exit 1
set -a; . ./.env; set +a

FAIL=0
ok()   { echo "  OK    $1"; }
ko()   { echo "  ÉCHEC $1"; FAIL=1; }
warn() { echo "  ATTENTION $1"; }
check(){ if eval "$2" >/dev/null 2>&1; then ok "$1"; else ko "$1"; fi; }

# influx <sous-commande...> : les options --org/--token viennent après la sous-commande
influx_cli() {
  docker compose exec -T influxdb sh -c \
    "influx $* -o \"\$DOCKER_INFLUXDB_INIT_ORG\" -t \"\$DOCKER_INFLUXDB_INIT_ADMIN_TOKEN\"" 2>&1
}
# flux '<requête>' : la requête passe par une variable d'environnement (pas de problème de guillemets)
flux() {
  docker compose exec -T -e Q="$1" influxdb sh -c \
    'influx query "$Q" --org "$DOCKER_INFLUXDB_INIT_ORG" --token "$DOCKER_INFLUXDB_INIT_ADMIN_TOKEN"' 2>&1
}
G="curl -s -u $GRAFANA_USER:$GRAFANA_PASSWORD http://localhost:3000"

echo "1. Conteneurs"
for s in mosquitto influxdb telegraf grafana; do
  check "$s démarré" "docker compose ps --status running --services | grep -qx $s"
done

echo "2. Broker MQTT"
check "aller-retour publish/subscribe (avec identifiants)" \
  "docker compose exec -T mosquitto sh -c 'mosquitto_sub -u \$MQTT_USER -P \$MQTT_PASSWORD -t selftest/x -C 1 -W 6 & sleep 1; mosquitto_pub -u \$MQTT_USER -P \$MQTT_PASSWORD -t selftest/x -m ping; wait' | grep -q ping"
check "connexion anonyme refusée" \
  "! docker compose exec -T mosquitto mosquitto_pub -t selftest/anon -m x"

echo "3. InfluxDB"
BUCKETS=$(influx_cli bucket list)
for b in iot iot_hourly iot_test; do
  echo "$BUCKETS" | grep -qw "$b" && ok "bucket $b" || ko "bucket $b absent"
done
echo "$BUCKETS" | grep -w iot | grep -q "168h0m0s" && ok "rétention de iot : 7 jours" || ko "rétention de iot différente de 168h"
influx_cli task list | grep -q downsample_climate_hourly \
  && ok "tâche de sous-échantillonnage présente" || ko "tâche downsample_climate_hourly absente"

echo "4. Grafana"
check "service en bonne santé" "curl -s http://localhost:3000/api/health | grep -q ok"
check "source de données InfluxDB joignable" "$G/api/datasources/uid/influxdb-iot/health | grep -qi 'OK'"
check "dashboard IoT Climat chargé" "$G/api/dashboards/uid/ag5r3592aou0wf | grep -q 'IoT Climat'"
RULES=$($G/api/v1/provisioning/alert-rules)
for r in "Température critique" "Humidité critique" "Nœud hors ligne" "Nœud sans données"; do
  echo "$RULES" | grep -q "$r" && ok "règle d'alerte : $r" || ko "règle d'alerte absente : $r"
done
CP=$($G/api/v1/provisioning/contact-points | grep -o '"name":"[^"]*"' | sort -u | tr '\n' ' ')
echo "   points de contact : $CP"
echo "$CP" | grep -qi "telegram\|alert\"" || warn "aucun point de contact Telegram trouvé (voir Alerting > Contact points)"

echo "5. Chaîne complète avec un nœud de test (fausse donnée, bucket iot_test)"
docker compose exec -T mosquitto sh -c 'mosquitto_pub -u "$MQTT_USER" -P "$MQTT_PASSWORD" -t test/site/check-1/climate -m "{\"node\":\"check-1\",\"temperature\":22.5,\"humidity\":48.0}"'
sleep 14
flux 'from(bucket:"iot_test") |> range(start:-3m) |> filter(fn:(r)=> r.node == "check-1") |> last()' | grep -q check-1 \
  && ok "mesure de test arrivée dans iot_test" || ko "mesure de test absente de iot_test (Telegraf ?)"
flux 'from(bucket:"iot") |> range(start:-3m) |> filter(fn:(r)=> r.node == "check-1")' | grep -q check-1 \
  && ko "la mesure de test a fuité dans iot" || ok "rien de test dans iot"

echo "6. Nœud réel (information)"
flux 'from(bucket:"iot") |> range(start:-2m) |> filter(fn:(r)=> r.node == "esp32-1" and r._field == "temperature") |> last()' | grep -q esp32-1 \
  && ok "esp32-1 envoie des mesures" || warn "esp32-1 ne publie pas (carte débranchée ?)"

echo
[ $FAIL -eq 0 ] && echo "Tout est bon." || echo "Certaines vérifications ont échoué."
exit $FAIL
