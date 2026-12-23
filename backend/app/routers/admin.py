from pathlib import Path
from typing import Literal

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pymongo import ReturnDocument

from ..config import settings
from ..database import get_db
from ..deps import require_roles
from ..models import utcnow
from ..schemas import ApproveIn, RejectIn, UserOut, user_out

router = APIRouter()


def _oid(user_id: str) -> ObjectId:
    try:
        return ObjectId(user_id)
    except (InvalidId, TypeError):
        raise HTTPException(404, "User not found.")


async def _get_reviewable(db, user_id: str) -> ObjectId:
    oid = _oid(user_id)
    user = await db.users.find_one({"_id": oid}, {"role": 1})
    if user is None:
        raise HTTPException(404, "User not found.")
    if user.get("role") == "superadmin":
        raise HTTPException(403, "Super admin accounts cannot be changed here.")
    return oid


@router.get("/users", response_model=list[UserOut])
async def list_users(
    status: Literal["pending", "approved", "rejected"] | None = None,
    db=Depends(get_db),
    _: dict = Depends(require_roles("superadmin")),
):
    query = {"status": status} if status else {}
    docs = await db.users.find(query).sort("created_at", -1).to_list(length=None)
    return [user_out(d) for d in docs]


@router.get("/users/{user_id}/id-document")
async def get_id_document(
    user_id: str,
    db=Depends(get_db),
    _: dict = Depends(require_roles("superadmin")),
):
    user = await db.users.find_one({"_id": _oid(user_id)}, {"id_document": 1})
    if user is None or not user.get("id_document"):
        raise HTTPException(404, "ID document not found.")

    base = (Path(settings.upload_dir) / "ids").resolve()
    path = (base / user["id_document"]).resolve()
    if base not in path.parents or not path.is_file():
        raise HTTPException(404, "ID document not found.")

    return FileResponse(path, media_type="application/pdf", filename=f"id-{user_id}.pdf", content_disposition_type="inline")


@router.post("/users/{user_id}/approve", response_model=UserOut)
async def approve_user(
    user_id: str,
    body: ApproveIn,
    db=Depends(get_db),
    admin: dict = Depends(require_roles("superadmin")),
):
    oid = await _get_reviewable(db, user_id)
    user = await db.users.find_one({"_id": oid}, {"requested_role": 1})
    # no role given: use the one the person asked for when registering, else officer
    role = body.role or user.get("requested_role") or "officer"
    updated = await db.users.find_one_and_update(
        {"_id": oid},
        {"$set": {"status": "approved", "role": role, "rejection_reason": None,
                  "reviewed_at": utcnow(), "reviewed_by": admin["_id"]}},
        return_document=ReturnDocument.AFTER,
    )
    return user_out(updated)


@router.post("/users/{user_id}/reject", response_model=UserOut)
async def reject_user(
    user_id: str,
    body: RejectIn,
    db=Depends(get_db),
    admin: dict = Depends(require_roles("superadmin")),
):
    oid = await _get_reviewable(db, user_id)
    updated = await db.users.find_one_and_update(
        {"_id": oid},
        {"$set": {"status": "rejected", "role": None, "rejection_reason": body.reason,
                  "reviewed_at": utcnow(), "reviewed_by": admin["_id"]}},
        return_document=ReturnDocument.AFTER,
    )
    return user_out(updated)
