import os
from datetime import datetime, timezone
from typing import Literal

import httpx
from fastapi import FastAPI, Depends, HTTPException, Header
from pydantic import BaseModel
from pymongo.errors import DuplicateKeyError

from db import db, to_out, oid
from security import current_user, require_role

OFFER_URL = os.getenv("OFFER_URL", "http://localhost:8002")

applications = db["applications"]
assignments = db["assignments"]
applications.create_index([("student_id", 1), ("offer_id", 1)], unique=True)

app = FastAPI(title="Assignment Service")


class ApplicationIn(BaseModel):
    offer_id: str
    motivation: str = ""


class DecisionIn(BaseModel):
    decision: Literal["accepted", "rejected"]


class SupervisorIn(BaseModel):
    supervisor_id: str


# ---------- Candidatures ----------
@app.post("/applications", status_code=201)
def apply(data: ApplicationIn, authorization: str = Header(),
          user: dict = Depends(require_role("student"))):
    try:
        r = httpx.get(f"{OFFER_URL}/offers/{data.offer_id}",
                      headers={"Authorization": authorization}, timeout=10)
    except httpx.HTTPError:
        raise HTTPException(503, "Offer Service indisponible")
    if r.status_code != 200:
        raise HTTPException(404, "Offre introuvable")
    offer = r.json()
    if offer["status"] != "open":
        raise HTTPException(409, "Cette offre n'est plus ouverte")

    doc = {
        "student_id": user["sub"], "student_name": user["name"],
        "offer_id": data.offer_id, "offer_title": offer["title"],
        "offer_owner_id": offer["owner_id"], "motivation": data.motivation,
        "status": "pending", "created_at": datetime.now(timezone.utc),
    }
    try:
        applications.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(409, "Vous avez déjà postulé à cette offre")
    return to_out(doc)


@app.get("/applications/me")
def my_applications(user: dict = Depends(require_role("student"))):
    return [to_out(a) for a in applications.find({"student_id": user["sub"]})]


@app.get("/applications")
def list_applications(offer_id: str | None = None,
                      user: dict = Depends(require_role("company", "admin"))):
    f: dict = {}
    if user["role"] == "company":
        f["offer_owner_id"] = user["sub"]
    if offer_id:
        f["offer_id"] = offer_id
    return [to_out(a) for a in applications.find(f)]


@app.patch("/applications/{app_id}/decision")
def decide(app_id: str, body: DecisionIn,
           user: dict = Depends(require_role("company", "admin"))):
    a = applications.find_one({"_id": oid(app_id)})
    if not a:
        raise HTTPException(404, "Candidature introuvable")
    if user["role"] != "admin" and a["offer_owner_id"] != user["sub"]:
        raise HTTPException(403, "Candidature d'une autre entreprise")
    if a["status"] != "pending":
        raise HTTPException(409, "Candidature déjà traitée")

    applications.update_one({"_id": a["_id"]}, {"$set": {"status": body.decision}})
    if body.decision == "rejected":
        return {"status": "rejected"}

    assignment = {
        "student_id": a["student_id"], "student_name": a["student_name"],
        "offer_id": a["offer_id"], "offer_title": a["offer_title"],
        "company_user_id": a["offer_owner_id"], "application_id": str(a["_id"]),
        "supervisor_id": None, "status": "confirmed",
        "created_at": datetime.now(timezone.utc),
    }
    assignments.insert_one(assignment)
    try:  # cohérence éventuelle : si ça échoue, l'affectation reste valide
        httpx.patch(f"{OFFER_URL}/internal/offers/{a['offer_id']}/status",
                    json={"status": "filled"},
                    headers={"X-Service-Key": os.environ["SERVICE_KEY"]}, timeout=10)
    except httpx.HTTPError:
        pass
    return to_out(assignment)


# ---------- Affectations ----------
def can_access(a: dict, user: dict) -> bool:
    return (user["role"] == "admin" or user["sub"] in
            (a["student_id"], a["company_user_id"], a.get("supervisor_id")))


@app.get("/assignments/me")
def my_assignments(user: dict = Depends(require_role("student"))):
    return [to_out(a) for a in assignments.find({"student_id": user["sub"]})]


@app.get("/assignments")
def list_assignments(user: dict = Depends(require_role("company", "supervisor", "admin"))):
    f = {}
    if user["role"] == "company":
        f = {"company_user_id": user["sub"]}
    elif user["role"] == "supervisor":
        f = {"supervisor_id": user["sub"]}
    return [to_out(a) for a in assignments.find(f)]


@app.get("/assignments/{assignment_id}")
def get_assignment(assignment_id: str, user: dict = Depends(current_user)):
    a = assignments.find_one({"_id": oid(assignment_id)})
    if not a:
        raise HTTPException(404, "Affectation introuvable")
    if not can_access(a, user):
        raise HTTPException(403, "Accès interdit")
    return to_out(a)


@app.patch("/assignments/{assignment_id}/supervisor")
def set_supervisor(assignment_id: str, body: SupervisorIn,
                   user: dict = Depends(require_role("admin"))):
    res = assignments.update_one({"_id": oid(assignment_id)},
                                 {"$set": {"supervisor_id": body.supervisor_id}})
    if res.matched_count == 0:
        raise HTTPException(404, "Affectation introuvable")
    return to_out(assignments.find_one({"_id": oid(assignment_id)}))