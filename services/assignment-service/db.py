import os
from bson import ObjectId
from dotenv import load_dotenv, find_dotenv
from fastapi import HTTPException
from pymongo import MongoClient

load_dotenv(find_dotenv())

DB_NAME = "stages_assignments"
client = MongoClient(os.environ["MONGO_URI"])
db = client[DB_NAME]


def oid(value: str) -> ObjectId:
    try:
        return ObjectId(value)
    except Exception:
        raise HTTPException(404, "Identifiant invalide")


def to_out(doc: dict) -> dict:
    doc["id"] = str(doc.pop("_id"))
    return doc