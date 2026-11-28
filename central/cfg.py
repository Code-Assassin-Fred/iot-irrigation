"""Configuration loader for the IoT Smart Irrigation System (Reduced Scope).

Loads config/config.json once at import time.
Exposes settings via cfg.get("section", "key").
"""

import json
import os
import sys

_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CONFIG_PATH = os.path.join(_BASE, "config", "config.json")
_SECRETS_DIR = os.path.join(_BASE, "config", "secrets")

_REQUIRED = [
    ("topics", "telemetry"),
    ("topics", "cmd"),
    ("broker", "host"),
    ("timing", "report_interval_s"),
    ("decision", "soil_dry_threshold_pct"),
    ("decision", "soil_wet_target_pct"),
    ("decision", "pulse_duration_s"),
    ("pump", "max_runtime_s"),
    ("limits", "soil_pct"),
    ("limits", "temp_c"),
    ("limits", "hum_pct"),
    ("limits", "lux")
]


class _Config:
    """Singleton configuration holder."""

    def __init__(self):
        self._data = {}
        self.base_dir = _BASE
        self.secrets_dir = _SECRETS_DIR
        self._load()

    def _load(self):
        try:
            with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
                self._data = json.load(f)
        except FileNotFoundError:
            print(f"[cfg] FATAL: {_CONFIG_PATH} not found", file=sys.stderr)
            sys.exit(1)
        except json.JSONDecodeError as exc:
            print(f"[cfg] FATAL: {_CONFIG_PATH} is not valid JSON: {exc}", file=sys.stderr)
            sys.exit(1)

        # Validate essential keys
        missing = []
        for section, key in _REQUIRED:
            if section not in self._data or key not in self._data[section]:
                missing.append(f"{section}.{key}")
        if missing:
            print(f"[cfg] FATAL: missing required config keys: {', '.join(missing)}", file=sys.stderr)
            sys.exit(1)

    def get(self, section, key=None, default=None):
        if key is None:
            return self._data.get(section, default)
        return self._data.get(section, {}).get(key, default)

    def topic(self, name):
        return self.get("topics", name)

    def soil_raw_to_pct(self, raw):
        """Convert raw ADC reading to calibrated soil moisture percentage."""
        air = float(self.get("soil_calibration", "air_raw", 3000))
        water = float(self.get("soil_calibration", "water_raw", 1200))
        if air == water:
            return 0.0
        pct = (air - float(raw)) / (air - water) * 100.0
        return max(0.0, min(100.0, pct))

    def soil_pct_to_raw(self, pct):
        """Convert soil moisture percentage back to raw ADC value."""
        air = float(self.get("soil_calibration", "air_raw", 3000))
        water = float(self.get("soil_calibration", "water_raw", 1200))
        return int(air - (float(pct) / 100.0) * (air - water))

    def devices(self):
        """Return registered devices list."""
        dev_id = self.get("project", "device_id", "esp32-irrigation")
        return [{"id": dev_id, "enabled": True}]

    def is_device_registered(self, dev_id):
        return dev_id == self.get("project", "device_id", "esp32-irrigation")

    def is_device_enabled(self, dev_id):
        return self.is_device_registered(dev_id)

    def load_device_key(self, dev_id=None):
        return b"0" * 32

    def load_cmd_key(self, dev_id=None):
        return b"0" * 32

    def load_tb_token(self):
        """Return ThingsBoard device access token if configured."""
        token_path = os.path.join(self.secrets_dir, "thingsboard.token")
        if os.path.exists(token_path):
            with open(token_path, "r", encoding="utf-8") as f:
                return f.read().strip()
        # Fallback to dev-001.tbtoken if present
        dev_token_path = os.path.join(self.secrets_dir, "dev-001.tbtoken")
        if os.path.exists(dev_token_path):
            with open(dev_token_path, "r", encoding="utf-8") as f:
                return f.read().strip()
        return None


# Module-level singleton
cfg = _Config()
