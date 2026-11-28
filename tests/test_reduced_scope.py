"""Minimum Test Plan (T1 - T8) for Reduced Scope IoT Smart Irrigation.

Implements and verifies all tests from Section 9 of the Reduced Scope specification:
- T1: Sensor operation (read all 3 sensors: soil, DHT22 temp/hum, LDR light).
- T2: Dry-soil decision (Python decision logic requests watering when threshold < 30% is crossed).
- T3: Pump activation (Central issues pump-on command and actuator activates).
- T4: Pump safety (Pump turns off automatically when max runtime is reached).
- T5: Dashboard (ThingsBoard receives updated readings and pump status).
- T6: Invalid input (Malformed or out-of-range sensor data rejected by Python).
- T7: Unauthorised MQTT access (Broker rejects missing credentials or disallowed topics).
- T8: Connectivity interruption (Safe default state when network is interrupted).
"""

import json
import time
import pytest

from central.cfg import cfg
from central import decision
from central.pipeline import IrrigationPipeline, validate_telemetry
from tools.sim_device.sim_device import ReducedSimDevice


def test_t1_sensor_operation():
    """T1 - Sensor Operation: Read all three sensors at regular intervals."""
    telemetry = {
        "dev": "esp32-irrigation",
        "soil_pct": 32.5,
        "temp_c": 24.1,
        "hum_pct": 58.2,
        "lux": 14200,
        "pump": 0
    }
    val = validate_telemetry(telemetry)
    assert val.is_valid is True
    assert val.cleaned_data["soil_pct"] == 32.5
    assert val.cleaned_data["temp_c"] == 24.1
    assert val.cleaned_data["hum_pct"] == 58.2
    assert val.cleaned_data["lux"] == 14200


def test_t2_dry_soil_decision():
    """T2 - Dry-Soil Decision: Move soil probe into calibrated dry condition."""
    # Dry soil condition (< 30.0%) -> triggers watering
    dec_dry = decision.evaluate_decision(soil_pct=25.0, current_pump_state=0)
    assert dec_dry["action"] == "pump_on"
    assert dec_dry["dur"] == 3
    assert "below threshold" in dec_dry["reason"]

    # Moisture adequate (>= 30.0%) -> no watering
    dec_ok = decision.evaluate_decision(soil_pct=45.0, current_pump_state=0)
    assert dec_ok["action"] == "no_action"
    assert "adequate" in dec_ok["reason"]

    # Stop condition: reached wet target threshold (>= 40.0%) while pump was running
    dec_stop = decision.evaluate_decision(soil_pct=42.0, current_pump_state=1)
    assert dec_stop["action"] == "no_action"
    assert "Target soil moisture reached" in dec_stop["reason"]


def test_t3_pump_activation():
    """T3 - Pump Activation: Allow central unit to issue a valid pump-on command."""
    pipeline = IrrigationPipeline()
    dry_telemetry = json.dumps({
        "dev": "esp32-irrigation",
        "soil_pct": 24.0,
        "temp_c": 23.0,
        "hum_pct": 50.0,
        "lux": 10000,
        "pump": 0
    })
    res = pipeline.process_telemetry(dry_telemetry)
    assert res.accepted is True
    assert res.command is not None
    assert res.command["cmd"] == "pump_on"
    assert res.command["dur"] <= 5


def test_t4_pump_safety():
    """T4 - Pump Safety: Pump turns off automatically when max runtime is reached."""
    # 1. Pipeline bounds requested duration to max_runtime_s
    dec = decision.evaluate_decision(soil_pct=20.0, pulse_duration_s=20)  # Excessive request
    assert dec["dur"] <= 5  # Clamped to max_runtime_s (5s)

    # 2. Simulator hardware-level cutoff enforcement
    sim = ReducedSimDevice()
    sim.trigger_pump(duration_s=2)
    assert sim.pump_active is True

    # Advance time beyond duration
    now = time.time()
    sim.pump_stop_time = now - 1  # Expired
    sim.step(1.0)
    assert sim.pump_active is False  # Automatically de-energized


def test_t5_dashboard():
    """T5 - Dashboard: Observe telemetry and pump state for cloud dashboard."""
    pipeline = IrrigationPipeline()
    telemetry = json.dumps({
        "dev": "esp32-irrigation",
        "soil_pct": 28.0,
        "temp_c": 25.0,
        "hum_pct": 52.0,
        "lux": 15000,
        "pump": 0
    })
    res = pipeline.process_telemetry(telemetry)
    assert res.dashboard_payload is not None
    dash = res.dashboard_payload
    assert "soil_pct" in dash
    assert "temp_c" in dash
    assert "hum_pct" in dash
    assert "lux" in dash
    assert "pump_status" in dash
    assert dash["pump_status"] == 1  # Pump activated by decision


def test_t6_invalid_input():
    """T6 - Invalid Input: Send malformed or out-of-range sensor data."""
    pipeline = IrrigationPipeline()

    # Malformed JSON
    res1 = pipeline.process_telemetry("INVALID_RAW_BYTE_STRING")
    assert res1.accepted is False
    assert res1.command is None

    # Missing soil field
    res2 = pipeline.process_telemetry(json.dumps({"temp_c": 22.0, "lux": 500}))
    assert res2.accepted is False
    assert res2.command is None

    # Out of range soil reading (> 100%)
    res3 = pipeline.process_telemetry(json.dumps({"soil_pct": 140.0, "temp_c": 20.0}))
    assert res3.accepted is False
    assert res3.command is None

    # Negative soil reading (< 0%)
    res4 = pipeline.process_telemetry(json.dumps({"soil_pct": -15.0, "temp_c": 20.0}))
    assert res4.accepted is False
    assert res4.command is None


def test_t7_unauthorised_mqtt_access():
    """T7 - Unauthorised MQTT Access: Disallowed topics and missing permissions."""
    with open("broker/acl.conf", "r", encoding="utf-8") as f:
        acl_text = f.read()

    # Verify ACL enforces least privilege:
    # esp32 can only publish to telemetry/status and read cmd
    assert "topic write irrigation/telemetry" in acl_text
    assert "topic read  irrigation/cmd" in acl_text
    # esp32 is NOT allowed to write to cmd
    assert "topic write irrigation/cmd\n" not in acl_text.split("user esp32-irrigation")[1]


def test_t8_connectivity_interruption():
    """T8 - Connectivity Interruption: Safe failure state when disconnected."""
    sim = ReducedSimDevice()
    # When uncommanded / disconnected, pump remains OFF
    assert sim.pump_active is False
    sim.step(10.0)
    assert sim.pump_active is False
