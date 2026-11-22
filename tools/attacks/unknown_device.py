"""Attack script: Unknown Device.

Attempts to inject telemetry with an unregistered device identity.
Logs injection to SQLite for detection latency evaluation.
"""

import argparse
import json
import logging
import os
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

try:
    import paho.mqtt.client as mqtt
except ImportError:
    mqtt = None

from central.cfg import cfg
from central import security, storage

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] [UNKNOWN_DEVICE_ATTACK] %(message)s")
logger = logging.getLogger("attack.unknown_device")


def main():
    parser = argparse.ArgumentParser(description="Attack: Inject telemetry from an unregistered device")
    parser.add_argument("--dev", default="rogue-999", help="Unregistered device ID")
    parser.add_argument("--count", type=int, default=1, help="Number of messages to inject")
    parser.add_argument("--interval", type=float, default=2.0, help="Interval between injections")
    parser.add_argument("--host", default="localhost", help="Broker host")
    parser.add_argument("--port", type=int, default=1883, help="Broker port")
    args = parser.parse_args()

    if mqtt is None:
        logger.error("paho-mqtt required")
        return

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=args.dev)
    try:
        client.connect(args.host, args.port, keepalive=30)
        client.loop_start()
    except Exception as exc:
        logger.error("Could not connect to broker: %s", exc)
        return

    key = b"fake_key_00000000000000000000000"
    for i in range(args.count):
        now = time.time()
        msg = {
            "v": 1,
            "dev": args.dev,
            "boot": 1,
            "seq": i,
            "ts": int(now),
            "buf": 0,
            "soil": 2000,
            "temp": 250,
            "hum": 500,
            "lux": 10000,
            "lvl": 100,
            "pir": 0,
            "pump": 0,
            "flags": 0
        }
        msg["mac"] = security.sign(key, msg)

        topic = f"irrigation/{args.dev}/telemetry"
        client.publish(topic, json.dumps(msg), qos=1)
        storage.insert_injection(now, "UNKNOWN_DEVICE", {"dev": args.dev, "seq": i})
        logger.info("Injected unknown device telemetry to %s at %f", topic, now)
        if i < args.count - 1:
            time.sleep(args.interval)

    time.sleep(1)
    client.loop_stop()
    client.disconnect()


if __name__ == "__main__":
    main()
