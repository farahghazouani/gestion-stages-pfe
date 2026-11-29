import os
from bson import ObjectId
from dotenv import load_dotenv, find_dotenv
from fastapi import HTTPException
from pymongo import MongoClient

load_dotenv(find_dotenv())

DB_NAME = "stages_assignments"
MONGO_URI = os.getenv("MONGO_URI", "mongomock://localhost")

if MONGO_URI.startswith("mongomock://"):
    # Mode démo : base en mémoire, aucune installation de MongoDB nécessaire.
    # Chaque service garde sa propre base, comme en production.
    import mongomock
    client = mongomock.MongoClient()
    DEMO_MODE = True
else:
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    DEMO_MODE = False

db = client[DB_NAME]


def oid(value: str) -> ObjectId:
    try:
        return ObjectId(value)
    except Exception:
        raise HTTPException(404, "Identifiant invalide")


def to_out(doc: dict) -> dict:
    doc["id"] = str(doc.pop("_id"))
    return doc


def health(service: str) -> dict:
    """Etat du service et de sa base, utilisé par GET /health."""
    try:
        if not DEMO_MODE:
            client.admin.command("ping")
        db_state = "memory" if DEMO_MODE else "ok"
    except Exception:
        db_state = "down"
    return {"service": service, "status": "ok" if db_state != "down" else "degraded",
            "database": DB_NAME, "db": db_state}
