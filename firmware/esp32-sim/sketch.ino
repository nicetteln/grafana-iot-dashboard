#include <WiFi.h>
#include <PubSubClient.h>
#include <DHT.h>

#define DHT_PIN  15
#define DHT_TYPE DHT22
#define LED_PIN  4

const float ALERT_TEMP_C = 30.0;

const char* WIFI_SSID    = "Wokwi-GUEST";
const char* WIFI_PASS    = "";
const char* MQTT_HOST    = "broker.hivemq.com";
const uint16_t MQTT_PORT = 1883;
const char* TOPIC_PREFIX = "ub-bejaia-iot-4821";
const char* NODE_ID      = "esp32-sim-1";
const unsigned long PERIOD_MS = 5000;

DHT dht(DHT_PIN, DHT_TYPE);
WiFiClient wifiClient;
PubSubClient mqtt(wifiClient);
char topic[96];
unsigned long lastSend = 0;
bool alertOn = false;

void blinkMs(unsigned long ms) {
  unsigned long start = millis();
  while (millis() - start < ms) {
    digitalWrite(LED_PIN, !digitalRead(LED_PIN));
    delay(150);
  }
  digitalWrite(LED_PIN, alertOn ? HIGH : LOW);
}

void connectWifi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS, 6);
  Serial.print("WiFi");
  while (WiFi.status() != WL_CONNECTED) {
    digitalWrite(LED_PIN, !digitalRead(LED_PIN));
    delay(150);
    Serial.print(".");
  }
  digitalWrite(LED_PIN, alertOn ? HIGH : LOW);
  Serial.println(" OK");
}

void connectMqtt() {
  while (!mqtt.connected()) {
    char clientId[48];
    snprintf(clientId, sizeof(clientId), "%s-%04x", NODE_ID, (unsigned)(esp_random() & 0xffff));
    Serial.print("MQTT...");
    if (mqtt.connect(clientId)) {
      Serial.println(" OK");
    } else {
      Serial.print(" echec rc=");
      Serial.println(mqtt.state());
      blinkMs(2000);
    }
  }
  digitalWrite(LED_PIN, alertOn ? HIGH : LOW);
}

void setup() {
  Serial.begin(115200);
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, LOW);
  dht.begin();
  snprintf(topic, sizeof(topic), "%s/site/%s/climate", TOPIC_PREFIX, NODE_ID);
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setKeepAlive(60);
  connectWifi();
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) connectWifi();
  if (!mqtt.connected()) connectMqtt();
  mqtt.loop();

  if (millis() - lastSend >= PERIOD_MS) {
    lastSend = millis();
    float t = dht.readTemperature();
    float h = dht.readHumidity();
    if (isnan(t) || isnan(h)) {
      Serial.println("Lecture DHT echouee");
      return;
    }
    alertOn = (t > ALERT_TEMP_C);
    digitalWrite(LED_PIN, alertOn ? HIGH : LOW);
    char payload[128];
    snprintf(payload, sizeof(payload),
             "{\"node\":\"%s\",\"temperature\":%.1f,\"humidity\":%.1f}",
             NODE_ID, t, h);
    mqtt.publish(topic, payload);
    Serial.println(payload);
  }
}
