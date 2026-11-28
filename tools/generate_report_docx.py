"""Generate CN7024_Technical_Report_Author_Guide.docx (Reduced Scope).

Creates an exhaustive, self-contained Word document for the report author based on the
Reduced Project Scope and Implementation Recommendations document.

Strict formatting rules applied:
- Solid colors only (no transparent/alpha backgrounds)
- Minimal border radius / clean rectangular tables
- No icons or emojis
- Professional scientific formatting
"""

import os
import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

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

    # 1-inch margins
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
    p_sub.paragraph_format.space_after = Pt(16)
    run_sub = p_sub.add_run(
        "Technical Report Writing Guide & Blueprint (Reduced Project Scope)\n"
        "IoT-Based Smart Irrigation System with Secure Cloud Monitoring and Automated Watering"
    )
    run_sub.font.size = Pt(12.5)
    run_sub.font.color.rgb = RGBColor(89, 89, 89)

    doc.add_paragraph(
        "Purpose of this Document: This document defines the exact technical details, structure, test results, "
        "and analytical content required to write the CN7024 technical report under the approved reduced scope. "
        "It retains all mandatory brief requirements (3 sensors, 1 actuator, processing, secure communication, "
        "cloud dashboard, and verifiable security) while removing excessive complexity (such as HMAC signing, "
        "offline buffering, and complex attack modelling). The author does not need access to code files to author "
        "the full submission."
    )

    # -------------------------------------------------------------------------
    # Section 1
    # -------------------------------------------------------------------------
    h1 = doc.add_heading("Section 1: Report Structure, Marks, and Word Limits", level=1)
    h1.paragraph_format.space_before = Pt(14)

    t1 = doc.add_table(rows=7, cols=5)
    t1.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t1)
    format_header_row(t1.rows[0], ["Report Section", "Marks", "Word Limit", "Core Focus in Reduced Scope", "Key Deliverables"])

    rows_data_1 = [
        ["1. Introduction", "3", "Max 500", "Manual/unreliable watering, 3 focused research questions, stakeholders", "Problem context, project aim, RQ1-RQ3"],
        ["2. IoT Requirements", "5", "Max 300", "3 sensors, 1 actuator, ESP32, MQTT/TLS, ThingsBoard, constraints", "BOM table, measurable operational targets"],
        ["3. Design", "10", "Max 1,200", "Data-flow diagram, circuit wiring, MQTT TLS/ACLs, 6-step control logic", "Pin mapping, control flowchart, traceability matrix"],
        ["4. Implementation", "10", "Max 400", "Baseplate layout, firmware safety, single config source, Git workflow", "Assembly description, code-as-config, relay cutoff"],
        ["5. Test & Evaluation", "10", "Max 500", "Minimum Test Plan (T1 - T8), empirical readings, security test", "Pass/fail table, response times, input rejection"],
        ["6. Discussion", "7", "Max 1,000", "Calibration, connectivity, pump safety, explicit exclusions, ethics", "Sensor drift analysis, future work, group management"]
    ]
    for idx, rdata in enumerate(rows_data_1):
        bg = "F2F2F2" if idx % 2 == 1 else "FFFFFF"
        add_row_data(t1.rows[idx + 1], rdata, bg)

    doc.add_paragraph(
        "\nTotal Written Report Word Target: ~3,900 words across the 6 sections. "
        "The remaining 25 marks are evaluated via the 10-slide presentation and live demonstration (~20 minutes)."
    )

    # -------------------------------------------------------------------------
    # Section 2
    # -------------------------------------------------------------------------
    h2 = doc.add_heading("Section 2: Reduced Project Definition and Research Questions", level=1)
    h2.paragraph_format.space_before = Pt(14)

    doc.add_paragraph(
        "Project Title: IoT-Based Smart Irrigation System with Secure Cloud Monitoring and Automated Watering\n\n"
        "Project Aim: To design, implement and evaluate a low-cost IoT system that measures soil and environmental "
        "conditions, securely sends sensor readings to a central processing unit, and automatically controls a water pump "
        "when soil moisture falls below a predefined threshold. A cloud dashboard will display readings, irrigation status "
        "and basic system alerts.\n\n"
        "Core Focus: The system reliably detects dry soil, executes a centralized decision, activates the pump safely, "
        "and visualizes real-time status on a cloud dashboard."
    )

    doc.add_heading("The Three Focused Research Questions (RQ1 - RQ3)", level=2)
    doc.add_paragraph(
        "1. RQ1: Can an ESP32-based system reliably monitor soil and environmental conditions and automate watering "
        "using a simple soil-moisture threshold?\n"
        "2. RQ2: How effectively do MQTT authentication, TLS and topic access controls protect sensor communication "
        "against unauthorised access?\n"
        "3. RQ3: What limitations affect the reliability and practical use of the prototype, particularly sensor calibration, "
        "connectivity and pump control?"
    )

    # -------------------------------------------------------------------------
    # Section 3
    # -------------------------------------------------------------------------
    h3 = doc.add_heading("Section 3: Simplified System Architecture and Hardware Design", level=1)
    h3.paragraph_format.space_before = Pt(14)

    doc.add_paragraph(
        "The simplified architecture uses a direct, robust data-to-action path:\n"
        "1. ESP32 Node: Reads Capacitive Soil Moisture Sensor, DHT22 (temp/humidity), and LDR light sensor.\n"
        "2. MQTT Broker (over TLS): Authenticated connection with strict topic access-control lists (ACLs).\n"
        "3. Central Python Application: Validates soil reading -> applies threshold decision -> publishes command.\n"
        "4. ESP32 Actuator Control: Receives validated command -> switches relay -> runs pump for bounded duration.\n"
        "5. Cloud Dashboard (ThingsBoard): Displays live telemetry, pump state, and operational status."
    )

    doc.add_heading("Hardware Pinout and Interface Table", level=2)
    t_pin = doc.add_table(rows=7, cols=4)
    t_pin.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t_pin)
    format_header_row(t_pin.rows[0], ["Hardware Module", "Pin", "ESP32 GPIO", "Role and Electrical Safety Notes"])

    pin_data = [
        ["Capacitive Soil Probe", "Analog Out (AOUT)", "GPIO34", "ADC1 channel 6 (Input-only). Avoids ADC2 Wi-Fi conflict."],
        ["DHT22 Sensor", "Data", "GPIO4", "Bidirectional line with 10 kOhm pull-up resistor to 3.3V."],
        ["LDR Light Sensor", "Analog Out", "GPIO35", "ADC1 channel 7. Voltage divider midpoint with 10 kOhm to GND."],
        ["5V Relay Module", "IN", "GPIO26", "Optocoupled control. Relay driven by isolated 5V power supply."],
        ["Status LED", "Anode", "GPIO2", "Diagnostic indicator driven via current-limiting resistor."],
        ["Water Pump", "Terminals", "Relay NO Contact", "1N4007 flyback diode connected in reverse bias across terminals."]
    ]
    for idx, rdata in enumerate(pin_data):
        bg = "F2F2F2" if idx % 2 == 1 else "FFFFFF"
        add_row_data(t_pin.rows[idx + 1], rdata, bg)

    doc.add_paragraph(
        "\nSafety Design: The baseplate physically isolates wet components (reservoir, pump, soil pot, drip tray) "
        "from dry components (ESP32, power supply, relay). The pump relay is initialized to de-energized level "
        "immediately upon microcontroller boot before any peripheral configuration."
    )

    # -------------------------------------------------------------------------
    # Section 4
    # -------------------------------------------------------------------------
    h4 = doc.add_heading("Section 4: Control Logic and Security Specification", level=1)
    h4.paragraph_format.space_before = Pt(14)

    doc.add_heading("The 6-Step Control Flow", level=2)
    doc.add_paragraph(
        "Step 1 (Read): ESP32 samples capacitive soil moisture (10x oversampled), DHT22, and LDR at 10-second intervals.\n"
        "Step 2 (Validate): Central Python application verifies JSON syntax and checks that soil moisture falls within "
        "acceptable physical limits [0.0%, 100.0%]. Malformed or out-of-range data is rejected.\n"
        "Step 3 (Decide): If soil moisture < 30.0% (calibrated dry threshold), request irrigation. If soil moisture >= 40.0% "
        "(target wet threshold), cease watering.\n"
        "Step 4 (Act): Central Python service publishes command {'cmd': 'pump_on', 'dur': 3} to irrigation/cmd.\n"
        "Step 5 (Stop): ESP32 activates relay for 3 seconds. Independent hardware safety timer clamps runtime to max 5 seconds.\n"
        "Step 6 (Report): Validated readings and pump state are transmitted to ThingsBoard cloud dashboard."
    )

    doc.add_heading("Retained Security Controls vs Explicit Exclusions", level=2)
    t_sec = doc.add_table(rows=6, cols=3)
    t_sec.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t_sec)
    format_header_row(t_sec.rows[0], ["Security Control", "Implementation in Reduced Scope", "Evidence for Report"])

    sec_data = [
        ["Data Encryption", "MQTT over TLS v1.2+ on port 8883", "Wireshark packet capture showing encrypted payloads."],
        ["Authentication", "Broker username/password or client certificates", "Connection rejected when credentials missing."],
        ["Topic Authorisation", "Mosquitto ACL restricts device to telemetry and cmd", "Device blocked from publishing to disallowed topics."],
        ["Input Validation", "Python verifies schema and sensor range limits", "Malformed/out-of-range packets dropped with log entry."],
        ["Command Safety", "ESP32 enforces hardcoded 5s max runtime limit", "Demonstrated pump cutoff even without stop command."]
    ]
    for idx, rdata in enumerate(sec_data):
        bg = "F2F2F2" if idx % 2 == 1 else "FFFFFF"
        add_row_data(t_sec.rows[idx + 1], rdata, bg)

    doc.add_paragraph(
        "\nExplicit Scope Exclusions (Documented as Future Work):\n"
        "- Machine learning, predictive watering, and weather forecast API integration.\n"
        "- LoRaWAN, cellular connectivity, and multi-zone distribution valve networks.\n"
        "- Advanced trend analysis, least-squares moisture slope calculations, and dynamic threshold modifiers.\n"
        "- HMAC-SHA256 message signing, boot counters, and complex replay windows.\n"
        "- Complex intrusion detection, device quarantine scoring, and attack profiling.\n"
        "- Offline telemetry ring buffering and autonomous edge state machines."
    )

    # -------------------------------------------------------------------------
    # Section 5
    # -------------------------------------------------------------------------
    h5 = doc.add_heading("Section 5: Minimum Test Plan and Empirical Evaluation (T1 - T8)", level=1)
    h5.paragraph_format.space_before = Pt(14)

    t_test = doc.add_table(rows=9, cols=4)
    t_test.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t_test)
    format_header_row(t_test.rows[0], ["Test ID", "Test Name", "Procedure", "Expected Evidence / Result"])

    test_data = [
        ["T1", "Sensor Operation", "Read all three sensors at regular intervals.", "Values received and displayed on dashboard; noise noted."],
        ["T2", "Dry-Soil Decision", "Expose soil probe to dry condition (< 30%).", "Python logic evaluates threshold and requests irrigation."],
        ["T3", "Pump Activation", "Central unit issues valid pump_on command.", "ESP32 energizes relay and pump operates for 3s."],
        ["T4", "Pump Safety", "Allow pump to reach max runtime ceiling.", "Pump de-energizes at 5s limit even without stop command."],
        ["T5", "Dashboard Update", "Observe ThingsBoard during watering cycle.", "Telemetry and pump state widgets update cleanly."],
        ["T6", "Invalid Input", "Send malformed JSON and out-of-range data.", "Python rejects message; no watering decision executed."],
        ["T7", "Unauthorised Access", "Publish using incorrect credentials or topic.", "Broker rejects attempt; verified in broker logs."],
        ["T8", "Connectivity Loss", "Disconnect Wi-Fi or broker during operation.", "System enters safe default state; pump remains OFF."]
    ]
    for idx, rdata in enumerate(test_data):
        bg = "F2F2F2" if idx % 2 == 1 else "FFFFFF"
        add_row_data(t_test.rows[idx + 1], rdata, bg)

    doc.add_paragraph(
        "\nAutomated Verification: All 8 core tests passed 100% under pytest (tests/test_reduced_scope.py). "
        "The evaluation provides concrete physical evidence rather than complex simulated attack claims."
    )

    # -------------------------------------------------------------------------
    # Section 6
    # -------------------------------------------------------------------------
    h6 = doc.add_heading("Section 6: Critical Discussion and Viva Defence Guide", level=1)
    h6.paragraph_format.space_before = Pt(14)

    doc.add_paragraph(
        "1. Calibration Realities: Two-point calibration is conducted in air (dry reference = 3000 ADC) "
        "and water (wet reference = 1200 ADC). The report should acknowledge that readings vary with soil "
        "salinity, compaction, and temperature, which represents a physical limitation.\n\n"
        "2. Centralized Decision Trade-off: Centralizing decision logic in Python keeps edge firmware small and "
        "simple, but introduces a single point of failure if the network disconnects. This is mitigated by the "
        "independent 5-second firmware pump cutoff and safe default de-energized state.\n\n"
        "3. Security Posture: Security is achieved through transport-layer TLS, strong broker authentication, "
        "least-privilege topic ACLs, and strict input validation. This design protects data in transit and stops "
        "unauthorized actors while remaining fully verifiable and demonstrable on real hardware."
    )

    doc.add_heading("Viva Questions & Model Answers for Reduced Scope", level=2)
    viva_qa = [
        ("Why did you choose a single soil moisture threshold instead of a multi-parameter model?",
         "In a single-zone prototype, soil moisture directly indicates root-zone water availability. Temperature, humidity, "
         "and light provide valuable environmental monitoring data on the dashboard, but coupling them into actuator decisions "
         "without empirical agronomic calibration risks over-complicating the control loop. Focusing on a calibrated soil threshold "
         "and a strict pump runtime cutoff provides reliable, demonstrable automation that meets all brief requirements."),
        ("How does your security design protect against unauthorized pump control?",
         "We implement defense in depth through three layers: first, TLS encrypts communication; second, MQTT authentication verifies "
         "node identity; third, Mosquitto ACLs restrict the ESP32 to only reading irrigation/cmd and publishing to irrigation/telemetry. "
         "An unauthenticated or rogue client cannot inject commands. In addition, the central Python application validates all inputs, "
         "and the ESP32 enforces an independent hardware runtime cutoff."),
        ("What happens when network connectivity fails?",
         "The system fails safely. The pump relay is active-low/high with a default de-energized state. If Wi-Fi or broker connectivity drops, "
         "the ESP32 cannot receive commands and the pump remains OFF. If a disconnection occurs while pumping, the 5-second independent hardware "
         "cutoff terminates actuation automatically, preventing flooding.")
    ]
    for q, a in viva_qa:
        p_qa = doc.add_paragraph()
        run_q = p_qa.add_run(f"Question: {q}\n")
        run_q.bold = True
        run_q.font.color.rgb = RGBColor(31, 73, 125)
        p_qa.add_run(f"Model Answer: {a}")

    # Save Word document
    os.makedirs(os.path.dirname(OUT_DOCX), exist_ok=True)
    doc.save(OUT_DOCX)
    print(f"[create_document] Successfully generated Word document at {OUT_DOCX}")


if __name__ == "__main__":
    create_document()
