"""MQTT Communication interface for the Central Application.

Connects to Mosquitto MQTT broker over TLS or TCP.
Subscribes to irrigation/telemetry.
Publishes bounded pump-on commands to irrigation/cmd.
"""

import json
import logging
import os
import ssl
from typing import Any, Callable, Dict, Optional

try:
    import paho.mqtt.client as mqtt
except ImportError:
    mqtt = None

from central.cfg import cfg

logger = logging.getLogger("central.mqtt_io")
_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class MqttService:
    """MQTT manager for telemetry subscription and command dispatch."""

    def __init__(self, on_telemetry_callback: Callable[[str, bytes], None]):
        self.on_telemetry_callback = on_telemetry_callback
        self.client: Optional[Any] = None
        self.connected = False

    def connect(self, host: Optional[str] = None, port: Optional[int] = None, use_tls: bool = False, username: str = "central", password: str = ""):
        if mqtt is None:
            logger.error("paho-mqtt library is not installed")
            return

        broker_host = host or cfg.get("broker", "host", "localhost")
        broker_port = port or (cfg.get("broker", "tls_port", 8883) if use_tls else cfg.get("broker", "port", 1883))

        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="central-service")
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

        if username:
            self.client.username_pw_set(username, password)

        if use_tls:
            ca_cert = os.path.join(_BASE, "broker", "certs", "ca.crt")
            client_cert = os.path.join(_BASE, "broker", "certs", "central.crt")
            client_key = os.path.join(_BASE, "broker", "certs", "central.key")
            if os.path.exists(ca_cert):
                self.client.tls_set(
                    ca_certs=ca_cert,
                    certfile=client_cert if os.path.exists(client_cert) else None,
                    keyfile=client_key if os.path.exists(client_key) else None,
                    tls_version=ssl.PROTOCOL_TLS_CLIENT
                )
                self.client.tls_insecure_set(True)

        logger.info("Connecting to MQTT broker at %s:%s (TLS=%s)...", broker_host, broker_port, use_tls)
        try:
            self.client.connect(broker_host, broker_port, keepalive=30)
            self.client.loop_start()
        except Exception as exc:
            logger.error("Failed to connect to MQTT broker: %s", exc)

    def _on_connect(self, client, userdata, flags, rc, properties=None):
        if rc == 0:
            self.connected = True
            logger.info("Connected to MQTT broker.")
            client.subscribe(cfg.topic("telemetry"), qos=1)
            client.subscribe(cfg.topic("status"), qos=1)
        else:
            logger.error("MQTT connection rejected with code %s", rc)

    def _on_disconnect(self, client, userdata, flags, rc, properties=None):
        self.connected = False
        logger.warning("Disconnected from MQTT broker.")

    def _on_message(self, client, userdata, msg):
        topic = msg.topic
        payload = msg.payload
        if topic == cfg.topic("telemetry"):
            self.on_telemetry_callback(topic, payload)

    def publish_command(self, cmd_dict: Dict[str, Any]) -> bool:
        """Publish pump command to irrigation/cmd (Test T3)."""
        if not self.client or not self.connected:
            logger.warning("Cannot publish command: MQTT broker not connected")
            return False

        topic = cfg.topic("cmd")
        payload = json.dumps(cmd_dict)
        self.client.publish(topic, payload, qos=1)
        logger.info("[COMMAND ISSUED] Topic: %s -> %s", topic, payload)
        return True

    def stop(self):
        if self.client:
            self.client.loop_stop()
            self.client.disconnect()
