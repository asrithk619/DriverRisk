import json
import os
import tempfile
import uuid
from pathlib import Path

import cv2
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from .store import Store

ROOT = Path(__file__).resolve().parents[1]
app = FastAPI(title="Driver Risk Alert System")
if os.getenv("RISK_BUCKET"):
    from .cloud import CloudStore

    store = CloudStore()
else:
    store = Store()


@app.post("/api/jobs", status_code=202)
def submit(
    video: UploadFile = File(...), meters_per_pixel: float = Form(..., gt=0, le=10)
):
    key = uuid.uuid4()
    # Write to a private temporary file before making a job visible to the worker.
    with tempfile.NamedTemporaryFile(dir=store.root, suffix=".mp4", delete=False) as f:
        path = Path(f.name)
    try:
        with path.open("wb") as f:
            while chunk := video.file.read(1024 * 1024):
                f.write(chunk)
                if f.tell() > 64 * 1024 * 1024:
                    raise HTTPException(413, "Maximum upload is 64 MiB")
        cap = cv2.VideoCapture(str(path))
        try:
            if not cap.isOpened() or cap.get(cv2.CAP_PROP_FRAME_COUNT) < 1:
                raise HTTPException(422, "Upload a readable video file")
        finally:
            cap.release()
        store.submit(
            key, Path(video.filename or "Recording").name, meters_per_pixel, path
        )
        return {"id": str(key), "status": "queued"}
    finally:
        path.unlink(missing_ok=True)


def lookup(key, with_result=False):
    job = store.get(key, with_result)
    if not job:
        raise HTTPException(404, "Unknown job")
    return job


@app.get("/api/jobs/{key}")
def status(key: uuid.UUID):
    job = lookup(key)
    return {k: job[k] for k in ("id", "status", "name", "error")}


@app.get("/api/jobs/{key}/events")
def events(key: uuid.UUID):
    job = lookup(key, with_result=True)
    if job["status"] != "complete":
        raise HTTPException(409, "Analysis is " + job["status"])
    return json.loads(job["result"])


@app.get("/api/jobs/{key}/video")
def video(key: uuid.UUID):
    lookup(key)
    if hasattr(store, "video_url"):
        return RedirectResponse(store.video_url(key))
    return FileResponse(store.video(key), media_type="video/mp4")


@app.get("/api/demo/{asset}")
def demo(asset: str):
    files = {"video": "dresden.mp4", "events": "dresden-results.json"}
    if asset not in files:
        raise HTTPException(404)
    return FileResponse(ROOT / "samples" / files[asset])


if (ROOT / "frontend/dist").is_dir():
    app.mount(
        "/", StaticFiles(directory=ROOT / "frontend/dist", html=True), name="review"
    )
