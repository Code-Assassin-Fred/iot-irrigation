"""Irrigation decision engine for the IoT Smart Irrigation System.

Implements two modes:
1. Multi-parameter mode (default):
   - Dynamic threshold adjustment based on ambient temperature, humidity, and sunlight
   - Short-term trend evaluation (least-squares slope)
   - Reservoir level check (dry-run prevention)
   - Soak timing and hourly rate limits
   - Hysteresis (soil_on_pct vs soil_off_pct)
2. Baseline mode:
   - Conventional single threshold on soil moisture (soil_on_pct)
   - Same basic safety limits for a fair, objective comparison

Does NOT mutate device state directly; returns a decision dictionary.
"""

from typing import Any, Dict, List, Optional
from central.cfg import cfg


def compute_trend(recent_readings: List[Dict[str, float]], window_samples: int = 6) -> float:
    """Calculate least-squares slope of soil moisture (% per minute).

    recent_readings: list of dicts containing 'soil_pct' and 'ts' (in chronological order).
    """
    if len(recent_readings) < 2:
        return 0.0

    samples = recent_readings[-window_samples:]
    if len(samples) < 2:
        return 0.0

    t0 = samples[0].get("ts", 0.0)
    xs = [(s.get("ts", 0.0) - t0) / 60.0 for s in samples]  # in minutes
    ys = [s.get("soil_pct", 0.0) for s in samples]

    n = len(xs)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n

    denom = sum((x - mean_x) ** 2 for x in xs)
    if denom == 0:
        return 0.0

    numer = sum((xs[i] - mean_x) * (ys[i] - mean_y) for i in range(n))
    return numer / denom


def evaluate(
    readings: Dict[str, float],
    now: float,
    last_pump_start: float,
    pulses_last_hour: List[float],
    watering_in_progress: bool,
    recent_readings: List[Dict[str, float]],
    security_flag: bool = False,
    is_locked_out: bool = False,
    mode: Optional[str] = None
) -> Dict[str, Any]:
    """Evaluate whether irrigation is required and safe.

    Returns:
        {
            "action": "pump_on" | "no_action",
            "dur": int (seconds, pulse length),
            "reason": str,
            "watering_in_progress": bool,
            "mode": str
        }
    """
    active_mode = mode or cfg.get("decision", "mode") or "multi"
    pulse_s = int(cfg.get("decision", "pulse_s") or 3)
    soak_s = int(cfg.get("decision", "soak_s") or 60)
    max_pulses_per_hour = int(cfg.get("decision", "max_pulses_per_hour") or 6)
    soil_on_pct = float(cfg.get("decision", "soil_on_pct") or 30.0)
    soil_off_pct = float(cfg.get("decision", "soil_off_pct") or 40.0)
    low_water_lvl_mm = float(cfg.get("decision", "low_water_lvl_mm") or 250.0)

    # 1. Security / State gate
    if is_locked_out:
        return {
            "action": "no_action",
            "dur": 0,
            "reason": "device_locked_out",
            "watering_in_progress": watering_in_progress,
            "mode": active_mode
        }

    if security_flag:
        return {
            "action": "no_action",
            "dur": 0,
            "reason": "security_flag_active",
            "watering_in_progress": watering_in_progress,
            "mode": active_mode
        }

    if not readings or "soil_pct" not in readings:
        return {
            "action": "no_action",
            "dur": 0,
            "reason": "no_usable_data",
            "watering_in_progress": watering_in_progress,
            "mode": active_mode
        }

    soil_pct = readings["soil_pct"]
    lvl_mm = readings.get("lvl_mm", 0.0)

    # 2. Reservoir Safety (Dry-run protection)
    if lvl_mm >= low_water_lvl_mm:
        return {
            "action": "no_action",
            "dur": 0,
            "reason": f"reservoir_low (lvl={lvl_mm:.1f}mm >= {low_water_lvl_mm:.1f}mm)",
            "watering_in_progress": False,
            "mode": active_mode
        }

    # 3. Soak time check
    if last_pump_start > 0 and (now - last_pump_start) < soak_s:
        return {
            "action": "no_action",
            "dur": 0,
            "reason": f"soaking ({int(now - last_pump_start)}s < {soak_s}s)",
            "watering_in_progress": watering_in_progress,
            "mode": active_mode
        }

    # 4. Hourly rate limit check
    recent_hour = [t for t in pulses_last_hour if now - t < 3600.0]
    if len(recent_hour) >= max_pulses_per_hour:
        return {
            "action": "no_action",
            "dur": 0,
            "reason": f"rate_limit ({len(recent_hour)} pulses in past hour >= {max_pulses_per_hour})",
            "watering_in_progress": watering_in_progress,
            "mode": active_mode
        }

    # =========================================================================
    # Baseline Mode: Simple threshold on soil_on_pct only
    # =========================================================================
    if active_mode == "baseline":
        if watering_in_progress and soil_pct >= soil_off_pct:
            return {
                "action": "no_action",
                "dur": 0,
                "reason": f"target_reached ({soil_pct:.1f}% >= {soil_off_pct:.1f}%)",
                "watering_in_progress": False,
                "mode": active_mode
            }

        if soil_pct <= soil_on_pct or (watering_in_progress and soil_pct < soil_off_pct):
            return {
                "action": "pump_on",
                "dur": pulse_s,
                "reason": f"baseline_soil_low ({soil_pct:.1f}% <= {soil_on_pct:.1f}%)",
                "watering_in_progress": True,
                "mode": active_mode
            }

        return {
            "action": "no_action",
            "dur": 0,
            "reason": f"moisture_adequate ({soil_pct:.1f}% > {soil_on_pct:.1f}%)",
            "watering_in_progress": False,
            "mode": active_mode
        }

    # =========================================================================
    # Multi-parameter Mode
    # =========================================================================
    temp_c = readings.get("temp_c", 20.0)
    hum_pct = readings.get("hum_pct", 50.0)
    lux = readings.get("lux", 0.0)

    hot_temp = float(cfg.get("decision", "hot_temp_c") or 30.0)
    dry_hum = float(cfg.get("decision", "dry_hum_pct") or 40.0)
    humid_hum = float(cfg.get("decision", "humid_hum_pct") or 80.0)
    bright_lux = float(cfg.get("decision", "bright_lux") or 20000.0)
    trend_samples = int(cfg.get("decision", "trend_window_samples") or 6)
    rising_limit = float(cfg.get("decision", "rising_trend_pct_per_min") or 0.5)

    # Calculate adjusted start threshold
    start_thresh = soil_on_pct
    if temp_c >= hot_temp:
        start_thresh += 5.0
    if hum_pct <= dry_hum:
        start_thresh += 3.0
    if hum_pct >= humid_hum:
        start_thresh -= 3.0
    if lux >= bright_lux:
        start_thresh += 2.0

    # 5. Trend check
    trend = compute_trend(recent_readings, trend_samples)
    if trend > rising_limit:
        return {
            "action": "no_action",
            "dur": 0,
            "reason": f"trend_rising ({trend:.2f}%/min > {rising_limit:.2f}%/min)",
            "watering_in_progress": watering_in_progress,
            "mode": active_mode
        }

    # 6. Check if target moisture reached
    if watering_in_progress and soil_pct >= soil_off_pct:
        return {
            "action": "no_action",
            "dur": 0,
            "reason": f"target_reached ({soil_pct:.1f}% >= {soil_off_pct:.1f}%)",
            "watering_in_progress": False,
            "mode": active_mode
        }

    # 7. Decide irrigation
    if soil_pct <= start_thresh or (watering_in_progress and soil_pct < soil_off_pct):
        return {
            "action": "pump_on",
            "dur": pulse_s,
            "reason": f"soil_dry ({soil_pct:.1f}% <= threshold {start_thresh:.1f}%)",
            "watering_in_progress": True,
            "mode": active_mode
        }

    return {
        "action": "no_action",
        "dur": 0,
        "reason": f"moisture_adequate ({soil_pct:.1f}% > {start_thresh:.1f}%)",
        "watering_in_progress": False,
        "mode": active_mode
    }
