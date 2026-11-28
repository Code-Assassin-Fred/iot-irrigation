"""Central data processing and validation pipeline (Reduced Scope).

Implements the simplified control loop:
1. Receive: parse telemetry JSON from ESP32.
2. Validate: check message structure and verify sensor readings are within physical ranges.
   Rejects malformed or out-of-range data (Test T6).
3. Decide: apply single soil moisture threshold (<30% start, 40% stop) via central.decision.
4. Command: if irrigation is required, format a safe bounded pump-on command (<=5s).
5. Record: save validated readings and pump actions.
6. Report: forward validated readings and pump state to ThingsBoard.
"""

from dataclasses import dataclass
import json
import logging
import time
from typing import Any, Dict, Optional

from central.cfg import cfg
from central import decision, storage

logger = logging.getLogger("central.pipeline")


@dataclass
class ValidationResult:
    is_valid: bool
    reason: str
    cleaned_data: Optional[Dict[str, Any]] = None


@dataclass
class PipelineResult:
    accepted: bool
    validation: ValidationResult
    decision: Dict[str, Any]
    command: Optional[Dict[str, Any]] = None
    dashboard_payload: Optional[Dict[str, Any]] = None


def validate_telemetry(payload_raw: Any) -> ValidationResult:
    """Validate telemetry message format and physical sensor ranges (Test T6)."""
    # 1. Parse JSON
    try:
        if isinstance(payload_raw, dict):
            data = payload_raw
        elif isinstance(payload_raw, (bytes, bytearray)):
            text = payload_raw.decode("utf-8")
            data = json.loads(text)
        else:
            data = json.loads(str(payload_raw))
        if not isinstance(data, dict):
            return ValidationResult(is_valid=False, reason="Payload is not a valid JSON object")
    except Exception as exc:
        return ValidationResult(is_valid=False, reason=f"JSON parse error: {exc}")

    # 2. Extract Soil Moisture (accept direct soil_pct or raw soil ADC)
    soil_pct = None
    if "soil_pct" in data:
        try:
            soil_pct = float(data["soil_pct"])
        except (ValueError, TypeError):
            return ValidationResult(is_valid=False, reason="Invalid soil_pct data type")
    elif "soil" in data:
        try:
            soil_pct = cfg.soil_raw_to_pct(data["soil"])
        except Exception:
            return ValidationResult(is_valid=False, reason="Failed to convert raw soil ADC")
    else:
        return ValidationResult(is_valid=False, reason="Missing soil moisture field in telemetry")

    # Range check on soil moisture (0.0 to 100.0%)
    soil_limits = cfg.get("limits", "soil_pct", {"min": 0.0, "max": 100.0})
    if soil_pct < soil_limits.get("min", 0.0) or soil_pct > soil_limits.get("max", 100.0):
        return ValidationResult(
            is_valid=False,
            reason=f"Soil moisture {soil_pct:.1f}% out of acceptable range [{soil_limits.get('min')}, {soil_limits.get('max')}]"
        )

    # 3. Extract and range-check monitoring sensors (temperature, humidity, light)
    temp_c = None
    if "temp_c" in data:
        try:
            temp_c = float(data["temp_c"])
            temp_limits = cfg.get("limits", "temp_c", {"min": -10.0, "max": 60.0})
            if temp_c < temp_limits.get("min", -10.0) or temp_c > temp_limits.get("max", 60.0):
                return ValidationResult(is_valid=False, reason=f"Temperature {temp_c:.1f}C out of range")
        except (ValueError, TypeError):
            return ValidationResult(is_valid=False, reason="Invalid temp_c data type")
    elif "temp" in data:
        temp_c = float(data["temp"]) / 10.0

    hum_pct = None
    if "hum_pct" in data:
        try:
            hum_pct = float(data["hum_pct"])
            hum_limits = cfg.get("limits", "hum_pct", {"min": 0.0, "max": 100.0})
            if hum_pct < hum_limits.get("min", 0.0) or hum_pct > hum_limits.get("max", 100.0):
                return ValidationResult(is_valid=False, reason=f"Humidity {hum_pct:.1f}% out of range")
        except (ValueError, TypeError):
            return ValidationResult(is_valid=False, reason="Invalid hum_pct data type")
    elif "hum" in data:
        hum_pct = float(data["hum"]) / 10.0

    lux = None
    if "lux" in data:
        try:
            lux = float(data["lux"])
        except (ValueError, TypeError):
            pass
    elif "ldr" in data:
        try:
            lux = float(data["ldr"])
        except (ValueError, TypeError):
            pass

    pump_state = int(data.get("pump", 0))

    cleaned = {
        "dev": str(data.get("dev", "esp32-irrigation")),
        "soil_pct": round(soil_pct, 1),
        "temp_c": round(temp_c, 1) if temp_c is not None else 22.0,
        "hum_pct": round(hum_pct, 1) if hum_pct is not None else 50.0,
        "lux": round(lux, 1) if lux is not None else 500.0,
        "pump": pump_state,
        "ts": float(data.get("ts", time.time()))
    }
    return ValidationResult(is_valid=True, reason="Valid reading", cleaned_data=cleaned)


class IrrigationPipeline:
    """Central processing pipeline."""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path
        storage.init_db(self.db_path)
        self.last_pump_activation = 0.0
        self.current_pump_state = 0

    def process_telemetry(self, raw_payload: Any, now: Optional[float] = None) -> PipelineResult:
        """Process an incoming telemetry message from the ESP32."""
        current_time = now if now is not None else time.time()

        # 1. Validate Input (Test T6)
        val = validate_telemetry(raw_payload)
        if not val.is_valid or not val.cleaned_data:
            logger.warning("[INPUT VALIDATION REJECTED] %s", val.reason)
            storage.insert_event({
                "ts_detect": current_time,
                "ts_msg": current_time,
                "device": "esp32-irrigation",
                "class": "INVALID_INPUT",
                "action": "rejected",
                "severity": 2,
                "detail": val.reason
            }, self.db_path)
            return PipelineResult(
                accepted=False,
                validation=val,
                decision={"action": "no_action", "reason": val.reason}
            )

        data = val.cleaned_data
        self.current_pump_state = data["pump"]

        # 2. Decision Logic (Test T2)
        dec = decision.evaluate_decision(
            soil_pct=data["soil_pct"],
            current_pump_state=self.current_pump_state
        )

        cmd = None
        if dec["action"] == "pump_on":
            duration = min(int(dec["dur"]), int(cfg.get("pump", "max_runtime_s", 5)))
            cmd = {
                "cmd": "pump_on",
                "dur": duration
            }
            self.last_pump_activation = current_time
            self.current_pump_state = 1
            storage.insert_pump_event(
                ts=current_time,
                device=data["dev"],
                cmd="pump_on",
                dur_s=duration,
                volume_ml_est=duration * float(cfg.get("pump", "flow_ml_per_s", 2.0)),
                source="central_decision",
                db_path=self.db_path
            )

        # 3. Store Validated Reading
        storage.insert_reading(
            ts=data["ts"],
            device=data["dev"],
            soil_pct=data["soil_pct"],
            temp_c=data["temp_c"],
            hum_pct=data["hum_pct"],
            lux=data["lux"],
            lvl_mm=0.0,
            usable=1,
            db_path=self.db_path
        )
        storage.insert_decision(
            ts=current_time,
            device=data["dev"],
            mode="single_threshold",
            action=dec["action"],
            reason=dec["reason"],
            db_path=self.db_path
        )

        # 4. Prepare Cloud Dashboard Telemetry (Test T5)
        dashboard_data = {
            "soil_pct": data["soil_pct"],
            "temp_c": data["temp_c"],
            "hum_pct": data["hum_pct"],
            "lux": data["lux"],
            "pump_status": 1 if cmd else self.current_pump_state,
            "decision": dec["action"],
            "status": "normal"
        }

        return PipelineResult(
            accepted=True,
            validation=val,
            decision=dec,
            command=cmd,
            dashboard_payload=dashboard_data
        )


# Backward compatibility alias
Pipeline = IrrigationPipeline
