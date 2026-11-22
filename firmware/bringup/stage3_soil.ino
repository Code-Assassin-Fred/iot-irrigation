// Stage 3: Capacitive soil moisture sensor calibration
// Record raw ADC in open air, then in a glass of water
#define PIN_SOIL 34

void setup() {
  Serial.begin(115200);
  pinMode(PIN_SOIL, INPUT);
}

void loop() {
  uint32_t sum = 0;
  for (int i = 0; i < 20; i++) {
    sum += analogRead(PIN_SOIL);
    delay(5);
  }
  uint16_t avg = sum / 20;
  Serial.printf("[STAGE 3] Raw Soil ADC: %u\n", avg);
  delay(1000);
}
