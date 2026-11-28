"""Tests for configuration loader (Reduced Scope)."""

import pytest
from central.cfg import cfg


def test_all_required_keys_present():
    assert cfg.get("topics", "telemetry") == "irrigation/telemetry"
    assert cfg.get("topics", "cmd") == "irrigation/cmd"
    assert cfg.get("timing", "report_interval_s") == 10
    assert cfg.get("limits", "soil_pct")["max"] == 100.0
    assert cfg.get("pump", "max_runtime_s") == 5


def test_device_registry():
    devs = cfg.devices()
    assert len(devs) >= 1
    assert cfg.is_device_registered("esp32-irrigation") is True
    assert cfg.is_device_registered("non-existent-device") is False


def test_soil_calibration_roundtrip():
    air = cfg.get("soil_calibration", "air_raw")
    water = cfg.get("soil_calibration", "water_raw")

    # Air raw -> 0% moisture
    pct_air = cfg.soil_raw_to_pct(air)
    assert abs(pct_air - 0.0) < 0.1

    # Water raw -> 100% moisture
    pct_water = cfg.soil_raw_to_pct(water)
    assert abs(pct_water - 100.0) < 0.1

    # Roundtrip conversion
    raw_mid = cfg.soil_pct_to_raw(50.0)
    pct_mid = cfg.soil_raw_to_pct(raw_mid)
    assert abs(pct_mid - 50.0) < 1.0
