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
  source:       str | None          # who made it: "upload", "live-camera", "tad-test", ...
}

video_jobs:  (one document per video an uploader sends)
{
  _id, uploader_id, uploader_name,
  filename:     str                 # the name the uploader sent
  stored_name:  str                 # file name in uploads/videos/
  camera_name, location,
  size_bytes:   int,
  status:       "queued" | "processing" | "done" | "failed",
  progress:     int 0..100,
  alert_count:  int | None          # how many accidents were found
  duration_s:   float | None,
  error:        str | None,
  created_at, started_at, finished_at
}

live_sessions:  (one document per started live camera)
{
  _id, uploader_id, uploader_name,
  source:       str                 # "0" for the webcam, or an rtsp:// address
  camera_name, location,
  status:       "running" | "stopped" | "failed",
  error:        str | None,
  started_at, stopped_at
}
"""
from datetime import datetime, timezone

ROLES = ("superadmin", "officer", "uploader")
STATUSES = ("pending", "approved", "rejected")
ALERT_STATUSES = ("pending", "confirmed", "rejected")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
