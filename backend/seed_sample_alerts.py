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

VULN = {"Person": 1.0, "Bicycle": 0.9, "Motorcycle": 0.8, "Bus": 0.3, "Truck": 0.3, "Car": 0.25}
W = {"impact": 0.35, "vulnerable": 0.25, "fire_smoke": 0.15,
     "overlap": 0.10, "downed": 0.10, "multi": 0.05}


def fake_severity(objects):
    """Made-up severity in the same shape the real pipeline stores (same weights as scripts/severity.py)."""
    riders = any(o in ("Person", "Bicycle", "Motorcycle") for o in objects)
    f = {"impact": random.uniform(0.1, 1.0), "vulnerable": max(VULN.get(o, 0.25) for o in objects),
         "fire_smoke": random.choice([0.0, 0.0, 0.0, 0.6]),
         "overlap": random.uniform(0.3, 1.0), "downed": random.choice([0, 0, 0.5, 1.0]) if riders else 0.0,
         "multi": random.choice([0, 0, 0, 0.33, 0.67])}
    score = round(100 * sum(W[k] * f[k] for k in W))
    level = "Critical" if score >= 75 else "High" if score >= 50 else "Moderate" if score >= 25 else "Low"
    return {"score": score, "level": level, "crash_type": random.choice(["head-on", "rear-end", "angle", "scrape"]),
            "factors": {k: round(f[k], 2) for k in W}, "version": "sample"}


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
            confidence=random.uniform(0.5, 0.98), objects=(objs := random.choice(OBJECTS)), severity=fake_severity(objs), sample=True,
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