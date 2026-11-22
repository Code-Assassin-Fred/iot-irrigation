# ThingsBoard Cloud Dashboard Setup

This guide details configuring ThingsBoard for data visualisation and security alerts.

## 1. Device Creation in ThingsBoard

1. Log in to ThingsBoard (e.g. https://thingsboard.cloud or local Community Edition).
2. Navigate to **Device Groups** -> **All**.
3. Click **Add Device** -> **Create new device**.
4. Name: `dev-001` (match device ID).
5. Open device details -> **Manage credentials**.
6. Set credential type to **Access Token**.
7. Copy the Access Token and save it to `config/secrets/dev-001.tbtoken`.

## 2. Telemetry Keys Published

The central unit publishes validated engineering telemetry on `v1/devices/me/telemetry`:

- `soil_pct`: Current soil moisture percentage (0.0 - 100.0)
- `temp_c`: Ambient temperature in degrees Celsius
- `hum_pct`: Relative humidity percentage
- `lux`: Light level in lux
- `lvl_mm`: Reservoir water level distance in mm
- `pump_on`: Actuator status (1 = running, 0 = stopped)
- `last_decision`: Latest decision outcome ('pump_on' or 'no_action')
- `alert_count`: Total active security alerts
- `last_alert`: Classification of the most recent alert (e.g., REPLAY, TAMPERED_MESSAGE)

## 3. Recommended Dashboard Widgets

1. **Soil Moisture Gauge**: Solid blue fill, min 0, max 100, threshold markers at 30% and 40%.
2. **Environmental Timeseries**: Multi-line chart showing soil moisture, temperature, and humidity over 24 hours.
3. **Pump Status Card**: Solid green badge when active, solid dark gray when idle.
4. **Alarms Table**: Shows active security alerts, timestamp, and severity.
5. **Reservoir Distance Gauge**: Tank fill level indicator with low-water threshold warning.

## 4. Alarm Rules

Create an alarm rule in ThingsBoard Device Profile:
- Alarm type: `SECURITY_ALERT`
- Condition: `alert_count > 0` or `last_alert != ''`
- Severity: CRITICAL for REPLAY, TAMPERED_MESSAGE, UNAUTHORISED_COMMAND; WARNING for ABNORMAL_VALUE.
- Clear condition: `alert_count == 0`
