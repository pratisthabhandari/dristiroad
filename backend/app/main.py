from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import client, db
from .routers import admin, alerts, auth


@asynccontextmanager
async def lifespan(app: FastAPI):
    # MongoDB creates collections on first insert; indexes keep lookups fast and emails unique
    await db.users.create_index("email", unique=True)
    await db.users.create_index("status")
    await db.alerts.create_index([("status", 1), ("occurred_at", -1)])
    await db.alerts.create_index([("occurred_at", -1)])
    await db.alerts.create_index("video_id")
    for folder in ("ids", "evidence"):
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


@app.get("/api/health")
async def health():
    return {"status": "ok"}
