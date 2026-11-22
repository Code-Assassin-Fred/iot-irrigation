"""Comparative evaluation: Multi-parameter Decision Engine vs Baseline Threshold.

Runs identical scenario conditions through both decision modes and records
comparative decisions and water volume estimates.
"""

import json
import os
import sys
from typing import Any, Dict, List

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

from central.cfg import cfg
from central import decision
from tools.sim_device.scenarios import SCENARIOS
OUT_JSON = os.path.join(BASE, "docs", "test-results", "comparison.json")


def run_comparison() -> List[Dict[str, Any]]:
    results = []
    pulse_s = float(cfg.get("decision", "pulse_s") or 3.0)
    flow_rate = float(cfg.get("pump", "flow_ml_per_s") or 2.0)
    pulse_vol_ml = pulse_s * flow_rate

    print("=" * 80)
    print("DECISION ENGINE COMPARISON: MULTI-PARAMETER VS BASELINE")
    print("=" * 80)
    print(f"{'Scenario':<16} | {'Soil %':<7} | {'Temp C':<7} | {'Hum %':<6} | {'Multi Action':<14} | {'Base Action':<14}")
    print("-" * 80)

    for name, cond in SCENARIOS.items():
        readings = {
            "soil_pct": float(cond["soil_pct"]),
            "temp_c": float(cond["temp_c"]),
            "hum_pct": float(cond["hum_pct"]),
            "lux": float(cond["lux"]),
            "lvl_mm": float(cond["lvl_mm"])
        }

        # Multi-parameter mode
        dec_multi = decision.evaluate(
            readings=readings,
            now=1000.0,
            last_pump_start=0.0,
            pulses_last_hour=[],
            watering_in_progress=False,
            recent_readings=[],
            mode="multi"
        )

        # Baseline mode
        dec_base = decision.evaluate(
            readings=readings,
            now=1000.0,
            last_pump_start=0.0,
            pulses_last_hour=[],
            watering_in_progress=False,
            recent_readings=[],
            mode="baseline"
        )

        res_item = {
            "scenario": name,
            "soil_pct": cond["soil_pct"],
            "temp_c": cond["temp_c"],
            "hum_pct": cond["hum_pct"],
            "lux": cond["lux"],
            "multi_action": dec_multi["action"],
            "multi_reason": dec_multi["reason"],
            "baseline_action": dec_base["action"],
            "baseline_reason": dec_base["reason"],
            "multi_volume_ml": pulse_vol_ml if dec_multi["action"] == "pump_on" else 0.0,
            "baseline_volume_ml": pulse_vol_ml if dec_base["action"] == "pump_on" else 0.0
        }
        results.append(res_item)

        print(f"{name:<16} | {cond['soil_pct']:<7.1f} | {cond['temp_c']:<7.1f} | {cond['hum_pct']:<6.1f} | {dec_multi['action']:<14} | {dec_base['action']:<14}")

    print("=" * 80)

    total_multi_vol = sum(r["multi_volume_ml"] for r in results)
    total_base_vol = sum(r["baseline_volume_ml"] for r in results)
    print(f"Total Multi-parameter Dispensed: {total_multi_vol:.1f} mL")
    print(f"Total Baseline Dispensed:        {total_base_vol:.1f} mL")
    print("=" * 80)

    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Saved comparison results to {OUT_JSON}")

    return results


if __name__ == "__main__":
    run_comparison()
