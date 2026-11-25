from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import client, db
from .routers import admin, auth


@asynccontextmanager
async def lifespan(app: FastAPI):
    # MongoDB creates the collection on first insert; the unique index is what stops duplicate emails
    await db.users.create_index("email", unique=True)
    await db.users.create_index("status")
    (Path(settings.upload_dir) / "ids").mkdir(parents=True, exist_ok=True)
    yield
    await client.close()


app = FastAPI(title="DRISTIROAD API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(admin.router, prefix="/api/admin", tags=["superadmin"])


@app.get("/api/health")
async def health():
    return {"status": "ok"}
