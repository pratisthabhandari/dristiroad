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
