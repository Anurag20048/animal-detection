"""Deterministic tests; model doubles are explicitly not measured predictions."""
import io
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from fastapi.testclient import TestClient
from wildlife.core import Options, Store, CounterState, AlertRules, decode_image
from wildlife.api import create_app

def item(track=5, x=10, name="dog", conf=.91):
    return dict(class_name=name,confidence=conf,tracking_id=track,bbox=[x,30,x+10,40])

class FakeEngine:
    def status(self):
        return dict(filename="test double",available=True,loaded=True,class_names=["dog"],device="test",error=None)
    def infer(self, *_args, **_kwargs):
        return [item(-1)]
    def reset(self):
        pass

def image_bytes():
    b=io.BytesIO()
    Image.new("RGB",(100,100),"white").save(b,"PNG")
    return b.getvalue()

class CoreTests(unittest.TestCase):
    def test_image_decode(self):
        self.assertEqual(decode_image(image_bytes()).size,(100,100))
        with self.assertRaises(ValueError):
            decode_image(b"not image")
    def test_options(self):
        for payload in ({"confidence":2},{"roi":[.8,.2,.1,.7]},{"device":"bogus"},{"image_size":333}):
            with self.assertRaises(ValueError):
                Options(**payload)
    def test_tracking_not_repeated(self):
        c=CounterState(Options())
        new,entered=c.update([item(x=0)],100,100)
        self.assertEqual(len(new),1)
        new,entered=c.update([item(x=30)],100,100)
        self.assertEqual((len(new),len(entered)),(0,1))
        c.update([item(x=60)],100,100)
        c.update([item(x=90)],100,100)
        s=c.summary()
        self.assertEqual((s["unique_tracks"],s["frame_observations"],s["line_crossings"],s["roi_entries"],s["roi_exits"]),(1,4,1,1,1))
    def test_no_id_is_not_unique(self):
        c=CounterState(Options())
        c.update([item(-1)],100,100)
        self.assertEqual(c.summary()["unique_tracks"],0)
        self.assertEqual(c.summary()["current"],1)
    def test_rules_cooldown(self):
        r=AlertRules(Options(alert_species=["dog"],alert_count=1,alert_zone=True,cooldown_seconds=10))
        self.assertEqual(len(r.evaluate([item()],[item()],now=0)),3)
        self.assertEqual(r.evaluate([item()],[item()],now=3),[])
        self.assertEqual(len(r.evaluate([item()],[item()],now=11)),3)
    def test_persistence_and_dedup(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(Path(d)); sid=s.session("camera","live",Options())
            s.record(sid,"camera",[item()],None)
            s.record(sid,"camera",[item()],None)
            self.assertEqual(s.history()["total"],1)
            self.assertEqual(s.analytics()["unique_tracks"],1)
            self.assertEqual(s.history("cat")["total"],0)
            s.alert(sid,"count","test",None)
            self.assertEqual(s.alerts()["total"],1)
            s.save_options(Options(confidence=.8))
            self.assertEqual(Store(Path(d)).options().confidence,.8)
            self.assertIn("dog",s.export())

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.app=create_app(Path(self.temp.name),FakeEngine(),testing=True)
        self.client=TestClient(self.app)
    def tearDown(self):
        self.client.close()
        self.temp.cleanup()
    def test_empty_routes(self):
        for url in ["/","/health","/models","/classes","/detections","/analytics","/alerts","/model/metrics","/docs","/sessions"]:
            self.assertEqual(self.client.get(url).status_code,200,url)
        self.assertEqual(self.client.get("/analytics").json()["events"],0)
    def test_image_success_with_double(self):
        r=self.client.post("/detect/image",files={"file":("test.png",image_bytes(),"image/png")})
        self.assertEqual(r.status_code,200,r.text)
        j=r.json()
        self.assertEqual(j["current"],1)
        self.assertEqual(self.client.get("/asset/"+j["preview"]).status_code,200)
        self.assertEqual(self.client.get("/analytics").json()["events"],1)
        self.assertIn("dog",self.client.get("/export.csv").text)
    def test_browser_frame(self):
        import base64
        r=self.client.post("/detect/frame",files={"file":("test.png",image_bytes(),"image/png")})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()["items"][0]["class_name"],"dog")
        self.assertEqual(decode_image(base64.b64decode(r.json()["jpeg"])).size,(100,100))
        self.assertEqual(self.client.get("/analytics").json()["sessions"],0)
        self.assertEqual(list(self.app.state.monitor.store.assets.iterdir()),[])

    def test_camera_error_recovery(self):
        from unittest.mock import patch
        m=self.app.state.monitor
        with patch.object(m.engine,'infer',side_effect=ModuleNotFoundError(name="torch")), self.assertLogs("wildlife",level="ERROR"):
            r=self.client.post("/detect/frame",files={"file":("test.png",image_bytes(),"image/png")})
            self.assertEqual(r.status_code,503)
            self.assertIn("torch",r.json()["detail"])
        self.assertFalse(m.busy.locked())
        self.assertEqual(self.client.post("/detect/frame",files={"file":("bad.jpg",b"bad")}).status_code,400)

    def test_invalid_file(self):
        self.assertEqual(self.client.post("/detect/image",files={"file":("bad.png",b"invalid","image/png")}).status_code,400)
        self.assertEqual(self.client.post("/detect/video",files={"file":("bad.exe",b"x","application/octet-stream")}).status_code,415)
        self.assertEqual(self.client.post("/detect/video",files={"file":("empty.mp4",b"","video/mp4")}).status_code,400)
    def test_settings_validation(self):
        self.assertEqual(self.client.put("/settings",json={"confidence":-1}).status_code,422)
        self.assertEqual(self.client.put("/settings",json={"confidence":.7}).status_code,200)
        self.assertEqual(self.client.get("/settings").json()["confidence"],.7)
    def test_origin_and_host(self):
        self.assertEqual(self.client.get("/health",headers={"Host":"evil.example"}).status_code,400)
        self.assertEqual(self.client.put("/settings",headers={"Origin":"https://evil.example"},json={}).status_code,403)
    def test_missing_asset_and_session(self):
        self.assertEqual(self.client.get("/asset/nope.jpg").status_code,404)
        self.assertEqual(self.client.get("/sessions/abc").status_code,404)
        self.assertEqual(self.client.post("/sessions/abc/cancel").status_code,409)
    def test_retention(self):
        s=self.app.state.monitor.store
        sid=s.session("old","image",Options(),"completed")
        with s.connect() as con:
            con.execute("UPDATE sessions SET created='2000-01-01' WHERE id=?",(sid,))
        self.assertEqual(self.client.delete("/retention?days=1").json()["deleted_sessions"],1)
    def test_busy_conflict(self):
        m=self.app.state.monitor
        m.busy.acquire()
        try:
            self.assertEqual(self.client.post("/detect/image",files={"file":("test.png",image_bytes(),"image/png")}).status_code,409)
        finally:
            m.busy.release()

if __name__=="__main__":
    unittest.main()
