"""SQLite storage layer for the IoT Smart Irrigation System.

Manages persistent storage for:
- Security and operational events
- Validated sensor readings
- Irrigation decisions
- Pump activations
- Device states (reboots, counters, last seen)
- Attack injection records for metrics evaluation
"""

import json
import logging
import os
import sqlite3
import threading
from typing import Any, Dict, List, Optional

logger = logging.getLogger("central.storage")

_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(_BASE, "irrigation.db")

_lock = threading.Lock()
_connection: Optional[sqlite3.Connection] = None


def get_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    global _connection
    with _lock:
        target = db_path or DB_PATH
        if _connection is None or (db_path and _connection):
            conn = sqlite3.connect(target, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            if db_path is None:
                _connection = conn
            else:
                return conn
        return _connection


def init_db(db_path: Optional[str] = None) -> None:
    """Create all required tables if they do not exist."""
    conn = get_connection(db_path)
    with _lock:
        cur = conn.cursor()
        cur.executescript("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts_detect REAL NOT NULL,
            ts_msg REAL,
            device TEXT,
            class TEXT NOT NULL,
            action TEXT NOT NULL,
            severity INTEGER NOT NULL,
            detail TEXT
        );

        CREATE TABLE IF NOT EXISTS readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts REAL NOT NULL,
            device TEXT NOT NULL,
            soil_pct REAL NOT NULL,
            temp_c REAL NOT NULL,
            hum_pct REAL NOT NULL,
            lux REAL NOT NULL,
            lvl_mm REAL NOT NULL,
            usable INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS decisions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts REAL NOT NULL,
            device TEXT NOT NULL,
            mode TEXT NOT NULL,
            action TEXT NOT NULL,
            reason TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS pump_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts REAL NOT NULL,
            device TEXT NOT NULL,
            cmd TEXT NOT NULL,
            dur_s REAL NOT NULL,
            volume_ml_est REAL NOT NULL,
            source TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS devices (
            device TEXT PRIMARY KEY,
            last_boot INTEGER NOT NULL DEFAULT 0,
            last_seq INTEGER NOT NULL DEFAULT -1,
            last_seen REAL NOT NULL DEFAULT 0.0,
            last_cmd_id INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS injections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts REAL NOT NULL,
            attack TEXT NOT NULL,
            params TEXT
        );

        CREATE INDEX IF NOT EXISTS idx_events_class ON events(class);
        CREATE INDEX IF NOT EXISTS idx_events_device ON events(device);
        CREATE INDEX IF NOT EXISTS idx_readings_device_ts ON readings(device, ts);
        """)
        conn.commit()
    logger.info("Database initialized at %s", target if 'target' in locals() else DB_PATH)


def insert_event(event: Dict[str, Any], db_path: Optional[str] = None) -> int:
    """Insert an event into the events table. Never raises on error."""
    try:
        conn = get_connection(db_path)
        with _lock:
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO events (ts_detect, ts_msg, device, class, action, severity, detail)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                event.get("ts_detect", 0.0),
                event.get("ts_msg"),
                event.get("device"),
                event.get("class", "UNKNOWN"),
                event.get("action", "flagged"),
                int(event.get("severity", 1)),
                str(event.get("detail", ""))
            ))
            conn.commit()
            return cur.lastrowid or 0
    except Exception as exc:
        logger.error("Failed to insert event: %s", exc)
        return -1


def insert_reading(
    ts: float,
    device: str,
    soil_pct: float,
    temp_c: float,
    hum_pct: float,
    lux: float,
    lvl_mm: float,
    usable: int,
    db_path: Optional[str] = None
) -> int:
    """Insert a sensor reading record."""
    try:
        conn = get_connection(db_path)
        with _lock:
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO readings (ts, device, soil_pct, temp_c, hum_pct, lux, lvl_mm, usable)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (ts, device, soil_pct, temp_c, hum_pct, lux, lvl_mm, usable))
            conn.commit()
            return cur.lastrowid or 0
    except Exception as exc:
        logger.error("Failed to insert reading: %s", exc)
        return -1


def insert_decision(
    ts: float,
    device: str,
    mode: str,
    action: str,
    reason: str,
    db_path: Optional[str] = None
) -> int:
    """Record an irrigation decision."""
    try:
        conn = get_connection(db_path)
        with _lock:
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO decisions (ts, device, mode, action, reason)
                VALUES (?, ?, ?, ?, ?)
            """, (ts, device, mode, action, reason))
            conn.commit()
            return cur.lastrowid or 0
    except Exception as exc:
        logger.error("Failed to insert decision: %s", exc)
        return -1


def insert_pump_event(
    ts: float,
    device: str,
    cmd: str,
    dur_s: float,
    volume_ml_est: float,
    source: str = "central",
    db_path: Optional[str] = None
) -> int:
    """Record a pump activation event."""
    try:
        conn = get_connection(db_path)
        with _lock:
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO pump_events (ts, device, cmd, dur_s, volume_ml_est, source)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (ts, device, cmd, dur_s, volume_ml_est, source))
            conn.commit()
            return cur.lastrowid or 0
    except Exception as exc:
        logger.error("Failed to insert pump event: %s", exc)
        return -1


def save_device_state(
    device: str,
    last_boot: int,
    last_seq: int,
    last_seen: float,
    last_cmd_id: int,
    db_path: Optional[str] = None
) -> None:
    """Upsert device tracking state."""
    try:
        conn = get_connection(db_path)
        with _lock:
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO devices (device, last_boot, last_seq, last_seen, last_cmd_id)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(device) DO UPDATE SET
                    last_boot=excluded.last_boot,
                    last_seq=excluded.last_seq,
                    last_seen=excluded.last_seen,
                    last_cmd_id=excluded.last_cmd_id
            """, (device, last_boot, last_seq, last_seen, last_cmd_id))
            conn.commit()
    except Exception as exc:
        logger.error("Failed to save device state for %s: %s", device, exc)


def load_device_state(device: str, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Retrieve saved state for a specific device."""
    try:
        conn = get_connection(db_path)
        with _lock:
            cur = conn.cursor()
            cur.execute("SELECT * FROM devices WHERE device = ?", (device,))
            row = cur.fetchone()
            if row:
                return dict(row)
            return None
    except Exception as exc:
        logger.error("Failed to load device state for %s: %s", device, exc)
        return None


def load_all_device_states(db_path: Optional[str] = None) -> Dict[str, Dict[str, Any]]:
    """Load states for all tracked devices."""
    result: Dict[str, Dict[str, Any]] = {}
    try:
        conn = get_connection(db_path)
        with _lock:
            cur = conn.cursor()
            cur.execute("SELECT * FROM devices")
            rows = cur.fetchall()
            for r in rows:
                result[r["device"]] = dict(r)
    except Exception as exc:
        logger.error("Failed to load all device states: %s", exc)
    return result


def get_next_cmd_id(db_path: Optional[str] = None) -> int:
    """Return the next unique monotonically increasing command ID."""
    try:
        conn = get_connection(db_path)
        with _lock:
            cur = conn.cursor()
            cur.execute("SELECT MAX(last_cmd_id) FROM devices")
            row = cur.fetchone()
            max_dev = row[0] if (row and row[0] is not None) else 0
            cur.execute("SELECT MAX(id) FROM pump_events")
            row2 = cur.fetchone()
            max_pump = row2[0] if (row2 and row2[0] is not None) else 0
            return max(max_dev, max_pump) + 1
    except Exception as exc:
        logger.error("Failed to calculate next command ID: %s", exc)
        return 1


def insert_injection(
    ts: float,
    attack: str,
    params: Optional[Dict[str, Any]] = None,
    db_path: Optional[str] = None
) -> int:
    """Record an attack injection event for evaluation metrics."""
    try:
        conn = get_connection(db_path)
        with _lock:
            cur = conn.cursor()
            p_str = json.dumps(params) if params else "{}"
            cur.execute("""
                INSERT INTO injections (ts, attack, params)
                VALUES (?, ?, ?)
            """, (ts, attack, p_str))
            conn.commit()
            return cur.lastrowid or 0
    except Exception as exc:
        logger.error("Failed to insert injection: %s", exc)
        return -1


def get_events(
    since: Optional[float] = None,
    device: Optional[str] = None,
    class_name: Optional[str] = None,
    limit: int = 100,
    db_path: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Query recent events with optional filters."""
    try:
        conn = get_connection(db_path)
        with _lock:
            cur = conn.cursor()
            query = "SELECT * FROM events WHERE 1=1"
            params: List[Any] = []
            if since is not None:
                query += " AND ts_detect >= ?"
                params.append(since)
            if device:
                query += " AND device = ?"
                params.append(device)
            if class_name:
                query += " AND class = ?"
                params.append(class_name)
            query += " ORDER BY id DESC LIMIT ?"
            params.append(limit)
            cur.execute(query, params)
            return [dict(r) for r in cur.fetchall()]
    except Exception as exc:
        logger.error("Failed to query events: %s", exc)
        return []


def get_readings(
    since: Optional[float] = None,
    device: Optional[str] = None,
    limit: int = 100,
    db_path: Optional[str] = None
) -> List[Dict[str, Any]]:
    try:
        conn = get_connection(db_path)
        with _lock:
            cur = conn.cursor()
            query = "SELECT * FROM readings WHERE 1=1"
            params: List[Any] = []
            if since is not None:
                query += " AND ts >= ?"
                params.append(since)
            if device:
                query += " AND device = ?"
                params.append(device)
            query += " ORDER BY id DESC LIMIT ?"
            params.append(limit)
            cur.execute(query, params)
            return [dict(r) for r in cur.fetchall()]
    except Exception as exc:
        logger.error("Failed to query readings: %s", exc)
        return []


def get_pump_events(
    since: Optional[float] = None,
    device: Optional[str] = None,
    limit: int = 100,
    db_path: Optional[str] = None
) -> List[Dict[str, Any]]:
    try:
        conn = get_connection(db_path)
        with _lock:
            cur = conn.cursor()
            query = "SELECT * FROM pump_events WHERE 1=1"
            params: List[Any] = []
            if since is not None:
                query += " AND ts >= ?"
                params.append(since)
            if device:
                query += " AND device = ?"
                params.append(device)
            query += " ORDER BY id DESC LIMIT ?"
            params.append(limit)
            cur.execute(query, params)
            return [dict(r) for r in cur.fetchall()]
    except Exception as exc:
        logger.error("Failed to query pump events: %s", exc)
        return []


def get_injections(
    since: Optional[float] = None,
    limit: int = 100,
    db_path: Optional[str] = None
) -> List[Dict[str, Any]]:
    try:
        conn = get_connection(db_path)
        with _lock:
            cur = conn.cursor()
            query = "SELECT * FROM injections WHERE 1=1"
            params: List[Any] = []
            if since is not None:
                query += " AND ts >= ?"
                params.append(since)
            query += " ORDER BY id DESC LIMIT ?"
            params.append(limit)
            cur.execute(query, params)
            return [dict(r) for r in cur.fetchall()]
    except Exception as exc:
        logger.error("Failed to query injections: %s", exc)
        return []
