"""Loopback-only FastAPI server for the enhanced monitor and dashboard."""
from __future__ import annotations

import asyncio
import base64
import logging
import os
import re
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from wildlife.core import (DATA, ROOT, MAX_IMAGE, MAX_VIDEO, WEIGHTS, Options, Store, Engine,
                           CounterState, AlertRules, decode_image, jpeg_bytes, annotate)
from PIL import Image

log = logging.getLogger("wildlife")
VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm"}


class CameraRequest(BaseModel):
    index: int = Field(0, ge=0, le=15)
    configured_rtsp: bool = False


def inference_error(exc):
    while exc.__cause__ is not None:
        exc = exc.__cause__
    if isinstance(exc, ModuleNotFoundError):
        return f"Missing Python package {exc.name}. Run setup_windows.bat and restart."
    if "CUDA" in str(exc) or "out of memory" in str(exc).lower():
        return "GPU error. Choose cpu in Settings and restart detection."
    if "checkpoint" in str(exc).lower():
        return "Verify yolov8s.pt using diagnose.bat."
    return f"Detection failed ({type(exc).__name__}). Run diagnose.bat and check the server terminal."


class Monitor:
    def __init__(self, store, engine):
        self.store, self.engine = store, engine
        self.busy = threading.Lock()
        self.state_lock = threading.Lock()
        self.active = None
        self.cancel = None

    def image(self, raw, source, opts):
        frame = decode_image(raw)
        if not self.busy.acquire(blocking=False):
            raise HTTPException(409,"Another inference session is running.")
        sid = None
        try:
            sid = self.store.session(source,"image",opts,"running")
            start = time.perf_counter()
            items = self.engine.infer(frame,opts)
            latency = (time.perf_counter()-start)*1000
            rendered = annotate(frame,items)
            preview = self.store.snapshot(rendered)
            self.store.record(sid,source,items,preview)
            for rule,msg,severity in AlertRules(opts).evaluate(items):
                self.store.alert(sid,rule,msg,preview,severity)
            summary = {"preview":preview,"items":items,"current":len(items),"latency_ms":round(latency,2)}
            self.store.update(sid,"completed",summary)
            return {"id":sid,**summary}
        except Exception as exc:
            if sid:
                self.store.update(sid,"failed",{"error":"Inference failed. Verify dependencies, model and device."})
            log.exception("Image inference failed")
            raise HTTPException(503,inference_error(exc))
        finally:
            self.busy.release()

    def start(self, source, label, kind, opts, cleanup=None):
        if not self.busy.acquire(blocking=False):
            if cleanup:
                cleanup.unlink(missing_ok=True)
            raise HTTPException(409,"Another inference session is running.")
        try:
            sid=self.store.session(label,kind,opts)
            cancel=threading.Event()
            with self.state_lock:
                self.active,self.cancel=sid,cancel
            thread=threading.Thread(target=self.run,args=(sid,source,label,kind,opts,cancel,cleanup),daemon=True)
            thread.start()
            return {"id":sid,"status":"queued"}
        except Exception:
            self.busy.release()
            if cleanup:
                cleanup.unlink(missing_ok=True)
            raise

    def stop(self,sid):
        with self.state_lock:
            if self.active!=sid or self.cancel is None:
                return False
            self.cancel.set()
            return True

    def run(self,sid,source,label,kind,opts,cancel,cleanup):
        cap=writer=None
        counters=CounterState(opts)
        rules=AlertRules(opts)
        summary={}
        status="failed"
        frame_no=processed=0
        preview_name=f"{sid}.jpg"
        export_name=f"{sid}.mp4"
        start=time.perf_counter()
        last_update=0.
        try:
            import cv2
            import numpy as np
            self.engine.reset()
            cap=cv2.VideoCapture(source)
            if isinstance(source,int) and os.name=="nt" and not cap.isOpened():
                cap.release()
                cap=cv2.VideoCapture(source,cv2.CAP_DSHOW)
            if not cap.isOpened():
                raise RuntimeError("Cannot open source")
            total=int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) if kind=="video" else 0
            source_fps=cap.get(cv2.CAP_PROP_FPS)
            if not 1<=source_fps<=240:
                source_fps=25.
            self.store.update(sid,"running",{"processed_frames":0,"progress":0 if total else None})
            while not cancel.is_set():
                ok,frame=cap.read()
                if not ok or frame is None:
                    if kind=="live" and not cancel.is_set():
                        raise RuntimeError("Camera disconnected")
                    break
                frame_no+=1
                if (frame_no-1)%opts.frame_skip:
                    continue
                image=Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
                t=time.perf_counter()
                items=self.engine.infer(image,opts,track=True)
                latency=(time.perf_counter()-t)*1000
                fresh,entered=counters.update(items,*image.size)
                rendered=annotate(image,items,counters)
                triggered=rules.evaluate(items,entered)
                if fresh or triggered:
                    snapshot=self.store.snapshot(rendered)
                    self.store.record(sid,label,fresh,snapshot)
                    for rule,msg,level in triggered:
                        self.store.alert(sid,rule,msg,snapshot,level)
                processed+=1
                if kind=="video":
                    if writer is None:
                        writer=cv2.VideoWriter(str(self.store.assets/export_name),cv2.VideoWriter_fourcc(*"mp4v"),
                                               source_fps/opts.frame_skip,image.size)
                        if not writer.isOpened():
                            writer.release()
                            writer=False
                    if writer:
                        writer.write(cv2.cvtColor(np.asarray(rendered),cv2.COLOR_RGB2BGR))
                summary={**counters.summary(),"processed_frames":processed,"source_frames":frame_no,
                         "progress":min(100,round(frame_no/total*100,1)) if total else None,
                         "fps":round(processed/max(time.perf_counter()-start,.001),2),
                         "latency_ms":round(latency,2),"items":items,"preview":preview_name}
                if writer:
                    summary["export"]=export_name
                now=time.monotonic()
                if processed==1 or now-last_update>=.3:
                    self.write_preview(preview_name,rendered)
                    self.store.update(sid,"running",summary)
                    last_update=now
            if processed:
                self.write_preview(preview_name,rendered)
            status="cancelled" if cancel.is_set() else "completed" if processed else "failed"
            if status=="failed":
                summary["error"]="Source contained no decodable frames."
            if status=="completed" and kind=="video":
                summary["progress"]=100
            if kind=="video" and not writer and processed:
                summary["export_error"]="MP4 encoder unavailable."
        except Exception as exc:
            log.exception("Monitoring session %s failed",sid)
            summary["error"]="Check camera index, permissions or video format." if str(exc) in ("Cannot open source","Camera disconnected") else inference_error(exc)
            status="failed"
        finally:
            if cap is not None:
                cap.release()
            if writer:
                writer.release()
            if cleanup:
                cleanup.unlink(missing_ok=True)
            try:
                self.store.update(sid,status,summary)
            finally:
                with self.state_lock:
                    self.active,self.cancel=None,None
                self.busy.release()

    def write_preview(self,name,image):
        dest=self.store.assets/name
        tmp=dest.with_suffix(".tmp")
        tmp.write_bytes(jpeg_bytes(image))
        tmp.replace(dest)


def create_app(data_dir=DATA, engine=None, testing=False):
    store=Store(data_dir)
    monitor=Monitor(store,engine or Engine())
    app=FastAPI(title="Wildlife Monitor API",version="2.0.0")
    app.state.monitor=monitor
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=["127.0.0.1","localhost","[::1]"]+(["testserver"] if testing else []))

    @app.middleware("http")
    async def local_only(request:Request,call_next):
        # Same-origin browser writes only; no arbitrary CORS. Local CLI calls allowed.
        origin=request.headers.get("origin")
        if origin and urlsplit(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail":"Cross-origin request blocked."},status_code=403)
        if request.method in {"POST","PUT","PATCH","DELETE"} and request.headers.get("sec-fetch-site")=="cross-site":
            return JSONResponse({"detail":"Cross-site request blocked."},status_code=403)
        size=request.headers.get("content-length")
        if size:
            try:
                if int(size)>MAX_VIDEO+1024*1024:
                    return JSONResponse({"detail":"Upload exceeds maximum size."},status_code=413)
            except ValueError:
                return JSONResponse({"detail":"Invalid content length."},status_code=400)
        return await call_next(request)

    @app.get("/health")
    def health():
        return {"status":"ok","model":monitor.engine.status(),"busy":monitor.busy.locked(),"active_session":monitor.active}

    @app.get("/models")
    def models():
        return {"items":[monitor.engine.status()]}

    @app.get("/classes")
    def classes():
        m=monitor.engine.status()
        from wildlife.core import EXPECTED_CLASSES
        return {"items":[n for n in m["class_names"] if n in EXPECTED_CLASSES] if m["loaded"] else [],
                "expected":list(EXPECTED_CLASSES),"verified":m["loaded"]}

    @app.get("/model/metrics")
    def metrics():
        path=ROOT/"reports"/"metrics.json"
        if not path.is_file():
            return {"status":"not_evaluated","reason":"No independent labeled evaluation dataset supplied."}
        import json
        return json.loads(path.read_text(encoding="utf8"))

    @app.get("/settings")
    def settings():
        return store.options()

    @app.put("/settings")
    def set_settings(options:Options):
        store.save_options(options)
        return options

    @app.get("/detections")
    def detections(species:str="",source:str="",min_confidence:float=Query(0,ge=0,le=1),
                   limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0)):
        return store.history(species,min_confidence,source,limit,offset)

    @app.get("/analytics")
    def analytics():
        return store.analytics()

    @app.get("/alerts")
    def alerts(limit:int=Query(100,ge=1,le=200),offset:int=Query(0,ge=0)):
        return store.alerts(limit,offset)

    @app.get("/sessions")
    def sessions():
        return {"items":store.sessions()}

    @app.get("/sessions/{sid}")
    def session(sid:str):
        row=store.get_session(sid)
        if not row:
            raise HTTPException(404,"Session not found.")
        return row

    @app.post("/sessions/{sid}/cancel")
    def cancel(sid:str):
        if not monitor.stop(sid):
            raise HTTPException(409,"Session is not active.")
        return {"status":"cancellation_requested"}

    @app.get("/asset/{filename}")
    def asset(filename:str):
        if not re.fullmatch(r"[a-f0-9]{32}\.(jpg|mp4)",filename):
            raise HTTPException(404,"Asset not found.")
        f=store.assets/filename
        if not f.is_file():
            raise HTTPException(404,"Asset not found.")
        # Do not expose a partially written video export.
        if f.suffix==".mp4":
            job=store.get_session(f.stem)
            if not job or job["status"] in {"running","queued"}:
                raise HTTPException(409,"Video is still being generated.")
        return FileResponse(f,headers={"Cache-Control":"no-store"},media_type="image/jpeg" if f.suffix==".jpg" else "video/mp4")

    @app.post("/detect/frame")
    def browser_frame(file:UploadFile=File(...)):
        raw=file.file.read(MAX_IMAGE+1)
        if len(raw)>MAX_IMAGE:
            raise HTTPException(413,"Frame exceeds 15 MiB.")
        try:
            frame=decode_image(raw)
        except ValueError as exc:
            raise HTTPException(400,str(exc))
        if not monitor.busy.acquire(blocking=False):
            raise HTTPException(409,"Stop the active tracking job first, then reopen the camera.")
        try:
            items=monitor.engine.infer(frame,store.options())
            return {"items":items,"jpeg":base64.b64encode(jpeg_bytes(annotate(frame,items))).decode("ascii")}
        except Exception as exc:
            log.exception("Browser frame inference failed")
            raise HTTPException(503,inference_error(exc))
        finally:
            monitor.busy.release()

    @app.post("/detect/image")
    async def image(file:UploadFile=File(...)):
        try:
            raw=await file.read(MAX_IMAGE+1)
            if len(raw)>MAX_IMAGE:
                raise HTTPException(413,"Image exceeds 15 MiB.")
            source=Path((file.filename or "image").replace("\\","/")).name[:120]
            try:
                return await asyncio.to_thread(monitor.image,raw,source,store.options())
            except ValueError as exc:
                raise HTTPException(400,str(exc))
        finally:
            await file.close()

    @app.post("/detect/video",status_code=202)
    async def video(file:UploadFile=File(...)):
        import uuid
        name=Path((file.filename or "video").replace("\\","/")).name[:120]
        ext=Path(name).suffix.lower()
        if ext not in VIDEO_EXTENSIONS:
            await file.close()
            raise HTTPException(415,"Unsupported video extension.")
        target=store.incoming/(uuid.uuid4().hex+ext)
        try:
            total=0
            with target.open("wb") as f:
                while chunk:=await file.read(1024*1024):
                    total+=len(chunk)
                    if total>MAX_VIDEO:
                        raise HTTPException(413,"Video exceeds 256 MiB.")
                    f.write(chunk)
            if not total:
                raise HTTPException(400,"Empty video.")
            # Actual content validation is performed by the decoder in the worker.
            return monitor.start(str(target),name,"video",store.options(),target)
        except Exception:
            target.unlink(missing_ok=True)
            raise
        finally:
            await file.close()

    @app.post("/detect/live",status_code=202)
    def live(camera:CameraRequest):
        source=camera.index
        label=f"Camera {source}"
        if camera.configured_rtsp:
            source=os.getenv("WILDLIFE_RTSP_URL","")
            if not source.startswith(("rtsp://","rtsps://")):
                raise HTTPException(400,"No RTSP source is configured on this machine.")
            label="Configured RTSP camera"
        return monitor.start(source,label,"live",store.options())

    @app.get("/export.csv")
    def export():
        return Response(store.export(),media_type="text/csv",headers={"Content-Disposition":'attachment; filename="detections.csv"'})

    @app.delete("/retention")
    def retention(days:int=Query(30,ge=1,le=3650)):
        if not monitor.busy.acquire(blocking=False):
            raise HTTPException(409,"Stop inference before pruning history.")
        try:
            return {"deleted_sessions":store.prune(days)}
        finally:
            monitor.busy.release()

    app.mount("/",StaticFiles(directory=ROOT/"web",html=True),name="dashboard")
    return app


app=create_app()
