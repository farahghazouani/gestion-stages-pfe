import os
from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import FastAPI, Depends, HTTPException, Header
from pydantic import BaseModel, Field

from db import db, to_out, oid
from security import current_user, require_role

offers = db["offers"]
offers.create_index([("title", "text"), ("description", "text")])

app = FastAPI(title="Offer Service")


class OfferIn(BaseModel):
    title: str
    description: str
    type: Literal["stage_ete", "stage_perfectionnement", "pfe"]
    company: str
    location: str
    duration_weeks: int = Field(gt=0)
    skills: list[str] = []
    deadline: Optional[datetime] = None


class StatusIn(BaseModel):
    status: Literal["open", "closed", "filled"]


def get_owned(offer_id: str, user: dict) -> dict:
    o = offers.find_one({"_id": oid(offer_id)})
    if not o:
        raise HTTPException(404, "Offre introuvable")
    if user["role"] != "admin" and o["owner_id"] != user["sub"]:
        raise HTTPException(403, "Cette offre ne vous appartient pas")
    return o


@app.post("/offers", status_code=201)
def create_offer(data: OfferIn, user: dict = Depends(require_role("company", "admin"))):
    doc = data.model_dump() | {
        "status": "open", "owner_id": user["sub"],
        "created_at": datetime.now(timezone.utc),
    }
    offers.insert_one(doc)
    return to_out(doc)


@app.get("/offers")
def list_offers(type: Optional[str] = None, skill: Optional[str] = None,
                q: Optional[str] = None, status: str = "open",
                user: dict = Depends(current_user)):
    f: dict = {"status": status}
    if type:
        f["type"] = type
    if skill:
        f["skills"] = skill
    if q:
        f["$text"] = {"$search": q}
    return [to_out(d) for d in offers.find(f).sort("created_at", -1).limit(100)]


@app.get("/offers/{offer_id}")
def get_offer(offer_id: str, user: dict = Depends(current_user)):
    o = offers.find_one({"_id": oid(offer_id)})
    if not o:
        raise HTTPException(404, "Offre introuvable")
    return to_out(o)


@app.put("/offers/{offer_id}")
def update_offer(offer_id: str, data: OfferIn, user: dict = Depends(require_role("company", "admin"))):
    o = get_owned(offer_id, user)
    offers.update_one({"_id": o["_id"]}, {"$set": data.model_dump()})
    return to_out(offers.find_one({"_id": o["_id"]}))


@app.delete("/offers/{offer_id}", status_code=204)
def delete_offer(offer_id: str, user: dict = Depends(require_role("company", "admin"))):
    o = get_owned(offer_id, user)
    offers.delete_one({"_id": o["_id"]})


# Endpoint interne (service-à-service), non exposé par la gateway
@app.patch("/internal/offers/{offer_id}/status")
def set_status(offer_id: str, body: StatusIn, x_service_key: str = Header()):
    if x_service_key != os.environ["SERVICE_KEY"]:
        raise HTTPException(403, "Clé de service invalide")
    offers.update_one({"_id": oid(offer_id)}, {"$set": {"status": body.status}})
    return {"ok": True}