import tempfile, os, unittest
from pathlib import Path
from fastapi.testclient import TestClient
from backend import main
class ApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();main.DB=Path(self.tmp.name)/"test.db";self.c=TestClient(main.app)
    def tearDown(self): self.tmp.cleanup()
    def test_flow(self):
        self.assertEqual(self.c.get("/").status_code,200)
        self.assertEqual(self.c.get("/api/v1/overview").json()["status"],"COMMUNICATION LOST")
        for scenario,state in [("normal","NORMAL"),("watch","WATCH"),("warning","WARNING"),("fault","SENSOR FAULT")]:
            self.assertEqual(self.c.post("/api/v1/demo/"+scenario).status_code,200)
            self.assertEqual(self.c.get("/api/v1/overview?mode=demo").json()["status"],state)
        self.assertIsNone(self.c.get("/api/v1/overview").json()["latest"])
        payload={"mode":"live","boot":1,"sequence":1,"state":"NORMAL","soil":20,"rain":11,"tilt":2,"vibration":0}
        self.assertEqual(self.c.post("/api/v1/telemetry",json=payload).status_code,200)
        self.assertEqual(self.c.post("/api/v1/telemetry",json=payload).status_code,409)
        self.assertEqual(self.c.get("/api/v1/overview").json()["latest"]["soil"],20)
        payload.update(sequence=2,soil=None)
        self.assertEqual(self.c.post("/api/v1/telemetry",json=payload).status_code,422)
        payload["state"]="SENSOR FAULT"
        self.assertEqual(self.c.post("/api/v1/telemetry",json=payload).status_code,200)
        main.STALE=-1
        try:self.assertEqual(self.c.get("/api/v1/overview").json()["status"],"COMMUNICATION LOST")
        finally:main.STALE=10
    def test_disconnect_and_recovery(self):
        payload={"mode":"live","boot":4,"sequence":1,"state":"NORMAL","soil":20,"rain":11,"tilt":2,"vibration":0}
        self.assertEqual(self.c.post("/api/v1/telemetry",json=payload).status_code,200)
        main.STALE=-1
        try:
            for _ in range(2):
                result=self.c.get("/api/v1/overview").json()
                self.assertEqual(result["status"],"COMMUNICATION LOST")
                self.assertEqual(sum(e["severity"]=="COMMUNICATION LOST" for e in result["events"]),1)
        finally: main.STALE=10
        payload["sequence"]=2
        self.assertEqual(self.c.post("/api/v1/telemetry",json=payload).status_code,200)
        result=self.c.get("/api/v1/overview").json()
        self.assertTrue(result["online"])
        self.assertEqual([e["severity"] for e in result["events"]],["NORMAL","COMMUNICATION LOST","NORMAL"])
        self.assertEqual(len(result["history"]),2)
    def test_static_assets(self):
        for path in ["/","/app.js","/style.css","/api/health"]:
            self.assertEqual(self.c.get(path).status_code,200)
        page=self.c.get("/").text
        self.assertIn('id="landing"',page)
        self.assertIn('id="dashboard"',page)
if __name__=="__main__": unittest.main()
