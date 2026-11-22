# Secure IoT Smart Irrigation System

An IoT irrigation system with built-in **security and reliability**: sensor monitoring, secure MQTT communication, intrusion detection, intelligent multi-parameter irrigation decisions, and cloud dashboard visualisation.

## Module

CN7024 Internet of Things

## Quick Start (from a clean clone)

### Prerequisites

- Python 3.10 or newer
- Mosquitto broker (`mosquitto`, `mosquitto-clients`)
- OpenSSL (for certificate generation)
- Git

### 1. Set up the Python environment

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

pip install -r central/requirements.txt
```

### 2. Create secrets

```bash
# Generate HMAC keys for dev-001
mkdir -p config/secrets
# Windows (PowerShell):
python -c "import os; print(os.urandom(32).hex())" > config/secrets/dev-001.key
python -c "import os; print(os.urandom(32).hex())" > config/secrets/dev-001.cmdkey
```

### 3. Generate firmware config header

```bash
python tools/gen_config.py
```

### 4. Generate TLS certificates

```bash
# Linux/WSL:
bash broker/gen_certs.sh
bash broker/gen_certs.sh add dev-001
bash broker/gen_certs.sh add central
```

### 5. Start the broker

```bash
mosquitto -c broker/mosquitto.conf
```

### 6. Start the central unit

```bash
python -m central.main
```

### 7. Start the simulated device

```bash
python -m tools.sim_device --dev dev-001 --seed 1 --scenario normal --minutes 30
```

### 8. Run tests

```bash
pytest -q
```

## Repository Structure

```
iot-irrigation/
  config/          Configuration files (config.json, devices.json, secrets/)
  central/         Central unit (Python): pipeline, security, IDS, decisions
  broker/          Mosquitto broker config, TLS certs, ACL
  firmware/        PlatformIO project for ESP32/ESP8266
  tools/           Simulator, attack scripts, metrics
  tests/           pytest test suite
  dashboard/       ThingsBoard dashboard setup and exports
  docs/            Guides, decision log, test results
```

## Architecture

Six-layer architecture:
1. **Sensor layer** -- soil moisture, temperature, humidity, light, reservoir level
2. **Edge processing** -- microcontroller reads, validates, prepares data
3. **Secure communication** -- MQTT over TLS with client certificates
4. **Security monitoring** -- identity, integrity, freshness, anomaly detection
5. **Decision-making** -- multi-parameter irrigation engine with hysteresis
6. **Cloud monitoring** -- ThingsBoard dashboard with alerts

## Security Features

- TLS 1.2+ with mutual authentication (client certificates)
- Per-message HMAC-SHA256 integrity
- Replay protection (timestamp freshness + boot/sequence counters)
- 6-class intrusion detection system
- Signed pump commands with separate command keys
- Device lockout on repeated violations

## License

Academic project -- University of East London.
