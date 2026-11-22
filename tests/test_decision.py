"""Tests for the Decision Engine (U7, U8, U9, U10, U13)."""

import pytest
from central import decision


def test_multi_parameter_scenarios():
    # dry_hot_lowhum -> should trigger watering
    r_hot = {"soil_pct": 28.0, "temp_c": 33.0, "hum_pct": 30.0, "lux": 25000.0, "lvl_mm": 100.0}
    dec_hot = decision.evaluate(r_hot, now=1000.0, last_pump_start=0.0, pulses_last_hour=[],
                                watering_in_progress=False, recent_readings=[], mode="multi")
    assert dec_hot["action"] == "pump_on"
    assert dec_hot["dur"] == 3

    # dry_cool_humid -> moisture 31% is adequate because cool+humid lowers start threshold from 30 to 27
    r_cool = {"soil_pct": 31.0, "temp_c": 18.0, "hum_pct": 85.0, "lux": 5000.0, "lvl_mm": 100.0}
    dec_cool = decision.evaluate(r_cool, now=1000.0, last_pump_start=0.0, pulses_last_hour=[],
                                 watering_in_progress=False, recent_readings=[], mode="multi")
    assert dec_cool["action"] == "no_action"

    # wet_hot -> 60% soil moisture -> no action
    r_wet = {"soil_pct": 60.0, "temp_c": 34.0, "hum_pct": 35.0, "lux": 22000.0, "lvl_mm": 100.0}
    dec_wet = decision.evaluate(r_wet, now=1000.0, last_pump_start=0.0, pulses_last_hour=[],
                                watering_in_progress=False, recent_readings=[], mode="multi")
    assert dec_wet["action"] == "no_action"


def test_borderline_difference_between_modes():
    # borderline: soil=32, temp=31, hum=35, lux=22000
    # Multi-parameter raises start threshold to ~40 -> waters (32 <= 40)
    # Baseline uses fixed 30% -> does not water (32 > 30)
    r_border = {"soil_pct": 32.0, "temp_c": 31.0, "hum_pct": 35.0, "lux": 22000.0, "lvl_mm": 100.0}

    dec_multi = decision.evaluate(r_border, now=1000.0, last_pump_start=0.0, pulses_last_hour=[],
                                  watering_in_progress=False, recent_readings=[], mode="multi")
    dec_base = decision.evaluate(r_border, now=1000.0, last_pump_start=0.0, pulses_last_hour=[],
                                 watering_in_progress=False, recent_readings=[], mode="baseline")

    assert dec_multi["action"] == "pump_on"
    assert dec_base["action"] == "no_action"


def test_reservoir_low_safety_blocks_pump():
    r_dry_low_water = {"soil_pct": 20.0, "temp_c": 30.0, "hum_pct": 30.0, "lux": 10000.0, "lvl_mm": 260.0}
    dec = decision.evaluate(r_dry_low_water, now=1000.0, last_pump_start=0.0, pulses_last_hour=[],
                            watering_in_progress=False, recent_readings=[])
    assert dec["action"] == "no_action"
    assert "reservoir_low" in dec["reason"]


def test_soak_time_blocks_retrigger():
    r_dry = {"soil_pct": 20.0, "temp_c": 30.0, "hum_pct": 30.0, "lux": 10000.0, "lvl_mm": 100.0}
    # Pump was started 20s ago (soak_s is 60s)
    dec = decision.evaluate(r_dry, now=1020.0, last_pump_start=1000.0, pulses_last_hour=[1000.0],
                            watering_in_progress=True, recent_readings=[])
    assert dec["action"] == "no_action"
    assert "soaking" in dec["reason"]


def test_security_flag_blocks_watering():
    r_dry = {"soil_pct": 20.0, "temp_c": 30.0, "hum_pct": 30.0, "lux": 10000.0, "lvl_mm": 100.0}
    dec = decision.evaluate(r_dry, now=1000.0, last_pump_start=0.0, pulses_last_hour=[],
                            watering_in_progress=False, recent_readings=[], security_flag=True)
    assert dec["action"] == "no_action"
    assert "security_flag_active" in dec["reason"]


def test_anti_chattering_hysteresis():
    # Soil hovers around 30% for 100 samples
    # Should not chatter continuously; soak limits pulses
    pulse_count = 0
    last_pump = 0.0
    pulses = []
    in_progress = False

    for step in range(100):
        now = 1000.0 + step * 10.0  # 10s steps
        soil = 29.5 if (step % 2 == 0) else 30.5
        readings = {"soil_pct": soil, "temp_c": 22.0, "hum_pct": 60.0, "lux": 10000.0, "lvl_mm": 100.0}
        dec = decision.evaluate(readings, now=now, last_pump_start=last_pump, pulses_last_hour=pulses,
                                watering_in_progress=in_progress, recent_readings=[], mode="baseline")
        in_progress = dec.get("watering_in_progress", False)
        if dec["action"] == "pump_on":
            pulse_count += 1
            last_pump = now
            pulses.append(now)

    # In 1000 seconds (16 min), maximum pulses allowed with 60s soak is ~16
    assert pulse_count <= 16
    assert pulse_count > 0
