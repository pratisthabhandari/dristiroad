from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pymongo import ReturnDocument

from ..config import settings
from ..database import get_db
from ..deps import require_roles
from ..models import utcnow
from ..schemas import AlertOut, DayCount, ReviewIn, StatsOut, alert_out

router = APIRouter()
staff = require_roles("officer", "superadmin")  # one shared dependency for every alert endpoint


def _oid(alert_id: str) -> ObjectId:
    try:
        return ObjectId(alert_id)
    except (InvalidId, TypeError):
        raise HTTPException(404, "Alert not found.")


@router.get("", response_model=list[AlertOut])
async def list_alerts(
    status: Literal["pending", "confirmed", "rejected"] | None = None,
    sort: Literal["newest", "severity"] = "newest",
    limit: int = Query(50, ge=1, le=500),
    skip: int = Query(0, ge=0),
    db=Depends(get_db),
    _: dict = Depends(staff),
):
    query = {"status": status} if status else {}
    # most severe first (alerts without a severity score come last), or simply newest first
    order = [("severity.score", -1), ("occurred_at", -1)] if sort == "severity" else [("occurred_at", -1)]
    docs = await db.alerts.find(query).sort(order).skip(skip).limit(limit).to_list(length=limit)
    return [alert_out(d) for d in docs]


@router.get("/stats", response_model=StatsOut)
async def stats(db=Depends(get_db), _: dict = Depends(staff)):
    offset = timezone(timedelta(minutes=settings.tz_offset_minutes))
    today = datetime.now(offset).date()
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]  # last 7 days, oldest first
    start = datetime.combine(days[0], datetime.min.time(), tzinfo=offset)

    sign = "+" if settings.tz_offset_minutes >= 0 else "-"
    hours, minutes = divmod(abs(settings.tz_offset_minutes), 60)
    tz_str = f"{sign}{hours:02d}:{minutes:02d}"

    by_status_cur = await db.alerts.aggregate([{"$group": {"_id": "$status", "n": {"$sum": 1}}}])
    by_status = {d["_id"]: d["n"] for d in await by_status_cur.to_list(length=None)}

    per_day_cur = await db.alerts.aggregate([
        {"$match": {"occurred_at": {"$gte": start}}},
        {"$group": {"_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$occurred_at", "timezone": tz_str}},
                    "n": {"$sum": 1}}},
    ])
    per_day = {d["_id"]: d["n"] for d in await per_day_cur.to_list(length=None)}

    urgent = await db.alerts.count_documents({"status": "pending", "severity.score": {"$gte": 50}})

    return StatsOut(
        total=sum(by_status.values()),
        pending=by_status.get("pending", 0),
        confirmed=by_status.get("confirmed", 0),
        rejected=by_status.get("rejected", 0),
        urgent_pending=urgent,
        per_day=[DayCount(date=d.isoformat(), count=per_day.get(d.isoformat(), 0)) for d in days],
    )


@router.get("/{alert_id}", response_model=AlertOut)
async def get_alert(alert_id: str, db=Depends(get_db), _: dict = Depends(staff)):
    doc = await db.alerts.find_one({"_id": _oid(alert_id)})
    if doc is None:
        raise HTTPException(404, "Alert not found.")
    return alert_out(doc)


@router.get("/{alert_id}/snapshot")
async def get_snapshot(alert_id: str, db=Depends(get_db), _: dict = Depends(staff)):
    doc = await db.alerts.find_one({"_id": _oid(alert_id)}, {"snapshot": 1})
    if doc is None or not doc.get("snapshot"):
        raise HTTPException(404, "No snapshot for this alert.")

    base = (Path(settings.upload_dir) / "evidence").resolve()
    path = (base / doc["snapshot"]).resolve()
    if base not in path.parents or not path.is_file():
        raise HTTPException(404, "No snapshot for this alert.")
    return FileResponse(path)  # content type is guessed from the file extension


@router.get("/{alert_id}/clip")
async def get_clip(alert_id: str, db=Depends(get_db), _: dict = Depends(staff)):
    doc = await db.alerts.find_one({"_id": _oid(alert_id)}, {"clip": 1})
    if doc is None or not doc.get("clip"):
        raise HTTPException(404, "No video clip for this alert.")

    base = (Path(settings.upload_dir) / "evidence").resolve()
    path = (base / doc["clip"]).resolve()
    if base not in path.parents or not path.is_file():
        raise HTTPException(404, "No video clip for this alert.")
    return FileResponse(path, media_type="video/mp4")


@router.post("/{alert_id}/review", response_model=AlertOut)
async def review_alert(alert_id: str, body: ReviewIn, db=Depends(get_db), user: dict = Depends(staff)):
    reopened = body.status == "pending"
    updated = await db.alerts.find_one_and_update(
        {"_id": _oid(alert_id)},
        {"$set": {
            "status": body.status,
            "review_note": body.note,
            "reviewed_by": None if reopened else user["_id"],
            "reviewed_at": None if reopened else utcnow(),
        }},
        return_document=ReturnDocument.AFTER,
    )
    if updated is None:
        raise HTTPException(404, "Alert not found.")
    return alert_out(updated)