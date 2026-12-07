# IoT Climat : supervision température / humidité

Un capteur DHT11 branché sur un ESP32 envoie ses mesures en MQTT. Elles sont stockées dans InfluxDB, affichées dans Grafana, et des alertes préviennent par Telegram.

```
ESP32 + DHT11 --WiFi/MQTT--> Mosquitto --> Telegraf --> InfluxDB --> Grafana --> alertes Telegram
 (firmware/esp32)           (mot de passe)               |  iot         (dashboard + règles)
                                                         |  iot_hourly  (moyennes horaires)
                                                         |  iot_test    (fausses données)
```

## Prérequis

- Docker et Docker Compose
- Python 3 (pour le simulateur et le générateur de dashboard)
- PlatformIO (pour flasher la carte)
- Un bot Telegram (créé avec @BotFather) pour les notifications

## Démarrage rapide

```bash
git clone https://github.com/nicetteln/grafana-iot-dashboard.git
cd grafana-iot-dashboard/backend
cp .env.example .env
# éditer .env : remplacer tous les change_me_...
docker compose up -d
sleep 40
cd .. && bash tools/check_stack.sh
```

Grafana : http://localhost:3000 (identifiants GRAFANA_USER / GRAFANA_PASSWORD de `.env`).

Au premier démarrage, InfluxDB crée automatiquement les buckets `iot` (7 jours), `iot_hourly` (1 an) et `iot_test` (1 jour), ainsi que la tâche de sous-échantillonnage horaire (`backend/influxdb/init.sh`). Le dashboard, les règles d'alerte et le point de contact Telegram sont chargés depuis `backend/grafana/provisioning/`.

## Configuration (`backend/.env`)

Le fichier `.env` n'est jamais commité. `.env.example` liste toutes les variables, dont :

| Variable | Rôle |
|---|---|
| `MQTT_USER`, `MQTT_PASSWORD` | Identifiants du broker Mosquitto (aussi utilisés par Telegraf et les cartes) |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Notifications Telegram (Chat ID d'un groupe : nombre négatif) |
| variables InfluxDB et Grafana | organisation, jeton, bucket, compte administrateur |

Après toute modification de `.env` ou d'un fichier de configuration, recréer les conteneurs concernés :

```bash
docker compose up -d --force-recreate mosquitto telegraf grafana
```

Un simple `restart` ne relit pas toujours les fichiers montés ni `.env`.

## Flasher la carte (ESP32 + DHT11)

Câblage : DHT11 VCC → 3V3, DATA → GPIO 4, GND → GND (en 3,3 V uniquement).

Créer `firmware/esp32/include/secrets.h` (ignoré par git) :

```cpp
#define WIFI_SSID  "nom_du_reseau"
#define WIFI_PASS  "mot_de_passe_wifi"
#define MQTT_HOST  "adresse_ip_du_PC"
#define MQTT_PORT  1883
#define MQTT_USER  "même valeur que dans .env"
#define MQTT_PASS  "même valeur que dans .env"
```

Puis, **depuis le dossier du firmware** :

```bash
cd firmware/esp32
pio run -t upload
pio device monitor -b 115200
```

On doit voir `MQTT... OK` puis une ligne JSON toutes les 5 secondes.

Le PC doit accepter les connexions sur le port 1883 :

```bash
sudo firewall-cmd --permanent --add-port=1883/tcp && sudo firewall-cmd --reload
```

## Données MQTT

| Topic | Contenu |
|---|---|
| `site/<nœud>/climate` | `{"node":"esp32-1","temperature":22.5,"humidity":48.0}` toutes les 5 s |
| `site/<nœud>/status` | `online` / `offline` (message retenu, dernière volonté, keepalive 10 s) |
| `test/site/<nœud>/...` | mêmes formats, routés vers le bucket `iot_test` |

## Alertes

Quatre règles, évaluées par nœud toutes les 10 s :

| Règle | Condition |
|---|---|
| Température critique | hors de 16 à 30 °C pendant 1 minute |
| Humidité critique | hors de 30 à 70 % pendant 1 minute |
| Nœud hors ligne | dernier statut = offline |
| Nœud sans données | aucune mesure depuis plus de 30 s (règle de secours) |

Les notifications partent par Telegram (regroupées environ 30 s).

## Simulateur

```bash
python3 -m venv tools/.venv
tools/.venv/bin/pip install -r tools/requirements.txt
set -a; . backend/.env; set +a
tools/.venv/bin/python tools/simulator.py --scenario humid --node esp32-sim-1
```

Scénarios : `normal`, `humid`, `hot`, `offline`. Par défaut les données vont dans `iot_test`. Pour déclencher les vraies alertes, ajouter `--target iot` avec un nom de nœud de simulation. Garder `--speed 1` pour les tester (elles exigent une minute réelle).

## Vérifier l'installation

```bash
bash tools/check_stack.sh
```

Le script contrôle les conteneurs, le broker (connexion anonyme refusée), les buckets, la rétention, la tâche horaire, Grafana, les règles d'alerte et le routage des données de test.

## Dépannage

| Symptôme | Cause et remède |
|---|---|
| `MQTT... echec rc=-2` | La carte n'atteint pas le broker : adresse IP du PC changée dans `secrets.h`, ou port 1883 fermé |
| `MQTT... echec rc=5` | Identifiants refusés : `MQTT_USER` / `MQTT_PASS` différents de `.env`, ou carte non reflashée |
| `Not a PlatformIO project` | `pio` lancé hors de `firmware/esp32` |
| Rien sur le moniteur ou caractères illisibles | Lancer avec `-b 115200` |
| Mesure de test absente de `iot_test` | Recréer Telegraf : `docker compose up -d --force-recreate telegraf` |
| Alerte « sans données » bloquée | Un nœud simulé arrêté ; la règle ne regarde que les 5 dernières minutes |

Avec un partage de connexion de téléphone, l'adresse du PC change d'une session à l'autre : vérifier `hostname -I` et `MQTT_HOST` avant la démo.

## Structure du dépôt

```
backend/     docker-compose.yml, mosquitto/, telegraf/, influxdb/, grafana/provisioning/
firmware/    esp32/ (carte réelle), esp32-sim/ et esp32-sim-2/ (nœuds simulés Wokwi)
tools/       build_dashboard.py, simulator.py, check_stack.sh
docs/        requêtes Flux et documents
```

Le dashboard est généré par `tools/build_dashboard.py` : modifier le script puis le relancer, ne pas éditer `iot-climat.json` à la main.

## Sécurité

- `.env` et `secrets.h` ne sont jamais commités.
- Le broker refuse les connexions anonymes.
- Les données de test ne vont jamais dans le bucket `iot`.