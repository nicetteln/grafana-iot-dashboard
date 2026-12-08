2. Le démarrage, dans cet ordre
bash
cd ~/Documents/GitHub/grafana-iot-dashboard/backend
docker compose up -d
sleep 40
cd .. && bash tools/check_stack.sh

4. Plan B si le matériel ne coopère pas

Le simulateur remplace la carte, et il alimente le dashboard comme une vraie :

bash
cd ~/Documents/GitHub/grafana-iot-dashboard
set -a; . backend/.env; set +a
tools/.venv/bin/python tools/simulator.py --scenario humid --target iot --node esp32-sim-1