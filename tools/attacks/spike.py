"""Attack script: Sudden Sensor Spike.

Sends validly signed readings with an impossibly steep rate-of-change jump.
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

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] [SPIKE_ATTACK] %(message)s")
logger = logging.getLogger("attack.spike")


def main():
    parser = argparse.ArgumentParser(description="Attack: Send validly signed sudden rate-of-change spike")
    parser.add_argument("--dev", default="dev-001", help="Target device")
    parser.add_argument("--host", default="localhost", help="Broker host")
    parser.add_argument("--port", type=int, default=1883, help="Broker port")
    args = parser.parse_args()

    if mqtt is None:
        logger.error("paho-mqtt required")
        return

    key = cfg.load_device_key(args.dev) or b"0" * 32
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"spiker_{args.dev}")
    try:
        client.connect(args.host, args.port, keepalive=30)
        client.loop_start()

        topic = f"irrigation/{args.dev}/telemetry"

        # Baseline reading
        t1 = time.time()
        msg1 = {
            "v": 1, "dev": args.dev, "boot": 10, "seq": 800, "ts": int(t1), "buf": 0,
            "soil": 2300, "temp": 220, "hum": 550, "lux": 10000, "lvl": 100, "pir": 0, "pump": 0, "flags": 0
        }
        msg1["mac"] = security.sign(key, msg1)
        client.publish(topic, json.dumps(msg1), qos=1)
        logger.info("Published baseline reading at %f", t1)

        time.sleep(2.0)  # 2 seconds later

        # Spike reading: temperature jumps by 20 degrees C in 2 seconds (limit is 3 C / min)
        t2 = time.time()
        msg2 = {
            "v": 1, "dev": args.dev, "boot": 10, "seq": 801, "ts": int(t2), "buf": 0,
            "soil": 2300, "temp": 420, "hum": 550, "lux": 10000, "lvl": 100, "pir": 0, "pump": 0, "flags": 0
        }
        msg2["mac"] = security.sign(key, msg2)
        client.publish(topic, json.dumps(msg2), qos=1)
        storage.insert_injection(t2, "RATE_OF_CHANGE", {"dev": args.dev, "delta_temp": 20.0, "dt_s": 2.0})
        logger.info("Published spike reading (temp jumped +20C in 2s) at %f", t2)

    finally:
        time.sleep(1)
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
