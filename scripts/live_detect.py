"""
Detect accidents live from a camera (webcam, IP/RTSP stream) or a video file, and send each detection to the
officer dashboard as an alert with a snapshot and a short clip.

Run from the repo root with the .venv active (needs: pip install ultralytics pymongo imageio-ffmpeg):
    python scripts/live_detect.py --source 0 --show                      # laptop webcam, preview window (q = quit)
    python scripts/live_detect.py --source rtsp://user:pass@192.168.1.20/stream1 --camera "Gate cam" --location "Ring Road"
    python scripts/live_detect.py --source D:\\videos\\crash.mp4 --show  # test the whole chain on a video file
    python scripts/live_detect.py --source 0 --dry-run                   # print detections, save nothing
    python scripts/live_detect.py --clear                                # remove the alerts this script created

How it works: YOLO + ByteTrack follow the road users, the same rules as the TAD evaluation (accident_rules.py)
run every few seconds on the last --window seconds of tracks, and a new detection becomes an alert.
The clip holds the 5 seconds before the contact and about 2 seconds after it, because the rules need a moment
of footage after the contact to see the sudden stop.
Use the same --model and a similar --sample-fps as scripts/run_tracking.py, so the rules see data like the
data they were tuned on.
"""
import argparse
import csv
import subprocess
import sys
import tempfile
import time
import uuid
from collections import deque
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "app"))  # accident_rules.py lives here
from accident_rules import CLS_NAME, Params, analyze, incidents  # noqa: E402
from severity import FireSmokeDetector, assess  # noqa: E402
from app.alert_docs import new_alert_doc  # noqa: E402

SOURCE = "live-camera"
CLASSES = [0, 1, 2, 3, 5, 7]  # person, bicycle, car, motorcycle, bus, truck
CLIP_BEFORE_S = 5
BUFFER_S = 14          # how many seconds of video are kept in memory for snapshots and clips
BUFFER_WIDTH = 960
HEADER = ["frame", "t_s", "track_id", "cls", "x1", "y1", "x2", "y2"]

parser = argparse.ArgumentParser()
parser.add_argument("--source", default="0", help="0 = first webcam, an rtsp/http URL, or a video file")
parser.add_argument("--model", default="yolov8n.pt", help="use the same weights as run_tracking.py")
parser.add_argument("--conf", type=float, default=0.3)
parser.add_argument("--threshold", type=float, default=0.35, help="alert threshold on the rule score (0-1)")
parser.add_argument("--sample-fps", type=float, default=5.0, help="frames per second sent to the detector")
parser.add_argument("--window", type=float, default=30.0, help="seconds of tracks the rules look at")
parser.add_argument("--check-every", type=float, default=1.0, help="seconds between rule checks")
parser.add_argument("--fire-model", default=None, help="YOLO weights trained on fire/smoke (optional)")
parser.add_argument("--camera", default="Live camera")
parser.add_argument("--location", default="Live camera")
parser.add_argument("--evidence-dir", default=str(BACKEND / "uploads" / "evidence"))
parser.add_argument("--mongo-url", default="mongodb://localhost:27017")
parser.add_argument("--db", default="dristiroad")
parser.add_argument("--show", action="store_true", help="show a preview window")
parser.add_argument("--dry-run", action="store_true")
parser.add_argument("--clear", action="store_true")
args = parser.parse_args()

EVIDENCE = Path(args.evidence_dir)


def collection():
    from pymongo import MongoClient

    return MongoClient(args.mongo_url, serverSelectionTimeoutMS=5000)[args.db].alerts


def clear():
    alerts = collection()
    for d in alerts.find({"source": SOURCE}, {"snapshot": 1}):
        if d.get("snapshot"):
            (EVIDENCE / d["snapshot"]).unlink(missing_ok=True)
            (EVIDENCE / d["snapshot"]).with_suffix(".mp4").unlink(missing_ok=True)
    print(alerts.delete_many({"source": SOURCE}).deleted_count, "live alerts removed")


def open_source(src):
    if src.isdigit():
        for backend in (cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY):  # Windows cameras work with different ones
            cap = cv2.VideoCapture(int(src), backend)
            if cap.isOpened():
                return cap, False
            cap.release()
        return cv2.VideoCapture(int(src)), False
    return cv2.VideoCapture(src), Path(src).exists()


def make_snapshot(item, rows, ids, name):
    _, frame_no, jpg, scale = item
    img = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
    for r in rows:
        if r[0] == frame_no and r[2] in ids:
            x1, y1, x2, y2 = (int(v * scale) for v in r[4:8])
            cv2.rectangle(img, (x1, y1), (x2, y2), (80, 80, 255), 3)
            cv2.putText(img, CLS_NAME.get(r[3], "?"), (x1, max(18, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX,
                        0.7, (80, 80, 255), 2, cv2.LINE_AA)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(EVIDENCE / name), img, [cv2.IMWRITE_JPEG_QUALITY, 85])


def make_clip(frames, name):
    if len(frames) < 2:
        return
    out = (EVIDENCE / name).with_suffix(".mp4")
    fps = max(1.0, (len(frames) - 1) / max(frames[-1][0] - frames[0][0], 1e-3))
    cmd = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
        "-f", "image2pipe", "-framerate", f"{fps:.2f}", "-vcodec", "mjpeg", "-i", "-",
        "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-an", "-movflags", "+faststart", str(out),
    ]
    result = subprocess.run(cmd, input=b"".join(f[2] for f in frames), capture_output=True)
    if result.returncode != 0:
        out.unlink(missing_ok=True)
        print("  warning: could not make the clip:", result.stderr.decode(errors="ignore")[:300])


def main():
    if args.clear:
        clear()
        return

    from ultralytics import YOLO  # imported here so --clear works without loading the model

    cap, is_file = open_source(args.source)
    if not cap.isOpened():
        raise SystemExit(
            f"Could not open the video source: {args.source}\n"
            "Check: Windows Settings > Privacy & security > Camera (allow desktop apps), close other apps using "
            "the camera (Zoom, Teams, browser tabs), and try --source 1."
        )
    file_fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    model = YOLO(args.model)
    p = replace(Params(), window_s=Params().window_s)
    alerts = None if args.dry_run else collection()
    fire_detector = FireSmokeDetector(args.fire_model) if args.fire_model else None

    rows = deque()      # (frame, t, track_id, cls, x1, y1, x2, y2) of the last --window seconds
    buf = deque()       # (t, frame_no, jpeg bytes, scale) of the last BUFFER_S seconds
    alerted = []        # first-contact times that already became alerts
    t0 = time.monotonic()
    frame_no, last_sample, last_check, last_status, failures = -1, -1e9, 0.0, 0.0, 0
    print(f"Watching {args.source} (threshold {args.threshold}). Press Ctrl+C to stop.")

    def check(now):
        if len(rows) < 8:
            return
        with tempfile.NamedTemporaryFile("w", suffix=".csv", newline="", delete=False, encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(HEADER)
            w.writerows(rows)
            path = f.name
        try:
            handle(path, now)
        finally:
            Path(path).unlink(missing_ok=True)

    def handle(path, now):
        events = analyze(path, p)
        for e in incidents(events, args.threshold, p.merge_gap_s):
            if now - e.t_s < p.window_s + 0.5:
                continue  # wait until there is footage after the contact to judge the motion
            if any(abs(e.t_s - a) <= p.merge_gap_s + 1 for a in alerted):
                continue
            alerted.append(e.t_s)
            objects = [CLS_NAME.get(e.cls_a, "Object"), CLS_NAME.get(e.cls_b, "Object")]
            fire = 0.0
            if fire_detector is not None:
                after = [x for x in buf if x[0] >= e.t_s]
                picked = after[:: max(1, len(after) // 5)][:5]
                fire = fire_detector.score([cv2.imdecode(np.frombuffer(x[2], np.uint8), cv2.IMREAD_COLOR) for x in picked])
            sev = assess(path, e, p, fire)
            print(f"ACCIDENT  t={e.t_s:.1f}s  score={e.score:.2f}  {objects[0]} + {objects[1]}  "
                  f"severity {sev.score} ({sev.level}), {sev.crash_type}  {sev.factors}")
            if args.dry_run or not buf:
                continue

            name = f"{SOURCE}_{uuid.uuid4().hex[:10]}.jpg"
            item = min(buf, key=lambda x: abs(x[0] - e.t_s))
            make_snapshot(item, rows, {e.track_a, e.track_b}, name)
            make_clip([x for x in buf if e.t_s - CLIP_BEFORE_S <= x[0] <= now], name)

            doc = new_alert_doc(
                camera_name=args.camera, location=args.location,
                occurred_at=datetime.now(timezone.utc) - timedelta(seconds=now - e.t_s),
                video_time_s=e.t_s, frame=e.frame, confidence=min(1.0, e.score),
                objects=objects, snapshot=name, sample=False,
            )
            doc["source"], doc["source_video"] = SOURCE, str(args.source)
            doc["severity"], doc["severity_level"] = sev.score, sev.level
            doc["severity_factors"], doc["crash_type"] = sev.factors, sev.crash_type
            alerts.insert_one(doc)
            print("  alert saved. Press Refresh on the officer dashboard.")

    try:
        while True:
            ok, img = cap.read()
            if not ok:
                if is_file:
                    print("End of video.")
                    break
                failures += 1
                if failures > 30:
                    print("The camera stopped sending frames.")
                    break
                time.sleep(0.2)
                continue
            failures = 0
            frame_no += 1
            t = frame_no / file_fps if is_file else time.monotonic() - t0

            scale = img.shape[1] / BUFFER_WIDTH if img.shape[1] > BUFFER_WIDTH else 1.0
            small = cv2.resize(img, (int(img.shape[1] / scale), int(img.shape[0] / scale))) if scale > 1 else img
            okj, jpg = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 80])
            if okj:
                buf.append((t, frame_no, jpg.tobytes(), scale))
            while buf and buf[0][0] < t - BUFFER_S:
                buf.popleft()

            shown = img
            if t - last_sample >= 1.0 / args.sample_fps:
                last_sample = t
                res = model.track(img, persist=True, tracker="bytetrack.yaml", classes=CLASSES,
                                  conf=args.conf, verbose=False)[0]
                if res.boxes is not None and res.boxes.id is not None:
                    for box, tid, cls in zip(res.boxes.xyxy.tolist(), res.boxes.id.int().tolist(),
                                             res.boxes.cls.int().tolist()):
                        rows.append((frame_no, round(t, 3), tid, cls, *[round(v, 1) for v in box]))
                while rows and rows[0][1] < t - args.window:
                    rows.popleft()
                if args.show:
                    shown = res.plot()

            if t - last_check >= args.check_every:
                last_check = t
                check(t)

            if t - last_status >= 10:
                last_status = t
                print(f"[{t:.0f}s] running, {len({r[2] for r in rows})} road users tracked in the last {args.window:.0f}s")

            if args.show:
                cv2.imshow("DristiRoad live (q = quit)", shown)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    print("Quit.")
                    break
    except KeyboardInterrupt:
        print("Stopped.")
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()