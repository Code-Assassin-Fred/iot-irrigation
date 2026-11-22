"""Configuration loader for the IoT Smart Irrigation System.

Loads config/config.json and config/devices.json once at import time.
Exposes values via cfg.get("section", "key") and cfg.devices().
"""

import json
import os
import sys

_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CONFIG_PATH = os.path.join(_BASE, "config", "config.json")
_DEVICES_PATH = os.path.join(_BASE, "config", "devices.json")
_SECRETS_DIR = os.path.join(_BASE, "config", "secrets")

# ---------------------------------------------------------------------------
# Required keys – startup fails loudly if any are missing
# ---------------------------------------------------------------------------
_REQUIRED = [
    ("topics", "telemetry"), ("topics", "events"), ("topics", "status"),
    ("topics", "cmd"), ("topics", "ack"),
    ("broker", "host"), ("broker", "tls_port"),
    ("timing", "report_interval_s"), ("timing", "freshness_window_s"),
    ("timing", "buffered_window_s"), ("timing", "cmd_freshness_s"),
    ("timing", "silent_after_s"), ("timing", "offline_after_s"),
    ("soil_calibration", "air_raw"), ("soil_calibration", "water_raw"),
    ("decision", "mode"), ("decision", "soil_on_pct"),
    ("decision", "soil_off_pct"), ("decision", "trend_window_samples"),
    ("decision", "rising_trend_pct_per_min"), ("decision", "hot_temp_c"),
    ("decision", "dry_hum_pct"), ("decision", "humid_hum_pct"),
    ("decision", "bright_lux"), ("decision", "pulse_s"),
    ("decision", "soak_s"), ("decision", "max_pulses_per_hour"),
    ("decision", "low_water_lvl_mm"),
    ("pump", "max_run_s"), ("pump", "min_soak_s"), ("pump", "flow_ml_per_s"),
    ("ids", "repeat_before_flag"), ("ids", "lockout_rejects"),
    ("ids", "lockout_window_s"), ("ids", "lockout_duration_s"),
]


class _Config:
    """Singleton configuration holder."""

    def __init__(self):
        self._data = {}
        self._devices_data = {}
        self.base_dir = _BASE
        self.secrets_dir = _SECRETS_DIR
        self._load()

    # ------------------------------------------------------------------
    def _load(self):
        try:
            with open(_CONFIG_PATH, "r") as f:
                self._data = json.load(f)
        except FileNotFoundError:
            print(f"[cfg] FATAL: {_CONFIG_PATH} not found", file=sys.stderr)
            sys.exit(1)
        except json.JSONDecodeError as exc:
            print(f"[cfg] FATAL: {_CONFIG_PATH} is not valid JSON: {exc}", file=sys.stderr)
            sys.exit(1)

        # Validate required keys
        missing = []
        for section, key in _REQUIRED:
            if section not in self._data or key not in self._data[section]:
                missing.append(f"{section}.{key}")
        if missing:
            print(f"[cfg] FATAL: missing config keys: {', '.join(missing)}", file=sys.stderr)
            sys.exit(1)

        # Load devices
        try:
            with open(_DEVICES_PATH, "r") as f:
                self._devices_data = json.load(f)
        except FileNotFoundError:
            print(f"[cfg] FATAL: {_DEVICES_PATH} not found", file=sys.stderr)
            sys.exit(1)

    # ------------------------------------------------------------------
    def get(self, section, key=None):
        """Return cfg.get('section', 'key') or cfg.get('section') for the
        whole sub-dict."""
        if key is None:
            return self._data.get(section)
        return self._data.get(section, {}).get(key)

    def raw(self):
        """Return the entire config dict (read-only use only)."""
        return self._data

    # ------------------------------------------------------------------
    def devices(self):
        """Return list of device dicts from devices.json."""
        return self._devices_data.get("devices", [])

    def device_ids(self, enabled_only=True):
        """Return list of device ID strings."""
        devs = self.devices()
        if enabled_only:
            return [d["id"] for d in devs if d.get("enabled", True)]
        return [d["id"] for d in devs]

    def is_device_registered(self, dev_id):
        return dev_id in [d["id"] for d in self.devices()]

    def is_device_enabled(self, dev_id):
        for d in self.devices():
            if d["id"] == dev_id:
                return d.get("enabled", True)
        return False

    # ------------------------------------------------------------------
    def topic(self, name, dev_id=""):
        """Return a resolved topic string."""
        tpl = self.get("topics", name)
        if tpl is None:
            raise KeyError(f"No topic template named '{name}'")
        return tpl.replace("{dev}", dev_id)

    # ------------------------------------------------------------------
    def load_device_key(self, dev_id):
        """Return the HMAC telemetry key (bytes) for a device."""
        path = os.path.join(self.secrets_dir, f"{dev_id}.key")
        return self._read_key_file(path)

    def load_cmd_key(self, dev_id):
        """Return the HMAC command key (bytes) for a device."""
        path = os.path.join(self.secrets_dir, f"{dev_id}.cmdkey")
        return self._read_key_file(path)

    def load_tb_token(self, dev_id):
        """Return the ThingsBoard access token string for a device."""
        path = os.path.join(self.secrets_dir, f"{dev_id}.tbtoken")
        try:
            with open(path, "r") as f:
                return f.read().strip()
        except FileNotFoundError:
            return None

    @staticmethod
    def _read_key_file(path):
        try:
            with open(path, "r") as f:
                hex_key = f.read().strip()
            return bytes.fromhex(hex_key)
        except FileNotFoundError:
            return None
        except ValueError:
            print(f"[cfg] WARNING: key file {path} is not valid hex", file=sys.stderr)
            return None

    # ------------------------------------------------------------------
    def soil_raw_to_pct(self, raw):
        """Convert a raw ADC soil reading to percent moisture."""
        air = self.get("soil_calibration", "air_raw")
        water = self.get("soil_calibration", "water_raw")
        if air == water:
            return 0.0
        pct = (air - raw) / (air - water) * 100.0
        return max(0.0, min(100.0, pct))

    def soil_pct_to_raw(self, pct):
        """Convert percent moisture back to a raw ADC value."""
        air = self.get("soil_calibration", "air_raw")
        water = self.get("soil_calibration", "water_raw")
        return int(air - (pct / 100.0) * (air - water))


# Module-level singleton
cfg = _Config()
