# Design Decision Log

| # | Decision | Chosen value | Why |
|---|----------|-------------|-----|
| 1 | Board | ESP32 | Memory for TLS, ADC1 pins, enough GPIOs |
| 2 | Message format | JSON with flat fixed field set, integer-scaled values | Easy to debug, easy to sign, small enough |
| 3 | Integrity | Both TLS client certificate and per-device HMAC-SHA256 | TLS protects the link; HMAC protects each message at the application layer |
| 4 | Time source | NTP on the device (pool.ntp.org); central also checks clock difference | Certificates need a rough clock |
| 5 | Sequence persistence | boot counter in flash (ESP32 NVS/Preferences) incremented once per boot, plus in-RAM seq starting at 0 | Only one flash write per boot; attacker cannot replay old messages after reboot |
| 6 | Freshness and ordering | Freshness window 30 s (placeholder); accept seq strictly greater than last, allow gaps | Strict increase blocks replays; gaps tolerate loss |
| 7 | Broker authentication | Client certificates (CN = device ID) plus ACL | Identity from the certificate |
| 8 | TLS | TLS 1.2 minimum; private CA created by gen_certs.sh | |
| 9 | Detection limits | See config.json limits and rate_limits_per_min (placeholders) | Replace with calibration data |
| 10 | Reject vs flag | See ids.py action table | |
| 11 | Decision method | Rule table with adjusted thresholds and hysteresis | Explainable |
| 12 | Pump timings | 3 s pulses, 60 s soak (placeholders) | Small container |
| 13 | Edge vs central authority | Central decides when connected; device local rules only when unreachable; safety limits always win | Single decision-maker avoids disagreement |
| 14 | Storage | SQLite | Queryable for metrics, single file |
| 15 | Dashboard path | Central unit to ThingsBoard, after validation | Never show unvalidated data |
| 16 | Performance targets | See Section 5.3 of the implementation guide (placeholders) | |
| 17 | Test repetitions | 10 runs per scenario (placeholder) | Enough for a spread |
