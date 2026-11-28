"""Simple, single-threshold irrigation decision engine.

Matches the reduced project scope:
- Controls irrigation purely based on calibrated soil moisture threshold.
- Temperature, humidity, and light readings are monitored and reported only.
- Evaluates start threshold (<30%) and stop threshold (>=40%).
- Enforces bounded pulse duration and runtime safety.
"""

from typing import Any, Dict, Optional
from central.cfg import cfg


def evaluate_decision(
    soil_pct: float,
    current_pump_state: int = 0,
    dry_threshold: Optional[float] = None,
    wet_target: Optional[float] = None,
    pulse_duration_s: Optional[int] = None
) -> Dict[str, Any]:
    """Evaluate whether irrigation should be activated or stopped.

    Args:
        soil_pct: Current calibrated soil moisture percentage (0.0 to 100.0).
        current_pump_state: 1 if pump is currently running, 0 if idle.
        dry_threshold: Soil moisture percentage below which watering triggers.
        wet_target: Target moisture percentage at which watering is sufficient.
        pulse_duration_s: Configured bounded pulse runtime in seconds.

    Returns:
        Dictionary containing:
        - action: "pump_on" or "no_action"
        - dur: Duration in seconds to run the pump (if pump_on)
        - reason: Plain-language explanation for the decision
    """
    threshold_on = dry_threshold if dry_threshold is not None else float(cfg.get("decision", "soil_dry_threshold_pct", 30.0))
    threshold_off = wet_target if wet_target is not None else float(cfg.get("decision", "soil_wet_target_pct", 40.0))
    duration = pulse_duration_s if pulse_duration_s is not None else int(cfg.get("decision", "pulse_duration_s", 3))
    max_runtime = int(cfg.get("pump", "max_runtime_s", 5))

    # Clamp duration to safety ceiling
    bounded_duration = min(duration, max_runtime)

    # 1. If currently pumping and soil has reached wet target threshold -> stop
    if current_pump_state == 1 and soil_pct >= threshold_off:
        return {
            "action": "no_action",
            "dur": 0,
            "reason": f"Target soil moisture reached ({soil_pct:.1f}% >= {threshold_off:.1f}%)"
        }

    # 2. If soil moisture is below the dry trigger threshold -> request irrigation
    if soil_pct < threshold_on:
        return {
            "action": "pump_on",
            "dur": bounded_duration,
            "reason": f"Soil moisture below threshold ({soil_pct:.1f}% < {threshold_on:.1f}%)"
        }

    # 3. Moisture is adequate
    return {
        "action": "no_action",
        "dur": 0,
        "reason": f"Soil moisture adequate ({soil_pct:.1f}% >= {threshold_on:.1f}%)"
    }
