import re
from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from db import db, to_out, oid, health
from security import current_user, require_role, require_service_key

offers = db["offers"]
offers.create_index([("status", 1), ("created_at", -1)])
offers.create_index("owner_id")

app = FastAPI(title="Offer Service", description="Offres de stage et de PFE.")


def utcnow() -> datetime:
    """UTC sans fuseau : c'est la forme que MongoDB renvoie, on compare donc à l'identique."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class OfferIn(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=3, max_length=4000)
    type: Literal["stage_ete", "stage_perfectionnement", "pfe"]
    company: str = Field(min_length=1, max_length=80)
    location: str = Field(min_length=1, max_length=80)
    work_mode: Literal["sur_site", "hybride", "teletravail"] = "sur_site"
    duration_weeks: int = Field(gt=0, le=52)
    skills: list[str] = []
    deadline: Optional[datetime] = None

    @field_validator("skills")
    @classmethod
    def clean_skills(cls, v: list[str]) -> list[str]:
        return list(dict.fromkeys(s.strip() for s in v if s.strip()))[:15]

    @field_validator("deadline")
    @classmethod
    def naive_utc(cls, v: Optional[datetime]) -> Optional[datetime]:
        if v is not None and v.tzinfo is not None:
            v = v.astimezone(timezone.utc).replace(tzinfo=None)
        return v


class StatusIn(BaseModel):
    status: Literal["open", "closed", "filled"]


class OwnerStatusIn(BaseModel):
    # une entreprise ferme ou rouvre son offre ; « filled » est réservé à l'assignment-service
    status: Literal["open", "closed"]


def get_owned(offer_id: str, user: dict) -> dict:
    o = offers.find_one({"_id": oid(offer_id)})
    if not o:
        raise HTTPException(404, "Offre introuvable")
    if user["role"] != "admin" and o["owner_id"] != user["sub"]:
        raise HTTPException(403, "Cette offre ne vous appartient pas")
    return o


def out(o: dict) -> dict:
    o = to_out(o)
    dl = o.get("deadline")
    o["expired"] = bool(dl and dl < utcnow())
    o.setdefault("work_mode", "sur_site")
    return o


@app.get("/health")
def get_health():
    return health("offer-service")


@app.post("/offers", status_code=201)
def create_offer(data: OfferIn, user: dict = Depends(require_role("company", "admin"))):
    if data.deadline and data.deadline < utcnow():
        raise HTTPException(422, "La date limite est déjà passée")
    doc = data.model_dump() | {
        "status": "open", "owner_id": user["sub"], "created_at": utcnow(),
    }
    offers.insert_one(doc)
    return out(doc)


@app.get("/offers")
def list_offers(type: Optional[str] = None, skill: Optional[str] = None,
                q: Optional[str] = None, status: str = "open",
                location: Optional[str] = None, work_mode: Optional[str] = None,
                user: dict = Depends(current_user)):
    f: dict = {"status": status}
    if type:
        f["type"] = type
    if skill:
        f["skills"] = {"$regex": f"^{re.escape(skill.strip())}$", "$options": "i"}
    if location:
        f["location"] = {"$regex": re.escape(location.strip()), "$options": "i"}
    if work_mode:
        f["work_mode"] = work_mode
    conds = []
    if q:
        # recherche partielle et insensible à la casse : « micro » trouve « microservices »
        rx = {"$regex": re.escape(q.strip()), "$options": "i"}
        conds.append({"$or": [{"title": rx}, {"description": rx}, {"company": rx}, {"skills": rx}]})
    if status == "open":
        # une offre ouverte dont la date limite est passée n'est plus proposée
        conds.append({"$or": [{"deadline": None}, {"deadline": {"$gte": utcnow()}}]})
    if conds:
        f["$and"] = conds
    return [out(d) for d in offers.find(f).sort("created_at", -1).limit(100)]


@app.get("/offers/mine")
def my_offers(user: dict = Depends(require_role("company", "admin"))):
    """Toutes les offres de l'entreprise connectée, quel que soit leur statut."""
    f = {} if user["role"] == "admin" else {"owner_id": user["sub"]}
    return [out(d) for d in offers.find(f).sort("created_at", -1)]


@app.get("/offers/{offer_id}")
def get_offer(offer_id: str, user: dict = Depends(current_user)):
    o = offers.find_one({"_id": oid(offer_id)})
    if not o:
        raise HTTPException(404, "Offre introuvable")
    return out(o)


@app.put("/offers/{offer_id}")
def update_offer(offer_id: str, data: OfferIn, user: dict = Depends(require_role("company", "admin"))):
    o = get_owned(offer_id, user)
    offers.update_one({"_id": o["_id"]}, {"$set": data.model_dump() | {"updated_at": utcnow()}})
    return out(offers.find_one({"_id": o["_id"]}))


@app.patch("/offers/{offer_id}/status")
def change_status(offer_id: str, body: OwnerStatusIn,
                  user: dict = Depends(require_role("company", "admin"))):
    o = get_owned(offer_id, user)
    if o["status"] == "filled":
        raise HTTPException(409, "Offre déjà pourvue : son statut ne peut plus changer")
    offers.update_one({"_id": o["_id"]}, {"$set": {"status": body.status, "updated_at": utcnow()}})
    return out(offers.find_one({"_id": o["_id"]}))


@app.delete("/offers/{offer_id}", status_code=204)
def delete_offer(offer_id: str, user: dict = Depends(require_role("company", "admin"))):
    o = get_owned(offer_id, user)
    if o["status"] == "filled":
        raise HTTPException(409, "Offre pourvue : un stagiaire y est affecté, fermez-la plutôt")
    offers.delete_one({"_id": o["_id"]})


# Endpoint interne (service-à-service), non exposé par la gateway
@app.patch("/internal/offers/{offer_id}/status", dependencies=[Depends(require_service_key)])
def set_status(offer_id: str, body: StatusIn):
    res = offers.update_one({"_id": oid(offer_id)}, {"$set": {"status": body.status}})
    if res.matched_count == 0:
        raise HTTPException(404, "Offre introuvable")
    return {"ok": True}
