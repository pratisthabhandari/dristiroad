"""
Experiment on your own accident videos: tracks -> accident rules -> estimated severity, with a picture per incident.

Run from the repo root with the .venv active:
    python scripts/try_videos.py "D:\\my-accident-videos"            # every video in a folder (sub-folders too)
    python scripts/try_videos.py "D:\\my-accident-videos\\crash1.mp4"
    python scripts/try_videos.py "D:\\my-accident-videos" --threshold 0.3   # more sensitive: shows weaker candidates
    python scripts/try_videos.py "D:\\my-accident-videos" --target-fps 10   # finer time steps for fast crashes
    python scripts/try_videos.py "D:\\my-accident-videos" --clip            # also cut a short clip per incident

Results go to D:\\dristiroad-data\\experiments (change with --out):
    tracks/      the YOLO + ByteTrack tracks, one CSV per video (reused on the next run, so re-runs are instant)
    snapshots/   the frame at first contact, boxes drawn on the two road users, severity written on top
    report.csv   one row per incident with the score, level, crash type and every factor
Re-running with other --threshold values does not repeat the slow tracking step.
Use --recompute to track again (for example after changing --imgsz or --conf).
"""
import argparse
import csv
import hashlib
import re
import time
from dataclasses import replace
from pathlib import Path

import cv2

from accident_rules import CLS_NAME, Params, analyze, incidents
from severity import FireSmokeDetector, assess, frames_from_video

VIDEO_TYPES = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".m4v"}
CLASSES = [0, 1, 2, 3, 5, 7]
FIELDS = ["t_s", "frame", "track_id", "cls", "conf", "x1", "y1", "x2", "y2", "img_w", "img_h"]

parser = argparse.ArgumentParser()
parser.add_argument("path", help="a video file, or a folder with videos")
parser.add_argument("--out", default=r"D:\dristiroad-data\experiments")
parser.add_argument("--threshold", type=float, default=0.5, help="rule score needed to call it an accident (0-1)")
parser.add_argument("--model", default="yolo11n.pt")
parser.add_argument("--target-fps", type=float, default=5.0)
parser.add_argument("--imgsz", type=int, default=640)
parser.add_argument("--conf", type=float, default=0.25)
parser.add_argument("--iomin", type=float)
parser.add_argument("--decel-drop", type=float)
parser.add_argument("--fire-weights", help="optional YOLO weights trained on fire/smoke; without them fire is not scored")
parser.add_argument("--clip", action="store_true", help="also save a short clip around each incident (needs imageio-ffmpeg)")
parser.add_argument("--recompute", action="store_true", help="track again even if tracks already exist")
args = parser.parse_args()

OUT = Path(args.out)


def find_videos(path: Path):
    if path.is_file():
        return [path]
    return sorted(p for p in path.rglob("*") if p.suffix.lower() in VIDEO_TYPES)


def safe_name(video: Path, root: Path) -> str:
    """Stable cache name: the file name plus a short hash of its full path (same result whichever folder you pass)."""
    tag = hashlib.md5(str(video.resolve()).encode()).hexdigest()[:6]
    return f"{re.sub(r'[^\w.-]+', '_', video.stem)}_{tag}"


def track_video(model, video: Path, csv_path: Path):
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    cap.release()
    stride = max(1, round(fps / args.target_fps))
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = csv_path.with_suffix(".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        for i, r in enumerate(model.track(source=str(video), stream=True, tracker="bytetrack.yaml", vid_stride=stride,
                                          classes=CLASSES, conf=args.conf, imgsz=args.imgsz, device="cpu", verbose=False)):
            if r.boxes is None or r.boxes.id is None:
                continue
            h, wd = r.orig_shape
            frame = i * stride
            for xyxy, tid, cls, conf in zip(r.boxes.xyxy.tolist(), r.boxes.id.tolist(), r.boxes.cls.tolist(), r.boxes.conf.tolist()):
                w.writerow([round(frame / fps, 3), frame, int(tid), int(cls), round(conf, 3),
                            *(round(v, 1) for v in xyxy), wd, h])
    tmp.replace(csv_path)


def boxes_at(csv_path: Path, frame: int, ids):
    out = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if int(r["frame"]) == frame and int(r["track_id"]) in ids:
                out.append((int(r["cls"]), [float(r[k]) for k in ("x1", "y1", "x2", "y2")]))
    return out


def snapshot(video: Path, csv_path: Path, e, sev, dest: Path) -> bool:
    cap = cv2.VideoCapture(str(video))
    cap.set(cv2.CAP_PROP_POS_FRAMES, e.frame)
    ok, img = cap.read()
    cap.release()
    if not ok:
        return False
    thick = max(2, img.shape[1] // 400)
    for cls, (x1, y1, x2, y2) in boxes_at(csv_path, e.frame, {e.track_a, e.track_b}):
        cv2.rectangle(img, (int(x1), int(y1)), (int(x2), int(y2)), (80, 80, 255), thick)
        cv2.putText(img, CLS_NAME.get(cls, "?"), (int(x1), max(20, int(y1) - 8)), cv2.FONT_HERSHEY_SIMPLEX,
                    max(0.6, img.shape[1] / 1600), (80, 80, 255), 2, cv2.LINE_AA)
    f = sev.factors
    lines = [f"Severity {sev.score} ({sev.level}) - {sev.crash_type}   rule score {e.score:.2f}   t={e.t_s:.1f}s",
             f"impact {f['impact']:.2f}  vulnerable {f['vulnerable']:.2f}  overlap {f['overlap']:.2f}  "
             f"multi {f['multi']:.2f}  downed {f['downed']:.2f}  fire/smoke {f['fire_smoke']:.2f}"]
    scale = max(0.6, img.shape[1] / 1600)
    band = int(34 * scale) * len(lines) + 12
    cv2.rectangle(img, (0, 0), (img.shape[1], band), (0, 0, 0), -1)
    for k, text in enumerate(lines):
        cv2.putText(img, text, (10, int(30 * scale) + int(34 * scale) * k), cv2.FONT_HERSHEY_SIMPLEX, scale, (255, 255, 255), 2, cv2.LINE_AA)
    dest.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dest), img, [cv2.IMWRITE_JPEG_QUALITY, 90])
    return True


def main():
    root = Path(args.path)
    videos = find_videos(root)
    if not videos:
        raise SystemExit(f"No videos found in {args.path}")

    p = Params()
    p = replace(p, **{k: v for k, v in {"contact_iomin": args.iomin, "decel_drop": args.decel_drop}.items() if v is not None})
    fire = FireSmokeDetector(args.fire_weights) if args.fire_weights else None

    todo = [v for v in videos if args.recompute or not (OUT / "tracks" / (safe_name(v, root) + ".csv")).exists()]
    model = None
    if todo:
        from ultralytics import YOLO

        model = YOLO(args.model)
        print(f"Tracking {len(todo)} of {len(videos)} videos (slow step, runs once per video, on CPU)...")

    rows, found = [], 0
    for n, video in enumerate(videos, 1):
        name = safe_name(video, root)
        csv_path = OUT / "tracks" / (name + ".csv")
        if video in todo:
            t0 = time.time()
            track_video(model, video, csv_path)
            print(f"  tracked {video.name} in {time.time() - t0:.0f}s")

        events = analyze(csv_path, p)
        found_here = incidents(events, args.threshold, p.merge_gap_s)
        best = max((e.score for e in events), default=0.0)
        print(f"\n[{n}/{len(videos)}] {video.name}: {len(found_here)} incident(s), best rule score {best:.2f}")
        if not found_here and events:
            weak = max(events, key=lambda e: e.score)
            print(f"    nothing above {args.threshold}. Closest candidate: t={weak.t_s:.1f}s score {weak.score:.2f} "
                  f"(overlap {weak.overlap:.2f}, motion {weak.motion:.2f}). Try --threshold {max(0.1, weak.score - 0.05):.2f}")
        elif not events:
            print("    no contact between tracked road users at all (few detections? try --imgsz 960 or a lower --conf)")

        for k, e in enumerate(found_here, 1):
            fire_score = fire.score(frames_from_video(video, e.t_s)) if fire else 0.0
            sev = assess(csv_path, e, p, fire_score)
            snap = OUT / "snapshots" / f"{name}_{k}.jpg"
            snapshot(video, csv_path, e, sev, snap)
            if args.clip:
                from clips import cut_clip

                try:
                    cut_clip(video, e.t_s - 4, 10, OUT / "clips" / f"{name}_{k}.mp4")
                except Exception as err:
                    print(f"    (clip skipped: {err})")
            f = sev.factors
            print(f"    t={e.t_s:5.1f}s  {CLS_NAME.get(e.cls_a, '?')} + {CLS_NAME.get(e.cls_b, '?')}  "
                  f"severity {sev.score:>3} {sev.level:<8} {sev.crash_type:<8} | impact {f['impact']:.2f} vulnerable {f['vulnerable']:.2f} "
                  f"overlap {f['overlap']:.2f} multi {f['multi']:.2f} downed {f['downed']:.2f}")
            rows.append({"video": str(video), "t_s": round(e.t_s, 2), "rule_score": round(e.score, 2), "severity": sev.score,
                         "level": sev.level, "crash_type": sev.crash_type, **f,
                         "cls_a": CLS_NAME.get(e.cls_a, "?"), "cls_b": CLS_NAME.get(e.cls_b, "?"), "snapshot": str(snap)})
            found += 1

    if rows:
        OUT.mkdir(parents=True, exist_ok=True)
        with open(OUT / "report.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    print(f"\n{found} incident(s) in {len(videos)} videos. Pictures: {OUT / 'snapshots'}   Table: {OUT / 'report.csv'}")


if __name__ == "__main__":
    main()