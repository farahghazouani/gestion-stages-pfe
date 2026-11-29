import os
import re
import datetime as dt
from typing import Literal, Optional

import bcrypt
import jwt
from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel, Field, field_validator

from db import db, to_out, oid, health, DEMO_MODE
from security import current_user, require_role, require_service_key

users = db["users"]
users.create_index("email", unique=True)

app = FastAPI(title="Auth Service", description="Inscription, connexion, JWT et profils.")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PUBLIC_FIELDS = ("id", "email", "full_name", "role", "skills", "bio", "created_at", "last_login")


def now():
    return dt.datetime.now(dt.timezone.utc)


def public(u: dict) -> dict:
    u = to_out(u)
    return {k: u.get(k) for k in PUBLIC_FIELDS}


def clean_skills(v: list[str]) -> list[str]:
    seen, out = set(), []
    for s in v:
        s = s.strip()
        if s and s.lower() not in seen:
            seen.add(s.lower())
            out.append(s)
    return out[:20]


class RegisterIn(BaseModel):
    email: str
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=80)
    role: Literal["student", "company", "supervisor", "teacher", "health_staff"]

    @field_validator("email")
    @classmethod
    def valid_email(cls, v: str) -> str:
        v = v.strip().lower()
        if not EMAIL_RE.match(v):
            raise ValueError("Adresse e-mail invalide")
        return v


class LoginIn(BaseModel):
    email: str
    password: str


class ProfileIn(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=80)
    skills: list[str] = []
    bio: str = Field(default="", max_length=500)


def seed_admin():
    """En mode démo (base en mémoire), le compte admin est créé au démarrage."""
    if users.find_one({"role": "admin"}):
        return
    pw = os.getenv("ADMIN_PASSWORD", "Admin1234!")
    users.insert_one({"email": "admin@isi.tn", "full_name": "Administrateur", "role": "admin",
                      "password": bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode(),
                      "skills": [], "bio": "", "created_at": now()})


if DEMO_MODE:
    seed_admin()


@app.get("/health")
def get_health():
    return health("auth-service")


@app.post("/auth/register", status_code=201)
def register(data: RegisterIn):
    if users.find_one({"email": data.email}):
        raise HTTPException(409, "Email déjà utilisé")
    hashed = bcrypt.hashpw(data.password.encode(), bcrypt.gensalt()).decode()
    res = users.insert_one({
        "email": data.email, "password": hashed,
        "full_name": data.full_name.strip(), "role": data.role,
        "skills": [], "bio": "", "created_at": now(),
    })
    return {"id": str(res.inserted_id), "email": data.email, "role": data.role}


@app.post("/auth/login")
def login(data: LoginIn):
    u = users.find_one({"email": data.email.strip().lower()})
    if not u or not bcrypt.checkpw(data.password.encode(), u["password"].encode()):
        raise HTTPException(401, "Identifiants invalides")
    payload = {
        "sub": str(u["_id"]), "email": u["email"],
        "name": u["full_name"], "role": u["role"],
        "exp": now() + dt.timedelta(hours=2),
    }
    token = jwt.encode(payload, os.environ["JWT_SECRET"], algorithm="HS256")
    users.update_one({"_id": u["_id"]}, {"$set": {"last_login": now()}})
    return {"access_token": token, "token_type": "bearer", "expires_in": 7200}


@app.get("/auth/me")
def me(user: dict = Depends(current_user)):
    return user


# ---------- Profil (compétences utilisées pour la recommandation d'offres) ----------
@app.get("/auth/profile")
def get_profile(user: dict = Depends(current_user)):
    u = users.find_one({"_id": oid(user["sub"])})
    if not u:
        raise HTTPException(404, "Utilisateur introuvable")
    return public(u)


@app.put("/auth/profile")
def update_profile(data: ProfileIn, user: dict = Depends(current_user)):
    upd = {"skills": clean_skills(data.skills), "bio": data.bio.strip()}
    if data.full_name:
        upd["full_name"] = data.full_name.strip()
    users.update_one({"_id": oid(user["sub"])}, {"$set": upd})
    return public(users.find_one({"_id": oid(user["sub"])}))


# ---------- Annuaires ----------
@app.get("/auth/users")
def list_users(role: Optional[str] = None, user: dict = Depends(require_role("admin"))):
    f = {"role": role} if role else {}
    return [public(u) for u in users.find(f).sort("full_name", 1)]


@app.get("/auth/students")
def list_students(q: Optional[str] = None,
                  user: dict = Depends(require_role("teacher", "health_staff", "supervisor", "admin"))):
    """Annuaire minimal des étudiants (id, nom, e-mail) : évite de copier des identifiants à la main."""
    f: dict = {"role": "student"}
    if q:
        rx = {"$regex": re.escape(q), "$options": "i"}
        f["$or"] = [{"full_name": rx}, {"email": rx}]
    return [{"id": str(u["_id"]), "full_name": u["full_name"], "email": u["email"]}
            for u in users.find(f).sort("full_name", 1).limit(200)]


# ---------- Endpoint interne (service-à-service), non exposé par la gateway ----------
@app.get("/internal/users/{user_id}", dependencies=[Depends(require_service_key)])
def internal_user(user_id: str):
    u = users.find_one({"_id": oid(user_id)})
    if not u:
        raise HTTPException(404, "Utilisateur introuvable")
    return {"id": str(u["_id"]), "email": u["email"],
            "full_name": u["full_name"], "role": u["role"]}
