
from pathlib import Path
from datetime import datetime, timezone
from threading import Lock
from typing import Literal
import sqlite3
import json
import os
import hmac

import psycopg
from psycopg.rows import dict_row

from fastapi import FastAPI, HTTPException, Header
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator

ROOT = Path(__file__).resolve().parents[1]
DB = Path(os.getenv("LANDGUARD_DB", str(ROOT / "landguard.db")))
DATABASE_URL = os.getenv("DATABASE_URL")
INGEST_TOKEN = os.getenv("LANDGUARD_INGEST_TOKEN")

LOCK = Lock()
STALE = 10

app = FastAPI(title="LANDGUARD 360 API", version="3.0")


def stamp():
    return datetime.now(timezone.utc).isoformat()


class SQLiteConnection:
    """Small compatibility layer for SQLite placeholders."""

    def __init__(self, connection):
        self.connection = connection

    def execute(self, query, params=()):
        return self.connection.execute(query.replace("%s", "?"), params)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if exc_type:
            self.connection.rollback()
        else:
            self.connection.commit()
        self.connection.close()


def connect():
    if DATABASE_URL:
        c = psycopg.connect(
            DATABASE_URL,
            row_factory=dict_row,
            connect_timeout=10
        )
        with c.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS readings (
                    id BIGSERIAL PRIMARY KEY,
                    mode TEXT NOT NULL,
                    ts TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    state TEXT NOT NULL,
                    reason TEXT NOT NULL
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    id BIGSERIAL PRIMARY KEY,
                    mode TEXT NOT NULL,
                    ts TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    reason TEXT NOT NULL
                )
            """)
            cur.execute("""
                CREATE INDEX IF NOT EXISTS reading_mode
                ON readings(mode, id)
            """)
        c.commit()
        return c

    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.execute("""
        CREATE TABLE IF NOT EXISTS readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mode TEXT NOT NULL,
            ts TEXT NOT NULL,
            payload TEXT NOT NULL,
            state TEXT NOT NULL,
            reason TEXT NOT NULL
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mode TEXT NOT NULL,
            ts TEXT NOT NULL,
            severity TEXT NOT NULL,
            reason TEXT NOT NULL
        )
    """)
    c.execute("""
        CREATE INDEX IF NOT EXISTS reading_mode
        ON readings(mode, id)
    """)
    return SQLiteConnection(c)


class Telemetry(BaseModel):
    mode: Literal["live", "demo"] = "live"
    sequence: int = Field(ge=0, le=4294967295)
    boot: int = Field(default=0, ge=0, le=4294967295)
    soil_raw: int | None = Field(None, ge=0, le=4095)
    rain_raw: int | None = Field(None, ge=0, le=4095)
    soil: float | None = Field(None, ge=0, le=100)
    rain: float | None = Field(None, ge=0, le=100)
    tilt: float | None = Field(None, ge=0, le=180)
    vibration: int | None = Field(None, ge=0, le=100000)
    lat: float | None = Field(None, ge=-90, le=90)
    lon: float | None = Field(None, ge=-180, le=180)
    rssi: int | None = Field(None, ge=-200, le=0)
    snr: float | None = Field(None, ge=-40, le=40)
    state: Literal["NORMAL", "WATCH", "WARNING", "SENSOR FAULT"]

    @model_validator(mode="after")
    def check(self):
        if (self.lat is None) != (self.lon is None):
            raise ValueError("GPS pair required")

        if any(v is None for v in [
            self.soil, self.rain, self.tilt, self.vibration
        ]) and self.state != "SENSOR FAULT":
            raise ValueError(
                "Missing calibrated inputs require SENSOR FAULT"
            )

        if self.mode == "demo" and self.state != demo_state(self):
            raise ValueError("Inconsistent demo state")

        return self


def demo_state(t):
    if any(v is None for v in [
        t.soil, t.rain, t.tilt, t.vibration
    ]):
        return "SENSOR FAULT"

    count = sum([
        t.soil >= 75,
        t.rain >= 65,
        t.tilt >= 8,
        t.vibration >= 3
    ])

    return "WARNING" if count >= 2 else "WATCH" if count else "NORMAL"


def decode(r):
    if not r:
        return None

    payload = r["payload"]
    if isinstance(payload, str):
        payload = json.loads(payload)

    return {
        **payload,
        "id": r["id"],
        "received_at": r["ts"],
        "state": r["state"],
        "reason": r["reason"]
    }


def store_telemetry(t):
    with LOCK, connect() as c:
        last = c.execute(
            "SELECT * FROM readings WHERE mode=%s ORDER BY id DESC LIMIT 1",
            (t.mode,)
        ).fetchone()

        prev = decode(last)

        if (
            t.mode == "live"
            and prev
            and prev["boot"] == t.boot
            and t.sequence <= prev["sequence"]
        ):
            raise HTTPException(
                409, "Duplicate or out-of-order packet"
            )

        reason = {
            "NORMAL": "No configured bench thresholds triggered",
            "WATCH": "Abnormal bench signal",
            "WARNING": "Multiple sustained bench signals (device rule)",
            "SENSOR FAULT": "Calibration or sensor input missing"
        }[t.state]

        if t.mode == "demo" and t.state == "WARNING":
            reason = "Multiple simulated bench signals"

        ts = stamp()

        c.execute(
            """
            INSERT INTO readings(mode, ts, payload, state, reason)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                t.mode,
                ts,
                t.model_dump_json(),
                t.state,
                reason
            )
        )

        last_event = c.execute(
            """
            SELECT severity FROM events
            WHERE mode=%s ORDER BY id DESC LIMIT 1
            """,
            (t.mode,)
        ).fetchone()

        if not last_event or last_event["severity"] != t.state:
            c.execute(
                """
                INSERT INTO events(mode, ts, severity, reason)
                VALUES (%s, %s, %s, %s)
                """,
                (t.mode, ts, t.state, reason)
            )

        return {"accepted": True, "state": t.state}


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "version": "3.0",
        "database": "postgresql" if DATABASE_URL else "sqlite",
        "scope": "LANDGUARD 360"
    }


@app.post("/api/v1/telemetry")
def ingest(
    t: Telemetry,
    x_landguard_token: str | None = Header(default=None)
):
    if t.mode == "live":
        if not INGEST_TOKEN:
            raise HTTPException(
                503, "Live ingestion token is not configured"
            )

        if not x_landguard_token or not hmac.compare_digest(
            x_landguard_token, INGEST_TOKEN
        ):
            raise HTTPException(401, "Invalid ingestion token")

    return store_telemetry(t)


@app.get("/api/v1/overview")
def overview(mode: Literal["live", "demo"] = "live"):
    with LOCK, connect() as c:
        rows = c.execute(
            """
            SELECT * FROM readings
            WHERE mode=%s ORDER BY id DESC LIMIT 60
            """,
            (mode,)
        ).fetchall()

        latest = decode(rows[0]) if rows else None

        age = None
        if latest:
            age = (
                datetime.now(timezone.utc)
                - datetime.fromisoformat(latest["received_at"])
            ).total_seconds()

        online = age is not None and age <= STALE

        if mode == "live" and latest and not online:
            last_event = c.execute(
                """
                SELECT severity FROM events
                WHERE mode=%s ORDER BY id DESC LIMIT 1
                """,
                (mode,)
            ).fetchone()

            if not last_event or last_event["severity"] != "COMMUNICATION LOST":
                c.execute(
                    """
                    INSERT INTO events(mode, ts, severity, reason)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (
                        mode,
                        stamp(),
                        "COMMUNICATION LOST",
                        "No packet received within the configured timeout"
                    )
                )

        events = c.execute(
            """
            SELECT ts, severity, reason FROM events
            WHERE mode=%s ORDER BY id DESC LIMIT 30
            """,
            (mode,)
        ).fetchall()

        return {
            "mode": mode,
            "online": online,
            "age_seconds": round(age, 1) if age is not None else None,
            "status": latest["state"] if online else "COMMUNICATION LOST",
            "latest": latest,
            "history": [decode(r) for r in reversed(rows)],
            "events": [dict(e) for e in events]
        }


@app.post("/api/v1/demo/{scenario}")
def demo(
    scenario: Literal["normal", "watch", "warning", "fault"]
):
    readings = {
        "normal": (34, 10, 1.2, 0),
        "watch": (83, 15, 2.4, 0),
        "warning": (92, 88, 12.5, 7),
        "fault": (None, 16, 2, 0)
    }

    s, r, t, v = readings[scenario]

    state = {
        "normal": "NORMAL",
        "watch": "WATCH",
        "warning": "WARNING",
        "fault": "SENSOR FAULT"
    }[scenario]

    telemetry = Telemetry(
        mode="demo",
        sequence=int(datetime.now().timestamp()) % 4294967296,
        soil=s,
        rain=r,
        tilt=t,
        vibration=v,
        state=state,
        rssi=-62,
        snr=8.5
    )

    return store_telemetry(telemetry)


app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")
