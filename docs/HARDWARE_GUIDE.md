# Hardware Integration Guide: Secure IoT Smart Irrigation System

**Module:** CN7024 Internet of Things
**Location in repo:** `docs/HARDWARE_GUIDE.md`
**Start here only after** the software in `SOFTWARE_SPEC.md` passes its simulator tests (Section 10 there).

The aim is to connect the real sensors, relay and pump to the software you built, prove each connection one at a time, calibrate, run the real tests and collect evidence. Work through the stages in order. Each stage proves exactly one thing, so when something breaks you know where to look.

---

## 1. Safety first

- The whole build is **low voltage**. Do not connect anything to mains power.
- Keep the **reservoir and drip tray at one end of the base plate** and all electronics at the other. Water must never be able to run towards the electronics.
- Put the pump's cable in a small **drip loop** (hang it lower than where it enters the box) so water cannot track along it.
- Never run the pump **dry**. A submersible pump must be in water before it is powered. Keep first runs to 2-3 seconds.
- Keep the laptop, power adapters and USB cables off the wet end.
- Know the **emergency stop**: unplug the pump supply. Test that you can reach it quickly.
- Do not power the pump from the microcontroller's 3.3 V pin or directly from a GPIO pin. The current is too high and it can damage the board.
- Disconnect power before changing wiring.
- Keep a cloth and a tray nearby. Mop spills immediately.

---

## 2. Parts checklist

### 2.1 From the university kit (per the supplied sensor list)

| Item | Use |
|---|---|
| DHT22 | Temperature and humidity |
| HC-SR04 ultrasonic | Reservoir water level (dry-run protection) |
| HC-SR501 or Grove PIR | Optional tamper/presence sensor |
| Passive buzzer | Optional local alarm (see 2.4 for a caution) |
| Resistors, LEDs, diodes, transistors/ICs | Pull-ups, dividers, flyback diode, fallback load |
| Freenove ESP8266 boards | Usable if no ESP32 (see Section 3) |

Not recommended for this project: MQ-135, air quality click board, DHT11, extra PIRs.

### 2.2 To obtain (not in the kit list)

| Item | Notes |
|---|---|
| ESP32 development board | Strongly recommended. See Section 3 |
| Soil-moisture sensor, capacitive | Item 3 in the kit photo is labelled DHT11 but has water-drop icons. **Inspect it physically.** If it is not a soil-moisture sensor, buy one. Capacitive types last longer than resistive ones |
| Light sensor | BH1750 (I2C) preferred; an LDR with a 10 kΩ resistor works if there is a spare ADC pin and an LDR is in the component box |
| Relay module (single channel) **or** logic-level N-MOSFET | See 5.4 |
| Mini submersible DC pump, 3-6 V | Typically 100-300 mA |
| Pump power supply | A separate 5-6 V source, for example 4×AA pack or a 5 V adapter, rated above the pump's current |
| Reservoir, silicone tubing, drip tray, soil container | Bench-scale watering |
| Flat base plate | Wood or acrylic, big enough for both zones |
| Breadboard or perfboard, jumper wires, terminal blocks, standoffs, cable ties, labels | Neat, labelled build is assessed |
| Measuring cylinder, ruler, multimeter | Calibration and checking |

### 2.3 Wiring and supply notes

- **Do not mix voltage levels.** The ESP32 and ESP8266 GPIOs are **3.3 V only**.
- USB power from the laptop is fine for the board and sensors. The pump gets its **own** supply.

### 2.4 Caution on the passive buzzer

A passive buzzer needs a switching signal (a tone) from a GPIO pin. Putting plain DC through a relay contact will not make it sound. For the **fallback load**, use an **LED with a series resistor** on the relay contacts, or an active buzzer if you have one.

---

## 3. Board choice

| | ESP32 (recommended) | ESP8266 |
|---|---|---|
| Analog inputs | Several | One only |
| Memory for TLS | Comfortable | Tight |
| Usable GPIOs | Plenty | Few |
| Effect on this build | Everything in this guide fits | Drop PIR and buzzer; use BH1750 (I2C) for light and the single ADC for soil moisture |

Confirm the board before wiring. The tables below give ESP32 pins first, then notes for the ESP8266.

---

## 4. Wiring: pin-by-pin

Use these pins unless you have a reason to change. **Whatever you choose, put the final map in `config/pins.*`** so firmware and this guide agree. Update the table below to match.

### 4.1 ESP32 pin map

| Function | Sensor/device pin | ESP32 pin | Notes |
|---|---|---|---|
| Soil moisture (analog) | AOUT | GPIO34 | ADC1 pin, input-only. ADC2 pins conflict with Wi-Fi, so avoid them |
| Soil moisture power | VCC | 3.3 V | |
| DHT22 data | DATA | GPIO4 | Needs a 10 kΩ pull-up from DATA to 3.3 V (many modules already have one) |
| DHT22 power | VCC / GND | 3.3 V / GND | |
| Light BH1750 | SDA | GPIO21 | I2C |
| Light BH1750 | SCL | GPIO22 | I2C |
| Light BH1750 | VCC / GND | 3.3 V / GND | Address is 0x23 normally (0x5C if ADDR is high) |
| Light LDR (alternative) | Divider midpoint | GPIO35 | LDR from 3.3 V to node, 10 kΩ from node to GND |
| Ultrasonic TRIG | TRIG | GPIO5 | |
| Ultrasonic ECHO | ECHO | GPIO18 **via divider** | Echo is 5 V. Divide it down (see 4.3) |
| Ultrasonic power | VCC / GND | 5 V (VIN) / GND | |
| PIR (optional) | OUT | GPIO27 | HC-SR501 output is about 3.3 V; supply it with 5 V |
| PIR power | VCC / GND | 5 V (VIN) / GND | Warm-up takes about a minute |
| Relay control | IN | GPIO26 | See 4.4 on active-low behaviour |
| Relay power | VCC / GND | 5 V (VIN) / GND | |
| Buzzer (optional) | + / − | GPIO25 / GND | Passive buzzer, driven with a tone |
| Status LED | Anode via 220 Ω | GPIO2 | Optional (many boards have an on-board LED here) |

### 4.2 ESP8266 notes

- One analog input (A0): use it for soil moisture.
- I2C (BH1750): SDA on D2 (GPIO4), SCL on D1 (GPIO5).
- DHT22: D5 (GPIO14).
- HC-SR04: TRIG D6 (GPIO12), ECHO D7 (GPIO13) through the divider.
- Relay: choose a pin that is **not** a boot-strap pin (avoid D3, D4, D8) and whose level during boot does not switch the relay on. Verify the pin's behaviour with a multimeter **with the pump disconnected**.
- PIR and buzzer: likely drop them for lack of safe pins.

### 4.3 Echo voltage divider (HC-SR04 on 3.3 V logic)

Wire: ECHO → 1 kΩ → junction → GPIO. Junction → 2 kΩ → GND. This gives about 3.3 V at the GPIO. Alternatively use an HC-SR04P, which works at 3.3 V.

### 4.4 Pump circuit

You have two safe options. Choose one.

**Option A: relay module (simplest)**

```
Pump supply (+) ──► Relay COM
                    Relay NO ──► Pump (+)
Pump (−) ─────────────────────► Pump supply (−)

Flyback diode across the pump terminals (cathode to the + side)

ESP32 GPIO26 ──► Relay IN
5 V (VIN) ─────► Relay VCC
GND ───────────► Relay GND
```

- The pump supply is separate from the ESP32 supply.
- Use the **NO** (normally open) contact, so the pump is off when the relay is unpowered.
- Many relay boards are **active-low** (the relay switches on when IN is pulled LOW). Check with your module: this affects the "off at boot" requirement in the firmware spec.
- A diode across the pump is still good practice, because the pump is a motor and creates voltage spikes.

**Option B: logic-level N-MOSFET (low-side switch)**

```
Pump supply (+) ──► Pump (+)
Pump (−) ─────────► MOSFET Drain
MOSFET Source ────► Common GND
Pump supply (−) ──► Common GND ◄── ESP32 GND

ESP32 GPIO26 ──► 100-220 Ω ──► MOSFET Gate
Gate ──► 10 kΩ ──► Source (pull-down so the pump stays off at boot)
Flyback diode across the pump terminals (cathode to the + side)
```

- A **common ground** between the pump supply and the ESP32 is **mandatory** in this option.
- The **flyback diode is mandatory**.
- Use a MOSFET that is fully on at 3.3 V gate drive (a true logic-level part). Many cheap "IRF520 modules" are not.

**Fallback load (if the pump set-up cannot be used):** put an LED with a 220 Ω resistor in place of the pump on the same relay channel, and show the pump state on the dashboard. The control logic and tests do not change.

---

## 5. Base plate layout and labelling

**Layout**

```
┌──────────────────────────────────────────────┐
│  DRY ZONE (electronics)   │   WET ZONE        │
│                           │  ┌───────────┐    │
│  ESP32 + breadboard/      │  │ Reservoir │    │
│  perfboard                │  │ + HC-SR04 │    │
│  Relay/MOSFET             │  │ above it  │    │
│  Pump supply              │  └─────┬─────┘    │
│  Terminal blocks          │     tubing        │
│                           │  ┌─────▼─────┐    │
│  PIR (optional)           │  │ Soil pot  │    │
│  DHT22, BH1750 (edge)     │  │ in drip   │    │
│                           │  │ tray      │    │
└──────────────────────────────────────────────┘
```

**Rules**

- Screw or cable-tie everything down. Nothing should move when you lift or knock the plate.
- Put the drip tray on the wet end with a raised edge, and keep it **lower or level** so spills cannot run to the dry zone.
- Mount the HC-SR04 above the reservoir pointing straight down at the water surface, away from tubing and walls, and **at least 3-5 cm above the highest water level** (the sensor cannot measure very short distances).
- Place the soil sensor in the soil pot at a consistent depth, away from the tube outlet.
- Keep the DHT22 and light sensor in open air, out of the water splash zone and not directly on top of the pump.
- Use perfboard or terminal blocks for the final version; breadboards are fine for bring-up only.
- **Label** every connection at both ends (for example `SOIL-AOUT → GPIO34`), label the pump supply, and add a tag on the emergency-stop connector.
- Use colour consistently: red for power, black for ground, one colour per signal type.
- Route cables away from the wet end. Add strain relief to the pump lead.

---

## 6. Staged bring-up

**Rule:** do not move to the next stage until the current one passes. If a stage fails, save the serial monitor output and troubleshoot only that stage. Use the stage tests as small separate firmware sketches (your own), placed in `firmware/bringup/`.

Always start every stage with the **pump disconnected** unless the stage says otherwise.

| Stage | Proves | How to check | Pass looks like |
|---|---|---|---|
| 0 | Wiring is safe | Power off. Multimeter in continuity mode: 3.3 V to GND, 5 V to GND, pump supply + to −. Check each wire against the pin map | No shorts. Each connection matches the table |
| 1 | Board works | Flash a minimal sketch that prints to the serial monitor and blinks the LED | Text appears at the baud rate you chose; LED blinks |
| 2 | DHT22 | Print temperature and humidity every few seconds | Values plausible for the room (temperature roughly 15-35 °C, humidity 20-90 %). Breathing gently on it raises humidity |
| 3 | Soil sensor | Print raw ADC values in air, then in a glass of water | Clearly different readings (for capacitive sensors, usually higher in air and lower in water). Values change smoothly, not randomly |
| 4 | Light sensor | Print lux/raw values; cover and uncover | Reading falls when covered, rises under light |
| 5 | Ultrasonic | Print distance; compare with a ruler at three distances | Within roughly 1-2 cm of the ruler; stable when nothing moves |
| 6 | PIR (optional) | Print the output; wait out the warm-up; wave a hand | Output goes active when you move, returns to idle afterwards |
| 7 | Relay, no pump | Toggle the relay; connect the **LED fallback load** to the NO contact | Relay clicks; LED turns on/off. **Reset the board while the relay is on: it must come up OFF** |
| 8 | Pump, short pulses | Put the pump in water, tubing into the tray. Pulse for 2-3 s | Water flows; pump stops on time; no heating or smell; no water near electronics |
| 9 | Wi-Fi and time | Connect to Wi-Fi; obtain time | Connected; time is correct |
| 10 | Broker over TLS | Connect to the broker with the right certificate, then with a wrong one | Right one connects; wrong one is refused |
| 11 | Firmware to central unit | Send real readings through the whole path | Data in the central-unit log and on the dashboard |
| 12 | Full system | Run your Section 10 test plan on the real device | Results recorded (Section 8 below) |

### 6.1 Troubleshooting quick table

| Symptom | Likely causes |
|---|---|
| Board not detected | Charge-only USB cable; missing driver; wrong port; hold BOOT during flashing |
| Soil readings jump around | Floating/loose wire; sensor on a noisy 3.3 V rail; no averaging; ADC2 pin used with Wi-Fi |
| DHT22 returns errors | Missing pull-up; wrong pin; read too often (needs about 2 s between reads) |
| Ultrasonic reads zero or max | Echo divider wrong; 5 V missing; target too close; angled surface |
| Relay clicks the wrong way | Active-low module; invert your logic |
| Relay on at boot | Boot-state of the pin, or active-low and un-pulled; fix before connecting any pump |
| Pump does not run | Supply too weak or flat; relay on the wrong contact (NC instead of NO); MOSFET not fully on at 3.3 V |
| Pump runs but no water | Air in the pump; tube kinked; pump not submerged |
| Board resets when the pump starts | Pump drawing from the same supply as the board; add the separate supply and a capacitor |
| TLS handshake fails | Device clock wrong; certificate hostname/IP mismatch; wrong CA on the device; not enough memory |
| MQTT connects then drops | Duplicate client ID; broker ACL denying; Wi-Fi power saving; keep-alive too short |
| Detections firing on real data | Thresholds from simulation; recalibrate using real baseline logs |

---

## 7. Calibration

Record every number below in `docs/test-results/calibration.md` and copy the values into `config/`. The report and your thresholds depend on these.

### 7.1 Soil moisture

1. Take three readings (average each) with the sensor in **open air** (dry reference).
2. Take readings with the sensor in **fully saturated soil** (wet reference).
3. Take readings at **intermediate moistures**, for example by weighing a soil sample, adding measured water, and recording the reading each time.
4. Record the relationship and the usable range. Note that the readings change with soil type and temperature, which is a limitation to report.

### 7.2 Pump flow rate

1. Place the outlet over a measuring cylinder.
2. Run the pump for a fixed time (for example 5 s), several times.
3. Record the volume each time and compute the average and spread.
4. Convert to millilitres per second. Use this to set pulse lengths so that **one pulse delivers an amount the soil container can absorb**.

### 7.3 Reservoir level

1. Record the ultrasonic distance with the reservoir **full** and **nearly empty**.
2. Set the low-water cutoff with a safety margin above the pump's intake.

### 7.4 Temperature, humidity, light

Compare the DHT22 against a reference thermometer if you have one and note the offset. Record the light readings for dark, indoor and bright-lamp conditions.

---

## 8. Real-hardware tests and evidence

Run these with the real device, using your attack scripts and the plan in `SOFTWARE_SPEC.md` Section 10.

| Test group | Hardware-specific steps |
|---|---|
| Functional | Pump delivers water into the soil container; measure the delivered volume per activation several times; confirm the pump stops on time |
| Security | Run each attack script against the real device; capture a packet trace showing encrypted traffic; try an unauthorised pump command and confirm no water flows |
| Reliability | Unplug the router/Wi-Fi mid-cycle; stop the broker/cloud; unplug a sensor; reset the board during a pump run; restore the network and confirm buffered events and the safe policy |
| Comparison | Run identical scenarios under baseline vs multi-parameter logic and measure the water dispensed |
| Safety | Confirm max-run-time and low-water cutoff stop the pump even when commanded to run |

### 8.1 Evidence checklist

Collect this **as you go**. It cannot be recreated later.

| Evidence | Needed for |
|---|---|
| Photo: bare base plate with parts laid out | Implementation |
| Photos: wiring stages with labelled connections | Implementation |
| Photo: finished plate, front, top and wet-zone close-up | Implementation / demo |
| Circuit diagram matching the real wiring | Design |
| Serial output for each bring-up stage | Test |
| Calibration tables and graphs | Design / Test |
| Pump delivery volume table | Test |
| Dashboard screenshots: normal operation, alert, offline device | Test |
| Packet capture showing encrypted traffic | Test |
| Log excerpts of rejected attacks | Test |
| Short video: full demo run (also your backup) | Presentation |

---

## 9. Demo rehearsal (about 20 minutes)

Run the demo several times before the showcase. Suggested flow, matching the project outline:

1. Normal monitoring on the dashboard.
2. Trigger an irrigation decision: the pump runs and the soil container is watered.
3. Replay an old message: it is rejected and an alert shows.
4. Attempt an unauthorised pump command: it is rejected.
5. Disconnect the internet: the system keeps operating locally.
6. Reconnect and show events syncing.

**Prepare:** a recorded backup video, the LED fallback load ready to swap in, a spare charged pump supply, towels, spare cables, a pre-filled reservoir, the broker/central unit already running, and a local fallback if the venue Wi-Fi is bad.

**Everyone presents.** Each member should be able to explain any part of the build and the code, and to answer questions from other groups.

---

## 10. Final pre-showcase checklist

- [ ] Plate is rigid, neat and every connection is labelled.
- [ ] Pump supply is separate, and the emergency stop is within reach.
- [ ] Pump is off after power-up and after reset.
- [ ] Max pump run time and low-water cutoff verified.
- [ ] Calibration values committed to `config/`.
- [ ] Firmware flashed from the tagged release.
- [ ] No secrets in the repo; certificates and credentials installed on the device.
- [ ] Broker, central unit and dashboard start from the README steps.
- [ ] All Section 8 evidence collected.
- [ ] Backup video and fallback load ready.
- [ ] Team has rehearsed the full demo at least twice.
