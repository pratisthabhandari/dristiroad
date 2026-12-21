"""
Show, video by video, WHERE the accident rules lose an accident: tracking, contact, or motion.

Run from the repo root with the .venv active:
    $env:PYTHONPATH = "backend\\app"
    python scripts/diagnose_rules.py --splits-csv "D:\\my_videos\\_processed\\splits.csv" --tracks-dir "D:\\my_videos\\_processed\\tracks" --split mytest
    python scripts/diagnose_rules.py                                  # TAD val split (the defaults)
    python scripts/diagnose_rules.py ... --iomin 0.06 --min-contact 1 # see what looser rules would catch

Columns:
    tracks     road users tracked in the video (fewer than 2 = nothing can collide)
    gap        median seconds between tracked frames (large = too few frames for the speed checks)
    max_ov     biggest box overlap (intersection / smaller box) between any two road users, any frame
    contacts   contact events that passed --iomin and --min-contact
    motion     of those, how many also show a sudden stop or swerve
    best       best rule score in the video (the alert threshold is compared with this)
"""
import argparse
import csv
from dataclasses import replace
from pathlib import Path

import numpy as np

from accident_rules import MOTOR, Params, _iomin, analyze, load_tracks

parser = argparse.ArgumentParser()
parser.add_argument("--splits-csv", default=r"D:\dristiroad-data\processed\splits.csv")
parser.add_argument("--tracks-dir", default=r"D:\dristiroad-data\processed\tracks")
parser.add_argument("--split", default="val")
parser.add_argument("--label", default="accident", help="which videos to check: accident or normal")
parser.add_argument("--threshold", type=float, default=0.35)
parser.add_argument("--iomin", type=float)
parser.add_argument("--decel-drop", type=float)
parser.add_argument("--v-min", type=float)
parser.add_argument("--min-contact", type=int)
args = parser.parse_args()


def make_params():
    over = {"contact_iomin": args.iomin, "decel_drop": args.decel_drop, "v_min": args.v_min,
            "min_contact_samples": args.min_contact}
    return replace(Params(), **{k: v for k, v in over.items() if v is not None})


def max_overlap(tracks) -> float:
    by_frame = {}
    for ti, tr in enumerate(tracks):
        for k, f in enumerate(tr.frames):
            by_frame.setdefault(int(f), []).append((ti, k))
    best = 0.0
    for items in by_frame.values():
        for x in range(len(items)):
            for y in range(x + 1, len(items)):
                (ti, ki), (tj, kj) = items[x], items[y]
                if tracks[ti].cls not in MOTOR and tracks[tj].cls not in MOTOR:
                    continue
                best = max(best, _iomin(tracks[ti].box[ki], tracks[tj].box[kj]))
    return best


def verdict(n_tracks, contacts, with_motion, best, max_ov, p) -> str:
    if n_tracks < 2:
        return "fewer than 2 tracks: detector or tracker finds nothing"
    if contacts == 0:
        if max_ov < p.contact_iomin:
            return f"boxes never overlap enough (max {max_ov:.2f} < {p.contact_iomin})"
        return "overlap too brief (shorter than min_contact_samples) or between non-motor users"
    if with_motion == 0:
        return "contact found, but no sudden stop or swerve around it"
    if best < args.threshold:
        return f"best score {best:.2f} is below the threshold {args.threshold}"
    return "detected"


def main():
    p = make_params()
    base = Path(args.tracks_dir)
    with open(args.splits_csv, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["split"] == args.split and r["label"] == args.label]

    print(f"Rule settings: {p}\n{len(rows)} '{args.label}' videos in split '{args.split}'\n")
    print(f"{'video':<34}{'tracks':>7}{'gap':>7}{'max_ov':>8}{'contacts':>9}{'motion':>7}{'best':>6}  verdict")
    tally = {}
    for r in rows:
        path = base / Path(r["path"]).with_suffix(".csv")
        if not path.exists():
            continue
        tracks, events = load_tracks(path, p), analyze(path, p)
        gaps = [g for t in tracks for g in np.diff(t.t)]
        gap = float(np.median(gaps)) if gaps else 0.0
        contacts, with_motion = len(events), sum(e.motion > 0 for e in events)
        best = max((e.score for e in events), default=0.0)
        mo = max_overlap(tracks) if len(tracks) >= 2 else 0.0
        v = verdict(len(tracks), contacts, with_motion, best, mo, p)
        print(f"{Path(r['path']).name[:33]:<34}{len(tracks):>7}{gap:>7.2f}{mo:>8.2f}{contacts:>9}{with_motion:>7}{best:>6.2f}  {v}")
        key = v.split(" (")[0].split(",")[0]
        tally[key] = tally.get(key, 0) + 1

    print("\nSummary of where videos are lost:")
    for k, n in sorted(tally.items(), key=lambda kv: -kv[1]):
        print(f"  {n:>3}  {k}")


if __name__ == "__main__":
    main()