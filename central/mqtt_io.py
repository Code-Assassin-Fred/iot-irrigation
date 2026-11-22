"""MQTT I/O handling for the Central Unit.

Manages connection to the Mosquitto broker (TLS client authentication),
subscribes to required device topics, and dispatches command messages.
"""

import json
import logging
import os
import ssl
import time
from typing import Any, Callable, Dict, Optional

try:
    import paho.mqtt.client as mqtt
except ImportError:
    mqtt = None

from central.cfg import cfg
from central import security, storage

logger = logging.getLogger("central.mqtt_io")

_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class MqttIO:
    """MQTT connection and message dispatcher for the central unit."""

    def __init__(self, on_telemetry: Callable, on_cmd: Callable, on_ack: Callable, on_status: Callable):
        self.on_telemetry = on_telemetry
        self.on_cmd = on_cmd
        self.on_ack = on_ack
        self.on_status = on_status
        self.client: Optional[Any] = None
        self.connected = False

    def connect(self, host: Optional[str] = None, port: Optional[int] = None, use_tls: bool = True) -> None:
        if mqtt is None:
            logger.error("paho-mqtt is not installed")
            return

        broker_host = host or cfg.get("broker", "host") or "localhost"
        broker_port = port or (cfg.get("broker", "tls_port") if use_tls else 1883)

        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="central")
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

        if use_tls:
            ca_cert = os.path.join(_BASE, "broker", "certs", "ca.crt")
            client_cert = os.path.join(_BASE, "broker", "certs", "central.crt")
            client_key = os.path.join(_BASE, "broker", "certs", "central.key")
            if os.path.exists(ca_cert) and os.path.exists(client_cert) and os.path.exists(client_key):
                self.client.tls_set(
                    ca_certs=ca_cert,
                    certfile=client_cert,
                    keyfile=client_key,
                    tls_version=ssl.PROTOCOL_TLS_CLIENT
                )
                self.client.tls_insecure_set(True)  # For local testing if hostname differs
            else:
                logger.warning("TLS certs not found at %s; proceeding without client certs", ca_cert)

        logger.info("Connecting to MQTT broker at %s:%s...", broker_host, broker_port)
        try:
            self.client.connect(broker_host, broker_port, keepalive=30)
            self.client.loop_start()
        except Exception as exc:
            logger.error("Failed to connect to broker: %s", exc)

    def _on_connect(self, client, userdata, flags, rc, properties=None):
        if rc == 0:
            self.connected = True
            logger.info("Connected to MQTT broker.")
            # Subscribe to all irrigation topics
            client.subscribe("irrigation/+/telemetry", qos=1)
            client.subscribe("irrigation/+/events", qos=1)
            client.subscribe("irrigation/+/status", qos=1)
            client.subscribe("irrigation/+/ack", qos=1)
            client.subscribe("irrigation/+/cmd", qos=1)
        else:
            logger.error("Broker connection failed with return code %s", rc)

    def _on_disconnect(self, client, userdata, flags, rc, properties=None):
        self.connected = False
        logger.warning("Disconnected from MQTT broker (rc=%s)", rc)

    def _on_message(self, client, userdata, msg):
        topic = msg.topic
        payload = msg.payload
        try:
            if topic.endswith("/telemetry") or topic.endswith("/events"):
                self.on_telemetry(topic, payload)
            elif topic.endswith("/cmd"):
                self.on_cmd(topic, payload)
            elif topic.endswith("/ack"):
                self.on_ack(topic, payload)
            elif topic.endswith("/status"):
                self.on_status(topic, payload)
            else:
                logger.debug("Ignored message on topic %s", topic)
        except Exception as exc:
            logger.exception("Error dispatching MQTT message on %s: %s", topic, exc)

    def publish_command(self, dev_id: str, cmd: str, dur: int, cid: int, now: Optional[float] = None) -> Optional[Dict[str, Any]]:
        """Sign and publish an actuator command to irrigation/<dev>/cmd."""
        if not self.client or not self.connected:
            logger.warning("Cannot publish command: MQTT not connected")
            return None

        ts = int(now or time.time())
        cmd_dict = {
            "v": 1,
            "dev": dev_id,
            "cid": cid,
            "ts": ts,
            "cmd": cmd,
            "dur": dur
        }
        cmd_key = cfg.load_cmd_key(dev_id)
        if cmd_key:
            cmd_dict["mac"] = security.cmd_sign(cmd_key, cmd_dict)

        payload = json.dumps(cmd_dict)
        topic = f"irrigation/{dev_id}/cmd"
        self.client.publish(topic, payload, qos=1, retain=False)
        logger.info("Published command to %s: %s", topic, payload)
        return cmd_dict

    def stop(self) -> None:
        if self.client:
            self.client.loop_stop()
            self.client.disconnect()
