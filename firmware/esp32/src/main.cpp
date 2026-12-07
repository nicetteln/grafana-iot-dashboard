#include <Arduino.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include <DHT.h>
#include "secrets.h"

#define NODE_ID  "esp32-1"
#define DHT_PIN  4
#define DHT_TYPE DHT11

const unsigned long PERIOD_MS = 5000;

DHT dht(DHT_PIN, DHT_TYPE);
WiFiClient wifiClient;
PubSubClient mqtt(wifiClient);

char topicClimate[48];
char topicStatus[48];
unsigned long lastSend = 0;
unsigned long lastMqttTry = 0;
unsigned long lastWifiTry = 0;

void connectWifi() {
  if (WiFi.status() == WL_CONNECTED || millis() - lastWifiTry < 10000) return;
  lastWifiTry = millis();
  Serial.println("WiFi...");
  WiFi.disconnect();
  WiFi.begin(WIFI_SSID, WIFI_PASS);
}

void connectMqtt() {
  if (mqtt.connected() || millis() - lastMqttTry < 5000) return;
  lastMqttTry = millis();
  char clientId[32];
  snprintf(clientId, sizeof(clientId), "%s-%04x", NODE_ID, (unsigned)(esp_random() & 0xffff));
  Serial.print("MQTT...");
  // Derniere volonte : offline, QoS 1, retenu
  if (mqtt.connect(clientId, MQTT_USER, MQTT_PASS, topicStatus, 1, true, "offline")) {
    mqtt.publish(topicStatus, "online", true);
    Serial.println(" OK");
  } else {
    Serial.printf(" echec rc=%d\n", mqtt.state());
  }
}

void setup() {
  Serial.begin(115200);
  delay(1000);
  dht.begin();

  snprintf(topicClimate, sizeof(topicClimate), "site/%s/climate", NODE_ID);
  snprintf(topicStatus, sizeof(topicStatus), "site/%s/status", NODE_ID);

  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);

  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setKeepAlive(10);   // contrat : 10 s sur les cartes reelles
}

void loop() {
  connectWifi();
  if (WiFi.status() == WL_CONNECTED) connectMqtt();
  mqtt.loop();

  if (millis() - lastSend >= PERIOD_MS) {
    lastSend = millis();
    float t = dht.readTemperature();
    float h = dht.readHumidity();
    if (isnan(t) || isnan(h)) {
      Serial.println("Lecture DHT echouee (rien publie)");
      return;
    }
    char payload[96];
    snprintf(payload, sizeof(payload),
             "{\"node\":\"%s\",\"temperature\":%.1f,\"humidity\":%.1f}",
             NODE_ID, t, h);
    if (mqtt.connected()) {
      mqtt.publish(topicClimate, payload);
      Serial.println(payload);
    } else {
      Serial.println("MQTT non connecte (mesure non envoyee)");
    }
  }
}