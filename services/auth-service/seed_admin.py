import bcrypt
from db import db

db["users"].update_one(
    {"email": "admin@isi.tn"},
    {"$set": {
        "email": "admin@isi.tn",
        "password": bcrypt.hashpw(b"Admin1234!", bcrypt.gensalt()).decode(),
        "full_name": "Administrateur", "role": "admin",
    }},
    upsert=True,
)
print("Admin créé : admin@isi.tn / Admin1234!")