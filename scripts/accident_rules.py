"""
Rule-based accident analysis on the tracks written by run_tracking.py (YOLO + ByteTrack).

The idea, in plain words:  an accident = two road users make CONTACT (their boxes overlap)
AND at least one of them shows an abrupt change in motion around that moment
(it suddenly loses speed, or swerves).  Overlap alone is not enough, because a car passing
behind another car also overlaps in the picture without any crash.

    score = sqrt( overlap_term * motion_term )          both terms are 0..1

Speeds are measured in "box lengths per second" so near and far vehicles are comparable.
Every number that matters is a field of Params, so it can be tuned on the validation set.

Known limits (say so in your report): crashes with a single vehicle (barrier, pole), accidents
the detector never sees, and heavy occlusion are not handled by these rules.
"""
import csv
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

CLS_NAME = {0: "Person", 1: "Bicycle", 2: "Car", 3: "Motorcycle", 5: "Bus", 7: "Truck"}
MOTOR = {2, 3, 5, 7}
MAX_GAP_S = 1.0  # a track that disappears for longer than this has no speed estimate across the gap


@dataclass(frozen=True)
class Params:
    min_track_samples: int = 4    # ignore tracks seen in fewer sampled frames
    contact_iomin: float = 0.12   # overlap (intersection / smaller box) that counts as contact
    min_contact_samples: int = 2  # contact must last this many sampled frames
    v_min: float = 0.8            # a road user must have been moving at least this fast (box lengths/s)
    decel_drop: float = 0.7       # fraction of speed lost that gives the maximum "sudden stop" score
    turn_deg: float = 60.0        # heading change that gives the maximum "swerve" score
    window_s: float = 1.0         # how long before / after contact the motion is compared
    merge_gap_s: float = 3.0      # events closer than this belong to one incident


@dataclass(frozen=True)
class Event:
    t_s: float
    frame: int
    score: float
    overlap: float
    motion: float
    track_a: int
    track_b: int
    cls_a: int
    cls_b: int


@dataclass
class Track:
    id: int
    cls: int
    frames: np.ndarray
    t: np.ndarray
    box: np.ndarray    # N x 4, raw boxes (x1, y1, x2, y2)
    cx: np.ndarray     # smoothed centre
    cy: np.ndarray
    diag: np.ndarray
    speed: np.ndarray  # box lengths per second, one value per sample


def _smooth(a):
    if len(a) < 3:
        return a.copy()
    s = np.convolve(a, np.ones(3) / 3, mode="same")
    s[0], s[-1] = a[0], a[-1]
    return s


def load_tracks(csv_path, p: Params):
    rows = {}
    with open(csv_path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.setdefault(int(r["track_id"]), []).append(r)

    tracks = []
    for tid, rs in rows.items():
        if len(rs) < p.min_track_samples:
            continue
        rs.sort(key=lambda r: int(r["frame"]))
        box = np.array([[float(r["x1"]), float(r["y1"]), float(r["x2"]), float(r["y2"])] for r in rs])
        t = np.array([float(r["t_s"]) for r in rs])
        cx, cy = _smooth((box[:, 0] + box[:, 2]) / 2), _smooth((box[:, 1] + box[:, 3]) / 2)
        diag = np.hypot(box[:, 2] - box[:, 0], box[:, 3] - box[:, 1])

        dt = np.diff(t)
        step = np.hypot(np.diff(cx), np.diff(cy))
        with np.errstate(divide="ignore", invalid="ignore"):
            v = step / (((diag[1:] + diag[:-1]) / 2) * dt)
        v[(dt <= 0) | (dt > MAX_GAP_S)] = np.nan
        speed = np.concatenate([[v[0]], v])

        tracks.append(Track(
            id=tid, cls=Counter(int(r["cls"]) for r in rs).most_common(1)[0][0],
            frames=np.array([int(r["frame"]) for r in rs]), t=t, box=box,
            cx=cx, cy=cy, diag=diag, speed=speed,
        ))
    return tracks


def _iomin(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    area = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return ix * iy / area if area > 0 else 0.0


def motion_change(tr: Track, t0: float, p: Params) -> float:
    """0..1: how abruptly this track slowed down or changed direction around time t0."""
    before = (tr.t >= t0 - p.window_s) & (tr.t < t0)
    after = (tr.t >= t0) & (tr.t <= t0 + p.window_s)
    sb, sa = tr.speed[before], tr.speed[after]
    sb, sa = sb[~np.isnan(sb)], sa[~np.isnan(sa)]
    if len(sb) < 2 or len(sa) < 1:
        return 0.0
    v_before, v_after = float(np.median(sb)), float(np.median(sa))
    if v_before < p.v_min:  # it was not really moving, so nothing "suddenly" happened
        return 0.0

    drop = 1.0 - v_after / v_before
    decel = float(np.clip((drop - 0.2) / max(p.decel_drop - 0.2, 1e-6), 0, 1))

    turn = 0.0
    ib, ia = np.where(before)[0], np.where(after)[0]
    if len(ib) >= 2 and len(ia) >= 2:
        vb = np.array([tr.cx[ib[-1]] - tr.cx[ib[0]], tr.cy[ib[-1]] - tr.cy[ib[0]]])
        va = np.array([tr.cx[ia[-1]] - tr.cx[ia[0]], tr.cy[ia[-1]] - tr.cy[ia[0]]])
        d = float(np.mean(tr.diag[ib[0]: ia[-1] + 1]))
        nb, na = np.linalg.norm(vb), np.linalg.norm(va)
        if nb >= 0.3 * d and na >= 0.3 * d:  # both stretches must be real movement to have a direction
            ang = np.degrees(np.arccos(np.clip(np.dot(vb, va) / (nb * na), -1, 1)))
            turn = float(np.clip((ang - 20) / max(p.turn_deg - 20, 1e-6), 0, 1))
    return max(decel, turn)


def analyze(csv_path, p: Params = Params()) -> list[Event]:
    """All contact events in one video with their scores (not yet filtered by a threshold)."""
    tracks = load_tracks(csv_path, p)
    if len(tracks) < 2:
        return []

    all_frames = sorted({int(f) for tr in tracks for f in tr.frames})
    step = int(np.median(np.diff(all_frames))) if len(all_frames) > 1 else 1

    by_frame = {}
    for ti, tr in enumerate(tracks):
        for k, f in enumerate(tr.frames):
            by_frame.setdefault(int(f), []).append((ti, k))

    hits = {}  # (track i, track j) -> [(frame, t, iomin)]
    for f, items in by_frame.items():
        for x in range(len(items)):
            for y in range(x + 1, len(items)):
                (ti, ki), (tj, kj) = items[x], items[y]
                if tracks[ti].cls not in MOTOR and tracks[tj].cls not in MOTOR:
                    continue  # a person next to a person is not a road accident
                io = _iomin(tracks[ti].box[ki], tracks[tj].box[kj])
                if io >= p.contact_iomin:
                    hits.setdefault((ti, tj), []).append((f, float(tracks[ti].t[ki]), io))

    events = []
    for (ti, tj), hs in hits.items():
        hs.sort()
        segments, cur = [], [hs[0]]
        for h in hs[1:]:
            if h[0] - cur[-1][0] <= 2 * step:
                cur.append(h)
            else:
                segments.append(cur)
                cur = [h]
        segments.append(cur)

        for seg in segments:
            if len(seg) < p.min_contact_samples:
                continue
            frame0, t0, _ = seg[0]
            peak = max(h[2] for h in seg)
            overlap = float(np.clip(peak / 0.4, 0, 1))
            motion = max(motion_change(tracks[ti], t0, p), motion_change(tracks[tj], t0, p))
            events.append(Event(
                t_s=t0, frame=frame0, score=float(np.sqrt(overlap * motion)), overlap=overlap, motion=motion,
                track_a=tracks[ti].id, track_b=tracks[tj].id, cls_a=tracks[ti].cls, cls_b=tracks[tj].cls,
            ))
    return sorted(events, key=lambda e: e.t_s)


def incidents(events, threshold: float, merge_gap_s: float = 3.0) -> list[Event]:
    """Events at or above the threshold, merged into incidents. Time = first contact, details = best event."""
    hits = sorted((e for e in events if e.score >= threshold), key=lambda e: e.t_s)
    groups = []
    for e in hits:
        if groups and e.t_s - groups[-1][-1].t_s <= merge_gap_s:
            groups[-1].append(e)
        else:
            groups.append([e])
    return [replace(max(g, key=lambda e: e.score), t_s=g[0].t_s, frame=g[0].frame) for g in groups]


def video_score(events) -> float:
    return max((e.score for e in events), default=0.0)