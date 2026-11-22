"""Simulated IoT device.

Generates realistic telemetry, signs with HMAC-SHA256, connects over TLS or plaintext,
listens for signed pump commands, and executes safety checks and acknowledgements.
"""

import json
import logging
import os
import ssl
import sys
import time
from typing import Any, Dict, Optional

try:
    import paho.mqtt.client as mqtt
except ImportError:
    mqtt = None

from central.cfg import cfg
from central import security
from tools.sim_device.physics import PhysicsModel

logger = logging.getLogger("sim_device")


class SimDevice:
    """Simulated smart irrigation sensor/actuator device."""

    def __init__(
        self,
        dev_id: str = "dev-001",
        seed: int = 1,
        scenario: str = "normal",
        speed: int = 1,
        fault: Optional[str] = None,
        broker_host: Optional[str] = None,
        broker_port: Optional[int] = None,
        use_tls: bool = True
    ):
        self.dev_id = dev_id
        self.speed = max(1, speed)
        self.fault = fault
        self.physics = PhysicsModel(scenario_name=scenario, seed=seed, speed=speed)
        if fault:
            self.physics.apply_fault(fault)

        self.base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.state_file = os.path.join(self.base_dir, "tools", "sim_device", f"state_{dev_id}.json")
        self.boot_count, self.last_accepted_cid = self._load_state()

        self.seq = 0
        self.pump_on = False
        self.pump_until = 0.0
        self.last_pump_stop = 0.0

        self.broker_host = broker_host or cfg.get("broker", "host") or "localhost"
        self.use_tls = use_tls
        if broker_port:
            self.broker_port = broker_port
        else:
            self.broker_port = int(cfg.get("broker", "tls_port") or 8883) if use_tls else 1883

        self.key = cfg.load_device_key(dev_id)
        self.cmd_key = cfg.load_cmd_key(dev_id)
        self.client: Optional[Any] = None
        self.running = False

    def _load_state(self) -> tuple[int, int]:
        boot = 1
        last_cid = 0
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, "r") as f:
                    data = json.load(f)
                    boot = data.get("boot", 0) + 1
                    last_cid = data.get("last_accepted_cid", 0)
            except Exception:
                boot = 1
        self._save_state(boot, last_cid)
        return boot, last_cid

    def _save_state(self, boot: int, last_cid: int) -> None:
        try:
            os.makedirs(os.path.dirname(self.state_file), exist_ok=True)
            with open(self.state_file, "w") as f:
                json.dump({"boot": boot, "last_accepted_cid": last_cid}, f)
        except Exception as exc:
            logger.error("Failed to save simulator state: %s", exc)

    def _on_connect(self, client, userdata, flags, rc, properties=None):
        if rc == 0:
            logger.info("Simulator %s connected to broker", self.dev_id)
            client.subscribe(f"irrigation/{self.dev_id}/cmd", qos=1)
            # Publish online status
            client.publish(f"irrigation/{self.dev_id}/status", "online", qos=1, retain=True)
        else:
            logger.error("Simulator connection refused with code %s", rc)

    def _on_message(self, client, userdata, msg):
        topic = msg.topic
        payload = msg.payload
        if topic == f"irrigation/{self.dev_id}/cmd":
            self._handle_command(payload)

    def _handle_command(self, raw_payload: bytes) -> None:
        """Process incoming command and verify authenticity, freshness, and safety."""
        now = time.time()
        result_code = 0  # 0=ok, 1=rejected-mac, 2=rejected-stale, 3=rejected-safety, 4=rejected-cid
        try:
            cmd = json.loads(raw_payload.decode("utf-8"))
        except Exception:
            return

        cid = int(cmd.get("cid", 0))
        dur = int(cmd.get("dur", 0))
        cmd_ts = float(cmd.get("ts", 0))

        # 1. MAC Verification
        if not self.cmd_key or not security.cmd_verify(self.cmd_key, cmd):
            result_code = 1
            logger.warning("[CMD REJECT] Device %s: Invalid command MAC", self.dev_id)
        # 2. Freshness check
        elif abs(now - cmd_ts) > float(cfg.get("timing", "cmd_freshness_s") or 15):
            result_code = 2
            logger.warning("[CMD REJECT] Device %s: Stale command (delta %.1fs)", self.dev_id, abs(now - cmd_ts))
        # 3. Monotonic CID check
        elif cid <= self.last_accepted_cid:
            result_code = 4
            logger.warning("[CMD REJECT] Device %s: Replayed/old CID (%d <= %d)", self.dev_id, cid, self.last_accepted_cid)
        # 4. Device Safety checks
        elif dur > float(cfg.get("pump", "max_run_s") or 5) or dur <= 0:
            result_code = 3
            logger.warning("[CMD REJECT] Device %s: Requested duration %ds exceeds max", self.dev_id, dur)
        elif self.pump_on:
            result_code = 3
            logger.warning("[CMD REJECT] Device %s: Pump already running", self.dev_id)
        elif (now - self.last_pump_stop) < float(cfg.get("pump", "min_soak_s") or 60) and self.last_pump_stop > 0:
            result_code = 3
            logger.warning("[CMD REJECT] Device %s: Minimum soak time not elapsed", self.dev_id)
        else:
            # Command Accepted
            self.last_accepted_cid = cid
            self._save_state(self.boot_count, self.last_accepted_cid)
            self.pump_on = True
            self.pump_until = now + dur
            self.physics.set_pump(True)
            result_code = 0
            logger.info("[CMD ACCEPT] Device %s: Pump activated for %ds (cid=%d)", self.dev_id, dur, cid)

        # Send Ack
        self._send_ack(cid, result_code)

    def _send_ack(self, cid: int, result: int) -> None:
        self.seq += 1
        ack_msg = {
            "v": 1,
            "dev": self.dev_id,
            "boot": self.boot_count,
            "seq": self.seq,
            "ts": int(time.time()),
            "cid": cid,
            "result": result,
            "pump": 1 if self.pump_on else 0
        }
        if self.key:
            ack_msg["mac"] = security.ack_sign(self.key, ack_msg)
        if self.client:
            self.client.publish(f"irrigation/{self.dev_id}/ack", json.dumps(ack_msg), qos=1)

    def build_telemetry_payload(self, physics_state: Dict[str, Any], buf: int = 0) -> Dict[str, Any]:
        """Convert physics state to signed wire message format."""
        now_ts = int(time.time())
        raw_soil = cfg.soil_pct_to_raw(physics_state["soil_pct"])
        temp_int = int(round(physics_state["temp_c"] * 10.0))
        hum_int = int(round(physics_state["hum_pct"] * 10.0))
        lux_int = int(round(physics_state["lux"]))
        lvl_int = int(round(physics_state["lvl_mm"]))

        msg = {
            "v": 1,
            "dev": self.dev_id,
            "boot": self.boot_count,
            "seq": self.seq,
            "ts": now_ts,
            "buf": buf,
            "soil": raw_soil,
            "temp": temp_int,
            "hum": hum_int,
            "lux": lux_int,
            "lvl": lvl_int,
            "pir": physics_state.get("pir", 0),
            "pump": 1 if self.pump_on else 0,
            "flags": physics_state.get("flags", 0)
        }
        if self.key:
            msg["mac"] = security.sign(self.key, msg)
        else:
            msg["mac"] = "0000000000000000000000000000000000000000000000000000000000000000"
        return msg

    def run(self, minutes: float = 30.0) -> None:
        """Run the device simulation loop."""
        if mqtt is None:
            logger.error("paho-mqtt is required to run the simulator")
            return

        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=self.dev_id)
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message

        # Last will Testament
        self.client.will_set(f"irrigation/{self.dev_id}/status", "offline", qos=1, retain=True)

        if self.use_tls:
            ca_cert = os.path.join(self.base_dir, "broker", "certs", "ca.crt")
            dev_cert = os.path.join(self.base_dir, "broker", "certs", f"{self.dev_id}.crt")
            dev_key = os.path.join(self.base_dir, "broker", "certs", f"{self.dev_id}.key")
            if os.path.exists(ca_cert) and os.path.exists(dev_cert) and os.path.exists(dev_key):
                self.client.tls_set(
                    ca_certs=ca_cert,
                    certfile=dev_cert,
                    keyfile=dev_key,
                    tls_version=ssl.PROTOCOL_TLS_CLIENT
                )
                self.client.tls_insecure_set(True)
            else:
                logger.warning("Certs not found for %s; attempting connection without client certs", self.dev_id)

        try:
            self.client.connect(self.broker_host, self.broker_port, keepalive=30)
            self.client.loop_start()
        except Exception as exc:
            logger.error("Failed to connect to broker at %s:%s: %s", self.broker_host, self.broker_port, exc)
            return

        self.running = True
        interval_s = float(cfg.get("timing", "report_interval_s") or 10.0) / self.speed
        end_time = time.time() + (minutes * 60.0) / self.speed
        last_step = time.time()

        logger.info("Simulator %s started (speed=%dx, interval=%.1fs, boot=%d)", self.dev_id, self.speed, interval_s, self.boot_count)

        try:
            while self.running and time.time() < end_time:
                now = time.time()
                dt = now - last_step
                last_step = now

                # Pump safety timer
                if self.pump_on and now >= self.pump_until:
                    self.pump_on = False
                    self.last_pump_stop = now
                    self.physics.set_pump(False)
                    logger.info("Pump deactivated (run time elapsed)")

                physics_state = self.physics.step(dt)
                telemetry = self.build_telemetry_payload(physics_state)
                topic = f"irrigation/{self.dev_id}/telemetry"

                self.client.publish(topic, json.dumps(telemetry), qos=1)
                logger.info("[%s] Soil=%.1f%%, Temp=%.1fC, Hum=%.1f%%, Pump=%d, Seq=%d",
                            self.dev_id, physics_state["soil_pct"], physics_state["temp_c"],
                            physics_state["hum_pct"], telemetry["pump"], self.seq)

                self.seq += 1
                time.sleep(interval_s)
        except KeyboardInterrupt:
            logger.info("Simulator interrupted by user")
        finally:
            self.stop()

    def stop(self) -> None:
        self.running = False
        if self.client:
            try:
                self.client.publish(f"irrigation/{self.dev_id}/status", "offline", qos=1, retain=True)
                self.client.loop_stop()
                self.client.disconnect()
            except Exception:
                pass
        logger.info("Simulator %s stopped", self.dev_id)
