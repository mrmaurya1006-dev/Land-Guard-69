from pathlib import Path
from datetime import datetime, timezone
from threading import Lock
import sqlite3, json, os
from typing import Literal
from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator

ROOT = Path(__file__).resolve().parents[1]
DB = Path(os.getenv("LANDGUARD_DB", str(ROOT / "landguard.db")))
LOCK = Lock()
STALE = 10
app = FastAPI(title="LANDGUARD 360 Local API", version="2.0")
def stamp(): return datetime.now(timezone.utc).isoformat()
def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c=sqlite3.connect(DB)
    c.row_factory=sqlite3.Row
    c.execute("CREATE TABLE IF NOT EXISTS readings (id INTEGER PRIMARY KEY, mode TEXT NOT NULL, ts TEXT NOT NULL, payload TEXT NOT NULL, state TEXT NOT NULL, reason TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, mode TEXT NOT NULL, ts TEXT NOT NULL, severity TEXT NOT NULL, reason TEXT NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS reading_mode ON readings(mode,id)")
    return c
class Telemetry(BaseModel):
    mode: Literal["live","demo"]="live"
    sequence: int=Field(ge=0,le=4294967295)
    boot: int=Field(default=0,ge=0,le=4294967295)
    soil_raw: int|None=Field(None,ge=0,le=4095)
    rain_raw: int|None=Field(None,ge=0,le=4095)
    soil: float|None=Field(None,ge=0,le=100)
    rain: float|None=Field(None,ge=0,le=100)
    tilt: float|None=Field(None,ge=0,le=180)
    vibration: int|None=Field(None,ge=0,le=100000)
    lat: float|None=Field(None,ge=-90,le=90)
    lon: float|None=Field(None,ge=-180,le=180)
    rssi: int|None=Field(None,ge=-200,le=0)
    snr: float|None=Field(None,ge=-40,le=40)
    state: Literal["NORMAL","WATCH","WARNING","SENSOR FAULT"]
    @model_validator(mode="after")
    def check(self):
        if (self.lat is None)!=(self.lon is None): raise ValueError("GPS pair required")
        if any(v is None for v in [self.soil,self.rain,self.tilt,self.vibration]) and self.state!="SENSOR FAULT":
            raise ValueError("Missing calibrated inputs require SENSOR FAULT")
        if self.mode=="demo" and self.state!=demo_state(self): raise ValueError("Inconsistent demo state")
        return self

def demo_state(t):
    if any(v is None for v in [t.soil,t.rain,t.tilt,t.vibration]): return "SENSOR FAULT"
    count=sum([t.soil>=75,t.rain>=65,t.tilt>=8,t.vibration>=3])
    return "WARNING" if count>=2 else "WATCH" if count else "NORMAL"

def decode(r):
    if not r: return None
    return {**json.loads(r["payload"]), "id":r["id"],"received_at":r["ts"],"state":r["state"],"reason":r["reason"]}

@app.get("/api/health")
def health(): return {"ok":True,"version":"2.0","scope":"local prototype"}
@app.post("/api/v1/telemetry")
def ingest(t:Telemetry):
    with LOCK, connect() as c:
        last=c.execute("SELECT * FROM readings WHERE mode=? ORDER BY id DESC LIMIT 1",(t.mode,)).fetchone()
        prev=decode(last)
        if t.mode=="live" and prev and prev["boot"]==t.boot and t.sequence<=prev["sequence"]:
            raise HTTPException(409,"Duplicate or out-of-order packet")
        reason={"NORMAL":"No configured bench thresholds triggered","WATCH":"Abnormal bench signal","WARNING":"Multiple sustained bench signals (device rule)","SENSOR FAULT":"Calibration or sensor input missing"}[t.state]
        if t.mode=="demo" and t.state=="WARNING": reason="Multiple simulated bench signals"
        ts=stamp()
        c.execute("INSERT INTO readings(mode,ts,payload,state,reason) VALUES(?,?,?,?,?)",(t.mode,ts,t.model_dump_json(),t.state,reason))
        last_event=c.execute("SELECT severity FROM events WHERE mode=? ORDER BY id DESC LIMIT 1",(t.mode,)).fetchone()
        if not last_event or last_event["severity"]!=t.state:
            c.execute("INSERT INTO events(mode,ts,severity,reason) VALUES(?,?,?,?)",(t.mode,ts,t.state,reason))
        return {"accepted":True,"state":t.state}
@app.get("/api/v1/overview")
def overview(mode:Literal["live","demo"]="live"):
    with LOCK, connect() as c:
        rows=c.execute("SELECT * FROM readings WHERE mode=? ORDER BY id DESC LIMIT 60",(mode,)).fetchall()
        latest=decode(rows[0]) if rows else None
        age=(datetime.now(timezone.utc)-datetime.fromisoformat(latest["received_at"])).total_seconds() if latest else None
        online=age is not None and age<=STALE
        if mode=="live" and latest and not online:
            last_event=c.execute("SELECT severity FROM events WHERE mode=? ORDER BY id DESC LIMIT 1",(mode,)).fetchone()
            if not last_event or last_event["severity"]!="COMMUNICATION LOST":
                c.execute("INSERT INTO events(mode,ts,severity,reason) VALUES(?,?,?,?)",(mode,stamp(),"COMMUNICATION LOST","No packet received within the configured timeout"))
        events=c.execute("SELECT ts,severity,reason FROM events WHERE mode=? ORDER BY id DESC LIMIT 30",(mode,)).fetchall()
        return {"mode":mode,"online":online,"age_seconds":round(age,1) if age is not None else None,"status":latest["state"] if online else "COMMUNICATION LOST","latest":latest,"history":[decode(r) for r in reversed(rows)],"events":[dict(e) for e in events]}
@app.post("/api/v1/demo/{scenario}")
def demo(scenario:Literal["normal","watch","warning","fault"]):
    readings={"normal":(34,10,1.2,0),"watch":(83,15,2.4,0),"warning":(92,88,12.5,7),"fault":(None,16,2,0)}
    s,r,t,v=readings[scenario]
    state={"normal":"NORMAL","watch":"WATCH","warning":"WARNING","fault":"SENSOR FAULT"}[scenario]
    return ingest(Telemetry(mode="demo",sequence=int(datetime.now().timestamp())%4294967296,soil=s,rain=r,tilt=t,vibration=v,state=state,rssi=-62,snr=8.5))
app.mount("/",StaticFiles(directory=ROOT/"web",html=True),name="web")
