"""Central Python Service (Reduced Scope).

Validates soil moisture, DHT22 temp/humidity, and LDR light readings.
Applies simple soil moisture threshold rule (<30% start, 40% stop).
Issues bounded pump commands (<=5s) to the ESP32.
Updates ThingsBoard dashboard.
"""

import logging
import signal
import sys
import time

from central.cfg import cfg
from central.dashboard_bridge import DashboardBridge
from central.mqtt_io import MqttService
from central.pipeline import IrrigationPipeline

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] [central] %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("central")


class CentralApplication:
    """Main application orchestrator."""

    def __init__(self, use_tls: bool = False):
        self.use_tls = use_tls
        self.pipeline = IrrigationPipeline()
        self.dashboard = DashboardBridge()
        self.mqtt = MqttService(on_telemetry_callback=self._handle_telemetry)
        self.running = False

    def _handle_telemetry(self, topic: str, payload: bytes):
        res = self.pipeline.process_telemetry(payload)
        if not res.accepted:
            logger.warning("[REJECTED] Ingestion failed: %s", res.validation.reason)
            return

        # If decision requires irrigation, publish command
        if res.command:
            self.mqtt.publish_command(res.command)

        # Forward validated readings to ThingsBoard dashboard
        if res.dashboard_payload:
            self.dashboard.publish_telemetry("esp32-irrigation", res.dashboard_payload)

    def start(self):
        self.running = True
        logger.info("Starting Central Service - IoT Smart Irrigation")
        logger.info("Soil Dry Threshold: < %.1f%%", cfg.get("decision", "soil_dry_threshold_pct", 30.0))
        logger.info("Soil Wet Target:    >= %.1f%%", cfg.get("decision", "soil_wet_target_pct", 40.0))
        logger.info("Max Pump Runtime:   %ds", cfg.get("pump", "max_runtime_s", 5))

        self.mqtt.connect(use_tls=self.use_tls)

        while self.running:
            time.sleep(1)

    def stop(self):
        logger.info("Stopping Central Service...")
        self.running = False
        self.mqtt.stop()


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Central Irrigation Service (Reduced Scope)")
    parser.add_argument("--tls", action="store_true", help="Connect to broker using TLS on port 8883")
    args = parser.parse_args()

    app = CentralApplication(use_tls=args.tls)

    def _sig_handler(sig, frame):
        app.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, _sig_handler)
    signal.signal(signal.SIGTERM, _sig_handler)
    app.start()


if __name__ == "__main__":
    main()
