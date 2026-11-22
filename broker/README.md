# MQTT Broker Setup Guide

This directory manages the Mosquitto MQTT broker configuration, TLS mutual authentication, and Access Control Lists (ACL).

## 1. Generating TLS Certificates

The system uses a private Certificate Authority (CA) with mutual TLS authentication (mTLS). Both the broker and every client (central unit and sensor nodes) present certificates.

To generate the CA, broker certificate, and standard client certificates:

```bash
bash broker/gen_certs.sh
```

To add a new device:

```bash
bash broker/gen_certs.sh add dev-003
```

Generated certificates are stored in `broker/certs/` (gitignored).

## 2. Broker Profiles

### Strict Mode (Production / Lab Demo)
- Configuration: `broker/mosquitto.conf`
- Port: 8883
- TLS 1.2+ required
- Client certificate required
- Username derived directly from certificate Common Name (CN)
- Strict ACL enforced: devices cannot cross-publish or command

Command to run:
```bash
mosquitto -c broker/mosquitto.conf
```

### Test Mode (Defence-in-Depth Verification)
- Configuration: `broker/mosquitto-test.conf`
- Port: 8884
- TLS enabled but ACL disabled
- Used solely for proving that application-layer checks reject unauthorised messages even if the broker ACL is bypassed

### Development Mode (Plaintext, Phase 1 only)
- Configuration: `broker/mosquitto-dev.conf`
- Port: 1883
- Anonymous allowed, no encryption

## 3. Adding a New Device Checklist

1. Generate client certificate: `bash broker/gen_certs.sh add <dev-id>`
2. Generate 32-byte HMAC telemetry key: `config/secrets/<dev-id>.key`
3. Generate 32-byte HMAC command key: `config/secrets/<dev-id>.cmdkey`
4. Register device ID in `config/devices.json` with `"enabled": true`
5. Copy `ca.crt`, `<dev-id>.crt`, and `<dev-id>.key` to device firmware / simulator
