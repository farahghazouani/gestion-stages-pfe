"""Crée (ou réinitialise) le compte administrateur.

Le mot de passe vient de la variable ADMIN_PASSWORD (fichier .env) ;
à défaut, la valeur de démonstration Admin1234! est utilisée.
"""
import datetime as dt
import os

import bcrypt
from db import db, DEMO_MODE

if DEMO_MODE:
    print("Mode démo (base en mémoire) : l'admin est créé automatiquement "
          "au démarrage de l'auth-service, ce script est inutile.")
    raise SystemExit(0)

password = os.getenv("ADMIN_PASSWORD", "Admin1234!")
db["users"].update_one(
    {"email": "admin@isi.tn"},
    {"$set": {
        "email": "admin@isi.tn",
        "password": bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode(),
        "full_name": "Administrateur", "role": "admin",
    }, "$setOnInsert": {"skills": [], "bio": "", "created_at": dt.datetime.now(dt.timezone.utc)}},
    upsert=True,
)
print("Admin prêt : admin@isi.tn" + (" / Admin1234!" if "ADMIN_PASSWORD" not in os.environ else ""))
