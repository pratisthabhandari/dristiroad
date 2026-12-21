"""
Measure the rule-based accident detector on the TAD videos (needs the track CSVs from run_tracking.py).

Run from the repo root with the .venv active:
    python scripts/evaluate_rules.py                 # tune the alert threshold on val, report val + test
    python scripts/evaluate_rules.py --grid          # try several rule settings on val (no test numbers shown)
    python scripts/evaluate_rules.py --threshold 0.6 # skip tuning and use this threshold
    python scripts/evaluate_rules.py --iomin 0.2 --decel-drop 0.5   # change rule settings

Method (so the test set stays honest):
  * Everything is tuned on the VAL split only. The TEST split is only evaluated, never tuned on.
  * The threshold is the one with the best (recall - false alarm rate). That does not depend on how many
    accident vs normal videos a split has, which matters here: val is ~70% accident, test is 50%.
  * Recall and false-alarm rate come with 95% Wilson confidence intervals, because the test set is small.
  * Alert delay = first alert time - the accident time you marked with annotate_accident_time.py.
"""
import argparse
import csv
import math
from dataclasses import replace
from pathlib import Path

import numpy as np

from accident_rules import Params, analyze, incidents, video_score

parser = argparse.ArgumentParser()
parser.add_argument("--splits-csv", default=r"D:\dristiroad-data\processed\splits.csv")
parser.add_argument("--tracks-dir", default=r"D:\dristiroad-data\processed\tracks")
parser.add_argument("--times-csv", default=r"D:\dristiroad-data\processed\accident_times.csv")
parser.add_argument("--out-dir", default=r"D:\dristiroad-data\processed\results")
parser.add_argument("--tune-split", default="val")
parser.add_argument("--eval-split", default="test")
parser.add_argument("--threshold", type=float, default=None)
parser.add_argument("--grid", action="store_true")
parser.add_argument("--iomin", type=float)
parser.add_argument("--decel-drop", type=float)
parser.add_argument("--turn-deg", type=float)
parser.add_argument("--v-min", type=float)
parser.add_argument("--window", type=float)
parser.add_argument("--min-contact", type=int)
args = parser.parse_args()

TRACKS, OUT = Path(args.tracks_dir), Path(args.out_dir)
THRESHOLDS = [round(x, 2) for x in np.arange(0.10, 0.951, 0.05)]


def make_params():
    p = Params()
    over = {"contact_iomin": args.iomin, "decel_drop": args.decel_drop, "turn_deg": args.turn_deg,
            "v_min": args.v_min, "window_s": args.window, "min_contact_samples": args.min_contact}
    return replace(p, **{k: v for k, v in over.items() if v is not None})


def load_videos(split):
    with open(args.splits_csv, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["split"] == split]
    videos, missing = [], 0
    for r in rows:
        path = TRACKS / Path(r["path"]).with_suffix(".csv")
        if path.exists():
            videos.append({"path": r["path"], "label": r["label"], "track_file": path})
        else:
            missing += 1
    return videos, missing


def run(videos, p):
    for v in videos:
        v["events"] = analyze(v["track_file"], p)
        v["score"] = video_score(v["events"])


def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    ph = k / n
    d = 1 + z * z / n
    c = ph + z * z / (2 * n)
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d


def auc(videos):
    pos = [v["score"] for v in videos if v["label"] == "accident"]
    neg = [v["score"] for v in videos if v["label"] == "normal"]
    if not pos or not neg:
        return float("nan")
    wins = sum((a > b) + 0.5 * (a == b) for a in pos for b in neg)
    return wins / (len(pos) * len(neg))


def counts(videos, thr):
    tp = sum(v["label"] == "accident" and v["score"] >= thr for v in videos)
    fn = sum(v["label"] == "accident" and v["score"] < thr for v in videos)
    fp = sum(v["label"] == "normal" and v["score"] >= thr for v in videos)
    tn = sum(v["label"] == "normal" and v["score"] < thr for v in videos)
    return tp, fn, fp, tn


def best_threshold(videos):
    best = None
    for thr in THRESHOLDS:
        tp, fn, fp, tn = counts(videos, thr)
        tpr = tp / (tp + fn) if tp + fn else 0.0
        fpr = fp / (fp + tn) if fp + tn else 0.0
        key = (tpr - fpr, thr)  # ties go to the higher threshold = fewer false alarms
        if best is None or key > best[0]:
            best = (key, thr)
    return best[1]


def load_times():
    try:
        with open(args.times_csv, newline="", encoding="utf-8") as f:
            return {r["path"]: float(r["accident_time_s"]) for r in csv.DictReader(f) if r["status"] == "marked"}
    except FileNotFoundError:
        return {}


def report(name, videos, thr, p, times):
    tp, fn, fp, tn = counts(videos, thr)
    n_acc, n_norm = tp + fn, fp + tn
    rec, fpr = (tp / n_acc if n_acc else float("nan")), (fp / n_norm if n_norm else float("nan"))
    prec = tp / (tp + fp) if tp + fp else float("nan")
    f1 = 2 * prec * rec / (prec + rec) if tp and not math.isnan(prec) else 0.0
    rl, rh = wilson(tp, n_acc)
    fl, fh = wilson(fp, n_norm)

    print(f"\n=== {name}: {len(videos)} videos ({n_acc} accident, {n_norm} normal) at threshold {thr:.2f} ===")
    print(f"                 predicted accident   predicted normal")
    print(f"  real accident  {tp:>18}   {fn:>16}")
    print(f"  real normal    {fp:>18}   {tn:>16}")
    print(f"  recall (accidents caught)   {rec:6.1%}   95% CI {rl:.0%}-{rh:.0%}")
    print(f"  false alarm rate (normal)   {fpr:6.1%}   95% CI {fl:.0%}-{fh:.0%}")
    print(f"  precision {prec:6.1%}   F1 {f1:.2f}   ROC AUC {auc(videos):.2f}  (precision depends on the accident share of this split)")

    delays = []
    for v in videos:
        v["pred"] = v["score"] >= thr
        inc = incidents(v["events"], thr, p.merge_gap_s)
        v["first_alert_s"] = inc[0].t_s if inc else None
        if v["label"] == "accident" and v["pred"] and v["path"] in times and inc:
            delays.append(inc[0].t_s - times[v["path"]])
    if delays:
        d = np.array(delays)
        print(f"  alert delay vs your marks ({len(d)} videos): median {np.median(d):+.1f}s, mean {d.mean():+.1f}s, "
              f"within 2s {np.mean(np.abs(d) <= 2):.0%}, alert before the marked time: {int((d < -1).sum())}")
    elif n_acc:
        print("  alert delay: no annotated accident videos were detected in this split")

    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / f"predictions_{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["path", "label", "score", "predicted_accident", "first_alert_s", "marked_accident_s"])
        for v in videos:
            w.writerow([v["path"], v["label"], round(v["score"], 3), v["pred"],
                        "" if v["first_alert_s"] is None else round(v["first_alert_s"], 2), times.get(v["path"], "")])


def main():
    p = make_params()
    tune, tune_missing = load_videos(args.tune_split)
    if tune_missing:
        print(f"Note: {tune_missing} {args.tune_split} videos have no tracks yet (run scripts/run_tracking.py).")
    if not tune:
        raise SystemExit(f"No tracks found for the '{args.tune_split}' split in {TRACKS}.")

    if args.grid:
        print(f"Rule settings compared on {args.tune_split} only ({len(tune)} videos):\n")
        print(f"{'iomin':>7}{'decel':>7}{'turn':>6}{'AUC':>7}{'best thr':>10}{'recall':>8}{'FPR':>7}")
        for io in (0.08, 0.12, 0.20):
            for dd in (0.5, 0.7, 0.9):
                for td in (45.0, 60.0):
                    q = replace(p, contact_iomin=io, decel_drop=dd, turn_deg=td)
                    run(tune, q)
                    thr = best_threshold(tune)
                    tp, fn, fp, tn = counts(tune, thr)
                    print(f"{io:>7}{dd:>7}{td:>6.0f}{auc(tune):>7.2f}{thr:>10.2f}{tp / max(tp + fn, 1):>8.0%}{fp / max(fp + tn, 1):>7.0%}")
        print("\nPick a row (high AUC, low false alarms), then rerun with e.g. --iomin 0.12 --decel-drop 0.7")
        return

    run(tune, p)
    thr = args.threshold if args.threshold is not None else best_threshold(tune)
    times = load_times()
    print(f"Rule settings: {p}")
    print(f"Threshold: {thr:.2f} " + ("(given)" if args.threshold is not None else f"(tuned on {args.tune_split})"))
    report(args.tune_split, tune, thr, p, times)

    test, test_missing = load_videos(args.eval_split)
    if test_missing:
        print(f"\nNote: {test_missing} {args.eval_split} videos have no tracks yet.")
    if test:
        run(test, p)
        report(args.eval_split, test, thr, p, times)
        print(f"\nPredictions saved in {OUT}. Report the {args.eval_split} numbers; do not tune on them.")


if __name__ == "__main__":
    main()