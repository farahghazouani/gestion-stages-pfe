import os
from datetime import datetime, timezone
from typing import Literal, Optional

import httpx
from fastapi import FastAPI, Depends, HTTPException, Header
from pydantic import BaseModel, Field

from db import db, to_out, oid, health
from security import current_user, require_role

ASSIGN_URL = os.getenv("ASSIGNMENT_URL", "http://localhost:8003")
followups = db["followups"]
followups.create_index([("assignment_id", 1), ("created_at", -1)])

app = FastAPI(title="Followup Service", description="Journal de stage et feedback.")


class FollowupIn(BaseModel):
    assignment_id: str
    kind: Literal["journal", "rapport", "reunion", "livrable"]
    title: str = Field(min_length=1, max_length=120)
    content: str = Field(min_length=1, max_length=5000)


class FeedbackIn(BaseModel):
    comment: str = Field(min_length=1, max_length=2000)
    grade: Optional[float] = Field(default=None, ge=0, le=20)


def fetch_assignment(assignment_id: str, authorization: str) -> dict:
    try:
        r = httpx.get(f"{ASSIGN_URL}/assignments/{assignment_id}",
                      headers={"Authorization": authorization}, timeout=10)
    except httpx.HTTPError:
        raise HTTPException(503, "Assignment Service indisponible")
    if r.status_code != 200:
        raise HTTPException(r.status_code if r.status_code in (403, 404) else 502,
                            "Affectation inaccessible")
    return r.json()


@app.get("/health")
def get_health():
    return health("followup-service")


@app.post("/followups", status_code=201)
def add_entry(data: FollowupIn, authorization: str = Header(),
              user: dict = Depends(require_role("student"))):
    fetch_assignment(data.assignment_id, authorization)  # vérifie l'accès
    doc = data.model_dump() | {
        "student_id": user["sub"], "feedback": None,
        "created_at": datetime.now(timezone.utc),
    }
    followups.insert_one(doc)
    return to_out(doc)


@app.get("/followups")
def list_entries(assignment_id: str, authorization: str = Header(),
                 user: dict = Depends(current_user)):
    fetch_assignment(assignment_id, authorization)
    return [to_out(f) for f in followups.find({"assignment_id": assignment_id}).sort("created_at", -1)]


@app.patch("/followups/{followup_id}/feedback")
def give_feedback(followup_id: str, body: FeedbackIn, authorization: str = Header(),
                  user: dict = Depends(require_role("supervisor", "company", "admin"))):
    f = followups.find_one({"_id": oid(followup_id)})
    if not f:
        raise HTTPException(404, "Entrée introuvable")
    fetch_assignment(f["assignment_id"], authorization)
    fb = {"by": user["sub"], "by_name": user["name"], "comment": body.comment,
          "grade": body.grade, "at": datetime.now(timezone.utc)}
    followups.update_one({"_id": f["_id"]}, {"$set": {"feedback": fb}})
    return to_out(followups.find_one({"_id": f["_id"]}))

@app.delete("/followups/{followup_id}", status_code=204)
def delete_entry(followup_id: str, user: dict = Depends(require_role("student"))):
    """L'étudiant peut supprimer une entrée tant qu'aucun retour n'a été donné."""
    f = followups.find_one({"_id": oid(followup_id)})
    if not f:
        raise HTTPException(404, "Entrée introuvable")
    if f["student_id"] != user["sub"]:
        raise HTTPException(403, "Cette entrée ne vous appartient pas")
    if f.get("feedback"):
        raise HTTPException(409, "Entrée déjà commentée par l'encadrant : suppression impossible")
    followups.delete_one({"_id": f["_id"]})
