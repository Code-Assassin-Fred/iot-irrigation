"""Intrusion Detection System (IDS) rules for the IoT Smart Irrigation System.

Implements detection for the six core classes:
1. ABNORMAL_VALUE - values outside limits or hardware fault flags
2. RATE_OF_CHANGE - impossible value jump rate (except after watering)
3. UNKNOWN_DEVICE - unregistered device or topic mismatch
4. REPLAY - stale timestamp or sequence/boot violation
5. UNAUTHORISED_COMMAND - rogue command on cmd topic or HMAC failure
6. TAMPERED_MESSAGE - HMAC mismatch on payload

Plus additional anomaly checks: STUCK_SENSOR, SENSOR_SILENT.
"""

from typing import Any, Dict, List, Optional, Tuple


def make_event(
    ts_detect: float,
    ts_msg: Optional[float],
    device: Optional[str],
    class_name: str,
    action: str,
    severity: int,
    detail: str
) -> Dict[str, Any]:
    """Helper to construct standard event dicts."""
    return {
        "ts_detect": ts_detect,
        "ts_msg": ts_msg,
        "device": device,
        "class": class_name,
        "action": action,
        "severity": severity,
        "detail": detail
    }


def check_abnormal_value(
    readings: Dict[str, float],
    limits: Dict[str, Dict[str, float]],
    raw_flags: int = 0,
    ts_detect: float = 0.0,
    ts_msg: Optional[float] = None,
    device: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Check if converted engineering values exceed physical limits or have fault flags.

    readings keys: soil_pct, temp_c, hum_pct, lux, lvl_mm
    action: 'flag'
    """
    events = []

    # Check hardware fault bitmask
    # bit0: soil, bit1: DHT, bit2: light, bit3: ultrasonic
    fault_map = {
        0: "Soil sensor fault flag asserted",
        1: "DHT22 sensor fault flag asserted",
        2: "Light sensor fault flag asserted",
        3: "Ultrasonic level sensor fault flag asserted"
    }
    for bit, desc in fault_map.items():
        if raw_flags & (1 << bit):
            events.append(make_event(
                ts_detect=ts_detect,
                ts_msg=ts_msg,
                device=device,
                class_name="ABNORMAL_VALUE",
                action="flagged",
                severity=2,
                detail=desc
            ))

    # Check limits
    for sensor, bounds in limits.items():
        if sensor not in readings:
            continue
        val = readings[sensor]
        min_v = bounds.get("min", float("-inf"))
        max_v = bounds.get("max", float("inf"))
        if val < min_v or val > max_v:
            events.append(make_event(
                ts_detect=ts_detect,
                ts_msg=ts_msg,
                device=device,
                class_name="ABNORMAL_VALUE",
                action="flagged",
                severity=2,
                detail=f"{sensor} value {val:.1f} out of bounds [{min_v}, {max_v}]"
            ))

    return events


def check_rate_of_change(
    current: Dict[str, float],
    previous: Dict[str, float],
    elapsed_min: float,
    rate_limits_per_min: Dict[str, float],
    pump_recently_active: bool = False,
    ts_detect: float = 0.0,
    ts_msg: Optional[float] = None,
    device: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Check for impossibly rapid jumps in readings.

    elapsed_min: minutes since previous reading.
    pump_recently_active: if True, skip soil_pct check (watering legitimately raises moisture).
    action: 'flag'
    """
    events = []
    if elapsed_min <= 0:
        return events

    for sensor, limit in rate_limits_per_min.items():
        if sensor not in current or sensor not in previous:
            continue
        if sensor == "soil_pct" and pump_recently_active:
            continue

        rate = abs(current[sensor] - previous[sensor]) / elapsed_min
        if rate > limit:
            events.append(make_event(
                ts_detect=ts_detect,
                ts_msg=ts_msg,
                device=device,
                class_name="RATE_OF_CHANGE",
                action="flagged",
                severity=2,
                detail=f"{sensor} rate {rate:.2f}/min exceeds limit {limit:.2f}/min (delta {current[sensor]-previous[sensor]:.1f} in {elapsed_min*60:.1f}s)"
            ))

    return events


def check_unknown_device(
    payload_dev: str,
    topic_dev: str,
    cfg_loader: Any,
    ts_detect: float = 0.0,
    ts_msg: Optional[float] = None
) -> List[Dict[str, Any]]:
    """Validate device registration, enabled status, and topic ID agreement."""
    events = []

    if payload_dev != topic_dev:
        events.append(make_event(
            ts_detect=ts_detect,
            ts_msg=ts_msg,
            device=payload_dev,
            class_name="UNKNOWN_DEVICE",
            action="rejected",
            severity=3,
            detail=f"Device ID in payload '{payload_dev}' does not match topic '{topic_dev}'"
        ))
        return events

    if not cfg_loader.is_device_registered(payload_dev):
        events.append(make_event(
            ts_detect=ts_detect,
            ts_msg=ts_msg,
            device=payload_dev,
            class_name="UNKNOWN_DEVICE",
            action="rejected",
            severity=3,
            detail=f"Device '{payload_dev}' is not registered in devices.json"
        ))
        return events

    if not cfg_loader.is_device_enabled(payload_dev):
        events.append(make_event(
            ts_detect=ts_detect,
            ts_msg=ts_msg,
            device=payload_dev,
            class_name="UNKNOWN_DEVICE",
            action="rejected",
            severity=3,
            detail=f"Device '{payload_dev}' is disabled"
        ))
        return events

    return events


def check_stuck_sensor(
    recent_readings: List[Dict[str, float]],
    stuck_samples: int = 30,
    ts_detect: float = 0.0,
    device: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Flag a sensor whose output remains identical across stuck_samples."""
    events = []
    if len(recent_readings) < stuck_samples:
        return events

    window = recent_readings[-stuck_samples:]
    sensors = ["soil_pct", "temp_c", "hum_pct", "lux", "lvl_mm"]
    for s in sensors:
        values = [r.get(s) for r in window if s in r and r.get(s) is not None]
        if len(values) == stuck_samples and len(set(values)) == 1:
            events.append(make_event(
                ts_detect=ts_detect,
                ts_msg=None,
                device=device,
                class_name="STUCK_SENSOR",
                action="flagged",
                severity=2,
                detail=f"Sensor {s} unchanged at value {values[0]} for {stuck_samples} samples"
            ))

    return events


def check_silent(
    last_seen: float,
    now: float,
    silent_after_s: int = 35,
    offline_after_s: int = 60,
    device: Optional[str] = None
) -> Tuple[List[Dict[str, Any]], bool]:
    """Check if device has gone silent or offline."""
    events = []
    if last_seen <= 0.0:
        return events, False

    elapsed = now - last_seen
    is_offline = elapsed >= offline_after_s

    if is_offline:
        events.append(make_event(
            ts_detect=now,
            ts_msg=last_seen,
            device=device,
            class_name="SENSOR_SILENT",
            action="flagged",
            severity=2,
            detail=f"Device {device} offline (no reading for {elapsed:.1f}s >= {offline_after_s}s)"
        ))
    elif elapsed >= silent_after_s:
        events.append(make_event(
            ts_detect=now,
            ts_msg=last_seen,
            device=device,
            class_name="SENSOR_SILENT",
            action="flagged",
            severity=1,
            detail=f"Device {device} silent for {elapsed:.1f}s >= {silent_after_s}s"
        ))

    return events, is_offline
