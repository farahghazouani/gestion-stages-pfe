import os
from datetime import datetime, timezone
from typing import Literal

import httpx
from fastapi import FastAPI, Depends, HTTPException, Header
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

from db import db, to_out, oid, health
from security import current_user, require_role

OFFER_URL = os.getenv("OFFER_URL", "http://localhost:8002")
AUTH_URL = os.getenv("AUTH_URL", "http://localhost:8001")

applications = db["applications"]
assignments = db["assignments"]
applications.create_index([("student_id", 1), ("offer_id", 1)], unique=True)
assignments.create_index("offer_id")

app = FastAPI(title="Assignment Service", description="Candidatures et affectations.")


def now():
    return datetime.now(timezone.utc)


class ApplicationIn(BaseModel):
    offer_id: str
    motivation: str = Field(default="", max_length=2000)


class DecisionIn(BaseModel):
    decision: Literal["accepted", "rejected"]
    message: str = Field(default="", max_length=500)


class SupervisorIn(BaseModel):
    supervisor_id: str


class AssignmentStatusIn(BaseModel):
    status: Literal["confirmed", "completed"]


def service_headers() -> dict:
    return {"X-Service-Key": os.environ["SERVICE_KEY"]}


@app.get("/health")
def get_health():
    return health("assignment-service")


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
    if offer.get("expired"):
        raise HTTPException(409, "La date limite de candidature est dépassée")

    doc = {
        "student_id": user["sub"], "student_name": user["name"],
        "student_email": user.get("email"),
        "offer_id": data.offer_id, "offer_title": offer["title"],
        "offer_company": offer.get("company"),
        "offer_owner_id": offer["owner_id"], "motivation": data.motivation.strip(),
        "status": "pending", "created_at": now(),
    }
    try:
        applications.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(409, "Vous avez déjà postulé à cette offre")
    return to_out(doc)


@app.get("/applications/me")
def my_applications(user: dict = Depends(require_role("student"))):
    return [to_out(a) for a in applications.find({"student_id": user["sub"]}).sort("created_at", -1)]


@app.delete("/applications/{app_id}", status_code=204)
def withdraw(app_id: str, user: dict = Depends(require_role("student"))):
    """L'étudiant retire une candidature tant qu'elle n'a pas été traitée."""
    a = applications.find_one({"_id": oid(app_id)})
    if not a:
        raise HTTPException(404, "Candidature introuvable")
    if a["student_id"] != user["sub"]:
        raise HTTPException(403, "Cette candidature ne vous appartient pas")
    if a["status"] != "pending":
        raise HTTPException(409, "Candidature déjà traitée : elle ne peut plus être retirée")
    applications.delete_one({"_id": a["_id"]})


@app.get("/applications")
def list_applications(offer_id: str | None = None,
                      user: dict = Depends(require_role("company", "admin"))):
    f: dict = {}
    if user["role"] == "company":
        f["offer_owner_id"] = user["sub"]
    if offer_id:
        f["offer_id"] = offer_id
    return [to_out(a) for a in applications.find(f).sort("created_at", -1)]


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
    if body.decision == "accepted" and assignments.find_one({"offer_id": a["offer_id"]}):
        raise HTTPException(409, "Un stagiaire est déjà affecté à cette offre")

    applications.update_one({"_id": a["_id"]}, {"$set": {
        "status": body.decision, "decision_message": body.message, "decided_at": now()}})
    if body.decision == "rejected":
        return {"status": "rejected"}

    assignment = {
        "student_id": a["student_id"], "student_name": a["student_name"],
        "offer_id": a["offer_id"], "offer_title": a["offer_title"],
        "offer_company": a.get("offer_company"),
        "company_user_id": a["offer_owner_id"], "application_id": str(a["_id"]),
        "supervisor_id": None, "supervisor_name": None, "status": "confirmed",
        "created_at": now(),
    }
    assignments.insert_one(assignment)

    # L'offre est pourvue : les autres candidatures en attente sont clôturées automatiquement.
    applications.update_many(
        {"offer_id": a["offer_id"], "status": "pending"},
        {"$set": {"status": "rejected", "decided_at": now(),
                  "decision_message": "Offre pourvue par un autre candidat"}})

    try:  # cohérence éventuelle : si ça échoue, l'affectation reste valide
        httpx.patch(f"{OFFER_URL}/internal/offers/{a['offer_id']}/status",
                    json={"status": "filled"}, headers=service_headers(), timeout=10)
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
    return [to_out(a) for a in assignments.find(f).sort("created_at", -1)]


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
    # Appel inter-services : on vérifie que l'encadrant existe et a bien le rôle supervisor
    try:
        r = httpx.get(f"{AUTH_URL}/internal/users/{body.supervisor_id}",
                      headers=service_headers(), timeout=10)
    except httpx.HTTPError:
        raise HTTPException(503, "Auth Service indisponible")
    if r.status_code != 200 or r.json()["role"] != "supervisor":
        raise HTTPException(404, "Encadrant introuvable")
    res = assignments.update_one(
        {"_id": oid(assignment_id)},
        {"$set": {"supervisor_id": body.supervisor_id, "supervisor_name": r.json()["full_name"]}})
    if res.matched_count == 0:
        raise HTTPException(404, "Affectation introuvable")
    return to_out(assignments.find_one({"_id": oid(assignment_id)}))


@app.patch("/assignments/{assignment_id}/status")
def set_assignment_status(assignment_id: str, body: AssignmentStatusIn,
                          user: dict = Depends(require_role("company", "supervisor", "admin"))):
    """Marquer un stage comme terminé (ou le rouvrir)."""
    a = assignments.find_one({"_id": oid(assignment_id)})
    if not a:
        raise HTTPException(404, "Affectation introuvable")
    if not can_access(a, user):
        raise HTTPException(403, "Accès interdit")
    assignments.update_one({"_id": a["_id"]}, {"$set": {"status": body.status, "status_at": now()}})
    return to_out(assignments.find_one({"_id": a["_id"]}))
