"""Tests for security module (U3, U4)."""

import time
import pytest
from central import security
from tests.conftest import TEST_KEY, TEST_CMDKEY


def test_canonical_format(valid_telemetry):
    canon = security.canonical(valid_telemetry)
    expected = "1|dev-001|1|0|1700000000|0|2300|240|550|15000|100|0|0|0"
    assert canon == expected


def test_sign_and_verify(valid_telemetry):
    mac = security.sign(TEST_KEY, valid_telemetry)
    valid_telemetry["mac"] = mac
    assert security.verify(TEST_KEY, valid_telemetry) is True


def test_wrong_key_rejected(valid_telemetry):
    mac = security.sign(TEST_KEY, valid_telemetry)
    valid_telemetry["mac"] = mac
    wrong_key = b"wrong_key_0000000000000000000000"
    assert security.verify(wrong_key, valid_telemetry) is False


def test_tampered_payload_rejected(valid_telemetry):
    mac = security.sign(TEST_KEY, valid_telemetry)
    valid_telemetry["mac"] = mac
    valid_telemetry["soil"] = 1200  # Altered value
    assert security.verify(TEST_KEY, valid_telemetry) is False


def test_missing_mac_rejected(valid_telemetry):
    assert security.verify(TEST_KEY, valid_telemetry) is False


def test_anti_replay_freshness():
    now = 1000.0
    msg = {"ts": now, "buf": 0, "boot": 1, "seq": 5}
    ok, reason = security.check_fresh_and_ordered(last_boot=1, last_seq=4, msg=msg, now=now, freshness_window_s=30)
    assert ok is True
    assert reason == "ok"

    # Stale timestamp beyond window
    stale_msg = {"ts": now - 35, "buf": 0, "boot": 1, "seq": 6}
    ok, reason = security.check_fresh_and_ordered(last_boot=1, last_seq=5, msg=stale_msg, now=now, freshness_window_s=30)
    assert ok is False
    assert reason == "stale"


def test_anti_replay_sequence_and_boot():
    now = 1000.0
    # Replay same seq
    msg_same = {"ts": now, "buf": 0, "boot": 2, "seq": 10}
    ok, reason = security.check_fresh_and_ordered(last_boot=2, last_seq=10, msg=msg_same, now=now)
    assert ok is False
    assert reason == "replay_or_out_of_order"

    # Lower seq
    msg_low = {"ts": now, "buf": 0, "boot": 2, "seq": 9}
    ok, reason = security.check_fresh_and_ordered(last_boot=2, last_seq=10, msg=msg_low, now=now)
    assert ok is False
    assert reason == "replay_or_out_of_order"

    # Old boot
    msg_old_boot = {"ts": now, "buf": 0, "boot": 1, "seq": 20}
    ok, reason = security.check_fresh_and_ordered(last_boot=2, last_seq=10, msg=msg_old_boot, now=now)
    assert ok is False
    assert reason == "old_boot_replay"

    # New boot resets seq counter: boot higher is accepted
    msg_new_boot = {"ts": now, "buf": 0, "boot": 3, "seq": 0}
    ok, reason = security.check_fresh_and_ordered(last_boot=2, last_seq=10, msg=msg_new_boot, now=now)
    assert ok is True
    assert reason == "ok"


def test_command_sign_and_verify():
    cmd = {"v": 1, "dev": "dev-001", "cid": 42, "ts": 1700000000, "cmd": "pump_on", "dur": 3}
    mac = security.cmd_sign(TEST_CMDKEY, cmd)
    cmd["mac"] = mac
    assert security.cmd_verify(TEST_CMDKEY, cmd) is True
    # Altered duration
    cmd["dur"] = 5
    assert security.cmd_verify(TEST_CMDKEY, cmd) is False


def test_ack_sign_and_verify():
    ack = {"v": 1, "dev": "dev-001", "boot": 1, "seq": 10, "ts": 1700000000, "cid": 42, "result": 0, "pump": 1}
    mac = security.ack_sign(TEST_KEY, ack)
    ack["mac"] = mac
    assert security.ack_verify(TEST_KEY, ack) is True
