"""
Track road users in a folder of YOUR OWN videos, so evaluate_rules.py and create_alerts.py can test the system on them.

Put the videos in a folder, split like this (the folder name is the label):
    my_videos/accident/crash1.mp4
    my_videos/normal/traffic1.mp4
Videos outside those two folders get the label "unknown".

Run from the repo root with the .venv active:
    python scripts/track_folder.py --folder D:\\my_videos
"""
import argparse
import csv
from pathlib import Path

import cv2

CLASSES = [0, 1, 2, 3, 5, 7]  # person, bicycle, car, motorcycle, bus, truck
EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".m4v", ".webm"}
HEADER = ["frame", "t_s", "track_id", "cls", "x1", "y1", "x2", "y2"]

parser = argparse.ArgumentParser()
parser.add_argument("--folder", required=True, help="folder with your videos (subfolders accident/ and normal/)")
parser.add_argument("--model", default="yolov8n.pt", help="use the same weights as run_tracking.py")
parser.add_argument("--conf", type=float, default=0.3)
parser.add_argument("--sample-fps", type=float, default=5.0, help="frames per second sent to the detector")
parser.add_argument("--split", default="mytest", help="split name written to splits.csv")
parser.add_argument("--redo", action="store_true", help="track again even if a track file already exists")
args = parser.parse_args()

ROOT = Path(args.folder)
OUT = ROOT / "_processed"
TRACKS = OUT / "tracks"


def label_for(rel: Path) -> str:
    parts = {p.lower() for p in rel.parts[:-1]}
    return "accident" if "accident" in parts else "normal" if "normal" in parts else "unknown"


def track_video(model, video: Path, out_csv: Path) -> int:
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        print(f"  could not open {video.name}")
        return -1
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    step = max(1, round(fps / args.sample_fps))
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    rows, idx, first = 0, -1, True
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        while cap.grab():
            idx += 1
            if idx % step:
                continue
            ok, img = cap.retrieve()
            if not ok:
                continue
            res = model.track(img, persist=not first, tracker="bytetrack.yaml", classes=CLASSES,
                              conf=args.conf, verbose=False)[0]  # persist=False on the first frame resets the tracker
            first = False
            if res.boxes is not None and res.boxes.id is not None:
                for box, tid, cls in zip(res.boxes.xyxy.tolist(), res.boxes.id.int().tolist(),
                                         res.boxes.cls.int().tolist()):
                    w.writerow([idx, round(idx / fps, 3), tid, cls, *[round(v, 1) for v in box]])
                    rows += 1
    cap.release()
    return rows


def main():
    from ultralytics import YOLO

    videos = sorted(p for p in ROOT.rglob("*") if p.suffix.lower() in EXTENSIONS and OUT not in p.parents)
    if not videos:
        raise SystemExit(f"No videos found in {ROOT}")
    model = YOLO(args.model)
    OUT.mkdir(parents=True, exist_ok=True)

    entries = []
    for n, video in enumerate(videos, 1):
        rel = video.relative_to(ROOT)
        out_csv = TRACKS / rel.with_suffix(".csv")
        if out_csv.exists() and not args.redo:
            print(f"[{n}/{len(videos)}] {rel}  (already tracked)")
        else:
            print(f"[{n}/{len(videos)}] {rel}", end="  ", flush=True)
            rows = track_video(model, video, out_csv)
            if rows < 0:
                continue
            print(f"{rows} detections")
        entries.append((rel.as_posix(), label_for(rel)))

    with open(OUT / "splits.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["path", "label", "split"])
        w.writerows((p, label, args.split) for p, label in entries)

    counts = {k: sum(1 for _, label in entries if label == k) for k in ("accident", "normal", "unknown")}
    print(f"\n{len(entries)} videos: {counts['accident']} accident, {counts['normal']} normal, {counts['unknown']} unknown")
    if counts["unknown"]:
        print("Videos with label 'unknown' are not counted in recall / false alarm numbers. Put them in accident/ or normal/.")
    s = OUT / "splits.csv"
    print("\nNext, measure it (use the threshold you tuned earlier, e.g. 0.35):")
    print(f'  python scripts/evaluate_rules.py --splits-csv "{s}" --tracks-dir "{TRACKS}" --out-dir "{OUT / "results"}" '
          f"--tune-split {args.split} --eval-split {args.split} --threshold 0.35")
    print("\nThen send the detections to the officer dashboard:")
    print(f'  python scripts/create_alerts.py --root "{ROOT}" --splits-csv "{s}" --tracks-dir "{TRACKS}" '
          f'--split {args.split} --threshold 0.35 --camera "My videos"')


if __name__ == "__main__":
    main()