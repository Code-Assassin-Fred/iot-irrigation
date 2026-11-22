"""Attack script: Invalid TLS Credentials.

Attempts connection using an untrusted or foreign CA certificate.
"""

import argparse
import logging
import ssl

try:
    import paho.mqtt.client as mqtt
except ImportError:
    mqtt = None

from central import storage
import time

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] [INVALID_CREDS_ATTACK] %(message)s")
logger = logging.getLogger("attack.invalid_credentials")


def main():
    parser = argparse.ArgumentParser(description="Attack: Connect with invalid TLS credentials")
    parser.add_argument("--host", default="localhost", help="Broker host")
    parser.add_argument("--port", type=int, default=8883, help="Broker port (TLS)")
    args = parser.parse_args()

    if mqtt is None:
        logger.error("paho-mqtt required")
        return

    now = time.time()
    storage.insert_injection(now, "UNKNOWN_DEVICE", {"type": "invalid_tls_certificate"})

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="foreign_intruder")
    try:
        # Connect without proper CA trust or with invalid cert
        logger.info("Attempting connection to %s:%d with invalid credentials...", args.host, args.port)
        client.tls_set(cert_reqs=ssl.CERT_NONE)
        client.connect(args.host, args.port, keepalive=10)
        client.loop_start()
        time.sleep(2)
        client.loop_stop()
        logger.warning("Unexpected: Connection succeeded (check broker configuration)")
    except Exception as exc:
        logger.info("Expected: Connection failed as expected: %s", exc)


if __name__ == "__main__":
    main()
