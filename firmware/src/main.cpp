/**
 * ESP32 Smart Irrigation Node - Reduced Scope Prototype
 *
 * Sensors:
 * - Capacitive Soil Moisture Sensor (Analog ADC1, GPIO34)
 * - DHT22 Temperature & Humidity Sensor (Digital, GPIO4)
 * - LDR Light Sensor (Analog ADC1, GPIO35)
 *
 * Actuator:
 * - 5V Relay controlling low-voltage DC water pump (GPIO26)
 *
 * Safety & Protocol:
 * - Relay forced OFF immediately on power-up / reset.
 * - Maximum pump runtime strictly enforced in firmware (independent safety limit).
 * - Connects to MQTT broker over TLS with credentials.
 * - Publishes telemetry to irrigation/telemetry.
 * - Subscribes to irrigation/cmd.
 */

#include <Arduino.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <PubSubClient.h>
#include <DHT.h>
#include <ArduinoJson.h>

#include "config_generated.h"
#if __has_include("secrets.h")
  #include "secrets.h"
#else
  #include "secrets.h.example"
#endif

// --- Hardware Objects ---
DHT dht(PIN_DHT, DHT22);
WiFiClientSecure netClient;
PubSubClient mqttClient(netClient);

// --- Pump Safety & State ---
bool pumpActive = false;
uint32_t pumpStopMillis = 0;
uint32_t lastReportMillis = 0;
uint32_t lastMqttReconnectMillis = 0;

void setRelay(bool on) {
    if (on) {
        digitalWrite(PIN_RELAY, RELAY_ON_LEVEL);
        digitalWrite(PIN_LED, HIGH);
        pumpActive = true;
    } else {
        digitalWrite(PIN_RELAY, RELAY_OFF_LEVEL);
        digitalWrite(PIN_LED, LOW);
        pumpActive = false;
    }
}

void stopPump() {
    setRelay(false);
    Serial.println("[SAFETY] Pump switched OFF");
}

void startPump(uint32_t durationS) {
    // Enforce independent maximum runtime safety ceiling
    if (durationS > PUMP_MAX_RUNTIME_S) {
        durationS = PUMP_MAX_RUNTIME_S;
    }
    if (durationS == 0) durationS = 1;

    setRelay(true);
    pumpStopMillis = millis() + (durationS * 1000UL);
    Serial.printf("[PUMP] Activated for bounded duration: %u seconds\n", durationS);
}

void onMqttCommand(char* topic, byte* payload, unsigned int length) {
    Serial.printf("[MQTT RX] Topic: %s\n", topic);
    StaticJsonDocument<256> doc;
    DeserializationError error = deserializeJson(doc, payload, length);
    if (error) {
        Serial.println("[MQTT] Failed to parse command JSON");
        return;
    }

    const char* cmd = doc["cmd"] | "";
    uint32_t dur = doc["dur"] | PUMP_PULSE_DURATION_S;

    if (strcmp(cmd, "pump_on") == 0) {
        startPump(dur);
    } else if (strcmp(cmd, "pump_off") == 0) {
        stopPump();
    }
}

void connectNetwork() {
    if (WiFi.status() != WL_CONNECTED) {
        Serial.print("[NET] Connecting to Wi-Fi...");
        WiFi.begin(WIFI_SSID, WIFI_PASS);
        uint32_t start = millis();
        while (WiFi.status() != WL_CONNECTED && millis() - start < 10000) {
            delay(500);
            Serial.print(".");
        }
        if (WiFi.status() == WL_CONNECTED) {
            Serial.println(" Connected!");
        } else {
            Serial.println(" Failed (Offline safe state)");
        }
    }
}

void setup() {
    // 1. Safety first: force relay OFF immediately before any other initialization
    pinMode(PIN_RELAY, OUTPUT);
    pinMode(PIN_LED, OUTPUT);
    stopPump();

    pinMode(PIN_SOIL, INPUT);
    pinMode(PIN_LDR, INPUT);

    Serial.begin(115200);
    delay(500);
    Serial.println("\n--- ESP32 Smart Irrigation Node (Reduced Scope) ---");

    dht.begin();

    #if __has_include("secrets.h")
    netClient.setCACert(CA_CRT);
    #else
    netClient.setInsecure(); // Test fallback
    #endif

    mqttClient.setServer(MQTT_BROKER_HOST, MQTT_BROKER_PORT);
    mqttClient.setCallback(onMqttCommand);

    connectNetwork();
}

void loop() {
    uint32_t now = millis();

    // 1. Independent hardware runtime safety check
    if (pumpActive && (now >= pumpStopMillis)) {
        stopPump();
    }

    // 2. Wi-Fi and MQTT connection handling
    if (WiFi.status() == WL_CONNECTED) {
        if (!mqttClient.connected()) {
            if (now - lastMqttReconnectMillis > 5000) {
                lastMqttReconnectMillis = now;
                Serial.println("[MQTT] Connecting to broker...");
                if (mqttClient.connect(DEVICE_ID, MQTT_USER, MQTT_PASS, TOPIC_STATUS, 1, true, "offline")) {
                    Serial.println("[MQTT] Connected and authenticated!");
                    mqttClient.subscribe(TOPIC_CMD);
                    mqttClient.publish(TOPIC_STATUS, "online", true);
                } else {
                    Serial.printf("[MQTT] Connection failed (rc=%d)\n", mqttClient.state());
                }
            }
        } else {
            mqttClient.loop();
        }
    }

    // 3. Periodic sensor sampling and telemetry transmission
    if (now - lastReportMillis >= REPORT_INTERVAL_MS) {
        lastReportMillis = now;

        // Sample Soil Moisture (10-sample ADC oversampling)
        uint32_t soilSum = 0;
        for (int i = 0; i < 10; i++) {
            soilSum += analogRead(PIN_SOIL);
            delay(2);
        }
        uint16_t soilRaw = soilSum / 10;

        // Convert calibrated percentage: air=3000 (0%), water=1200 (100%)
        float soilPct = 0.0;
        if (SOIL_AIR_RAW != SOIL_WATER_RAW) {
            soilPct = (float)(SOIL_AIR_RAW - soilRaw) / (float)(SOIL_AIR_RAW - SOIL_WATER_RAW) * 100.0;
            soilPct = max(0.0f, min(100.0f, soilPct));
        }

        // Sample DHT22
        float tempC = dht.readTemperature();
        float humPct = dht.readHumidity();
        if (isnan(tempC)) tempC = 22.0;
        if (isnan(humPct)) humPct = 50.0;

        // Sample LDR Light (0 - 4095 mapped to lux)
        uint16_t ldrRaw = analogRead(PIN_LDR);
        float lux = (float)ldrRaw * (50000.0f / 4095.0f);

        // Build Telemetry JSON
        StaticJsonDocument<256> doc;
        doc["dev"] = DEVICE_ID;
        doc["soil_pct"] = round(soilPct * 10.0) / 10.0;
        doc["temp_c"] = round(tempC * 10.0) / 10.0;
        doc["hum_pct"] = round(humPct * 10.0) / 10.0;
        doc["lux"] = round(lux);
        doc["pump"] = pumpActive ? 1 : 0;

        char buffer[256];
        serializeJson(doc, buffer);

        if (mqttClient.connected()) {
            mqttClient.publish(TOPIC_TELEMETRY, buffer);
            Serial.printf("[TX] Soil=%.1f%% Temp=%.1fC Hum=%.1f%% Lux=%.0f Pump=%d\n",
                          soilPct, tempC, humPct, lux, pumpActive ? 1 : 0);
        }
    }
}
