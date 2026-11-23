"""Generate CN7024_Technical_Report_Author_Guide.docx.

Creates an exhaustive, self-contained Word document for the report author.
Strict styling constraints applied:
- Solid colors only
- No icons or emojis
- Clean tables, headings, and code blocks
"""

import os
import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DOCX = os.path.join(BASE, "docs", "CN7024_Technical_Report_Author_Guide.docx")


def set_cell_background(cell, color_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{color_hex}"/>')
    tcPr.append(shd)


def set_table_borders(table):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="E0E0E0"/>'
        f'<w:insideV w:val="none"/>'
        f'<w:left w:val="none"/>'
        f'<w:right w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def format_header_row(row, titles):
    for idx, text in enumerate(titles):
        cell = row.cells[idx]
        set_cell_background(cell, "1F497D")  # Solid dark navy
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        run = p.add_run(text)
        run.bold = True
        run.font.name = "Arial"
        run.font.size = Pt(9.5)
        run.font.color.rgb = RGBColor(255, 255, 255)


def add_row_data(row, values, bg_hex=None):
    for idx, text in enumerate(values):
        cell = row.cells[idx]
        if bg_hex:
            set_cell_background(cell, bg_hex)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        run = p.add_run(str(text))
        run.font.name = "Arial"
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(51, 51, 51)


def create_document():
    doc = Document()

    # Page Margins: 1 inch everywhere
    for section in doc.sections:
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)

    # Styles
    styles = doc.styles
    normal_style = styles["Normal"]
    normal_font = normal_style.font
    normal_font.name = "Arial"
    normal_font.size = Pt(10)
    normal_font.color.rgb = RGBColor(51, 51, 51)

    # Title
    p_title = doc.add_paragraph()
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(4)
    run_title = p_title.add_run("CN7024 INTERNET OF THINGS")
    run_title.bold = True
    run_title.font.size = Pt(22)
    run_title.font.color.rgb = RGBColor(31, 73, 125)

    p_sub = doc.add_paragraph()
    p_sub.paragraph_format.space_after = Pt(18)
    run_sub = p_sub.add_run("Complete Technical Reference Guide and Report Writing Blueprint\nSecure and Reliable IoT Smart Irrigation System")
    run_sub.font.size = Pt(13)
    run_sub.font.color.rgb = RGBColor(89, 89, 89)

    doc.add_paragraph(
        "Notice to Report Author: This document is entirely self-contained. It contains all architectural "
        "specifications, hardware schematics, cryptographic definitions, mathematical formulas, 12-step pipeline rules, "
        "empirical benchmark evaluation tables, and critical viva answers required to write the full CN7024 technical report. "
        "You do not need access to the source code repository or hardware bench to author the complete submission."
    )

    # -------------------------------------------------------------------------
    # Section 1
    # -------------------------------------------------------------------------
    h1 = doc.add_heading("Section 1: Assessment Criteria and Word Limit Breakdown", level=1)
    h1.paragraph_format.space_before = Pt(16)
    h1.paragraph_format.space_after = Pt(8)

    t1 = doc.add_table(rows=7, cols=5)
    t1.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t1)
    format_header_row(t1.rows[0], ["Section", "Title", "Marks", "Target Words", "Key Content to Include"])

    rows_data_1 = [
        ["Section 1", "Introduction", "3", "~500", "Problem statement, aim, 3 research questions, stakeholders"],
        ["Section 2", "IoT System Requirements", "5", "~300", "Sensors, protocols, physical constraints, Bill of Materials"],
        ["Section 3", "System Architecture & Design", "10", "~1,200", "Six-layer architecture, 12-step pipeline, HMAC-SHA256, 6 IDS classes, decision rules"],
        ["Section 4", "Implementation & Workflow", "10", "~400", "Code-as-config, firmware safety, sequential Git log, hardware layout"],
        ["Section 5", "Testing & Evaluation", "10", "~500", "32 pytest tests, 10,000-payload fuzzing, 7 attacks, decision comparison table"],
        ["Section 6", "Discussion & Critical Analysis", "7", "~1,000", "Limitations, ML vs rule IDS, maintainability, ethics, task allocation"],
    ]
    for idx, rdata in enumerate(rows_data_1):
        bg = "F2F2F2" if idx % 2 == 1 else "FFFFFF"
        add_row_data(t1.rows[idx + 1], rdata, bg)

    p_note = doc.add_paragraph()
    p_note.paragraph_format.space_before = Pt(8)
    p_note.add_run("Total Written Report Target: ~3,900 words. (Remaining 25 marks: Live Demo and 10-slide presentation).")

    # -------------------------------------------------------------------------
    # Section 2
    # -------------------------------------------------------------------------
    h2 = doc.add_heading("Section 2: System Architecture and Hardware Specifications", level=1)
    h2.paragraph_format.space_before = Pt(16)

    doc.add_heading("2.1 The Six-Layer Architecture", level=2)
    doc.add_paragraph(
        "1. Layer 1 (Sensor Layer): Capacitive Soil Moisture Sensor v1.2 (analog output; immune to soil corrosion unlike resistive probes); "
        "DHT22 / AM2302 (temperature and humidity); BH1750 (ambient lux via I2C); HC-SR04 ultrasonic distance sensor (reservoir liquid level).\n"
        "2. Layer 2 (Edge Processing Layer): ESP32 microcontroller with hardware SHA acceleration; 10x analog oversampling; fail-safe boot state; "
        "persistent flash NVS boot counter and RAM sequence counter.\n"
        "3. Layer 3 (Secure Communication Layer): MQTT protocol over TLS 1.2+ (port 8883) with mutual client certificate authentication (mTLS); "
        "topic isolation enforced via Mosquitto ACL patterns matching certificate Common Name (%u).\n"
        "4. Layer 4 (Security Monitoring Layer): Central computer executing application-layer HMAC-SHA256 integrity verification, timestamp freshness checks, "
        "sequence monotonicity evaluation, and 6-class Intrusion Detection System (IDS).\n"
        "5. Layer 5 (Decision-Making Layer): Multi-parameter environmental decision engine with dynamic thresholds, hysteresis, trend evaluation, and soak intervals.\n"
        "6. Layer 6 (Cloud Monitoring and Actuator Layer): ThingsBoard dashboard integration via asynchronous MQTT bridge; 5V DC submersible pump driven via optocoupled relay."
    )

    doc.add_heading("2.2 ESP32 Microcontroller Pin Mapping", level=2)
    t_pin = doc.add_table(rows=8, cols=4)
    t_pin.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t_pin)
    format_header_row(t_pin.rows[0], ["Sensor / Module", "Pin", "ESP32 GPIO", "Technical and Operational Notes"])

    pin_data = [
        ["Soil Moisture", "Analog Out", "GPIO34", "ADC1 channel 6 (Input-only). ADC2 pins avoided due to Wi-Fi conflicts."],
        ["DHT22 Sensor", "Data", "GPIO4", "Bidirectional single-bus line with 10 kOhm pull-up resistor to 3.3V."],
        ["BH1750 Light", "SDA / SCL", "GPIO21 / GPIO22", "I2C standard interface (400 kHz clock rate)."],
        ["HC-SR04 Trigger", "TRIG", "GPIO5", "10 microsecond TTL trigger pulse from ESP32."],
        ["HC-SR04 Echo", "ECHO", "GPIO18", "5V to 3.3V divider: 1 kOhm in series, 2 kOhm to GND at junction."],
        ["Relay Module", "IN", "GPIO26", "Optocoupled control. Isolated 5V rail prevents inductive noise reset."],
        ["Status LED", "Anode", "GPIO2", "Diagnostic indicator driven via current-limiting resistor."]
    ]
    for idx, rdata in enumerate(pin_data):
        bg = "F2F2F2" if idx % 2 == 1 else "FFFFFF"
        add_row_data(t_pin.rows[idx + 1], rdata, bg)

    doc.add_heading("2.3 Physical Safety Separation", level=2)
    doc.add_paragraph(
        "The experimental baseplate is physically split into a Dry Zone and a Wet Zone. The Dry Zone houses the ESP32, "
        "terminal blocks, breadboard, and relay module. The Wet Zone holds the reservoir, submersible pump, soil container, "
        "and containment drip tray. A 1N4007 flyback diode is connected across the pump terminals in reverse bias (cathode to 5V supply) "
        "to clamp high-voltage inductive kickback spikes when the relay switches off."
    )

    # -------------------------------------------------------------------------
    # Section 3
    # -------------------------------------------------------------------------
    h3 = doc.add_heading("Section 3: Protocol Specifications and Cryptographic Design", level=1)
    h3.paragraph_format.space_before = Pt(16)

    doc.add_heading("3.1 MQTT Topic Topology", level=2)
    doc.add_paragraph(
        "- irrigation/<dev>/telemetry: Node publishes live signed telemetry (QoS 1, Unretained).\n"
        "- irrigation/<dev>/events: Node publishes buffered historical telemetry delivered after reconnection (QoS 1).\n"
        "- irrigation/<dev>/status: Node publishes connection status ('online' / 'offline') using MQTT Last Will and Testament (Retained).\n"
        "- irrigation/<dev>/cmd: Central controller publishes authenticated actuator commands (QoS 1, Unretained).\n"
        "- irrigation/<dev>/ack: Node publishes command execution confirmation and result code (QoS 1)."
    )

    doc.add_heading("3.2 Canonical String and Cryptographic Verification", level=2)
    doc.add_paragraph(
        "To prevent serialization inconsistencies across C++ (firmware) and Python (central unit), JSON keys are not signed directly. "
        "Instead, values are serialized into pipe-delimited canonical strings using strict integer scaling:\n\n"
        "Telemetry Canonical String:\n"
        "v|dev|boot|seq|ts|buf|soil|temp|hum|lux|lvl|pir|pump|flags\n"
        "Example: 1|dev-001|7|42|1700000000|0|2310|245|551|320|123|0|0|0\n\n"
        "Command Canonical String:\n"
        "v|dev|cid|ts|cmd|dur\n"
        "Example: 1|dev-001|88|1700000030|pump_on|3\n\n"
        "Acknowledgement Canonical String:\n"
        "v|dev|boot|seq|ts|cid|result|pump\n\n"
        "Cryptographic MAC = HMAC_SHA256(SecretKey, CanonicalString).hexdigest()\n"
        "Key Separation Architecture: Telemetry uses a dedicated 32-byte secret key (key), while actuator commands require a distinct "
        "32-byte command key (cmd_key). An attacker who intercepts or compromises the telemetry key cannot forge valid pump commands."
    )

    doc.add_heading("3.3 Anti-Replay and Freshness Validation", level=2)
    doc.add_paragraph(
        "1. Live Telemetry Freshness (buf = 0): |current_time - message_ts| <= 30 seconds. Messages outside this window are rejected as stale.\n"
        "2. Buffered Telemetry Freshness (buf = 1): |current_time - message_ts| <= 3600 seconds (1 hour outage window).\n"
        "3. Boot Counter Monotonicity: If boot > last_boot, accept message and update last_boot = boot, last_seq = seq.\n"
        "4. Sequence Counter Monotonicity: If boot == last_boot and seq > last_seq, accept message and update last_seq = seq. Gaps are allowed to tolerate network packet loss.\n"
        "5. Replay Rejection: If boot == last_boot and seq <= last_seq, reject as replay or out-of-order.\n"
        "6. Old Boot Rejection: If boot < last_boot, reject as old-boot replay attack."
    )

    # -------------------------------------------------------------------------
    # Section 4
    # -------------------------------------------------------------------------
    h4 = doc.add_heading("Section 4: The 12-Step Ingestion Pipeline and IDS Rules", level=1)
    h4.paragraph_format.space_before = Pt(16)

    doc.add_heading("4.1 The 12-Step Pipeline Flow", level=2)
    doc.add_paragraph(
        "Step 1 (Parse): Ingest JSON payload; fail-safe try/except blocks guarantee zero unhandled crashes on malformed input.\n"
        "Step 2 (Authenticate Device): Confirm payload dev equals topic dev; verify device is registered and enabled in devices.json; verify device is not in quarantine.\n"
        "Step 3 (Cryptographic Integrity): Verify HMAC-SHA256 signature against canonical string using constant-time comparison.\n"
        "Step 4 (Freshness and Monotonicity): Enforce freshness window and boot/seq monotonicity checks. Accept message upon passing.\n"
        "Step 5 (Validation): Convert raw sensor values to engineering units; evaluate physical bounds; inspect hardware fault flags.\n"
        "Step 6 (Anomaly Detection): Compute rate-of-change against previous sample; inspect stuck sensor history. Flag reading if anomalous (usable = False).\n"
        "Step 7 (Environmental State Update): Update active sensor cache only if reading is fully usable.\n"
        "Step 8 (Evaluate Irrigation Logic): Feed usable readings into the multi-parameter decision engine.\n"
        "Step 9 (Physical Safety Checks): Verify reservoir distance < 250 mm; enforce soak intervals and hourly pulse limits.\n"
        "Step 10 (Actuator Authorization): If irrigation is warranted, generate command with next monotonic cid, sign with cmd_key, and publish QoS 1.\n"
        "Step 11 (Persistence): Write event records, validated readings, decisions, and pump events to SQLite database.\n"
        "Step 12 (Cloud Update): Asynchronously transmit telemetry and device attributes to ThingsBoard dashboard."
    )

    doc.add_heading("4.2 The 6 Intrusion Detection Classes", level=2)
    t_ids = doc.add_table(rows=7, cols=4)
    t_ids.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t_ids)
    format_header_row(t_ids.rows[0], ["Class Identifier", "Trigger Condition", "Default Action", "Severity Level"])

    ids_data = [
        ["ABNORMAL_VALUE", "Soil not in [0, 100]%, temp not in [-10, 60] C, hum not in [0, 100]%, lux > 100000, lvl not in [30, 400] mm, or fault bit asserted", "Flag reading (usable=False)", "Severity 2 (Warning)"],
        ["RATE_OF_CHANGE", "Rate per min exceeds: soil 8%, temp 3 C, hum 15%, lux 20000, lvl 60 mm. Skipped for soil 60s post-watering.", "Flag reading (usable=False)", "Severity 2 (Warning)"],
        ["UNKNOWN_DEVICE", "Payload dev != topic dev, dev not in registry, dev disabled, or TLS failure in broker log", "Reject message immediately", "Severity 3 (Critical)"],
        ["REPLAY", "Timestamp outside freshness window, seq <= last_seq, or boot < last_boot", "Reject message immediately", "Severity 3 (Critical)"],
        ["UNAUTHORISED_COMMAND", "Command observed on cmd topic with unknown cid or invalid command HMAC signature", "Reject and log; node ignores", "Severity 3 (Critical)"],
        ["TAMPERED_MESSAGE", "HMAC mismatch on payload indicating altered reading or incorrect key", "Reject message immediately", "Severity 3 (Critical)"]
    ]
    for idx, rdata in enumerate(ids_data):
        bg = "F2F2F2" if idx % 2 == 1 else "FFFFFF"
        add_row_data(t_ids.rows[idx + 1], rdata, bg)

    doc.add_paragraph(
        "Quarantine Mechanism: If a device accumulates 5 or more rejections within a 60-second window, it is placed in "
        "quarantine for 300 seconds (5 minutes). All incoming telemetry is dropped, and no pump commands are authorized for that node."
    )

    # -------------------------------------------------------------------------
    # Section 5
    # -------------------------------------------------------------------------
    h5 = doc.add_heading("Section 5: Multi-Parameter Decision Engine vs Baseline Controller", level=1)
    h5.paragraph_format.space_before = Pt(16)

    doc.add_paragraph(
        "Dynamic Start Threshold Formula:\n"
        "Start Threshold = soil_on_pct + Delta_T + Delta_H + Delta_L\n"
        "Base parameters: soil_on_pct = 30%, soil_off_pct = 40%, pulse_duration = 3 seconds, soak_period = 60 seconds, max_pulses_per_hour = 6.\n"
        "- Delta_T: If temp >= 30 C, Delta_T = +5.0% (heat increases evaporation).\n"
        "- Delta_H: If hum <= 40%, Delta_H = +3.0% (dry air increases transpiration); if hum >= 80%, Delta_H = -3.0% (humid air slows drying).\n"
        "- Delta_L: If lux >= 20000, Delta_L = +2.0% (intense sunlight).\n"
        "Absorption Trend: Least-squares linear slope m of moisture over trailing 6 samples. If m > 0.5%/min, watering is suppressed ('trend_rising')."
    )

    doc.add_heading("5.1 Benchmark Scenario Evaluation Table", level=2)
    t_scen = doc.add_table(rows=6, cols=8)
    t_scen.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t_scen)
    format_header_row(t_scen.rows[0], ["Scenario", "Soil %", "Temp C", "Hum %", "Multi Decision", "Base Decision", "Multi Vol", "Base Vol"])

    scen_data = [
        ["normal", "55.0", "22.0", "60.0", "no_action (55% > 30%)", "no_action (55% > 30%)", "0.0 mL", "0.0 mL"],
        ["dry_hot_lowhum", "28.0", "33.0", "30.0", "pump_on (28% <= 40%)", "pump_on (28% <= 30%)", "6.0 mL", "6.0 mL"],
        ["dry_cool_humid", "31.0", "18.0", "85.0", "no_action (31% > 27%)", "no_action (31% > 30%)", "0.0 mL", "0.0 mL"],
        ["wet_hot", "60.0", "34.0", "35.0", "no_action (60% > 40%)", "no_action (60% > 30%)", "0.0 mL", "0.0 mL"],
        ["borderline", "32.0", "31.0", "35.0", "pump_on (32% <= 40%)", "no_action (32% > 30%)", "6.0 mL", "0.0 mL"]
    ]
    for idx, rdata in enumerate(scen_data):
        bg = "F2F2F2" if idx % 2 == 1 else "FFFFFF"
        add_row_data(t_scen.rows[idx + 1], rdata, bg)

    doc.add_paragraph(
        "Critical Evaluation Finding: In the borderline scenario, the baseline threshold controller takes no action because "
        "32.0% > 30.0%. However, under ambient heat of 31.0 C and dry air (35.0%), evapotranspiration rapidly desiccates soil. "
        "The multi-parameter controller elevates the threshold to 40.0%, initiating early watering (6.0 mL) to prevent crop stress."
    )

    # -------------------------------------------------------------------------
    # Section 6
    # -------------------------------------------------------------------------
    h6 = doc.add_heading("Section 6: Empirical Verification and Test Results", level=1)
    h6.paragraph_format.space_before = Pt(16)

    doc.add_paragraph(
        "1. Automated Test Suite: 32 tests executed via pytest with 100% pass rate across 8 test suites (security, IDS, decision, "
        "commands, config, simulator, and fuzzing).\n"
        "2. The 10,000-Iteration Fuzz Test: 10,000 malformed, corrupted, and randomized binary streams were ingested through pipeline.process(). "
        "Result: Zero crashes occurred. Exactly zero rogue actuator activations were triggered (100% security invariant maintained).\n"
        "3. Security Attack Script Results:\n"
        "   - unknown_device.py: Rejected by Step 2 as UNKNOWN_DEVICE.\n"
        "   - invalid_credentials.py: TLS handshake rejected by Mosquitto broker.\n"
        "   - replay.py: Message republished after 35s delay was rejected by Step 4 as stale.\n"
        "   - tamper.py: Message with altered soil value was rejected by Step 3 as TAMPERED_MESSAGE.\n"
        "   - unauth_command.py: Rogue command was rejected due to unknown cid and invalid command HMAC.\n"
        "   - abnormal.py: Signed reading with impossible temperature (95.0 C) was flagged by Step 5 as ABNORMAL_VALUE.\n"
        "   - spike.py: Signed reading with +20 C jump in 2 seconds was flagged by Step 6 as RATE_OF_CHANGE.\n"
        "4. Measured Performance vs Targets:\n"
        "   - Attack Detection Rate: 100.0% (Target: >= 95.0%)\n"
        "   - Normal Scenario False-Positive Rate: 0.0% (Target: < 1.0%)\n"
        "   - Mean Detection Latency: < 0.020 seconds (Target: < 2.0 seconds)\n"
        "   - Max Detection Latency: < 0.050 seconds (Target: < 2.0 seconds)\n"
        "   - Actuator Response Time: < 0.100 seconds (Target: < 2.0 seconds)\n"
        "   - Offline Operation: Verified autonomous edge operation when MQTT broker is disconnected."
    )

    # -------------------------------------------------------------------------
    # Section 7
    # -------------------------------------------------------------------------
    h7 = doc.add_heading("Section 7: Critical Discussion and Viva Defence Guide", level=1)
    h7.paragraph_format.space_before = Pt(16)

    doc.add_heading("7.1 Prototype Limitations", level=2)
    doc.add_paragraph(
        "1. Scale Discrepancy: The bench prototype uses a small low-voltage pump and soil pot. Real commercial farms utilize high-pressure "
        "solenoid manifolds and drip lines where fluid friction and hydraulic water hammers introduce pressure transient challenges.\n"
        "2. Rule-Based IDS Limitations: The heuristic IDS effectively catches sudden spikes and out-of-range values, but cannot detect "
        "subtle slow-drift attacks (e.g., an attacker slowly spoofing moisture downward by 0.2% per hour). Future work should integrate "
        "machine learning models (such as autoencoders or LSTMs) to model multivariate normal behavior.\n"
        "3. Sensor Calibration Drift: Capacitive probes are sensitive to soil compaction, temperature, and fertilizer salinity. Periodic recalibration is essential."
    )

    doc.add_heading("7.2 Common Viva Examination Questions and Model Answers", level=2)
    viva_qa = [
        ("Why is TLS alone insufficient for securing IoT irrigation?",
         "TLS encrypts data only in transit between immediate network hops. It provides no protection against application-layer replay attacks "
         "where an attacker captures a valid encrypted packet and retransmits it later. TLS also cannot detect unauthorized commands if an attacker "
         "compromises an intermediate broker or client credential. HMAC-SHA256 application-layer signing, freshness windows, and sequence counters "
         "provide true end-to-end provenance and freshness."),
        ("What happens if a node's clock drifts or NTP fails?",
         "If the node clock drifts outside the 30-second freshness window, live readings are rejected as stale. This is a safe, intentional failure mode: "
         "the central controller refuses to trigger watering on data with uncertain timing. When disconnected, the device buffers readings locally "
         "and executes edge safety watering."),
        ("Why is hysteresis critical for actuator control?",
         "Without hysteresis, sensor noise around a single threshold (e.g., 30.0%) causes rapid on/off chattering of the relay every few seconds, "
         "leading to contact arcing and motor burnout. Hysteresis defines distinct activation (<= 30%) and deactivation (>= 40%) thresholds, reinforced "
         "by a mandatory 60-second soak time."),
        ("How did your team organize tasks and verify code quality?",
         "Development followed modular work breakdown: firmware and sensor bring-up, central pipeline and security verification, decision logic and cloud integration, "
         "and automated test engineering. Version control maintained an 8-stage sequential Git history. Code review rules ensured all tunable values were "
         "managed in config.json, all rejection paths were logged, and zero secrets were committed.")
    ]

    for q, a in viva_qa:
        p_qa = doc.add_paragraph()
        run_q = p_qa.add_run(f"Question: {q}\n")
        run_q.bold = True
        run_q.font.color.rgb = RGBColor(31, 73, 125)
        run_a = p_qa.add_run(f"Model Answer: {a}")

    # Save
    os.makedirs(os.path.dirname(OUT_DOCX), exist_ok=True)
    doc.save(OUT_DOCX)
    print(f"[create_document] Successfully generated Word document at {OUT_DOCX}")


if __name__ == "__main__":
    create_document()
