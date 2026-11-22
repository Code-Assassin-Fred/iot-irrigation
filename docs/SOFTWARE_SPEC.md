# Software Specification: Secure IoT Smart Irrigation System

**Module:** CN7024 Internet of Things
**Audience:** the student(s) building the software
**Location in repo:** `docs/SOFTWARE_SPEC.md`

---

## 0. How to use this document

This is a brief and an acceptance-test list, in the way a senior engineer would hand an intern a requirements document. It tells you **what** each module must achieve and **how to prove it works**. It deliberately does **not** tell you the message format, the detection thresholds, the decision algorithm or any code. In this module those choices are assessed work: you must make them, justify them in the report, and defend them in the presentation.

Wherever you see a **Your decision** box, you have to choose, write the choice and reasons in the Decision Log (Section 12), and be able to explain it to the lecturer. Every group member must be able to answer questions on every module.

You can complete the whole of this document **without any hardware**, using the simulated device (Section 6.2). The hardware guide (`docs/HARDWARE_GUIDE.md`) starts only after your software tests pass.

---

## 1. Assessment context

| Report section | Marks | Word limit | What the software work feeds |
|---|---|---|---|
| 1. Introduction | 3 | 500 | Problem, aim, 2-4 research questions, stakeholders |
| 2. IoT System Requirements | 5 | 300 | Sensors/actuator, protocols, tools, constraints, costs |
| 3. Design | 10 | 1,200 | Data-flow diagram, microcontroller code, central-unit flowchart and code, traceability, justification of choices, risks |
| 4. Implementation | 10 | 400 | Hardware steps with photos, **software workflow (version control, testing, deployment)** |
| 5. Test | 10 | 500 | Test plan, results, visualisations, evaluation against requirements |
| 6. Discussion | 7 | 1,000 | Limitations, maintainability, scalability, ethics, lessons, task management |
| 7. Presentation + demo | 25 | 10 slides, ~20 min | Live demo of the working and secure system |

**Brief requirements that the software must make possible:** at least three sensor types and one actuator; sensed data transmitted securely to a **central unit** that **makes decisions and sends commands to the actuator**; a cloud platform; data visualisation; security mechanisms; demonstrable security.

Ask your module leader whether code listings in an appendix count towards the word limits. The brief asks you to "provide the code".

---

## 2. System goal and scope

Build an IoT irrigation system whose novelty is **security and reliability**, not just automatic watering. Monitoring plus automatic watering is already well covered in the literature, so your contribution is these six things working together:

1. Security built into the whole pipeline.
2. Real-time detection of abnormal behaviour (not just TLS and a password).
3. Continued operation when the cloud or internet is down.
4. Decisions that use several parameters, not one threshold.
5. Monitoring, security, decisions and actuation integrated and tested end to end.
6. Evaluation of attacks, latency and failures, not just sensor accuracy.

The final system is lab-scale: a small low-voltage pump watering a soil container. State this honestly in your limitations.

### 2.1 Six-layer architecture (from the project outline)

| Layer | Role |
|---|---|
| 1. Sensor | Soil moisture, temperature, humidity, light, reservoir level, optional motion/tamper |
| 2. Edge processing | Microcontroller reads, validates and prepares data |
| 3. Secure communication | MQTT over TLS |
| 4. Security monitoring | Identity, integrity, freshness and abnormal-behaviour checks |
| 5. Decision-making | Decides whether watering is needed |
| 6. Cloud monitoring and actuator | Dashboard, alerts, pump control |

---

## 3. Fixed technology choices vs open choices

**Fixed by the project outline (do not change without a good reason):**

- Microcontroller firmware in C/C++ (Arduino framework or PlatformIO).
- MQTT as the messaging protocol, over TLS.
- Mosquitto (or an equivalent MQTT broker) as the broker.
- Python for the central unit and test tooling.
- ThingsBoard as the cloud dashboard.
- Rule-based intrusion detection for the prototype.
- Git for version control.

**Open (Your decision):**

- ESP32 vs ESP8266 (see 3.1).
- Where the broker and central unit run (laptop, Raspberry Pi, cloud VM).
- Whether the central unit talks to ThingsBoard directly or through the broker.
- Database/log storage choice.
- Every item flagged **Your decision** below.

For the report you must briefly **compare alternatives** for each fixed choice (for example: ESP32 vs Arduino vs Raspberry Pi; MQTT vs HTTP vs CoAP; ThingsBoard vs Blynk vs AWS IoT vs Grafana). Prepare these comparisons as you work. Do not leave them to the end.

### 3.1 Board availability

The university kit lists **ESP8266** boards and no ESP32. Confirm which board you will have **before writing firmware**, because it changes the constraints:

| Factor | ESP32 | ESP8266 |
|---|---|---|
| Analog inputs | Several (use ADC1 pins with Wi-Fi) | Only one |
| RAM/flash for TLS | Comfortable | Tight with certificates plus integrity checks |
| Hardware crypto | Yes | Limited |
| Safe GPIO count | Plenty | Few (boot-strap pins) |

Design the firmware so that board-specific details (pins, ADC range) live in one place and the logic does not depend on the board. This also helps portability and scalability, which the Discussion section asks about.

---

## 4. Repository structure (monorepo)

```
iot-irrigation/
├── README.md                  # what it is, how to run everything
├── docs/
│   ├── SOFTWARE_SPEC.md
│   ├── HARDWARE_GUIDE.md
│   ├── decision-log.md        # copy of Section 12, kept up to date
│   ├── diagrams/              # data-flow diagram, flowcharts, circuit
│   └── test-results/          # raw results, screenshots, CSVs
├── config/
│   ├── pins.*                 # hardware pin map (one place only)
│   ├── thresholds.*           # all limits and tunable values
│   └── topics-and-ids.*       # topic names, device IDs
├── firmware/                  # microcontroller project
├── central/                   # Python central unit
├── broker/                    # broker config, ACLs, certificate scripts
├── dashboard/                 # ThingsBoard export/setup notes
├── tools/
│   ├── sim_device/            # simulated device
│   ├── attacks/               # attack scripts
│   └── metrics/               # evaluation and comparison scripts
└── tests/                     # automated tests for central + tools
```

**Rules:**

- No secrets in Git (keys, passwords, tokens). Commit templates such as `*.example` only, and add real files to `.gitignore`.
- Every tunable number lives in `config/`. No magic numbers scattered through code.
- The README must let a new person run the simulator, the central unit and the tests from a clean clone.

---

## 5. Build order and milestones

Work in this order. Each phase has an exit test. Do not start the next phase until the exit test passes.

| Phase | Work | Exit criterion |
|---|---|---|
| 0 | Repo, folder structure, config files, `.gitignore`, README stub, issue board | Clean clone builds structure; team has assigned tasks |
| 1 | Simulated device publishing plain readings to a local broker; central unit subscribing and printing | Readings flow end to end (no security yet) |
| 2 | Broker TLS, per-device identity, access control | Valid client connects; unknown or invalid client is refused |
| 3 | Message authentication, freshness and order checks in the central unit | Replay and tamper tests (Section 10) reject correctly |
| 4 | Intrusion detection rules plus event logging | All six detection categories fire on injected attacks; events logged |
| 5 | Decision engine plus threshold-only baseline mode | Same scenarios give logged decisions in both modes |
| 6 | Signed/authorised pump commands and command-side checks | Unauthorised command test rejected |
| 7 | ThingsBoard dashboard | All required widgets show live simulated data |
| 8 | Firmware (can start earlier if hardware is available) | Firmware passes its own bench tests with sensors; see hardware guide |
| 9 | Offline/edge mode and reconnection | Disconnection tests (Section 10.3) pass on simulator and then hardware |
| 10 | Metrics scripts, comparison run, results collected | Result tables filled in with real measured data |
| 11 | Freeze, tag release, final README, demo script | Tagged release runs from a clean clone |

If hardware arrives early, phases 8 and 9 can overlap with the others. The simulator ensures you are never blocked waiting for it.

---

## 6. Module specifications

### 6.1 Configuration module

**Purpose:** one source of truth for pins, limits, timings, identifiers.

**Must:**
- Hold pin assignments, sensor calibration values, physical limits, timing intervals, pump safety limits and topic/ID names.
- Be readable by firmware and Python (you may keep two synchronised files, or generate one from the other).

**Acceptance:** changing a threshold in one place changes behaviour everywhere without code edits.

---

### 6.2 Simulated device (`tools/sim_device/`)

**Purpose:** lets you develop and test the whole pipeline with no hardware, and later acts as the "rogue device" for security tests.

**Must:**
- Behave like the real device from the broker's and central unit's point of view (same identity mechanism, same protection applied to messages, same topics).
- Generate plausible sensor values: a slowly drying soil, daily temperature/humidity/light variation, and some noise.
- Be scriptable: you can inject faults such as stuck values, spikes, out-of-range values and missing sensors, and you can run named scenarios repeatably (fixed seeds).
- Receive pump commands and report pump state.
- Support running **more than one instance** with different identities (needed for the unknown-device and unauthorised-command tests).

**Acceptance:**
- A full normal scenario runs for at least 30 simulated minutes with zero false alarms.
- Each fault type above is selectable by one command-line option.
- Re-running a scenario with the same seed gives identical data.

> **Your decision:** how realistic the simulated physics should be, and how you will argue that results from simulated scenarios are meaningful. Consider that the simulator tests your **logic**, while only hardware tests validate the **physical behaviour**. Say this clearly in the report.

---

### 6.3 Firmware (`firmware/`)

**Purpose:** the edge node. Reads sensors, protects and sends data, controls the pump safely, and keeps working offline.

**Must:**

*Sensing*
- Read all sensors listed in the hardware guide at an interval of your choosing.
- Check each reading against physical limits and flag implausible ones before sending.
- Smooth or filter noisy readings if needed, and explain your method.

*Identity and message protection*
- Identify itself uniquely.
- Make each message verifiably **authentic, unmodified, fresh and in order**.
- Protect data in transit with TLS.

*Connectivity*
- Connect to Wi-Fi and the broker; reconnect automatically after loss without blocking the control loop.
- Obtain a trustworthy time source, or document how freshness is checked without one.

*Pump control and safety*
- Pump is **off at power-up, reset and fault**.
- Enforce a **maximum run time** per activation and a **minimum soak interval** between activations, independent of any command.
- Refuse to run the pump when the reservoir level is too low (dry-run protection).
- Provide a way to stop the pump manually (physical or serial/command).
- Accept pump commands only when they are authentic, fresh and permitted.

*Reliability*
- If connectivity to the central unit or cloud is lost, continue with local irrigation rules using valid local readings.
- Store events locally while offline and send them after reconnection, without duplicates and without re-triggering old commands.
- Survive a restart: state that matters for safety and for replay protection must not silently reset in a way an attacker could exploit.

**Acceptance (bench, via serial output and test harness):**
- Each of the above behaviours can be shown with a specific test and recorded output.
- Pulling Wi-Fi mid-run does not crash or stall the pump logic.
- A restart does not leave the pump on and does not allow an old captured message to be accepted again.

> **Your decisions:**
> - Message format and field set (JSON vs compact binary; what fields; how freshness and order are represented). *Consider:* memory limits, parsing cost, bandwidth, and what the central unit must be able to verify.
> - How integrity is provided (HMAC with a shared secret per device vs relying on TLS client certificates alone vs both). *Consider:* what each defends against, key storage on the device, and what TLS already guarantees versus what it does not (for example replay at the application layer, or a compromised legitimate device).
> - Time source: NTP, central-unit-supplied time, or monotonic counters. *Consider:* certificate validation needs a roughly correct clock; offline operation; clock drift.
> - How sequence numbers survive a reboot (persistent storage vs boot counter vs session ID). *Consider:* flash wear and what an attacker gains if the counter resets.
> - Local irrigation rules during offline mode, and how they relate to the central decision engine when both are available (who has authority, and what happens on disagreement).
> - Sampling and reporting interval. *Consider:* soil moisture changes slowly, but security detection latency depends on how often you hear from the device.

---

### 6.4 Broker and TLS (`broker/`)

**Purpose:** the secure message hub.

**Must:**
- Run an MQTT broker with TLS enabled and **plaintext listener disabled** for anything beyond local debugging.
- Authenticate each client individually.
- Enforce **topic-level access control**: each device may publish only its own sensor topics and subscribe only to its own command topic; only the central unit may publish pump commands.
- Include a script that generates the certificate authority and certificates, with documented steps for adding a new device.
- Log connection attempts, including refused ones.

**Acceptance:**
- A client without valid credentials is refused.
- A client that is valid but publishes to a topic outside its permissions is refused or ignored.
- A client trusting the wrong CA refuses to connect (shows the encryption is doing something).
- Capturing traffic on the network shows no readable sensor data (record this with a packet capture screenshot, as it is strong evidence for the Test section).

> **Your decisions:**
> - Authentication method: username and password, client certificates, or both. *Consider:* ESP32/ESP8266 memory and the work of provisioning certificates to each device.
> - TLS version and cipher choices. The outline cites TLS 1.3 (RFC 8446); check what your board toolchain actually supports, and set at least TLS 1.2.
> - Server certificate identity (hostname vs IP) and how the device validates it. *Consider:* what happens if the broker's address changes between your lab and the demo venue.
> - Whether the broker runs on a laptop, a Pi or a cloud VM, and how you ensure it is up for the demo.

---

### 6.5 Central unit (`central/`)

**Purpose:** the "central unit" in the brief. Receives data, verifies it, detects intrusions, decides, and sends commands.

**Must run each incoming message through this pipeline, in order (taken from your outline, Section 3.8):**

1. Receive the reading.
2. Authenticate the sending device.
3. Verify message integrity.
4. Check timestamp and sequence number.
5. Validate the sensor values.
6. Detect abnormal behaviour.
7. Update the current environmental state.
8. Evaluate irrigation requirements.
9. Check safety conditions.
10. Authorise or reject pump activation.
11. Record the event.
12. Update the cloud dashboard.

**Additionally must:**
- Reject (do not process) a message that fails steps 2 to 4, and make sure it **cannot influence any decision**.
- Track per-device state (last sequence number, last seen time, recent readings).
- Detect devices that go silent.
- Publish pump commands that the device can verify as coming from the central unit.
- Expose a way to see current state and recent events (CLI output, log files or a minimal status page).
- Keep running when a single malformed message arrives (never crash on bad input).

**Acceptance:**
- Every pipeline step has at least one automated test with a passing and a failing case.
- Feeding 10,000 random or malformed messages does not crash it.
- A rejected message produces a log entry and no pump command.

> **Your decisions:**
> - Program structure (single process vs separate components; synchronous vs asynchronous).
> - How strict the freshness window is, and what clock difference you tolerate. *Consider:* network delay vs replay window.
> - How you handle out-of-order or lost sequence numbers (strict increment vs a small window). *Consider:* legitimate packet loss and reordering vs allowing replay.
> - What "reject", "flag" and "quarantine a device" each mean, and which events get which treatment.
> - Where state lives (memory vs database) and what happens after a central-unit restart.

---

### 6.6 Intrusion detection (inside `central/`, separately testable)

**Purpose:** the project's headline contribution. Rule-based, transparent and measurable.

**Must detect and log these six classes:**

| # | Class | What it means |
|---|---|---|
| 1 | Abnormal sensor values | Reading outside calibrated physical limits |
| 2 | Unusual rate of change | Change faster than the physical process allows |
| 3 | Unknown devices | Communication from an identity that is not registered or fails authentication |
| 4 | Replay attacks | Repeated or stale messages |
| 5 | Unauthorised actuator commands | Pump activation attempts from an identity that is not allowed |
| 6 | Tampered messages | Message content that fails integrity verification |

Optional extras if time allows: sensor stuck at a constant value; sensor goes silent; motion detected near the device (if the PIR is used); cross-sensor inconsistency.

**Each event record must contain:** time, device identity (if known), event class, the action taken (rejected, flagged, ignored), and enough detail to understand why. Events must reach the dashboard.

**Acceptance:**
- Each of the six classes has an attack script (Section 6.9) that triggers it, and the event appears in the log and on the dashboard.
- Normal simulated scenarios produce no false alarms over the agreed test length.
- Every threshold is in `config/` and justified.

> **Your decisions:**
> - The limits and rate-of-change thresholds for each sensor. These must come from your **calibration data and physical reasoning**, not guesses. Be ready to explain, for example, how fast real soil moisture can change.
> - Whether a single bad reading is rejected immediately or only after repeats. *Consider:* the trade-off between detection speed and false alarms, which is exactly what your false-positive metric measures.
> - Severity levels and response actions (e.g., whether repeated attacks lock a device out).
> - Acknowledge in the report the limits of rule-based detection (it cannot catch attacks that stay inside the rules) and place ML-based detection under future work, as in your outline.

---

### 6.7 Decision engine (inside `central/`)

**Purpose:** decide **whether** and **how much** to water, using more than a single moisture threshold.

**Must:**
- Use at least these inputs: soil moisture, temperature, humidity, light, and a short-term trend.
- **Never** authorise watering on invalid, stale or security-flagged data.
- Prevent rapid on/off switching (hysteresis).
- Size each watering event for the small lab container using short pump runs followed by a soak interval, and respect the pump safety limits.
- Record the reason for every decision, including "no action".
- Include a **baseline mode**: a conventional soil-moisture-threshold-only controller, selectable by configuration, run on identical scenarios for the comparison in Section 6.10.

**Acceptance:**
- A scenario table you design (for example dry/hot/low-humidity, dry/cool/humid, wet/hot, borderline) shows the multi-parameter engine and the baseline making logged decisions for each case.
- Chattering is not observed when soil moisture hovers near the limit.
- No pump command is produced while a relevant security flag is active.

> **Your decisions:**
> - How parameters are combined (rule table, weighted score, staged conditions). Keep it explainable. You must be able to justify each rule with agronomic or physical reasoning, and cite the literature in your review.
> - Thresholds, hysteresis band and trend window, based on calibration.
> - Pump pulse length and soak interval, based on your measured flow rate and soil container.
> - How the engine uses the reservoir level and what it does when water is low.

---

### 6.8 Event log and storage

**Must:**
- Persist security events, decisions, pump activations and device status with timestamps.
- Be queryable for the evaluation scripts (detection latency needs injection time and detection time).
- Not store secrets.

> **Your decision:** CSV vs SQLite vs another store. *Consider:* ease of analysis, concurrency, and the Kenyan Data Protection Act 2019 if any personal data is ever stored. For a sensor-only system it likely is not, and you should state that.

---

### 6.9 Attack and fault tooling (`tools/attacks/`)

**Purpose:** repeatable, controlled security tests. These are **lab-only** tools for your own system.

**Must provide one scripted scenario for each of:**

| Scenario | What it does |
|---|---|
| Unknown device | Connects with an unregistered identity |
| Invalid credentials | Connects with wrong credentials |
| Replay | Captures a legitimate message and resends it later |
| Data tampering | Alters a message in transit or before sending |
| Unauthorised command | Attempts pump activation from a non-permitted identity |
| Abnormal readings | Injects unrealistic or impossible values |
| Rate-of-change spike | Injects a sudden jump |
| Flood (optional) | Sends many messages quickly (denial-of-service style) |

**Rules:**
- Target only your own lab broker and devices.
- Each script reports what it did, with timestamps, so detection latency can be computed.
- Each script is parameterised (count, timing) for repeated runs.

**Acceptance:** each scenario runs from a single command and produces a machine-readable record of injection times.

---

### 6.10 Metrics and comparison (`tools/metrics/`)

**Must compute from the logs:**

| Metric | Definition |
|---|---|
| Detection rate | Attacks detected / attacks injected |
| False-positive rate | Legitimate messages flagged / legitimate messages sent |
| Detection latency | Time of detection minus time of injection |
| Communication latency | Time from device send to central-unit receipt |
| Irrigation response time | Decision time to pump activation |
| Offline success rate | Correct local operations during outages / operations required |
| Water used | Volume dispensed per approach, over identical scenarios |
| Pump delivery volume | Water delivered per activation (hardware only) |

**Also must:**
- Run the multi-parameter and baseline modes on **identical** scenarios and tabulate the differences in decisions and water use.
- Repeat each experiment enough times to report a spread, not a single number.
- Produce charts that can go straight into the report.

**Rule for the report:** state only what you measured. If the comparison shows no clear advantage, say so. The outline explicitly requires this.

> **Your decision:** number of repetitions, scenario set, and how you decide that two sets of results differ meaningfully. Keep the statistics simple and honest.

---

### 6.11 ThingsBoard dashboard (`dashboard/`)

**Must display:**

- Live sensor readings.
- Soil moisture levels.
- Temperature and humidity.
- Irrigation/pump status.
- Pump activation history.
- Security alerts.
- Device connectivity (online/offline).

**Also:**
- Document setup steps well enough that someone else can recreate it: device creation, credentials, data flow path, dashboard widgets and alarm rules.
- Export the dashboard definition into the repo.
- Take screenshots for the report.

**Acceptance:** with the simulator running, all widgets update, a security alert appears within a reasonable time of an injected attack, and a device going silent shows as offline.

> **Your decisions:**
> - Hosting option (ThingsBoard Cloud, self-hosted community edition on a laptop/VM, or another). *Consider:* free-tier limits and demo-day reliability.
> - Whether the dashboard receives data from the central unit (after validation) or directly from devices. *Consider:* showing unvalidated data on a dashboard can mislead operators, and the cloud-dependency point of your novelty claim.
> - Whether the dashboard can only display, or can also trigger commands. If it can command the pump, the same security checks must apply.

---

## 7. Cross-cutting requirements

### 7.1 Security requirements (from outline 2.4)

Device authentication; encrypted communication; message integrity verification; replay prevention; unauthorised command detection; abnormal sensor reading detection; security event logging.

### 7.2 Performance and reliability

Define **numerical targets yourselves**, justified by your use case, for: sensor accuracy, communication latency, automated response time, detection latency, and behaviour during outages (how long the system must keep operating locally, and what safe state it falls back to).

> **Your decision:** the targets themselves. The Test section evaluates against the targets you set, so set measurable ones.

### 7.3 Safe operating policy

Document what the pump does in each failure case: sensor failure, communication loss, central-unit loss, low reservoir, security alert, restart. The reliability tests check that the system follows this policy.

### 7.4 Constraints to state in the report

Hardware (limited memory, pin count), power, Wi-Fi coverage, privacy/regulatory (Kenyan Data Protection Act 2019 if personal data), budget, and time.

### 7.5 Costs and resources

Build a simple cost table (components, hosting, your time) and ongoing costs (hosting, replacement sensors, calibration time).

---

## 8. Software development workflow (the Implementation section asks for this)

**Expected practice, with evidence you can screenshot:**

- **Version control:** Git with a shared remote. Short-lived feature branches, pull requests with at least one reviewer, meaningful commit messages. Tag releases (for example `v0.1-sim`, `v1.0-demo`).
- **Task management:** an issue board where each task has an owner. The Discussion section requires you to explain how work was divided between group members, so this is your evidence.
- **Testing:** automated tests run on every change (locally or via CI). Record the test run output.
- **Deployment:** a documented, repeatable way to start the broker, central unit and dashboard, and to flash the firmware.
- **Code review checklist:** secrets not committed; thresholds in config; every rejection path logged; no crash on bad input.

---

## 9. Concepts to understand before building

Each team member should be able to explain these without notes:

- MQTT: topics, QoS levels, retained messages, last will, client IDs, and ACLs.
- TLS: what it protects, how certificates and a CA work, why the client checks the server, and why a device needs a roughly correct clock to validate certificates.
- What TLS does **not** protect against (application-layer replay, a compromised or malicious but legitimate client).
- HMAC: what it proves, why it needs a shared secret, and why a plain hash does not do the same job.
- Replay attacks: why a captured valid message is dangerous, and how timestamps and sequence numbers each help and where each one fails.
- Rate-of-change and range checks, and the trade-off between false positives and false negatives.
- Hysteresis and why it protects actuators.
- Edge vs cloud processing.
- Soil-moisture sensing: capacitive vs resistive, and why calibration is needed.
- Basic metrics: detection rate, false-positive rate, latency.

---

## 10. Test plan

Fill in the **Result** column with real measurements. Do not pre-fill it. Keep raw evidence in `docs/test-results/`.

### 10.1 Functional tests

| ID | Requirement | Procedure | Expected outcome | Result | Evidence |
|---|---|---|---|---|---|
| F1 | Sensor monitoring | Run simulator/hardware, check every sensor reports | All sensors report valid readings | | |
| F2 | Cloud monitoring | Observe dashboard | Data appears and updates | | |
| F3 | Intelligent irrigation | Run the scenario table | Decisions match design intent | | |
| F4 | Automated actuation | Trigger a decision | Pump activates (hardware) or state changes (sim) | | |
| F5 | Pump stop | Reach target conditions | Pump stops | | |
| F6 | Delivery volume (hardware) | Measure water per activation | Volume recorded; repeatable within a stated spread | | |

### 10.2 Security tests

| ID | Test | Procedure | Expected outcome | Result | Evidence |
|---|---|---|---|---|---|
| S1 | Unknown device | Connect an unregistered device | Connection rejected | | |
| S2 | Invalid credentials | Authenticate with wrong credentials | Authentication fails | | |
| S3 | Replay attack | Resend an old sensor message | Message rejected; event logged | | |
| S4 | Data tampering | Modify a message | Integrity verification fails | | |
| S5 | Unauthorised command | Attempt pump activation from a non-permitted identity | Command rejected; pump does not run | | |
| S6 | Abnormal readings | Inject unrealistic values | Reading flagged or rejected | | |
| S7 | Eavesdropping | Capture traffic on the network | No readable payload | | |
| S8 | Decision safety | Inject attack while conditions favour watering | No watering results from the tampered data | | |

### 10.3 Reliability tests

| ID | Test | Expected outcome | Result | Evidence |
|---|---|---|---|---|
| R1 | Wi-Fi interrupted | Local rules continue; safe policy followed | | |
| R2 | Cloud unavailable | Device and central unit continue | | |
| R3 | Sensor stops transmitting | Detected; safe policy followed | | |
| R4 | Microcontroller restarts | Pump off; no old message accepted; state sane | | |
| R5 | Reconnection after outage | Buffered events delivered once; no stale commands executed | | |
| R6 | Central unit restart | Recovers; no duplicate actions | | |

### 10.4 Evaluation

Run the metric scripts (Section 6.10), then write each result against your requirements: **met, partly met, or not met**, with the evidence. Limitations belong here too, since the Test section asks for effectiveness, limitations and fitness for purpose.

---

## 11. Definition of done

- [ ] Clean clone runs the simulator, broker, central unit and tests from the README alone.
- [ ] All Section 10 tests executed on the simulator; results recorded.
- [ ] Firmware compiles and passes bench tests on the real board.
- [ ] All six detection classes demonstrated and logged.
- [ ] Dashboard shows every required item and exports are committed.
- [ ] Multi-parameter vs baseline comparison run on identical scenarios.
- [ ] Metrics computed from real logs with repeated runs.
- [ ] Decision Log complete; every **Your decision** answered with reasons.
- [ ] No secrets in Git history.
- [ ] Tagged release for the demo.
- [ ] Every group member has walked through each module aloud.
- [ ] Hand over to `docs/HARDWARE_GUIDE.md` for integration.

---

## 12. Decision log (fill in as you go)

Copy this table to `docs/decision-log.md`. You will lean on it for the Design section ("justify key technical decisions") and for questions in the presentation.

| # | Decision | Options considered | Choice | Reasons and evidence | Where it appears in the report |
|---|---|---|---|---|---|
| 1 | Board (ESP32 vs ESP8266) | | | | Req / Design |
| 2 | Message format and fields | | | | Design |
| 3 | Integrity mechanism | | | | Design |
| 4 | Time source | | | | Design |
| 5 | Sequence-number persistence | | | | Design |
| 6 | Freshness window and ordering policy | | | | Design / Test |
| 7 | Broker authentication method | | | | Design |
| 8 | TLS version and certificates | | | | Design |
| 9 | Detection limits and rate thresholds | | | | Design / Test |
| 10 | Reject vs flag policy | | | | Design |
| 11 | Decision combination method | | | | Design |
| 12 | Pump pulse and soak timings | | | | Design / Test |
| 13 | Edge vs central authority | | | | Design |
| 14 | Storage choice | | | | Design |
| 15 | Dashboard hosting and data path | | | | Req / Design |
| 16 | Performance and reliability targets | | | | Req / Test |
| 17 | Test repetitions and scenario set | | | | Test |

---

## 13. Viva preparation (use these on each other)

Be ready to answer, in your own words:

1. Why is TLS alone not enough to stop a replay attack?
2. What would an attacker need to forge a valid message in your system?
3. What happens if your device clock is wrong?
4. Walk through exactly what your central unit does with a replayed message.
5. How did you choose each detection threshold?
6. How would you reduce false positives without missing real attacks?
7. Why do you use hysteresis, and what happens without it?
8. What does the pump do if the central unit disappears mid-watering?
9. What does your comparison actually prove, and what does it not?
10. What would you change to scale to ten zones or a field-rated pump?
11. Who wrote which part, and how did you check each other's work?

---

## 14. Risks for the software work

| Risk | Mitigation |
|---|---|
| Board lacks memory for TLS plus integrity checks | Check early with a minimal secure-connection test; reduce message size; consider the ESP32 |
| Device clock wrong, so certificate checks fail | Decide the time source early; test with the broker's real certificates |
| False alarms on legitimate data | Tune using baseline data; measure the false-positive rate explicitly |
| Demo-day network or cloud failure | Local broker option, recorded backup demo, simulator ready |
| Secrets leaked to Git | `.gitignore`, review checklist, scan before the release tag |
| Unequal workload or one person knows everything | Issue board owners, rotation of review duty, viva practice |
| Time lost debugging hardware | Finish and test on the simulator first; use the staged bring-up guide |
