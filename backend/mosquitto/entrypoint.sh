#!/bin/sh
set -e
: "${MQTT_USER:?MQTT_USER manquant}"
: "${MQTT_PASSWORD:?MQTT_PASSWORD manquant}"
rm -f /mosquitto/passwd /mosquitto/passwd.tmp
mosquitto_passwd -b -c /mosquitto/passwd "$MQTT_USER" "$MQTT_PASSWORD"
chown mosquitto:mosquitto /mosquitto/passwd
chmod 0700 /mosquitto/passwd
exec mosquitto -c /mosquitto/config/mosquitto.conf
