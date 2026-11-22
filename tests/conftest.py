"""Pytest fixtures and configuration."""

import os
import tempfile
import pytest

from central.cfg import cfg
from central.pipeline import Pipeline
from central import security, storage

TEST_KEY = bytes.fromhex("0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef")
TEST_CMDKEY = bytes.fromhex("fedcba9876543210fedcba9876543210fedcba9876543210fedcba9876543210")


@pytest.fixture
def tmp_db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    storage.init_db(path)
    yield path
    try:
        if os.path.exists(path):
            os.remove(path)
    except Exception:
        pass


@pytest.fixture
def test_keys():
    return {"key": TEST_KEY, "cmd_key": TEST_CMDKEY}


@pytest.fixture
def valid_telemetry():
    return {
        "v": 1,
        "dev": "dev-001",
        "boot": 1,
        "seq": 0,
        "ts": 1700000000,
        "buf": 0,
        "soil": 2300,
        "temp": 240,
        "hum": 550,
        "lux": 15000,
        "lvl": 100,
        "pir": 0,
        "pump": 0,
        "flags": 0
    }


@pytest.fixture
def pipeline_instance(tmp_db):
    pipe = Pipeline(db_path=tmp_db)
    return pipe
