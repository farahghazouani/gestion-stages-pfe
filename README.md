# Système IDL-DOS : stages et PFE, notes, bien-être

Projet du module Développement Orienté Service (DOS), 3 IDL, ISI.
Équipe : Farah Ghazouani, Siwar Mrayhi et Safa Douma.

Trois domaines métier s'appuient sur une même authentification et une même API Gateway :

1. **Gestion des stages et PFE** (offres, affectations, suivi)
2. **Gestion des notes, évaluations et bulletins**
3. **Gestion du bien-être et carnet médical/santé** (données fictives uniquement)

## Architecture

```
Client / Console Streamlit / REST Client
                │
        API Gateway :8000          (seul point d'entrée exposé)
   ┌──────┬──────┼────────┬──────────┬─────────┐
 Auth   Offer  Assignment Followup  Grades  Wellbeing
:8001   :8002    :8003     :8004    :8005    :8006
   └──────┴──────┴────────┴──────────┴─────────┘
        MongoDB Atlas (une base par service)
```

| Service | Rôle | Port | Base MongoDB |
|---|---|---|---|
| api-gateway | Point d'entrée unique, routage par préfixe | 8000 | aucune |
| auth-service | Inscription, connexion, émission des JWT | 8001 | `stages_auth` |
| offer-service | Offres de stage et de PFE (CRUD, recherche) | 8002 | `stages_offers` |
| assignment-service | Candidatures et affectations | 8003 | `stages_assignments` |
| followup-service | Journal, rapports, feedback de l'encadrant | 8004 | `stages_followups` |
| grades-service | Matières, notes, statistiques, bulletins | 8005 | `stages_grades` |
| wellbeing-service | Check-ins de bien-être, carnet de santé, journal d'accès | 8006 | `stages_wellbeing` |

Technologies : Python, FastAPI, REST, OpenAPI/Swagger, JWT (HS256), MongoDB Atlas, Docker Compose, Streamlit (console de démonstration).

### Communication entre services

| Appelant | Appelé | Objet |
|---|---|---|
| assignment-service | offer-service | Lire l'offre à la candidature, puis la passer à `filled` (endpoint interne, clé de service) |
| followup-service | assignment-service | Déléguer le contrôle d'accès à l'affectation (token de l'utilisateur transmis) |
| grades-service | auth-service | Vérifier que l'étudiant existe avant d'enregistrer une note (endpoint interne, clé de service) |
| wellbeing-service | auth-service | Vérifier que l'étudiant existe avant d'ouvrir un carnet ou d'ajouter une consultation |

Les routes `/internal/...` ne sont pas exposées par la gateway. Elles exigent l'en-tête `X-Service-Key`.

## Rôles

| Rôle | Description |
|---|---|
| `student` | Consulte les offres, postule, tient son journal de stage, consulte ses notes et son bulletin, gère ses check-ins et son carnet |
| `company` | Publie ses offres, accepte ou refuse les candidatures, peut commenter le suivi |
| `supervisor` | Encadrant : consulte les affectations qui lui sont assignées, donne son feedback |
| `teacher` | Crée des matières, saisit, modifie et supprime ses notes, consulte bulletins et statistiques |
| `health_staff` | Personnel de santé : lit les carnets (accès journalisé), ajoute des consultations, voit les statistiques |
| `admin` | Assigne les encadrants, gère les matières. Créé par script (`seed_admin.py`), jamais via l'API |

## Contrat JWT

Le token est émis par `POST /auth/login`, valable 2 h, transmis dans `Authorization: Bearer <token>`.

| Champ | Contenu |
|---|---|
| `sub` | Identifiant de l'utilisateur (utilisé comme `student_id` par tous les services) |
| `email` | Adresse e-mail |
| `name` | Nom complet |
| `role` | `student`, `company`, `supervisor`, `teacher`, `health_staff` ou `admin` |
| `exp` | Date d'expiration |

## Endpoints (via la gateway, `http://localhost:8000`)

### Auth

| Méthode | Route | Accès |
|---|---|---|
| POST | `/auth/register` | Public (rôles autorisés : tous sauf `admin`) |
| POST | `/auth/login` | Public |
| GET | `/auth/me` | Utilisateur connecté |
| GET | `/auth/users?role=` | `admin` |

### Offres

| Méthode | Route | Accès |
|---|---|---|
| POST | `/offers` | `company`, `admin` |
| GET | `/offers?type=&skill=&q=&status=` | Utilisateur connecté |
| GET | `/offers/{id}` | Utilisateur connecté |
| PUT | `/offers/{id}` | Propriétaire (`company`) ou `admin` |
| DELETE | `/offers/{id}` | Propriétaire (`company`) ou `admin` |

### Candidatures et affectations

| Méthode | Route | Accès |
|---|---|---|
| POST | `/applications` | `student` |
| GET | `/applications/me` | `student` |
| GET | `/applications?offer_id=` | `company` (ses offres), `admin` |
| PATCH | `/applications/{id}/decision` | `company` propriétaire, `admin` |
| GET | `/assignments/me` | `student` |
| GET | `/assignments` | `company`, `supervisor`, `admin` (filtrées par rôle) |
| GET | `/assignments/{id}` | Participants de l'affectation, `admin` |
| PATCH | `/assignments/{id}/supervisor` | `admin` |

### Suivi de stage

| Méthode | Route | Accès |
|---|---|---|
| POST | `/followups` | `student` de l'affectation |
| GET | `/followups?assignment_id=` | Participants de l'affectation |
| PATCH | `/followups/{id}/feedback` | `supervisor`, `company`, `admin` |

### Notes et bulletins

| Méthode | Route | Accès |
|---|---|---|
| POST | `/grades/subjects` | `teacher`, `admin` |
| GET | `/grades/subjects?semester=` | Utilisateur connecté |
| GET | `/grades/subjects/{id}/stats` | `teacher`, `admin` |
| DELETE | `/grades/subjects/{id}` | `admin` (409 si des notes existent) |
| POST | `/grades` | `teacher`, `admin` |
| GET | `/grades?student_id=&subject_id=` | `teacher`, `admin` |
| GET | `/grades/me` | `student` |
| PUT | `/grades/{id}` | Enseignant auteur de la note, `admin` |
| DELETE | `/grades/{id}` | Enseignant auteur de la note, `admin` |
| GET | `/grades/report/me?semester=` | `student` |
| GET | `/grades/report/{student_id}?semester=` | `teacher`, `admin` |

Le bulletin n'est pas stocké : il est recalculé à chaque appel. La moyenne générale est pondérée par les coefficients des matières. Mentions : 16 et plus « Très bien », 14 « Bien », 12 « Assez bien », 10 « Passable », moins de 10 « Ajourné ».

### Bien-être et carnet de santé

| Méthode | Route | Accès |
|---|---|---|
| POST | `/wellbeing/checkins` | `student` |
| GET | `/wellbeing/checkins/me?days=` | `student` |
| GET | `/wellbeing/summary/me` | `student` |
| GET | `/wellbeing/record/me` | `student` |
| PUT | `/wellbeing/record/me` | `student` |
| GET | `/wellbeing/record/me/access-log` | `student` |
| GET | `/wellbeing/records/{student_id}` | `health_staff` (consultation journalisée) |
| POST | `/wellbeing/records/{student_id}/consultations` | `health_staff` (écriture journalisée) |
| GET | `/wellbeing/stats` | `health_staff`, `admin` (statistiques anonymisées) |

## Confidentialité du carnet de santé

Le carnet est une fonctionnalité pédagogique de gestion d'informations. Il utilise uniquement des données fictives ou anonymisées. Ce n'est pas un système de diagnostic, de prescription ou de décision médicale : chaque réponse du service le rappelle dans le champ `notice`.

Principe du moindre privilège :

| Rôle | Accès au carnet |
|---|---|
| `student` | Son propre carnet, et le journal de tous les accès à ce carnet |
| `health_staff` | Lecture et consultations, chaque accès est enregistré avec l'identité, le rôle et l'horodatage |
| `admin` | Statistiques anonymisées uniquement, jamais le contenu d'un carnet |
| `teacher`, `company`, `supervisor` | Aucun accès |

Le résumé de bien-être signale seulement que les derniers check-ins sont difficiles et suggère de contacter le service de santé. Il ne pose aucun diagnostic. Les statistiques n'exposent aucun identifiant d'étudiant.

## Codes d'erreur principaux

| Code | Cas |
|---|---|
| 401 | Token absent, invalide ou expiré |
| 403 | Rôle non autorisé, ou ressource d'un autre utilisateur |
| 404 | Ressource ou étudiant introuvable, ou route inconnue de la gateway |
| 409 | Candidature en double, offre déjà pourvue, code de matière existant, matière avec des notes |
| 422 | Corps de requête invalide (note hors de 0 à 20, humeur hors de 1 à 5) |
| 503 | Service en aval indisponible |

## Lancer le projet

### Avec Docker (recommandé)

Prérequis : Docker Desktop et un fichier `.env` à la racine (modèle : `.env.example`).

```powershell
docker compose up -d --build
docker compose ps          # 7 conteneurs Up
```

Seule la gateway est exposée sur `http://localhost:8000`. Les services ne sont pas accessibles directement.

### En local (développement)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cd services\auth-service
python seed_admin.py
uvicorn main:app --port 8001 --reload
```

Répéter `uvicorn main:app --port <port> --reload` dans un terminal par service (8002 à 8006, puis 8000 pour la gateway).

### Console de démonstration (Streamlit)

```powershell
pip install streamlit
python -m streamlit run ui\app.py
```

La console pilote tous les services à travers la gateway : connexion par rôle, parcours complet (offre, candidature, affectation, suivi, notes, bien-être), et journal des requêtes avec leurs codes de réponse.

## Comptes de démonstration

Créés par le bouton « Créer les comptes de démo » de la console (le compte admin est créé par `seed_admin.py`).

| Rôle | E-mail |
|---|---|
| Étudiant | `etu@isi.tn` |
| Entreprise | `rh@acme.tn` |
| Encadrant | `enc@isi.tn` |
| Enseignant | `prof@isi.tn` |
| Personnel de santé | `inf@isi.tn` |
| Administrateur | `admin@isi.tn` |

Ces comptes sont réservés à la démonstration locale. Les mots de passe ne doivent jamais être réutilisés ailleurs.

## Documentation OpenAPI

Les contrats générés par FastAPI sont exportés dans `docs/openapi/` (un fichier JSON par service). Swagger de chaque service en développement local : `http://localhost:<port>/docs`.

## Intégration avec les autres équipes

- Même JWT et mêmes rôles : le secret est partagé hors dépôt, jamais dans Git.
- Les autres services référencent un étudiant par `student_id`, qui est la valeur `sub` du token.
- Chaque nouveau service est ajouté à `ROUTES` dans la gateway avec son préfixe (`/grades`, `/wellbeing`, etc.) et à `docker-compose.yml`.
