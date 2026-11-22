// Stage 7: Relay safety check
// Proves relay is unpowered (OFF) at power-up/reset
#define PIN_RELAY 26
#define RELAY_ON_LEVEL HIGH
#define RELAY_OFF_LEVEL LOW

void setup() {
  pinMode(PIN_RELAY, OUTPUT);
  digitalWrite(PIN_RELAY, RELAY_OFF_LEVEL); // Pump off immediately
  Serial.begin(115200);
  Serial.println("[STAGE 7] Relay Initialized to OFF");
}

void loop() {
  delay(3000);
  Serial.println("[STAGE 7] Toggling Relay ON for 2s...");
  digitalWrite(PIN_RELAY, RELAY_ON_LEVEL);
  delay(2000);
  digitalWrite(PIN_RELAY, RELAY_OFF_LEVEL);
  Serial.println("[STAGE 7] Relay OFF (Soaking)");
}
