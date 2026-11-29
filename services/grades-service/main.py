import os
from datetime import datetime, timezone
from typing import Literal, Optional

import httpx
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

from db import db, to_out, oid, health
from security import current_user, require_role

AUTH_URL = os.getenv("AUTH_URL", "http://localhost:8001")

subjects = db["subjects"]
grades = db["grades"]
subjects.create_index("code", unique=True)
grades.create_index([("student_id", 1), ("subject_id", 1)])

app = FastAPI(title="Grades Service", description="Matières, notes, statistiques et bulletins.")


def now():
    return datetime.now(timezone.utc)


class SubjectIn(BaseModel):
    code: str = Field(min_length=2, max_length=20)
    name: str = Field(min_length=2, max_length=120)
    coefficient: float = Field(gt=0, le=10)
    semester: str


class GradeIn(BaseModel):
    student_id: str
    subject_id: str
    kind: Literal["ds", "tp", "examen", "projet", "stage", "pfe"]
    value: float = Field(ge=0, le=20)
    comment: str = Field(default="", max_length=500)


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


@app.get("/health")
def get_health():
    return health("grades-service")


# ---------- Matières ----------
@app.post("/grades/subjects", status_code=201)
def create_subject(data: SubjectIn, user: dict = Depends(require_role("teacher", "admin"))):
    doc = data.model_dump() | {"code": data.code.strip().upper(),"created_by": user["sub"], "created_at": now()}
    try:
        subjects.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(409, "Ce code de matière existe déjà")
    return to_out(doc)


@app.get("/grades/subjects")
def list_subjects(semester: Optional[str] = None, user: dict = Depends(current_user)):
    f = {"semester": semester} if semester else {}
    return [to_out(s) for s in subjects.find(f).sort("code", 1)]


BUCKETS = [("0-5", 0, 5), ("5-10", 5, 10), ("10-12", 10, 12),
           ("12-14", 12, 14), ("14-16", 14, 16), ("16-20", 16, 20.01)]


@app.get("/grades/subjects/{subject_id}/stats")
def subject_stats(subject_id: str, user: dict = Depends(require_role("teacher", "admin"))):
    """Statistiques d'une matière : moyenne, médiane, taux de réussite et distribution."""
    s = get_subject(subject_id)
    vals = sorted(g["value"] for g in grades.find({"subject_id": subject_id}))
    if not vals:
        return {"subject_code": s["code"], "count": 0}
    n = len(vals)
    median = vals[n // 2] if n % 2 else (vals[n // 2 - 1] + vals[n // 2]) / 2
    return {
        "subject_code": s["code"], "count": n,
        "average": round(sum(vals) / n, 2), "median": round(median, 2),
        "min": vals[0], "max": vals[-1],
        "pass_rate": round(100 * sum(v >= 10 for v in vals) / n, 1),
        "distribution": [{"range": label, "count": sum(lo <= v < hi for v in vals)}
                         for label, lo, hi in BUCKETS],
    }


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
                mine: bool = False, user: dict = Depends(require_role("teacher", "admin"))):
    f: dict = {}
    if mine:
        f["teacher_id"] = user["sub"]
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


def subject_lines(values: dict, semester: Optional[str]) -> list:
    f = {"semester": semester} if semester else {}
    lines = []
    for s in subjects.find(f).sort("code", 1):
        vals = values.get(str(s["_id"]))
        if vals:
            avg = round(sum(vals) / len(vals), 2)
            lines.append({"subject_code": s["code"], "subject_name": s["name"],
                          "semester": s["semester"], "coefficient": s["coefficient"],
                          "grades_count": len(vals), "average": avg, "validated": avg >= 10})
    return lines


def weighted(lines: list) -> Optional[float]:
    total = sum(l["coefficient"] for l in lines)
    return round(sum(l["average"] * l["coefficient"] for l in lines) / total, 2) if total else None


def all_values() -> dict:
    """{student_id: {subject_id: [notes]}} pour tout le monde (calcul du rang)."""
    out: dict = {}
    for g in grades.find({}, {"student_id": 1, "subject_id": 1, "value": 1}):
        out.setdefault(g["student_id"], {}).setdefault(g["subject_id"], []).append(g["value"])
    return out


def build_report(student_id: str, semester: Optional[str] = None) -> dict:
    everyone = all_values()
    lines = subject_lines(everyone.get(student_id, {}), semester)
    overall = weighted(lines)
    rank = class_size = None
    if overall is not None:
        averages = [a for a in (weighted(subject_lines(v, semester)) for v in everyone.values())
                    if a is not None]
        class_size = len(averages)
        rank = 1 + sum(a > overall for a in averages)
    return {"student_id": student_id, "semester": semester, "subjects": lines,
            "overall_average": overall,
            "mention": mention(overall) if overall is not None else None,
            "validated_subjects": sum(l["validated"] for l in lines),
            "rank": rank, "class_size": class_size,
            "generated_at": now()}


@app.get("/grades/report/me")
def my_report(semester: Optional[str] = None, user: dict = Depends(require_role("student"))):
    return build_report(user["sub"], semester)


@app.get("/grades/report/{student_id}")
def student_report(student_id: str, semester: Optional[str] = None,
                   user: dict = Depends(require_role("teacher", "admin"))):
    return build_report(student_id, semester)