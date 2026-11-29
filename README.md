# Tableau de bord IoT avec Grafana

Acquisition température/humidité (ESP32, Heltec WiFi LoRa 32 V3, DHT) via MQTT,
stockage dans InfluxDB, visualisation avec Grafana.

## Structure
- firmware/ : code des nœuds (simulation Wokwi, Heltec V3, ESP32)
- backend/ : Docker Compose (Mosquitto, Telegraf, InfluxDB, Grafana)
- tools/ : scripts de test (simulateur de nœuds)
- docs/rapport/ : rapport de projet
