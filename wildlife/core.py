"""Local wildlife monitor: reusable validation, inference, tracking and persistence."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import sqlite3
import threading
import time
import uuid
from collections import Counter, defaultdict, deque
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field, field_validator

ROOT = Path(__file__).resolve().parents[1]
WEIGHTS = ROOT / "yolov8s.pt"
EXPECTED_SHA256 = "1f47a78bf100391c2a140b7ac73a1caae18c32779be7d310658112f7ac9aa78a"
DATA = Path(os.environ.get("WILDLIFE_DATA_DIR", str(ROOT / "monitor_data"))).resolve()
MAX_IMAGE = 15 * 1024**2
MAX_VIDEO = 256 * 1024**2
# Expected standard COCO animal labels. Actual names are verified on model load.
EXPECTED_CLASSES = ("bird", "cat", "dog", "horse", "sheep", "cow", "elephant", "bear", "zebra", "giraffe")
Image.MAX_IMAGE_PIXELS = 20_000_000


def utcnow():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Options(BaseModel):
    confidence: float = Field(.35, ge=.01, le=1)
    iou: float = Field(.45, ge=.01, le=1)
    image_size: int = Field(640, ge=320, le=960, multiple_of=32)
    device: str = "auto"
    frame_skip: int = Field(1, ge=1, le=10)
    classes: list[str] = Field(default_factory=list, max_length=100)
    line: float = Field(.5, gt=0, lt=1)
    roi: tuple[float, float, float, float] = (.2, .2, .8, .8)
    alert_species: list[str] = Field(default_factory=list, max_length=100)
    alert_count: int = Field(0, ge=0, le=1000)
    alert_confidence: float = Field(0, ge=0, le=1)
    alert_zone: bool = False
    cooldown_seconds: int = Field(30, ge=1, le=3600)

    @field_validator("device")
    @classmethod
    def device_ok(cls, value):
        if value not in {"auto", "cpu", "cuda:0"}:
            raise ValueError("Choose auto, cpu or cuda:0")
        return value

    @field_validator("roi")
    @classmethod
    def roi_ok(cls, v):
        x1, y1, x2, y2 = v
        if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
            raise ValueError("ROI must be an ordered rectangle within 0..1")
        return v


def decode_image(data: bytes) -> Image.Image:
    if not data or len(data) > MAX_IMAGE:
        raise ValueError("Image is empty or exceeds 15 MiB.")
    try:
        with Image.open(io.BytesIO(data)) as source:
            if source.format not in {"JPEG", "PNG", "BMP", "WEBP"}:
                raise ValueError("Use JPEG, PNG, BMP or WebP.")
            if source.width * source.height > Image.MAX_IMAGE_PIXELS:
                raise ValueError("Image exceeds 20 megapixels.")
            source.load()
            return ImageOps.exif_transpose(source).convert("RGB")
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
        raise ValueError("Invalid or unsupported image.") from exc


def jpeg_bytes(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, format="JPEG", quality=88)
    return out.getvalue()


class Store:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.assets = self.root / "assets"
        self.incoming = self.root / "incoming"
        self.assets.mkdir(parents=True, exist_ok=True)
        self.incoming.mkdir(parents=True, exist_ok=True)
        self.db = self.root / "monitor.sqlite3"
        with self.connect() as con:
            con.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS sessions(
              id TEXT PRIMARY KEY, source TEXT NOT NULL, kind TEXT NOT NULL, created TEXT NOT NULL,
              status TEXT NOT NULL, options TEXT NOT NULL, model TEXT NOT NULL, summary TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS events(
              id INTEGER PRIMARY KEY, session TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
              time TEXT NOT NULL, source TEXT NOT NULL, species TEXT NOT NULL, confidence REAL NOT NULL,
              track_id INTEGER, bbox TEXT NOT NULL, snapshot TEXT);
            CREATE INDEX IF NOT EXISTS event_time ON events(time);
            CREATE INDEX IF NOT EXISTS event_species ON events(species,time);
            CREATE INDEX IF NOT EXISTS event_session ON events(session);
            CREATE UNIQUE INDEX IF NOT EXISTS unique_track ON events(session,track_id) WHERE track_id IS NOT NULL;
            CREATE TABLE IF NOT EXISTS alerts(
              id INTEGER PRIMARY KEY, session TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
              time TEXT NOT NULL, rule TEXT NOT NULL, severity TEXT NOT NULL, message TEXT NOT NULL,
              snapshot TEXT);
            CREATE INDEX IF NOT EXISTS alert_time ON alerts(time);
            CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY CHECK(id=1), value TEXT NOT NULL);
            PRAGMA user_version=1;
            """)
            con.execute("UPDATE sessions SET status='interrupted' WHERE status IN ('queued','running')")
        # Remove abandoned private source uploads from interrupted jobs.
        for f in self.incoming.iterdir():
            if f.is_file():
                f.unlink(missing_ok=True)

    @contextmanager
    def connect(self):
        con = sqlite3.connect(self.db, timeout=15)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        try:
            with con:
                yield con
        finally:
            con.close()

    def options(self):
        with self.connect() as con:
            row = con.execute("SELECT value FROM settings WHERE id=1").fetchone()
        return Options.model_validate_json(row["value"]) if row else Options()

    def save_options(self, options):
        with self.connect() as con:
            con.execute("INSERT OR REPLACE INTO settings VALUES(1,?)", (options.model_dump_json(),))

    def session(self, source, kind, options, status="queued"):
        sid = uuid.uuid4().hex
        with self.connect() as con:
            con.execute("INSERT INTO sessions VALUES(?,?,?,?,?,?,?,?)",
                        (sid, source, kind, utcnow(), status, options.model_dump_json(), EXPECTED_SHA256, "{}"))
        return sid

    def update(self, sid, status, summary):
        with self.connect() as con:
            con.execute("UPDATE sessions SET status=?,summary=? WHERE id=?", (status,json.dumps(summary),sid))

    def get_session(self, sid):
        with self.connect() as con:
            row = con.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
        if not row:
            return None
        result = dict(row)
        result["options"] = json.loads(result["options"])
        summary = json.loads(result.pop("summary"))
        return {**result, **summary}

    def sessions(self, limit=50):
        with self.connect() as con:
            rows = con.execute("SELECT id FROM sessions ORDER BY created DESC,rowid DESC LIMIT ?", (limit,)).fetchall()
        return [self.get_session(row["id"]) for row in rows]

    def snapshot(self, image):
        name = uuid.uuid4().hex + ".jpg"
        (self.assets / name).write_bytes(jpeg_bytes(image))
        return name

    def record(self, sid, source, items, snapshot):
        with self.connect() as con:
            con.executemany("INSERT OR IGNORE INTO events(session,time,source,species,confidence,track_id,bbox,snapshot) VALUES(?,?,?,?,?,?,?,?)",
                [(sid,utcnow(),source,x["class_name"],x["confidence"],
                  x["tracking_id"] if x["tracking_id"] >= 0 else None,json.dumps(x["bbox"]),snapshot) for x in items])

    def alert(self, sid, rule, message, snapshot, severity="warning"):
        with self.connect() as con:
            con.execute("INSERT INTO alerts(session,time,rule,severity,message,snapshot) VALUES(?,?,?,?,?,?)",
                        (sid,utcnow(),rule,severity,message,snapshot))

    def history(self, species="", confidence=0., source="", limit=50, offset=0):
        params = (species,species,confidence,source,"%" + source + "%")
        where = "WHERE (?='' OR species=?) AND confidence>=? AND (?='' OR source LIKE ?)"
        with self.connect() as con:
            total = con.execute("SELECT COUNT(*) FROM events " + where, params).fetchone()[0]
            rows = con.execute("SELECT * FROM events " + where + " ORDER BY id DESC LIMIT ? OFFSET ?", (*params,limit,offset)).fetchall()
        return {"total":total,"items":[{**dict(x),"bbox":json.loads(x["bbox"])} for x in rows]}

    def alerts(self, limit=100, offset=0):
        with self.connect() as con:
            total = con.execute("SELECT COUNT(*) FROM alerts").fetchone()[0]
            rows = con.execute("SELECT * FROM alerts ORDER BY id DESC LIMIT ? OFFSET ?",(limit,offset)).fetchall()
        return {"total":total,"items":[dict(x) for x in rows]}

    def analytics(self):
        with self.connect() as con:
            main = dict(con.execute("SELECT COUNT(*) events,COUNT(DISTINCT species) species,COUNT(DISTINCT source) sources,AVG(confidence) average_confidence FROM events").fetchone())
            main["sessions"] = con.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
            main["alerts"] = con.execute("SELECT COUNT(*) FROM alerts").fetchone()[0]
            main["unique_tracks"] = con.execute("SELECT COUNT(*) FROM events WHERE track_id IS NOT NULL").fetchone()[0]
            main["by_species"] = dict(con.execute("SELECT species,COUNT(*) FROM events GROUP BY species ORDER BY COUNT(*) DESC"))
            main["daily"] = dict(con.execute("SELECT substr(time,1,10),COUNT(*) FROM events GROUP BY substr(time,1,10) ORDER BY 1"))
            main["confidence_bands"] = dict(con.execute("SELECT CASE WHEN confidence<.5 THEN 'Below 50%' WHEN confidence<.75 THEN '50–74%' ELSE '75–100%' END,COUNT(*) FROM events GROUP BY 1"))
            main["alerts_by_rule"] = dict(con.execute("SELECT rule,COUNT(*) FROM alerts GROUP BY rule"))
        return main

    def export(self):
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["id","session","time","source","species","confidence","track_id","bbox","snapshot"])
        with self.connect() as con:
            for row in con.execute("SELECT id,session,time,source,species,confidence,track_id,bbox,snapshot FROM events ORDER BY id"):
                writer.writerow([("'" + x if isinstance(x,str) and x.startswith(("=","+","-","@","\t","\r")) else x) for x in row])
        return out.getvalue()

    def prune(self, days):
        cutoff = (datetime.now(timezone.utc)-timedelta(days=days)).isoformat()
        with self.connect() as con:
            removed = con.execute("DELETE FROM sessions WHERE created<? AND status NOT IN ('running','queued')",(cutoff,)).rowcount
            used = {x[0] for x in con.execute("SELECT snapshot FROM events UNION SELECT snapshot FROM alerts") if x[0]}
            for row in con.execute("SELECT summary FROM sessions"):
                used.update(v for k,v in json.loads(row[0]).items() if k in {"preview","export"} and isinstance(v,str))
        for f in self.assets.iterdir():
            if f.is_file() and f.name not in used:
                f.unlink(missing_ok=True)
        return removed


class CounterState:
    """Counts assigned tracker IDs, not distinct biological individuals."""
    def __init__(self, options):
        self.options = options
        self.seen = {}
        self.current = Counter()
        self.observations = 0
        self.entries = self.exits = self.crossings = 0
        self.positions = {}
        self.trails = defaultdict(lambda: deque(maxlen=24))

    def update(self, items, width, height):
        self.current = Counter(x["class_name"] for x in items)
        self.observations += len(items)
        fresh, entered = [], []
        rx1,ry1,rx2,ry2 = self.options.roi
        for x in items:
            ident = x["tracking_id"]
            if ident < 0:
                continue
            a,b,c,d = x["bbox"]
            point = ((a+c)/(2*width),(b+d)/(2*height))
            self.trails[ident].append((int(point[0]*width),int(point[1]*height)))
            inside = rx1 <= point[0] <= rx2 and ry1 <= point[1] <= ry2
            side = point[0] >= self.options.line
            if ident not in self.seen:
                self.seen[ident] = x["class_name"]
                fresh.append(x)
                if inside:
                    entered.append(x)
                    self.entries += 1
            else:
                last_inside,last_side = self.positions[ident]
                if inside and not last_inside:
                    self.entries += 1
                    entered.append(x)
                if last_inside and not inside:
                    self.exits += 1
                if side != last_side:
                    self.crossings += 1
            self.positions[ident] = inside,side
        return fresh,entered

    def summary(self):
        return dict(current=sum(self.current.values()),current_by_species=dict(self.current),
                    unique_tracks=len(self.seen),unique_by_species=dict(Counter(self.seen.values())),
                    frame_observations=self.observations,roi_entries=self.entries,roi_exits=self.exits,line_crossings=self.crossings)


class AlertRules:
    def __init__(self, options):
        self.options = options
        self.last = {}

    def evaluate(self, items, entered=(), now=None):
        now = time.monotonic() if now is None else now
        o = self.options
        candidates = []
        for species in sorted({x["class_name"] for x in items} & set(o.alert_species)):
            candidates.append(("species:"+species, f"Selected species detected: {species}", "warning"))
        if o.alert_count and len(items) >= o.alert_count:
            candidates.append(("count",f"Current count reached {len(items)}","warning"))
        if o.alert_confidence and any(x["confidence"] >= o.alert_confidence for x in items):
            candidates.append(("confidence","Confidence threshold reached","info"))
        if o.alert_zone and entered:
            candidates.append(("zone",f"{len(entered)} track(s) entered or appeared inside ROI","warning"))
        result = []
        for k,msg,level in candidates:
            if now-self.last.get(k,float("-inf")) >= o.cooldown_seconds:
                self.last[k] = now
                result.append((k,msg,level))
        return result


class Engine:
    """Loads only the user-supplied, hash-verified checkpoint. Serial access by caller."""
    def __init__(self):
        self.model = None
        self.names = []
        self.last_error = None
        self.device = None

    def status(self):
        return {"filename":WEIGHTS.name,"available":WEIGHTS.is_file(),"loaded":self.model is not None,
                "sha256":EXPECTED_SHA256,"class_names":self.names,"expected_classes":list(EXPECTED_CLASSES),
                "device":self.device,"error":self.last_error}

    def ensure(self):
        if self.model is not None:
            return
        try:
            if not WEIGHTS.is_file() or hashlib.sha256(WEIGHTS.read_bytes()).hexdigest()!=EXPECTED_SHA256:
                raise RuntimeError("Bundled checkpoint missing or checksum mismatch.")
            from ultralytics import YOLO
            model = YOLO(str(WEIGHTS))
            names = model.names
            self.names = sorted(str(v) for v in (names.values() if isinstance(names,dict) else names))
            self.model = model
            self.last_error = None
        except (ImportError,RuntimeError) as exc:
            self.last_error = "Model unavailable. Install AI requirements and verify the bundled checkpoint."
            raise RuntimeError(self.last_error) from exc

    def reset(self):
        if self.model is not None:
            self.model.predictor = None
            self.model.reset_callbacks()

    def infer(self, image, options, track=False):
        self.ensure()
        import numpy as np
        import torch
        device = options.device
        if device=="auto":
            device="cuda:0" if torch.cuda.is_available() else "cpu"
        if device=="cuda:0" and not torch.cuda.is_available():
            raise RuntimeError("CUDA is unavailable; choose CPU or auto.")
        if getattr(self,"last_mode",None)!=(device,track):
            self.reset()
            self.last_mode=(device,track)
        kwargs = dict(source=np.asarray(image)[:,:,::-1].copy(),conf=options.confidence,iou=options.iou,
                      imgsz=options.image_size,device=device,half=False,verbose=False)
        try:
            results = self.model.track(**kwargs,persist=True,tracker="bytetrack.yaml") if track else self.model.predict(**kwargs)
        except RuntimeError as exc:
            if options.device=="auto" and device.startswith("cuda") and not track and "out of memory" in str(exc).lower():
                torch.cuda.empty_cache()
                self.reset()
                kwargs["device"]="cpu"
                results=self.model.predict(**kwargs)
                device="cpu"
            else:
                raise
        self.device=device
        items=[]
        allowed={v.strip().lower() for v in options.classes if v.strip()} or set(EXPECTED_CLASSES)
        boxes=results[0].boxes
        if boxes is not None:
            for box in boxes:
                cls=int(box.cls.item())
                name=str(results[0].names[cls])
                if name not in allowed or name not in EXPECTED_CLASSES:
                    continue
                coords=[int(v) for v in box.xyxy[0].tolist()]
                items.append(dict(class_name=name,confidence=round(float(box.conf.item()),5),bbox=coords,
                                  tracking_id=int(box.id.item()) if track and box.id is not None else -1))
        return items


def annotate(image, items, counter=None):
    image=image.copy()
    d=ImageDraw.Draw(image)
    w,h=image.size
    if counter:
        x1,y1,x2,y2=counter.options.roi
        d.rectangle((x1*w,y1*h,x2*w,y2*h),outline="#e9bd51",width=2)
        x=counter.options.line*w
        d.line((x,0,x,h),fill="#e9bd51",width=2)
    for item in items:
        a,b,c,e=item["bbox"]
        ident=item["tracking_id"]
        label=f'{item["class_name"]} {item["confidence"]:.0%}' + (f" #{ident}" if ident>=0 else "")
        d.rectangle((a,b,c,e),outline="#31d890",width=max(2,w//320))
        y=max(0,b-17)
        d.rectangle((a,y,a+max(90,len(label)*7),y+17),fill="#125340")
        d.text((a+3,y+2),label,fill="white")
        if counter and ident in counter.trails and len(counter.trails[ident])>1:
            d.line(list(counter.trails[ident]),fill="#31d890",width=2)
    return image
