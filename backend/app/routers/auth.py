import re
import uuid
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import EmailStr
from pymongo.errors import DuplicateKeyError

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import utcnow
from ..schemas import LoginIn, TokenOut, UserOut, user_out
from ..security import DUMMY_HASH, create_access_token, hash_password, verify_password

router = APIRouter()

PHONE_RE = re.compile(r"^\+?[0-9]{7,15}$")


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    name: str = Form(..., min_length=2, max_length=100),
    phone: str = Form(...),
    email: EmailStr = Form(...),
    password: str = Form(..., min_length=8),
    requested_role: Literal["officer", "uploader"] = Form(...),  # the role the person asks for
    id_document: UploadFile = File(...),
    db=Depends(get_db),
):
    email = email.lower()
    phone = phone.strip().replace(" ", "")

    if not PHONE_RE.match(phone):
        raise HTTPException(422, "Enter a valid contact number.")
    if len(password.encode()) > 72:
        raise HTTPException(422, "Password is too long (max 72 bytes).")
    if await db.users.find_one({"email": email}, {"_id": 1}):
        raise HTTPException(409, "An account with this email already exists.")

    # validate the ID document: size limit + real PDF signature
    data = await id_document.read(settings.max_id_bytes + 1)
    if len(data) > settings.max_id_bytes:
        raise HTTPException(413, "The ID file is too large (max 5 MB).")
    if not data.startswith(b"%PDF-"):
        raise HTTPException(422, "The ID must be a valid PDF file.")

    # stored outside any public folder under a random name; served only through the admin endpoint
    ids_dir = Path(settings.upload_dir) / "ids"
    ids_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.pdf"
    (ids_dir / filename).write_bytes(data)

    try:
        await db.users.insert_one(
            {
                "name": name.strip(),
                "email": email,
                "phone": phone,
                "password_hash": hash_password(password),
                "id_document": filename,
                "role": None,
                "requested_role": requested_role,  # the super admin sees this when approving
                "status": "pending",
                "rejection_reason": None,
                "created_at": utcnow(),
                "reviewed_at": None,
                "reviewed_by": None,
            }
        )
    except DuplicateKeyError:  # the unique index on email caught a simultaneous request
        (ids_dir / filename).unlink(missing_ok=True)
        raise HTTPException(409, "An account with this email already exists.")

    return {"message": "Registration submitted. You can log in once the super admin approves your account."}


@router.post("/login", response_model=TokenOut)
async def login(body: LoginIn, db=Depends(get_db)):
    user = await db.users.find_one({"email": body.email.lower()})

    if user is None:
        verify_password(body.password, DUMMY_HASH)
        raise HTTPException(401, "Invalid email or password.")
    if not verify_password(body.password, user["password_hash"]):
        raise HTTPException(401, "Invalid email or password.")

    # status is only revealed after the password is correct
    if user["status"] == "pending":
        raise HTTPException(403, "Your account is awaiting approval by the super admin.")
    if user["status"] == "rejected":
        reason = f" Reason: {user['rejection_reason']}" if user.get("rejection_reason") else ""
        raise HTTPException(403, f"Your registration was not approved.{reason}")

    token = create_access_token(str(user["_id"]), user["role"])
    return TokenOut(access_token=token, user=user_out(user))


@router.get("/me", response_model=UserOut)
async def me(user: dict = Depends(get_current_user)):
    return user_out(user)
