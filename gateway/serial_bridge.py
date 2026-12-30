
"""Forward Node B telemetry securely to LANDGUARD 360 cloud."""

import argparse
import json
import os
import time
import urllib.request
import urllib.error

import serial

CLOUD_URL = "https://land-guard-69-vc1u.vercel.app/api/v1/telemetry"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", required=True)
    args = parser.parse_args()

    token = os.getenv("LANDGUARD_INGEST_TOKEN")
    if not token:
        raise SystemExit(
            "ERROR: LANDGUARD_INGEST_TOKEN environment variable is missing."
        )

    while True:
        try:
            with serial.Serial(args.port, 115200, timeout=2) as port:
                print("Connected:", args.port, flush=True)

                while True:
                    line = port.readline().decode(
                        "utf-8", errors="replace"
                    ).strip()

                    if not line.startswith("LGJSON "):
                        if line:
                            print(line, flush=True)
                        continue

                    try:
                        data = json.loads(line[7:])
                        data["mode"] = "live"

                        request = urllib.request.Request(
                            CLOUD_URL,
                            json.dumps(data).encode(),
                            {
                                "Content-Type": "application/json",
                                "X-Landguard-Token": token,
                            },
                            method="POST",
                        )

                        with urllib.request.urlopen(
                            request, timeout=10
                        ) as response:
                            print(
                                "CLOUD:",
                                response.status,
                                response.read().decode(),
                                flush=True,
                            )

                    except urllib.error.HTTPError as error:
                        print(
                            "CLOUD ERROR:",
                            error.code,
                            error.read().decode(errors="replace"),
                            flush=True,
                        )
                    except (ValueError, OSError) as error:
                        print("Upload failed:", error, flush=True)

        except serial.SerialException as error:
            print("Serial unavailable; retrying:", error, flush=True)
            time.sleep(3)


if __name__ == "__main__":
    main()
