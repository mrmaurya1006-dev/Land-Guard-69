"""Read Node B's LGJSON lines and relay live telemetry. Close Arduino Serial Monitor first."""
import argparse, json, time, urllib.request, urllib.error
import serial
p=argparse.ArgumentParser()
p.add_argument("--port",required=True)
p.add_argument("--url",default="http://127.0.0.1:8000/api/v1/telemetry")
a=p.parse_args()
while True:
    try:
        with serial.Serial(a.port,115200,timeout=2) as port:
            print("Connected:",a.port,flush=True)
            while True:
                line=port.readline().decode("utf-8",errors="replace").strip()
                if not line.startswith("LGJSON "):
                    if line: print(line,flush=True)
                    continue
                try:
                    data=json.loads(line[7:])
                    data["mode"]="live"
                    request=urllib.request.Request(a.url,json.dumps(data).encode(),{"Content-Type":"application/json"},method="POST")
                    with urllib.request.urlopen(request,timeout=3) as res: print(res.read().decode(),flush=True)
                except (ValueError,OSError) as e: print("Packet rejected/not delivered:",e,flush=True)
    except serial.SerialException as e:
        print("Serial unavailable; retrying:",e,flush=True)
        time.sleep(3)
