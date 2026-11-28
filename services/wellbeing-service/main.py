import os
from datetime import datetime, timezone, timedelta
from typing import Literal, Optional

import httpx
from fastapi import FastAPI, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from db import db, to_out
from security import current_user, require_role

AUTH_URL = os.getenv("AUTH_URL", "http://localhost:8001")
NOTICE = ("Données fictives à but pédagogique. "
          "Ce service ne pose aucun diagnostic et ne prescrit rien.")

checkins = db["checkins"]
records = db["records"]
consultations = db["consultations"]
access_log = db["access_log"]
checkins.create_index([("student_id", 1), ("created_at", -1)])
records.create_index("student_id", unique=True)
consultations.create_index([("student_id", 1), ("created_at", -1)])

app = FastAPI(title="Wellbeing Service")


def now():
    return datetime.now(timezone.utc)


class CheckinIn(BaseModel):
    mood: int = Field(ge=1, le=5)
    stress: int = Field(ge=1, le=5)
    sleep_hours: float = Field(ge=0, le=24)
    note: str = Field(default="", max_length=300)


class EmergencyContact(BaseModel):
    name: str
    phone: str


class RecordIn(BaseModel):
    blood_group: Optional[Literal["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]] = None
    allergies: list[str] = []
    declared_conditions: list[str] = []
    emergency_contact: Optional[EmergencyContact] = None


class ConsultationIn(BaseModel):
    reason: str
    note: str = ""
    follow_up: bool = False


def fetch_student(student_id: str) -> dict:
    """Appel inter-services : vérifie que l'étudiant existe dans l'Auth Service."""
    try:
        r = httpx.get(f"{AUTH_URL}/internal/users/{student_id}",
                      headers={"X-Service-Key": os.environ["SERVICE_KEY"]}, timeout=10)
    except httpx.HTTPError:
        raise HTTPException(503, "Auth Service indisponible")
    if r.status_code != 200 or r.json()["role"] != "student":
        raise HTTPException(404, "Étudiant introuvable")
    return r.json()


def log_access(student_id: str, user: dict, action: str):
    access_log.insert_one({"student_id": student_id, "by_id": user["sub"],
                           "by_name": user["name"], "by_role": user["role"],
                           "action": action, "at": now()})


def read_record(student_id: str) -> dict:
    rec = records.find_one({"student_id": student_id})
    cons = [to_out(c) for c in
            consultations.find({"student_id": student_id}).sort("created_at", -1)]
    return {"record": to_out(rec) if rec else None, "consultations": cons, "notice": NOTICE}


# ---------- Bien-être (étudiant) ----------
@app.post("/wellbeing/checkins", status_code=201)
def add_checkin(data: CheckinIn, user: dict = Depends(require_role("student"))):
    doc = data.model_dump() | {"student_id": user["sub"], "created_at": now()}
    checkins.insert_one(doc)
    return to_out(doc)


@app.get("/wellbeing/checkins/me")
def my_checkins(days: int = Query(30, ge=1, le=365), user: dict = Depends(require_role("student"))):
    since = now() - timedelta(days=days)
    return [to_out(c) for c in checkins.find(
        {"student_id": user["sub"], "created_at": {"$gte": since}}).sort("created_at", -1)]


@app.get("/wellbeing/summary/me")
def my_summary(user: dict = Depends(require_role("student"))):
    since = now() - timedelta(days=30)
    items = list(checkins.find(
        {"student_id": user["sub"], "created_at": {"$gte": since}}).sort("created_at", -1))
    if not items:
        return {"count": 0, "period_days": 30, "notice": NOTICE}
    n = len(items)
    last3 = items[:3]
    attention = len(last3) == 3 and (
        sum(i["mood"] for i in last3) / 3 <= 2 or sum(i["stress"] for i in last3) / 3 >= 4)
    return {
        "count": n, "period_days": 30,
        "avg_mood": round(sum(i["mood"] for i in items) / n, 2),
        "avg_stress": round(sum(i["stress"] for i in items) / n, 2),
        "avg_sleep_hours": round(sum(i["sleep_hours"] for i in items) / n, 2),
        "attention": attention,
        "message": ("Les derniers check-ins sont difficiles : pensez à contacter "
                    "le service de santé universitaire.") if attention else "Rien de particulier.",
        "notice": NOTICE,
    }


# ---------- Carnet (étudiant) ----------
@app.get("/wellbeing/record/me")
def my_record(user: dict = Depends(require_role("student"))):
    return read_record(user["sub"])


@app.put("/wellbeing/record/me")
def update_my_record(data: RecordIn, user: dict = Depends(require_role("student"))):
    records.update_one({"student_id": user["sub"]},
                       {"$set": data.model_dump() | {"student_id": user["sub"], "updated_at": now()}},
                       upsert=True)
    return read_record(user["sub"])


@app.get("/wellbeing/record/me/access-log")
def my_access_log(user: dict = Depends(require_role("student"))):
    return [to_out(a) for a in
            access_log.find({"student_id": user["sub"]}).sort("at", -1).limit(50)]


# ---------- Carnet (personnel de santé) ----------
@app.get("/wellbeing/records/{student_id}")
def get_record(student_id: str, user: dict = Depends(require_role("health_staff"))):
    student = fetch_student(student_id)
    log_access(student_id, user, "read")
    return read_record(student_id) | {"student_name": student["full_name"]}


@app.post("/wellbeing/records/{student_id}/consultations", status_code=201)
def add_consultation(student_id: str, data: ConsultationIn,
                     user: dict = Depends(require_role("health_staff"))):
    fetch_student(student_id)
    doc = data.model_dump() | {"student_id": student_id, "staff_id": user["sub"],
                               "staff_name": user["name"], "created_at": now()}
    consultations.insert_one(doc)
    log_access(student_id, user, "write")
    return to_out(doc) | {"notice": NOTICE}


# ---------- Statistiques anonymisées ----------
@app.get("/wellbeing/stats")
def stats(user: dict = Depends(require_role("health_staff", "admin"))):
    since = now() - timedelta(days=30)
    res = list(checkins.aggregate([
        {"$match": {"created_at": {"$gte": since}}},
        {"$group": {"_id": None, "checkins": {"$sum": 1},
                    "students": {"$addToSet": "$student_id"},
                    "avg_mood": {"$avg": "$mood"}, "avg_stress": {"$avg": "$stress"}}},
    ]))
    if not res:
        return {"checkins": 0, "notice": NOTICE}
    r = res[0]
    return {"period_days": 30, "checkins": r["checkins"], "students": len(r["students"]),
            "avg_mood": round(r["avg_mood"], 2), "avg_stress": round(r["avg_stress"], 2),
            "notice": NOTICE}