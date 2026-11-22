# Software Implementation and Testing Guide: Secure IoT Smart Irrigation System

**Module:** CN7024 Internet of Things
**Location in repo:** `docs/SOFTWARE_IMPLEMENTATION_GUIDE.md`
**Scope:** all software, all software tests, and the software side of the hardware integration. **The report is not covered here.**
**Self-contained:** you do not need `SOFTWARE_SPEC.md` or `HARDWARE_GUIDE.md` to follow this document. Everything you need from them is repeated here in the places where you use it.

---

## 0. How to use this guide

1. Read Sections 1 to 5 once, fully. They explain what you are building, the tools, the folder layout, the rules and the design choices.
2. Then work through **Section 6, phase by phase**. Each phase has: goal, steps, code, and an **exit test**. Do not start the next phase until the exit test passes.
3. Section 7 is the full **test plan** with tables to fill in with real measurements. Do not pre-fill results.
4. Section 8 covers moving from the simulator to the real device (firmware bring-up, calibration, safety).
5. Section 9 holds the checklists, risks and a final "definition of done".

**About design choices.** The assessed project requires you to *make and justify* certain choices (message format, thresholds, and so on). To keep you unblocked, Section 5 gives a **recommended default** for every choice. You may change any default, but whatever you finally use must be written in `docs/decision-log.md` with reasons and evidence, and **every team member must be able to explain it aloud**. Numbers marked *(placeholder)* are starting guesses; replace them using your own calibration and measurement data.

**Never write code you cannot explain.** If you copy a snippet from this guide, read it line by line first.

---

## 1. What you are building

An IoT irrigation system whose main contribution is **security and reliability**, not just automatic watering.

Brief requirements the software must make possible:

- At least **three sensor types and one actuator** (pump).
- Sensed data sent **securely** to a **central unit** that **makes decisions and sends commands** to the actuator.
- A **cloud platform** (ThingsBoard) with **data visualisation**.
- **Security mechanisms**, and a **demonstration** that they work.

The six things that must work together (your "novelty"):

1. Security built into the whole pipeline.
2. Real-time detection of abnormal behaviour (not just TLS plus a password).
3. Continued operation when the cloud or internet is down.
4. Irrigation decisions using several parameters, not one threshold.
5. Monitoring, security, decisions and actuation integrated and tested end to end.
6. Evaluation of attacks, latency and failures, not just sensor accuracy.

The final system is **lab-scale**: a small low-voltage pump watering a soil container.

### 1.1 Six-layer architecture

| Layer | Role | Where in code |
|---|---|---|
| 1. Sensor | Soil moisture, temperature, humidity, light, reservoir level, optional PIR | hardware + `firmware/` (or `tools/sim_device/`) |
| 2. Edge processing | Microcontroller reads, validates, prepares data | `firmware/` |
| 3. Secure communication | MQTT over TLS | `broker/`, firmware and central MQTT code |
| 4. Security monitoring | Identity, integrity, freshness, abnormal-behaviour checks | `central/` |
| 5. Decision-making | Whether and how much to water | `central/decision.py` |
| 6. Cloud monitoring and actuator | Dashboard, alerts, pump control | ThingsBoard, `central/`, firmware |

### 1.2 End-to-end data flow

```
 Sensors ─► Firmware (or simulator)
              │  builds signed message (HMAC), TLS client cert
              ▼
        MQTT broker (Mosquitto, TLS, ACL)
              │  topic: irrigation/<dev>/telemetry
              ▼
        Central unit (Python) ── pipeline steps 1-12
              │        │                │
              │        ├─► SQLite log   └─► ThingsBoard (validated data + alerts)
              ▼
   signed pump command: irrigation/<dev>/cmd
              ▼
        Firmware verifies command ─► safety layer ─► relay ─► pump
```

---

## 2. Technology and prerequisites

**Fixed by the project (do not change without a strong reason):**

| Area | Choice |
|---|---|
| Firmware | C/C++, Arduino framework via PlatformIO (or Arduino IDE) |
| Messaging | MQTT over TLS |
| Broker | Mosquitto (or equivalent) |
| Central unit and tools | Python 3.10 or newer |
| Cloud dashboard | ThingsBoard |
| Intrusion detection | Rule-based |
| Version control | Git |

**Install checklist (on the laptop that will run the broker and central unit):**

```bash
# Linux/WSL example; use the equivalent on macOS/Windows
sudo apt install mosquitto mosquitto-clients openssl git python3 python3-venv wireshark tshark
python3 -m venv .venv && source .venv/bin/activate
pip install paho-mqtt pytest pandas matplotlib
pip freeze > central/requirements.txt
```

- paho-mqtt 2.x requires `mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=...)`. If your code errors on the constructor, this is why.
- PlatformIO: install the VS Code extension or `pip install platformio`. Create the project with board `esp32dev` (ESP32) or `nodemcuv2` (ESP8266).
- Firmware libraries (PlatformIO `lib_deps`): `PubSubClient` (MQTT), `DHT sensor library` + `Adafruit Unified Sensor` (DHT22), `BH1750` (light), `ArduinoJson` (optional; see message format), mbedTLS comes with the ESP32 core.

### 2.1 Board: confirm before writing firmware

The university kit lists **ESP8266** boards and **no ESP32**. An ESP32 is **strongly recommended** and must be bought. Ask which board you will have before writing firmware, because it changes the constraints.

| Factor | ESP32 (recommended) | ESP8266 |
|---|---|---|
| Analog inputs | Several (use ADC1 pins when Wi-Fi is on) | **One only** |
| Memory for TLS plus integrity checks | Comfortable | Tight |
| Hardware crypto | Yes | Limited |
| Usable GPIOs | Plenty | Few (boot-strap pins) |
| Effect on this project | Everything fits | Drop PIR and buzzer; BH1750 (I2C) for light; the single ADC for soil moisture; client certificates may not fit, so use username/password plus HMAC |

Firmware must keep **all board-specific details (pins, ADC range, active level) in one place** so logic does not depend on the board.

---

## 3. Repository structure (monorepo)

```
iot-irrigation/
├── README.md                     # what it is, how to run everything from a clean clone
├── .gitignore                    # secrets, certs/keys, .venv, build output, *.db
├── docs/
│   ├── SOFTWARE_IMPLEMENTATION_GUIDE.md
│   ├── decision-log.md           # Section 5 table, kept up to date
│   ├── diagrams/                 # data-flow diagram, flowcharts, circuit
│   └── test-results/             # raw results, screenshots, CSVs, calibration.md
├── config/
│   ├── config.json               # SINGLE SOURCE: thresholds, timings, topics, pins
│   ├── devices.json              # registered devices (ids, enabled flag; NO keys)
│   ├── secrets/                  # GITIGNORED: per-device HMAC keys, command keys, ThingsBoard tokens
│   └── secrets.example/          # committed templates with fake values
├── firmware/                     # PlatformIO project
│   ├── platformio.ini
│   ├── include/config_generated.h  # GENERATED from config.json (commit it)
│   ├── include/secrets.h           # GITIGNORED (Wi-Fi, keys, certs)
│   ├── include/secrets.h.example
│   ├── src/ and lib/
│   └── bringup/                  # one small sketch per hardware bring-up stage
├── central/
│   ├── requirements.txt
│   ├── main.py
│   ├── cfg.py                    # loads config/config.json
│   ├── security.py               # canonical string, HMAC, freshness, sequence checks
│   ├── ids.py                    # intrusion detection rules
│   ├── decision.py               # multi-parameter engine + baseline mode
│   ├── pipeline.py               # the 12-step pipeline
│   ├── storage.py                # SQLite
│   ├── mqtt_io.py                # broker connection, publish commands
│   ├── dashboard_bridge.py       # ThingsBoard publishing
│   ├── logwatch.py               # tails broker log for refused connections
│   └── status.py                 # CLI: show state and recent events
├── broker/
│   ├── mosquitto.conf            # strict config (TLS, ACL, no plaintext)
│   ├── mosquitto-test.conf       # permissive test profile (defence-in-depth tests only)
│   ├── acl.conf
│   ├── gen_certs.sh              # CA, server cert, device certs
│   └── certs/                    # GITIGNORED output
├── dashboard/                    # ThingsBoard export JSON + SETUP.md
├── tools/
│   ├── gen_config.py             # config.json -> firmware/include/config_generated.h
│   ├── sim_device/               # simulated device
│   ├── attacks/                  # attack scripts
│   └── metrics/                  # metrics, comparison, charts
└── tests/                        # pytest tests for central + tools
```

**Rules for the repo (code review checklist):**

- **No secrets in Git** (keys, passwords, tokens, private certificates). Commit only `*.example` templates and keep real files in `.gitignore`. Scan before every release tag (`git log -p | grep -i -E "password|secret|token|BEGIN .*PRIVATE"`).
- **Every tunable number lives in `config/config.json`.** No magic numbers in code.
- **Every rejection path is logged.**
- **No crash on bad input**, ever.
- The README must let a new person run the simulator, central unit and tests from a clean clone.

### 3.1 Git workflow (also evidence for the Implementation section later)

- Shared remote (GitHub/GitLab). Short-lived **feature branches** named like `feat/central-pipeline`.
- **Pull requests with at least one reviewer** (rotate reviewers so everyone knows every module).
- Meaningful commit messages ("central: reject replay when seq <= last").
- **Tag releases:** `v0.1-sim` (simulator pipeline works), `v1.0-demo` (final).
- **Issue board** with one owner per task (GitHub Projects / Trello). Screenshot it at intervals.
- Automated tests run on every change. Locally: `pytest -q`. Optional CI: a GitHub Actions workflow that runs `pytest`. Save the test output.

---

## 4. Concepts you must understand first

Each team member should be able to explain these without notes. Spend an hour on this; it pays off in the viva.

- **MQTT:** topics, QoS 0/1/2, retained messages, last will (LWT), client IDs, ACLs.
- **TLS:** what it protects; how a CA and certificates work; why the client checks the server; why a device needs a roughly correct **clock** to validate certificates.
- **What TLS does not stop:** application-layer **replay**, and a compromised-but-legitimate client.
- **HMAC:** proves the sender knows a shared secret and the message was not changed; a plain hash does not, because anyone can compute it.
- **Replay attacks:** a captured valid message is dangerous; timestamps and sequence numbers each help, and each can fail alone (clock wrong; counter reset).
- **Range and rate-of-change checks;** the false-positive vs false-negative trade-off.
- **Hysteresis:** two thresholds instead of one so the pump does not chatter on and off.
- **Edge vs cloud processing.**
- **Soil moisture sensing:** capacitive vs resistive; why calibration is needed.
- **Metrics:** detection rate, false-positive rate, latency.

---

## 5. Design decisions with recommended defaults

Copy this table to `docs/decision-log.md` and fill the last columns as you go. The **Default** column is what the rest of this guide assumes.

| # | Decision | Recommended default | Why this default (short) |
|---|---|---|---|
| 1 | Board | ESP32 | Memory for TLS, ADC1 pins, enough GPIOs |
| 2 | Message format | JSON with a flat fixed field set and integer-scaled values (see 5.1) | Easy to debug, easy to sign, small enough |
| 3 | Integrity | **Both** TLS client certificate **and** per-device HMAC-SHA256 | TLS protects the link; HMAC protects each message at the application layer (replay/tamper that survives a compromised broker path) |
| 4 | Time source | NTP on the device (`pool.ntp.org`, or the laptop if offline); the central unit also checks clock difference | Certificates need a rough clock anyway |
| 5 | Sequence persistence | `boot` counter in flash (ESP32 NVS/Preferences) incremented **once per boot**, plus an in-RAM `seq` that restarts at 0 each boot | Only one flash write per boot, so little wear; an attacker cannot replay old messages after a reboot because `boot` rose |
| 6 | Freshness and ordering | Freshness window **±30 s** *(placeholder)*; accept `seq` strictly greater than last, allow gaps; buffered (offline) messages use a larger window (see 5.2) | Strict increase blocks replays; gaps tolerate loss |
| 7 | Broker authentication | Client certificates (CN = device ID) plus ACL; username/password fallback for ESP8266 | Identity comes from the certificate |
| 8 | TLS | TLS 1.2 minimum (1.3 where the toolchain supports it); private CA created by `gen_certs.sh` | Check what your toolchain supports |
| 9 | Detection limits | Table in 6.4 *(placeholders; replace with calibration data)* | Limits must come from your own data |
| 10 | Reject vs flag | Table in 6.4 | Clear, explainable |
| 11 | Decision method | Rule table with adjusted thresholds and hysteresis (6.5) | Explainable |
| 12 | Pump timings | Pulse length from measured flow rate; 3 s pulses, 60 s soak *(placeholders)* | Small container |
| 13 | Edge vs central authority | Central unit decides when connected; device local rules only when the central unit is unreachable; **safety limits always win** | Single decision-maker avoids disagreement |
| 14 | Storage | SQLite | Queryable for metrics, single file |
| 15 | Dashboard path | Central unit → ThingsBoard, **after** validation | Never show unvalidated data to operators |
| 16 | Performance and reliability targets | Section 5.3 *(placeholders)* | Tests are judged against targets you set |
| 17 | Test repetitions | 10 runs per scenario *(placeholder)* | Enough for a spread |

### 5.1 Message formats (recommended)

**Topics** (all device IDs look like `dev-001`; central ID is `central`):

| Topic | Publisher | Subscriber | Content |
|---|---|---|---|
| `irrigation/<dev>/telemetry` | device | central | live signed reading |
| `irrigation/<dev>/events` | device | central | signed **buffered** (offline) readings, sent after reconnect |
| `irrigation/<dev>/status` | device (retained, with Last Will) | central | `online` / `offline` |
| `irrigation/<dev>/cmd` | **central only** | device (and central, to detect rogue commands) | signed pump command |
| `irrigation/<dev>/ack` | device | central | signed command acknowledgement and pump state |

**Telemetry payload** (JSON, flat, integers only so the signature is easy to reproduce on both sides):

```json
{"v":1,"dev":"dev-001","boot":7,"seq":42,"ts":1767225600,"buf":0,
 "soil":2310,"temp":245,"hum":551,"lux":320,"lvl":123,"pir":0,"pump":0,"flags":0,
 "mac":"<64 hex chars>"}
```

| Field | Meaning |
|---|---|
| `v` | protocol version (1) |
| `dev` | device ID, must match the topic and the certificate CN |
| `boot` | boot counter from flash |
| `seq` | message counter since this boot (starts at 0) |
| `ts` | Unix time in seconds (from NTP) |
| `buf` | 0 = live, 1 = buffered/offline message |
| `soil` | raw ADC reading (central converts to percent using calibration) |
| `temp` | temperature in tenths of °C (245 = 24.5 °C) |
| `hum` | relative humidity in tenths of % (551 = 55.1 %) |
| `lux` | light in lux (or raw ADC if LDR) |
| `lvl` | water-surface distance from the ultrasonic sensor, in mm (larger = less water) |
| `pir` | 0/1 motion (0 if not fitted) |
| `pump` | 0/1 pump currently on |
| `flags` | bitmask of device-side sensor faults (bit0 soil, bit1 DHT, bit2 light, bit3 ultrasonic) |
| `mac` | HMAC-SHA256, lowercase hex |

A sensor that failed to read sends the value `-1` and sets its flag bit.

**Canonical string for the MAC (do not sign the raw JSON; JSON key order and spacing differ between languages):**

```
v|dev|boot|seq|ts|buf|soil|temp|hum|lux|lvl|pir|pump|flags
```

Join the field values **in exactly this order with `|`**, as decimal integers (no spaces, no leading zeros). Example: `1|dev-001|7|42|1767225600|0|2310|245|551|320|123|0|0|0`. MAC = `HMAC_SHA256(device_key, canonical_string)` in hex. Compare with a **constant-time** comparison (`hmac.compare_digest`).

**Command payload** (central → device):

```json
{"v":1,"dev":"dev-001","cid":88,"ts":1767225630,"cmd":"pump_on","dur":3,"mac":"..."}
```

- `cmd` is `pump_on` (with `dur` seconds) or `pump_off`.
- `cid` is a **command counter** that only ever increases (central stores it in SQLite so it survives restarts; the device stores the last accepted one in flash and rejects `cid <= last`).
- Canonical string: `v|dev|cid|ts|cmd|dur`. Signed with a **separate command key** (`cmd_key`) so a stolen telemetry key cannot forge commands.
- The device accepts a command only if: MAC valid, `|now - ts| <= 15 s` *(placeholder)*, `cid` greater than the last accepted, and the safety layer agrees.

**Ack payload** (device → central): signed with the telemetry key; fields `v, dev, boot, seq, ts, cid, result (0=ok, 1=rejected-mac, 2=rejected-stale, 3=rejected-safety, 4=rejected-cid), pump`. Canonical: `v|dev|boot|seq|ts|cid|result|pump`. (The ack shares the `boot`/`seq` counter with telemetry.)

### 5.2 Freshness and sequence rules (the replay defence)

The central unit keeps, per device: `last_boot`, `last_seq`, `last_seen`.

For a **live** message (`buf = 0`):

1. `abs(now - ts) <= freshness_window_s` (default 30), otherwise **reject: stale**.
2. If `boot > last_boot`: accept, set `last_boot = boot`, `last_seq = seq`.
3. If `boot == last_boot` and `seq > last_seq`: accept, update `last_seq`. (Gaps are fine: packets can be lost.)
4. Anything else: **reject: replay or out-of-order**.
5. If `boot < last_boot`: **reject: replay (old boot)**.

For a **buffered** message (`buf = 1`, sent after an outage): freshness uses `buffered_window_s` (default 3600) *(placeholder)*, but rules 2 to 5 still apply, so each buffered event is accepted **once** and in order. Buffered messages are stored in the log but **must not trigger pump commands** (they are history).

If the device clock is wrong, live messages will be rejected as stale. This is a **detectable, safe failure** (the pump does not run on those readings). Document this behaviour; it is a viva question.

### 5.3 Performance and reliability targets (placeholders; measure and adjust)

| Target | Placeholder value |
|---|---|
| Sensor sampling/reporting interval | 10 s (security detection latency depends on it; soil changes slowly) |
| Communication latency (device send → central receive) | < 500 ms typical, < 2 s worst case |
| Irrigation response time (decision → pump on) | < 2 s |
| Detection latency (injection → logged event) | < 2 s |
| Detection rate (per attack class) | ≥ 95 % |
| False-positive rate on normal scenario | 0 over 30 simulated minutes; < 1 % overall |
| Local operation during outage | at least 10 minutes, safe policy followed |
| Offline success rate | ≥ 90 % of required local operations correct |

---

## 6. Build phases

Each phase ends with an **exit test**. Commit and tag when it passes.

| Phase | Work | Exit criterion |
|---|---|---|
| 0 | Repo, folders, config, `.gitignore`, README stub, issue board | Clean clone has the structure; tasks assigned |
| 1 | Simulated device → local broker → central unit prints | Readings flow end to end (no security yet) |
| 2 | Broker TLS, per-device identity, ACL | Valid client connects; unknown/invalid refused |
| 3 | Signed messages; freshness and order checks | Replay and tamper tests reject correctly |
| 4 | Intrusion detection rules and event log | All 6 detection classes fire on injected attacks |
| 5 | Decision engine plus baseline mode | Same scenarios produce logged decisions in both modes |
| 6 | Signed pump commands; command-side checks | Unauthorised command rejected |
| 7 | ThingsBoard dashboard | All widgets show live simulated data |
| 8 | Firmware | Passes bench tests (Section 8) |
| 9 | Offline/edge mode and reconnection | Disconnection tests pass on simulator, then hardware |
| 10 | Metrics, comparison run, results | Tables filled with real data |
| 11 | Freeze, tag, final README, demo script | Tagged release runs from a clean clone |

Hardware may arrive early; phases 8 and 9 can overlap with others. The simulator means you are never blocked.

---

### Phase 0: Repo and configuration

**Steps**

1. Create the repo and the folder tree in Section 3. Add `.gitignore`:
   ```
   .venv/
   __pycache__/
   *.db
   config/secrets/
   broker/certs/
   firmware/include/secrets.h
   firmware/.pio/
   *.log
   ```
2. Write `config/config.json`. Starting content (all numbers are placeholders to be replaced after calibration):

```json
{
  "topics": {
    "telemetry": "irrigation/{dev}/telemetry",
    "events":    "irrigation/{dev}/events",
    "status":    "irrigation/{dev}/status",
    "cmd":       "irrigation/{dev}/cmd",
    "ack":       "irrigation/{dev}/ack"
  },
  "broker": {"host": "localhost", "tls_port": 8883, "test_port": 8884},
  "timing": {
    "report_interval_s": 10,
    "freshness_window_s": 30,
    "buffered_window_s": 3600,
    "cmd_freshness_s": 15,
    "silent_after_s": 35,
    "offline_after_s": 60
  },
  "pins_esp32": {
    "soil": 34, "dht": 4, "i2c_sda": 21, "i2c_scl": 22, "ldr": 35,
    "trig": 5, "echo": 18, "pir": 27, "relay": 26, "buzzer": 25, "led": 2
  },
  "relay": {"active_level": "HIGH"},
  "soil_calibration": {"air_raw": 3000, "water_raw": 1200},
  "limits": {
    "soil_pct":   {"min": 0,   "max": 100},
    "temp_c":     {"min": -10, "max": 60},
    "hum_pct":    {"min": 0,   "max": 100},
    "lux":        {"min": 0,   "max": 100000},
    "lvl_mm":     {"min": 30,  "max": 400}
  },
  "rate_limits_per_min": {
    "soil_pct": 8, "temp_c": 3, "hum_pct": 15, "lux": 20000, "lvl_mm": 60
  },
  "stuck_samples": 30,
  "ids": {
    "repeat_before_flag": 1,
    "lockout_rejects": 5,
    "lockout_window_s": 60,
    "lockout_duration_s": 300
  },
  "decision": {
    "mode": "multi",
    "soil_on_pct": 30,
    "soil_off_pct": 40,
    "trend_window_samples": 6,
    "rising_trend_pct_per_min": 0.5,
    "hot_temp_c": 30,
    "dry_hum_pct": 40,
    "humid_hum_pct": 80,
    "bright_lux": 20000,
    "pulse_s": 3,
    "soak_s": 60,
    "max_pulses_per_hour": 6,
    "low_water_lvl_mm": 250
  },
  "pump": {"max_run_s": 5, "min_soak_s": 60, "flow_ml_per_s": 2.0}
}
```

3. Write `config/devices.json`:
   ```json
   {"devices": [{"id": "dev-001", "enabled": true}]}
   ```
   Keys are stored separately: `config/secrets/dev-001.key` (telemetry HMAC key), `config/secrets/dev-001.cmdkey` (command key). Each is 32 random bytes in hex. Generate with `openssl rand -hex 32`. Commit `config/secrets.example/` with fake values.
4. Write `tools/gen_config.py`: reads `config.json` and writes `firmware/include/config_generated.h` with `#define`s for pins, intervals, limits, relay level, pump safety limits. Run it whenever the config changes. **Acceptance:** changing a threshold in `config.json` changes behaviour everywhere with no code edits.
5. Write `central/cfg.py`: loads the JSON once and exposes it (`cfg.get("decision", "soil_on_pct")`). Add a unit test that every key your code reads exists.
6. README stub, issue board, assign owners.

**Exit test:** a clean clone shows the full structure; `python tools/gen_config.py` produces the header; tasks are assigned.

---

### Phase 1: Simulator, plain broker and central unit (no security yet)

**Goal:** prove data flows end to end. Use a temporary plaintext broker for this phase only.

**1.1 Temporary broker.** `mosquitto -c broker/mosquitto-dev.conf` with:
```
listener 1883 127.0.0.1
allow_anonymous true
```
(Never use this config after Phase 2.)

**1.2 Simulated device (`tools/sim_device/sim_device.py`).** Requirements:

- Behaves like the real device from the broker's and central unit's point of view: same topics, same message format, same signing (added in Phase 3), same identity mechanism (added in Phase 2).
- Generates plausible values: a **slowly drying soil**, daily temperature/humidity/light variation, small noise.
- **Scriptable and repeatable:** `random.Random(seed)`; same seed gives identical data.
- Receives pump commands and reports pump state (a pulse raises soil moisture by a configurable gain per second; evaporation lowers it).
- Supports **multiple instances with different identities** (`--dev dev-002`), needed for the unknown-device and unauthorised-command tests.
- Fault injection by **one command-line option each**.

CLI (suggested):
```
python -m tools.sim_device --dev dev-001 --seed 1 --scenario normal --minutes 30 \
       [--fault stuck:soil | spike:temp | oor:hum | missing:lux] [--speed 6]
```
`--speed N` shortens the sampling interval and advances the physics N times faster per sample; **timestamps remain real wall-clock time** so freshness checks still work.

Simple physics model (adjust to your calibration):
```python
# per sample, dt_min = simulated minutes elapsed
evap = base_rate * (1 + 0.04*(temp_c-20)) * (1 + 0.5*lux/50000) * (1 - hum/150)   # % per minute
soil_pct = max(0.0, soil_pct - evap*dt_min) + noise
if pump_on: soil_pct = min(100, soil_pct + pump_gain_pct_per_s * seconds_on)
temp_c = 22 + 6*sin(2*pi*(t_hours-9)/24)         # daily swing
hum_pct = 60 - 15*sin(2*pi*(t_hours-9)/24)
lux = max(0, 20000*sin(pi*(t_hours-6)/12))        # daylight 06-18
```
Convert soil % back to a raw ADC value using the calibration (`raw = air_raw - pct/100*(air_raw-water_raw)`) so the central unit does the same conversion as for real hardware.

**Named scenarios** (define as small dicts of starting conditions): `dry_hot_lowhum`, `dry_cool_humid`, `wet_hot`, `borderline`, `normal`.

> **Decision to log:** how realistic the physics is and how you justify simulated results. Write down that the simulator tests your **logic**; only hardware tests validate **physical behaviour**.

**Acceptance for the simulator:**
- A `normal` scenario runs 30 simulated minutes with **zero false alarms** (checked after Phase 4).
- Each fault type is selectable with one option.
- Same seed gives identical data (write a pytest that runs twice and compares).

**1.3 Central unit v0 (`central/main.py`).** Connect with paho, subscribe `irrigation/+/telemetry`, print each payload. Structure so that each pipeline step becomes a function in `pipeline.py` later.

**Exit test:** run broker, central, simulator; readings print every interval.

---

### Phase 2: Broker TLS, identity, access control

**2.1 `broker/gen_certs.sh`** (adapt; run once; outputs to `broker/certs/`, which is gitignored):

```bash
#!/usr/bin/env bash
set -euo pipefail
OUT=broker/certs; mkdir -p $OUT; cd $OUT

# 1) Certificate authority (valid 1 year)
[ -f ca.key ] || openssl genrsa -out ca.key 2048
[ -f ca.crt ] || openssl req -x509 -new -key ca.key -sha256 -days 365 \
    -subj "/CN=Irrigation-CA" -out ca.crt

# 2) Broker (server) certificate: SAN must include the name/IP devices connect to
SAN="${BROKER_SAN:-DNS:localhost,IP:127.0.0.1}"     # e.g. BROKER_SAN="DNS:localhost,IP:192.168.1.10"
openssl genrsa -out server.key 2048
openssl req -new -key server.key -subj "/CN=broker" -out server.csr
printf "subjectAltName=%s\nextendedKeyUsage=serverAuth\n" "$SAN" > server.ext
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial \
    -out server.crt -days 365 -sha256 -extfile server.ext

# 3) Add a client (device or central): ./gen_certs.sh add <name>
```
Add a second mode `add <name>` that creates `<name>.key`, a CSR with `/CN=<name>`, and signs it with `extendedKeyUsage=clientAuth`. Document the steps to add a device in `broker/README.md` (run the script; copy `ca.crt`, `<name>.crt`, `<name>.key` onto the device; add the ID to `config/devices.json`; add its secret keys under `config/secrets/`).

Create certificates for `central`, `dev-001`, `dev-002` (for unauthorised-command tests) and `rogue` (a valid certificate that is **not** registered in `devices.json`, for unknown-device tests).

> **Decision to log:** if the broker's address changes between lab and demo venue, the server certificate SAN must match. Options: regenerate the server certificate with `BROKER_SAN` set to the new IP; use a fixed hostname; or run the broker on a laptop hotspot with a fixed IP. Decide before the demo day.

**2.2 `broker/mosquitto.conf` (strict):**
```
per_listener_settings true
listener 8883
cafile   broker/certs/ca.crt
certfile broker/certs/server.crt
keyfile  broker/certs/server.key
tls_version tlsv1.2
require_certificate true
use_identity_as_username true
allow_anonymous false
acl_file broker/acl.conf
log_dest file broker/mosquitto.log
log_type error
log_type warning
log_type notice
log_type information
connection_messages true
```
No plaintext listener. (`tls_version tlsv1.2` sets the *protocol*; check your Mosquitto version docs for allowing 1.3 as well.)

**2.3 `broker/acl.conf`:**
```
# Central unit
user central
topic read  irrigation/+/telemetry
topic read  irrigation/+/events
topic read  irrigation/+/status
topic read  irrigation/+/ack
topic read  irrigation/+/cmd
topic write irrigation/+/cmd

# Every device (identity = certificate CN), only its own topics
pattern write irrigation/%u/telemetry
pattern write irrigation/%u/events
pattern write irrigation/%u/status
pattern write irrigation/%u/ack
pattern read  irrigation/%u/cmd
```
Because `%u` is the certificate CN, a device cannot publish to another device's topic or to any `cmd` topic.

**2.4 Strict vs test profile.** `broker/mosquitto-test.conf` listens on a different port (8884) with the same TLS but **no ACL** (`allow_anonymous false`, `acl_file` removed). Use it **only** to prove the defence-in-depth layers (central-side and device-side checks) because the strict broker would block those attacks first. Never use it in the demo.

**2.5 Central and simulator connect with TLS.** Example (paho):

```python
client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="central")
client.tls_set(ca_certs="broker/certs/ca.crt",
               certfile="broker/certs/central.crt",
               keyfile="broker/certs/central.key")
client.connect("localhost", 8883, keepalive=30)
```

**2.6 Broker log watcher (`central/logwatch.py`).** Refused connections never reach the central unit, but they are **detection class 3** events. Tail `broker/mosquitto.log` and, on lines indicating a failed TLS handshake or "not authorised", create an `UNKNOWN_DEVICE` event (action `refused_at_broker`). Keep it simple: a thread that reads new lines and matches substrings; make the match strings configurable (they differ between Mosquitto versions; check your log output first).

**Exit test:**
- `mosquitto_pub` without certificate is refused.
- A client trusting a **wrong CA** refuses to connect (proves TLS validation does something).
- A valid client publishing to another device's topic is blocked (check the log).
- Capture traffic with Wireshark/tshark on port 8883: **no readable sensor data**. Save a screenshot. (Evidence for test S7.)

---

### Phase 3: Message authentication, freshness and order

**3.1 `central/security.py`**

```python
import hmac, hashlib, time

FIELDS = ["v","dev","boot","seq","ts","buf","soil","temp","hum","lux","lvl","pir","pump","flags"]

def canonical(msg: dict) -> str:
    return "|".join(str(int(msg[f])) if f != "dev" else msg["dev"] for f in FIELDS)

def sign(key: bytes, msg: dict) -> str:
    return hmac.new(key, canonical(msg).encode(), hashlib.sha256).hexdigest()

def verify(key: bytes, msg: dict) -> bool:
    try:
        return hmac.compare_digest(sign(key, msg), str(msg.get("mac", "")))
    except Exception:          # missing/garbled field -> not valid, never crash
        return False
```

Implement the same for commands (fields `v|dev|cid|ts|cmd|dur`) and acks.

**3.2 Freshness and order (`security.py`)**, following Section 5.2:

```python
def check_fresh_and_ordered(state, msg, now, cfg):
    """Return (ok: bool, reason: str). Does NOT mutate state; caller updates on accept."""
    window = cfg.buffered_window_s if msg["buf"] else cfg.freshness_window_s
    if abs(now - msg["ts"]) > window:                  return False, "stale"
    if msg["boot"] < state.last_boot:                  return False, "old_boot_replay"
    if msg["boot"] == state.last_boot and msg["seq"] <= state.last_seq:
                                                       return False, "replay_or_out_of_order"
    return True, "ok"
```
Update `last_boot`/`last_seq` **only after** the message passes every check and is accepted. A message that fails must never change state (otherwise an attacker can poison the counters).

**3.3 Simulator signing.** The simulator uses the same `sign()` with `config/secrets/<dev>.key`, increments `seq` per message, and increments `boot` when the simulator process starts (persist in `tools/sim_device/state_<dev>.json`, gitignored) to mimic reboot.

**3.4 Central pipeline v1 (`central/pipeline.py`).** Implement steps 1 to 4 of the 12-step pipeline (full list in 6.3.1). A rejected message **must not reach later steps**.

**Exit test:** `pytest tests/test_security.py` covers: good message accepted; wrong key rejected; changed `soil` value rejected; resent old message rejected (replay); old `boot` rejected; stale `ts` rejected; malformed JSON rejected without crash.

---

### Phase 4: Intrusion detection and event logging

#### 6.3.1 The central pipeline (every incoming message, in this order)

1. **Receive** the reading (parse JSON; never crash on bad input).
2. **Authenticate the sending device:** device ID in the payload must equal the topic's device ID, be registered and enabled in `devices.json`, and not be locked out.
3. **Verify integrity:** HMAC check.
4. **Check timestamp and sequence number** (Section 5.2).
5. **Validate the sensor values** (convert raw to engineering units; range check; device-side flags).
6. **Detect abnormal behaviour** (rate-of-change, stuck, silent, etc.).
7. **Update the current environmental state** for that device (only with accepted, unflagged data).
8. **Evaluate irrigation requirements** (decision engine).
9. **Check safety conditions** (reservoir, pump limits, security flags).
10. **Authorise or reject pump activation.**
11. **Record the event** (SQLite).
12. **Update the cloud dashboard** (ThingsBoard).

**Hard rule:** a message that fails steps 2 to 4 is rejected, logged and **cannot influence any decision**. A message with a flagged value (step 5/6) is stored for the record but excluded from the decision input.

Suggested shape:

```python
@dataclass
class Result:
    accepted: bool           # passed 2-4
    usable: bool             # passed 5-6 (may be used for decisions)
    events: list             # Event objects created along the way
    command: dict | None     # pump command to publish, if any

def process(raw_topic, raw_payload, now) -> Result:
    ...
```
Wrap the call site in `try/except Exception` that logs an `INTERNAL_ERROR` event and continues.

**Per-device state (kept in memory and mirrored to SQLite so it survives restart):** `last_boot, last_seq, last_seen, recent_readings (deque), lockout_until, reject_times (deque), last_cmd_id, last_pump_start, pulses_last_hour`.

**What "reject", "flag", "quarantine" mean (default):**

| Term | Meaning |
|---|---|
| **Reject** | Message dropped before any state update or decision. Used for failures in steps 2 to 4. Logged. |
| **Flag** | Message stored with a flag; excluded from decisions; may raise a dashboard alert. Used for value anomalies (steps 5 to 6). |
| **Ignore** | Logged only (informational), for example a retained status message echo. |
| **Quarantine** | After `lockout_rejects` rejects within `lockout_window_s`, the device is locked out for `lockout_duration_s`: all its messages are rejected and **no pump command is issued** for it until the lockout expires or an operator clears it. |

#### 6.4 Intrusion detection rules (`central/ids.py`, separately testable)

Detect and log these **six classes**:

| # | Class | Detected how | Default action |
|---|---|---|---|
| 1 | `ABNORMAL_VALUE` | Value outside `limits` in config (after calibration conversion), or device-side fault flag | flag |
| 2 | `RATE_OF_CHANGE` | `abs(value - previous_value) / minutes_elapsed` greater than `rate_limits_per_min` (skip soil rate check for 2 sample intervals after a pump pulse because watering legitimately raises moisture) | flag |
| 3 | `UNKNOWN_DEVICE` | Device ID not registered/enabled; payload ID differs from topic ID; refused connection seen in broker log | reject |
| 4 | `REPLAY` | Stale timestamp, or `seq` not greater than last, or old `boot` | reject |
| 5 | `UNAUTHORISED_COMMAND` | A message on any `irrigation/+/cmd` topic that the central unit did not send (no matching `cid` in its sent list) or whose MAC fails | reject (logged; device also refuses) |
| 6 | `TAMPERED_MESSAGE` | HMAC mismatch | reject |

Optional extras: `STUCK_SENSOR` (same value for `stuck_samples` samples), `SENSOR_SILENT` (no message for `silent_after_s`; device shown offline after `offline_after_s`), `MOTION` (PIR active), `CROSS_SENSOR` (for example soil jumps wet while no pump ran).

**Event record (SQLite table `events`):**

| Column | Content |
|---|---|
| `id` | autoincrement |
| `ts_detect` | Unix time (float) of detection |
| `ts_msg` | message timestamp if known |
| `device` | device ID or null |
| `class` | one of the six (or extra) names |
| `action` | `rejected`, `flagged`, `ignored`, `refused_at_broker` |
| `severity` | 1 info, 2 warning, 3 critical |
| `detail` | human-readable "why", including the numbers (for example `soil_pct 91.2 -> 12.0 in 10 s, limit 8 %/min`) |

Other tables: `readings(ts, device, soil_pct, temp_c, hum_pct, lux, lvl_mm, usable)`, `decisions(ts, device, mode, action, reason)`, `pump_events(ts, device, cmd, dur_s, volume_ml_est, source)`, `devices(device, last_boot, last_seq, last_seen, last_cmd_id)`, `injections(ts, attack, params)` (written by attack scripts, used by metrics). **Never store secrets.**

> **Decision to log:** a single bad reading is **flagged immediately** (default `repeat_before_flag = 1`). Raise it to 2 or 3 to reduce false alarms at the cost of slower detection; your false-positive metric measures exactly this trade-off.

> **Decision to log:** thresholds must come from your **calibration data and physical reasoning**. Be ready to explain how fast real soil moisture can change in your container.

> **Limits to acknowledge later in the report:** rule-based detection cannot catch attacks that stay inside the rules (for example slowly drifting values). ML-based detection is future work.

**Exit test:** `pytest tests/test_ids.py` covers each class with a positive and a negative case, and the 30-minute `normal` scenario produces **zero** events of classes 1 and 2 (false alarms).

---

### Phase 5: Decision engine and baseline mode

**Requirements (`central/decision.py`):**

- Inputs: soil moisture, temperature, humidity, light, **short-term trend**, reservoir level.
- **Never** authorise watering on invalid, stale, flagged or security-affected data.
- **Hysteresis:** start watering below `soil_on_pct`, consider watering complete only above `soil_off_pct`.
- Water in **short pulses followed by a soak interval**; respect pump safety limits.
- **Record the reason for every decision**, including "no action".
- A **baseline mode** (`decision.mode = "baseline"`): conventional soil-threshold-only controller, selectable by config, run on identical scenarios.

**Default multi-parameter rule table (explainable; justify each rule with agronomic/physical reasoning later):**

Compute an **adjusted start threshold**:

```
start = soil_on_pct
if temp_c  >= hot_temp_c:    start += 5     # hot: faster evaporation, water earlier
if hum_pct <= dry_hum_pct:   start += 3     # dry air: faster evaporation
if hum_pct >= humid_hum_pct: start -= 3     # humid air: slower drying
if lux     >= bright_lux:    start += 2     # strong light: more evaporation
```
Then decide, in this order (first match wins; every branch logs a reason):

1. No usable data / data stale / security flag active / device locked out → **no action** (reason says which).
2. Reservoir low (`lvl_mm >= low_water_lvl_mm`) → **no action** and raise a `LOW_WATER` warning.
3. Soak interval not yet elapsed since last pulse (`soak_s`) → **no action** ("soaking").
4. Pulses in the last hour ≥ `max_pulses_per_hour` → **no action** ("rate limit").
5. Soil trend rising faster than `rising_trend_pct_per_min` → **no action** ("recently watered, still rising"). Trend = least-squares slope of the last `trend_window_samples` usable soil readings.
6. Watering "in progress" state: if soil ≥ `soil_off_pct` → clear the in-progress state, **no action**.
7. If soil ≤ `start` (or in-progress and soil < `soil_off_pct`) → **pump pulse** of `pulse_s` seconds; set in-progress; record time.
8. Otherwise → no action ("moisture adequate").

**Baseline mode:** only rule 1 (valid data), rule 3 (soak), rule 2 (low water, safety) and: if soil ≤ `soil_on_pct` → pulse; else no action. (Same safety limits, so the comparison is fair.)

**Estimated water used** per approach = sum of `dur_s * flow_ml_per_s` over pulses. Replace `flow_ml_per_s` with your measured value (Section 8.3).

**Scenario table to run (design your own cases and expected outcomes; example):**

| Scenario | Soil | Temp | Hum | Light | Expected multi-parameter decision | Expected baseline decision |
|---|---|---|---|---|---|---|
| dry_hot_lowhum | 28 % | 33 °C | 30 % | high | water (start raised to about 40) | water |
| dry_cool_humid | 31 % | 18 °C | 85 % | low | no action (start lowered to about 27) | no action (31 > 30) |
| wet_hot | 60 % | 34 °C | 35 % | high | no action | no action |
| borderline | 32 % | 31 °C | 35 % | high | water (start about 40) | **no action** (32 > 30) |

The `borderline` case is where the approaches differ. Run them all, **log the decisions**, and report only what you measure.

**Exit test:** `pytest tests/test_decision.py`: each table row; **no chattering** when soil hovers around the limit (simulate 100 samples oscillating around `soil_on_pct` and assert the number of pump events is small and respects soak/pulse limits); **no pump command while any security flag is active**.

---

### Phase 6: Signed pump commands and command-side checks

**Central side (`mqtt_io.py` / `pipeline.py`):**

1. Build the command: increment `cid` (stored in SQLite, so it survives restarts), set `ts = now`, sign with the **command key**, publish on `irrigation/<dev>/cmd` with QoS 1, **not retained** (a retained command would re-run after reconnect).
2. Record `cid` in a "sent commands" set (last N) and in `pump_events`.
3. Subscribe to `irrigation/+/cmd` (the ACL lets the central unit read it). Any command message whose `cid` is not in the sent set, or whose MAC is invalid, is class 5 `UNAUTHORISED_COMMAND`.
4. Process acks: verify MAC, update pump state, log result.

**Device/simulator side:** accept a command only if:
- MAC valid (command key),
- `abs(now - ts) <= cmd_freshness_s`,
- `cid > last_accepted_cid` (persist the last accepted `cid`),
- `dur <= pump.max_run_s`,
- the safety layer allows it (reservoir not low, soak interval elapsed),

and send an ack with the result code. **Anything else: do not run the pump; send an ack with the rejection code.**

**Optional dashboard-triggered commands:** if the dashboard can command the pump, those requests must go **through the central unit** and pass the same checks; never straight to the device.

**Exit test:** `pytest tests/test_commands.py` plus a manual run on the test broker profile: `dev-002` (or `rogue`) publishes a forged command to `irrigation/dev-001/cmd`; the simulated pump does **not** run; the central unit logs `UNAUTHORISED_COMMAND`. On the strict broker, the same publish is blocked by the ACL (record both results).

---

### Phase 7: ThingsBoard dashboard

**Goal:** the dashboard shows live sensor readings, soil moisture, temperature and humidity, pump status, pump activation history, security alerts, and device connectivity (online/offline).

**Hosting options (decide and log):** ThingsBoard Cloud (`thingsboard.cloud`, free tier limits), or self-hosted Community Edition on a laptop/VM (docker). Consider demo-day reliability; keep the local broker and central unit working even when ThingsBoard is unreachable.

**Data path:** the central unit publishes **validated** data to ThingsBoard (never raw device data):
- Create one ThingsBoard **device** per irrigation device; copy its **access token** into `config/secrets/<dev>.tbtoken` (gitignored).
- Publish telemetry via MQTT: topic `v1/devices/me/telemetry`, username = access token (port 1883 local, 8883 TLS for cloud), payload e.g.
  ```json
  {"soil_pct": 34.2, "temp_c": 24.5, "hum_pct": 55.1, "lux": 320, "lvl_mm": 123,
   "pump_on": 0, "last_decision": "no_action", "alert_count": 3, "last_alert": "REPLAY"}
  ```
- Publish **attributes** on `v1/devices/me/attributes` (for example `mode`, `locked_out`).
- Connectivity: ThingsBoard's built-in `active` attribute plus an **inactivity timeout** gives online/offline; alternatively the central unit sets an attribute `online` from the device's status messages. Use whichever works and document it.
- Pump activation history: publish a telemetry point `pump_event = 1` (with `dur_s`) at each activation and show it in a table or timeseries widget.
- **Alarm rules:** create a rule on `alert_count` increasing (or on `last_alert` not empty) so a security alert appears as an alarm; create an inactivity alarm for offline devices.
- **Widgets:** time-series chart (soil, temp, humidity), gauge or value card (soil %), pump status card, pump events table, alarms table, device connectivity card.

**Deliverables for this phase:** `dashboard/SETUP.md` (device creation, credentials, data path, widgets, alarm rules; so someone else can recreate it), the **exported dashboard JSON** committed to `dashboard/`, and screenshots saved to `docs/test-results/` for normal operation, an alert, and an offline device.

**`central/dashboard_bridge.py`:** publish asynchronously with a short timeout so ThingsBoard being down **never blocks** the pipeline (R2 test).

**Exit test:** with the simulator running, all widgets update; an injected attack shows an alert within a reasonable time; stopping the simulator shows the device offline.

---

## 7. Test plan

Fill the **Result** column with real measurements and keep raw evidence in `docs/test-results/`. Do not pre-fill results.

### 7.1 Automated unit and integration tests (`pytest`, run locally and on every change)

| ID | Module | Passing case | Failing case |
|---|---|---|---|
| U1 | Step 1 receive/parse | valid JSON accepted | invalid JSON, empty payload, missing fields, wrong types: handled, logged, no crash |
| U2 | Step 2 authenticate | registered device | unknown device; ID mismatch topic vs payload; disabled device; locked-out device |
| U3 | Step 3 integrity | correct MAC | wrong key; any single field changed; missing `mac` |
| U4 | Step 4 freshness/order | in-window, higher seq | stale ts; equal seq; lower seq; old boot; future ts beyond window |
| U5 | Step 5 validation | in-range values | each sensor out of range; device-side fault flag |
| U6 | Step 6 detection | normal drift | spike; stuck value; silence |
| U7 | Step 7 state update | accepted usable message updates state | rejected message leaves state **unchanged** |
| U8 | Step 8 decision | scenario table rows | no decision on unusable data |
| U9 | Step 9 safety | pump allowed within limits | low reservoir; soak not elapsed; max pulses per hour |
| U10 | Step 10 authorise | pulse authorised | blocked while security flag/lockout active |
| U11 | Step 11 record | event row written | DB write error does not crash the pipeline |
| U12 | Step 12 dashboard | publish succeeds | ThingsBoard unreachable: pipeline continues |
| U13 | Hysteresis | one pulse then soak | no chattering in oscillating input |
| U14 | Commands | valid, fresh, higher `cid` | bad MAC; stale; reused `cid`; `dur` above max |
| U15 | Simulator | same seed gives identical data | different seed differs |
| U16 | Config | every key used exists | missing key fails loudly at startup |
| U17 | **Fuzz** | 10,000 random or malformed payloads (random bytes, truncated JSON, huge numbers, wrong types, unicode) through `process()` | **zero crashes**; every rejected message produced a log entry and **no pump command** |

Fuzz test sketch:
```python
import random, os
def test_fuzz_no_crash(pipeline):
    rng = random.Random(0)
    for _ in range(10000):
        payload = os.urandom(rng.randint(0, 300)) if rng.random() < .5 else mutate_valid_json(rng)
        res = pipeline.process("irrigation/dev-001/telemetry", payload, now=time.time())
        assert res.command is None
```

### 7.2 Functional tests (simulator first, then hardware)

| ID | Requirement | Procedure | Expected outcome | Result | Evidence |
|---|---|---|---|---|---|
| F1 | Sensor monitoring | Run simulator/hardware; check every sensor reports | All sensors report valid readings | | |
| F2 | Cloud monitoring | Watch ThingsBoard | Data appears and updates | | |
| F3 | Intelligent irrigation | Run the scenario table in both modes | Decisions match design intent; logged with reasons | | |
| F4 | Automated actuation | Trigger a decision | Pump activates (hardware) or pump state changes (sim) | | |
| F5 | Pump stop | Reach target conditions | Pump stops (and stops on max run time regardless) | | |
| F6 | Delivery volume (hardware) | Measure water per activation 5+ times | Volume recorded; repeatable within a stated spread | | |

### 7.3 Security tests

| ID | Test | Procedure | Expected outcome | Result | Evidence |
|---|---|---|---|---|---|
| S1 | Unknown device | Run `unknown_device` attack (no cert / unregistered cert) | Connection refused, or messages rejected as `UNKNOWN_DEVICE`; event logged | | |
| S2 | Invalid credentials | Run `invalid_credentials` (wrong CA/cert) | Authentication fails | | |
| S3 | Replay | Run `replay` (capture a valid message; resend after > window) | Rejected as `REPLAY`; event logged and on dashboard | | |
| S4 | Data tampering | Run `tamper` (alter a field, keep the old MAC) | `TAMPERED_MESSAGE`; rejected | | |
| S5 | Unauthorised command | Run `unauth_command` | Command rejected; **pump does not run**; `UNAUTHORISED_COMMAND` logged (test on strict broker and on test profile) | | |
| S6 | Abnormal readings | Run `abnormal` and `spike` | Flagged (`ABNORMAL_VALUE` / `RATE_OF_CHANGE`) | | |
| S7 | Eavesdropping | `tshark -i <iface> -f "port 8883" -w capture.pcap`; open in Wireshark | No readable payload; screenshot saved | | |
| S8 | Decision safety | Inject attack data while conditions favour watering | **No watering** results from tampered/flagged data | | |
| S9 | Flood (optional) | Run `flood` | Central keeps running; lockout triggers; no crash | | |

### 7.4 Reliability tests

| ID | Test | Expected outcome | Result | Evidence |
|---|---|---|---|---|
| R1 | Wi-Fi interrupted (sim: drop connection; hardware: unplug router) | Local rules continue; safe policy followed | | |
| R2 | Cloud (ThingsBoard) unavailable | Device and central unit continue | | |
| R3 | Sensor stops transmitting | Detected as silent/offline; safe policy followed | | |
| R4 | Microcontroller restarts mid-run | Pump off; old captured message **not** accepted; state sane | | |
| R5 | Reconnection after outage | Buffered events delivered **once**; no stale commands executed | | |
| R6 | Central unit restart | Recovers state from SQLite; no duplicate actions; `cid` keeps increasing | | |

### 7.5 Attack scripts (`tools/attacks/`) — lab-only

Target **only your own lab broker and devices**. Each script is parameterised (`--count`, `--interval`), runs from a single command, prints what it did with timestamps, and **writes a row to `injections` (SQLite) or a JSON-lines file** (`attack`, `ts_inject`, `params`) so detection latency can be computed.

| Script | What it does |
|---|---|
| `unknown_device.py` | Connects with an unregistered identity (`rogue` cert); also tries with no cert |
| `invalid_credentials.py` | Connects with a certificate signed by a different CA / wrong credentials |
| `replay.py` | Captures a legitimate telemetry message (subscribe), waits longer than the freshness window, resends it |
| `tamper.py` | Takes a valid message, changes a field (for example `soil`), keeps the original `mac` |
| `unauth_command.py` | `dev-002`/`rogue` publishes `pump_on` to `irrigation/dev-001/cmd` |
| `abnormal.py` | Sends signed messages with impossible values (for example `temp = 900`), using the **real device key** (simulates a compromised sensor) |
| `spike.py` | Sends a sudden realistic-looking but too-fast jump |
| `flood.py` (optional) | Many messages per second |

Note: `abnormal` and `spike` need a valid MAC to get past steps 2 to 4 so they exercise detection class 1 and 2; run them with the device's own key from `config/secrets`.

### 7.6 Evaluation and metrics (`tools/metrics/`)

Compute from the SQLite logs:

| Metric | Definition |
|---|---|
| Detection rate | Attacks detected / attacks injected (per class) |
| False-positive rate | Legitimate messages flagged or rejected / legitimate messages sent |
| Detection latency | `ts_detect` minus `ts_inject` (join `events` to `injections` on class and time window) |
| Communication latency | Central receive time minus device `ts` (needs synchronised clocks; on one laptop the simulator and central share a clock) |
| Irrigation response time | Decision time to pump command/activation |
| Offline success rate | Correct local operations during outages / operations required |
| Water used | Volume dispensed per approach over identical scenarios (pulses × `dur_s` × flow rate) |
| Pump delivery volume | Water delivered per activation (hardware only) |

**Also:**
- Run **multi-parameter vs baseline** on **identical** scenarios (same seeds) and tabulate decisions and water use.
- **Repeat** each experiment (default 10 runs) and report mean and spread (min/max or standard deviation), not a single number. Keep the statistics simple: say two results differ meaningfully only if the ranges do not overlap.
- Produce charts as PNG files (matplotlib) ready for the report: detection latency per class, water used per approach, soil moisture over time with pump events marked.
- **State only what you measured.** If the comparison shows no clear advantage, say so.

Then write each result against your Section 5.3 targets as **met / partly met / not met** with evidence, and note the limitations (simulation vs hardware, lab scale, calibration dependence on soil type and temperature).

---

## 8. Firmware and hardware integration

Start this **only after** the Phase 1 to 7 tests pass on the simulator. The aim: connect the real sensors, relay and pump to the software, prove each connection one at a time, calibrate, run the real tests and collect evidence. Each stage proves exactly one thing, so when something breaks you know where to look.

### 8.1 Safety first (read before touching hardware)

- The whole build is **low voltage**. Do not connect anything to mains power.
- Keep the **reservoir and drip tray at one end** of the base plate and all electronics at the other. Water must never be able to run towards the electronics.
- Put the pump's cable in a **drip loop**.
- **Never run the pump dry.** Submersible pumps must be in water before powering; keep first runs to 2 to 3 seconds.
- Keep the laptop, power adapters and USB cables off the wet end.
- **Emergency stop** = unplug the pump supply. Test that you can reach it quickly.
- Never power the pump from the microcontroller's 3.3 V pin or directly from a GPIO.
- **Disconnect power before changing wiring.**
- Keep a cloth and tray nearby; mop spills immediately.

### 8.2 Parts and pins that affect the firmware

Hardware items (obtain/confirm): ESP32 dev board; capacitive soil-moisture sensor (the kit item labelled DHT11 with water-drop icons may not be one: **inspect it**); DHT22; BH1750 light sensor (I2C), or LDR plus 10 kΩ; HC-SR04 ultrasonic; optional HC-SR501 PIR and passive buzzer; single-channel relay module **or** logic-level N-MOSFET; mini submersible 3 to 6 V DC pump; **separate** pump supply (4×AA or 5 V adapter); flyback diode; resistors for the echo divider.

**ESP32 pin map (put the final version in `config/config.json` → `pins_esp32`, and in the generated header):**

| Function | Sensor/device pin | ESP32 pin | Notes |
|---|---|---|---|
| Soil moisture (analog) | AOUT | GPIO34 | ADC1, input-only. **Avoid ADC2 pins; they conflict with Wi-Fi** |
| Soil power | VCC | 3.3 V | |
| DHT22 data | DATA | GPIO4 | 10 kΩ pull-up to 3.3 V (many modules have one) |
| BH1750 | SDA / SCL | GPIO21 / GPIO22 | I2C; address 0x23 (0x5C if ADDR high) |
| LDR alternative | divider midpoint | GPIO35 | LDR 3.3 V→node, 10 kΩ node→GND |
| Ultrasonic | TRIG | GPIO5 | |
| Ultrasonic | ECHO | GPIO18 **via divider** | Echo is 5 V: ECHO → 1 kΩ → junction → GPIO; junction → 2 kΩ → GND (or use HC-SR04P). Power the sensor from 5 V (VIN) |
| PIR (optional) | OUT | GPIO27 | 5 V supply; warm-up about 1 min |
| Relay | IN | GPIO26 | Relay VCC on 5 V (VIN). **Many modules are active-low** |
| Buzzer (optional) | + | GPIO25 | Passive: needs a tone signal (`tone()`/LEDC), not DC |
| Status LED | via 220 Ω | GPIO2 | Optional (often on-board) |

**ESP8266 notes:** one analog input (A0) → soil moisture; I2C BH1750 on D2 (GPIO4) SDA and D1 (GPIO5) SCL; DHT22 on D5 (GPIO14); HC-SR04 TRIG D6 (GPIO12), ECHO D7 (GPIO13) through the divider; choose a relay pin that is **not** a boot-strap pin (avoid D3, D4, D8) and verify its boot behaviour with a multimeter **with the pump disconnected**; drop PIR and buzzer.

**Pump circuit (for your understanding of what the firmware drives):**
- *Relay option:* pump supply (+) → relay COM; relay **NO** → pump (+); pump (−) → supply (−); flyback diode across the pump (cathode to the + side). The pump supply is separate from the ESP32 supply. Use **NO** so the pump is off when the relay is unpowered.
- *MOSFET option:* low-side switch; common ground between pump supply and ESP32 is mandatory; gate resistor 100 to 220 Ω; 10 kΩ gate-to-source pull-down so the pump is off at boot; flyback diode mandatory; use a true logic-level MOSFET (cheap "IRF520 modules" often are not).
- *Fallback load:* an LED with 220 Ω on the relay contacts, and show pump state on the dashboard. Control logic and tests do not change. (Use an LED, not a passive buzzer, because DC through a relay will not make a passive buzzer sound.)

### 8.3 Firmware modules to write (`firmware/src/`)

| Module | Responsibility |
|---|---|
| `pins/config` | Generated header; board pin map and relay active level in one place |
| `sensors` | Read each sensor, average several samples (soil: take 10 ADC samples and average), range-check against physical limits, set fault flags |
| `timesync` | `configTime()` with NTP; expose `isTimeValid()` and `now()` |
| `identity_store` | NVS/Preferences: `boot` counter (increment once at startup), last accepted command `cid` |
| `signing` | Build canonical string and compute HMAC-SHA256 (mbedTLS `mbedtls_md_hmac`) |
| `net` | Wi-Fi + MQTT/TLS with client cert; **non-blocking** reconnect with exponential backoff; Last Will on the `status` topic |
| `pump` | Pump safety state machine (below) |
| `offline` | Local irrigation rules and event buffer |
| `main` | Cooperative loop using `millis()`; no long blocking `delay()` |

**Pump safety state machine (independent of any command):**

```
at boot / reset / fault:  set relay pin to OFF level immediately (before anything else)
pump_on(dur):
    reject if: reservoir low | now - last_stop < min_soak_s | already running
    dur = min(dur, max_run_s)
    relay ON; run_until = millis() + dur*1000
loop():
    if running and (millis() >= run_until)  -> relay OFF
    if running and reservoir low            -> relay OFF (dry-run protection)
    if manual stop (serial 's' or command)  -> relay OFF
```
These limits are enforced in firmware **even if the central unit commands otherwise**. Relay ON/OFF levels are `RELAY_ON_LEVEL` / `RELAY_OFF_LEVEL` from the config so an active-low module only needs one change.

**Firmware skeleton (ESP32, condensed):**

```cpp
#include <Arduino.h>
#include <WiFiClientSecure.h>
#include <PubSubClient.h>
#include <Preferences.h>
#include "config_generated.h"
#include "secrets.h"

Preferences prefs;
uint32_t bootCount, seqNo = 0;
bool pumpOn = false; uint32_t runUntil = 0, lastStop = 0;

void relayOff() { digitalWrite(PIN_RELAY, RELAY_OFF_LEVEL); pumpOn = false; lastStop = millis(); }

void setup() {
  pinMode(PIN_RELAY, OUTPUT); relayOff();          // FIRST: pump off at power-up/reset
  Serial.begin(115200);
  prefs.begin("irrig", false);
  bootCount = prefs.getUInt("boot", 0) + 1;        // one flash write per boot
  prefs.putUInt("boot", bootCount);
  // init sensors, Wi-Fi (non-blocking), NTP, MQTT with LWT ...
}

void loop() {
  uint32_t now = millis();
  netLoop();                                       // reconnect with backoff, never blocks
  if (pumpOn && (now >= runUntil || reservoirLow())) relayOff();
  if (now - lastReport >= REPORT_INTERVAL_MS) { lastReport = now; sampleSignAndSend(); }
  localRulesIfOffline();
}
```

**Signing on the device (mbedTLS):**
```cpp
#include "mbedtls/md.h"
String hmacHex(const String& key, const String& msg) {
  uint8_t out[32];
  mbedtls_md_context_t ctx; mbedtls_md_init(&ctx);
  mbedtls_md_setup(&ctx, mbedtls_md_info_from_type(MBEDTLS_MD_SHA256), 1);
  mbedtls_md_hmac_starts(&ctx, (const uint8_t*)key.c_str(), key.length());
  mbedtls_md_hmac_update(&ctx, (const uint8_t*)msg.c_str(), msg.length());
  mbedtls_md_hmac_finish(&ctx, out); mbedtls_md_free(&ctx);
  char hex[65]; for (int i=0;i<32;i++) sprintf(hex+2*i,"%02x",out[i]); return String(hex);
}
```
The canonical string must match the Python one **exactly** (same field order, integers only). Write a **cross-check test**: have Python and the firmware (or a tiny C++ host test) sign the same message and compare hex output.

**Time:** TLS certificate validation needs a roughly correct clock. Use `configTime(0, 0, "pool.ntp.org")` and wait until `time(nullptr) > 1700000000` before connecting to the broker. If no time is available (offline start), skip publishing live telemetry; buffer with `buf=1` using a monotonic offset from the last valid time, or hold events until time is valid. Document what you chose.

**Offline mode and local rules (Phase 9):**
- Detect loss: MQTT disconnected for more than `offline_after_s`, or no ack/central heartbeat.
- **Local rules** (simple): if valid local soil reading ≤ `soil_on_pct` **and** reservoir ok **and** soak elapsed → pulse; never exceed safety limits; limit to `max_pulses_per_hour`. If the soil reading is invalid → **do not water** (safe policy).
- **Authority:** central unit decides when connected; local rules apply only when disconnected; safety limits always win.
- **Event buffer:** store events (reading summaries, local pump runs) in a fixed-size RAM ring buffer, or flash (LittleFS) if you need them to survive a reset. On reconnect, send each **once** with `buf=1`, oldest first, on the `events` topic, then clear. **Never re-execute buffered commands.** Commands are only acted on if fresh (`cmd_freshness_s`).
- **Restart safety:** pump off at boot; `boot` counter increments so old captured messages are rejected by the central unit; last accepted `cid` is read from NVS so old commands are rejected.

### 8.4 Staged bring-up (small separate sketches in `firmware/bringup/`)

Start every stage with the **pump disconnected** unless the stage says otherwise. If a stage fails, save the serial output and troubleshoot only that stage.

| Stage | Proves | How to check | Pass looks like |
|---|---|---|---|
| 0 | Wiring is safe | Power off. Multimeter in continuity mode: 3.3 V–GND, 5 V–GND, pump supply +/−. Check each wire against the pin map | No shorts; every connection matches the table |
| 1 | Board works | Sketch prints to serial and blinks LED | Text at the chosen baud rate; LED blinks |
| 2 | DHT22 | Print temperature and humidity every few seconds (≥ 2 s apart) | Plausible (about 15 to 35 °C, 20 to 90 %); breathing on it raises humidity |
| 3 | Soil sensor | Print raw ADC in air, then in a glass of water | Clearly different, smooth readings (capacitive: usually higher in air, lower in water) |
| 4 | Light sensor | Print lux/raw; cover and uncover | Falls when covered, rises under light |
| 5 | Ultrasonic | Print distance; compare with a ruler at three distances | Within about 1 to 2 cm; stable when nothing moves |
| 6 | PIR (optional) | Print output; wait for warm-up; wave a hand | Active on movement, idle afterwards |
| 7 | Relay, **no pump** | Toggle relay; LED fallback load on NO contact | Relay clicks; LED on/off. **Reset the board while the relay is on: it must come up OFF** |
| 8 | Pump, short pulses | Pump in water, tubing into tray; pulse 2 to 3 s | Water flows; stops on time; no heat or smell; no water near electronics |
| 9 | Wi-Fi and time | Connect; get NTP time | Connected; time correct |
| 10 | Broker over TLS | Connect with the right CA, then a wrong one | Right one connects; wrong one is refused |
| 11 | Firmware → central unit | Send real signed readings through the whole path | Data in the central log and on the dashboard |
| 12 | Full system | Run the Section 7 test plan on the real device | Results recorded |

**Troubleshooting quick table**

| Symptom | Likely causes |
|---|---|
| Board not detected | Charge-only USB cable; missing driver; wrong port; hold BOOT while flashing |
| Soil readings jump | Loose wire; noisy 3.3 V rail; no averaging; ADC2 pin used with Wi-Fi |
| DHT22 errors | Missing pull-up; wrong pin; reading more often than every ~2 s |
| Ultrasonic reads zero/max | Echo divider wrong; 5 V missing; target too close (keep ≥ 3 to 5 cm); angled surface |
| Relay clicks the wrong way | Active-low module: set `relay.active_level` to LOW and regenerate the header |
| Relay on at boot | Boot-state of the pin, or active-low and un-pulled: **fix before connecting any pump** |
| Pump does not run | Weak/flat supply; relay on NC instead of NO; MOSFET not fully on at 3.3 V |
| Pump runs, no water | Air in pump; kinked tube; pump not submerged |
| Board resets when pump starts | Pump drawing from the board's supply: use the separate supply and add a capacitor |
| TLS handshake fails | Wrong device clock; certificate hostname/IP mismatch; wrong CA on device; not enough memory |
| MQTT connects then drops | Duplicate client ID; ACL denying; Wi-Fi power saving; keep-alive too short |
| Detections firing on real data | Thresholds from simulation: recalibrate with real baseline logs |

### 8.5 Calibration (record in `docs/test-results/calibration.md`, then copy values into `config/config.json`)

1. **Soil moisture:** three averaged readings in open air (dry reference); readings in fully saturated soil (wet reference); intermediate points (weigh a soil sample, add measured water, record each reading). Record the relationship and usable range. Set `soil_calibration.air_raw` / `water_raw`. Note readings vary with soil type and temperature (a limitation).
2. **Pump flow rate:** outlet over a measuring cylinder; run a fixed time (for example 5 s) several times; average and spread; convert to ml/s; set `pump.flow_ml_per_s`. Choose `decision.pulse_s` so **one pulse delivers an amount the soil container can absorb**.
3. **Reservoir level:** record the ultrasonic distance with the reservoir full and nearly empty; set `decision.low_water_lvl_mm` with a margin above the pump intake. Mount the HC-SR04 pointing straight down at the water, away from walls, **≥ 3 to 5 cm above the highest water level**.
4. **Temperature, humidity, light:** compare the DHT22 to a reference thermometer (note offset); record light readings for dark, indoor and bright lamp.
5. **Re-derive detection limits and rate thresholds** from real baseline logs, then rerun the normal scenario on hardware to confirm zero false alarms.

### 8.6 Real-hardware tests and evidence

| Test group | Hardware-specific steps |
|---|---|
| Functional | Pump delivers water into the soil container; measure delivered volume per activation several times; confirm it stops on time |
| Security | Run each attack script against the real device; capture a packet trace showing encrypted traffic; try an unauthorised pump command and confirm no water flows |
| Reliability | Unplug router/Wi-Fi mid-cycle; stop the broker/cloud; unplug a sensor; reset the board during a pump run; restore the network and confirm buffered events and the safe policy |
| Comparison | Run identical scenarios under baseline vs multi-parameter and measure water dispensed |
| Safety | Confirm max-run-time and low-water cutoff stop the pump **even when commanded to run** |

**Evidence checklist (collect as you go; it cannot be recreated later):** photo of the bare base plate with parts laid out; photos of wiring stages with labelled connections; photos of the finished plate (front, top, wet-zone close-up); circuit diagram matching the real wiring; serial output for each bring-up stage; calibration tables and graphs; pump delivery volume table; dashboard screenshots (normal, alert, offline); packet capture showing encrypted traffic; log excerpts of rejected attacks; short video of a full demo run (also your backup).

**Base plate layout:** electronics (ESP32, breadboard/perfboard, relay, pump supply, terminal blocks, PIR, DHT22, BH1750 near the edge) on the dry side; reservoir with HC-SR04 above it, tubing, soil pot in a drip tray on the wet side; drip tray lower or level with a raised edge so spills cannot reach the dry zone. Screw or cable-tie everything down; label every connection at both ends (for example `SOIL-AOUT → GPIO34`); red for power, black for ground; strain relief on the pump lead; perfboard or terminal blocks for the final version (breadboards for bring-up only).

---

## 9. Policies, checklists and risks

### 9.1 Safe operating policy (the reliability tests check this)

| Situation | Pump behaviour |
|---|---|
| Power-up / reset / fault | **OFF** |
| Sensor failure (soil invalid) | No watering; raise flag/alert |
| Communication loss to central unit | Local rules with valid local data, within safety limits; buffer events |
| Central unit down | Same as communication loss |
| Cloud (ThingsBoard) down | No effect on pump; local and central continue |
| Low reservoir | No watering; stop a running pump; `LOW_WATER` warning |
| Security alert / lockout on that device | No pump command from central; device refuses unverified commands |
| Restart of device | Pump off; boot counter rises; old messages and old commands rejected |
| Restart of central unit | State restored from SQLite; `cid` continues increasing; no duplicate actions |
| Max run time or soak violated | Firmware stops/refuses regardless of the command source |

### 9.2 Demo rehearsal (about 20 minutes; rehearse at least twice)

1. Normal monitoring on the dashboard.
2. Trigger an irrigation decision: the pump runs and the soil container is watered.
3. Replay an old message: rejected, alert shows.
4. Attempt an unauthorised pump command: rejected.
5. Disconnect the internet: the system keeps operating locally.
6. Reconnect and show events syncing.

Prepare: a recorded **backup video**; the LED fallback load ready to swap in; a spare charged pump supply; towels; spare cables; a pre-filled reservoir; broker, central unit and dashboard already running; a local fallback if venue Wi-Fi is bad (laptop hotspot with fixed IP and a server certificate SAN that matches). Everyone must be able to explain any part of the build and code.

### 9.3 Risks and mitigations

| Risk | Mitigation |
|---|---|
| Board lacks memory for TLS plus integrity checks | Test a minimal secure connection early; shrink messages; use ESP32 |
| Device clock wrong, so TLS or freshness checks fail | Decide the time source early; test with the real certificates; wrong clock = safe rejection |
| False alarms on legitimate data | Tune with baseline data; measure the false-positive rate |
| Demo-day network or cloud failure | Local broker option, recorded backup, simulator ready |
| Secrets leaked to Git | `.gitignore`, review checklist, scan before the release tag |
| Unequal workload / one person knows everything | Issue board owners, rotate review duty, viva practice |
| Time lost debugging hardware | Finish and test on the simulator first; follow the staged bring-up |

### 9.4 Viva questions (practice on each other)

1. Why is TLS alone not enough to stop a replay attack?
2. What would an attacker need to forge a valid message in your system?
3. What happens if your device clock is wrong?
4. Walk through exactly what the central unit does with a replayed message.
5. How did you choose each detection threshold?
6. How would you reduce false positives without missing real attacks?
7. Why do you use hysteresis, and what happens without it?
8. What does the pump do if the central unit disappears mid-watering?
9. What does your comparison actually prove, and what does it not?
10. What would you change to scale to ten zones or a field-rated pump?
11. Who wrote which part, and how did you check each other's work?

### 9.5 Pre-showcase checklist

- [ ] Plate rigid, neat, every connection labelled.
- [ ] Pump supply separate; emergency stop within reach.
- [ ] Pump is off after power-up **and** after reset.
- [ ] Max pump run time and low-water cutoff verified (even when commanded).
- [ ] Calibration values committed to `config/`.
- [ ] Firmware flashed from the tagged release.
- [ ] No secrets in the repo; certificates and credentials installed on the device.
- [ ] Broker, central unit and dashboard start from the README steps.
- [ ] All evidence collected (Section 8.6).
- [ ] Backup video and fallback load ready.
- [ ] Team has rehearsed the full demo at least twice.

### 9.6 Definition of done (software)

- [ ] A clean clone runs the simulator, broker, central unit and tests from the README alone.
- [ ] All Section 7 tests executed on the simulator; results recorded.
- [ ] Firmware compiles and passes the bench tests on the real board.
- [ ] All six detection classes demonstrated and logged.
- [ ] Dashboard shows every required item; exports committed.
- [ ] Multi-parameter vs baseline comparison run on identical scenarios.
- [ ] Metrics computed from real logs with repeated runs.
- [ ] Decision Log complete; every decision has reasons.
- [ ] No secrets in Git history.
- [ ] Tagged release for the demo.
- [ ] Every group member has walked through each module aloud.

Once this is done, you have everything the report needs: the decision log, the test results, the evidence photos and screenshots, the metrics charts, and the Git/issue-board history.
