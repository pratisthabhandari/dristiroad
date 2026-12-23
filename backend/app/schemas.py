from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    phone: str
    role: str | None
    requested_role: str | None = None  # the role the person asked for when registering
    status: str
    rejection_reason: str | None
    has_id_document: bool
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ApproveIn(BaseModel):
    # leave it empty to approve with the role the person asked for
    role: Literal["officer", "uploader"] | None = None


class RejectIn(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


def user_out(doc: dict) -> UserOut:
    """Turn a MongoDB user document into the public response (never includes the password hash)."""
    return UserOut(
        id=str(doc["_id"]),
        name=doc["name"],
        email=doc["email"],
        phone=doc["phone"],
        role=doc.get("role"),
        requested_role=doc.get("requested_role"),
        status=doc["status"],
        rejection_reason=doc.get("rejection_reason"),
        has_id_document=bool(doc.get("id_document")),
        created_at=doc["created_at"],
    )


# ---------- alerts ----------
class SeverityOut(BaseModel):
    score: int
    level: str
    crash_type: str = "unknown"
    factors: dict[str, float] = {}
    version: str | None = None


class AlertOut(BaseModel):
    id: str
    video_id: str | None
    camera_name: str
    location: str
    occurred_at: datetime
    video_time_s: float
    frame: int | None
    confidence: float
    objects: list[str]
    has_snapshot: bool
    has_clip: bool
    severity: int | None = None  # 0-100
    severity_level: str | None = None
    severity_factors: dict[str, float] = {}
    crash_type: str | None = None
    status: Literal["pending", "confirmed", "rejected"]
    review_note: str | None
    reviewed_by: str | None
    reviewed_at: datetime | None
    created_at: datetime


class ReviewIn(BaseModel):
    status: Literal["pending", "confirmed", "rejected"]
    note: str | None = Field(default=None, max_length=300)


class DayCount(BaseModel):
    date: str  # YYYY-MM-DD in the configured local time
    count: int


class StatsOut(BaseModel):
    total: int
    pending: int
    confirmed: int
    rejected: int
    urgent_pending: int = 0  # pending alerts whose severity is High or Critical
    per_day: list[DayCount]


class JobOut(BaseModel):
    id: str
    uploader_name: str
    filename: str
    camera_name: str
    location: str
    status: Literal["queued", "processing", "done", "failed"]
    progress: int
    alert_count: int | None
    duration_s: float | None
    error: str | None
    created_at: datetime
    finished_at: datetime | None


class LiveStartIn(BaseModel):
    source: str = Field(min_length=1, max_length=200)  # "0" for the webcam, or rtsp://... / http://...
    camera_name: str = Field(default="Live camera", max_length=80)
    location: str = Field(default="Camera location", max_length=120)
    show: bool = False  # open the preview window on the computer that runs the backend


class LiveOut(BaseModel):
    id: str
    uploader_name: str
    source: str
    camera_name: str
    location: str
    status: Literal["running", "stopped", "failed"]
    started_at: datetime
    stopped_at: datetime | None
    error: str | None = None


def job_out(doc: dict) -> JobOut:
    return JobOut(
        id=str(doc["_id"]),
        uploader_name=doc.get("uploader_name", "-"),
        filename=doc["filename"],
        camera_name=doc["camera_name"],
        location=doc["location"],
        status=doc["status"],
        progress=int(doc.get("progress") or 0),
        alert_count=doc.get("alert_count"),
        duration_s=doc.get("duration_s"),
        error=doc.get("error"),
        created_at=doc["created_at"],
        finished_at=doc.get("finished_at"),
    )


def live_out(doc: dict) -> LiveOut:
    return LiveOut(
        id=str(doc["_id"]),
        uploader_name=doc.get("uploader_name", "-"),
        source=doc["source"],
        camera_name=doc["camera_name"],
        location=doc["location"],
        status=doc["status"],
        started_at=doc["started_at"],
        stopped_at=doc.get("stopped_at"),
        error=doc.get("error"),
    )


def alert_out(doc: dict) -> AlertOut:
    # Severity is stored as a group of fields; very old alerts may have none, or just a number.
    raw = doc.get("severity")
    sev = SeverityOut.model_validate(raw) if isinstance(raw, dict) else None
    return AlertOut(
        id=str(doc["_id"]),
        video_id=str(doc["video_id"]) if doc.get("video_id") else None,
        camera_name=doc["camera_name"],
        location=doc["location"],
        occurred_at=doc["occurred_at"],
        video_time_s=doc["video_time_s"],
        frame=doc.get("frame"),
        confidence=doc["confidence"],
        objects=doc.get("objects", []),
        has_snapshot=bool(doc.get("snapshot")),
        has_clip=bool(doc.get("clip")),
        severity=sev.score if sev else None,
        severity_level=sev.level if sev else None,
        severity_factors=sev.factors if sev else {},
        crash_type=sev.crash_type if sev else None,
        status=doc["status"],
        review_note=doc.get("review_note"),
        reviewed_by=str(doc["reviewed_by"]) if doc.get("reviewed_by") else None,
        reviewed_at=doc.get("reviewed_at"),
        created_at=doc["created_at"],
    )