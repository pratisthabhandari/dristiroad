"""
Uploader endpoints: send accident videos for analysis, and start / stop a live camera.

    POST /api/uploads/videos   one or more video files (+ camera name, location) -> jobs
    GET  /api/uploads/jobs     the jobs of the logged-in uploader (staff see all)
    POST /api/live/start       start live detection on a camera (0 = webcam, or an rtsp:// address)
    POST /api/live/{id}/stop   stop that live detection
    GET  /api/live             the live sessions of the logged-in uploader (staff see all)
    GET  /api/live/{id}/stream the camera picture (a stream of JPEG frames, for the page preview)
"""
import asyncio
import subprocess
import sys
import uuid
from pathlib import Path

import jwt
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pymongo import ReturnDocument

from ..security import decode_access_token

from ..config import settings
from ..database import get_db
from ..deps import get_current_user, require_roles
from ..models import utcnow
from ..schemas import JobOut, LiveOut, LiveStartIn, job_out, live_out
from ..video_jobs import run_job

router = APIRouter()       # mounted at /api/uploads
live_router = APIRouter()  # mounted at /api/live
uploader_only = require_roles("uploader", "superadmin")
VIDEO_EXT = {".mp4", ".avi", ".mov", ".mkv", ".m4v", ".webm"}
CHUNK = 1024 * 1024


def _oid(job_id: str) -> ObjectId:
    try:
        return ObjectId(job_id)
    except (InvalidId, TypeError):
        raise HTTPException(404, "Not found.")


@router.post("/videos", response_model=list[JobOut])
async def upload_videos(
    files: list[UploadFile] = File(...),
    camera_name: str = Form("Uploaded video"),
    location: str = Form("Uploaded footage"),
    db=Depends(get_db),
    user: dict = Depends(uploader_only),
):
    if not files:
        raise HTTPException(422, "Choose at least one video.")
    videos_dir = Path(settings.upload_dir) / "videos"
    videos_dir.mkdir(parents=True, exist_ok=True)
    limit = settings.max_video_mb * 1024 * 1024

    jobs = []
    for f in files:
        ext = Path(f.filename or "").suffix.lower()
        if ext not in VIDEO_EXT:
            raise HTTPException(422, f"{f.filename or 'That file'} is not a video the system can read.")

        stored = f"{uuid.uuid4().hex}{ext}"
        size = 0
        try:
            with open(videos_dir / stored, "wb") as out:
                while chunk := await f.read(CHUNK):
                    size += len(chunk)
                    if size > limit:
                        raise HTTPException(413, f"{f.filename} is larger than {settings.max_video_mb} MB.")
                    out.write(chunk)
        except HTTPException:
            (videos_dir / stored).unlink(missing_ok=True)
            raise
        finally:
            await f.close()

        doc = {
            "uploader_id": user["_id"],
            "uploader_name": user["name"],
            "filename": f.filename or stored,
            "stored_name": stored,
            "camera_name": camera_name.strip() or "Uploaded video",
            "location": location.strip() or "Uploaded footage",
            "size_bytes": size,
            "status": "queued",
            "progress": 0,
            "alert_count": None,
            "duration_s": None,
            "error": None,
            "created_at": utcnow(),
            "started_at": None,
            "finished_at": None,
        }
        result = await db.video_jobs.insert_one(doc)
        doc["_id"] = result.inserted_id
        jobs.append(doc)
        # the detection runs in a thread, so the upload answer comes back at once
        asyncio.get_running_loop().run_in_executor(None, run_job, str(result.inserted_id))

    return [job_out(d) for d in jobs]


@router.get("/jobs", response_model=list[JobOut])
async def list_jobs(db=Depends(get_db), user: dict = Depends(get_current_user)):
    query = {} if user.get("role") in ("officer", "superadmin") else {"uploader_id": user["_id"]}
    docs = await db.video_jobs.find(query).sort("created_at", -1).to_list(length=50)
    return [job_out(d) for d in docs]


# ---------- live camera ----------
PROCESSES: dict[str, subprocess.Popen] = {}  # running detection, by session id


@live_router.post("/start", response_model=LiveOut)
async def start_live(body: LiveStartIn, db=Depends(get_db), user: dict = Depends(uploader_only)):
    source = body.source.strip()
    if not source:
        raise HTTPException(422, "Enter a camera number (0 for the webcam) or a stream address.")
    running = await db.live_sessions.count_documents({"status": "running", "uploader_id": user["_id"]})
    if running:
        raise HTTPException(409, "A camera is already running for you. Stop it first.")

    script = Path(__file__).resolve().parents[3] / "scripts" / "live_detect.py"
    if not script.is_file():
        raise HTTPException(500, "The live detection script was not found.")

    doc = {
        "uploader_id": user["_id"],
        "uploader_name": user["name"],
        "source": source,
        "camera_name": body.camera_name.strip() or "Live camera",
        "location": body.location.strip() or "Camera location",
        "status": "running",
        "alert_count": 0,
        "error": None,
        "started_at": utcnow(),
        "stopped_at": None,
    }
    result = await db.live_sessions.insert_one(doc)
    # full paths: the script runs from its own folder, so a short path would land in the wrong place
    frames_dir = (Path(settings.upload_dir) / "live" / str(result.inserted_id)).resolve()
    frames_dir.mkdir(parents=True, exist_ok=True)
    evidence_dir = (Path(settings.upload_dir) / "evidence").resolve()
    args = [sys.executable, str(script), "--source", source, "--camera", doc["camera_name"],
            "--location", doc["location"], "--mongo-url", settings.mongodb_url, "--db", settings.mongodb_db,
            "--evidence-dir", str(evidence_dir),
            "--frames-dir", str(frames_dir)]
    if body.show:
        args.append("--show")
    try:
        PROCESSES[str(result.inserted_id)] = subprocess.Popen(args, cwd=str(script.parent))
    except Exception as err:
        await db.live_sessions.update_one({"_id": result.inserted_id}, {
            "$set": {"status": "failed", "error": str(err)[:300], "stopped_at": utcnow()}})
        raise HTTPException(500, "Could not start the live detection process.")

    doc["_id"] = result.inserted_id
    return live_out(doc)


@live_router.get("", response_model=list[LiveOut])
async def list_live(db=Depends(get_db), user: dict = Depends(get_current_user)):
    query = {} if user.get("role") in ("officer", "superadmin") else {"uploader_id": user["_id"]}
    docs = await db.live_sessions.find(query).sort("started_at", -1).to_list(length=20)
    out = []
    for d in docs:
        proc = PROCESSES.get(str(d["_id"]))
        if d["status"] == "running" and proc is not None and proc.poll() is not None:
            # the script ended on its own (camera lost, or the window was closed)
            d["stopped_at"] = utcnow()
            await db.live_sessions.update_one({"_id": d["_id"]}, {
                "$set": {"status": "stopped", "stopped_at": d["stopped_at"]}})
            d["status"] = "stopped"
        out.append(live_out(d))
    return out


# ---------- camera preview in the page ----------
async def _live_for_viewer(session_id: str, token: str, db) -> dict:
    """Check the login token from the address line (a browser image tag cannot send a header)."""
    unauthorized = HTTPException(401, "Not authenticated.")
    try:
        user_id = ObjectId(decode_access_token(token)["sub"])
    except (jwt.PyJWTError, KeyError, InvalidId, TypeError):
        raise unauthorized
    user = await db.users.find_one({"_id": user_id})
    if user is None or user["status"] != "approved":
        raise unauthorized
    doc = await db.live_sessions.find_one({"_id": _oid(session_id)})
    if doc is None:
        raise HTTPException(404, "Live session not found.")
    if user.get("role") not in ("officer", "superadmin") and doc["uploader_id"] != user["_id"]:
        raise HTTPException(403, "You do not have access to this camera.")
    return doc


def _frame_path(session_id: str) -> Path:
    return Path(settings.upload_dir) / "live" / session_id / "frame.jpg"


@live_router.get("/{session_id}/frame")
async def live_frame(session_id: str, token: str = Query(...), db=Depends(get_db)):
    await _live_for_viewer(session_id, token, db)
    path = _frame_path(session_id)
    if not path.is_file():
        raise HTTPException(404, "The camera has not sent a picture yet.")
    return FileResponse(path, media_type="image/jpeg")


@live_router.get("/{session_id}/stream")
async def live_stream(session_id: str, token: str = Query(...), db=Depends(get_db)):
    await _live_for_viewer(session_id, token, db)
    path = _frame_path(session_id)

    async def frames():
        last, ticks = None, 0
        while True:
            ticks += 1
            if ticks % 20 == 0:  # about every 2 s, stop when the detection stops
                status = await db.live_sessions.find_one({"_id": _oid(session_id)}, {"status": 1})
                if status is None or status.get("status") != "running":
                    return
            try:
                mtime = path.stat().st_mtime
                if mtime != last:
                    data = path.read_bytes()
                    last = mtime
                    yield (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                           + str(len(data)).encode() + b"\r\n\r\n" + data + b"\r\n")
            except OSError:
                pass  # no picture yet, wait for the first one
            await asyncio.sleep(0.1)

    return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")


@live_router.post("/{session_id}/stop", response_model=LiveOut)
async def stop_live(session_id: str, db=Depends(get_db), user: dict = Depends(uploader_only)):
    oid = _oid(session_id)
    doc = await db.live_sessions.find_one({"_id": oid})
    if doc is None:
        raise HTTPException(404, "Live session not found.")
    proc = PROCESSES.pop(str(oid), None)
    if proc is not None and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
    updated = await db.live_sessions.find_one_and_update(
        {"_id": oid}, {"$set": {"status": "stopped", "stopped_at": utcnow()}},
        return_document=ReturnDocument.AFTER,
    )
    return live_out(updated)

