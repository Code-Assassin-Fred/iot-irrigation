"""Terminal status dashboard for the Secure IoT Smart Irrigation System.

Displays current device states, recent readings, security events, and pump actions.
Strict UI constraints followed:
- Plain solid text table
- No emojis or icons
- Clear tabular output
"""

from datetime import datetime
import os
import sys
import time

from central.cfg import cfg
from central import storage


def format_ts(ts: float) -> str:
    if not ts or ts <= 0:
        return "Never"
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")


def render_dashboard() -> None:
    storage.init_db()
    states = storage.load_all_device_states()
    devices = cfg.devices()
    events = storage.get_events(limit=10)
    pumps = storage.get_pump_events(limit=5)

    print("=" * 80)
    print("SECURE IOT IRRIGATION SYSTEM - CENTRAL MONITOR")
    print("Timestamp: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 80)

    print("\n--- MONITORED DEVICES ---")
    print(f"{'Device ID':<12} | {'Enabled':<8} | {'Last Boot':<10} | {'Last Seq':<10} | {'Last Seen':<20} | {'Last Cmd ID':<11}")
    print("-" * 80)
    for d in devices:
        did = d["id"]
        enabled = "True" if d.get("enabled", True) else "False"
        st = states.get(did, {})
        boot = str(st.get("last_boot", 0))
        seq = str(st.get("last_seq", -1))
        seen = format_ts(st.get("last_seen", 0.0))
        cid = str(st.get("last_cmd_id", 0))
        print(f"{did:<12} | {enabled:<8} | {boot:<10} | {seq:<10} | {seen:<20} | {cid:<11}")

    print("\n--- RECENT SENSOR READINGS ---")
    readings = storage.get_readings(limit=5)
    print(f"{'Time':<20} | {'Device':<10} | {'Soil %':<8} | {'Temp C':<8} | {'Hum %':<8} | {'Lux':<8} | {'Lvl mm':<8} | {'Usable':<6}")
    print("-" * 80)
    for r in readings:
        t = format_ts(r["ts"])
        dev = r["device"]
        soil = f"{r['soil_pct']:.1f}"
        temp = f"{r['temp_c']:.1f}"
        hum = f"{r['hum_pct']:.1f}"
        lux = f"{r['lux']:.0f}"
        lvl = f"{r['lvl_mm']:.0f}"
        usable = "YES" if r["usable"] == 1 else "NO"
        print(f"{t:<20} | {dev:<10} | {soil:<8} | {temp:<8} | {hum:<8} | {lux:<8} | {lvl:<8} | {usable:<6}")

    print("\n--- RECENT SECURITY & SYSTEM EVENTS ---")
    print(f"{'Detected':<20} | {'Device':<10} | {'Class':<20} | {'Action':<10} | {'Sev':<4} | {'Detail':<20}")
    print("-" * 80)
    for e in events:
        t = format_ts(e["ts_detect"])
        dev = e["device"] or "N/A"
        cls_name = e["class"]
        act = e["action"]
        sev = str(e["severity"])
        det = (e["detail"][:28] + "..") if len(e.get("detail", "")) > 30 else e.get("detail", "")
        print(f"{t:<20} | {dev:<10} | {cls_name:<20} | {act:<10} | {sev:<4} | {det:<20}")

    print("\n--- RECENT PUMP ACTIVATIONS ---")
    print(f"{'Time':<20} | {'Device':<10} | {'Command':<10} | {'Duration (s)':<12} | {'Est Volume (ml)':<16} | {'Source':<8}")
    print("-" * 80)
    for p in pumps:
        t = format_ts(p["ts"])
        dev = p["device"]
        cmd = p["cmd"]
        dur = f"{p['dur_s']:.1f}"
        vol = f"{p['volume_ml_est']:.1f}"
        src = p["source"]
        print(f"{t:<20} | {dev:<10} | {cmd:<10} | {dur:<12} | {vol:<16} | {src:<8}")

    print("=" * 80 + "\n")


if __name__ == "__main__":
    render_dashboard()
