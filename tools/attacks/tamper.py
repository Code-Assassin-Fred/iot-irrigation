"""Attack script: Data Tampering.

Modifies payload field (e.g. soil moisture) without recalculating the HMAC.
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

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] [TAMPER_ATTACK] %(message)s")
logger = logging.getLogger("attack.tamper")


def main():
    parser = argparse.ArgumentParser(description="Attack: Tamper message payload without valid HMAC update")
    parser.add_argument("--dev", default="dev-001", help="Target device")
    parser.add_argument("--count", type=int, default=1, help="Number of tampered messages")
    parser.add_argument("--host", default="localhost", help="Broker host")
    parser.add_argument("--port", type=int, default=1883, help="Broker port")
    args = parser.parse_args()

    if mqtt is None:
        logger.error("paho-mqtt required")
        return

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="tamper_tester")
    try:
        client.connect(args.host, args.port, keepalive=30)
        client.loop_start()

        key = cfg.load_device_key(args.dev) or b"0" * 32
        for i in range(args.count):
            now = time.time()
            msg = {
                "v": 1,
                "dev": args.dev,
                "boot": 5,
                "seq": 100 + i,
                "ts": int(now),
                "buf": 0,
                "soil": 2300,
                "temp": 220,
                "hum": 550,
                "lux": 15000,
                "lvl": 100,
                "pir": 0,
                "pump": 0,
                "flags": 0
            }
            # Calculate valid MAC first
            valid_mac = security.sign(key, msg)
            msg["mac"] = valid_mac

            # Tamper with soil reading
            msg["soil"] = 1200  # Altered reading, MAC is now stale/invalid

            topic = f"irrigation/{args.dev}/telemetry"
            client.publish(topic, json.dumps(msg), qos=1)
            storage.insert_injection(now, "TAMPERED_MESSAGE", {"dev": args.dev, "tampered_field": "soil"})
            logger.info("Published tampered message (soil altered to 1200, MAC unmodified) at %f", now)
            time.sleep(1)

    finally:
        time.sleep(1)
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
