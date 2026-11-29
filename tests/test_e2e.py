"""Tests de bout en bout : tout passe par l'API Gateway, comme un vrai client.

    pytest -q                                   # lance la plateforme en mode démo
    TEST_GATEWAY=http://localhost:8000 pytest   # utilise une plateforme déjà démarrée

Chaque test crée ses propres comptes (e-mails uniques) : aucune dépendance entre tests.
"""
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]
PW = "Passw0rd!"


@pytest.fixture(scope="session")
def gw():
    url = os.getenv("TEST_GATEWAY")
    proc = None
    if not url:
        url = "http://localhost:8000"
        env = dict(os.environ, MONGO_URI="mongomock://localhost")
        proc = subprocess.Popen([sys.executable, str(ROOT / "scripts" / "run_all.py"), "--no-ui", "--quiet"],
                                env=env)
    for _ in range(80):
        try:
            if httpx.get(f"{url}/health", timeout=2).json()["status"] == "ok":
                break
        except Exception:
            time.sleep(0.5)
    else:
        pytest.fail("La plateforme n'a pas démarré")
    yield url
    if proc:
        proc.terminate()
        proc.wait(timeout=15)


class User:
    def __init__(self, gw, role, name=None):
        self.gw = gw
        self.email = f"{role}-{uuid.uuid4().hex[:8]}@test.tn"
        self.name = name or f"{role} test"
        r = httpx.post(f"{gw}/auth/register", json={"email": self.email, "password": PW,
                                                    "full_name": self.name, "role": role})
        assert r.status_code == 201, r.text
        self.id = r.json()["id"]
        self.token = httpx.post(f"{gw}/auth/login", json={"email": self.email, "password": PW}).json()["access_token"]

    def req(self, method, path, **kw):
        return httpx.request(method, f"{self.gw}{path}", headers={"Authorization": f"Bearer {self.token}"},
                             timeout=15, **kw)


def admin(gw):
    u = User.__new__(User)
    u.gw = gw
    u.token = httpx.post(f"{gw}/auth/login", json={"email": "admin@isi.tn", "password": "Admin1234!"}).json()["access_token"]
    return u


def offer_body(**kw):
    return {"title": "PFE microservices", "description": "Gateway et JWT", "type": "pfe", "company": "ACME",
            "location": "Tunis", "duration_weeks": 24, "skills": ["Python", "Docker"]} | kw


# ---------------------------------------------------------------- gateway
def test_health_lists_all_services(gw):
    h = httpx.get(f"{gw}/health").json()
    assert h["services_up"] == h["services_total"] == 6


def test_gateway_blocks_internal_routes_and_adds_trace_headers(gw):
    assert httpx.get(f"{gw}/auth/internal/users/x").status_code == 404
    assert httpx.get(f"{gw}/inconnu").status_code == 404
    r = httpx.post(f"{gw}/auth/login", json={"email": "x@y.tn", "password": "nope"})
    assert r.status_code == 401
    assert r.headers.get("x-request-id") and r.headers.get("x-response-time")


# ---------------------------------------------------------------- auth
def test_register_validates_email_and_rejects_duplicates(gw):
    bad = httpx.post(f"{gw}/auth/register", json={"email": "pas-un-email", "password": PW,
                                                  "full_name": "Test", "role": "student"})
    assert bad.status_code == 422
    u = User(gw, "student")
    dup = httpx.post(f"{gw}/auth/register", json={"email": u.email.upper(), "password": PW,
                                                  "full_name": "Test", "role": "student"})
    assert dup.status_code == 409


def test_admin_role_cannot_be_self_registered(gw):
    r = httpx.post(f"{gw}/auth/register", json={"email": "evil@test.tn", "password": PW,
                                                "full_name": "Evil", "role": "admin"})
    assert r.status_code == 422


def test_profile_skills_are_deduplicated(gw):
    s = User(gw, "student")
    p = s.req("PUT", "/auth/profile", json={"skills": ["Python", " python ", "Docker", ""], "bio": "hi"}).json()
    assert p["skills"] == ["Python", "Docker"]


def test_student_directory_restricted(gw):
    s, t = User(gw, "student", "Zoé Directory"), User(gw, "teacher")
    assert s.req("GET", "/auth/students").status_code == 403
    found = t.req("GET", "/auth/students", params={"q": "zoé direc"}).json()
    assert [x["id"] for x in found] == [s.id]


# ---------------------------------------------------------------- stages
def test_full_internship_flow(gw):
    company, s1, s2, sup = User(gw, "company"), User(gw, "student"), User(gw, "student"), User(gw, "supervisor")
    offer = company.req("POST", "/offers", json=offer_body()).json()

    # recherche partielle, insensible à la casse
    assert any(o["id"] == offer["id"] for o in s1.req("GET", "/offers", params={"q": "MICRO"}).json())

    a1 = s1.req("POST", "/applications", json={"offer_id": offer["id"], "motivation": "Très motivé"}).json()
    s2.req("POST", "/applications", json={"offer_id": offer["id"], "motivation": "Moi aussi"})
    assert s1.req("POST", "/applications", json={"offer_id": offer["id"]}).status_code == 409

    ass = company.req("PATCH", f"/applications/{a1['id']}/decision", json={"decision": "accepted"}).json()
    assert ass["status"] == "confirmed"
    # l'offre est pourvue et l'autre candidature a été refusée automatiquement
    assert s1.req("GET", f"/offers/{offer['id']}").json()["status"] == "filled"
    assert s2.req("GET", "/applications/me").json()[0]["status"] == "rejected"

    # admin : assigner un encadrant (vérifié auprès de l'auth-service)
    adm = admin(gw)
    assert adm.req("PATCH", f"/assignments/{ass['id']}/supervisor", json={"supervisor_id": s2.id}).status_code == 404
    r = adm.req("PATCH", f"/assignments/{ass['id']}/supervisor", json={"supervisor_id": sup.id}).json()
    assert r["supervisor_name"] == sup.name

    fu = s1.req("POST", "/followups", json={"assignment_id": ass["id"], "kind": "journal",
                                             "title": "Semaine 1", "content": "Setup"}).json()
    assert s2.req("GET", "/followups", params={"assignment_id": ass["id"]}).status_code == 403
    fb = sup.req("PATCH", f"/followups/{fu['id']}/feedback", json={"comment": "Bien", "grade": 16}).json()
    assert fb["feedback"]["grade"] == 16
    assert s1.req("DELETE", f"/followups/{fu['id']}").status_code == 409  # déjà commenté
    assert company.req("PATCH", f"/assignments/{ass['id']}/status", json={"status": "completed"}).status_code == 200


def test_withdraw_pending_application(gw):
    company, s = User(gw, "company"), User(gw, "student")
    offer = company.req("POST", "/offers", json=offer_body()).json()
    a = s.req("POST", "/applications", json={"offer_id": offer["id"]}).json()
    assert s.req("DELETE", f"/applications/{a['id']}").status_code == 204
    assert s.req("GET", "/applications/me").json() == []


def test_company_can_close_reopen_and_closed_offers_are_hidden(gw):
    company, s = User(gw, "company"), User(gw, "student")
    offer = company.req("POST", "/offers", json=offer_body(title="Offre à fermer")).json()
    company.req("PATCH", f"/offers/{offer['id']}/status", json={"status": "closed"})
    assert offer["id"] not in {o["id"] for o in s.req("GET", "/offers").json()}
    assert s.req("POST", "/applications", json={"offer_id": offer["id"]}).status_code == 409
    assert offer["id"] in {o["id"] for o in company.req("GET", "/offers/mine").json()}
    other = User(gw, "company")
    assert other.req("PATCH", f"/offers/{offer['id']}/status", json={"status": "open"}).status_code == 403


def test_past_deadline_is_rejected(gw):
    company = User(gw, "company")
    r = company.req("POST", "/offers", json=offer_body(deadline="2020-01-01T00:00:00"))
    assert r.status_code == 422


# ---------------------------------------------------------------- notes
def test_grades_report_rank_and_stats(gw):
    t, s1, s2 = User(gw, "teacher"), User(gw, "student"), User(gw, "student")
    code = f"T{uuid.uuid4().hex[:5]}"
    sub = t.req("POST", "/grades/subjects", json={"code": code, "name": "Test", "coefficient": 2,
                                                  "semester": "S9"}).json()
    for stu, v in ((s1, 18), (s2, 8)):
        assert t.req("POST", "/grades", json={"student_id": stu.id, "subject_id": sub["id"],
                                              "kind": "examen", "value": v}).status_code == 201
    assert t.req("POST", "/grades", json={"student_id": t.id, "subject_id": sub["id"],
                                          "kind": "examen", "value": 10}).status_code == 404  # pas un étudiant
    rep = s1.req("GET", "/grades/report/me", params={"semester": "S9"}).json()
    assert rep["overall_average"] == 18 and rep["mention"] == "Très bien" and rep["rank"] == 1
    st = t.req("GET", f"/grades/subjects/{sub['id']}/stats").json()
    assert st["count"] == 2 and st["pass_rate"] == 50.0 and st["median"] == 13
    assert sum(b["count"] for b in st["distribution"]) == 2
    other = User(gw, "teacher")
    g = t.req("GET", "/grades", params={"mine": "true", "subject_id": sub["id"]}).json()[0]
    assert other.req("PUT", f"/grades/{g['id']}", json={"value": 20}).status_code == 403


# ---------------------------------------------------------------- bien-être
def test_wellbeing_privacy_and_access_log(gw):
    s, nurse, teacher = User(gw, "student"), User(gw, "health_staff"), User(gw, "teacher")
    for d in (2, 1, 0):
        assert s.req("POST", "/wellbeing/checkins", json={"mood": 1, "stress": 5, "sleep_hours": 5,
                                                          "days_ago": d}).status_code == 201
    summ = s.req("GET", "/wellbeing/summary/me").json()
    assert summ["attention"] is True and summ["streak_days"] == 3 and len(summ["trend"]) == 3
    assert teacher.req("GET", f"/wellbeing/records/{s.id}").status_code == 403
    assert nurse.req("GET", f"/wellbeing/records/{s.id}").status_code == 200
    log = s.req("GET", "/wellbeing/record/me/access-log").json()
    assert log[0]["by_role"] == "health_staff" and log[0]["action"] == "read"
    stats = nurse.req("GET", "/wellbeing/stats").json()
    assert stats["students_attention"] >= 1 and s.id not in str(stats)
