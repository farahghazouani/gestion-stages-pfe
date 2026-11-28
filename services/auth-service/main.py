import os
import datetime as dt
from typing import Literal, Optional

import bcrypt
import jwt
from fastapi import FastAPI, HTTPException, Depends, Header
from pydantic import BaseModel, Field

from db import db, to_out, oid
from security import current_user, require_role

users = db["users"]
users.create_index("email", unique=True)

app = FastAPI(title="Auth Service")


class RegisterIn(BaseModel):
    email: str
    password: str = Field(min_length=8)
    full_name: str
    role: Literal["student", "company", "supervisor", "teacher", "health_staff"]


class LoginIn(BaseModel):
    email: str
    password: str


@app.post("/auth/register", status_code=201)
def register(data: RegisterIn):
    if users.find_one({"email": data.email}):
        raise HTTPException(409, "Email déjà utilisé")
    hashed = bcrypt.hashpw(data.password.encode(), bcrypt.gensalt()).decode()
    res = users.insert_one({
        "email": data.email, "password": hashed,
        "full_name": data.full_name, "role": data.role,
    })
    return {"id": str(res.inserted_id), "email": data.email, "role": data.role}


@app.post("/auth/login")
def login(data: LoginIn):
    u = users.find_one({"email": data.email})
    if not u or not bcrypt.checkpw(data.password.encode(), u["password"].encode()):
        raise HTTPException(401, "Identifiants invalides")
    payload = {
        "sub": str(u["_id"]), "email": u["email"],
        "name": u["full_name"], "role": u["role"],
        "exp": dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=2),
    }
    token = jwt.encode(payload, os.environ["JWT_SECRET"], algorithm="HS256")
    return {"access_token": token, "token_type": "bearer"}


@app.get("/auth/me")
def me(user: dict = Depends(current_user)):
    return user


@app.get("/auth/users")
def list_users(role: Optional[str] = None, user: dict = Depends(require_role("admin"))):
    f = {"role": role} if role else {}
    return [{k: v for k, v in to_out(u).items() if k != "password"} for u in users.find(f)]

# Endpoint interne (service-à-service), non exposé par la gateway
@app.get("/internal/users/{user_id}")
def internal_user(user_id: str, x_service_key: str = Header()):
    if x_service_key != os.environ["SERVICE_KEY"]:
        raise HTTPException(403, "Clé de service invalide")
    u = users.find_one({"_id": oid(user_id)})
    if not u:
        raise HTTPException(404, "Utilisateur introuvable")
    return {"id": str(u["_id"]), "email": u["email"],
            "full_name": u["full_name"], "role": u["role"]}