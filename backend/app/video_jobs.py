"""
Detect accidents in an uploaded video, in a background thread.

An uploader sends one or more videos. For each video a "video_jobs" document tracks the work
(queued -> processing -> done / failed). This module does the heavy part:

    track the road users (YOLO + ByteTrack, 5 frames per second)
    run the accident rules and keep the incidents above the threshold
    write a snapshot and a short H.264 clip for every incident
    insert one alert per incident, with the estimated severity

The rules and the severity code are the same ones the offline scripts use (scripts/accident_rules.py,
scripts/severity.py, scripts/clips.py), so the dashboard shows what the scripts would show.
"""
import csv
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import cv2
from bson import ObjectId
from pymongo import MongoClient

from .alert_docs import new_alert_doc
from .config import settings
from .models import utcnow

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from accident_rules import CLS_NAME, Params, analyze, incidents  # noqa: E402
from clips import cut_clip  # noqa: E402
from severity import assess, to_dict  # noqa: E402

CLASSES = [0, 1, 2, 3, 5, 7]  # person, bicycle, car, motorcycle, bus, truck
FIELDS = ["t_s", "frame", "track_id", "cls", "conf", "x1", "y1", "x2", "y2", "img_w", "img_h"]
MODEL_PATH = REPO / "yolo11n.pt"
TARGET_FPS = 5.0
THRESHOLD = 0.45      # tuned on the TAD val split in scripts/evaluate_rules.py
CLIP_BEFORE_S = 4.0   # seconds of video before the crash in the saved clip
CLIP_LENGTH_S = 10.0


def evidence_dir() -> Path:
    return Path(settings.upload_dir) / "evidence"


def _track(video: Path, csv_path: Path, on_progress) -> float:
    """Track the video and write one row per box. Returns the video length in seconds."""
    from ultralytics import YOLO

    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    cap.release()
    stride = max(1, round(fps / TARGET_FPS))
    model = YOLO(str(MODEL_PATH))
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        for i, r in enumerate(model.track(source=str(video), stream=True, tracker="bytetrack.yaml",
                                          vid_stride=stride, classes=CLASSES, conf=0.25, imgsz=640,
                                          device="cpu", verbose=False)):
            if i % 40 == 0 and total:
                on_progress(min(90, int(i * stride / max(total, 1) * 90)))
            if r.boxes is None or r.boxes.id is None:
                continue
            h, wd = r.orig_shape
            frame = i * stride
            for xyxy, tid, cls, conf in zip(r.boxes.xyxy.tolist(), r.boxes.id.tolist(),
                                            r.boxes.cls.tolist(), r.boxes.conf.tolist()):
                w.writerow([round(frame / fps, 3), frame, int(tid), int(cls), round(conf, 3),
                            *(round(v, 1) for v in xyxy), wd, h])
    return total / fps if fps else 0.0


def _boxes_at(track_file: Path, frame: int, ids: set) -> list:
    found = []
    with open(track_file, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if int(r["frame"]) == frame and int(r["track_id"]) in ids:
                found.append((int(r["cls"]), [float(r[k]) for k in ("x1", "y1", "x2", "y2")]))
    return found


def _snapshot(video: Path, track_file: Path, event, tag: str) -> str | None:
    cap = cv2.VideoCapture(str(video))
    cap.set(cv2.CAP_PROP_POS_FRAMES, event.frame)
    ok, img = cap.read()
    cap.release()
    if not ok:
        return None
    for cls, (x1, y1, x2, y2) in _boxes_at(track_file, event.frame, {event.track_a, event.track_b}):
        cv2.rectangle(img, (int(x1), int(y1)), (int(x2), int(y2)), (80, 80, 255), max(2, img.shape[1] // 400))
        cv2.putText(img, CLS_NAME.get(cls, "?"), (int(x1), max(18, int(y1) - 8)), cv2.FONT_HERSHEY_SIMPLEX,
                    max(0.6, img.shape[1] / 1600), (80, 80, 255), 2, cv2.LINE_AA)
    if img.shape[1] > 960:
        img = cv2.resize(img, (960, int(img.shape[0] * 960 / img.shape[1])))
    name = f"{tag}_{uuid.uuid4().hex[:10]}.jpg"
    evidence_dir().mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(evidence_dir() / name), img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return name


def run_job(job_id: str) -> None:
    """Process one uploaded video. Runs in a worker thread, so it uses its own MongoDB client."""
    client = MongoClient(settings.mongodb_url, serverSelectionTimeoutMS=5000)
    db = client[settings.mongodb_db]
    oid = ObjectId(job_id)
    job = db.video_jobs.find_one_and_update(
        {"_id": oid}, {"$set": {"status": "processing", "progress": 0, "started_at": utcnow()}},
        return_document=True,
    )
    if job is None:
        client.close()
        return

    video = Path(settings.upload_dir) / "videos" / job["stored_name"]
    track_file = Path(settings.upload_dir) / "videos" / f"{job['stored_name']}.tracks.csv"
    tag = "upload"

    def progress(p: int) -> None:
        db.video_jobs.update_one({"_id": oid}, {"$set": {"progress": p}})

    try:
        if not video.is_file():
            raise FileNotFoundError(f"the saved video is missing: {video.name}")

        duration = _track(video, track_file, progress)
        progress(92)

        p = Params()
        found = incidents(analyze(track_file, p), THRESHOLD, p.merge_gap_s)
        docs = []
        for e in found:
            sev = assess(track_file, e, p)
            snapshot = _snapshot(video, track_file, e, tag)
            clip = f"{tag}_{uuid.uuid4().hex[:10]}.mp4"
            try:
                cut_clip(video, e.t_s - CLIP_BEFORE_S, CLIP_LENGTH_S, evidence_dir() / clip)
            except Exception:  # the alert is still useful without the clip
                clip = None
            started = datetime.now(timezone.utc) - timedelta(seconds=max(0.0, duration - e.t_s))
            doc = new_alert_doc(
                camera_name=job["camera_name"], location=job["location"], occurred_at=started,
                video_time_s=e.t_s, frame=e.frame, confidence=min(1.0, e.score),
                objects=[CLS_NAME.get(e.cls_a, "Object"), CLS_NAME.get(e.cls_b, "Object")],
                snapshot=snapshot, clip=clip, severity=to_dict(sev),
            )
            doc.update({"source": "upload", "source_video": job["filename"],
                        "uploaded_by": job["uploader_id"]})
            docs.append(doc)

        if docs:
            db.alerts.insert_many(docs)
        db.video_jobs.update_one({"_id": oid}, {
            "$set": {"status": "done", "progress": 100, "alert_count": len(docs),
                     "duration_s": round(duration, 2), "finished_at": utcnow()}})
    except Exception as err:
        db.video_jobs.update_one({"_id": oid}, {
            "$set": {"status": "failed", "error": str(err)[:300], "finished_at": utcnow()}})
    finally:
        track_file.unlink(missing_ok=True)  # only the video and the evidence are kept
        client.close()
