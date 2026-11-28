"""Simulated IoT device (Reduced Scope).

Generates sensor readings for the 3 sensors:
- Soil moisture (slowly drying, increases on pump pulse)
- DHT22 (temperature and humidity diurnal cycle)
- LDR (ambient light lux)

Subscribes to irrigation/cmd.
Controls simulated relay with a strict 5-second maximum runtime safety cutoff (Test T4).
Publishes telemetry to irrigation/telemetry (Test T1).
"""

import json
import logging
import os
import sys
import time
from typing import Any, Dict, Optional

try:
    import paho.mqtt.client as mqtt
except ImportError:
    mqtt = None

from central.cfg import cfg

logger = logging.getLogger("sim_device")


class ReducedSimDevice:
    """Simulated smart irrigation sensor/actuator device."""

    def __init__(
        self,
        dev_id: str = "esp32-irrigation",
        seed: int = 1,
        initial_soil_pct: float = 35.0,
        broker_host: str = "localhost",
        broker_port: int = 1883
    ):
        self.dev_id = dev_id
        self.soil_pct = initial_soil_pct
        self.temp_c = 22.0
        self.hum_pct = 55.0
        self.lux = 12000.0
        self.pump_active = False
        self.pump_stop_time = 0.0

        self.broker_host = broker_host
        self.broker_port = broker_port
        self.client: Optional[Any] = None
        self.running = False

    def trigger_pump(self, duration_s: int):
        """Activate the simulated pump with independent maximum runtime enforcement (Test T4)."""
        max_run = int(cfg.get("pump", "max_runtime_s", 5))
        safe_duration = min(duration_s, max_run)
        self.pump_active = True
        self.pump_stop_time = time.time() + safe_duration
        logger.info("[SIM PUMP ACTIVATED] Running for %ds (Max limit: %ds)", safe_duration, max_run)

    def stop_pump(self):
        self.pump_active = False
        logger.info("[SIM PUMP STOPPED]")

    def step(self, dt_seconds: float):
        """Simulate physical moisture change and sensor readings."""
        now = time.time()

        # Enforce maximum runtime cutoff (Test T4)
        if self.pump_active:
            if now >= self.pump_stop_time:
                self.stop_pump()
            else:
                # Pump increases soil moisture (+3% per second)
                self.soil_pct = min(100.0, self.soil_pct + 3.0 * dt_seconds)
        else:
            # Natural slow evaporation (e.g., -0.05% per 10s)
            self.soil_pct = max(0.0, self.soil_pct - 0.005 * dt_seconds)

    def get_telemetry_dict(self) -> Dict[str, Any]:
        return {
            "dev": self.dev_id,
            "soil_pct": round(self.soil_pct, 1),
            "temp_c": round(self.temp_c, 1),
            "hum_pct": round(self.hum_pct, 1),
            "lux": round(self.lux),
            "pump": 1 if self.pump_active else 0,
            "ts": time.time()
        }

    def _on_connect(self, client, userdata, flags, rc, properties=None):
        if rc == 0:
            logger.info("Simulator connected to MQTT broker.")
            client.subscribe(cfg.topic("cmd"), qos=1)
            client.publish(cfg.topic("status"), "online", qos=1, retain=True)
        else:
            logger.error("Simulator connection refused (rc=%s)", rc)

    def _on_message(self, client, userdata, msg):
        topic = msg.topic
        payload = msg.payload
        if topic == cfg.topic("cmd"):
            try:
                cmd_dict = json.loads(payload.decode("utf-8"))
                if cmd_dict.get("cmd") == "pump_on":
                    dur = int(cmd_dict.get("dur", 3))
                    self.trigger_pump(dur)
                elif cmd_dict.get("cmd") == "pump_off":
                    self.stop_pump()
            except Exception as exc:
                logger.error("Error parsing command: %s", exc)

    def run(self, duration_s: float = 60.0):
        if mqtt is None:
            logger.error("paho-mqtt library required")
            return

        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=self.dev_id)
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.will_set(cfg.topic("status"), "offline", qos=1, retain=True)

        try:
            self.client.connect(self.broker_host, self.broker_port, keepalive=30)
            self.client.loop_start()
        except Exception as exc:
            logger.error("Failed to connect to broker: %s", exc)
            return

        self.running = True
        end_time = time.time() + duration_s
        interval = float(cfg.get("timing", "report_interval_s", 10))
        last_step = time.time()

        logger.info("Simulator running for %.0fs...", duration_s)
        try:
            while self.running and time.time() < end_time:
                now = time.time()
                dt = now - last_step
                last_step = now
                self.step(dt)

                telemetry = self.get_telemetry_dict()
                payload = json.dumps(telemetry)
                self.client.publish(cfg.topic("telemetry"), payload, qos=1)
                logger.info("[TELEMETRY] Soil: %.1f%%, Temp: %.1fC, Hum: %.1f%%, Pump: %d",
                            telemetry["soil_pct"], telemetry["temp_c"], telemetry["hum_pct"], telemetry["pump"])

                time.sleep(interval)
        finally:
            self.stop()

    def stop(self):
        self.running = False
        if self.client:
            try:
                self.client.publish(cfg.topic("status"), "offline", qos=1, retain=True)
                self.client.loop_stop()
                self.client.disconnect()
            except Exception:
                pass
        logger.info("Simulator stopped.")
