"""Central processing pipeline for the IoT Smart Irrigation System.

Implements the strict 12-step processing sequence for every incoming message:
 1. Receive and parse JSON (fail-safe; never crashes)
 2. Authenticate sending device (registry, enabled flag, lockout check)
 3. Verify cryptographic integrity (HMAC-SHA256)
 4. Check timestamp freshness and sequence ordering (anti-replay)
 5. Validate sensor readings (convert to engineering units, range checks, fault bits)
 6. Detect abnormal behaviour (rate-of-change, stuck sensor)
 7. Update device state (usable readings only)
 8. Evaluate irrigation decision (multi-parameter / baseline)
 9. Safety limit checks (reservoir, max run, soak)
10. Authorise or reject pump activation
11. Persist to storage (events, readings, decisions)
12. Prepare cloud dashboard update payload

Hard rule: Messages failing steps 2-4 are rejected, logged, and CANNOT influence decisions.
Flagged readings from steps 5-6 are archived for auditing but excluded from decision inputs.
"""

from collections import deque
from dataclasses import dataclass, field
import json
import logging
import time
from typing import Any, Deque, Dict, List, Optional, Set, Tuple

from central.cfg import cfg
from central import decision, ids, security, storage

logger = logging.getLogger("central.pipeline")


@dataclass
class DeviceState:
    device_id: str
    last_boot: int = 0
    last_seq: int = -1
    last_seen: float = 0.0
    recent_readings: Deque[Dict[str, float]] = field(default_factory=lambda: deque(maxlen=60))
    lockout_until: float = 0.0
    reject_times: Deque[float] = field(default_factory=lambda: deque(maxlen=100))
    last_cmd_id: int = 0
    last_pump_start: float = 0.0
    pulses_last_hour: List[float] = field(default_factory=list)
    watering_in_progress: bool = False
    online: bool = False
    security_flag: bool = False


@dataclass
class Result:
    accepted: bool
    usable: bool
    events: List[Dict[str, Any]]
    command: Optional[Dict[str, Any]] = None
    dashboard_telemetry: Optional[Dict[str, Any]] = None


class Pipeline:
    """The 12-step ingestion and decision pipeline."""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path
        storage.init_db(self.db_path)
        self.device_states: Dict[str, DeviceState] = {}
        self.sent_cmd_ids: Set[int] = set()
        self._load_initial_states()

    def _load_initial_states(self) -> None:
        """Hydrate states from database or registered devices list."""
        db_states = storage.load_all_device_states(self.db_path)
        for dev_id in cfg.device_ids(enabled_only=False):
            st = db_states.get(dev_id, {})
            self.device_states[dev_id] = DeviceState(
                device_id=dev_id,
                last_boot=st.get("last_boot", 0),
                last_seq=st.get("last_seq", -1),
                last_seen=st.get("last_seen", 0.0),
                last_cmd_id=st.get("last_cmd_id", 0)
            )

    def get_or_create_state(self, dev_id: str) -> DeviceState:
        if dev_id not in self.device_states:
            self.device_states[dev_id] = DeviceState(device_id=dev_id)
        return self.device_states[dev_id]

    def _check_lockout_triggers(self, state: DeviceState, now: float) -> Optional[Dict[str, Any]]:
        """Lock out a device if it triggers too many rejections within the window."""
        max_rejects = int(cfg.get("ids", "lockout_rejects") or 5)
        window = float(cfg.get("ids", "lockout_window_s") or 60.0)
        dur = float(cfg.get("ids", "lockout_duration_s") or 300.0)

        state.reject_times.append(now)
        recent_rejects = [t for t in state.reject_times if now - t <= window]
        if len(recent_rejects) >= max_rejects and state.lockout_until < now:
            state.lockout_until = now + dur
            state.security_flag = True
            event = ids.make_event(
                ts_detect=now,
                ts_msg=None,
                device=state.device_id,
                class_name="UNKNOWN_DEVICE",
                action="quarantine",
                severity=3,
                detail=f"Device quarantined for {dur}s after {len(recent_rejects)} rejects in {window}s"
            )
            storage.insert_event(event, self.db_path)
            return event
        return None

    def process(self, raw_topic: str, raw_payload: Any, now: Optional[float] = None) -> Result:
        """Process an incoming telemetry message through the 12-step pipeline."""
        now = now if now is not None else time.time()
        events: List[Dict[str, Any]] = []

        # ---------------------------------------------------------------------
        # Step 1: Receive and Parse
        # ---------------------------------------------------------------------
        try:
            if isinstance(raw_payload, (bytes, bytearray)):
                payload_str = raw_payload.decode("utf-8")
            else:
                payload_str = str(raw_payload)
            msg = json.loads(payload_str)
            if not isinstance(msg, dict):
                raise ValueError("Payload must be a JSON object")
        except Exception as exc:
            ev = ids.make_event(
                ts_detect=now,
                ts_msg=None,
                device=None,
                class_name="TAMPERED_MESSAGE",
                action="rejected",
                severity=3,
                detail=f"Malformed JSON payload: {exc}"
            )
            storage.insert_event(ev, self.db_path)
            return Result(accepted=False, usable=False, events=[ev])

        # ---------------------------------------------------------------------
        # Step 2: Authenticate Device
        # ---------------------------------------------------------------------
        # Extract dev from topic: irrigation/<dev>/telemetry or events
        topic_parts = raw_topic.split("/")
        topic_dev = topic_parts[1] if len(topic_parts) >= 2 else ""
        payload_dev = str(msg.get("dev", ""))

        state = self.get_or_create_state(payload_dev)

        # Check if already locked out
        if state.lockout_until > now:
            ev = ids.make_event(
                ts_detect=now,
                ts_msg=msg.get("ts"),
                device=payload_dev,
                class_name="UNKNOWN_DEVICE",
                action="rejected",
                severity=3,
                detail=f"Device {payload_dev} is quarantined until {state.lockout_until:.0f}"
            )
            storage.insert_event(ev, self.db_path)
            return Result(accepted=False, usable=False, events=[ev])

        auth_events = ids.check_unknown_device(payload_dev, topic_dev, cfg, ts_detect=now, ts_msg=msg.get("ts"))
        if auth_events:
            for ev in auth_events:
                storage.insert_event(ev, self.db_path)
            self._check_lockout_triggers(state, now)
            return Result(accepted=False, usable=False, events=auth_events)

        # ---------------------------------------------------------------------
        # Step 3: Verify Cryptographic Integrity (HMAC-SHA256)
        # ---------------------------------------------------------------------
        key = cfg.load_device_key(payload_dev)
        if not key or not security.verify(key, msg):
            ev = ids.make_event(
                ts_detect=now,
                ts_msg=msg.get("ts"),
                device=payload_dev,
                class_name="TAMPERED_MESSAGE",
                action="rejected",
                severity=3,
                detail="HMAC verification failed"
            )
            storage.insert_event(ev, self.db_path)
            lockout_ev = self._check_lockout_triggers(state, now)
            if lockout_ev:
                events.append(lockout_ev)
            events.append(ev)
            return Result(accepted=False, usable=False, events=events)

        # ---------------------------------------------------------------------
        # Step 4: Check Timestamp Freshness and Sequence Monotonicity
        # ---------------------------------------------------------------------
        fresh_win = int(cfg.get("timing", "freshness_window_s") or 30)
        buf_win = int(cfg.get("timing", "buffered_window_s") or 3600)
        fresh_ok, reason = security.check_fresh_and_ordered(
            state.last_boot, state.last_seq, msg, now, fresh_win, buf_win
        )

        if not fresh_ok:
            ev = ids.make_event(
                ts_detect=now,
                ts_msg=msg.get("ts"),
                device=payload_dev,
                class_name="REPLAY",
                action="rejected",
                severity=3,
                detail=f"Anti-replay check failed: {reason} (boot={msg.get('boot')}, seq={msg.get('seq')}, ts={msg.get('ts')})"
            )
            storage.insert_event(ev, self.db_path)
            lockout_ev = self._check_lockout_triggers(state, now)
            if lockout_ev:
                events.append(lockout_ev)
            events.append(ev)
            return Result(accepted=False, usable=False, events=events)

        # Passed steps 2-4: Message is formally accepted
        state.last_boot = int(msg["boot"])
        state.last_seq = int(msg["seq"])
        state.last_seen = now
        state.online = True

        # ---------------------------------------------------------------------
        # Step 5: Validate Sensor Values
        # ---------------------------------------------------------------------
        raw_soil = msg.get("soil", 0)
        soil_pct = cfg.soil_raw_to_pct(raw_soil)
        temp_c = float(msg.get("temp", 0)) / 10.0
        hum_pct = float(msg.get("hum", 0)) / 10.0
        lux = float(msg.get("lux", 0))
        lvl_mm = float(msg.get("lvl", 0))
        raw_flags = int(msg.get("flags", 0))

        engineering_readings = {
            "soil_pct": soil_pct,
            "temp_c": temp_c,
            "hum_pct": hum_pct,
            "lux": lux,
            "lvl_mm": lvl_mm,
            "ts": float(msg["ts"])
        }

        limits = cfg.get("limits") or {}
        val_events = ids.check_abnormal_value(
            engineering_readings, limits, raw_flags=raw_flags,
            ts_detect=now, ts_msg=msg["ts"], device=payload_dev
        )
        for ev in val_events:
            storage.insert_event(ev, self.db_path)
            events.append(ev)

        # ---------------------------------------------------------------------
        # Step 6: Detect Abnormal Behaviour (Rate-of-change & Stuck sensor)
        # ---------------------------------------------------------------------
        rate_limits = cfg.get("rate_limits_per_min") or {}
        pump_recently = (now - state.last_pump_start) < 60.0

        if state.recent_readings:
            prev_reading = state.recent_readings[-1]
            elapsed_min = (engineering_readings["ts"] - prev_reading.get("ts", engineering_readings["ts"])) / 60.0
            if elapsed_min <= 0:
                elapsed_min = float(cfg.get("timing", "report_interval_s") or 10.0) / 60.0
            roc_events = ids.check_rate_of_change(
                engineering_readings, prev_reading, elapsed_min, rate_limits,
                pump_recently_active=pump_recently, ts_detect=now, ts_msg=msg["ts"], device=payload_dev
            )
            for ev in roc_events:
                storage.insert_event(ev, self.db_path)
                events.append(ev)

        # Stuck sensor check
        stuck_samples = int(cfg.get("stuck_samples") or 30)
        stuck_events = ids.check_stuck_sensor(
            list(state.recent_readings) + [engineering_readings],
            stuck_samples=stuck_samples, ts_detect=now, device=payload_dev
        )
        for ev in stuck_events:
            storage.insert_event(ev, self.db_path)
            events.append(ev)

        # Determine data usability
        usable = (len(events) == 0) and (int(msg.get("buf", 0)) == 0)
        if not usable:
            state.security_flag = True

        # ---------------------------------------------------------------------
        # Step 7: Update Environmental State
        # ---------------------------------------------------------------------
        if usable:
            state.recent_readings.append(engineering_readings)
            state.security_flag = False

        # ---------------------------------------------------------------------
        # Step 8-10: Irrigation Evaluation, Safety Check, Authorise Command
        # ---------------------------------------------------------------------
        cmd_dict: Optional[Dict[str, Any]] = None
        dec_result: Dict[str, Any] = {"action": "no_action", "dur": 0, "reason": "buffered_data" if msg.get("buf") else "flagged_data"}

        if int(msg.get("buf", 0)) == 0:  # Buffered messages never trigger pump
            dec_result = decision.evaluate(
                readings=engineering_readings if usable else {},
                now=now,
                last_pump_start=state.last_pump_start,
                pulses_last_hour=state.pulses_last_hour,
                watering_in_progress=state.watering_in_progress,
                recent_readings=list(state.recent_readings),
                security_flag=state.security_flag,
                is_locked_out=(state.lockout_until > now)
            )

            state.watering_in_progress = dec_result.get("watering_in_progress", False)

            if dec_result["action"] == "pump_on":
                dur = int(dec_result["dur"])
                cmd_key = cfg.load_cmd_key(payload_dev)
                cid = storage.get_next_cmd_id(self.db_path)
                cmd_dict = {
                    "v": 1,
                    "dev": payload_dev,
                    "cid": cid,
                    "ts": int(now),
                    "cmd": "pump_on",
                    "dur": dur
                }
                if cmd_key:
                    cmd_dict["mac"] = security.cmd_sign(cmd_key, cmd_dict)
                self.sent_cmd_ids.add(cid)
                state.last_cmd_id = cid
                state.last_pump_start = now
                state.pulses_last_hour.append(now)

                flow_rate = float(cfg.get("pump", "flow_ml_per_s") or 2.0)
                storage.insert_pump_event(
                    ts=now,
                    device=payload_dev,
                    cmd="pump_on",
                    dur_s=dur,
                    volume_ml_est=dur * flow_rate,
                    source="central",
                    db_path=self.db_path
                )

        # ---------------------------------------------------------------------
        # Step 11: Record
        # ---------------------------------------------------------------------
        storage.insert_reading(
            ts=engineering_readings["ts"],
            device=payload_dev,
            soil_pct=soil_pct,
            temp_c=temp_c,
            hum_pct=hum_pct,
            lux=lux,
            lvl_mm=lvl_mm,
            usable=1 if usable else 0,
            db_path=self.db_path
        )
        storage.insert_decision(
            ts=now,
            device=payload_dev,
            mode=cfg.get("decision", "mode") or "multi",
            action=dec_result["action"],
            reason=dec_result["reason"],
            db_path=self.db_path
        )
        storage.save_device_state(
            device=payload_dev,
            last_boot=state.last_boot,
            last_seq=state.last_seq,
            last_seen=state.last_seen,
            last_cmd_id=state.last_cmd_id,
            db_path=self.db_path
        )

        # ---------------------------------------------------------------------
        # Step 12: Prepare Cloud Dashboard Telemetry Payload
        # ---------------------------------------------------------------------
        dashboard_telemetry = {
            "soil_pct": round(soil_pct, 1),
            "temp_c": round(temp_c, 1),
            "hum_pct": round(hum_pct, 1),
            "lux": round(lux, 1),
            "lvl_mm": round(lvl_mm, 1),
            "pump_on": 1 if cmd_dict else 0,
            "last_decision": dec_result["action"],
            "alert_count": len(events),
            "last_alert": events[-1]["class"] if events else ""
        }

        return Result(
            accepted=True,
            usable=usable,
            events=events,
            command=cmd_dict,
            dashboard_telemetry=dashboard_telemetry
        )

    def process_cmd(self, raw_topic: str, raw_payload: Any, now: Optional[float] = None) -> List[Dict[str, Any]]:
        """Verify command messages seen on the cmd topic to catch unauthorised commands."""
        now = now if now is not None else time.time()
        events = []
        try:
            if isinstance(raw_payload, (bytes, bytearray)):
                payload_str = raw_payload.decode("utf-8")
            else:
                payload_str = str(raw_payload)
            msg = json.loads(payload_str)
            cid = int(msg.get("cid", 0))
            dev = str(msg.get("dev", ""))

            cmd_key = cfg.load_cmd_key(dev)
            mac_valid = security.cmd_verify(cmd_key, msg) if cmd_key else False

            if cid not in self.sent_cmd_ids or not mac_valid:
                ev = ids.make_event(
                    ts_detect=now,
                    ts_msg=msg.get("ts"),
                    device=dev,
                    class_name="UNAUTHORISED_COMMAND",
                    action="rejected",
                    severity=3,
                    detail=f"Unauthorised command detected: cid={cid}, mac_valid={mac_valid}"
                )
                storage.insert_event(ev, self.db_path)
                events.append(ev)
        except Exception as exc:
            ev = ids.make_event(
                ts_detect=now,
                ts_msg=None,
                device=None,
                class_name="UNAUTHORISED_COMMAND",
                action="rejected",
                severity=3,
                detail=f"Malformed command payload: {exc}"
            )
            storage.insert_event(ev, self.db_path)
            events.append(ev)
        return events

    def process_ack(self, raw_topic: str, raw_payload: Any, now: Optional[float] = None) -> Optional[Dict[str, Any]]:
        """Process pump command acks from devices."""
        now = now if now is not None else time.time()
        try:
            if isinstance(raw_payload, (bytes, bytearray)):
                payload_str = raw_payload.decode("utf-8")
            else:
                payload_str = str(raw_payload)
            msg = json.loads(payload_str)
            dev = str(msg.get("dev", ""))
            key = cfg.load_device_key(dev)
            if key and security.ack_verify(key, msg):
                result_code = int(msg.get("result", 0))
                logger.info("Device %s acked command cid=%s with result=%d", dev, msg.get("cid"), result_code)
                return msg
            else:
                ev = ids.make_event(
                    ts_detect=now,
                    ts_msg=msg.get("ts"),
                    device=dev,
                    class_name="TAMPERED_MESSAGE",
                    action="rejected",
                    severity=3,
                    detail="Invalid MAC on ack message"
                )
                storage.insert_event(ev, self.db_path)
        except Exception as exc:
            logger.error("Failed to parse ack payload: %s", exc)
        return None
