# LANDGUARD 360 — local demonstration V2
A college monitoring proof-of-concept, not a validated landslide prediction or public warning system. Built from the supplied project roadmap. This version redesigns the landing page and monitoring dashboard while preserving the V1 firmware and serial contract; the hardware and firmware have not been physically tested or compiled on an ESP32 in this environment.

## Five-hour recovery plan
1. **0–20 min:** Unplug batteries, inspect both boards/radios, photograph the labels and disconnect uncertain circuitry. Start the local website on the laptop in parallel.
2. **20–65 min:** Wire only the two radios; confirm Node B receives actual numbered LGTEST packets. If needed swap boards/modules or cable, check power under load. Save screenshots of serial output.
3. **65–120 min:** Use sensor_probe to record raw soil/rain dry and wet values, vibration polarity, stationary and tilted MPU readings. Connect one sensor at a time. GPS is optional; indoors no fix is expected.
4. **120–180 min:** Update the four calibration constants and verification flags in node_a, upload node_a/node_b to separate boards. Verify actual calibration values and receiver indicators/JSON. Follow the gateway steps.
5. **180–225 min:** Connect camera, test local dashboard on laptop and optionally mobile, exercise stale-data behavior. Validate warning on a controlled tabletop slope only.
6. **225–300 min:** Rehearse, save evidence, prepare backup USB cables and explicitly labeled demo mode. If LoRa is not fixed, report the failure; never present generated readings as sensor data.

## Laptop / dashboard (Windows)
Extract this entire folder on D: or another drive with available storage. Double-click start_windows.bat. It creates a Python venv, installs small dependencies and runs the FastAPI server. Requires Python 3.10+ and internet for the first pip install. Open http://127.0.0.1:8000. No Node.js or external database required.

Alternative in PowerShell (from the extracted LANDGUARD_360 directory):
```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
Open the landing page, choose **Launch monitoring dashboard**, then choose **Simulation**. The default Normal scenario generates a sample every 2.5 seconds. Choose Normal, Watch, Warning, Sensor fault in turn, and use Pause simulation to stop new samples. Switch to Live hardware to confirm simulated samples never appear there. Use /docs for OpenAPI. Paused demo readings become stale after 10 seconds; resume or select a scenario to update. Simulation GPS coordinates are illustrative. Export CSV downloads the most recent 60 records from the selected source. This is a local development server with no authentication; do not expose publicly or to an untrusted network. For phone on a trusted isolated hotspot, first stop the laptop-only server and run start_lan_windows.bat or use --host 0.0.0.0, allow the port only on the private network if prompted, get the laptop IPv4 address from ipconfig, and open http://LAPTOP_IP:8000. Keep the computer awake.

## Arduino IDE
Install ESP32 by Espressif Systems (board: ESP32 Dev Module or DOIT ESP32 DEVKIT V1), LoRa by Sandeep Mistry, Adafruit MPU6050, Adafruit Unified Sensor, Adafruit BusIO, TinyGPSPlus, Adafruit SSD1306 and Adafruit GFX Library. Select each physical COM port individually. Sketch folders match their filenames. All serial monitors: 115200 baud.
- First upload radio_tx_test on Node A; radio_rx_test on Node B.
- Verify at least 20 numbered actual packets before integration. Target 100 consecutive received packets for stronger evidence; record any gaps and RSSI/SNR. Radio READY alone is not success.
- Then upload sensor_probe to Node A. Set raw dry/wet constants and flags in node_a. Use a rigidly mounted MPU6050 at startup to establish zero tilt. Repeat calibration under the final mounting arrangement.
- Upload node_a and node_b. Node B's serial output must show LGJSON containing actual received values. Missing calibration is intentionally SENSOR FAULT.
- Thresholds 75% relative soil, 65% relative rain plate, 8° change and 3 vibration events/window are examples for a controlled bench demonstration only. A warning requires two consecutive samples with at least two abnormal signals. They are NOT slope safety thresholds. Analog disconnect cannot be reliably identified by a simple ADC value; a plausible reading can still be invalid. GPS/camera do not control the local alarm.

See docs/WIRING.md before connecting hardware.

## Connect real telemetry
Keep the server running. Connect receiver Node B by USB. Close Arduino Serial Monitor on its port. Run a second PowerShell in the project root:
```powershell
.\.venv\Scripts\python.exe gateway\serial_bridge.py --port COM5
```
Replace COM5 with Node B's actual COM port. On the dashboard switch to Live hardware. Check sequence, raw ADC, calibrated values and RSSI/SNR. Unplug Node A to prove Node B and dashboard show communication loss within approximately 10–12 seconds. Reconnect and check recovery. Alerts are recorded when received states change; a live communication-loss event is recorded when the overview API observes a stale previously connected stream, and the following received state records recovery. Do not open two serial applications on the same port.

## Phone camera
Use Realme C11 with a permitted local camera-stream app on the same trusted Wi-Fi/hotspot. In its app start the stream and verify the exact MJPEG video URL in the laptop browser (often /video). Enter that URL in the camera panel. The feed is direct browser-to-phone and does not imply AI inference. The browser displays a connection request/timeout; MJPEG can buffer and its freshness is not guaranteed. Recheck manually if image freezes. No pretrained model is asserted or bundled.

## Judge's demonstration
- Display actual packet sequence and live values; identify Node A and Node B.
- Put probe into a controlled moist soil cup; show relative wetness after calibration.
- Gently tilt the small tabletop mount and tap it lightly to create vibration; do not stage a real unsafe landslide.
- Show warning only if real bench rules trigger; show Node B LED/OLED and the dashboard log.
- Disconnect Node A, show communication lost; reconnect, verify recovery.
- Show phone camera observation separately. Explain AI vision training is a future enhancement unless a custom model is actually trained and evaluated.
- If a hardware failure occurs, use the clearly labeled Demo simulation to show intended UI behavior, not to claim live sensing.

## Test status
API automated tests: startup/page, live/demo isolation, four demo states, valid live telemetry, duplicate rejection, missing input validation and staleness. Frontend JavaScript syntax checked. The page is designed for desktop and mobile using responsive CSS. ESP32 sketches, browser rendering, radio, sensors, actual camera and physical voltage levels still require on-device verification.

For local API tests, install httpx in the venv and run python -m unittest discover -s tests -v.
