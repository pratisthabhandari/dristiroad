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
    status: str
    rejection_reason: str | None
    has_id_document: bool
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ApproveIn(BaseModel):
    role: Literal["officer", "uploader"]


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
        status=doc["status"],
        rejection_reason=doc.get("rejection_reason"),
        has_id_document=bool(doc.get("id_document")),
        created_at=doc["created_at"],
    )


# ---------- alerts ----------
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
    status: Literal["pending", "confirmed", "rejected"]
    review_note: str | None
    reviewed_by: str | None
    reviewed_at: datetime | None
    created_at: datetime
    # Estimated severity (older alerts have none, so every field is optional).
    severity: int | None = None                       # 0-100
    severity_level: str | None = None                 # Low / Moderate / High / Critical
    severity_factors: dict[str, float] | None = None  # impact, vulnerable, overlap, multi, downed, fire_smoke (0..1)
    crash_type: str | None = None                     # head-on / rear-end / angle / scrape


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
    per_day: list[DayCount]


def alert_out(doc: dict) -> AlertOut:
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
        status=doc["status"],
        review_note=doc.get("review_note"),
        reviewed_by=str(doc["reviewed_by"]) if doc.get("reviewed_by") else None,
        reviewed_at=doc.get("reviewed_at"),
        created_at=doc["created_at"],
        severity=doc.get("severity"),
        severity_level=doc.get("severity_level"),
        severity_factors=doc.get("severity_factors"),
        crash_type=doc.get("crash_type"),
    )