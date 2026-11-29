"""Remplit la plateforme avec un jeu de données de démonstration réaliste (fictif).

    python scripts/seed_demo.py [--gateway http://localhost:8000]

Tout passe par l'API Gateway, exactement comme un vrai client : le script
fonctionne donc aussi bien en mode démo (mémoire) qu'avec MongoDB Atlas.
Il peut être relancé sans créer de doublons de comptes.
"""
import argparse
import random
import sys

import httpx

PW = "Passw0rd!"
ACCOUNTS = [
    ("etu@isi.tn", "Amine Ben Salah", "student"),
    ("rh@acme.tn", "ACME RH", "company"),
    ("enc@isi.tn", "Dr. Leila Haddad", "supervisor"),
    ("prof@isi.tn", "Pr. Karim Jaziri", "teacher"),
    ("inf@isi.tn", "Mme Sonia Trabelsi", "health_staff"),
    # camarades de promotion : utiles pour le classement et les statistiques
    ("ines@isi.tn", "Ines Gharbi", "student"),
    ("youssef@isi.tn", "Youssef Mansouri", "student"),
    ("meriem@isi.tn", "Meriem Chaabane", "student"),
]
OFFERS = [
    ("PFE : plateforme microservices de gestion des stages", "pfe", "Tunis", "hybride", 24,
     ["Python", "FastAPI", "Docker", "MongoDB"],
     "Concevoir une architecture orientée services avec API Gateway, JWT et CI/CD."),
    ("Stage d'été : tableau de bord data", "stage_ete", "Sousse", "sur_site", 8,
     ["Python", "Pandas", "SQL"],
     "Construire des indicateurs de suivi à partir de données métiers."),
    ("PFE : application mobile de covoiturage campus", "pfe", "Ariana", "hybride", 24,
     ["Flutter", "Firebase", "UX"],
     "Application mobile pour les trajets étudiants, avec notation et messagerie."),
    ("Stage de perfectionnement : DevOps et Kubernetes", "stage_perfectionnement", "Tunis",
     "teletravail", 12, ["Docker", "Kubernetes", "Linux", "CI/CD"],
     "Automatiser le déploiement de microservices sur un cluster Kubernetes."),
    ("PFE : détection d'anomalies par machine learning", "pfe", "Sfax", "sur_site", 24,
     ["Python", "Machine Learning", "Scikit-learn"],
     "Détecter des comportements anormaux dans des journaux applicatifs."),
]
SUBJECTS = [("DOS", "Développement orienté service", 3, "S5"),
            ("BDA", "Bases de données avancées", 2, "S5"),
            ("IA", "Intelligence artificielle", 2.5, "S5"),
            ("ANG", "Anglais technique", 1, "S5")]


class Client:
    def __init__(self, base: str):
        self.base = base.rstrip("/")
        self.tokens: dict = {}

    def login(self, email: str, pw: str = PW) -> str:
        r = httpx.post(f"{self.base}/auth/login", json={"email": email, "password": pw}, timeout=10)
        r.raise_for_status()
        self.tokens[email] = r.json()["access_token"]
        return self.tokens[email]

    def call(self, who: str, method: str, path: str, **kw):
        h = {"Authorization": f"Bearer {self.tokens[who]}"}
        return httpx.request(method, f"{self.base}{path}", headers=h, timeout=15, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gateway", default="http://localhost:8000")
    base = ap.parse_args().gateway
    c = Client(base)
    random.seed(7)
    print("🌱 Données de démonstration")

    for email, name, role in ACCOUNTS:
        httpx.post(f"{c.base}/auth/register", timeout=10,
                   json={"email": email, "password": PW, "full_name": name, "role": role})
        c.login(email)
    c.login("admin@isi.tn", "Admin1234!")
    print(f"  ✓ {len(ACCOUNTS) + 1} comptes")

    c.call("etu@isi.tn", "PUT", "/auth/profile", json={
        "skills": ["Python", "FastAPI", "Docker", "SQL", "Git"],
        "bio": "Étudiant en 3e année IDL, passionné par les architectures distribuées."})

    if c.call("rh@acme.tn", "GET", "/offers/mine").json():
        print("  • offres déjà présentes : étape ignorée")
        return
    ids = []
    for title, typ, loc, mode, weeks, skills, desc in OFFERS:
        r = c.call("rh@acme.tn", "POST", "/offers", json={
            "title": title, "type": typ, "location": loc, "work_mode": mode,
            "duration_weeks": weeks, "skills": skills, "description": desc, "company": "ACME"})
        ids.append(r.json()["id"])
    print(f"  ✓ {len(ids)} offres")

    # candidatures : l'étudiant principal est accepté sur le PFE microservices
    motivation = ("Ce PFE correspond exactement au module DOS : j'ai déjà construit une "
                  "gateway FastAPI et je souhaite approfondir l'orchestration de services.")
    a1 = c.call("etu@isi.tn", "POST", "/applications", json={"offer_id": ids[0], "motivation": motivation}).json()
    c.call("etu@isi.tn", "POST", "/applications", json={"offer_id": ids[3], "motivation": "Très intéressé par le DevOps."})
    c.call("ines@isi.tn", "POST", "/applications", json={"offer_id": ids[0], "motivation": "Motivée par le backend."})
    c.call("youssef@isi.tn", "POST", "/applications", json={"offer_id": ids[1], "motivation": "La data me passionne."})
    ass = c.call("rh@acme.tn", "PATCH", f"/applications/{a1['id']}/decision",
                 json={"decision": "accepted", "message": "Bienvenue dans l'équipe !"}).json()
    print("  ✓ candidatures et affectation")

    sup = next(u for u in c.call("admin@isi.tn", "GET", "/auth/users", params={"role": "supervisor"}).json())
    c.call("admin@isi.tn", "PATCH", f"/assignments/{ass['id']}/supervisor", json={"supervisor_id": sup["id"]})

    entries = [("journal", "Semaine 1 : prise en main", "Installation de l'environnement, lecture du cahier des charges et découpage en microservices."),
               ("reunion", "Réunion de cadrage", "Validation de l'architecture avec l'encadrant : 6 services + gateway, une base par service."),
               ("livrable", "Sprint 1 : service d'authentification", "JWT HS256, rôles, tests d'intégration. Démo faite à l'équipe.")]
    fids = [c.call("etu@isi.tn", "POST", "/followups", json={"assignment_id": ass["id"], "kind": k,
                                                              "title": t, "content": txt}).json()["id"]
            for k, t, txt in entries]
    c.call("enc@isi.tn", "PATCH", f"/followups/{fids[0]}/feedback",
           json={"comment": "Bon démarrage, pensez à documenter vos choix.", "grade": 15})
    c.call("enc@isi.tn", "PATCH", f"/followups/{fids[1]}/feedback",
           json={"comment": "Architecture claire et bien justifiée.", "grade": 17})
    print("  ✓ journal de stage et feedback")

    sids = [c.call("prof@isi.tn", "POST", "/grades/subjects",
                   json={"code": code, "name": n, "coefficient": coef, "semester": sem}).json().get("id")
            for code, n, coef, sem in SUBJECTS]
    sids = [s for s in sids if s] or [s["id"] for s in c.call("prof@isi.tn", "GET", "/grades/subjects").json()]
    students = c.call("prof@isi.tn", "GET", "/auth/students").json()
    level = {"etu@isi.tn": 15.5, "ines@isi.tn": 13.5, "youssef@isi.tn": 11, "meriem@isi.tn": 9}
    n = 0
    for st in students:
        mu = level.get(st["email"], 12)
        for sid in sids:
            for kind in ("ds", "examen", "tp"):
                v = max(0, min(20, round(random.gauss(mu, 2.2) * 2) / 2))
                c.call("prof@isi.tn", "POST", "/grades", json={"student_id": st["id"], "subject_id": sid,
                                                               "kind": kind, "value": v})
                n += 1
    print(f"  ✓ {len(sids)} matières, {n} notes")

    for d in range(7, -1, -1):
        c.call("etu@isi.tn", "POST", "/wellbeing/checkins", json={
            "mood": random.choice([3, 4, 4, 5]), "stress": random.choice([2, 2, 3, 4]),
            "sleep_hours": random.choice([6, 6.5, 7, 7.5, 8]), "days_ago": d})
    for email in ("ines@isi.tn", "youssef@isi.tn", "meriem@isi.tn"):
        for d in (2, 1, 0):
            c.call(email, "POST", "/wellbeing/checkins", json={
                "mood": random.randint(1, 5), "stress": random.randint(1, 5),
                "sleep_hours": random.choice([5, 6, 7, 8]), "days_ago": d})
    c.call("etu@isi.tn", "PUT", "/wellbeing/record/me", json={
        "blood_group": "O+", "allergies": ["Pollen"], "declared_conditions": [],
        "emergency_contact": {"name": "Parent (fictif)", "phone": "+216 00 000 000"}})
    me = next(s for s in students if s["email"] == "etu@isi.tn")
    c.call("inf@isi.tn", "POST", f"/wellbeing/records/{me['id']}/consultations",
           json={"reason": "Visite de rentrée (fictive)", "note": "Rien à signaler", "follow_up": False})
    print("  ✓ check-ins, carnet et consultation")
    print("✅ Terminé. Comptes : etu@isi.tn, rh@acme.tn, enc@isi.tn, prof@isi.tn, inf@isi.tn "
          f"(mot de passe {PW}) et admin@isi.tn (Admin1234!)")


if __name__ == "__main__":
    try:
        main()
    except httpx.HTTPError as e:
        sys.exit(f"❌ Gateway injoignable ou erreur : {e}")
