"""
Builds a valid alert document. Used by the seed script now, and by the detection pipeline later,
so every alert has exactly the same shape no matter who creates it.
(No database or OpenCV imports here on purpose: it works anywhere.)
"""
from datetime import datetime, timezone


def new_alert_doc(
    *,
    camera_name: str,
    location: str,
    occurred_at: datetime,
    video_time_s: float,
    confidence: float,
    objects: list[str],
    frame: int | None = None,
    snapshot: str | None = None,
    clip: str | None = None,
    video_id=None,
    severity: dict | None = None,
    sample: bool = False,
) -> dict:
    if not 0.0 <= confidence <= 1.0:
        raise ValueError("confidence must be between 0 and 1")
    if occurred_at.tzinfo is None:  # treat naive times as UTC
        occurred_at = occurred_at.replace(tzinfo=timezone.utc)
    return {
        "video_id": video_id,
        "camera_name": camera_name,
        "location": location,
        "occurred_at": occurred_at,
        "video_time_s": round(float(video_time_s), 2),
        "frame": frame,
        "confidence": round(float(confidence), 3),
        "objects": list(objects),
        "snapshot": snapshot,
        "clip": clip,
        "status": "pending",
        "review_note": None,
        "reviewed_by": None,
        "reviewed_at": None,
        "severity": severity,  # {"score", "level", "crash_type", "factors", "version"} or None
        "created_at": datetime.now(timezone.utc),
        "sample": sample,
    }