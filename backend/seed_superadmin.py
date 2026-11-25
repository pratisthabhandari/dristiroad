"""Create the first super admin. Run once from the backend/ folder:  python seed_superadmin.py"""
from getpass import getpass

from pymongo import MongoClient

from app.config import settings
from app.models import utcnow
from app.security import hash_password

name = input("Name: ").strip()
email = input("Email: ").strip().lower()
phone = input("Contact no: ").strip()
password = getpass("Password (min 8 chars): ")

if len(password) < 8:
    raise SystemExit("Password must be at least 8 characters.")

client = MongoClient(settings.mongodb_url, serverSelectionTimeoutMS=5000)
users = client[settings.mongodb_db].users
users.create_index("email", unique=True)

if users.find_one({"email": email}):
    raise SystemExit("A user with that email already exists.")

users.insert_one({
    "name": name, "email": email, "phone": phone,
    "password_hash": hash_password(password),
    "id_document": None, "role": "superadmin", "status": "approved",
    "rejection_reason": None, "created_at": utcnow(), "reviewed_at": None, "reviewed_by": None,
})
print("Super admin created. You can now log in.")
