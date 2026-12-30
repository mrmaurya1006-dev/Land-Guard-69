# Wiring checklist — classic ESP32 DevKit V1 / common WROOM layout
Confirm the specific silkscreen and board/module labels first. Keep all power disconnected while changing wiring. Do not connect a bare 18650 to ESP32 3V3 or Ra-02. For a short bench demonstration power the ESP32s through USB and radios from a verified stable regulated 3.3V supply with adequate RF-load capacity and shared ground. Measure supply under transmit load. Never apply 5V logic to ESP32 inputs. Do not transmit without a suitable attached antenna. Confirm local radio rules and permitted settings before transmitting; the source uses the original 433 MHz module configuration and 10 dBm setting only for the proposed controlled test, not regulatory approval.

## Both radios (connect first, nothing else)
| SX1278 Ra-02 | ESP32 |
|---|---|
| VCC | Regulated 3.3V |
| GND | GND |
| SCK | GPIO18 |
| MISO | GPIO19 |
| MOSI | GPIO23 |
| NSS / CS | GPIO5 |
| RESET | GPIO14 |
| DIO0 | GPIO26 |
Both must be the same frequency band/hardware. 1–2 m apart, antennas attached, bench-only. Both sketches match 433 MHz, SF7, BW125 kHz, CR 4/5, sync word 0x12 and CRC. Ensure no module output forces a boot strap pin improperly during boot.

## Node A (after radio test)
| Component | ESP32 signal | Note |
|---|---|---|
| Soil analog AO | GPIO34 | Verify AO <= 3.3V throughout its range |
| Rain analog AO | GPIO35 | Verify AO <= 3.3V; keep electronics dry |
| SW-420 DO | GPIO27 | Verify polarity and voltage; adjust trim pot |
| MPU6050 SDA/SCL | GPIO21/GPIO22 | Verified compatible 3.3V I2C breakout; rigid mount |
| NEO-6M TX | GPIO16 RX2 | Verify breakout voltage/logic and antenna |
| NEO-6M RX | GPIO17 TX2 (optional) | Do not connect unless voltage-compatible |
| All grounds | GND | Common reference |
Use each breakout's own documented supply requirements. Do not assume generic sensor VCC pins all accept the same voltage. GPIO34/35 input-only; do not use internal pulls. Unknown 5V modules require a suitable level interface. Use sensor probe first. GPS is not mandatory for demo.

## Node B (after radio test)
| Part | Pin | Note |
|---|---|---|
| OLED I2C SDA / SCL | 21 / 22 | 128x64 SSD1306 address 0x3C assumed; verify module |
| Green LED | GPIO25 | Series resistor (e.g. 330 ohm) |
| Yellow LED | GPIO32 | Series resistor |
| Red LED | GPIO33 | Series resistor |
| Active buzzer driver | GPIO27 | Use voltage/current-compatible transistor driver and appropriate protection (depending on buzzer type) |
| USB | Laptop | Serial 115200, close serial monitor before bridge |
LED states: green normal; yellow watch, sensor fault or stale; red plus buzzer warning. OLED distinguishes stale and fault. If OLED is not detected, serial and LEDs still operate. No passive buzzer PWM support in this code; verify buzzer type.

## Calibration recording table
| Sensor | Dry/rest | Wet/triggered | Actual polarity / note |
|---|---|---|---|
| Soil ADC | | | |
| Rain plate ADC | | | |
| SW420 | | | |
| MPU6050 | | | Startup must be stationary |
Set SOIL_DRY/SOIL_WET and RAIN_DRY/RAIN_WET to your actual results. Spread at least 50 ADC counts. Set VIB_VERIFIED and MPU_VERIFIED true only after confirming working output and polarity. Values default to unavailable, not invented measurements.
