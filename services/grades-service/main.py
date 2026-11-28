import os
from datetime import datetime, timezone
from typing import Literal, Optional

import httpx
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

from db import db, to_out, oid
from security import current_user, require_role

AUTH_URL = os.getenv("AUTH_URL", "http://localhost:8001")

subjects = db["subjects"]
grades = db["grades"]
subjects.create_index("code", unique=True)
grades.create_index([("student_id", 1), ("subject_id", 1)])

app = FastAPI(title="Grades Service")


def now():
    return datetime.now(timezone.utc)


class SubjectIn(BaseModel):
    code: str
    name: str
    coefficient: float = Field(gt=0, le=10)
    semester: str


class GradeIn(BaseModel):
    student_id: str
    subject_id: str
    kind: Literal["ds", "tp", "examen", "projet", "stage", "pfe"]
    value: float = Field(ge=0, le=20)
    comment: str = ""


class GradeUpdate(BaseModel):
    value: float = Field(ge=0, le=20)
    comment: str = ""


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


def get_subject(subject_id: str) -> dict:
    s = subjects.find_one({"_id": oid(subject_id)})
    if not s:
        raise HTTPException(404, "Matière introuvable")
    return s


def get_editable(grade_id: str, user: dict) -> dict:
    g = grades.find_one({"_id": oid(grade_id)})
    if not g:
        raise HTTPException(404, "Note introuvable")
    if user["role"] != "admin" and g["teacher_id"] != user["sub"]:
        raise HTTPException(403, "Cette note a été saisie par un autre enseignant")
    return g


# ---------- Matières ----------
@app.post("/grades/subjects", status_code=201)
def create_subject(data: SubjectIn, user: dict = Depends(require_role("teacher", "admin"))):
    doc = data.model_dump() | {"created_by": user["sub"], "created_at": now()}
    try:
        subjects.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(409, "Ce code de matière existe déjà")
    return to_out(doc)


@app.get("/grades/subjects")
def list_subjects(semester: Optional[str] = None, user: dict = Depends(current_user)):
    f = {"semester": semester} if semester else {}
    return [to_out(s) for s in subjects.find(f).sort("code", 1)]


@app.get("/grades/subjects/{subject_id}/stats")
def subject_stats(subject_id: str, user: dict = Depends(require_role("teacher", "admin"))):
    get_subject(subject_id)
    res = list(grades.aggregate([
        {"$match": {"subject_id": subject_id}},
        {"$group": {"_id": None, "count": {"$sum": 1}, "average": {"$avg": "$value"},
                    "min": {"$min": "$value"}, "max": {"$max": "$value"}}},
    ]))
    if not res:
        return {"count": 0}
    r = res[0]
    return {"count": r["count"], "average": round(r["average"], 2),
            "min": r["min"], "max": r["max"]}


@app.delete("/grades/subjects/{subject_id}", status_code=204)
def delete_subject(subject_id: str, user: dict = Depends(require_role("admin"))):
    if grades.count_documents({"subject_id": subject_id}):
        raise HTTPException(409, "Des notes existent pour cette matière")
    if subjects.delete_one({"_id": oid(subject_id)}).deleted_count == 0:
        raise HTTPException(404, "Matière introuvable")


# ---------- Notes ----------
@app.post("/grades", status_code=201)
def add_grade(data: GradeIn, user: dict = Depends(require_role("teacher", "admin"))):
    subject = get_subject(data.subject_id)
    student = fetch_student(data.student_id)
    doc = data.model_dump() | {
        "student_name": student["full_name"],
        "subject_code": subject["code"], "subject_name": subject["name"],
        "teacher_id": user["sub"], "teacher_name": user["name"],
        "created_at": now(),
    }
    grades.insert_one(doc)
    return to_out(doc)


@app.get("/grades")
def list_grades(student_id: Optional[str] = None, subject_id: Optional[str] = None,
                user: dict = Depends(require_role("teacher", "admin"))):
    f: dict = {}
    if student_id:
        f["student_id"] = student_id
    if subject_id:
        f["subject_id"] = subject_id
    return [to_out(g) for g in grades.find(f).sort("created_at", -1).limit(200)]


@app.get("/grades/me")
def my_grades(subject_id: Optional[str] = None, user: dict = Depends(require_role("student"))):
    f: dict = {"student_id": user["sub"]}
    if subject_id:
        f["subject_id"] = subject_id
    return [to_out(g) for g in grades.find(f).sort("created_at", -1)]


@app.put("/grades/{grade_id}")
def update_grade(grade_id: str, body: GradeUpdate,
                 user: dict = Depends(require_role("teacher", "admin"))):
    g = get_editable(grade_id, user)
    grades.update_one({"_id": g["_id"]}, {"$set": body.model_dump() | {"updated_at": now()}})
    return to_out(grades.find_one({"_id": g["_id"]}))


@app.delete("/grades/{grade_id}", status_code=204)
def delete_grade(grade_id: str, user: dict = Depends(require_role("teacher", "admin"))):
    g = get_editable(grade_id, user)
    grades.delete_one({"_id": g["_id"]})


# ---------- Bulletin ----------
def mention(avg: float) -> str:
    if avg >= 16:
        return "Très bien"
    if avg >= 14:
        return "Bien"
    if avg >= 12:
        return "Assez bien"
    if avg >= 10:
        return "Passable"
    return "Ajourné"


def build_report(student_id: str, semester: Optional[str] = None) -> dict:
    values: dict = {}
    for g in grades.find({"student_id": student_id}):
        values.setdefault(g["subject_id"], []).append(g["value"])
    f = {"semester": semester} if semester else {}
    lines = []
    for s in subjects.find(f).sort("code", 1):
        vals = values.get(str(s["_id"]))
        if vals:
            lines.append({"subject_code": s["code"], "subject_name": s["name"],
                          "semester": s["semester"], "coefficient": s["coefficient"],
                          "grades_count": len(vals), "average": round(sum(vals) / len(vals), 2)})
    total = sum(l["coefficient"] for l in lines)
    overall = round(sum(l["average"] * l["coefficient"] for l in lines) / total, 2) if total else None
    return {"student_id": student_id, "semester": semester, "subjects": lines,
            "overall_average": overall,
            "mention": mention(overall) if overall is not None else None,
            "generated_at": now()}


@app.get("/grades/report/me")
def my_report(semester: Optional[str] = None, user: dict = Depends(require_role("student"))):
    return build_report(user["sub"], semester)


@app.get("/grades/report/{student_id}")
def student_report(student_id: str, semester: Optional[str] = None,
                   user: dict = Depends(require_role("teacher", "admin"))):
    return build_report(student_id, semester)