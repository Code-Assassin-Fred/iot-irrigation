"""Security utilities for the IoT Smart Irrigation System.

Handles canonical string building, HMAC-SHA256 signing and verification,
as well as timestamp freshness and sequence ordering checks.
"""

import hashlib
import hmac
import time
from typing import Any, Dict, Optional, Tuple

FIELDS = [
    "v", "dev", "boot", "seq", "ts", "buf",
    "soil", "temp", "hum", "lux", "lvl", "pir", "pump", "flags"
]
CMD_FIELDS = ["v", "dev", "cid", "ts", "cmd", "dur"]
ACK_FIELDS = ["v", "dev", "boot", "seq", "ts", "cid", "result", "pump"]


def canonical(msg: Dict[str, Any]) -> str:
    """Build pipe-delimited canonical string for telemetry."""
    parts = []
    for f in FIELDS:
        val = msg[f]
        if f == "dev":
            parts.append(str(val))
        else:
            parts.append(str(int(val)))
    return "|".join(parts)


def cmd_canonical(msg: Dict[str, Any]) -> str:
    """Build pipe-delimited canonical string for commands."""
    parts = []
    for f in CMD_FIELDS:
        val = msg[f]
        if f in ("dev", "cmd"):
            parts.append(str(val))
        else:
            parts.append(str(int(val)))
    return "|".join(parts)


def ack_canonical(msg: Dict[str, Any]) -> str:
    """Build pipe-delimited canonical string for acks."""
    parts = []
    for f in ACK_FIELDS:
        val = msg[f]
        if f == "dev":
            parts.append(str(val))
        else:
            parts.append(str(int(val)))
    return "|".join(parts)


def sign(key: bytes, msg: Dict[str, Any]) -> str:
    """Compute HMAC-SHA256 hex digest for telemetry message."""
    raw = canonical(msg).encode("utf-8")
    return hmac.new(key, raw, hashlib.sha256).hexdigest()


def verify(key: bytes, msg: Dict[str, Any]) -> bool:
    """Verify HMAC-SHA256 for telemetry message with constant-time comparison."""
    if not key or not isinstance(key, (bytes, bytearray)):
        return False
    try:
        expected = sign(key, msg)
        mac_val = str(msg.get("mac", ""))
        return hmac.compare_digest(expected, mac_val)
    except Exception:
        return False


def cmd_sign(key: bytes, msg: Dict[str, Any]) -> str:
    """Compute HMAC-SHA256 hex digest for command message."""
    raw = cmd_canonical(msg).encode("utf-8")
    return hmac.new(key, raw, hashlib.sha256).hexdigest()


def cmd_verify(key: bytes, msg: Dict[str, Any]) -> bool:
    """Verify HMAC-SHA256 for command message with constant-time comparison."""
    if not key or not isinstance(key, (bytes, bytearray)):
        return False
    try:
        expected = cmd_sign(key, msg)
        mac_val = str(msg.get("mac", ""))
        return hmac.compare_digest(expected, mac_val)
    except Exception:
        return False


def ack_sign(key: bytes, msg: Dict[str, Any]) -> str:
    """Compute HMAC-SHA256 hex digest for ack message."""
    raw = ack_canonical(msg).encode("utf-8")
    return hmac.new(key, raw, hashlib.sha256).hexdigest()


def ack_verify(key: bytes, msg: Dict[str, Any]) -> bool:
    """Verify HMAC-SHA256 for ack message with constant-time comparison."""
    if not key or not isinstance(key, (bytes, bytearray)):
        return False
    try:
        expected = ack_sign(key, msg)
        mac_val = str(msg.get("mac", ""))
        return hmac.compare_digest(expected, mac_val)
    except Exception:
        return False


def check_fresh_and_ordered(
    last_boot: int,
    last_seq: int,
    msg: Dict[str, Any],
    now: float,
    freshness_window_s: int = 30,
    buffered_window_s: int = 3600,
) -> Tuple[bool, str]:
    """Check timestamp freshness and monotonic boot/seq ordering.

    Does NOT mutate state; caller updates upon accept.
    Returns (ok: bool, reason: str).
    """
    try:
        ts = float(msg["ts"])
        buf = int(msg.get("buf", 0))
        boot = int(msg["boot"])
        seq = int(msg["seq"])
    except (KeyError, ValueError, TypeError):
        return False, "malformed_headers"

    window = buffered_window_s if buf == 1 else freshness_window_s
    if abs(now - ts) > window:
        return False, "stale"

    if boot < last_boot:
        return False, "old_boot_replay"

    if boot == last_boot and seq <= last_seq:
        return False, "replay_or_out_of_order"

    return True, "ok"
