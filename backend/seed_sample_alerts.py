"""
Insert made-up alerts so the officer dashboard has data to show.
Run from the backend/ folder with the backend venv active:

    python seed_sample_alerts.py              # add 12 sample alerts from the last 7 days
    python seed_sample_alerts.py --count 30   # add 30
    python seed_sample_alerts.py --clear      # delete ONLY the sample alerts (real ones are kept)
"""
import argparse
import random
from datetime import datetime, timedelta, timezone

from pymongo import MongoClient
from pymongo.errors import ServerSelectionTimeoutError

from app.alert_docs import new_alert_doc
from app.config import settings

parser = argparse.ArgumentParser()
parser.add_argument("--count", type=int, default=12)
parser.add_argument("--clear", action="store_true", help="delete the sample alerts and exit")
args = parser.parse_args()

PLACES = [
    ("Cam 04", "Koteshwor, Ring Road"), ("Cam 11", "Kalanki Chowk"), ("Cam 02", "Tinkune Junction"),
    ("Cam 07", "Chabahil Chowk"), ("Cam 09", "Balkhu, Ring Road"), ("Cam 05", "Maitighar Mandala"),
]
OBJECTS = [["Car", "Motorcycle"], ["Bus", "Car"], ["Truck", "Car"], ["Motorcycle", "Person"],
           ["Car", "Car"], ["Motorcycle", "Bicycle"], ["Truck"]]

client = MongoClient(settings.mongodb_url, serverSelectionTimeoutMS=5000)
alerts = client[settings.mongodb_db].alerts

try:
    if args.clear:
        print(alerts.delete_many({"sample": True}).deleted_count, "sample alerts deleted")
        raise SystemExit

    alerts.create_index([("status", 1), ("occurred_at", -1)])
    alerts.create_index([("occurred_at", -1)])

    now = datetime.now(timezone.utc)
    docs = []
    for _ in range(args.count):
        camera, location = random.choice(PLACES)
        occurred = now - timedelta(seconds=random.randint(60, 7 * 24 * 3600))
        doc = new_alert_doc(
            camera_name=camera, location=location, occurred_at=occurred,
            video_time_s=random.uniform(3, 60), frame=None,
            confidence=random.uniform(0.5, 0.98), objects=random.choice(OBJECTS), sample=True,
        )
        status = random.choices(["pending", "confirmed", "rejected"], weights=[35, 45, 20])[0]
        if status != "pending":
            doc["status"] = status
            doc["reviewed_at"] = occurred + timedelta(minutes=random.randint(2, 90))
        docs.append(doc)

    alerts.insert_many(docs)
    print(f"Inserted {len(docs)} sample alerts. Remove them later with: python seed_sample_alerts.py --clear")
except ServerSelectionTimeoutError:
    raise SystemExit("Could not connect to MongoDB. Is it running? Check MONGODB_URL in .env.")
