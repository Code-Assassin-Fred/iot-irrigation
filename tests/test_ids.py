"""Tests for IDS rules (U1, U2, U5, U6)."""

import pytest
from central.cfg import cfg
from central import ids


def test_normal_readings_produce_zero_flags():
    readings = {"soil_pct": 50.0, "temp_c": 22.0, "hum_pct": 60.0, "lux": 15000.0, "lvl_mm": 100.0}
    limits = cfg.get("limits")
    events = ids.check_abnormal_value(readings, limits)
    assert len(events) == 0


def test_abnormal_soil_and_temp():
    readings = {"soil_pct": 105.0, "temp_c": 75.0, "hum_pct": 50.0, "lux": 1000.0, "lvl_mm": 100.0}
    limits = cfg.get("limits")
    events = ids.check_abnormal_value(readings, limits)
    assert len(events) == 2
    assert all(e["class"] == "ABNORMAL_VALUE" for e in events)


def test_device_fault_bitmask():
    readings = {"soil_pct": 50.0, "temp_c": 20.0, "hum_pct": 50.0, "lux": 1000.0, "lvl_mm": 100.0}
    limits = cfg.get("limits")
    # bit0 (soil) and bit1 (DHT) asserted
    events = ids.check_abnormal_value(readings, limits, raw_flags=0b0011)
    assert len(events) == 2
    assert "Soil sensor fault" in events[0]["detail"]


def test_rate_of_change_spike_flagged():
    curr = {"soil_pct": 50.0, "temp_c": 45.0, "hum_pct": 50.0}
    prev = {"soil_pct": 50.0, "temp_c": 20.0, "hum_pct": 50.0}
    # 25C jump in 0.1 min (6 sec) -> 250 C/min vs limit 3 C/min
    rate_limits = cfg.get("rate_limits_per_min")
    events = ids.check_rate_of_change(curr, prev, elapsed_min=0.1, rate_limits_per_min=rate_limits)
    assert len(events) == 1
    assert events[0]["class"] == "RATE_OF_CHANGE"


def test_rate_of_change_skip_soil_after_pump():
    curr = {"soil_pct": 75.0, "temp_c": 22.0}
    prev = {"soil_pct": 30.0, "temp_c": 22.0}
    rate_limits = cfg.get("rate_limits_per_min")
    # Pump recently active: soil rate check must be skipped
    events = ids.check_rate_of_change(curr, prev, elapsed_min=0.1, rate_limits_per_min=rate_limits, pump_recently_active=True)
    assert len(events) == 0


def test_unknown_device_rejection():
    # Payload / topic mismatch
    events1 = ids.check_unknown_device("dev-001", "dev-002", cfg)
    assert len(events1) == 1
    assert events1[0]["class"] == "UNKNOWN_DEVICE"

    # Unregistered device
    events2 = ids.check_unknown_device("rogue-999", "rogue-999", cfg)
    assert len(events2) == 1
    assert "not registered" in events2[0]["detail"]


def test_stuck_sensor_detection():
    readings = [{"soil_pct": 35.0, "temp_c": 22.0, "hum_pct": 50.0, "lux": 100.0, "lvl_mm": 100.0} for _ in range(30)]
    events = ids.check_stuck_sensor(readings, stuck_samples=30)
    assert len(events) == 5  # All 5 sensors stuck
    assert events[0]["class"] == "STUCK_SENSOR"


def test_sensor_silent_and_offline():
    now = 1000.0
    # Silent (40s > 35s)
    events, is_offline = ids.check_silent(last_seen=960.0, now=now, silent_after_s=35, offline_after_s=60)
    assert is_offline is False
    assert len(events) == 1
    assert events[0]["severity"] == 1

    # Offline (70s > 60s)
    events2, is_offline2 = ids.check_silent(last_seen=930.0, now=now, silent_after_s=35, offline_after_s=60)
    assert is_offline2 is True
    assert len(events2) == 1
    assert events2[0]["severity"] == 2
