"""
Find out WHY the rules miss accidents: no detections? no contact between tracks? contact but no abrupt motion?
Reads the same track CSVs as evaluate_rules.py. Uses only the chosen split (default val), never test.

Run from the repo root with the .venv active:
    python scripts/diagnose_rules.py
    python scripts/diagnose_rules.py --split train --show 25
"""
import argparse
import csv
from pathlib import Path

import numpy as np

from accident_rules import MOTOR, Params, analyze, load_tracks

parser = argparse.ArgumentParser()
parser.add_argument("--splits-csv", default=r"D:\dristiroad-data\processed\splits.csv")
parser.add_argument("--tracks-dir", default=r"D:\dristiroad-data\processed\tracks")
parser.add_argument("--split", default="val")
parser.add_argument("--show", type=int, default=15, help="how many accident videos to list individually")
args = parser.parse_args()

if args.split == "test":
    raise SystemExit("Diagnose on val or train. The test set is kept for the final numbers only.")

p = Params()
TRACKS = Path(args.tracks_dir)

with open(args.splits_csv, newline="", encoding="utf-8") as f:
    rows = [r for r in csv.DictReader(f) if r["split"] == args.split]

info = []
for r in rows:
    path = TRACKS / Path(r["path"]).with_suffix(".csv")
    if not path.exists():
        continue
    with open(path, newline="", encoding="utf-8") as f:
        raw = list(csv.DictReader(f))
    tracks = load_tracks(path, p)
    vehicles = [t for t in tracks if t.cls in MOTOR]
    events = analyze(path, p)
    info.append({
        "name": Path(r["path"]).name, "label": r["label"], "w": int(float(r["width"])), "h": int(float(r["height"])),
        "rows": len(raw), "raw_tracks": len({x["track_id"] for x in raw}), "tracks": len(tracks), "vehicles": len(vehicles),
        "med_len": float(np.median([len(t.t) for t in tracks])) if tracks else 0.0,
        "contacts": len(events), "max_motion": max((e.motion for e in events), default=0.0),
        "max_score": max((e.score for e in events), default=0.0),
    })

if not info:
    raise SystemExit("No track files found for this split.")

print(f"\nStage-by-stage on the {args.split} split (how far do videos get before the rules lose them?)\n")
print(f"{'':<46}{'accident':>10}{'normal':>10}")
stages = [
    ("videos", lambda v: True),
    ("any detection at all", lambda v: v["rows"] > 0),
    ("at least 2 tracks kept (>= 4 samples each)", lambda v: v["tracks"] >= 2),
    ("at least 2 vehicle tracks", lambda v: v["vehicles"] >= 2),
    ("at least 1 contact (boxes overlap)", lambda v: v["contacts"] >= 1),
    ("contact + abrupt motion (motion >= 0.3)", lambda v: v["max_motion"] >= 0.3),
    ("score >= 0.5 (would alert)", lambda v: v["max_score"] >= 0.5),
]
for name, test in stages:
    a = sum(test(v) for v in info if v["label"] == "accident")
    n = sum(test(v) for v in info if v["label"] == "normal")
    print(f"{name:<46}{a:>10}{n:>10}")

for label in ("accident", "normal"):
    sub = [v for v in info if v["label"] == label]
    if sub:
        print(f"\n{label}: median tracks/video {np.median([v['tracks'] for v in sub]):.0f}, "
              f"median track length {np.median([v['med_len'] for v in sub]):.0f} samples, "
              f"median contacts/video {np.median([v['contacts'] for v in sub]):.0f}")

res = sorted({(v["w"], v["h"]) for v in info})
print("\nResolutions in this split:", ", ".join(f"{w}x{h}" for w, h in res[:6]))

print(f"\nFirst {args.show} accident videos:")
print(f"{'video':<28}{'res':>11}{'rows':>6}{'tracks':>7}{'veh':>5}{'medlen':>7}{'contacts':>9}{'motion':>8}{'score':>7}")
for v in [x for x in info if x["label"] == "accident"][: args.show]:
    print(f"{v['name']:<28}{str(v['w']) + 'x' + str(v['h']):>11}{v['rows']:>6}{v['tracks']:>7}{v['vehicles']:>5}"
          f"{v['med_len']:>7.0f}{v['contacts']:>9}{v['max_motion']:>8.2f}{v['max_score']:>7.2f}")

print("""
How to read it:
  - big drop at 'any detection' or 'at least 2 tracks'  -> the detector/tracker is the problem (small vehicles, low confidence)
  - drop at 'contact'                                    -> accidents are not two overlapping tracked road users
  - drop at 'abrupt motion'                              -> the speed / swerve rules are too strict or tracks too short""")