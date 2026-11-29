#!/bin/bash
mosquitto_pub -h localhost -t "forest/S1/status" -m "online" -q 1 -r
mosquitto_pub -h localhost -t "forest/S1/data" -m '{"temperature": 47.0, "humidity": 12.0, "wind": 40.0, "smoke": 200.0, "lat": 36.74, "lon": 4.42}' -q 1
echo "Test messages sent to Mosquitto!"
