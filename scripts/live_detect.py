"""
Live accident detection from a camera, with a short video clip and a snapshot saved with every alert.

  --source 0                          the laptop webcam (1, 2 ... for other cameras)
  --source "rtsp://user:pass@192.168.1.20:554/stream"   an IP / CCTV camera (use the address from its manual)
  --source "D:\\...\\video.mp4"          a recorded video, to rehearse without a camera (runs as fast as it can)

Run from the repo root with the .venv active (needs:  pip install pymongo imageio-ffmpeg):
    python scripts/live_detect.py --source 0 --show --dry-run      # try the camera, save nothing
    python scripts/live_detect.py --source 0 --camera "Cam 01" --location "Koteshwor, Ring Road" --show

How it works: frames are read continuously and a few seconds of them are kept in memory. About 5 times a second YOLO +
ByteTrack update the tracks, and the same rules as the offline test (accident_rules.py) look at the last 12 seconds.
When an accident is found the script waits a few seconds for the "after" footage, then saves a snapshot and an
H.264 clip (before + after) into backend/uploads/evidence and inserts an alert, so it shows up on the officer dashboard.
Press q in the video window (or Ctrl+C) to stop.
"""
import argparse
import os
import sys
import threading
import time
import uuid
from collections import deque
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import cv2

from accident_rules import CLS_NAME, Params, analyze_rows, incidents, video_score
from clips import encode_jpegs
from severity import assess_rows, to_dict

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.alert_docs import new_alert_doc  # noqa: E402  (same alert shape the API expects)

CLASSES = [0, 1, 2, 3, 5, 7]  # person, bicycle, car, motorcycle, bus, truck

parser = argparse.ArgumentParser()
parser.add_argument("--source", default="0")
parser.add_argument("--camera", default="Live camera")
parser.add_argument("--location", default="Camera location")
parser.add_argument("--model", default="yolo11n.pt")
parser.add_argument("--target-fps", type=float, default=5.0, help="detections per second")
parser.add_argument("--imgsz", type=int, default=640)
parser.add_argument("--conf", type=float, default=0.25)
parser.add_argument("--threshold", type=float, default=0.45)
parser.add_argument("--iomin", type=float)
parser.add_argument("--decel-drop", type=float)
parser.add_argument("--cooldown", type=float, default=30.0, help="seconds before the next alert may be raised")
parser.add_argument("--pre", type=float, default=4.0, help="seconds of clip before the accident")
parser.add_argument("--post", type=float, default=4.0, help="seconds of clip after the accident")
parser.add_argument("--window", type=float, default=12.0, help="seconds of tracks the rules look at")
parser.add_argument("--clip-fps", type=float, default=10.0)
parser.add_argument("--evidence-dir", default=str(Path(__file__).resolve().parents[1] / "backend" / "uploads" / "evidence"))
parser.add_argument("--mongo-url", default="mongodb://localhost:27017")
parser.add_argument("--db", default="dristiroad")
parser.add_argument("--show", action="store_true", help="show a live preview window")
parser.add_argument("--frames-dir", default=None,
                    help="write the preview picture to this folder, so a web page can show the camera")
parser.add_argument("--no-clip", action="store_true")
parser.add_argument("--dry-run", action="store_true", help="detect and print, but save nothing")
args = parser.parse_args()

EVIDENCE = Path(args.evidence_dir)


def open_capture(src):
    if isinstance(src, int) and os.name == "nt":
        return cv2.VideoCapture(src, cv2.CAP_DSHOW)  # much faster to open on Windows
    return cv2.VideoCapture(src)


def open_webcam(start):
    """Open a webcam and skip the ones that send only a black or a grey "camera off" picture."""
    tried = []
    for idx in range(start, start + 5):
        cap = open_capture(idx)
        if not cap.isOpened():
            cap.release()
            continue
        for _ in range(10):  # the first pictures of a camera are often dark
            ok, frame = cap.read()
            if ok and frame is not None and float(frame.mean()) > 5 and float(frame.std()) > 12:
                print(f"Using camera {idx}")
                return cap
        tried.append(idx)
        cap.release()
    raise SystemExit(
        f"No camera sent a picture (tried {', '.join(str(t) for t in tried or [start])}). "
        "Is another app using the camera?"
    )


def collection():
    from pymongo import MongoClient  # imported here so --dry-run works without pymongo

    client = MongoClient(args.mongo_url, serverSelectionTimeoutMS=5000)
    try:
        client.admin.command("ping")
    except Exception:
        raise SystemExit("Could not connect to MongoDB. Is it running? (use --dry-run to test without it)")
    return client[args.db].alerts


def boxes_near(rows, ids, t):
    best = {}
    for r in rows:
        if r["track_id"] in ids:
            d = abs(r["t_s"] - t)
            if d <= 0.6 and (r["track_id"] not in best or d < best[r["track_id"]][0]):
                best[r["track_id"]] = (d, r)
    return [r for _, r in best.values()]


def finalize(e, rows, frames, now_t, is_live, alerts, scale, p):
    prefix = "live" if is_live else "livetest"
    before = [(ft, b) for ft, b in frames if e.t_s - args.pre <= ft <= e.t_s + args.post]
    names = [CLS_NAME.get(e.cls_a, "Object"), CLS_NAME.get(e.cls_b, "Object")]
    sev = assess_rows(rows, e, p)
    print(f"\n*** ACCIDENT at t={e.t_s:.1f}s ({' + '.join(names)}, score {e.score:.2f}) "
          f"- severity {sev.score} {sev.level}, {sev.crash_type} ***")
    if args.dry_run:
        print("    dry run: nothing saved\n")
        return

    snapshot = clip = None
    if frames:
        snap_t, snap_buf = min(frames, key=lambda x: abs(x[0] - e.t_s))
        img = cv2.imdecode(__import__("numpy").frombuffer(snap_buf, dtype="uint8"), cv2.IMREAD_COLOR)
        for r in boxes_near(rows, {e.track_a, e.track_b}, snap_t):
            x1, y1, x2, y2 = (int(v * scale) for v in (r["x1"], r["y1"], r["x2"], r["y2"]))
            cv2.rectangle(img, (x1, y1), (x2, y2), (80, 80, 255), 2)
            cv2.putText(img, CLS_NAME.get(r["cls"], "?"), (x1, max(16, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (80, 80, 255), 2, cv2.LINE_AA)
        snapshot = f"{prefix}_{uuid.uuid4().hex[:10]}.jpg"
        EVIDENCE.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(EVIDENCE / snapshot), img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if before and not args.no_clip:
        try:
            clip = f"{prefix}_{uuid.uuid4().hex[:10]}.mp4"
            encode_jpegs([b for _, b in before], args.clip_fps, EVIDENCE / clip)
        except Exception as err:  # the alert is still worth raising without a clip
            print(f"    (clip skipped: {err})")
            clip = None

    ago = max(0.0, now_t - e.t_s) if is_live else 0.0
    doc = new_alert_doc(
        camera_name=args.camera, location=args.location,
        occurred_at=datetime.now(timezone.utc) - timedelta(seconds=ago),
        video_time_s=e.t_s, frame=None, confidence=min(1.0, e.score), objects=names,
        snapshot=snapshot, clip=clip, severity=to_dict(sev), sample=not is_live,
    )
    doc["source"] = "live-camera" if is_live else "live-test"
    alerts.insert_one(doc)
    print(f"    alert saved (snapshot: {bool(snapshot)}, clip: {bool(clip)}). Press Refresh on the officer dashboard.\n")


def write_preview(folder, view, label):
    """Save the picture the web page shows. Safe to call while the page is reading the last one."""
    if label:
        cv2.rectangle(view, (0, 0), (min(view.shape[1], 520), 44), (0, 160, 0), -1)
        cv2.putText(view, label, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2, cv2.LINE_AA)
    good, buf = cv2.imencode(".jpg", view, [cv2.IMWRITE_JPEG_QUALITY, 70])
    if good:
        tmp = folder / "frame.jpg.tmp"
        try:
            tmp.write_bytes(buf.tobytes())
            os.replace(tmp, folder / "frame.jpg")
        except OSError:
            pass  # the page is reading the last picture right now; the next frame will do


def main():
    p = Params()
    p = replace(p, **{k: v for k, v in {"contact_iomin": args.iomin, "decel_drop": args.decel_drop}.items() if v is not None})

    src = int(args.source) if args.source.isdigit() else args.source
    is_live = isinstance(src, int) or str(src).lower().startswith(("rtsp://", "rtmp://", "http://", "https://"))
    cap = open_webcam(src) if isinstance(src, int) else open_capture(src)
    if not cap.isOpened():
        raise SystemExit(f"Cannot open the video source: {args.source}")
    src_fps = cap.get(cv2.CAP_PROP_FPS)
    if not 1 <= src_fps <= 120:
        src_fps = 25.0

    alerts = None if args.dry_run else collection()
    preview_dir = Path(args.frames_dir) if args.frames_dir else None
    if preview_dir is not None:
        preview_dir.mkdir(parents=True, exist_ok=True)

    # the model needs a few seconds to load; keep showing the camera picture in the page meanwhile
    holder, failure = {}, {}

    def load_model():
        try:
            from ultralytics import YOLO

            holder["model"] = YOLO(args.model)
        except Exception as err:
            failure["err"] = err

    loader = threading.Thread(target=load_model, daemon=True)
    loader.start()
    last_warm = -1e9
    while loader.is_alive():
        ok, frame = cap.read()
        if ok and preview_dir is not None and time.monotonic() - last_warm >= 0.4:
            last_warm = time.monotonic()
            view = frame.copy()
            if view.shape[1] > 960:
                view = cv2.resize(view, None, fx=960 / view.shape[1], fy=960 / view.shape[1])
            write_preview(preview_dir, view, "Starting detection...")
    loader.join()
    if "err" in failure:
        raise SystemExit(f"Cannot load the model: {failure['err']}")
    model = holder["model"]
    print(f"Watching {'camera' if is_live else 'video file'} {args.source!r}  (threshold {args.threshold}, "
          f"{'dry run, ' if args.dry_run else ''}press q in the window or Ctrl+C to stop)")

    rows, frames = deque(), deque()
    pending, last_alert_t, banner_until = None, -1e9, -1e9
    frame_idx = det_idx = 0
    last_det_t = last_store_t = -1e9
    last_boxes, last_score, scale = [], 0.0, None
    preview = args.show or preview_dir is not None
    last_view_t = -1e9
    start = last_status = time.monotonic()

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                if is_live:
                    print("Lost the video stream, retrying in 3 s...")
                    cap.release()
                    time.sleep(3)
                    cap = open_capture(src)
                    continue
                break

            t = (time.monotonic() - start) if is_live else frame_idx / src_fps
            frame_idx += 1
            if scale is None:
                scale = min(1.0, 960 / frame.shape[1])

            # keep a small JPEG copy of recent frames for the clip
            if t - last_store_t >= 1 / args.clip_fps:
                small = cv2.resize(frame, None, fx=scale, fy=scale) if scale < 1 else frame
                good, buf = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 80])
                if good:
                    frames.append((t, buf.tobytes()))
                    last_store_t = t
                while frames and frames[0][0] < t - (args.pre + args.post + 2):
                    frames.popleft()

            # detect + track about target-fps times a second, then run the rules on the last few seconds
            if t - last_det_t >= 1 / args.target_fps:
                last_det_t = t
                r = model.track(frame, persist=True, tracker="bytetrack.yaml", classes=CLASSES, conf=args.conf,
                                imgsz=args.imgsz, device="cpu", verbose=False)[0]
                last_boxes = []
                if r.boxes is not None and r.boxes.id is not None:
                    for xyxy, tid, cls, conf in zip(r.boxes.xyxy.tolist(), r.boxes.id.tolist(), r.boxes.cls.tolist(), r.boxes.conf.tolist()):
                        rows.append({"t_s": round(t, 3), "frame": det_idx, "track_id": int(tid), "cls": int(cls), "conf": conf,
                                     "x1": xyxy[0], "y1": xyxy[1], "x2": xyxy[2], "y2": xyxy[3]})
                        last_boxes.append((int(cls), xyxy))
                det_idx += 1
                while rows and rows[0]["t_s"] < t - args.window:
                    rows.popleft()

                events = analyze_rows(list(rows), p)
                last_score = video_score(events)
                if pending is None:
                    for e in incidents(events, args.threshold, p.merge_gap_s):
                        if e.t_s > last_alert_t + args.cooldown:  # a new accident, not one already reported
                            pending, last_alert_t, banner_until = e, e.t_s, t + 6
                            break

            if pending is not None and t >= pending.t_s + args.post:
                finalize(pending, list(rows), list(frames), t, is_live, alerts, scale, p)
                pending = None

            if time.monotonic() - last_status >= 10:
                last_status = time.monotonic()
                print(f"[{t:7.1f}s] tracking {len({x['track_id'] for x in rows})} road users, window score {last_score:.2f}")

            if preview:
                view = frame.copy()
                for cls, (x1, y1, x2, y2) in last_boxes:
                    cv2.rectangle(view, (int(x1), int(y1)), (int(x2), int(y2)), (0, 200, 0), 2)
                label = "ACCIDENT DETECTED" if t < banner_until else f"Monitoring   score {last_score:.2f}"
                color = (60, 60, 255) if t < banner_until else (0, 160, 0)
                cv2.rectangle(view, (0, 0), (min(view.shape[1], 520), 44), color, -1)
                cv2.putText(view, label, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2, cv2.LINE_AA)
                if scale < 1:
                    view = cv2.resize(view, None, fx=scale, fy=scale)
                # a web page shows this picture (about 8 frames a second is enough for a preview)
                if preview_dir is not None and t - last_view_t >= 0.12:
                    last_view_t = t
                    write_preview(preview_dir, view, None)
                if args.show:
                    cv2.imshow("DRISTIROAD live detection", view)
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        break
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        if pending is not None:  # the video ended or you stopped before the "after" footage was complete
            finalize(pending, list(rows), list(frames), frame_idx / src_fps, is_live, alerts, scale or 1.0, p)
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()