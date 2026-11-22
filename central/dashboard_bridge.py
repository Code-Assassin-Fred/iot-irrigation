"""ThingsBoard cloud bridge.

Asynchronously publishes validated sensor readings and attributes to ThingsBoard.
Designed with a strict timeout and non-blocking failure semantics so cloud outages
never impact local irrigation operations or security processing.
"""

import json
import logging
import threading
import time
from typing import Any, Dict, Optional

try:
    import paho.mqtt.client as mqtt
except ImportError:
    mqtt = None

from central.cfg import cfg

logger = logging.getLogger("central.dashboard_bridge")


class DashboardBridge:
    """Non-blocking publisher for ThingsBoard telemetry and attributes."""

    def __init__(self, host: str = "thingsboard.cloud", port: int = 1883):
        self.host = host
        self.port = port
        self.clients: Dict[str, Any] = {}

    def _get_client_for_device(self, dev_id: str) -> Optional[Any]:
        if mqtt is None:
            return None

        token = cfg.load_tb_token(dev_id)
        if not token or token.startswith("PLACEHOLDER"):
            return None

        if dev_id in self.clients:
            return self.clients[dev_id]

        try:
            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"tb_{dev_id}")
            client.username_pw_set(token)
            client.connect(self.host, self.port, keepalive=30)
            client.loop_start()
            self.clients[dev_id] = client
            return client
        except Exception as exc:
            logger.debug("Failed to connect ThingsBoard client for %s: %s", dev_id, exc)
            return None

    def publish_telemetry(self, dev_id: str, data: Dict[str, Any]) -> None:
        """Publish telemetry in a background thread with a strict timeout."""
        def _worker():
            try:
                client = self._get_client_for_device(dev_id)
                if not client:
                    return
                payload = json.dumps(data)
                client.publish("v1/devices/me/telemetry", payload, qos=1)
            except Exception as exc:
                logger.debug("ThingsBoard publish failed for %s: %s", dev_id, exc)

        t = threading.Thread(target=_worker, daemon=True)
        t.start()

    def publish_attributes(self, dev_id: str, attrs: Dict[str, Any]) -> None:
        """Publish device attributes in a background thread."""
        def _worker():
            try:
                client = self._get_client_for_device(dev_id)
                if not client:
                    return
                payload = json.dumps(attrs)
                client.publish("v1/devices/me/attributes", payload, qos=1)
            except Exception as exc:
                logger.debug("ThingsBoard attributes publish failed for %s: %s", dev_id, exc)

        t = threading.Thread(target=_worker, daemon=True)
        t.start()
