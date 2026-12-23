"""
Run the accident rules on real (TAD) videos and turn every detected accident into an alert in MongoDB,
with a snapshot image, so it appears on the officer dashboard. Use it to check the system on real footage.

Run from the repo root with the .venv active (needs:  pip install pymongo):
    python scripts/create_alerts.py --split test --dry-run      # only print what would be created
    python scripts/create_alerts.py --split test --threshold 0.6
    python scripts/create_alerts.py --split test --only normal  # look at the false alarms
    python scripts/create_alerts.py --clear                      # remove the alerts this script created
    python scripts/create_alerts.py --clear --source my-videos    # remove only the alerts tagged with --source my-videos

Alerts made here are tagged source="tad-test" and also sample=true, so they never get mixed up with real ones
and `python seed_sample_alerts.py --clear` removes them too.
NOTE: "confidence" on the dashboard is currently the rule score (0-1), not a calibrated probability.
"""
import argparse
import csv
import sys
import uuid
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import cv2

from accident_rules import CLS_NAME, Params, analyze, incidents
from clips import cut_clip
from severity import assess, to_dict

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.alert_docs import new_alert_doc  # noqa: E402  (same alert shape the API expects)

SOURCE = "tad-test"

parser = argparse.ArgumentParser()
parser.add_argument("--root", default=r"D:\dristiroad-data\raw\TAD\TAD-benchmark")
parser.add_argument("--splits-csv", default=r"D:\dristiroad-data\processed\splits.csv")
parser.add_argument("--tracks-dir", default=r"D:\dristiroad-data\processed\tracks")
parser.add_argument("--evidence-dir", default=str(Path(__file__).resolve().parents[1] / "backend" / "uploads" / "evidence"))
parser.add_argument("--mongo-url", default="mongodb://localhost:27017")
parser.add_argument("--db", default="dristiroad")
parser.add_argument("--split", default="test")
parser.add_argument("--only", choices=["all", "accident", "normal"], default="all")
parser.add_argument("--limit", type=int, default=0)
parser.add_argument("--threshold", type=float, default=0.45)
parser.add_argument("--iomin", type=float)
parser.add_argument("--decel-drop", type=float)
parser.add_argument("--source", default=SOURCE, help="tag stored on every alert, so one run can be cleared separately")
parser.add_argument("--camera", default="TAD test footage")
parser.add_argument("--location", default="TAD benchmark video")
parser.add_argument("--no-clip", action="store_true", help="do not save a short video clip with each alert")
parser.add_argument("--clip-before", type=float, default=4.0, help="seconds of video before the accident")
parser.add_argument("--clip-length", type=float, default=10.0, help="total clip length in seconds")
parser.add_argument("--dry-run", action="store_true")
parser.add_argument("--clear", action="store_true")
args = parser.parse_args()

ROOT, TRACKS, EVIDENCE = Path(args.root), Path(args.tracks_dir), Path(args.evidence_dir)


def boxes_at(track_file, frame, ids):
    found = []
    with open(track_file, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if int(r["frame"]) == frame and int(r["track_id"]) in ids:
                found.append((int(r["cls"]), [float(r[k]) for k in ("x1", "y1", "x2", "y2")]))
    return found


def save_snapshot(video_path, track_file, event):
    cap = cv2.VideoCapture(str(video_path))
    cap.set(cv2.CAP_PROP_POS_FRAMES, event.frame)
    ok, img = cap.read()
    cap.release()
    if not ok:
        return None
    for cls, (x1, y1, x2, y2) in boxes_at(track_file, event.frame, {event.track_a, event.track_b}):
        cv2.rectangle(img, (int(x1), int(y1)), (int(x2), int(y2)), (80, 80, 255), max(2, img.shape[1] // 400))
        cv2.putText(img, CLS_NAME.get(cls, "?"), (int(x1), max(18, int(y1) - 8)), cv2.FONT_HERSHEY_SIMPLEX,
                    max(0.6, img.shape[1] / 1600), (80, 80, 255), 2, cv2.LINE_AA)
    h, w = img.shape[:2]
    if w > 960:
        img = cv2.resize(img, (960, int(h * 960 / w)))
    name = f"{SOURCE}_{uuid.uuid4().hex[:10]}.jpg"
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(EVIDENCE / name), img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return name


def collection():
    from pymongo import MongoClient  # imported here so --dry-run works without pymongo installed

    return MongoClient(args.mongo_url, serverSelectionTimeoutMS=5000)[args.db].alerts


def clear():
    alerts = collection()
    docs = list(alerts.find({"source": args.source}, {"snapshot": 1, "clip": 1}))
    for d in docs:
        for key in ("snapshot", "clip"):
            if d.get(key):
                (EVIDENCE / d[key]).unlink(missing_ok=True)
    print(alerts.delete_many({"source": args.source}).deleted_count, "alerts removed")


def main():
    if args.clear:
        clear()
        return

    p = Params()
    p = replace(p, **{k: v for k, v in {"contact_iomin": args.iomin, "decel_drop": args.decel_drop}.items() if v is not None})

    with open(args.splits_csv, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["split"] == args.split and (args.only == "all" or r["label"] == args.only)]
    rows = [r for r in rows if (TRACKS / Path(r["path"]).with_suffix(".csv")).exists()]
    if args.limit:
        rows = rows[: args.limit]
    if not rows:
        raise SystemExit("No videos with tracks found. Run scripts/run_tracking.py first.")

    docs, now = [], datetime.now(timezone.utc)
    for r in rows:
        track_file = TRACKS / Path(r["path"]).with_suffix(".csv")
        found = incidents(analyze(track_file, p), args.threshold, p.merge_gap_s)
        sevs = [assess(track_file, e, p) for e in found]
        print(f"{r['label']:<9} {Path(r['path']).name:<28} -> {len(found)} alert(s)"
              + "".join(f"  [t={e.t_s:.1f}s score={e.score:.2f} severity={s.score} {s.level} {s.crash_type}]"
                        for e, s in zip(found, sevs)))
        for e, sev in zip(found, sevs):
            snapshot = None if args.dry_run else save_snapshot(ROOT / r["path"], track_file, e)
            clip = None
            if not args.dry_run and not args.no_clip:
                try:
                    clip = f"{SOURCE}_{uuid.uuid4().hex[:10]}.mp4"
                    cut_clip(ROOT / r["path"], e.t_s - args.clip_before, args.clip_length, EVIDENCE / clip)
                except Exception as err:  # keep going: the alert is still useful without a clip
                    print(f"  (clip skipped: {err})")
                    clip = None
            doc = new_alert_doc(
                camera_name=args.camera, location=args.location, occurred_at=now,
                video_time_s=e.t_s, frame=e.frame, confidence=min(1.0, e.score),
                objects=[CLS_NAME.get(e.cls_a, "Object"), CLS_NAME.get(e.cls_b, "Object")],
                snapshot=snapshot, clip=clip, severity=to_dict(sev), sample=True,
            )
            doc["source"], doc["source_video"] = args.source, r["path"]
            docs.append(doc)

    wrong = sum(1 for d in docs if next(x for x in rows if x["path"] == d["source_video"])["label"] == "normal")
    print(f"\n{len(docs)} alert(s) from {len(rows)} videos ({wrong} of them on normal videos = false alarms)")
    if args.dry_run or not docs:
        print("Dry run: nothing was saved." if args.dry_run else "")
        return
    collection().insert_many(docs)
    print("Saved. Open the officer dashboard and press Refresh.")


if __name__ == "__main__":
    main()