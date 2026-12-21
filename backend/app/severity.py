"""
Estimated severity of a detected accident, 0-100, built from things the tracks and the camera can show.

    base = 0.30 * impact + 0.30 * vulnerable + 0.15 * overlap + 0.10 * multi + 0.15 * downed      (each factor 0..1)
    severity = 1 - (1 - base) * (1 - 0.8 * fire_smoke)                                           (fire/smoke pushes it up)

  impact      how hard the crash is: closing speed of the two road users just before contact, how much speed they
              lose, and how abruptly motion changed. Head-on crashes count extra; a scrape (vehicles rubbing past
              each other and carrying on, "drag") counts much less. Speeds are in box lengths per second.
  vulnerable  who is involved: pedestrian 1.0, bicycle 0.9, motorcycle 0.8, bus/truck 0.3, car 0.25
  overlap     how deep the bounding boxes overlap at the peak (intersection / smaller box)
  multi       other road users touching the crash (a pile-up, a pedestrian nearby): 3 others = 1.0
  downed      a pedestrian / cyclist / motorcyclist whose box turns from upright to flat after contact
  fire_smoke  0..1 from a separate fire/smoke model (0 when no such model is given)

The crash type (head-on, rear-end, angle, scrape) is reported next to the score.
Levels: Low < 25, Moderate 25-49, High 50-74, Critical 75+.

IMPORTANT: the weights are expert guesses, not learned. TAD has no severity labels, so this is an "estimated
severity" for ordering alerts, and it cannot be called accurate until officers' ratings are compared with it.
"""
from dataclasses import dataclass

import cv2
import numpy as np

from accident_rules import Event, Params, load_tracks

VULNERABILITY = {0: 1.0, 1: 0.9, 3: 0.8, 5: 0.3, 7: 0.3, 2: 0.25}
RIDERS = {0, 1, 3}  # person, bicycle, motorcycle
WEIGHTS = {"impact": 0.30, "vulnerable": 0.30, "overlap": 0.15, "multi": 0.10, "downed": 0.15}
FIRE_BOOST = 0.8
CLOSING_FOR_MAX = 3.0   # closing speed (box lengths/s) that gives the full closing score
DV_FOR_MAX = 2.0        # speed lost (box lengths/s) that gives the full speed-loss score
SCRAPE_CLOSING = 0.4    # below this closing speed, with both still moving afterwards, it is a scrape
HEAD_ON_BONUS = 1.25
SCRAPE_FACTOR = 0.4
MOVING = 0.3            # box lengths/s: slower than this counts as standing still


@dataclass(frozen=True)
class Severity:
    score: int       # 0-100
    level: str       # Low / Moderate / High / Critical
    factors: dict    # every factor 0..1, plus fire_smoke
    crash_type: str = "unknown"  # head-on / rear-end / angle / scrape


def level_for(score: float) -> str:
    return "Critical" if score >= 75 else "High" if score >= 50 else "Moderate" if score >= 25 else "Low"


def _overlap(a, b) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    area = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return ix * iy / area if area > 0 else 0.0


def _touch_times(x, y, thr: float) -> list:
    """Times (of track y) at which the two tracks' boxes overlap by at least thr."""
    fx = {int(f): i for i, f in enumerate(x.frames)}
    return [float(y.t[j]) for j, f in enumerate(y.frames)
            if int(f) in fx and _overlap(x.box[fx[int(f)]], y.box[j]) >= thr]


def _median(tr, values, lo: float, hi: float) -> float:
    v = values[(tr.t >= lo) & (tr.t < hi)]
    v = v[~np.isnan(v)]
    return float(np.median(v)) if len(v) else float("nan")


def _build(factors: dict, fire_smoke: float, crash_type: str = "unknown") -> Severity:
    factors = {k: float(np.clip(v, 0, 1)) for k, v in factors.items()}
    base = sum(WEIGHTS[k] * factors[k] for k in WEIGHTS)
    fire = float(np.clip(fire_smoke, 0, 1))
    score = 100 * (1 - (1 - base) * (1 - FIRE_BOOST * fire))
    return Severity(score=int(round(score)), level=level_for(score),
                    factors={**{k: round(v, 2) for k, v in factors.items()}, "fire_smoke": round(fire, 2)},
                    crash_type=crash_type)


def _motion_before(tr, t_c: float, window: float):
    """(vx, vy, x, y, size) just before t_c: velocity in px/s, last position, mean box diagonal. None if too few samples."""
    m = (tr.t >= t_c - window) & (tr.t < t_c)
    idx = np.where(m)[0]
    if len(idx) < 2 or tr.t[idx[-1]] <= tr.t[idx[0]]:
        return None
    dt = tr.t[idx[-1]] - tr.t[idx[0]]
    return ((tr.cx[idx[-1]] - tr.cx[idx[0]]) / dt, (tr.cy[idx[-1]] - tr.cy[idx[0]]) / dt,
            tr.cx[idx[-1]], tr.cy[idx[-1]], float(np.mean(tr.diag[idx])))


def _crash_geometry(a, b, t_c: float, window: float):
    """(closing speed in box lengths/s, cosine between their headings or None). Closing > 0 = moving towards each other."""
    ma, mb = _motion_before(a, t_c, window), _motion_before(b, t_c, window)
    if ma is None or mb is None:
        return 0.0, None
    r = np.array([mb[2] - ma[2], mb[3] - ma[3]])
    dist = float(np.linalg.norm(r))
    v_rel = np.array([mb[0] - ma[0], mb[1] - ma[1]])
    size = (ma[4] + mb[4]) / 2
    closing = float(-(r @ v_rel) / dist / size) if dist > 1e-6 and size > 0 else 0.0
    va, vb = np.array(ma[:2]), np.array(mb[:2])
    na, nb = float(np.linalg.norm(va)) / ma[4], float(np.linalg.norm(vb)) / mb[4]
    cos = float(va @ vb / (np.linalg.norm(va) * np.linalg.norm(vb))) if na >= MOVING and nb >= MOVING else None
    return closing, cos


def assess(csv_path, event: Event, p: Params = Params(), fire_smoke: float = 0.0) -> Severity:
    """Severity of one detected incident. csv_path is the track file the event came from."""
    tracks = {t.id: t for t in load_tracks(csv_path, p)}
    a, b = tracks.get(event.track_a), tracks.get(event.track_b)
    vuln_of = lambda cls: VULNERABILITY.get(cls, 0.25)  # noqa: E731
    if a is None or b is None:  # tracks too short to analyse: use what the event itself carries
        return _build({"impact": event.motion, "vulnerable": max(vuln_of(event.cls_a), vuln_of(event.cls_b)),
                       "overlap": event.overlap, "multi": 0.0, "downed": 0.0}, fire_smoke)

    touch = [t for t in _touch_times(a, b, p.contact_iomin) if t >= event.t_s - 0.5]
    t_c = min(touch) if touch else event.t_s  # moment these two actually touched

    # impact: closing speed, speed lost, abruptness; head-on counts extra, a scrape counts much less
    closing, cos = _crash_geometry(a, b, t_c, p.window_s)
    v_before = [_median(tr, tr.speed, t_c - p.window_s, t_c) for tr in (a, b)]
    v_after = [_median(tr, tr.speed, t_c, t_c + p.window_s) for tr in (a, b)]
    lost = [max((0.0 if np.isnan(vb) else vb) - (0.0 if np.isnan(va) else va), 0.0) for vb, va in zip(v_before, v_after)]
    keeps_moving = all(not np.isnan(vb) and not np.isnan(va) and vb > 0 and va / vb > 0.7
                       for vb, va in zip(v_before, v_after))
    if closing < SCRAPE_CLOSING and keeps_moving:
        crash_type = "scrape"
    elif cos is not None and cos < -0.5:
        crash_type = "head-on"
    elif cos is not None and cos > 0.5:
        crash_type = "rear-end"
    else:
        crash_type = "angle"
    impact = (0.45 * np.clip(closing / CLOSING_FOR_MAX, 0, 1) + 0.30 * np.clip(max(lost) / DV_FOR_MAX, 0, 1)
              + 0.25 * event.motion)
    impact *= SCRAPE_FACTOR if crash_type == "scrape" else HEAD_ON_BONUS if crash_type == "head-on" else 1.0

    # others touching the crash (pile-up, pedestrian nearby)
    involved, others = [a, b], 0
    for tr in tracks.values():
        if tr.id in (a.id, b.id) or tr.t[-1] < t_c - 0.5 or tr.t[0] > t_c + 2.0:
            continue
        if any(t_c - 0.5 <= t <= t_c + 2.0 for x in (a, b) for t in _touch_times(x, tr, p.contact_iomin)):
            involved.append(tr)
            others += 1
    multi = np.clip(others / 3, 0, 1)

    vulnerable = max(vuln_of(tr.cls) for tr in involved)

    # downed: an upright rider/pedestrian (tall box) becomes flat (wide box) after contact
    downed = 0.0
    for tr in involved:
        if tr.cls not in RIDERS:
            continue
        aspect = (tr.box[:, 3] - tr.box[:, 1]) / np.maximum(tr.box[:, 2] - tr.box[:, 0], 1e-6)
        before, after = _median(tr, aspect, t_c - 1.0, t_c), _median(tr, aspect, t_c + 0.5, t_c + 2.5)
        if np.isnan(before) or np.isnan(after) or before <= 0:
            continue
        downed = max(downed, float(np.clip(((1 - after / before) - 0.2) / 0.4, 0, 1)))

    return _build({"impact": impact, "vulnerable": vulnerable, "overlap": event.overlap,
                   "multi": multi, "downed": downed}, fire_smoke, crash_type)


class FireSmokeDetector:
    """
    Fire / smoke needs its own model: the standard COCO YOLO weights have no fire or smoke class.
    Give it a YOLO weights file trained on fire and smoke (class names containing "fire", "flame" or "smoke").
    """

    def __init__(self, weights: str, conf: float = 0.25):
        from ultralytics import YOLO

        self.model, self.conf = YOLO(weights), conf
        self.names = {i: str(n).lower() for i, n in self.model.names.items()}

    def score(self, frames) -> float:
        """0..1. A detection in at least two frames counts fully, a single frame counts half (could be a glare)."""
        best, hits = 0.0, 0
        for img in frames:
            r = self.model.predict(img, conf=self.conf, verbose=False)[0]
            found = [s for c, s in zip(r.boxes.cls.int().tolist(), r.boxes.conf.tolist())
                     if any(k in self.names.get(c, "") for k in ("fire", "flame", "smoke"))]
            if found:
                hits += 1
                best = max(best, max(found))
        return best if hits >= 2 else 0.5 * best


def frames_from_video(path, t_s: float, offsets=(0.0, 1.0, 2.0, 3.0)) -> list:
    """A few frames from a video file, starting at t_s, for the fire/smoke check."""
    cap = cv2.VideoCapture(str(path))
    frames = []
    for o in offsets:
        cap.set(cv2.CAP_PROP_POS_MSEC, (t_s + o) * 1000)
        ok, img = cap.read()
        if ok:
            frames.append(img)
    cap.release()
    return frames