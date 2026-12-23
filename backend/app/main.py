from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import client, db
from .routers import admin, alerts, auth, uploads


@asynccontextmanager
async def lifespan(app: FastAPI):
    # MongoDB creates collections on first insert; indexes keep lookups fast and emails unique
    await db.users.create_index("email", unique=True)
    await db.users.create_index("status")
    await db.alerts.create_index([("status", 1), ("occurred_at", -1)])
    await db.alerts.create_index([("occurred_at", -1)])
    await db.alerts.create_index([("severity.score", -1), ("occurred_at", -1)])
    await db.alerts.create_index("video_id")
    await db.video_jobs.create_index([("uploader_id", 1), ("created_at", -1)])
    await db.live_sessions.create_index([("uploader_id", 1), ("started_at", -1)])
    for folder in ("ids", "evidence", "videos"):
        (Path(settings.upload_dir) / folder).mkdir(parents=True, exist_ok=True)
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
app.include_router(alerts.router, prefix="/api/alerts", tags=["alerts"])
app.include_router(uploads.router, prefix="/api/uploads", tags=["uploads"])
app.include_router(uploads.live_router, prefix="/api/live", tags=["live"])


@app.get("/api/health")
async def health():
    return {"status": "ok"}