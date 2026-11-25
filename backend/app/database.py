from pymongo import AsyncMongoClient

from .config import settings

# tz_aware=True so datetimes come back as timezone-aware UTC values
client = AsyncMongoClient(settings.mongodb_url, tz_aware=True)
db = client[settings.mongodb_db]


def get_db():
    return db
