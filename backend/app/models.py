"""
MongoDB is schema-less, so this file documents the shape of the documents instead of defining tables.

users:
{
  _id, name, email (lower-case, unique index), phone, password_hash,
  id_document (file name in uploads/ids/), role ("superadmin"|"officer"|"uploader"|None),
  status ("pending"|"approved"|"rejected"), rejection_reason,
  created_at, reviewed_at, reviewed_by (ObjectId of a superadmin)
}

alerts:   (one document per detected accident; created by the detection pipeline)
{
  _id,
  video_id:     ObjectId | None     # the video it was detected in (videos collection, later)
  camera_name:  str                 # copied into the alert so the list needs no join
  location:     str
  occurred_at:  datetime (UTC)      # when the accident happened / was detected
  video_time_s: float               # seconds into the video
  frame:        int | None
  confidence:   float 0..1
  objects:      [str]               # e.g. ["Car", "Motorcycle"]
  snapshot:     str | None          # file name in uploads/evidence/
  clip:         str | None          # file name in uploads/evidence/
  status:       "pending" | "confirmed" | "rejected"
  review_note:  str | None
  reviewed_by:  ObjectId | None     # the officer
  reviewed_at:  datetime | None
  created_at:   datetime
  sample:       bool                # True only for seeded demo data
}
"""
from datetime import datetime, timezone

ROLES = ("superadmin", "officer", "uploader")
STATUSES = ("pending", "approved", "rejected")
ALERT_STATUSES = ("pending", "confirmed", "rejected")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
