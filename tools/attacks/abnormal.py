"""Attack script: Abnormal Sensor Values.

Simulates a compromised sensor node sending validly signed messages with impossible physical values.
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

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] [ABNORMAL_ATTACK] %(message)s")
logger = logging.getLogger("attack.abnormal")


def main():
    parser = argparse.ArgumentParser(description="Attack: Send signed messages with out-of-bounds readings")
    parser.add_argument("--dev", default="dev-001", help="Target device")
    parser.add_argument("--count", type=int, default=1, help="Number of injections")
    parser.add_argument("--host", default="localhost", help="Broker host")
    parser.add_argument("--port", type=int, default=1883, help="Broker port")
    args = parser.parse_args()

    if mqtt is None:
        logger.error("paho-mqtt required")
        return

    key = cfg.load_device_key(args.dev) or b"0" * 32
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"attacker_{args.dev}")
    try:
        client.connect(args.host, args.port, keepalive=30)
        client.loop_start()

        for i in range(args.count):
            now = time.time()
            msg = {
                "v": 1,
                "dev": args.dev,
                "boot": 10,
                "seq": 500 + i,
                "ts": int(now),
                "buf": 0,
                "soil": 2300,
                "temp": 950,  # 95.0 C - out of physical bounds (-10 to 60)
                "hum": 1200,  # 120.0% humidity
                "lux": 150000,
                "lvl": 500,
                "pir": 0,
                "pump": 0,
                "flags": 0
            }
            msg["mac"] = security.sign(key, msg)
            topic = f"irrigation/{args.dev}/telemetry"
            client.publish(topic, json.dumps(msg), qos=1)
            storage.insert_injection(now, "ABNORMAL_VALUE", {"dev": args.dev, "temp": 95.0})
            logger.info("Injected validly signed abnormal values (temp=95C) at %f", now)
            time.sleep(1)

    finally:
        time.sleep(1)
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
