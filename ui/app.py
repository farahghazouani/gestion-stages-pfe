"""IDL-DOS Campus : application Streamlit (inscription, connexion, vues par rôle)."""
import base64
import html
import json
import os
import re

import httpx
import streamlit as st

st.set_page_config(page_title="IDL-DOS Campus", page_icon="🎓", layout="wide",
                   initial_sidebar_state="expanded")

# ------------------------------------------------------------------ données
ROLES = {
    "student": ("Étudiant", "postule aux stages, consulte ses notes et son bien-être", "#2563B0"),
    "company": ("Entreprise", "publie des offres et choisit ses stagiaires", "#B7791F"),
    "supervisor": ("Encadrant", "suit les stagiaires qui lui sont confiés", "#6D4AC4"),
    "teacher": ("Enseignant", "saisit les notes et édite les bulletins", "#1F7A5A"),
    "health_staff": ("Personnel de santé", "assure le suivi des carnets de santé", "#C2415B"),
    "admin": ("Administrateur", "affecte les encadrants et pilote la plateforme", "#475569"),
}
REGISTRABLE = ["student", "company", "supervisor", "teacher", "health_staff"]

PERMS = {
    "student": ["Consulter les offres de stage et de PFE",
                "Postuler et suivre l'état de ses candidatures",
                "Tenir le journal de son stage et lire le retour de son encadrant",
                "Consulter ses notes et son bulletin",
                "Saisir ses check-ins de bien-être et gérer son carnet de santé",
                "Voir qui a consulté son carnet de santé"],
    "company": ["Publier et décrire ses offres de stage et de PFE",
                "Examiner les candidatures reçues",
                "Accepter ou refuser un candidat"],
    "supervisor": ["Voir les stagiaires qui lui sont assignés",
                   "Lire le journal de suivi de chaque stagiaire",
                   "Donner un commentaire et une note"],
    "teacher": ["Créer des matières avec leur coefficient",
                "Saisir, modifier et supprimer ses propres notes",
                "Consulter le bulletin d'un étudiant",
                "Voir les statistiques de chaque matière"],
    "health_staff": ["Ouvrir le carnet de santé d'un étudiant (chaque accès est journalisé)",
                     "Ajouter des consultations",
                     "Consulter les statistiques anonymisées de bien-être"],
    "admin": ["Assigner un encadrant à chaque affectation",
              "Consulter la liste des utilisateurs",
              "Consulter les statistiques anonymisées de bien-être"],
}
TYPE_LABEL = {"pfe": "PFE", "stage_ete": "Stage d'été", "stage_perfectionnement": "Stage de perfectionnement"}
STATUS = {"pending": ("En attente", "warn"), "accepted": ("Acceptée", "ok"), "rejected": ("Refusée", "err"),
          "open": ("Ouverte", "ok"), "filled": ("Pourvue", "info"), "closed": ("Fermée", "err"),
          "confirmed": ("Confirmée", "ok")}
DEMO_ACCOUNTS = [("Étudiant", "etu@isi.tn", "Passw0rd!"), ("Entreprise", "rh@acme.tn", "Passw0rd!"),
                 ("Encadrant", "enc@isi.tn", "Passw0rd!"), ("Enseignant", "prof@isi.tn", "Passw0rd!"),
                 ("Soignant", "inf@isi.tn", "Passw0rd!"), ("Admin", "admin@isi.tn", "Admin1234!")]
DEMO_SIGNUP = [("etu@isi.tn", "Étudiant Test", "student"), ("rh@acme.tn", "ACME RH", "company"),
               ("enc@isi.tn", "Encadrant Test", "supervisor"), ("prof@isi.tn", "Professeur Test", "teacher"),
               ("inf@isi.tn", "Infirmière Test", "health_staff")]

for k, v in {"token": None, "role": None, "name": "", "email": "", "sub": "", "page": None,
             "log": [], "base": os.getenv("GATEWAY_URL", "http://localhost:8000")}.items():
    st.session_state.setdefault(k, v)

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@500;700;800&family=IBM+Plex+Sans:wght@400;500;600&display=swap');
:root{--navy:#0E2A47;--ink:#16263A;--muted:#5C6B7F;--line:#DCE3EC;--bg:#F2F5F9;--card:#FFFFFF;--ok:#13795B;--ok-bg:#DDF3EA;--warn:#8A5A00;--warn-bg:#FCEBC8;--err:#A8281F;--err-bg:#FBE0DD;--info:#1D4F91;--info-bg:#DEE9F8}
.stApp{background:var(--bg);font-family:'IBM Plex Sans',system-ui,sans-serif;color:var(--ink)}
.stApp h1,.stApp h2,.stApp h3{font-family:'Bricolage Grotesque','IBM Plex Sans',sans-serif;letter-spacing:-.01em;color:var(--ink)}
header[data-testid="stHeader"]{background:transparent}
[data-testid="stToolbar"],#MainMenu,footer{display:none!important}
.block-container{padding-top:2rem;max-width:1200px}
/* boutons */
[data-testid="stBaseButton-primary"],[data-testid="stBaseButton-primaryFormSubmit"]{background:var(--role,#1D4F91);border:0;color:#fff;border-radius:10px;font-weight:600;padding:.55rem 1.1rem}
[data-testid="stBaseButton-primary"]:hover,[data-testid="stBaseButton-primaryFormSubmit"]:hover{filter:brightness(1.08);color:#fff}
[data-testid="stBaseButton-secondary"],[data-testid="stBaseButton-secondaryFormSubmit"]{border-radius:10px;border:1px solid var(--line);background:#fff;color:var(--ink);font-weight:500}
[data-testid="stBaseButton-secondary"]:hover{border-color:var(--role,#1D4F91);color:var(--role,#1D4F91)}
[data-testid="stForm"]{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:1.2rem}
[data-testid="stVerticalBlockBorderWrapper"]{border-radius:14px}
input,textarea{border-radius:8px!important}
/* barre latérale */
[data-testid="stSidebar"]{background:var(--navy)}
[data-testid="stSidebar"] *{color:#E6EDF6}
[data-testid="stSidebar"] .stButton,[data-testid="stSidebar"] button{width:100%}
[data-testid="stSidebar"] button{justify-content:flex-start;text-align:left}
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]{background:transparent;border:0;color:#C9D6E6}
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:hover{background:rgba(255,255,255,.08);color:#fff}
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"]{background:#fff;color:var(--navy);font-weight:600}
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] *{color:var(--navy)}
.st-key-logout button{border:1px solid rgba(255,255,255,.3)!important;color:#fff!important}
.usercard{display:flex;gap:12px;align-items:center;padding:12px;border-radius:12px;background:rgba(255,255,255,.07);margin:6px 0 18px}
.avatar{width:42px;height:42px;border-radius:50%;background:var(--role);display:grid;place-items:center;font-weight:700;color:#fff!important}
.usercard b{display:block;line-height:1.2}.usercard small{color:#AFC0D4!important}
.sidebrand{font:800 22px 'Bricolage Grotesque',sans-serif;padding:4px 2px 14px;color:#fff}
/* en-têtes et composants */
.ph{margin:0 0 1.2rem}.ph h1{font-size:2rem;margin:0}.ph p{color:var(--muted);margin:.2rem 0 0}
.badge{display:inline-block;padding:2px 10px;border-radius:99px;font-size:.78rem;font-weight:600}
.badge.ok{background:var(--ok-bg);color:var(--ok)}.badge.warn{background:var(--warn-bg);color:var(--warn)}
.badge.err{background:var(--err-bg);color:var(--err)}.badge.info{background:var(--info-bg);color:var(--info)}
.badge.role{background:var(--role);color:#fff}
.tag{display:inline-block;background:#EEF2F7;color:#3B4C61;border-radius:6px;padding:1px 8px;font-size:.78rem;margin:4px 6px 0 0}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px;margin:0 0 1.4rem}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px;border-top:3px solid var(--role)}
.kpi span{color:var(--muted);font-size:.85rem}.kpi b{display:block;font:700 1.9rem 'Bricolage Grotesque',sans-serif;line-height:1.25}.kpi small{color:var(--muted)}
.access{background:var(--card);border:1px solid var(--line);border-left:6px solid var(--role);border-radius:14px;padding:18px 22px}
.access h3{margin:0 0 2px;font-size:1.15rem}.access .who{color:var(--muted);margin-bottom:10px}
.access ul{list-style:none;padding:0;margin:12px 0 0}
.access li{padding:7px 0 7px 30px;position:relative;border-top:1px solid #EDF1F6}
.access li:before{content:"✓";position:absolute;left:0;top:7px;width:20px;height:20px;border-radius:50%;background:var(--role);color:#fff;font-size:.75rem;display:grid;place-items:center}
.alert{border-radius:12px;padding:12px 16px;margin:0 0 1rem;border:1px solid}
.alert.ok{background:var(--ok-bg);color:var(--ok);border-color:#BFE6D6}.alert.warn{background:var(--warn-bg);color:var(--warn);border-color:#F2D79B}
.alert.info{background:var(--info-bg);color:var(--info);border-color:#C3D6F0}.alert.err{background:var(--err-bg);color:var(--err);border-color:#F1BCB6}
.empty{border:1px dashed #B9C5D4;border-radius:14px;padding:26px;text-align:center;color:var(--muted);background:#F8FAFC}
.otitle{font:700 1.15rem 'Bricolage Grotesque',sans-serif}.ometa{color:var(--muted);margin:2px 0 6px}
.tblwrap{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:14px;margin-bottom:1rem}
.tbl{width:100%;border-collapse:collapse;font-size:.92rem}
.tbl th{text-align:left;font-weight:600;color:var(--muted);padding:10px 14px;border-bottom:1px solid var(--line);background:#F8FAFC}
.tbl td{padding:10px 14px;border-bottom:1px solid #EDF1F6}.tbl tr:last-child td{border-bottom:0}
.feedback{background:var(--ok-bg);color:var(--ok);border-radius:10px;padding:10px 14px;margin-top:8px}
/* connexion */
.brand{background:linear-gradient(160deg,#0E2A47 0%,#1D4F91 100%);border-radius:20px;padding:42px 38px;color:#fff;min-height:560px}
.brand h1{color:#fff!important;font-size:2.6rem;margin:14px 0 8px;line-height:1.08}
.brand p{color:#CFE0F5;font-size:1.05rem;max-width:30ch}
.brand .logo{width:54px;height:54px;border-radius:14px;background:#fff;display:grid;place-items:center;font-size:1.7rem}
.brand ul{list-style:none;padding:0;margin:28px 0}.brand li{padding:9px 0;border-top:1px solid rgba(255,255,255,.18);color:#E7F0FB}
.brand li b{color:#fff}.brand small{color:#9DB8DA}
.authhead h2{margin:0;font-size:1.7rem}.authhead p{color:var(--muted);margin:.2rem 0 1rem}
</style>
"""


# ------------------------------------------------------------------ utilitaires
def esc(v):
    return html.escape("" if v is None else str(v))


def md(s):
    st.markdown(s, unsafe_allow_html=True)


def badge(text, kind="info"):
    return f'<span class="badge {kind}">{esc(text)}</span>'


def status_badge(s):
    label, kind = STATUS.get(s, (s, "info"))
    return badge(label, kind)


def page_header(title, subtitle=""):
    md(f'<div class="ph"><h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div>')


def alert(kind, text):
    md(f'<div class="alert {kind}">{esc(text)}</div>')


def empty(text):
    md(f'<div class="empty">{esc(text)}</div>')


def kpis(items):
    md('<div class="kpis">' + "".join(
        f'<div class="kpi"><span>{esc(l)}</span><b>{esc("–" if v is None else v)}</b><small>{esc(h)}</small></div>'
        for l, v, h in items) + "</div>")


def cell(key, v):
    if key == "status":
        return status_badge(v)
    if key == "http":
        n = v or 0
        return badge(str(n) if n else "ERR", "ok" if 200 <= n < 300 else "warn" if 400 <= n < 500 else "err")
    if isinstance(v, bool):
        return "Oui" if v else "Non"
    if v is None or v == "" or v == []:
        return "–"
    if isinstance(v, list):
        return esc(", ".join(map(str, v)))
    if key == "type":
        return esc(TYPE_LABEL.get(v, v))
    if isinstance(v, str) and re.match(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", v):
        return f"{v[8:10]}/{v[5:7]}/{v[:4]} {v[11:16]}"
    return esc(v)


def table(rows, spec):
    """spec : liste de (clé, titre de colonne). Tableau HTML, sans pandas."""
    if not rows:
        empty("Rien à afficher pour le moment.")
        return
    head = "".join(f"<th>{esc(h)}</th>" for _, h in spec)
    body = "".join("<tr>" + "".join(f"<td>{cell(k, r.get(k))}</td>" for k, _ in spec) + "</tr>" for r in rows)
    md(f'<div class="tblwrap"><table class="tbl"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')


def api(method, path, body=None, params=None):
    s = st.session_state
    headers = {"Authorization": f"Bearer {s.token}"} if s.token else {}
    try:
        r = httpx.request(method, s.base.rstrip("/") + path, json=body, params=params,
                          headers=headers, timeout=15)
    except httpx.HTTPError as e:
        s.log.append({"requête": f"{method} {path}", "http": 0, "rôle": s.role or "public"})
        return 0, {"detail": f"La plateforme ne répond pas ({type(e).__name__} sur {s.base}). "
                             "Vérifiez que les services sont démarrés (docker compose ps)."}
    try:
        data = r.json() if r.content else None
    except ValueError:
        data = r.text
    s.log.append({"requête": f"{method} {path}", "http": r.status_code, "rôle": s.role or "public"})
    if r.status_code == 401 and s.token:
        s.update(token=None, role=None, name="", email="", sub="", page=None,
                 flash=("warn", "Votre session a expiré. Reconnectez-vous."))
        st.rerun()
    return r.status_code, data


def safe(method, path, params=None):
    code, data = api(method, path, params=params)
    return data if 200 <= code < 300 else None


def done(res, msg=None):
    code, data = res
    if 200 <= code < 300:
        if msg:
            alert("ok", msg)
        return True
    detail = data.get("detail") if isinstance(data, dict) else data
    alert("err", f"Action impossible ({code}) : {detail}")
    return False


def act(res, msg):
    if done(res):
        st.session_state.flash = ("ok", msg)
        st.rerun()


def decode(token):
    p = token.split(".")[1]
    p += "=" * (-len(p) % 4)
    return json.loads(base64.urlsafe_b64decode(p))


def login(email, pw):
    code, data = api("POST", "/auth/login", {"email": email.strip(), "password": pw})
    if code == 200:
        c = decode(data["access_token"])
        st.session_state.update(token=data["access_token"], role=c["role"], name=c["name"],
                                email=c.get("email", email), sub=c["sub"], page=None)
        st.rerun()
    done((code, data))


def goto(page):
    st.session_state.page = page
    st.rerun()


@st.cache_data(show_spinner=False)
def demo_student_id(base):
    try:
        r = httpx.post(base.rstrip("/") + "/auth/login",
                       json={"email": "etu@isi.tn", "password": "Passw0rd!"}, timeout=10)
        return decode(r.json()["access_token"])["sub"]
    except Exception:
        return ""


# ------------------------------------------------------------------ connexion et inscription
def auth_screen():
    left, right = st.columns([1.1, 1], gap="large")
    with left:
        md('<div class="brand"><div class="logo">🎓</div><h1>IDL-DOS Campus</h1>'
           "<p>Stages, notes et bien-être des étudiants ingénieurs, réunis sur une seule plateforme.</p>"
           "<ul><li><b>Stages et PFE</b> : offres, candidatures, suivi</li>"
           "<li><b>Notes</b> : bulletins avec moyenne pondérée</li>"
           "<li><b>Bien-être</b> : check-ins et carnet de santé confidentiel</li>"
           "<li><b>Chacun son espace</b> : vous ne voyez que ce que votre rôle autorise</li></ul>"
           "<small>ISI · Module Développement Orienté Service</small></div>")
    with right:
        md('<div class="authhead"><h2>Bienvenue</h2><p>Connectez-vous ou créez votre compte.</p></div>')
        t1, t2 = st.tabs(["Connexion", "Créer un compte"])
        with t1:
            with st.form("login"):
                email = st.text_input("Adresse e-mail", placeholder="prenom.nom@isi.tn")
                pw = st.text_input("Mot de passe", type="password")
                if st.form_submit_button("Se connecter", type="primary"):
                    if not email or not pw:
                        alert("warn", "Saisissez votre e-mail et votre mot de passe.")
                    else:
                        login(email, pw)
        with t2:
            with st.form("register"):
                name = st.text_input("Nom complet")
                email = st.text_input("Adresse e-mail", key="reg_email")
                role = st.selectbox("Je suis", REGISTRABLE,
                                    format_func=lambda r: f"{ROLES[r][0]} : {ROLES[r][1]}")
                c1, c2 = st.columns(2)
                pw = c1.text_input("Mot de passe (8 caractères minimum)", type="password", key="reg_pw")
                pw2 = c2.text_input("Confirmer le mot de passe", type="password")
                if st.form_submit_button("Créer mon compte", type="primary"):
                    if not (name.strip() and email.strip() and pw):
                        alert("warn", "Tous les champs sont obligatoires.")
                    elif "@" not in email:
                        alert("warn", "Adresse e-mail invalide.")
                    elif len(pw) < 8:
                        alert("warn", "Le mot de passe doit contenir au moins 8 caractères.")
                    elif pw != pw2:
                        alert("warn", "Les deux mots de passe ne correspondent pas.")
                    else:
                        code, data = api("POST", "/auth/register", {"email": email.strip(), "password": pw,
                                                                    "full_name": name.strip(), "role": role})
                        if code == 201:
                            login(email, pw)
                        elif code == 409:
                            alert("err", "Un compte existe déjà avec cette adresse e-mail.")
                        else:
                            done((code, data))
        with st.expander("Comptes de démonstration"):
            st.caption("Connexion en un clic, pour présenter chaque rôle.")
            cols = st.columns(3)
            for i, (label, em, p) in enumerate(DEMO_ACCOUNTS):
                if cols[i % 3].button(label, key="demo" + label):
                    login(em, p)
            if st.button("Créer les comptes de démonstration", key="mkdemo"):
                for em, nm, rl in DEMO_SIGNUP:
                    api("POST", "/auth/register", {"email": em, "password": "Passw0rd!", "full_name": nm, "role": rl})
                alert("ok", "Comptes prêts (ou déjà existants). Choisissez un rôle ci-dessus.")
        with st.expander("Paramètres"):
            st.text_input("Adresse de la passerelle (API Gateway)", key="base")


# ------------------------------------------------------------------ tableau de bord
def dashboard():
    s = st.session_state
    role = s.role
    label, desc, _ = ROLES[role]
    first = (s.name or "").split(" ")[0]
    page_header(f"Bonjour {first}", f"Espace {label.lower()} : {desc}.")

    if role == "student":
        offers, apps = safe("GET", "/offers"), safe("GET", "/applications/me")
        rep, summ = safe("GET", "/grades/report/me"), safe("GET", "/wellbeing/summary/me")
        kpis([("Offres ouvertes", len(offers) if offers is not None else None, "disponibles maintenant"),
              ("Mes candidatures", len(apps) if apps is not None else None, "envoyées"),
              ("Moyenne générale", rep.get("overall_average") if rep else None, rep.get("mention") or "aucune note" if rep else ""),
              ("Check-ins", summ.get("count") if summ else None, "sur 30 jours")])
        if summ and summ.get("attention"):
            alert("warn", summ["message"])
    elif role == "company":
        apps = safe("GET", "/applications")
        kpis([("Candidatures reçues", len(apps) if apps is not None else None, "sur vos offres"),
              ("En attente", sum(a["status"] == "pending" for a in apps) if apps else 0, "à examiner"),
              ("Acceptées", sum(a["status"] == "accepted" for a in apps) if apps else 0, "stagiaires retenus")])
    elif role == "supervisor":
        ass = safe("GET", "/assignments")
        kpis([("Stagiaires suivis", len(ass) if ass is not None else None, "affectations qui vous sont assignées")])
    elif role == "teacher":
        subs, grades = safe("GET", "/grades/subjects"), safe("GET", "/grades")
        kpis([("Matières", len(subs) if subs is not None else None, "enregistrées"),
              ("Notes saisies", len(grades) if grades is not None else None, "les plus récentes")])
    elif role == "health_staff":
        stats = safe("GET", "/wellbeing/stats")
        kpis([("Check-ins", stats.get("checkins") if stats else None, "sur 30 jours"),
              ("Étudiants concernés", stats.get("students") if stats else None, "données anonymisées")])
    elif role == "admin":
        users, ass = safe("GET", "/auth/users"), safe("GET", "/assignments")
        kpis([("Utilisateurs", len(users) if users is not None else None, "comptes créés"),
              ("Affectations", len(ass) if ass is not None else None, "en cours"),
              ("Sans encadrant", sum(not a.get("supervisor_id") for a in ass) if ass else 0, "à assigner")])

    c1, c2 = st.columns([1.4, 1], gap="large")
    with c1:
        md(f'<div class="access"><h3>Votre carte d’accès</h3>'
           f'<div class="who">{badge(label, "role")} &nbsp; {esc(s.email)}</div>'
           "Votre rôle vous donne le droit de :<ul>" + "".join(f"<li>{esc(p)}</li>" for p in PERMS[role]) + "</ul></div>")
    with c2:
        st.subheader("Pour commencer")
        for lbl, _ in PAGES[role][1:]:
            if st.button(lbl, key="go" + lbl):
                goto(lbl)


# ------------------------------------------------------------------ étudiant
def student_offers():
    page_header("Offres de stage et de PFE", "Filtrez les offres ouvertes et postulez directement.")
    with st.form("f_offers"):
        c1, c2, c3 = st.columns(3)
        typ = c1.selectbox("Type", [""] + list(TYPE_LABEL), format_func=lambda t: TYPE_LABEL.get(t, "Tous les types"))
        skill = c2.text_input("Compétence", placeholder="Python")
        q = c3.text_input("Mot-clé", placeholder="microservices")
        st.form_submit_button("Rechercher")
    res = api("GET", "/offers", params={k: v for k, v in {"type": typ, "skill": skill, "q": q}.items() if v})
    if not done(res):
        return
    if not res[1]:
        empty("Aucune offre ouverte ne correspond. Modifiez vos filtres ou revenez plus tard.")
    for o in res[1]:
        with st.container(border=True):
            a, b = st.columns([5, 1.3], vertical_alignment="center")
            with a:
                md(f'<div class="otitle">{esc(o["title"])}</div>'
                   f'<div class="ometa">{esc(o["company"])} · {esc(o["location"])} · {o["duration_weeks"]} semaines</div>'
                   f'{badge(TYPE_LABEL.get(o["type"], o["type"]), "info")} '
                   + "".join(f'<span class="tag">{esc(t)}</span>' for t in o.get("skills", [])))
            if b.button("Postuler", key="ap" + o["id"], type="primary"):
                act(api("POST", "/applications", {"offer_id": o["id"], "motivation": "Très motivé"}),
                    "Candidature envoyée. Retrouvez-la dans « Mes candidatures ».")


def student_applications():
    page_header("Mes candidatures", "L'état de chaque candidature envoyée.")
    res = api("GET", "/applications/me")
    if done(res):
        table(res[1], [("offer_title", "Offre"), ("status", "Statut"), ("created_at", "Envoyée le")])


def student_internship():
    page_header("Mon stage", "Votre affectation, votre journal et le retour de votre encadrant.")
    res = api("GET", "/assignments/me")
    if not done(res):
        return
    if not res[1]:
        empty("Pas encore d'affectation. Elle apparaît dès qu'une entreprise accepte votre candidature.")
        return
    labels = {f"{r['offer_title']} ({r['id'][-6:]})": r for r in res[1]}
    cur = labels[st.selectbox("Affectation", list(labels))]
    md(f'<p>{status_badge(cur["status"])} &nbsp; ' +
       (badge("Encadrant assigné", "ok") if cur.get("supervisor_id") else badge("En attente d'un encadrant", "warn")) + "</p>")
    fu = api("GET", "/followups", params={"assignment_id": cur["id"]})
    st.subheader("Journal de stage")
    if done(fu):
        if not fu[1]:
            empty("Votre journal est vide. Ajoutez votre première entrée ci-dessous.")
        for f in fu[1]:
            with st.expander(f"{f['title']}  ·  {f['kind']}"):
                st.write(f["content"])
                fb = f.get("feedback")
                if fb:
                    md(f'<div class="feedback"><b>{esc(fb["by_name"])}</b> : {esc(fb["comment"])} (note : {esc(fb.get("grade"))})</div>')
                else:
                    st.caption("Pas encore de retour de l'encadrant.")
    with st.form("f_fu", clear_on_submit=True):
        c1, c2 = st.columns([1, 2])
        kind = c1.selectbox("Nature", ["journal", "rapport", "reunion", "livrable"])
        title = c2.text_input("Titre", "Semaine 1")
        content = st.text_area("Contenu")
        if st.form_submit_button("Ajouter au journal", type="primary"):
            act(api("POST", "/followups", {"assignment_id": cur["id"], "kind": kind, "title": title,
                                           "content": content}), "Entrée ajoutée au journal.")


def student_grades():
    page_header("Notes et bulletin", "Vos moyennes par matière et votre moyenne générale pondérée.")
    res = api("GET", "/grades/report/me")
    if done(res):
        rep = res[1]
        kpis([("Moyenne générale", rep["overall_average"], "pondérée par les coefficients"),
              ("Mention", rep["mention"], "selon la moyenne"),
              ("Matières notées", len(rep["subjects"]), "")])
        table(rep["subjects"], [("subject_code", "Code"), ("subject_name", "Matière"), ("coefficient", "Coef."),
                                ("grades_count", "Notes"), ("average", "Moyenne")])
    g = api("GET", "/grades/me")
    with st.expander("Détail de mes notes"):
        if done(g):
            table(g[1], [("subject_code", "Matière"), ("kind", "Nature"), ("value", "Note"),
                         ("comment", "Commentaire"), ("teacher_name", "Enseignant")])


def student_wellbeing():
    page_header("Bien-être et carnet de santé", "Vos données restent privées : vous voyez même qui les consulte.")
    alert("info", "Données fictives à but pédagogique. Cette plateforme ne pose aucun diagnostic et ne prescrit rien.")
    t1, t2, t3, t4 = st.tabs(["Check-in du jour", "Résumé du mois", "Mon carnet", "Accès à mon carnet"])
    with t1:
        with st.form("f_ck"):
            c1, c2 = st.columns(2)
            mood = c1.slider("Humeur (1 = très basse, 5 = très bonne)", 1, 5, 3)
            stress = c2.slider("Stress (1 = faible, 5 = très élevé)", 1, 5, 3)
            sleep = st.number_input("Heures de sommeil", 0.0, 24.0, 7.0, 0.5)
            note = st.text_input("Une remarque ? (facultatif)")
            if st.form_submit_button("Enregistrer mon check-in", type="primary"):
                act(api("POST", "/wellbeing/checkins", {"mood": mood, "stress": stress, "sleep_hours": sleep,
                                                        "note": note}), "Check-in enregistré.")
    with t2:
        res = api("GET", "/wellbeing/summary/me")
        if done(res):
            s = res[1]
            if s["count"]:
                kpis([("Check-ins", s["count"], "sur 30 jours"), ("Humeur moyenne", s["avg_mood"], "sur 5"),
                      ("Stress moyen", s["avg_stress"], "sur 5"), ("Sommeil moyen", s["avg_sleep_hours"], "heures")])
                alert("warn" if s["attention"] else "ok", s["message"])
            else:
                empty("Aucun check-in ce mois-ci. Le premier se fait dans l'onglet « Check-in du jour ».")
    with t3:
        res = api("GET", "/wellbeing/record/me")
        if done(res):
            rec = res[1].get("record") or {}
            groups = ["", "A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
            ec = rec.get("emergency_contact") or {}
            with st.form("f_rec"):
                c1, c2 = st.columns(2)
                bg = c1.selectbox("Groupe sanguin (fictif)", groups, index=groups.index(rec.get("blood_group") or ""))
                al = c2.text_input("Allergies (séparées par des virgules)", ", ".join(rec.get("allergies", [])))
                n = c1.text_input("Contact d'urgence : nom", ec.get("name", ""))
                p = c2.text_input("Contact d'urgence : téléphone", ec.get("phone", ""))
                if st.form_submit_button("Enregistrer mon carnet", type="primary"):
                    body = {"blood_group": bg or None,
                            "allergies": [a.strip() for a in al.split(",") if a.strip()],
                            "declared_conditions": rec.get("declared_conditions", []),
                            "emergency_contact": {"name": n, "phone": p} if n and p else None}
                    act(api("PUT", "/wellbeing/record/me", body), "Carnet enregistré.")
            st.subheader("Consultations")
            table(res[1]["consultations"], [("created_at", "Date"), ("reason", "Motif"), ("note", "Note"),
                                            ("staff_name", "Soignant"), ("follow_up", "Suivi")])
    with t4:
        res = api("GET", "/wellbeing/record/me/access-log")
        if done(res):
            st.caption("Chaque lecture ou ajout par le personnel de santé est enregistré ici.")
            table(res[1], [("at", "Date"), ("by_name", "Qui"), ("by_role", "Rôle"), ("action", "Action")])


# ------------------------------------------------------------------ entreprise
def company_publish():
    page_header("Publier une offre", "Décrivez le stage ou le PFE que vous proposez.")
    with st.form("f_offer"):
        c1, c2 = st.columns([2, 1])
        title = c1.text_input("Titre de l'offre", "PFE Développement microservices")
        typ = c2.selectbox("Type", list(TYPE_LABEL), format_func=lambda t: TYPE_LABEL[t])
        desc = st.text_area("Description", "Conception d'une plateforme de gestion")
        c3, c4, c5 = st.columns(3)
        comp = c3.text_input("Entreprise", "ACME")
        loc = c4.text_input("Lieu", "Tunis")
        weeks = c5.number_input("Durée (semaines)", 1, 52, 24)
        skills = st.text_input("Compétences recherchées (séparées par des virgules)", "Python, Docker")
        if st.form_submit_button("Publier l'offre", type="primary"):
            act(api("POST", "/offers", {"title": title, "description": desc, "type": typ, "company": comp,
                                        "location": loc, "duration_weeks": int(weeks),
                                        "skills": [x.strip() for x in skills.split(",") if x.strip()]}),
                "Offre publiée : les étudiants peuvent maintenant postuler.")


def company_applications():
    page_header("Candidatures reçues", "Accepter une candidature crée l'affectation et marque l'offre comme pourvue.")
    res = api("GET", "/applications")
    if not done(res):
        return
    if not res[1]:
        empty("Aucune candidature pour le moment. Publiez une offre pour en recevoir.")
    for a in res[1]:
        with st.container(border=True):
            c1, c2, c3 = st.columns([4, 1.2, 1.2], vertical_alignment="center")
            c1.markdown(f"**{a['student_name']}** a postulé à *{a['offer_title']}*")
            c1.markdown(status_badge(a["status"]), unsafe_allow_html=True)
            if a["status"] == "pending":
                if c2.button("Accepter", key="y" + a["id"], type="primary"):
                    act(api("PATCH", f"/applications/{a['id']}/decision", {"decision": "accepted"}),
                        "Candidature acceptée : l'affectation est créée et l'offre est pourvue.")
                if c3.button("Refuser", key="n" + a["id"]):
                    act(api("PATCH", f"/applications/{a['id']}/decision", {"decision": "rejected"}),
                        "Candidature refusée.")


# ------------------------------------------------------------------ encadrant
def supervisor_followups():
    page_header("Suivi des stagiaires", "Lisez le journal de chaque stagiaire et donnez votre retour.")
    res = api("GET", "/assignments")
    if not done(res):
        return
    if not res[1]:
        empty("Aucun stagiaire ne vous est assigné pour le moment. L'administrateur effectue l'assignation.")
        return
    labels = {f"{r['student_name']} · {r['offer_title']}": r["id"] for r in res[1]}
    aid = labels[st.selectbox("Stagiaire", list(labels))]
    fu = api("GET", "/followups", params={"assignment_id": aid})
    if not done(fu):
        return
    if not fu[1]:
        empty("Le stagiaire n'a pas encore écrit dans son journal.")
    for f in fu[1]:
        with st.expander(f"{f['title']}  ·  {f['kind']}", expanded=not f.get("feedback")):
            st.write(f["content"])
            if f.get("feedback"):
                fb = f["feedback"]
                md(f'<div class="feedback">Votre retour : {esc(fb["comment"])} (note : {esc(fb.get("grade"))})</div>')
            with st.form("fb" + f["id"]):
                c1, c2 = st.columns([3, 1])
                comment = c1.text_input("Commentaire", "Bon départ, continuez ainsi")
                grade = c2.number_input("Note /20", 0.0, 20.0, 15.0, 0.5)
                if st.form_submit_button("Envoyer le retour", type="primary"):
                    act(api("PATCH", f"/followups/{f['id']}/feedback", {"comment": comment, "grade": grade}),
                        "Retour envoyé au stagiaire.")


# ------------------------------------------------------------------ enseignant
def subject_picker():
    res = api("GET", "/grades/subjects")
    if not done(res):
        return None
    if not res[1]:
        empty("Aucune matière. Créez-en une dans l'onglet « Matières ».")
        return None
    labels = {f"{s['code']} : {s['name']}": s["id"] for s in res[1]}
    return labels[st.selectbox("Matière", list(labels))]


def teacher_subjects():
    page_header("Matières", "Chaque matière a un code, un coefficient et un semestre.")
    res = api("GET", "/grades/subjects")
    if done(res):
        table(res[1], [("code", "Code"), ("name", "Matière"), ("coefficient", "Coef."), ("semester", "Semestre")])
    with st.form("f_sub", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns([1, 2, 1, 1])
        code, name = c1.text_input("Code"), c2.text_input("Nom de la matière")
        coef = c3.number_input("Coefficient", 0.5, 10.0, 2.0, 0.5)
        sem = c4.text_input("Semestre", "S5")
        if st.form_submit_button("Créer la matière", type="primary"):
            act(api("POST", "/grades/subjects", {"code": code, "name": name, "coefficient": coef, "semester": sem}),
                "Matière créée.")


def teacher_add_grade():
    page_header("Saisir une note", "L'étudiant est vérifié auprès du service d'authentification avant l'enregistrement.")
    sid = subject_picker()
    if not sid:
        return
    with st.form("f_gr"):
        student = st.text_input("Identifiant de l'étudiant", demo_student_id(st.session_state.base))
        c1, c2 = st.columns(2)
        kind = c1.selectbox("Nature", ["ds", "tp", "examen", "projet", "stage", "pfe"])
        value = c2.number_input("Note /20", 0.0, 20.0, 14.0, 0.5)
        comment = st.text_input("Commentaire")
        if st.form_submit_button("Enregistrer la note", type="primary"):
            done(api("POST", "/grades", {"student_id": student, "subject_id": sid, "kind": kind,
                                         "value": value, "comment": comment}), "Note enregistrée.")


def teacher_report():
    page_header("Bulletin d'un étudiant", "Moyenne par matière et moyenne générale pondérée.")
    student = st.text_input("Identifiant de l'étudiant", demo_student_id(st.session_state.base), key="rep_id")
    if student:
        res = api("GET", f"/grades/report/{student}")
        if done(res):
            rep = res[1]
            kpis([("Moyenne générale", rep["overall_average"], "pondérée"), ("Mention", rep["mention"], "")])
            table(rep["subjects"], [("subject_code", "Code"), ("subject_name", "Matière"), ("coefficient", "Coef."),
                                    ("grades_count", "Notes"), ("average", "Moyenne")])


def teacher_stats():
    page_header("Statistiques par matière", "Nombre de notes, moyenne, minimum et maximum.")
    sid = subject_picker()
    if sid:
        res = api("GET", f"/grades/subjects/{sid}/stats")
        if done(res):
            s = res[1]
            kpis([("Notes", s.get("count", 0), ""), ("Moyenne", s.get("average"), "sur 20"),
                  ("Minimum", s.get("min"), ""), ("Maximum", s.get("max"), "")])


# ------------------------------------------------------------------ personnel de santé
def staff_record():
    page_header("Carnets de santé", "Chaque ouverture de carnet est enregistrée et visible par l'étudiant.")
    alert("info", "Données fictives à but pédagogique. Aucun diagnostic, aucune prescription.")
    sid = st.text_input("Identifiant de l'étudiant", demo_student_id(st.session_state.base), key="staff_id")
    if st.button("Ouvrir le carnet", type="primary"):
        st.session_state.open_student = sid
    sid = st.session_state.get("open_student")
    if not sid:
        return
    res = api("GET", f"/wellbeing/records/{sid}")
    if not done(res):
        return
    r = res[1]
    rec = r.get("record") or {}
    st.subheader(r["student_name"])
    kpis([("Groupe sanguin", rec.get("blood_group"), "déclaré"),
          ("Allergies", ", ".join(rec.get("allergies", [])) or None, "déclarées"),
          ("Consultations", len(r["consultations"]), "enregistrées")])
    table(r["consultations"], [("created_at", "Date"), ("reason", "Motif"), ("note", "Note"),
                               ("staff_name", "Soignant"), ("follow_up", "Suivi")])
    with st.form("f_cons", clear_on_submit=True):
        reason = st.text_input("Motif", "Contrôle de routine (fictif)")
        note = st.text_area("Note", "Rien à signaler")
        follow = st.checkbox("Suivi nécessaire")
        if st.form_submit_button("Ajouter la consultation", type="primary"):
            act(api("POST", f"/wellbeing/records/{sid}/consultations",
                    {"reason": reason, "note": note, "follow_up": follow}), "Consultation ajoutée au carnet.")


def wellbeing_stats():
    page_header("Statistiques de bien-être", "Moyennes sur 30 jours, sans aucun identifiant d'étudiant.")
    res = api("GET", "/wellbeing/stats")
    if done(res):
        s = res[1]
        if not s.get("checkins"):
            empty("Aucun check-in sur les 30 derniers jours.")
        else:
            kpis([("Check-ins", s["checkins"], "30 jours"), ("Étudiants", s["students"], "ayant répondu"),
                  ("Humeur moyenne", s["avg_mood"], "sur 5"), ("Stress moyen", s["avg_stress"], "sur 5")])


# ------------------------------------------------------------------ administrateur
def admin_assign():
    page_header("Affecter les encadrants", "Chaque stagiaire affecté a besoin d'un encadrant.")
    ass = api("GET", "/assignments")
    sup = api("GET", "/auth/users", params={"role": "supervisor"})
    if not (done(ass) and done(sup)):
        return
    rows = [dict(a, supervisor="Assigné" if a.get("supervisor_id") else None) for a in ass[1]]
    table(rows, [("student_name", "Étudiant"), ("offer_title", "Offre"), ("status", "Statut"),
                 ("supervisor", "Encadrant")])
    if not ass[1] or not sup[1]:
        empty("Il faut au moins une affectation et un encadrant inscrit pour assigner.")
        return
    la = {f"{a['student_name']} : {a['offer_title']}": a["id"] for a in ass[1]}
    ls = {f"{s['full_name']} ({s['email']})": s["id"] for s in sup[1]}
    with st.form("f_sup"):
        c1, c2 = st.columns(2)
        a = la[c1.selectbox("Affectation", list(la))]
        s = ls[c2.selectbox("Encadrant", list(ls))]
        if st.form_submit_button("Assigner l'encadrant", type="primary"):
            act(api("PATCH", f"/assignments/{a}/supervisor", {"supervisor_id": s}), "Encadrant assigné.")


def admin_users():
    page_header("Utilisateurs", "Tous les comptes de la plateforme.")
    res = api("GET", "/auth/users")
    if done(res):
        table(res[1], [("full_name", "Nom"), ("email", "E-mail"), ("role", "Rôle")])


# ------------------------------------------------------------------ navigation
PAGES = {
    "student": [("Accueil", dashboard), ("Offres", student_offers), ("Mes candidatures", student_applications),
                ("Mon stage", student_internship), ("Notes et bulletin", student_grades),
                ("Bien-être et carnet", student_wellbeing)],
    "company": [("Accueil", dashboard), ("Publier une offre", company_publish),
                ("Candidatures", company_applications)],
    "supervisor": [("Accueil", dashboard), ("Suivi des stagiaires", supervisor_followups)],
    "teacher": [("Accueil", dashboard), ("Matières", teacher_subjects), ("Saisir une note", teacher_add_grade),
                ("Bulletin d'un étudiant", teacher_report), ("Statistiques", teacher_stats)],
    "health_staff": [("Accueil", dashboard), ("Carnets de santé", staff_record),
                     ("Statistiques", wellbeing_stats)],
    "admin": [("Accueil", dashboard), ("Encadrants", admin_assign), ("Utilisateurs", admin_users),
              ("Statistiques de bien-être", wellbeing_stats)],
}


def sidebar():
    s = st.session_state
    labels = [n for n, _ in PAGES[s.role]]
    if s.page not in labels:
        s.page = labels[0]
    initials = "".join(w[0] for w in s.name.split()[:2]).upper() or "?"
    with st.sidebar:
        md('<div class="sidebrand">🎓 IDL-DOS Campus</div>')
        md(f'<div class="usercard"><div class="avatar">{esc(initials)}</div><div><b>{esc(s.name)}</b>'
           f"<small>{esc(ROLES[s.role][0])}</small></div></div>")
        for lbl in labels:
            if st.button(lbl, key="nav" + lbl, type="primary" if lbl == s.page else "secondary"):
                goto(lbl)
        st.write("")
        if st.button("Se déconnecter", key="logout"):
            s.update(token=None, role=None, name="", email="", sub="", page=None)
            st.rerun()


def request_log():
    with st.expander("Journal technique : requêtes envoyées à la gateway"):
        table(list(reversed(st.session_state.log[-20:])),
              [("requête", "Requête"), ("http", "Code HTTP"), ("rôle", "Rôle")])


def main():
    md(CSS)
    s = st.session_state
    if not s.role:
        flash = s.pop("flash", None)
        if flash:
            alert(*flash)
        auth_screen()
        request_log()
        return
    md(f"<style>:root{{--role:{ROLES[s.role][2]}}}</style>")
    sidebar()
    flash = s.pop("flash", None)
    if flash:
        alert(*flash)
    dict(PAGES[s.role])[s.page]()
    request_log()


main()