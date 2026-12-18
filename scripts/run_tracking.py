
import argparse
import csv
import time
from pathlib import Path

from ultralytics import YOLO

parser = argparse.ArgumentParser()
parser.add_argument("--root", default=r"D:\dristiroad-data\raw\TAD\TAD-benchmark")
parser.add_argument("--splits-csv", default=r"D:\dristiroad-data\processed\splits.csv")
parser.add_argument("--out-dir", default=r"D:\dristiroad-data\processed\tracks")
parser.add_argument("--model", default="yolo11n.pt", help="small and fast; any Ultralytics detection weights work")
parser.add_argument("--target-fps", type=float, default=5.0, help="frames per second to analyse (by time, not by frame)")
parser.add_argument("--imgsz", type=int, default=640)
parser.add_argument("--conf", type=float, default=0.25)
parser.add_argument("--splits", nargs="+", default=["train", "val", "test"])
parser.add_argument("--limit", type=int, default=0, help="stop after this many videos (0 = all)")
args = parser.parse_args()

ROOT, OUT_DIR = Path(args.root), Path(args.out_dir)
# COCO ids: person, bicycle, car, motorcycle, bus, truck
CLASSES = [0, 1, 2, 3, 5, 7]
FIELDS = ["t_s", "frame", "track_id", "cls", "conf", "x1", "y1", "x2", "y2", "img_w", "img_h"]


def track_video(model, row):
    fps = float(row["fps"]) or 25.0
    stride = max(1, round(fps / args.target_fps))  # videos differ (20-30 fps): sample by time
    out_path = OUT_DIR / (Path(row["path"]).with_suffix(".csv"))
    out_path.parent.mkdir(parents=True, exist_ok=True)

    n_rows = 0
    tmp_path = out_path.with_suffix(".tmp")
    with open(tmp_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(FIELDS)
        # one track() call per video: ByteTrack starts fresh for each video
        results = model.track(
            source=str(ROOT / row["path"]), stream=True, tracker="bytetrack.yaml",
            vid_stride=stride, classes=CLASSES, conf=args.conf, imgsz=args.imgsz,
            device="cpu", verbose=False,
        )
        for i, r in enumerate(results):
            frame = i * stride
            boxes = r.boxes
            if boxes is None or boxes.id is None:  # no confirmed tracks in this frame
                continue
            h, w = r.orig_shape
            xyxy = boxes.xyxy.tolist()
            ids, cls, conf = boxes.id.tolist(), boxes.cls.tolist(), boxes.conf.tolist()
            for k in range(len(ids)):
                x1, y1, x2, y2 = xyxy[k]
                writer.writerow([round(frame / fps, 3), frame, int(ids[k]), int(cls[k]), round(conf[k], 3),
                                 round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1), w, h])
                n_rows += 1
    tmp_path.replace(out_path)  # only a finished video gets its final name
    return n_rows


def main():
    with open(args.splits_csv, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["split"] in args.splits]
    todo = [r for r in rows if not (OUT_DIR / Path(r["path"]).with_suffix(".csv")).exists()]
    if args.limit:
        todo = todo[: args.limit]
    print(f"{len(rows)} videos in the chosen splits, {len(todo)} still to process "
          f"(analysing about {args.target_fps:g} frames per second, on CPU)")
    if not todo:
        return

    model = YOLO(args.model)
    started = time.time()
    video_seconds = 0.0
    for n, row in enumerate(todo, 1):
        t0 = time.time()
        try:
            n_rows = track_video(model, row)
        except Exception as err:  # keep going; report at the end
            print(f"[{n}/{len(todo)}] FAILED {row['path']}: {err}")
            continue
        video_seconds += float(row["duration_s"])
        elapsed = time.time() - started
        eta = elapsed / n * (len(todo) - n) / 60
        print(f"[{n}/{len(todo)}] {row['split']:<5} {Path(row['path']).name:<28} "
              f"{n_rows:>6} boxes  {time.time() - t0:5.1f}s   ETA ~{eta:4.0f} min")

    print(f"\nDone: {video_seconds / 3600:.2f} h of video in {(time.time() - started) / 60:.1f} min. Tracks in {OUT_DIR}")


if __name__ == "__main__":
    main()