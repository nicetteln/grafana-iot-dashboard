#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <DHT.h>

#define DHT_PIN  4
#define VEXT_PIN 36
#define OLED_SDA 17
#define OLED_SCL 18
#define OLED_RST 21

DHT dht(DHT_PIN, DHT11);
Adafruit_SSD1306 oled(128, 64, &Wire, -1);

void setup() {
  Serial.begin(115200);

  pinMode(VEXT_PIN, OUTPUT);
  digitalWrite(VEXT_PIN, LOW);      // alimente l'ecran
  delay(100);

  pinMode(OLED_RST, OUTPUT);        // impulsion de reset
  digitalWrite(OLED_RST, LOW);
  delay(50);
  digitalWrite(OLED_RST, HIGH);
  delay(50);

  Wire.begin(OLED_SDA, OLED_SCL);
  if (!oled.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {
    Serial.println("OLED introuvable");
  }
  dht.begin();

  oled.clearDisplay();
  oled.setTextColor(SSD1306_WHITE);
  oled.setTextSize(1);
  oled.setCursor(0, 0);
  oled.println("Heltec V3 OK");
  oled.display();
}

void loop() {
  delay(2500);
  float t = dht.readTemperature();
  float h = dht.readHumidity();
  Serial.printf("DHT11: T=%.1f H=%.1f\n", t, h);

  oled.clearDisplay();
  oled.setTextSize(1);
  oled.setCursor(0, 0);
  oled.println("heltec-1");
  oled.setTextSize(2);
  oled.setCursor(0, 16);
  if (isnan(t)) oled.println("T: --"); else oled.printf("T: %.1f C\n", t);
  oled.setCursor(0, 40);
  if (isnan(h)) oled.println("H: --"); else oled.printf("H: %.1f %%\n", h);
  oled.display();
}