#!/usr/bin/env python3
"""Simulateur de nœuds du projet (contrat d'interface, section 7).

Publie des mesures température / humidité comme le ferait un nœud réel :
  site/<noeud>/climate  {"node": ..., "temperature": ..., "humidity": ...}
  site/<noeud>/status   online / offline (retenu, avec message de dernière volonté)

Exemples :
  python3 tools/simulator.py --print --scenario humid --speed 10
  python3 tools/simulator.py --scenario normal                      (données de test)
  python3 tools/simulator.py --scenario humid --target iot --node esp32-sim-1
"""
import argparse
import json
import math
import os
import random
import sys
import time

TEMP_BASE, HUM_BASE = 23.5, 50.0          # milieu de la plage de confort
UP, HOLD, DOWN = 30.0, 90.0, 30.0          # secondes de scénario (maintien > 1 min : alerte)
OFFLINE_AFTER = 20.0


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def profile(t):
    """0 -> 1 -> 0 : montée, maintien, descente."""
    if t < 0:
        return 0.0
    if t < UP:
        return t / UP
    if t < UP + HOLD:
        return 1.0
    if t < UP + HOLD + DOWN:
        return 1.0 - (t - UP - HOLD) / DOWN
    return 0.0


def measure(scenario, t):
    """Retourne (température, humidité) à l'instant t du scénario."""
    temp = TEMP_BASE + 0.8 * math.sin(t / 120.0) + random.gauss(0, 0.15)
    hum = HUM_BASE + 3.0 * math.sin(t / 90.0) + random.gauss(0, 0.5)
    if scenario == "humid":
        hum += profile(t) * (82.0 - HUM_BASE)      # dépasse 70 % pendant plus d'une minute
    elif scenario == "hot":
        temp += profile(t) * (34.0 - TEMP_BASE)    # dépasse 30 °C pendant plus d'une minute
    # plages du DHT11 : 0 à 50 °C, 20 à 90 %
    return round(clamp(temp, 0.0, 50.0), 1), round(clamp(hum, 20.0, 90.0), 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scenario", choices=["normal", "humid", "hot", "offline"], default="normal")
    ap.add_argument("--node", default="esp32-sim-1", help="identifiant du nœud (défaut : esp32-sim-1)")
    ap.add_argument("--speed", type=float, default=1.0, help="accélère le scénario (alertes : garder 1)")
    ap.add_argument("--print", dest="print_only", action="store_true", help="affiche sans broker")
    ap.add_argument("--target", choices=["test", "iot"], default="test",
                    help="test : bucket iot_test (défaut) ; iot : vraies données (alertes, dashboard)")
    ap.add_argument("--broker", default="localhost")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--period", type=float, default=5.0, help="secondes entre deux mesures")
    args = ap.parse_args()

    prefix = "" if args.target == "iot" else "test/"
    t_climate = f"{prefix}site/{args.node}/climate"
    t_status = f"{prefix}site/{args.node}/status"

    if args.target == "iot" and args.node in ("esp32-1", "heltec-1"):
        print(f"Attention : {args.node} est un nœud réel, utilisez plutôt esp32-sim-1.", file=sys.stderr)

    client = None
    if not args.print_only:
        try:
            import paho.mqtt.client as mqtt
        except ImportError:
            sys.exit("paho-mqtt manquant : pip install paho-mqtt")
        cid = f"sim-{args.node}-{random.randint(0, 0xffff):04x}"
        try:
            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=cid)
        except AttributeError:          # paho-mqtt 1.x
            client = mqtt.Client(client_id=cid)
        if os.getenv("MQTT_USER"):
            client.username_pw_set(os.getenv("MQTT_USER"), os.getenv("MQTT_PASSWORD", ""))
        client.will_set(t_status, "offline", qos=1, retain=True)    # dernière volonté
        try:
            client.connect(args.broker, args.port, keepalive=10)
        except OSError as e:
            sys.exit(f"Connexion impossible à {args.broker}:{args.port} ({e})")
        client.loop_start()
        client.publish(t_status, "online", qos=1, retain=True)
    else:
        print(f"{t_status} online")

    print(f"Nœud {args.node} | scénario {args.scenario} | cible {args.target} | Ctrl+C pour arrêter",
          file=sys.stderr)
    start = time.time()
    try:
        while True:
            t = (time.time() - start) * args.speed
            if args.scenario == "offline" and t >= OFFLINE_AFTER:
                print("Arrêt brutal (sans déconnexion MQTT propre) : le broker publiera offline.",
                      file=sys.stderr)
                os._exit(0)     # le processus meurt, la connexion TCP tombe sans DISCONNECT
            temp, hum = measure(args.scenario, t)
            payload = json.dumps({"node": args.node, "temperature": temp, "humidity": hum})
            if client:
                client.publish(t_climate, payload, qos=0)
            print(f"{t_climate} {payload}")
            sys.stdout.flush()
            time.sleep(args.period)
    except KeyboardInterrupt:
        # arrêt propre : le broker ne publie pas la dernière volonté, on publie offline nous-mêmes
        if client:
            client.publish(t_status, "offline", qos=1, retain=True).wait_for_publish(2)
            client.loop_stop()
            client.disconnect()
        else:
            print(f"{t_status} offline")
        print("\nArrêt propre.", file=sys.stderr)


if __name__ == "__main__":
    main()
