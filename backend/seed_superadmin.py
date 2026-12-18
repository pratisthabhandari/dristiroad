"""
Create the first super admin. Run once from the backend/ folder:  python seed_superadmin.py

Only one super admin can ever be created this way: if one already exists, the script stops.
"""
from getpass import getpass

from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError, ServerSelectionTimeoutError

from app.config import settings
from app.models import utcnow
from app.security import hash_password

client = MongoClient(settings.mongodb_url, serverSelectionTimeoutMS=5000)
users = client[settings.mongodb_db].users

# 1. refuse to seed if a super admin already exists (checked before asking for any details)
try:
    existing = users.find_one({"role": "superadmin"}, {"email": 1})
except ServerSelectionTimeoutError:
    raise SystemExit("Could not connect to MongoDB. Is it running? Check MONGODB_URL in .env.")

if existing:
    raise SystemExit("A super admin already exists, so no new one can be seeded. Nothing was changed.")

# 2. collect details
name = input("Name: ").strip()
email = input("Email: ").strip().lower()
phone = input("Contact no: ").strip()
password = getpass("Password (min 8 chars): ")

if not name or not email or not phone:
    raise SystemExit("Name, email and contact no are required.")
if len(password) < 8:
    raise SystemExit("Password must be at least 8 characters.")

# 3. database-level guards: unique email, and at most one document with role "superadmin"
users.create_index("email", unique=True)
users.create_index(
    "role",
    unique=True,
    partialFilterExpression={"role": "superadmin"},
    name="only_one_superadmin",
)

try:
    users.insert_one({
        "name": name, "email": email, "phone": phone,
        "password_hash": hash_password(password),
        "id_document": None, "role": "superadmin", "status": "approved",
        "rejection_reason": None, "created_at": utcnow(), "reviewed_at": None, "reviewed_by": None,
    })
except DuplicateKeyError:
    raise SystemExit("Could not create the super admin: that email is already used, or a super admin was just created.")

print("Super admin created. You can now log in.")