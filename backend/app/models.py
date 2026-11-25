"""
MongoDB is schema-less, so this file documents the shape of a document in the
`users` collection instead of defining a table.

users:
{
  _id:              ObjectId,
  name:             str,
  email:            str   (lower-case, unique index),
  phone:            str,
  password_hash:    str,
  id_document:      str | None   (file name inside uploads/ids/),
  role:             "superadmin" | "officer" | "uploader" | None   (None until approved),
  status:           "pending" | "approved" | "rejected",
  rejection_reason: str | None,
  created_at:       datetime (UTC),
  reviewed_at:      datetime | None,
  reviewed_by:      ObjectId | None
}
"""
from datetime import datetime, timezone

ROLES = ("superadmin", "officer", "uploader")
STATUSES = ("pending", "approved", "rejected")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
