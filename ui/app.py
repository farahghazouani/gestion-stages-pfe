"""IDL-DOS Campus : console Streamlit (inscription, connexion, vues par rôle)."""
import base64
import csv
import html
import io
import json
import os
import re
from datetime import date, datetime, time as dtime, timedelta

import altair as alt
import httpx
import pandas as pd
import streamlit as st

st.set_page_config(page_title="IDL-DOS Campus", page_icon=":material/school:", layout="wide",
                   initial_sidebar_state="expanded")

ACCENT = "#5B4FE9"
PALETTE = ["#5B4FE9", "#F59E0B", "#10B981", "#EF4444", "#0EA5E9", "#EC4899"]

# ------------------------------------------------------------------ icônes (Lucide, licence ISC)
ICONS = {
    "home": '<path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M9 22V12h6v10"/>',
    "briefcase": '<rect width="20" height="14" x="2" y="7" rx="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/>',
    "send": '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
    "map-pin": '<path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/>',
    "calendar": '<rect width="18" height="18" x="3" y="4" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    "building": '<rect width="16" height="20" x="4" y="2" rx="2"/><path d="M9 22v-4h6v4M8 6h.01M16 6h.01M12 6h.01M12 10h.01M12 14h.01M16 10h.01M16 14h.01M8 10h.01M8 14h.01"/>',
    "message": '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    "file": '<path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"/><path d="M14 2v6h6M16 13H8M16 17H8M10 9H8"/>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
    "user": '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
    "trending": '<path d="M22 7 13.5 15.5 8.5 10.5 2 17"/><path d="M16 7h6v6"/>',
    "check-circle": '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><path d="m9 11 3 3L22 4"/>',
    "x-circle": '<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6M9 9l6 6"/>',
    "award": '<circle cx="12" cy="8" r="6"/><path d="M15.48 12.89 17 22l-5-3-5 3 1.52-9.11"/>',
    "heart": '<path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/>',
    "activity": '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    "book": '<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10"/><path d="m9 12 2 2 4-4"/>',
    "flame": '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.07-2.14-.22-4.05 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.15.43-2.29 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
    "moon": '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>',
    "server": '<rect width="20" height="8" x="2" y="2" rx="2"/><rect width="20" height="8" x="2" y="14" rx="2"/><path d="M6 6h.01M6 18h.01"/>',
    "cap": '<path d="M22 10v6M2 10l10-5 10 5-10 5z"/><path d="M6 12v5c3 3 9 3 12 0v-5"/>',
    "layers": '<path d="m12 2 10 5-10 5L2 7z"/><path d="m2 17 10 5 10-5M2 12l10 5 10-5"/>',
    "smile": '<circle cx="12" cy="12" r="10"/><path d="M8 14s1.5 2 4 2 4-2 4-2M9 9h.01M15 9h.01"/>',
    "lock": '<rect width="18" height="11" x="3" y="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
    "info": '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
    "alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4M12 17h.01"/>',
    "star": '<path d="m12 2 3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01z"/>',
    "target": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    "bar": '<path d="M3 3v18h18"/><path d="M18 17V9M13 17V5M8 17v-3"/>',
    "monitor": '<rect width="20" height="14" x="2" y="3" rx="2"/><path d="M8 21h8M12 17v4"/>',
    "lightbulb": '<path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5"/><path d="M9 18h6M10 22h4"/>',
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "stetho": '<path d="M11 2v2M5 2v2M5 3H4a2 2 0 0 0-2 2v4a6 6 0 0 0 12 0V5a2 2 0 0 0-2-2h-1"/><path d="M8 15a6 6 0 0 0 12 0v-3"/><circle cx="20" cy="10" r="2"/>',
}


def ico(name, size=16, cls=""):
    return (f'<svg class="ico {cls}" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
            f'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            f'{ICONS.get(name, ICONS["info"])}</svg>')


# ------------------------------------------------------------------ données
# (libellé, description, couleur de l'avatar, icône)
ROLES = {
    "student": ("Étudiant", "postule aux stages, consulte ses notes et son bien-être", "#5B4FE9", "cap"),
    "company": ("Entreprise", "publie des offres et choisit ses stagiaires", "#F59E0B", "building"),
    "supervisor": ("Encadrant", "suit les stagiaires qui lui sont confiés", "#8B5CF6", "users"),
    "teacher": ("Enseignant", "saisit les notes et édite les bulletins", "#10B981", "book"),
    "health_staff": ("Personnel de santé", "assure le suivi des carnets de santé", "#EF4444", "stetho"),
    "admin": ("Administrateur", "affecte les encadrants et pilote la plateforme", "#0EA5E9", "shield"),
}
REGISTRABLE = ["student", "company", "supervisor", "teacher", "health_staff"]

PERMS = {
    "student": ["Consulter les offres, triées selon ses compétences",
                "Postuler avec une lettre de motivation, retirer une candidature",
                "Tenir le journal de son stage et lire le retour de son encadrant",
                "Consulter ses notes, son rang et télécharger son bulletin",
                "Saisir ses check-ins de bien-être et gérer son carnet de santé",
                "Voir qui a consulté son carnet de santé"],
    "company": ["Publier, fermer, rouvrir et supprimer ses offres",
                "Lire les lettres de motivation reçues",
                "Accepter ou refuser un candidat, avec un message",
                "Suivre ses stagiaires et clôturer un stage"],
    "supervisor": ["Voir les stagiaires qui lui sont assignés",
                   "Lire le journal de suivi de chaque stagiaire",
                   "Donner un commentaire et une note"],
    "teacher": ["Créer des matières avec leur coefficient",
                "Saisir, modifier et supprimer ses propres notes",
                "Consulter le bulletin et le rang d'un étudiant",
                "Voir la distribution des notes de chaque matière"],
    "health_staff": ["Ouvrir le carnet de santé d'un étudiant (chaque accès est journalisé)",
                     "Ajouter des consultations",
                     "Consulter les statistiques anonymisées de bien-être"],
    "admin": ["Assigner un encadrant à chaque affectation",
              "Consulter la liste des utilisateurs",
              "Surveiller l'état des microservices",
              "Consulter les statistiques anonymisées de bien-être"],
}
TIPS = {
    "student": "Ajoutez vos compétences dans « Mon profil » : les offres seront classées pour vous.",
    "company": "Un message accompagnant votre décision aide le candidat à progresser.",
    "supervisor": "Les entrées sans retour s'ouvrent automatiquement dans le suivi.",
    "teacher": "La page Statistiques montre la distribution des notes de chaque matière.",
    "health_staff": "Chaque ouverture de carnet est visible par l'étudiant concerné.",
    "admin": "« État des services » interroge les 6 microservices en direct.",
}
TYPE_LABEL = {"pfe": "PFE", "stage_ete": "Stage d'été", "stage_perfectionnement": "Perfectionnement"}
TYPE_PILL = {"pfe": "accent", "stage_ete": "warn", "stage_perfectionnement": "info"}
MODE_LABEL = {"sur_site": "Sur site", "hybride": "Hybride", "teletravail": "Télétravail"}
KIND_LABEL = {"journal": "Journal", "rapport": "Rapport", "reunion": "Réunion", "livrable": "Livrable"}
KIND_ICON = {"journal": ":material/edit_note:", "rapport": ":material/description:",
             "reunion": ":material/groups:", "livrable": ":material/inventory_2:"}
MOOD = ["Très basse", "Basse", "Neutre", "Bonne", "Excellente"]
STRESS = ["Très faible", "Faible", "Modéré", "Élevé", "Très élevé"]
STATUS = {"pending": ("En attente", "warn"), "accepted": ("Acceptée", "ok"), "rejected": ("Refusée", "err"),
          "open": ("Ouverte", "ok"), "filled": ("Pourvue", "info"), "closed": ("Fermée", "muted"),
          "confirmed": ("En cours", "ok"), "completed": ("Terminé", "info"),
          "ok": ("Opérationnel", "ok"), "degraded": ("Dégradé", "warn"), "down": ("Hors ligne", "err")}
DEMO_ACCOUNTS = [("Étudiant", "etu@isi.tn", "Passw0rd!", ":material/school:"),
                 ("Entreprise", "rh@acme.tn", "Passw0rd!", ":material/apartment:"),
                 ("Encadrant", "enc@isi.tn", "Passw0rd!", ":material/supervisor_account:"),
                 ("Enseignant", "prof@isi.tn", "Passw0rd!", ":material/menu_book:"),
                 ("Soignant", "inf@isi.tn", "Passw0rd!", ":material/medical_services:"),
                 ("Admin", "admin@isi.tn", "Admin1234!", ":material/admin_panel_settings:")]
DEMO_SIGNUP = [("etu@isi.tn", "Étudiant Test", "student"), ("rh@acme.tn", "ACME RH", "company"),
               ("enc@isi.tn", "Encadrant Test", "supervisor"), ("prof@isi.tn", "Professeur Test", "teacher"),
               ("inf@isi.tn", "Infirmière Test", "health_staff")]
KPI_ICONS = [("série", "flame"), ("moyenne générale", "award"), ("mention", "star"), ("rang", "trending"),
             ("validées", "check-circle"), ("offres", "briefcase"), ("candidature", "send"), ("envoyées", "send"),
             ("attente", "clock"), ("accept", "check-circle"), ("refus", "x-circle"), ("stagiaire", "users"),
             ("check-in", "heart"), ("humeur", "smile"), ("stress", "activity"), ("sommeil", "moon"),
             ("matières", "book"), ("notes", "file"), ("étudiant", "users"), ("utilisateur", "users"),
             ("services", "server"), ("affectation", "layers"), ("encadrant", "alert"), ("surveiller", "alert"),
             ("entrées", "file"), ("retour", "message"), ("sans retour", "message"), ("terminé", "check-circle"),
             ("consultation", "stetho"), ("groupe sanguin", "heart"), ("allergie", "info"), ("statut", "info"),
             ("médiane", "bar"), ("réussite", "target"), ("min", "bar"), ("moyenne", "bar")]

for k, v in {"token": None, "role": None, "name": "", "email": "", "sub": "", "page": None,
             "log": [], "base": os.getenv("GATEWAY_URL", "http://localhost:8000")}.items():
    st.session_state.setdefault(k, v)

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
:root{--accent:#5B4FE9;--accent-50:#F2F0FF;--accent-100:#E5E1FE;--ink:#111827;--ink2:#374151;--muted:#6B7280;--faint:#9CA3AF;
--line:#EDEFF3;--line2:#E3E6EC;--bg:#F7F8FA;--card:#FFFFFF;--col:#F2F4F7;
--ok:#047857;--ok-bg:#E7F8F0;--warn:#B45309;--warn-bg:#FEF3E2;--err:#B91C1C;--err-bg:#FDECEC;--info:#1D4ED8;--info-bg:#E8F0FE;
--shadow:0 1px 2px rgba(16,24,40,.04),0 1px 3px rgba(16,24,40,.06)}
html,body,.stApp,.stApp *{font-family:'Plus Jakarta Sans',system-ui,-apple-system,sans-serif}
.stApp [data-testid="stIconMaterial"],.stApp [data-testid="stExpanderIcon"],.stApp [data-testid*="IconMaterial"],.stApp .material-symbols-rounded{font-family:'Material Symbols Rounded'!important}
.stApp{background:var(--bg);color:var(--ink)}
.stApp h1,.stApp h2,.stApp h3{color:var(--ink);letter-spacing:-.02em;font-weight:700}
.stApp h3{font-size:1.05rem}
header[data-testid="stHeader"]{background:transparent;height:0}
[data-testid="stToolbar"],#MainMenu,footer,[data-testid="stDecoration"]{display:none!important}
.block-container{padding-top:1.2rem;max-width:1240px}
.ico{vertical-align:-3px;flex:none}
/* ---------- animations discrètes ---------- */
@keyframes fadeUp{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
@keyframes grow{from{width:0}}
@keyframes pulse{0%{box-shadow:0 0 0 0 rgba(91,79,233,.35)}70%{box-shadow:0 0 0 8px transparent}100%{box-shadow:0 0 0 0 transparent}}
.ph,.kpi,.panel,.tblwrap,.alert,.empty,.stepper,.svc,.kcard{animation:fadeUp .35s ease both}
.kpi:nth-child(2){animation-delay:.04s}.kpi:nth-child(3){animation-delay:.08s}.kpi:nth-child(4){animation-delay:.12s}.kpi:nth-child(5){animation-delay:.16s}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
/* ---------- boutons ---------- */
.stApp button{border-radius:10px!important;font-weight:600!important;font-size:.875rem!important;transition:all .15s ease!important}
[data-testid="stBaseButton-primary"],[data-testid="stBaseButton-primaryFormSubmit"]{background:var(--accent)!important;border:1px solid var(--accent)!important;color:#fff!important;box-shadow:0 1px 2px rgba(91,79,233,.25)}
[data-testid="stBaseButton-primary"]:hover,[data-testid="stBaseButton-primaryFormSubmit"]:hover{background:#4C40DB!important;border-color:#4C40DB!important}
[data-testid="stBaseButton-primary"] *,[data-testid="stBaseButton-primaryFormSubmit"] *{color:#fff!important}
[data-testid="stBaseButton-secondary"],[data-testid="stBaseButton-secondaryFormSubmit"],[data-testid="stPopoverButton"],[data-testid="stBaseButton-tertiary"]{background:#fff!important;border:1px solid var(--line2)!important;color:var(--ink2)!important;box-shadow:var(--shadow)}
[data-testid="stBaseButton-secondary"]:hover,[data-testid="stBaseButton-secondaryFormSubmit"]:hover,[data-testid="stPopoverButton"]:hover{border-color:#C9C3FB!important;color:var(--accent)!important;background:var(--accent-50)!important}
[data-testid="stBaseButton-secondary"] [data-testid="stIconMaterial"]{color:var(--muted)}
[data-testid="stBaseButton-secondary"]:hover [data-testid="stIconMaterial"]{color:var(--accent)}
button:disabled{opacity:.6}
/* ---------- champs ---------- */
[data-baseweb="input"],[data-baseweb="select"]>div,[data-baseweb="textarea"]{border-radius:10px!important;border-color:var(--line2)!important;background:#fff!important}
[data-baseweb="input"]:focus-within,[data-baseweb="select"]>div:focus-within,[data-baseweb="textarea"]:focus-within{border-color:var(--accent)!important;box-shadow:0 0 0 3px var(--accent-100)!important}
.stApp label p{font-weight:600;font-size:.82rem;color:var(--ink2)}
[data-testid="stForm"]{background:var(--card);border:1px solid var(--line)!important;border-radius:16px;padding:1.25rem 1.35rem;box-shadow:var(--shadow)}
[data-testid="stSlider"] [role="slider"]{background:var(--accent)!important}
/* ---------- onglets ---------- */
.stTabs [data-baseweb="tab-list"]{gap:22px;border-bottom:1px solid var(--line2)}
.stTabs [data-baseweb="tab"]{padding:10px 2px;font-weight:600;color:var(--muted)}
.stTabs [aria-selected="true"]{color:var(--accent)!important}
.stTabs [data-baseweb="tab-highlight"]{background:var(--accent)!important;height:2px}
.stTabs [data-baseweb="tab-border"]{display:none}
/* ---------- expanders ---------- */
[data-testid="stExpander"] details{border:1px solid var(--line)!important;border-radius:14px!important;background:#fff;box-shadow:var(--shadow)}
[data-testid="stExpander"] summary{font-weight:600;color:var(--ink2)}
[data-testid="stExpander"] summary [data-testid="stIconMaterial"]{color:var(--accent)}
/* ---------- barre latérale ---------- */
[data-testid="stSidebar"]{background:#fff;border-right:1px solid var(--line)}
[data-testid="stSidebar"]>div:first-child{padding-top:.4rem}
[data-testid="stSidebarHeader"]{height:2.2rem}
[data-testid="stSidebar"] .stButton button{width:100%;justify-content:flex-start;border:0!important;box-shadow:none!important;background:transparent!important;color:var(--ink2)!important;font-weight:500!important;padding:.5rem .75rem!important;min-height:2.4rem}
[data-testid="stSidebar"] .stButton button>div{justify-content:flex-start}
[data-testid="stSidebar"] .stButton button [data-testid="stIconMaterial"]{color:var(--faint);font-size:1.2rem}
[data-testid="stSidebar"] .stButton button:hover{background:#F6F7F9!important;color:var(--ink)!important}
[data-testid="stSidebar"] .stButton button[data-testid="stBaseButton-primary"]{background:var(--accent-50)!important;color:var(--accent)!important;font-weight:600!important}
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] *{color:var(--accent)!important}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"]{gap:.15rem}
.brandrow{display:flex;align-items:center;gap:10px;padding:2px 6px 18px;font-weight:800;font-size:1.05rem;color:var(--ink)}
.logo{width:32px;height:32px;border-radius:9px;background:linear-gradient(135deg,#6D5DF5,#4338CA);display:grid;place-items:center;color:#fff;box-shadow:0 4px 10px -2px rgba(91,79,233,.45)}
.navlabel{font-size:.68rem;font-weight:700;letter-spacing:.09em;color:var(--faint);text-transform:uppercase;padding:14px 12px 8px}
.helpcard{margin:22px 4px 8px;background:var(--col);border-radius:14px;padding:18px 14px 14px;text-align:center;position:relative}
.helpcard .bulb{width:38px;height:38px;border-radius:50%;background:#FEF3C7;color:#D97706;display:grid;place-items:center;margin:-36px auto 8px;box-shadow:0 0 0 6px #FFFBEB}
.helpcard b{font-size:.85rem;color:var(--ink)}.helpcard p{font-size:.76rem;color:var(--muted);margin:4px 0 10px;line-height:1.45}
.helpcard .status{display:flex;align-items:center;justify-content:center;gap:6px;font-size:.74rem;font-weight:600;color:var(--ink2);background:#fff;border-radius:9px;padding:7px}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%}
.dot.ok{background:#10B981;box-shadow:0 0 0 3px #D1FAE5}.dot.err{background:#EF4444;box-shadow:0 0 0 3px #FEE2E2}
/* ---------- barre supérieure ---------- */
.topbar{display:flex;align-items:center;justify-content:space-between;padding:0 0 18px;margin-bottom:22px;border-bottom:1px solid var(--line)}
.crumb{display:flex;align-items:center;gap:8px;color:var(--muted);font-size:.85rem;font-weight:500}
.crumb b{color:var(--ink);font-weight:600}.crumb .sep{color:var(--line2)}
.tbr{display:flex;align-items:center;gap:14px}
.chip{display:flex;align-items:center;gap:7px;height:36px;padding:0 12px;border:1px solid var(--line2);border-radius:10px;background:#fff;color:var(--ink2);font-size:.8rem;font-weight:600}
.chip .ico{color:var(--muted)}
.tbuser{display:flex;align-items:center;gap:10px;padding-left:14px;border-left:1px solid var(--line2)}
.tbuser b{display:block;font-size:.85rem;line-height:1.2;color:var(--ink)}.tbuser small{color:var(--muted);font-size:.75rem}
.avatar{width:36px;height:36px;border-radius:50%;display:grid;place-items:center;font-weight:700;font-size:.8rem;color:#fff;flex:none;border:2px solid #fff;box-shadow:0 0 0 1px var(--line2)}
.avs{display:flex}.avs .avatar{width:26px;height:26px;font-size:.62rem;margin-left:-7px}.avs .avatar:first-child{margin-left:0}
/* ---------- en-tête de page ---------- */
.ph{display:flex;align-items:flex-end;justify-content:space-between;margin:0 0 1.4rem}
.ph h1{font-size:2rem;font-weight:800;margin:0;padding:0;letter-spacing:-.03em}
.ph p{color:var(--muted);margin:.35rem 0 0;font-size:.92rem}
/* ---------- pastilles ---------- */
.pill{display:inline-flex;align-items:center;gap:5px;padding:2px 9px;border-radius:6px;font-size:.72rem;font-weight:600;line-height:1.5;white-space:nowrap}
.pill.ok{background:var(--ok-bg);color:var(--ok)}.pill.warn{background:var(--warn-bg);color:var(--warn)}
.pill.err{background:var(--err-bg);color:var(--err)}.pill.info{background:var(--info-bg);color:var(--info)}
.pill.accent{background:var(--accent-50);color:var(--accent)}.pill.muted{background:#F1F2F4;color:var(--muted)}
.tag{display:inline-block;background:#F3F4F6;color:#4B5563;border-radius:6px;padding:2px 8px;font-size:.72rem;font-weight:500;margin:6px 6px 0 0}
.tag.hit{background:var(--accent-50);color:var(--accent);font-weight:600}
/* ---------- indicateurs ---------- */
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px;margin:0 0 1.5rem}
.kpi{display:flex;gap:14px;align-items:center;background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px 18px;box-shadow:var(--shadow);transition:transform .2s,box-shadow .2s}
.kpi:hover{transform:translateY(-2px);box-shadow:0 8px 20px -10px rgba(16,24,40,.18)}
.kpi .ki{width:42px;height:42px;border-radius:12px;display:grid;place-items:center;flex:none}
.kpi span{color:var(--muted);font-size:.78rem;font-weight:500}
.kpi b{display:block;font-size:1.5rem;font-weight:800;line-height:1.25;letter-spacing:-.02em;color:var(--ink)}
.kpi small{color:var(--faint);font-size:.72rem}
/* ---------- cartes et panneaux ---------- */
.panel{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px 22px;box-shadow:var(--shadow)}
.ptitle{margin:0 0 6px;display:flex;align-items:center;gap:8px;font-weight:700;font-size:1.05rem;color:var(--ink)}
[data-testid="stHeaderActionElements"],.stApp a.anchor-link{display:none!important}
.panel .sub{color:var(--muted);font-size:.85rem;margin-bottom:6px}
.perms{list-style:none;padding:0;margin:10px 0 0}
.perms li{display:flex;gap:10px;align-items:flex-start;padding:9px 0;border-top:1px solid var(--line);font-size:.88rem;color:var(--ink2)}
.perms li .ck{width:20px;height:20px;border-radius:6px;background:var(--accent-50);color:var(--accent);display:grid;place-items:center;flex:none;margin-top:1px}
[class*="st-key-card"]{background:#fff;border:1px solid var(--line)!important;border-radius:16px!important;box-shadow:var(--shadow);padding:16px 18px!important;transition:box-shadow .2s,transform .2s}
[class*="st-key-card"]:hover{box-shadow:0 10px 24px -14px rgba(16,24,40,.25)}
.ctitle{font-size:1rem;font-weight:700;color:var(--ink);margin:6px 0 2px;letter-spacing:-.01em}
.cdesc{color:var(--muted);font-size:.82rem;line-height:1.5;margin:2px 0 4px}
.meta{display:flex;flex-wrap:wrap;gap:14px;color:var(--muted);font-size:.78rem;margin-top:10px}
.meta span{display:inline-flex;align-items:center;gap:5px}
.cfoot{display:flex;align-items:center;justify-content:space-between;margin-top:12px;padding-top:10px;border-top:1px solid var(--line)}
.match{display:flex;align-items:center;gap:10px;font-size:.76rem;color:var(--muted)}
.match .bar{width:110px;height:6px;border-radius:9px;background:#EEF0F4;overflow:hidden}
.match .bar i{display:block;height:100%;border-radius:9px;background:var(--accent);animation:grow .9s cubic-bezier(.2,.7,.2,1) both}
.match b{color:var(--accent)}
.quote{border-left:3px solid var(--accent-100);background:#FAFAFB;padding:8px 12px;border-radius:0 10px 10px 0;color:var(--ink2);font-size:.83rem;margin:8px 0;line-height:1.5}
.feedback{display:flex;gap:10px;background:var(--ok-bg);color:var(--ok);border-radius:12px;padding:10px 14px;margin-top:8px;font-size:.88rem}
/* ---------- kanban ---------- */
[class*="st-key-kcol"]{background:var(--col);border-radius:16px;padding:14px 12px!important;gap:.7rem}
.khead{display:flex;align-items:center;gap:8px;font-weight:700;font-size:.88rem;color:var(--ink);padding:2px 4px}
.khead .kcount{background:#E4E7EC;color:var(--muted);font-size:.7rem;font-weight:700;border-radius:99px;padding:1px 8px}
.kbar{height:3px;border-radius:3px;margin:8px 0 12px}
.kempty{border:1.5px dashed #D5D9E0;border-radius:12px;padding:22px 10px;text-align:center;color:var(--faint);font-size:.8rem}
[class*="st-key-kcol"] [class*="st-key-card"]{padding:14px!important}
/* ---------- tableaux, alertes ---------- */
.tblwrap{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:16px;margin-bottom:1rem;box-shadow:var(--shadow)}
.tbl{width:100%;border-collapse:collapse;font-size:.86rem}
.tbl th{text-align:left;font-weight:600;font-size:.72rem;text-transform:uppercase;letter-spacing:.05em;color:var(--muted);padding:11px 16px;border-bottom:1px solid var(--line);background:#FAFBFC}
.tbl td{padding:12px 16px;border-bottom:1px solid var(--line);color:var(--ink2)}.tbl tr:last-child td{border-bottom:0}
.tbl tbody tr:hover{background:#FAFAFF}
.alert{display:flex;gap:10px;align-items:flex-start;border-radius:12px;padding:12px 14px;margin:0 0 1rem;border:1px solid;font-size:.88rem;font-weight:500}
.alert .ico{margin-top:1px}
.alert.ok{background:var(--ok-bg);color:var(--ok);border-color:#BBEBD5}.alert.warn{background:var(--warn-bg);color:var(--warn);border-color:#FAD9A8}
.alert.info{background:var(--accent-50);color:#4338CA;border-color:var(--accent-100)}.alert.err{background:var(--err-bg);color:var(--err);border-color:#F7C4C4}
.empty{border:1.5px dashed #D5D9E0;border-radius:16px;padding:28px;text-align:center;color:var(--muted);background:#fff;font-size:.88rem}
/* ---------- frise ---------- */
.stepper{display:flex;background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px 10px;margin:.2rem 0 1.5rem;box-shadow:var(--shadow)}
.step{flex:1;text-align:center;position:relative;font-size:.76rem;font-weight:500;color:var(--faint)}
.step:not(:last-child):after{content:"";position:absolute;top:14px;left:calc(50% + 18px);right:calc(-50% + 18px);height:2px;border-radius:2px;background:var(--line2)}
.step.done:not(:last-child):after{background:var(--accent);animation:grow .7s ease both}
.step .c{width:30px;height:30px;border-radius:50%;margin:0 auto 8px;display:grid;place-items:center;background:#F1F2F4;color:var(--faint);font-weight:700;font-size:.78rem}
.step.done .c{background:var(--accent);color:#fff}
.step.cur .c{background:#fff;color:var(--accent);border:2px solid var(--accent);animation:pulse 1.8s infinite}
.step.done,.step.cur{color:var(--ink);font-weight:600}
/* ---------- services ---------- */
.svcs{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px}
.svc{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px 18px;box-shadow:var(--shadow)}
.svc .top{display:flex;align-items:center;justify-content:space-between}
.svc b{font-size:.95rem;display:flex;align-items:center;gap:8px}.svc .si{width:32px;height:32px;border-radius:9px;background:var(--accent-50);color:var(--accent);display:grid;place-items:center}
.svc small{color:var(--muted);display:flex;justify-content:space-between;margin-top:12px;font-size:.78rem;padding-top:10px;border-top:1px solid var(--line)}
/* ---------- connexion ---------- */
.brand{background:radial-gradient(1200px 400px at 0% 0%,#6D5DF5 0%,transparent 60%),linear-gradient(160deg,#4338CA,#312E81);border-radius:24px;padding:40px;color:#fff;position:relative;overflow:hidden}
.brand:before{content:"";position:absolute;inset:0;background-image:linear-gradient(rgba(255,255,255,.06) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.06) 1px,transparent 1px);background-size:32px 32px;mask-image:linear-gradient(180deg,#000,transparent 85%)}
.brand>*{position:relative}
.brand .lg{display:flex;align-items:center;gap:10px;font-weight:800;font-size:1.05rem}
.brand .lg .logo{background:#fff;color:#4338CA;box-shadow:none}
.brand h1{color:#fff!important;font-size:2.4rem;font-weight:800;margin:56px 0 12px;line-height:1.1;letter-spacing:-.03em}
.brand p{color:#C7D2FE;font-size:1rem;max-width:34ch;line-height:1.55}
.feat{display:flex;gap:12px;align-items:flex-start;margin-top:16px}
.feat .fi{width:36px;height:36px;border-radius:10px;background:rgba(255,255,255,.12);display:grid;place-items:center;flex:none;border:1px solid rgba(255,255,255,.18)}
.feat b{display:block;font-size:.9rem}.feat span{color:#C7D2FE;font-size:.8rem}
.brand .foot{margin-top:44px;padding-top:16px;border-top:1px solid rgba(255,255,255,.14);display:flex;justify-content:space-between;color:#A5B4FC;font-size:.75rem}
.authhead h2{margin:8px 0 0;font-size:1.6rem;font-weight:800}.authhead p{color:var(--muted);margin:.3rem 0 1rem;font-size:.9rem}
</style>
"""


# ------------------------------------------------------------------ utilitaires d'affichage
def esc(v):
    return html.escape("" if v is None else str(v))


def md(s):
    st.markdown(s, unsafe_allow_html=True)


def pill(text, kind="info", icon=None):
    return f'<span class="pill {kind}">{ico(icon, 12) if icon else ""}{esc(text)}</span>'


badge = pill


def status_badge(s):
    label, kind = STATUS.get(s, (s, "info"))
    return pill(label, kind)


def initials(name):
    return "".join(w[0] for w in (name or "?").split()[:2]).upper() or "?"


def avatar(name, color=ACCENT):
    return f'<div class="avatar" style="background:{color}" title="{esc(name)}">{esc(initials(name))}</div>'


def avatars(names):
    return '<div class="avs">' + "".join(avatar(n, PALETTE[i % len(PALETTE)]) for i, n in enumerate(names)) + "</div>"


def page_header(title, subtitle=""):
    md(f'<div class="ph"><div><h1>{title}</h1><p>{esc(subtitle)}</p></div></div>')


ALERT_ICON = {"ok": "check-circle", "warn": "alert", "err": "x-circle", "info": "info"}


def alert(kind, text):
    md(f'<div class="alert {kind}">{ico(ALERT_ICON.get(kind, "info"), 18)}<div>{esc(text)}</div></div>')


def empty(text):
    md(f'<div class="empty">{esc(text)}</div>')


def kpi_icon(label):
    low = label.lower()
    return next((i for k, i in KPI_ICONS if k in low), "activity")


def kpis(items):
    tints = [("#F2F0FF", "#5B4FE9"), ("#FEF3E2", "#D97706"), ("#E7F8F0", "#059669"),
             ("#FDECEC", "#DC2626"), ("#E8F4FD", "#0284C7")]
    out = []
    for i, (l, v, h) in enumerate(items):
        bg, fg = tints[i % len(tints)]
        out.append(f'<div class="kpi"><div class="ki" style="background:{bg};color:{fg}">{ico(kpi_icon(l), 20)}</div>'
                   f'<div><span>{esc(l)}</span><b>{esc("–" if v is None else v)}</b><small>{esc(h)}</small></div></div>')
    md('<div class="kpis">' + "".join(out) + "</div>")


def fmt_date(v, with_time=True):
    if isinstance(v, str) and re.match(r"\d{4}-\d{2}-\d{2}", v):
        d = f"{v[8:10]}/{v[5:7]}/{v[:4]}"
        return f"{d} {v[11:16]}" if with_time and len(v) >= 16 else d
    return v


def cell(key, v):
    if key in ("status", "health"):
        return status_badge(v)
    if key == "http":
        n = v or 0
        return pill(str(n) if n else "ERR", "ok" if 200 <= n < 300 else "warn" if 400 <= n < 500 else "err")
    if key == "role":
        r = ROLES.get(v)
        return f'<span style="display:inline-flex;gap:6px;align-items:center">{ico(r[3], 14)} {esc(r[0])}</span>' if r else esc(v)
    if key == "validated":
        return pill("Validée", "ok") if v else pill("Non validée", "err")
    if key == "action":
        return pill("Lecture", "info", "info") if v == "read" else pill("Écriture", "warn", "file")
    if isinstance(v, bool):
        return "Oui" if v else "Non"
    if v is None or v == "" or v == []:
        return "–"
    if isinstance(v, list):
        return esc(", ".join(map(str, v)))
    if key == "type":
        return pill(TYPE_LABEL.get(v, v), TYPE_PILL.get(v, "info"))
    if key == "kind":
        return esc(KIND_LABEL.get(v, v))
    if isinstance(v, str) and re.match(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", v):
        return esc(fmt_date(v))
    return esc(v)


def table(rows, spec):
    """spec : liste de (clé, titre de colonne). Tableau HTML stylé."""
    if not rows:
        empty("Rien à afficher pour le moment.")
        return
    head = "".join(f"<th>{esc(h)}</th>" for _, h in spec)
    body = "".join("<tr>" + "".join(f"<td>{cell(k, r.get(k))}</td>" for k, _ in spec) + "</tr>" for r in rows)
    md(f'<div class="tblwrap"><table class="tbl"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')


def card(key):
    """Carte blanche (conteneur Streamlit stylé par sa clé)."""
    return st.container(border=False, key=f"card-{key}")


def kanban(columns):
    """columns : liste de (titre, couleur, éléments). Renvoie les conteneurs de colonnes."""
    cols = st.columns(len(columns), gap="medium")
    out = []
    for c, (title, color, items) in zip(cols, columns):
        box = c.container(key=f"kcol-{re.sub(r'[^a-z]', '', title.lower())}")
        box.markdown(f'<div class="khead"><span class="dot" style="background:{color}"></span>{esc(title)}'
                     f'<span class="kcount">{len(items)}</span></div><div class="kbar" style="background:{color}"></div>',
                     unsafe_allow_html=True)
        if not items:
            box.markdown('<div class="kempty">Aucun élément</div>', unsafe_allow_html=True)
        out.append(box)
    return out


def bar_chart(df, x, y, title_x="", title_y="", rule=None, height=260):
    base = alt.Chart(df).encode(x=alt.X(x, title=title_x, sort=None, axis=alt.Axis(labelAngle=0)),
                                y=alt.Y(y, title=title_y))
    chart = base.mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, color=ACCENT, size=34)
    chart = chart + base.mark_text(dy=-9, color="#374151", fontWeight=600).encode(text=y)
    if rule is not None:
        chart = chart + alt.Chart(pd.DataFrame({"v": [rule]})).mark_rule(
            color="#EF4444", strokeDash=[4, 4], size=1.5).encode(y="v")
    st.altair_chart(chart.properties(height=height, background="transparent").configure_view(stroke=None)
                    .configure_axis(grid=False, domainColor="#E3E6EC", tickColor="#E3E6EC",
                                    labelColor="#6B7280", titleColor="#6B7280", labelFont="Plus Jakarta Sans",
                                    titleFont="Plus Jakarta Sans")
                    .configure_axisY(grid=True, gridColor="#F1F2F4", domain=False),
                    use_container_width=True)


def line_chart(df, x, series, height=260, domain=(1, 5)):
    df = df.sort_values(x).assign(Jour=lambda d: d[x].dt.strftime("%d/%m"))
    long = df.melt(id_vars=["Jour"], value_vars=list(series), var_name="Indicateur", value_name="Valeur")
    long["Indicateur"] = long["Indicateur"].map(series)
    chart = alt.Chart(long).mark_line(point=alt.OverlayMarkDef(size=50, filled=True), strokeWidth=2.5,
                                      interpolate="monotone").encode(
        x=alt.X("Jour:O", title="", sort=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("Valeur:Q", scale=alt.Scale(domain=list(domain)), title=""),
        color=alt.Color("Indicateur:N", scale=alt.Scale(range=[ACCENT, "#F59E0B", "#10B981"]),
                        legend=alt.Legend(orient="top", title=None, labelFont="Plus Jakarta Sans")),
        tooltip=["Jour", "Indicateur", "Valeur"])
    st.altair_chart(chart.properties(height=height, background="transparent").configure_view(stroke=None)
                    .configure_axis(grid=False, domainColor="#E3E6EC", labelColor="#6B7280",
                                    labelFont="Plus Jakarta Sans")
                    .configure_axisY(grid=True, gridColor="#F1F2F4", domain=False), use_container_width=True)


def stepper(steps, current):
    """Frise de progression : steps = libellés, current = index de l'étape en cours."""
    html_steps = "".join(
        f'<div class="step {"done" if i < current else "cur" if i == current else ""}">'
        f'<div class="c">{ico("check", 14) if i < current else i + 1}</div>{esc(s)}</div>'
        for i, s in enumerate(steps))
    md(f'<div class="stepper">{html_steps}</div>')


# ------------------------------------------------------------------ accès à l'API
def api(method, path, body=None, params=None):
    s = st.session_state
    headers = {"Authorization": f"Bearer {s.token}"} if s.token else {}
    try:
        r = httpx.request(method, s.base.rstrip("/") + path, json=body, params=params,
                          headers=headers, timeout=15)
    except httpx.HTTPError as e:
        s.log.append({"requête": f"{method} {path}", "http": 0, "rôle": s.role or "public", "durée": "–"})
        return 0, {"detail": f"La plateforme ne répond pas ({type(e).__name__} sur {s.base}). "
                             "Vérifiez que les services sont démarrés (python scripts/run_all.py)."}
    try:
        data = r.json() if r.content else None
    except ValueError:
        data = r.text
    s.log.append({"requête": f"{method} {path}", "http": r.status_code, "rôle": s.role or "public",
                  "durée": r.headers.get("x-response-time", "–"), "id": r.headers.get("x-request-id", "")})
    s.log = s.log[-200:]
    if r.status_code == 401 and s.token:
        s.update(token=None, role=None, name="", email="", sub="", page=None,
                 flash=("warn", "Votre session a expiré. Reconnectez-vous."))
        st.rerun()
    return r.status_code, data


def safe(method, path, params=None):
    code, data = api(method, path, params=params)
    return data if 200 <= code < 300 else None


def error_text(data):
    detail = data.get("detail") if isinstance(data, dict) else data
    if isinstance(detail, list):  # erreurs de validation 422 de FastAPI
        detail = " ; ".join(f"{'.'.join(map(str, d.get('loc', [])[1:]))} : {d.get('msg')}" for d in detail)
    return detail


def done(res, msg=None):
    code, data = res
    if 200 <= code < 300:
        if msg:
            alert("ok", msg)
        return True
    alert("err", f"Action impossible ({code}) : {error_text(data)}")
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


def students_list():
    return safe("GET", "/auth/students") or []


def student_picker(key, label="Étudiant"):
    """Choix d'un étudiant par son nom : plus besoin de copier un identifiant."""
    studs = students_list()
    if not studs:
        empty("Aucun étudiant inscrit pour le moment.")
        return None
    opts = {f"{s['full_name']} · {s['email']}": s["id"] for s in studs}
    return opts[st.selectbox(label, list(opts), key=key)]


def match_score(offer_skills, my_skills):
    """Part des compétences demandées que l'étudiant possède (0 à 100)."""
    req = {s.lower() for s in offer_skills}
    if not req:
        return None
    return round(100 * len(req & {s.lower() for s in my_skills}) / len(req))


def report_csv(rep, name):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["Bulletin", name])
    w.writerow(["Code", "Matière", "Semestre", "Coefficient", "Nombre de notes", "Moyenne", "Validée"])
    for l in rep["subjects"]:
        w.writerow([l["subject_code"], l["subject_name"], l["semester"], l["coefficient"],
                    l["grades_count"], l["average"], "oui" if l.get("validated") else "non"])
    w.writerow([])
    w.writerow(["Moyenne générale", rep["overall_average"]])
    w.writerow(["Mention", rep["mention"]])
    if rep.get("rank"):
        w.writerow(["Rang", f"{rep['rank']} / {rep['class_size']}"])
    return buf.getvalue().encode("utf-8-sig")


def show_report(rep, name):
    rank = f"{rep['rank']} / {rep['class_size']}" if rep.get("rank") else None
    kpis([("Moyenne générale", rep["overall_average"], "pondérée par les coefficients"),
          ("Mention", rep["mention"], "selon la moyenne"),
          ("Rang", rank, "dans la promotion"),
          ("Matières validées", f"{rep.get('validated_subjects', 0)} / {len(rep['subjects'])}", "moyenne ≥ 10")])
    if not rep["subjects"]:
        empty("Aucune note pour le moment.")
        return
    c1, c2 = st.columns([1.2, 1], gap="large")
    with c1:
        table(rep["subjects"], [("subject_code", "Code"), ("subject_name", "Matière"), ("coefficient", "Coef."),
                                ("grades_count", "Notes"), ("average", "Moyenne"), ("validated", "Statut")])
        st.download_button("Télécharger le bulletin (CSV)", report_csv(rep, name), icon=":material/download:",
                           file_name=f"bulletin_{name.replace(' ', '_')}.csv", mime="text/csv")
    with c2:
        with card("chart-report"):
            md('<div class="ctitle">Moyenne par matière</div>'
               '<div class="cdesc">La ligne rouge marque le seuil de validation (10/20).</div>')
            df = pd.DataFrame(rep["subjects"])[["subject_code", "average"]]
            bar_chart(df, "subject_code", "average", "", "", rule=10, height=240)


# ------------------------------------------------------------------ connexion et inscription
def auth_screen():
    left, right = st.columns([1.05, 1], gap="large")
    with left:
        feats = [("briefcase", "Stages et PFE", "Offres recommandées, candidatures, suivi"),
                 ("bar", "Notes et bulletins", "Moyennes pondérées, rang et statistiques"),
                 ("heart", "Bien-être", "Check-ins, tendances et carnet confidentiel"),
                 ("lock", "Accès par rôle", "Chacun ne voit que ce que son rôle autorise")]
        md('<div class="brand"><div class="lg"><div class="logo">' + ico("cap", 18) + '</div>IDL-DOS Campus</div>'
           "<h1 style='margin-top:44px'>La vie étudiante, réunie sur une seule plateforme.</h1>"
           "<p>Stages, notes et bien-être des étudiants ingénieurs, servis par 7 microservices.</p>"
           + "".join(f'<div class="feat"><div class="fi">{ico(i, 18)}</div><div><b>{t}</b><span>{d}</span></div></div>'
                     for i, t, d in feats)
           + '<div class="foot"><span>ISI · Module Développement Orienté Service</span><span>3 IDL</span></div></div>')
    with right:
        md('<div class="authhead"><h2>Bon retour</h2><p>Connectez-vous ou créez votre compte.</p></div>')
        t1, t2 = st.tabs(["Connexion", "Créer un compte"])
        with t1:
            with st.form("login"):
                email = st.text_input("Adresse e-mail", placeholder="prenom.nom@isi.tn")
                pw = st.text_input("Mot de passe", type="password")
                if st.form_submit_button("Se connecter", type="primary", use_container_width=True,
                                         icon=":material/login:"):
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
                pw = c1.text_input("Mot de passe (8 caractères min.)", type="password", key="reg_pw")
                pw2 = c2.text_input("Confirmer le mot de passe", type="password")
                if st.form_submit_button("Créer mon compte", type="primary", use_container_width=True,
                                         icon=":material/person_add:"):
                    if not (name.strip() and email.strip() and pw):
                        alert("warn", "Tous les champs sont obligatoires.")
                    elif not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email.strip()):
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
        with st.expander("Comptes de démonstration", expanded=True, icon=":material/bolt:"):
            st.caption("Connexion en un clic, pour présenter chaque rôle.")
            cols = st.columns(3)
            for i, (label, em, p, icon) in enumerate(DEMO_ACCOUNTS):
                if cols[i % 3].button(label, key="demo" + em, use_container_width=True, icon=icon):
                    login(em, p)
            if st.button("Créer les comptes de démonstration", key="mkdemo", icon=":material/group_add:"):
                for em, nm, rl in DEMO_SIGNUP:
                    api("POST", "/auth/register", {"email": em, "password": "Passw0rd!", "full_name": nm, "role": rl})
                alert("ok", "Comptes prêts (ou déjà existants). Pour un jeu de données complet : "
                            "python scripts/seed_demo.py")
        with st.expander("Paramètres", icon=":material/settings:"):
            # clé de widget distincte : sinon Streamlit efface « base » quand le widget
            # n'est plus affiché (après connexion) et la console perd l'adresse de la gateway
            st.text_input("Adresse de la passerelle (API Gateway)", value=st.session_state.base,
                          key="base_input", on_change=lambda: st.session_state.update(
                              base=st.session_state.base_input.strip() or "http://localhost:8000"))


# ------------------------------------------------------------------ tableau de bord
def internship_progress(apps, ass, fus):
    """Étape du parcours de stage."""
    steps = ["Candidature", "Acceptation", "Encadrant", "Journal", "Retour reçu", "Terminé"]
    cur = 0
    if apps:
        cur = 1
    if ass:
        cur = 2
        a = ass[0]
        if a.get("supervisor_id"):
            cur = 3
        if fus and a.get("supervisor_id"):
            cur = 4
        if any(f.get("feedback") for f in fus or []):
            cur = 5
        if a.get("status") == "completed":
            cur = 6
    return steps, cur


def dashboard():
    s = st.session_state
    role = s.role
    label, desc, _, icon = ROLES[role]
    first = (s.name or "").split(" ")[0]
    page_header(f"Bonjour, {esc(first)}", f"Espace {label.lower()} : {desc}.")

    if role == "student":
        offers, apps = safe("GET", "/offers"), safe("GET", "/applications/me")
        rep, summ = safe("GET", "/grades/report/me"), safe("GET", "/wellbeing/summary/me")
        ass = safe("GET", "/assignments/me") or []
        fus = safe("GET", "/followups", params={"assignment_id": ass[0]["id"]}) if ass else []
        kpis([("Offres ouvertes", len(offers) if offers is not None else None, "disponibles maintenant"),
              ("Mes candidatures", len(apps) if apps is not None else None,
               f"{sum(a['status'] == 'pending' for a in apps or [])} en attente"),
              ("Moyenne générale", rep.get("overall_average") if rep else None,
               (rep.get("mention") or "aucune note") if rep else ""),
              ("Série de check-ins", summ.get("streak_days", 0) if summ and summ.get("count") else None,
               "jours consécutifs")])
        if summ and summ.get("attention"):
            alert("warn", summ["message"])
        st.subheader("Mon parcours de stage")
        steps, cur = internship_progress(apps, ass, fus)
        stepper(steps, cur)
    elif role == "company":
        apps, mine = safe("GET", "/applications") or [], safe("GET", "/offers/mine") or []
        kpis([("Offres publiées", len(mine), f"{sum(o['status'] == 'open' for o in mine)} ouvertes"),
              ("Candidatures reçues", len(apps), "sur vos offres"),
              ("En attente", sum(a["status"] == "pending" for a in apps), "à examiner"),
              ("Stagiaires", sum(a["status"] == "accepted" for a in apps), "retenus")])
    elif role == "supervisor":
        ass = safe("GET", "/assignments") or []
        waiting = 0
        for a in ass:
            fu = safe("GET", "/followups", params={"assignment_id": a["id"]}) or []
            waiting += sum(not f.get("feedback") for f in fu)
        kpis([("Stagiaires suivis", len(ass), "qui vous sont assignés"),
              ("Entrées sans retour", waiting, "attendent votre feedback"),
              ("Stages terminés", sum(a["status"] == "completed" for a in ass), "")])
    elif role == "teacher":
        subs, grades = safe("GET", "/grades/subjects"), safe("GET", "/grades", params={"mine": "true"})
        avg = round(sum(g["value"] for g in grades) / len(grades), 2) if grades else None
        kpis([("Matières", len(subs) if subs is not None else None, "enregistrées"),
              ("Mes notes saisies", len(grades) if grades is not None else None, "les plus récentes"),
              ("Moyenne de mes notes", avg, "sur 20"),
              ("Étudiants", len(students_list()), "inscrits")])
    elif role == "health_staff":
        stats = safe("GET", "/wellbeing/stats")
        kpis([("Check-ins", stats.get("checkins") if stats else None, "sur 30 jours"),
              ("Étudiants concernés", stats.get("students") if stats else None, "données anonymisées"),
              ("Humeur moyenne", stats.get("avg_mood") if stats else None, "sur 5"),
              ("À surveiller", stats.get("students_attention") if stats else None, "étudiants (anonymes)")])
    elif role == "admin":
        users, ass = safe("GET", "/auth/users"), safe("GET", "/assignments")
        health = safe("GET", "/health")
        kpis([("Utilisateurs", len(users) if users is not None else None, "comptes créés"),
              ("Affectations", len(ass) if ass is not None else None, "en cours"),
              ("Sans encadrant", sum(not a.get("supervisor_id") for a in ass) if ass else 0, "à assigner"),
              ("Services", f"{health['services_up']}/{health['services_total']}" if health else None, "opérationnels")])

    c1, c2 = st.columns([1.5, 1], gap="large")
    with c1:
        md(f'<div class="panel"><div class="ptitle">{ico(icon, 18)} Votre carte d’accès</div>'
           f'<div class="sub">{pill(label, "accent")} &nbsp;{esc(s.email)}</div>'
           '<ul class="perms">' + "".join(f'<li><span class="ck">{ico("check", 12)}</span>{esc(p)}</li>'
                                          for p in PERMS[role]) + "</ul></div>")
    with c2:
        with card("quick"):
            md('<div class="ctitle">Accès rapide</div><div class="cdesc">Les sections de votre espace.</div>')
            for lbl, _ in PAGES[role][1:]:
                if st.button(lbl, key="go" + lbl, use_container_width=True, icon=NAV_ICONS.get(lbl)):
                    goto(lbl)


# ------------------------------------------------------------------ étudiant
@st.dialog("Postuler à cette offre")
def apply_dialog(offer):
    md(f'{pill(TYPE_LABEL.get(offer["type"], offer["type"]), TYPE_PILL.get(offer["type"], "info"))}'
       f'<div class="ctitle">{esc(offer["title"])}</div>'
       f'<div class="meta"><span>{ico("building", 14)}{esc(offer["company"])}</span>'
       f'<span>{ico("map-pin", 14)}{esc(offer["location"])}</span></div>')
    motivation = st.text_area("Lettre de motivation", height=180, max_chars=2000,
                              placeholder="Expliquez en quelques lignes pourquoi cette offre vous correspond…")
    if st.button("Envoyer ma candidature", type="primary", use_container_width=True, icon=":material/send:"):
        if len(motivation.strip()) < 20:
            alert("warn", "Écrivez au moins quelques phrases (20 caractères minimum).")
        else:
            act(api("POST", "/applications", {"offer_id": offer["id"], "motivation": motivation}),
                "Candidature envoyée. Retrouvez-la dans « Mes candidatures ».")


def offer_meta(o):
    dl = f'<span>{ico("clock", 14)}clôture le {fmt_date(o["deadline"], False)}</span>' if o.get("deadline") else ""
    return (f'<div class="meta"><span>{ico("building", 14)}{esc(o["company"])}</span>'
            f'<span>{ico("map-pin", 14)}{esc(o["location"])}</span>'
            f'<span>{ico("monitor", 14)}{esc(MODE_LABEL.get(o.get("work_mode"), ""))}</span>'
            f'<span>{ico("calendar", 14)}{o["duration_weeks"]} semaines</span>{dl}</div>')


def student_offers():
    page_header("Offres de stage et de PFE", "Les offres sont classées selon vos compétences.")
    profile = safe("GET", "/auth/profile") or {}
    my_skills = profile.get("skills") or []
    if not my_skills:
        alert("info", "Ajoutez vos compétences dans « Mon profil » pour voir votre taux de correspondance.")
    with st.form("f_offers"):
        c1, c2, c3, c4, c5 = st.columns([1.1, 1, 1, 1.2, .7], vertical_alignment="bottom")
        typ = c1.selectbox("Type", [""] + list(TYPE_LABEL), format_func=lambda t: TYPE_LABEL.get(t, "Tous les types"))
        mode = c2.selectbox("Mode", [""] + list(MODE_LABEL), format_func=lambda m: MODE_LABEL.get(m, "Tous les modes"))
        skill = c3.text_input("Compétence", placeholder="Python")
        q = c4.text_input("Mot-clé", placeholder="micro, data, mobile…")
        c5.form_submit_button("Filtrer", icon=":material/filter_list:", use_container_width=True)
    res = api("GET", "/offers", params={k: v for k, v in {"type": typ, "work_mode": mode,
                                                          "skill": skill, "q": q}.items() if v})
    if not done(res):
        return
    applied = {a["offer_id"] for a in safe("GET", "/applications/me") or []}
    offers = res[1]
    for o in offers:
        o["_match"] = match_score(o.get("skills", []), my_skills)
    if my_skills:
        offers.sort(key=lambda o: -(o["_match"] or 0))
    st.caption(f"{len(offers)} offre(s) ouverte(s)")
    if not offers:
        empty("Aucune offre ouverte ne correspond. Modifiez vos filtres ou revenez plus tard.")
    mine_lower = {s.lower() for s in my_skills}
    grid = st.columns(2, gap="medium")
    for i, o in enumerate(offers):
        with grid[i % 2]:
            with card("offer-" + o["id"]):
                tags = "".join(f'<span class="tag {"hit" if t.lower() in mine_lower else ""}">{esc(t)}</span>'
                               for t in o.get("skills", []))
                m = o["_match"]
                match = (f'<div class="match"><div class="bar"><i style="width:{m}%"></i></div>'
                         f'<span><b>{m} %</b> de correspondance</span></div>') if m is not None and my_skills else "<div></div>"
                md(f'{pill(TYPE_LABEL.get(o["type"], o["type"]), TYPE_PILL.get(o["type"], "info"))}'
                   f'<div class="ctitle">{esc(o["title"])}</div>'
                   f'<div class="cdesc">{esc(o.get("description", ""))}</div>{tags}{offer_meta(o)}'
                   f'<div class="cfoot">{match}</div>')
                if o["id"] in applied:
                    st.button("Déjà postulé", key="ap" + o["id"], disabled=True, use_container_width=True,
                              icon=":material/check:")
                elif st.button("Postuler", key="ap" + o["id"], type="primary", use_container_width=True,
                               icon=":material/send:"):
                    apply_dialog(o)


def application_card(a, company_view=False):
    who = a["student_name"] if company_view else (a.get("offer_company") or "")
    md(f'{status_badge(a["status"])}'
       f'<div class="ctitle">{esc(a["offer_title"])}</div>'
       + (f'<div class="quote">{esc(a["motivation"])}</div>' if a.get("motivation") else "")
       + (f'<div class="cdesc">{ico("message", 13)} {esc(a["decision_message"])}</div>' if a.get("decision_message") else "")
       + f'<div class="cfoot"><div style="display:flex;align-items:center;gap:8px;font-size:.8rem;color:var(--ink2);font-weight:600">'
         f'{avatar(who, PALETTE[len(who) % len(PALETTE)])}{esc(who)}</div>'
         f'<div class="meta" style="margin:0"><span>{ico("calendar", 13)}{esc(fmt_date(a["created_at"], False))}</span></div></div>')


def student_applications():
    page_header("Mes candidatures", "Suivez l'état de chaque candidature, retirez celles en attente.")
    res = api("GET", "/applications/me")
    if not done(res):
        return
    apps = res[1]
    groups = [("En attente", "#F59E0B", [a for a in apps if a["status"] == "pending"]),
              ("Acceptées", "#10B981", [a for a in apps if a["status"] == "accepted"]),
              ("Refusées", "#EF4444", [a for a in apps if a["status"] == "rejected"])]
    for box, (_, _, items) in zip(kanban(groups), groups):
        with box:
            for a in items:
                with card("app-" + a["id"]):
                    application_card(a)
                    if a["status"] == "pending" and st.button("Retirer", key="wd" + a["id"],
                                                              icon=":material/undo:", use_container_width=True):
                        act(api("DELETE", f"/applications/{a['id']}"), "Candidature retirée.")


def student_internship():
    page_header("Mon stage", "Votre affectation, votre journal et le retour de votre encadrant.")
    res = api("GET", "/assignments/me")
    if not done(res):
        return
    if not res[1]:
        stepper(*internship_progress(safe("GET", "/applications/me"), [], []))
        empty("Pas encore d'affectation. Elle apparaît dès qu'une entreprise accepte votre candidature.")
        return
    labels = {f"{r['offer_title']} ({r['id'][-6:]})": r for r in res[1]}
    cur = labels[st.selectbox("Affectation", list(labels))]
    fu = api("GET", "/followups", params={"assignment_id": cur["id"]})
    entries = fu[1] if fu[0] == 200 else []
    stepper(*internship_progress([1], [cur], entries))
    sup = cur.get("supervisor_name")
    md(f'<p>{status_badge(cur["status"])} &nbsp; ' +
       (pill(f"Encadrant : {sup}" if sup else "Encadrant assigné", "ok", "user") if cur.get("supervisor_id")
        else pill("En attente d'un encadrant", "warn", "clock")) + "</p>")
    graded = [f["feedback"]["grade"] for f in entries if f.get("feedback") and f["feedback"].get("grade") is not None]
    kpis([("Entrées", len(entries), "dans le journal"),
          ("Retours reçus", sum(bool(f.get("feedback")) for f in entries), "de l'encadrant"),
          ("Note moyenne", round(sum(graded) / len(graded), 2) if graded else None, "sur 20")])
    st.subheader("Journal de stage")
    if done(fu):
        if not entries:
            empty("Votre journal est vide. Ajoutez votre première entrée ci-dessous.")
        for f in entries:
            fb = f.get("feedback")
            with st.expander(f"{f['title']} · {KIND_LABEL.get(f['kind'], f['kind'])} · {fmt_date(f['created_at'], False)}",
                             icon=KIND_ICON.get(f["kind"])):
                st.write(f["content"])
                if fb:
                    md(f'<div class="feedback">{ico("message", 16)}<div><b>{esc(fb["by_name"])}</b> : {esc(fb["comment"])}'
                       + (f' (note : {esc(fb.get("grade"))}/20)' if fb.get("grade") is not None else "") + "</div></div>")
                else:
                    st.caption("Pas encore de retour de l'encadrant.")
                    if st.button("Supprimer cette entrée", key="del" + f["id"], icon=":material/delete:"):
                        act(api("DELETE", f"/followups/{f['id']}"), "Entrée supprimée.")
    with st.form("f_fu", clear_on_submit=True):
        st.markdown("**Nouvelle entrée**")
        c1, c2 = st.columns([1, 2])
        kind = c1.selectbox("Nature", list(KIND_LABEL), format_func=KIND_LABEL.get)
        title = c2.text_input("Titre", f"Semaine {len(entries) + 1}")
        content = st.text_area("Contenu", placeholder="Ce que j'ai fait, ce que j'ai appris, mes blocages…")
        if st.form_submit_button("Ajouter au journal", type="primary", icon=":material/add:"):
            act(api("POST", "/followups", {"assignment_id": cur["id"], "kind": kind, "title": title,
                                           "content": content}), "Entrée ajoutée au journal.")


def student_grades():
    page_header("Notes et bulletin", "Vos moyennes par matière, votre moyenne pondérée et votre rang.")
    res = api("GET", "/grades/report/me")
    if done(res):
        show_report(res[1], st.session_state.name)
    g = api("GET", "/grades/me")
    with st.expander("Détail de mes notes", icon=":material/list:"):
        if done(g):
            table(g[1], [("subject_code", "Matière"), ("kind", "Nature"), ("value", "Note"),
                         ("comment", "Commentaire"), ("teacher_name", "Enseignant"), ("created_at", "Date")])


def student_wellbeing():
    page_header("Bien-être et carnet de santé", "Vos données restent privées : vous voyez même qui les consulte.")
    alert("info", "Données fictives à but pédagogique. Cette plateforme ne pose aucun diagnostic et ne prescrit rien.")
    t1, t2, t3, t4 = st.tabs(["Check-in du jour", "Mes tendances", "Mon carnet", "Accès à mon carnet"])
    with t1:
        with st.form("f_ck"):
            c1, c2 = st.columns(2)
            mood = c1.select_slider("Humeur", [1, 2, 3, 4, 5], 3, format_func=lambda v: f"{v} · {MOOD[v - 1]}")
            stress = c2.select_slider("Stress", [1, 2, 3, 4, 5], 3, format_func=lambda v: f"{v} · {STRESS[v - 1]}")
            c3, c4 = st.columns(2)
            sleep = c3.number_input("Heures de sommeil", 0.0, 24.0, 7.0, 0.5)
            days_ago = c4.selectbox("Pour quel jour ?", list(range(8)),
                                    format_func=lambda d: "Aujourd'hui" if d == 0 else "Hier" if d == 1 else f"Il y a {d} jours")
            note = st.text_input("Une remarque ? (facultatif)")
            if st.form_submit_button("Enregistrer mon check-in", type="primary", icon=":material/check:"):
                act(api("POST", "/wellbeing/checkins", {"mood": mood, "stress": stress, "sleep_hours": sleep,
                                                        "note": note, "days_ago": days_ago}), "Check-in enregistré.")
    with t2:
        res = api("GET", "/wellbeing/summary/me")
        if done(res):
            s = res[1]
            if s["count"]:
                kpis([("Check-ins", s["count"], "sur 30 jours"), ("Série", s.get("streak_days", 0), "jours consécutifs"),
                      ("Humeur moyenne", s["avg_mood"], "sur 5"), ("Stress moyen", s["avg_stress"], "sur 5"),
                      ("Sommeil moyen", s["avg_sleep_hours"], "heures")])
                alert("warn" if s["attention"] else "ok", s["message"])
                if s.get("trend"):
                    with card("trend"):
                        md('<div class="ctitle">Humeur et stress, jour par jour</div>')
                        df = pd.DataFrame(s["trend"])
                        df["day"] = pd.to_datetime(df["day"])
                        line_chart(df, "day", {"mood": "Humeur", "stress": "Stress"})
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
                if st.form_submit_button("Enregistrer mon carnet", type="primary", icon=":material/save:"):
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


def my_profile():
    page_header("Mon profil", "Vos compétences servent à classer les offres de stage.")
    p = safe("GET", "/auth/profile")
    if not p:
        return
    with st.form("f_prof"):
        name = st.text_input("Nom complet", p["full_name"])
        skills = st.text_input("Compétences (séparées par des virgules)", ", ".join(p.get("skills") or []),
                               placeholder="Python, Docker, SQL")
        bio = st.text_area("Présentation", p.get("bio") or "", max_chars=500)
        if st.form_submit_button("Enregistrer", type="primary", icon=":material/save:"):
            code, data = api("PUT", "/auth/profile", {"full_name": name, "bio": bio,
                                                      "skills": [x.strip() for x in skills.split(",") if x.strip()]})
            if done((code, data)):
                st.session_state.name = data["full_name"]
                st.session_state.flash = ("ok", "Profil mis à jour. Le nom affiché change à la prochaine connexion.")
                st.rerun()
    if p.get("skills"):
        md("".join(f'<span class="tag hit">{esc(s)}</span>' for s in p["skills"]))


# ------------------------------------------------------------------ entreprise
def company_offers():
    page_header("Mes offres", "Vos offres classées par statut.")
    res = api("GET", "/offers/mine")
    if not done(res):
        return
    apps = safe("GET", "/applications") or []
    by_offer = {}
    for a in apps:
        by_offer.setdefault(a["offer_id"], []).append(a)
    offers = res[1]
    groups = [("Ouvertes", "#5B4FE9", [o for o in offers if o["status"] == "open"]),
              ("Fermées", "#9CA3AF", [o for o in offers if o["status"] == "closed"]),
              ("Pourvues", "#10B981", [o for o in offers if o["status"] == "filled"])]
    for box, (_, _, items) in zip(kanban(groups), groups):
        with box:
            for o in items:
                cand = by_offer.get(o["id"], [])
                with card("mo-" + o["id"]):
                    md(f'{pill(TYPE_LABEL.get(o["type"]), TYPE_PILL.get(o["type"], "info"))} '
                       + (pill("Date limite dépassée", "warn", "clock") if o.get("expired") else "")
                       + f'<div class="ctitle">{esc(o["title"])}</div>'
                         f'<div class="cdesc">{esc(o.get("description", ""))[:110]}</div>'
                         f'<div class="cfoot">{avatars([a["student_name"] for a in cand[:4]]) if cand else "<div></div>"}'
                         f'<div class="meta" style="margin:0"><span>{ico("send", 13)}{len(cand)} candidature(s)</span>'
                         f'<span>{ico("clock", 13)}{sum(a["status"] == "pending" for a in cand)}</span></div></div>')
                    if o["status"] != "filled":
                        b1, b2 = st.columns(2)
                        if o["status"] == "open":
                            if b1.button("Fermer", key="cl" + o["id"], use_container_width=True, icon=":material/lock:"):
                                act(api("PATCH", f"/offers/{o['id']}/status", {"status": "closed"}), "Offre fermée.")
                        elif b1.button("Rouvrir", key="ro" + o["id"], use_container_width=True, icon=":material/lock_open:"):
                            act(api("PATCH", f"/offers/{o['id']}/status", {"status": "open"}), "Offre rouverte.")
                        with b2.popover("Supprimer", use_container_width=True, icon=":material/delete:"):
                            st.write("Supprimer définitivement cette offre ?")
                            if st.button("Oui, supprimer", key="rm" + o["id"], type="primary"):
                                act(api("DELETE", f"/offers/{o['id']}"), "Offre supprimée.")


def company_publish():
    page_header("Publier une offre", "Décrivez le stage ou le PFE que vous proposez.")
    with st.form("f_offer"):
        c1, c2 = st.columns([2, 1])
        title = c1.text_input("Titre de l'offre", "PFE Développement microservices")
        typ = c2.selectbox("Type", list(TYPE_LABEL), format_func=lambda t: TYPE_LABEL[t])
        desc = st.text_area("Description", "Conception d'une plateforme de gestion")
        c3, c4, c5, c6 = st.columns(4)
        comp = c3.text_input("Entreprise", "ACME")
        loc = c4.text_input("Lieu", "Tunis")
        mode = c5.selectbox("Mode", list(MODE_LABEL), format_func=MODE_LABEL.get)
        weeks = c6.number_input("Durée (semaines)", 1, 52, 24)
        skills = st.text_input("Compétences recherchées (séparées par des virgules)", "Python, Docker")
        c7, c8 = st.columns([1, 2], vertical_alignment="bottom")
        has_dl = c7.checkbox("Date limite de candidature")
        dl = c8.date_input("Date limite", date.today() + timedelta(days=30), min_value=date.today(), format="DD/MM/YYYY")
        if st.form_submit_button("Publier l'offre", type="primary", icon=":material/publish:"):
            body = {"title": title, "description": desc, "type": typ, "company": comp, "location": loc,
                    "work_mode": mode, "duration_weeks": int(weeks),
                    "skills": [x.strip() for x in skills.split(",") if x.strip()]}
            if has_dl:
                body["deadline"] = datetime.combine(dl, dtime(23, 59)).isoformat()
            act(api("POST", "/offers", body), "Offre publiée : les étudiants peuvent maintenant postuler.")


def company_applications():
    page_header("Candidatures reçues",
                "Accepter crée l'affectation, marque l'offre comme pourvue et clôture les autres candidatures.")
    res = api("GET", "/applications")
    if not done(res):
        return
    apps = res[1]
    groups = [("À examiner", "#F59E0B", [a for a in apps if a["status"] == "pending"]),
              ("Acceptées", "#10B981", [a for a in apps if a["status"] == "accepted"]),
              ("Refusées", "#EF4444", [a for a in apps if a["status"] == "rejected"])]
    for box, (_, _, items) in zip(kanban(groups), groups):
        with box:
            for a in items:
                with card("ca-" + a["id"]):
                    application_card(a, company_view=True)
                    if a["status"] == "pending":
                        msg = st.text_input("Message au candidat", key="msg" + a["id"],
                                            placeholder="Facultatif", label_visibility="collapsed")
                        b1, b2 = st.columns(2)
                        if b1.button("Accepter", key="y" + a["id"], type="primary", use_container_width=True,
                                     icon=":material/check:"):
                            act(api("PATCH", f"/applications/{a['id']}/decision", {"decision": "accepted", "message": msg}),
                                "Candidature acceptée : l'affectation est créée et l'offre est pourvue.")
                        if b2.button("Refuser", key="n" + a["id"], use_container_width=True, icon=":material/close:"):
                            act(api("PATCH", f"/applications/{a['id']}/decision", {"decision": "rejected", "message": msg}),
                                "Candidature refusée.")


def company_interns():
    page_header("Mes stagiaires", "Les étudiants affectés à vos offres.")
    res = api("GET", "/assignments")
    if not done(res):
        return
    if not res[1]:
        empty("Aucun stagiaire pour le moment.")
    grid = st.columns(2, gap="medium")
    for i, a in enumerate(res[1]):
        with grid[i % 2]:
            with card("in-" + a["id"]):
                md(f'{status_badge(a["status"])}<div class="ctitle">{esc(a["offer_title"])}</div>'
                   f'<div class="cfoot"><div style="display:flex;gap:8px;align-items:center;font-weight:600;font-size:.85rem">'
                   f'{avatar(a["student_name"])}{esc(a["student_name"])}</div>'
                   f'<div class="meta" style="margin:0"><span>{ico("user", 13)}'
                   f'{esc(a.get("supervisor_name") or "Encadrant à assigner")}</span></div></div>')
                if a["status"] == "confirmed" and st.button("Marquer terminé", key="end" + a["id"],
                                                            use_container_width=True, icon=":material/task_alt:"):
                    act(api("PATCH", f"/assignments/{a['id']}/status", {"status": "completed"}), "Stage marqué comme terminé.")


# ------------------------------------------------------------------ encadrant
def supervisor_followups():
    page_header("Suivi des stagiaires", "Lisez le journal de chaque stagiaire et donnez votre retour.")
    res = api("GET", "/assignments")
    if not done(res):
        return
    if not res[1]:
        empty("Aucun stagiaire ne vous est assigné pour le moment. L'administrateur effectue l'assignation.")
        return
    labels = {f"{r['student_name']} · {r['offer_title']}": r for r in res[1]}
    cur = labels[st.selectbox("Stagiaire", list(labels))]
    aid = cur["id"]
    fu = api("GET", "/followups", params={"assignment_id": aid})
    if not done(fu):
        return
    entries = fu[1]
    kpis([("Entrées", len(entries), "dans le journal"),
          ("Sans retour", sum(not f.get("feedback") for f in entries), "à commenter"),
          ("Statut", STATUS.get(cur["status"], (cur["status"],))[0], "")])
    if not entries:
        empty("Le stagiaire n'a pas encore écrit dans son journal.")
    for f in entries:
        with st.expander(f"{f['title']} · {KIND_LABEL.get(f['kind'], f['kind'])} · {fmt_date(f['created_at'], False)}"
                         + ("" if f.get("feedback") else "  (sans retour)"),
                         expanded=not f.get("feedback"),
                         icon=":material/task_alt:" if f.get("feedback") else ":material/pending:"):
            st.write(f["content"])
            if f.get("feedback"):
                fb = f["feedback"]
                md(f'<div class="feedback">{ico("message", 16)}<div>Votre retour : {esc(fb["comment"])} '
                   f'(note : {esc(fb.get("grade"))})</div></div>')
            with st.form("fb" + f["id"]):
                c1, c2 = st.columns([3, 1])
                comment = c1.text_input("Commentaire", (f.get("feedback") or {}).get("comment", "Bon travail, continuez ainsi"))
                grade = c2.number_input("Note /20", 0.0, 20.0, float((f.get("feedback") or {}).get("grade") or 15.0), 0.5)
                if st.form_submit_button("Envoyer le retour", type="primary", icon=":material/send:"):
                    act(api("PATCH", f"/followups/{f['id']}/feedback", {"comment": comment, "grade": grade}),
                        "Retour envoyé au stagiaire.")
    if cur["status"] == "confirmed" and st.button("Marquer le stage comme terminé", icon=":material/task_alt:"):
        act(api("PATCH", f"/assignments/{aid}/status", {"status": "completed"}), "Stage marqué comme terminé.")


# ------------------------------------------------------------------ enseignant
def subject_picker(key="subj"):
    res = api("GET", "/grades/subjects")
    if not done(res):
        return None
    if not res[1]:
        empty("Aucune matière. Créez-en une dans l'onglet « Matières ».")
        return None
    labels = {f"{s['code']} : {s['name']}": s["id"] for s in res[1]}
    return labels[st.selectbox("Matière", list(labels), key=key)]


def teacher_subjects():
    page_header("Matières", "Chaque matière a un code, un coefficient et un semestre.")
    res = api("GET", "/grades/subjects")
    if done(res):
        table(res[1], [("code", "Code"), ("name", "Matière"), ("coefficient", "Coef."), ("semester", "Semestre")])
    with st.form("f_sub", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns([1, 2, 1, 1])
        code, name = c1.text_input("Code"), c2.text_input("Nom de la matière")
        coef = c3.number_input("Coefficient", 0.5, 10.0, 2.0, 0.5)
        sem = c4.selectbox("Semestre", ["S1", "S2", "S3", "S4", "S5", "S6"], index=4)
        if st.form_submit_button("Créer la matière", type="primary", icon=":material/add:"):
            act(api("POST", "/grades/subjects", {"code": code, "name": name, "coefficient": coef, "semester": sem}),
                "Matière créée.")


def teacher_add_grade():
    page_header("Saisir une note", "L'étudiant est vérifié auprès du service d'authentification avant l'enregistrement.")
    sid = subject_picker()
    if not sid:
        return
    student = student_picker("gr_student")
    if not student:
        return
    with st.form("f_gr", clear_on_submit=True):
        c1, c2 = st.columns(2)
        kind = c1.selectbox("Nature", ["ds", "tp", "examen", "projet", "stage", "pfe"])
        value = c2.number_input("Note /20", 0.0, 20.0, 14.0, 0.5)
        comment = st.text_input("Commentaire")
        if st.form_submit_button("Enregistrer la note", type="primary", icon=":material/save:"):
            act(api("POST", "/grades", {"student_id": student, "subject_id": sid, "kind": kind,
                                        "value": value, "comment": comment}), "Note enregistrée.")


def teacher_my_grades():
    page_header("Mes notes saisies", "Modifiez ou supprimez les notes que vous avez saisies.")
    res = api("GET", "/grades", params={"mine": "true"})
    if not done(res):
        return
    rows = res[1]
    table(rows[:50], [("student_name", "Étudiant"), ("subject_code", "Matière"), ("kind", "Nature"),
                      ("value", "Note"), ("comment", "Commentaire"), ("created_at", "Saisie le")])
    if not rows:
        return
    st.subheader("Corriger une note")
    opts = {f"{g['student_name']} · {g['subject_code']} · {g['kind']} · {g['value']}/20 ({g['id'][-5:]})": g for g in rows}
    g = opts[st.selectbox("Note", list(opts))]
    with st.form("f_edit"):
        c1, c2 = st.columns([1, 3])
        value = c1.number_input("Nouvelle note", 0.0, 20.0, float(g["value"]), 0.5)
        comment = c2.text_input("Commentaire", g.get("comment", ""))
        b1, b2 = st.columns(2)
        if b1.form_submit_button("Mettre à jour", type="primary", use_container_width=True, icon=":material/save:"):
            act(api("PUT", f"/grades/{g['id']}", {"value": value, "comment": comment}), "Note mise à jour.")
        if b2.form_submit_button("Supprimer la note", use_container_width=True, icon=":material/delete:"):
            act(api("DELETE", f"/grades/{g['id']}"), "Note supprimée.")


def teacher_report():
    page_header("Bulletin d'un étudiant", "Moyenne par matière, moyenne générale pondérée et rang.")
    studs = students_list()
    sid = student_picker("rep_student")
    if sid:
        res = api("GET", f"/grades/report/{sid}")
        if done(res):
            name = next((s["full_name"] for s in studs if s["id"] == sid), "etudiant")
            show_report(res[1], name)


def teacher_stats():
    page_header("Statistiques par matière", "Moyenne, médiane, taux de réussite et distribution des notes.")
    sid = subject_picker()
    if sid:
        res = api("GET", f"/grades/subjects/{sid}/stats")
        if done(res):
            s = res[1]
            if not s.get("count"):
                empty("Aucune note dans cette matière.")
                return
            kpis([("Notes", s["count"], ""), ("Moyenne", s["average"], "sur 20"), ("Médiane", s["median"], "sur 20"),
                  ("Réussite", f"{s['pass_rate']} %", "notes ≥ 10"), ("Min / Max", f"{s['min']} / {s['max']}", "")])
            with card("dist"):
                md('<div class="ctitle">Distribution des notes</div><div class="cdesc">Nombre de notes par tranche.</div>')
                bar_chart(pd.DataFrame(s["distribution"]), "range", "count", "", "")


# ------------------------------------------------------------------ personnel de santé
def staff_record():
    page_header("Carnets de santé", "Chaque ouverture de carnet est enregistrée et visible par l'étudiant.")
    alert("info", "Données fictives à but pédagogique. Aucun diagnostic, aucune prescription.")
    c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
    with c1:
        sid = student_picker("staff_student")
    if c2.button("Ouvrir le carnet", type="primary", use_container_width=True, disabled=not sid,
                 icon=":material/folder_open:"):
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
        if st.form_submit_button("Ajouter la consultation", type="primary", icon=":material/add:"):
            act(api("POST", f"/wellbeing/records/{sid}/consultations",
                    {"reason": reason, "note": note, "follow_up": follow}), "Consultation ajoutée au carnet.")


def wellbeing_stats():
    page_header("Statistiques de bien-être", "Moyennes sur 30 jours, sans aucun identifiant d'étudiant.")
    res = api("GET", "/wellbeing/stats")
    if done(res):
        s = res[1]
        if not s.get("checkins"):
            empty("Aucun check-in sur les 30 derniers jours.")
            return
        kpis([("Check-ins", s["checkins"], "30 jours"), ("Étudiants", s["students"], "ayant répondu"),
              ("Humeur moyenne", s["avg_mood"], "sur 5"), ("Stress moyen", s["avg_stress"], "sur 5"),
              ("À surveiller", s.get("students_attention"), "étudiants, sans identité")])
        c1, c2 = st.columns(2, gap="medium")
        with c1:
            with card("moods"):
                md('<div class="ctitle">Répartition des humeurs</div><div class="cdesc">Nombre de check-ins par niveau.</div>')
                df = pd.DataFrame(s["mood_distribution"])
                df["mood"] = df["mood"].map(lambda m: f"{m} · {MOOD[m - 1]}")
                bar_chart(df, "mood", "count", "", "")
        with c2:
            with card("evol"):
                md('<div class="ctitle">Évolution quotidienne</div><div class="cdesc">Moyennes de toute la promotion.</div>')
                df = pd.DataFrame(s["trend"])
                df["day"] = pd.to_datetime(df["day"])
                line_chart(df, "day", {"mood": "Humeur", "stress": "Stress"})


# ------------------------------------------------------------------ administrateur
def admin_assign():
    page_header("Affecter les encadrants", "Chaque stagiaire affecté a besoin d'un encadrant.")
    ass = api("GET", "/assignments")
    sup = api("GET", "/auth/users", params={"role": "supervisor"})
    if not (done(ass) and done(sup)):
        return
    rows = [dict(a, supervisor=a.get("supervisor_name") or ("Assigné" if a.get("supervisor_id") else None))
            for a in ass[1]]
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
        if st.form_submit_button("Assigner l'encadrant", type="primary", icon=":material/person_add:"):
            act(api("PATCH", f"/assignments/{a}/supervisor", {"supervisor_id": s}), "Encadrant assigné.")


def admin_users():
    page_header("Utilisateurs", "Tous les comptes de la plateforme.")
    res = api("GET", "/auth/users")
    if done(res):
        users = res[1]
        c1, c2 = st.columns([1.6, 1], gap="large")
        with c1:
            role = st.segmented_control("Filtrer", ["Tous"] + list(ROLES), default="Tous",
                                        format_func=lambda r: r if r == "Tous" else ROLES[r][0])
            shown = users if role in (None, "Tous") else [u for u in users if u["role"] == role]
            table(shown, [("full_name", "Nom"), ("email", "E-mail"), ("role", "Rôle"), ("last_login", "Dernière connexion")])
        with c2:
            with card("roles"):
                md('<div class="ctitle">Comptes par rôle</div>')
                df = pd.DataFrame([{"rôle": ROLES[r][0].split()[0], "comptes": sum(u["role"] == r for u in users)}
                                   for r in ROLES])
                bar_chart(df, "rôle", "comptes", "", "", height=280)


def admin_health():
    page_header("État des services", "La gateway interroge chaque microservice en parallèle (GET /health).")
    if st.button("Actualiser", icon=":material/refresh:"):
        st.rerun()
    h = safe("GET", "/health")
    if not h:
        alert("err", "La gateway ne répond pas.")
        return
    alert("ok" if h["status"] == "ok" else "warn",
          f"{h['services_up']} service(s) sur {h['services_total']} opérationnel(s).")
    svc_icon = {"auth": "lock", "offer": "briefcase", "assignment": "send", "followup": "file",
                "grades": "bar", "wellbeing": "heart"}
    md('<div class="svcs">' + "".join(
        f'<div class="svc"><div class="top"><b><span class="si">{ico(svc_icon.get(s["service"].split("-")[0], "server"), 16)}</span>'
        f'{esc(s["service"].replace("-service", "").capitalize())}</b>{status_badge(s["status"])}</div>'
        f'<small><span>Base : {esc({"memory": "mémoire (démo)", "ok": "MongoDB", "down": "injoignable"}.get(s["db"], "–"))}</span>'
        f'<span>{esc(s["latency_ms"])} ms</span></small></div>'
        for s in h["services"]) + "</div>")
    st.write("")
    lat = [s for s in h["services"] if s["latency_ms"] is not None]
    if lat:
        with card("latency"):
            md('<div class="ctitle">Latence par service</div><div class="cdesc">En millisecondes, mesurée par la gateway.</div>')
            df = pd.DataFrame(lat).assign(service=lambda d: d["service"].str.replace("-service", ""))
            bar_chart(df, "service", "latency_ms", "", "")


# ------------------------------------------------------------------ navigation
PAGES = {
    "student": [("Accueil", dashboard), ("Offres", student_offers), ("Mes candidatures", student_applications),
                ("Mon stage", student_internship), ("Notes et bulletin", student_grades),
                ("Bien-être et carnet", student_wellbeing), ("Mon profil", my_profile)],
    "company": [("Accueil", dashboard), ("Mes offres", company_offers), ("Publier une offre", company_publish),
                ("Candidatures", company_applications), ("Mes stagiaires", company_interns)],
    "supervisor": [("Accueil", dashboard), ("Suivi des stagiaires", supervisor_followups)],
    "teacher": [("Accueil", dashboard), ("Matières", teacher_subjects), ("Saisir une note", teacher_add_grade),
                ("Mes notes saisies", teacher_my_grades), ("Bulletin d'un étudiant", teacher_report),
                ("Statistiques", teacher_stats)],
    "health_staff": [("Accueil", dashboard), ("Carnets de santé", staff_record),
                     ("Statistiques", wellbeing_stats)],
    "admin": [("Accueil", dashboard), ("Encadrants", admin_assign), ("Utilisateurs", admin_users),
              ("Statistiques de bien-être", wellbeing_stats), ("État des services", admin_health)],
}
NAV_ICONS = {"Accueil": ":material/space_dashboard:", "Offres": ":material/work_outline:",
             "Mes candidatures": ":material/send:", "Mon stage": ":material/explore:",
             "Notes et bulletin": ":material/school:", "Bien-être et carnet": ":material/favorite_border:",
             "Mon profil": ":material/person_outline:", "Mes offres": ":material/view_kanban:",
             "Publier une offre": ":material/add_circle_outline:", "Candidatures": ":material/inbox:",
             "Mes stagiaires": ":material/groups:", "Suivi des stagiaires": ":material/rate_review:",
             "Matières": ":material/menu_book:", "Saisir une note": ":material/edit_note:",
             "Mes notes saisies": ":material/fact_check:", "Bulletin d'un étudiant": ":material/description:",
             "Statistiques": ":material/insights:", "Carnets de santé": ":material/medical_services:",
             "Encadrants": ":material/supervisor_account:", "Utilisateurs": ":material/group:",
             "Statistiques de bien-être": ":material/insights:", "État des services": ":material/dns:"}


def sidebar():
    s = st.session_state
    labels = [n for n, _ in PAGES[s.role]]
    if s.page not in labels:
        s.page = labels[0]
    with st.sidebar:
        md(f'<div class="brandrow"><div class="logo">{ico("cap", 17)}</div>IDL-DOS Campus</div>'
           '<div class="navlabel">Menu</div>')
        for lbl in labels:
            if st.button(lbl, key="nav" + lbl, icon=NAV_ICONS.get(lbl), use_container_width=True,
                         type="primary" if lbl == s.page else "secondary"):
                goto(lbl)
        md('<div class="navlabel">Compte</div>')
        if st.button("Se déconnecter", key="logout", icon=":material/logout:", use_container_width=True):
            s.update(token=None, role=None, name="", email="", sub="", page=None)
            st.rerun()
        last = s.log[-1] if s.log else None
        ok = bool(last and last["http"])
        md(f'<div class="helpcard"><div class="bulb">{ico("lightbulb", 18)}</div><b>Astuce</b>'
           f'<p>{esc(TIPS[s.role])}</p><div class="status"><span class="dot {"ok" if ok else "err"}"></span>'
           f'Gateway {"connectée" if ok else "injoignable"}</div></div>')


MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
          "novembre", "décembre"]
DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def topbar():
    s = st.session_state
    label, _, color, _ = ROLES[s.role]
    d = date.today()
    md(f'<div class="topbar"><div class="crumb">{ico("home", 15)}<span>IDL-DOS Campus</span>'
       f'<span class="sep">/</span><b>{esc(s.page)}</b></div>'
       f'<div class="tbr"><div class="chip">{ico("calendar", 15)}{DAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]}</div>'
       f'<div class="tbuser"><div style="text-align:right"><b>{esc(s.name)}</b><small>{esc(label)}</small></div>'
       f'{avatar(s.name, color)}</div></div></div>')


def request_log():
    with st.expander("Journal technique : requêtes envoyées à la gateway", icon=":material/lan:"):
        st.caption("Chaque appel passe par l'API Gateway, qui ajoute un identifiant de requête et mesure le temps de réponse.")
        table(list(reversed(st.session_state.log[-25:])),
              [("requête", "Requête"), ("http", "Code HTTP"), ("durée", "Durée"), ("id", "X-Request-ID"),
               ("rôle", "Rôle")])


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
    sidebar()
    topbar()
    flash = s.pop("flash", None)
    if flash:
        alert(*flash)
    dict(PAGES[s.role])[s.page]()
    request_log()


main()
