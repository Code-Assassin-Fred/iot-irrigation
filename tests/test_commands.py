"""Tests for command generation and verification (U14)."""

import json
import time
import pytest
from central.pipeline import Pipeline
from central import security
from tests.conftest import TEST_CMDKEY, TEST_KEY


def test_process_cmd_detects_unauthorised_cid(pipeline_instance):
    now = time.time()
    # A rogue command not sent by pipeline
    forged_cmd = {
        "v": 1,
        "dev": "dev-001",
        "cid": 99999,
        "ts": int(now),
        "cmd": "pump_on",
        "dur": 3
    }
    forged_cmd["mac"] = security.cmd_sign(TEST_CMDKEY, forged_cmd)
    raw = json.dumps(forged_cmd).encode("utf-8")

    events = pipeline_instance.process_cmd("irrigation/dev-001/cmd", raw, now=now)
    assert len(events) == 1
    assert events[0]["class"] == "UNAUTHORISED_COMMAND"


def test_process_ack_updates(pipeline_instance):
    now = time.time()
    ack = {
        "v": 1,
        "dev": "dev-001",
        "boot": 1,
        "seq": 5,
        "ts": int(now),
        "cid": 1,
        "result": 0,
        "pump": 1
    }
    ack["mac"] = security.ack_sign(TEST_KEY, ack)
    raw = json.dumps(ack).encode("utf-8")

    res = pipeline_instance.process_ack("irrigation/dev-001/ack", raw, now=now)
    assert res is not None
    assert res["result"] == 0
