"""
Mark the moment each accident starts, so we can later measure how quickly DRISTIROAD raises an alert.

Run from the repo root with the .venv active (after make_split.py):
    python scripts/annotate_accident_time.py          # annotate (opens a video window)
    python scripts/annotate_accident_time.py --list   # only show how many videos are queued

ANNOTATION RULE (keep it identical for every video):
    Mark the FIRST frame where the collision is visible, i.e. the first physical contact
    between vehicles (or a vehicle and an obstacle / person). If the crash is already in
    progress at the very start of the clip, mark frame 0. If you cannot tell when it
    happens, press x (the video is then left out of the delay measurement).

KEYS
    space   play / pause            1 / 2 / 3   speed 1x / 0.5x / 0.25x
    a / d   previous / next frame   j / l       back / forward 1 second
    m       mark THIS frame as the accident start
    n       save the mark and go to the next video
    x       unclear accident moment (save as unclear, next video)
    s       skip this video without saving      q   quit (saved videos are kept)

Progress is saved after every video, so you can quit and continue later.
"""
import argparse
import csv
import random
from pathlib import Path

import cv2

parser = argparse.ArgumentParser()
parser.add_argument("--root", default=r"D:\dristiroad-data\raw\TAD\TAD-benchmark")
parser.add_argument("--splits-csv", default=r"D:\dristiroad-data\processed\splits.csv")
parser.add_argument("--out", default=r"D:\dristiroad-data\processed\accident_times.csv")
parser.add_argument("--max-val", type=int, default=20, help="how many validation accident videos to annotate")
parser.add_argument("--seed", type=int, default=42)
parser.add_argument("--list", action="store_true", help="only list the queue, do not open any window")
args = parser.parse_args()

ROOT, SPLITS, OUT = Path(args.root), Path(args.splits_csv), Path(args.out)
FIELDS = ["path", "split", "fps", "frames", "accident_frame", "accident_time_s", "status"]


def build_queue():
    with open(SPLITS, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    accident = [r for r in rows if r["label"] == "accident" and r["ok"] == "True"]
    test = [r for r in accident if r["split"] == "test"]  # all of them: the final delay numbers use these
    val = [r for r in accident if r["split"] == "val"]
    random.Random(args.seed).shuffle(val)
    return test + val[: args.max_val]


def load_done():
    if not OUT.exists():
        return set()
    with open(OUT, newline="", encoding="utf-8") as f:
        return {r["path"] for r in csv.DictReader(f)}


class FrameReader:
    """Reads frames by index; only seeks when the requested frame is not the next one."""

    def __init__(self, cap):
        self.cap, self.next = cap, 0

    def read_at(self, i):
        if i != self.next:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, frame = self.cap.read()
        self.next = i + 1 if ok else i
        return frame if ok else None


def draw(frame, lines, marked_here):
    h, w = frame.shape[:2]
    scale = min(1.0, 1000 / w)
    img = cv2.resize(frame, (int(w * scale), int(h * scale))) if scale < 1 else frame.copy()
    cv2.rectangle(img, (0, 0), (img.shape[1], 24 * len(lines) + 8), (0, 0, 0), -1)
    for k, text in enumerate(lines):
        cv2.putText(img, text, (8, 22 + 24 * k), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    if marked_here:
        cv2.rectangle(img, (0, 0), (img.shape[1] - 1, img.shape[0] - 1), (60, 60, 255), 6)
    return img


def annotate(row, number, total):
    cap = cv2.VideoCapture(str(ROOT / row["path"]))
    if not cap.isOpened():
        print(f"Cannot open {row['path']}, skipping")
        return "skip", None

    fps = float(row["fps"]) or 25.0
    n_frames = int(float(row["frames"]))
    reader = FrameReader(cap)
    idx, playing, speed, mark, hint = 0, False, 1.0, None, ""
    window = "DRISTIROAD accident time"

    while True:
        frame = reader.read_at(idx)
        if frame is None:  # past the end of the video
            idx, playing = max(0, idx - 1), False
            frame = reader.read_at(idx)
            if frame is None:
                cap.release()
                return "skip", None

        lines = [
            f"[{number}/{total}] {row['split']}  {Path(row['path']).name}",
            f"frame {idx}/{n_frames - 1}   {idx / fps:6.2f}s   {'PLAYING' if playing else 'paused'}  speed x{speed:g}",
            f"MARK: {'frame ' + str(mark) + f' ({mark / fps:.2f}s)' if mark is not None else 'not set'}   {hint}",
            "space play | a/d frame | j/l 1s | m mark | n next | x unclear | s skip | q quit",
        ]
        cv2.imshow(window, draw(frame, lines, mark == idx))
        key = cv2.waitKey(max(1, int(1000 / fps / speed)) if playing else 0) & 0xFF

        if key == 255:  # no key pressed while playing: advance
            if playing:
                idx = min(idx + 1, n_frames - 1)
            continue
        ch = chr(key).lower() if key < 128 else ""
        hint = ""
        if ch == " ":
            playing = not playing
        elif ch == "a":
            idx, playing = max(0, idx - 1), False
        elif ch == "d":
            idx, playing = min(idx + 1, n_frames - 1), False
        elif ch == "j":
            idx = max(0, idx - round(fps))
        elif ch == "l":
            idx = min(idx + round(fps), n_frames - 1)
        elif ch in "123":
            speed = {"1": 1.0, "2": 0.5, "3": 0.25}[ch]
        elif ch == "m":
            mark = idx
        elif ch == "n":
            if mark is None:
                hint = "press m to mark first (or x if unclear)"
            else:
                cap.release()
                return "marked", mark
        elif ch == "x":
            cap.release()
            return "unclear", None
        elif ch == "s":
            cap.release()
            return "skip", None
        elif ch == "q":
            cap.release()
            return "quit", None


def main():
    queue = build_queue()
    done = load_done()
    todo = [r for r in queue if r["path"] not in done]
    n_test = sum(r["split"] == "test" for r in todo)
    print(f"Queue: {len(queue)} accident videos | already done: {len(queue) - len(todo)} | "
          f"to do: {len(todo)} ({n_test} test, {len(todo) - n_test} val)")
    if args.list or not todo:
        for r in todo:
            print(f"  {r['split']:<5} {r['path']}")
        return

    OUT.parent.mkdir(parents=True, exist_ok=True)
    new_file = not OUT.exists()
    with open(OUT, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        for i, row in enumerate(todo, 1):
            status, frame = annotate(row, i, len(todo))
            if status == "quit":
                break
            if status == "skip":
                continue
            fps = float(row["fps"]) or 25.0
            writer.writerow({
                "path": row["path"], "split": row["split"], "fps": row["fps"], "frames": row["frames"],
                "accident_frame": frame if status == "marked" else "",
                "accident_time_s": round(frame / fps, 2) if status == "marked" else "",
                "status": status,
            })
            f.flush()
    cv2.destroyAllWindows()
    print(f"Saved to {OUT}")


if __name__ == "__main__":
    main()