"""Evaluation metrics computation for the IoT Smart Irrigation System.

Calculates:
- Detection rate per attack class (detected / injected)
- False-positive rate on legitimate telemetry
- Mean and max detection latency (ts_detect - ts_inject)
- Cumulative water consumption per decision mode
"""

import json
import os
import sys
from typing import Any, Dict, List

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

from central import storage
OUT_JSON = os.path.join(BASE, "docs", "test-results", "metrics.json")


def compute() -> Dict[str, Any]:
    storage.init_db()

    events = storage.get_events(limit=5000)
    injections = storage.get_injections(limit=5000)
    readings = storage.get_readings(limit=10000)
    pump_events = storage.get_pump_events(limit=5000)

    # 1. Detection Rate & Latency
    classes = [
        "ABNORMAL_VALUE", "RATE_OF_CHANGE", "UNKNOWN_DEVICE",
        "REPLAY", "UNAUTHORISED_COMMAND", "TAMPERED_MESSAGE"
    ]
    detection_stats: Dict[str, Dict[str, Any]] = {}

    for c in classes:
        injected_c = [inj for inj in injections if inj["attack"] == c]
        detected_c = [ev for ev in events if ev["class"] == c]

        latencies = []
        for inj in injected_c:
            t_inj = inj["ts"]
            # Find earliest detection event for this class after injection within 10 seconds
            matching = [ev["ts_detect"] - t_inj for ev in detected_c if 0 <= (ev["ts_detect"] - t_inj) <= 10.0]
            if matching:
                latencies.append(min(matching))

        rate = (len(latencies) / len(injected_c) * 100.0) if injected_c else 100.0
        mean_lat = (sum(latencies) / len(latencies)) if latencies else 0.0
        max_lat = max(latencies) if latencies else 0.0

        detection_stats[c] = {
            "injected": len(injected_c),
            "detected": len(latencies),
            "detection_rate_pct": round(rate, 1),
            "mean_latency_s": round(mean_lat, 3),
            "max_latency_s": round(max_lat, 3)
        }

    # 2. False Positive Rate
    legitimate_readings = [r for r in readings]
    flagged_readings = [r for r in readings if r["usable"] == 0]
    fp_rate = (len(flagged_readings) / len(legitimate_readings) * 100.0) if legitimate_readings else 0.0

    # 3. Water Consumption
    total_water_ml = sum(p["volume_ml_est"] for p in pump_events)
    total_pulses = len(pump_events)

    summary = {
        "detection_stats": detection_stats,
        "false_positive_rate_pct": round(fp_rate, 2),
        "total_readings_processed": len(legitimate_readings),
        "total_pump_activations": total_pulses,
        "total_water_consumed_ml": round(total_water_ml, 1)
    }

    # Output formatted text report (no emojis, clean layout)
    print("=" * 76)
    print("IOT IRRIGATION SECURITY & SYSTEM EVALUATION METRICS")
    print("=" * 76)
    print(f"{'Attack Class':<24} | {'Injected':<9} | {'Detected':<9} | {'Det Rate':<9} | {'Mean Lat (s)':<12}")
    print("-" * 76)
    for c, stat in detection_stats.items():
        print(f"{c:<24} | {stat['injected']:<9} | {stat['detected']:<9} | {stat['detection_rate_pct']:<8}% | {stat['mean_latency_s']:<12.3f}")

    print("-" * 76)
    print(f"False-Positive Rate: {fp_rate:.2f}% (on {len(legitimate_readings)} readings)")
    print(f"Total Pump Activations: {total_pulses} pulses")
    print(f"Estimated Water Consumed: {total_water_ml:.1f} mL")
    print("=" * 76)

    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"Saved evaluation metrics to {OUT_JSON}")

    return summary


if __name__ == "__main__":
    compute()
