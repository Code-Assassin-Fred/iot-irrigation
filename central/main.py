"""Main entry point for the Central Unit of the Secure IoT Smart Irrigation System.

Starts the 12-step ingestion pipeline, MQTT subscriber/publisher,
ThingsBoard cloud bridge, and broker log watcher.
"""

import logging
import os
import signal
import sys
import time

from central.cfg import cfg
from central.dashboard_bridge import DashboardBridge
from central.logwatch import LogWatcher
from central.mqtt_io import MqttIO
from central.pipeline import Pipeline
from central import storage

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("central.main")


class CentralApp:
    def __init__(self, use_tls: bool = True):
        self.use_tls = use_tls
        self.pipeline = Pipeline()
        self.dashboard = DashboardBridge()
        self.mqtt_io = MqttIO(
            on_telemetry=self._handle_telemetry,
            on_cmd=self._handle_cmd,
            on_ack=self._handle_ack,
            on_status=self._handle_status
        )

        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        log_path = os.path.join(base_dir, "broker", "mosquitto.log")
        self.log_watcher = LogWatcher(log_path, event_callback=self._handle_broker_event)
        self.running = False

    def _handle_telemetry(self, topic: str, payload: bytes) -> None:
        try:
            res = self.pipeline.process(topic, payload)
            if res.command:
                self.mqtt_io.publish_command(
                    dev_id=res.command["dev"],
                    cmd=res.command["cmd"],
                    dur=res.command["dur"],
                    cid=res.command["cid"]
                )

            if res.dashboard_telemetry:
                parts = topic.split("/")
                dev_id = parts[1] if len(parts) >= 2 else "dev-001"
                self.dashboard.publish_telemetry(dev_id, res.dashboard_telemetry)
        except Exception as exc:
            logger.exception("Error in pipeline processing for %s: %s", topic, exc)

    def _handle_cmd(self, topic: str, payload: bytes) -> None:
        self.pipeline.process_cmd(topic, payload)

    def _handle_ack(self, topic: str, payload: bytes) -> None:
        self.pipeline.process_ack(topic, payload)

    def _handle_status(self, topic: str, payload: bytes) -> None:
        try:
            status_text = payload.decode("utf-8").strip()
            parts = topic.split("/")
            dev_id = parts[1] if len(parts) >= 2 else ""
            st = self.pipeline.get_or_create_state(dev_id)
            st.online = (status_text == "online")
            logger.info("Device %s status updated: %s", dev_id, status_text)
        except Exception as exc:
            logger.error("Failed to parse status message on %s: %s", topic, exc)

    def _handle_broker_event(self, event_dict: dict) -> None:
        storage.insert_event(event_dict, self.pipeline.db_path)

    def start(self) -> None:
        self.running = True
        logger.info("==================================================")
        logger.info("Starting Central Unit - Secure IoT Irrigation System")
        logger.info("Decision Mode: %s", cfg.get("decision", "mode"))
        logger.info("Registered Devices: %s", cfg.device_ids())
        logger.info("==================================================")

        self.log_watcher.start()
        self.mqtt_io.connect(use_tls=self.use_tls)

        while self.running:
            time.sleep(1)

    def stop(self) -> None:
        logger.info("Shutting down Central Unit...")
        self.running = False
        self.log_watcher.stop()
        self.mqtt_io.stop()


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Central Unit for Secure IoT Irrigation System")
    parser.add_argument("--no-tls", action="store_true", help="Connect to plaintext broker (port 1883)")
    args = parser.parse_args()

    app = CentralApp(use_tls=not args.no_tls)

    def _sig_handler(sig, frame):
        app.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, _sig_handler)
    signal.signal(signal.SIGTERM, _sig_handler)

    app.start()


if __name__ == "__main__":
    main()
