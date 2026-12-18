"""
Build the train / val / test manifest for the TAD benchmark.

Run from the repo root with the .venv active:
    python scripts/make_split.py

What it does
  1. Renames the four Chinese-named accident folders in train/ to ASCII names
     (OpenCV on Windows often cannot open files inside non-ASCII folders).
     The Chinese names are only file-size buckets, not classes.
  2. Probes every video (fps, frames, size, can the first frame be decoded?).
  3. Keeps TAD's official test set as the test set, and carves a validation set out of
     train, by whole video, stratified by label and size bucket (fixed seed).
  4. Writes processed/splits.csv and prints a summary plus a duplicate check.
"""
import argparse
import csv
import random
from collections import Counter
from pathlib import Path

import cv2

parser = argparse.ArgumentParser()
parser.add_argument("--root", default=r"D:\dristiroad-data\raw\TAD\TAD-benchmark")
parser.add_argument("--out", default=r"D:\dristiroad-data\processed\splits.csv")
parser.add_argument("--val-fraction", type=float, default=0.15)
parser.add_argument("--seed", type=int, default=42)
args = parser.parse_args()

ROOT, OUT = Path(args.root), Path(args.out)

# "larger than" / "smaller than" in Chinese, written as escapes so the console encoding cannot break it
GT, LT = "\u5927\u4e8e", "\u5c0f\u4e8e"
RENAMES = {
    f"accident_{GT}10M": "accident_gt10M",
    f"accident_{GT}1M{LT}5M": "accident_1to5M",
    f"accident_{GT}5M{LT}10M": "accident_5to10M",
    f"accident_{LT}1M": "accident_lt1M",
}


def rename_folders():
    for old, new in RENAMES.items():
        src, dst = ROOT / "train" / old, ROOT / "train" / new
        if src.exists() and not dst.exists():
            src.rename(dst)
            print(f"renamed a train folder -> {new}")


def probe(path: Path):
    cap = cv2.VideoCapture(str(path))
    opened = cap.isOpened()
    fps = cap.get(cv2.CAP_PROP_FPS) if opened else 0.0
    frames = cap.get(cv2.CAP_PROP_FRAME_COUNT) if opened else 0.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) if opened else 0
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) if opened else 0
    decodes = bool(opened and cap.read()[0])  # a file can open but still fail to decode
    cap.release()
    duration = round(frames / fps, 2) if fps > 0 else 0.0
    return decodes, round(fps, 2), int(frames), width, height, duration


def main():
    if not ROOT.exists():
        raise SystemExit(f"Dataset folder not found: {ROOT}")
    rename_folders()

    rows = []
    for orig_split in ("train", "test"):
        for p in sorted((ROOT / orig_split).rglob("*.mp4")):
            folder = p.parent.name
            ok, fps, frames, w, h, dur = probe(p)
            rows.append({
                "path": p.relative_to(ROOT).as_posix(),
                "label": "accident" if folder.startswith("accident") else "normal",
                "bucket": folder,
                "orig_split": orig_split,
                "split": "test" if orig_split == "test" else "train",
                "ok": ok, "fps": fps, "frames": frames, "width": w, "height": h,
                "duration_s": dur, "size_bytes": p.stat().st_size,
            })

    # unreadable videos are excluded everywhere
    for r in rows:
        if not r["ok"]:
            r["split"] = "excluded"

    # validation set: whole videos from train, stratified by label + size bucket
    rng = random.Random(args.seed)
    groups = {}
    for r in rows:
        if r["split"] == "train":
            groups.setdefault((r["label"], r["bucket"]), []).append(r)
    for g in groups.values():
        rng.shuffle(g)
        n_val = round(len(g) * args.val_fraction) if len(g) >= 2 else 0
        for r in g[:n_val]:
            r["split"] = "val"

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # ---------- summary ----------
    print(f"\nWrote {len(rows)} videos to {OUT}\n")
    print(f"{'split':<10}{'accident':>10}{'normal':>10}{'total':>8}{'hours':>9}")
    for s in ("train", "val", "test", "excluded"):
        sub = [r for r in rows if r["split"] == s]
        if not sub:
            continue
        acc = sum(r["label"] == "accident" for r in sub)
        hours = sum(r["duration_s"] for r in sub) / 3600
        print(f"{s:<10}{acc:>10}{len(sub) - acc:>10}{len(sub):>8}{hours:>9.2f}")

    print("\nResolutions:", dict(Counter(f"{r['width']}x{r['height']}" for r in rows).most_common(6)))
    print("FPS:        ", dict(Counter(r["fps"] for r in rows).most_common(6)))
    print("Buckets:    ", dict(Counter(r["bucket"] for r in rows)))

    bad = [r["path"] for r in rows if not r["ok"]]
    print(f"\nUnreadable videos: {len(bad)}")
    for p in bad[:10]:
        print("  ", p)

    # leakage check: identical file size across different splits suggests the same video twice
    by_size = {}
    for r in rows:
        if r["split"] != "excluded":
            by_size.setdefault(r["size_bytes"], []).append(r)
    dups = [g for g in by_size.values() if len(g) > 1 and len({r["split"] for r in g}) > 1]
    print(f"\nPossible duplicates across splits: {len(dups)}")
    for g in dups[:5]:
        print("  ", [f"{r['split']}:{r['path']}" for r in g])


if __name__ == "__main__":
    main()