<p align="center">
  <img src="docs/assets/banner.svg" alt="IDL-DOS Campus" width="100%">
</p>

<p align="center">
  <a href="https://github.com/farahghazouani/gestion-stages-pfe/actions/workflows/ci.yml"><img src="https://github.com/farahghazouani/gestion-stages-pfe/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/FastAPI-microservices-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/MongoDB-1%20base%20par%20service-47A248?logo=mongodb&logoColor=white" alt="MongoDB">
  <img src="https://img.shields.io/badge/JWT-HS256-000000?logo=jsonwebtokens&logoColor=white" alt="JWT">
  <img src="https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white" alt="Docker">
  <img src="https://img.shields.io/badge/Streamlit-console-FF4B4B?logo=streamlit&logoColor=white" alt="Streamlit">
</p>

## 🎬 Démo

<p align="center">
  <img src="docs/demo/demo.gif" alt="Démonstration : un étudiant postule, l'entreprise accepte, l'enseignant consulte ses statistiques, l'admin surveille les services" width="100%">
</p>

<p align="center">
  <b><a href="docs/demo/demo.mp4">▶️ Voir la vidéo complète en haute qualité (MP4, 1 min 30)</a></b>
</p>

> **Ce que montre la démo :** l'étudiant se connecte, découvre les offres classées selon ses compétences,
> postule avec une lettre de motivation, consulte son bulletin pondéré et ses tendances de bien-être.
> L'entreprise lit la lettre et accepte le candidat (l'affectation est créée, l'offre passe « pourvue »,
> les autres candidatures sont clôturées). L'enseignant analyse la distribution des notes et
> l'administrateur surveille la santé de chaque microservice en direct.

---

<details open>
<summary><b>📑 Sommaire</b></summary>

- [Le projet en bref](#-le-projet-en-bref)
- [Démarrage en 30 secondes](#-démarrage-en-30-secondes)
- [Fonctionnalités par rôle](#-fonctionnalités-par-rôle)
- [Captures d'écran](#%EF%B8%8F-captures-décran)
- [Architecture](#%EF%B8%8F-architecture)
- [Parcours d'un stage, étape par étape](#-parcours-dun-stage-étape-par-étape)
- [Règles métier expliquées](#-règles-métier-expliquées)
- [Sécurité et rôles](#-sécurité-et-rôles)
- [Endpoints](#-endpoints)
- [Confidentialité du carnet de santé](#-confidentialité-du-carnet-de-santé)
- [Installation détaillée](#%EF%B8%8F-installation-détaillée)
- [Tests et intégration continue](#-tests-et-intégration-continue)
- [Structure du dépôt](#-structure-du-dépôt)
- [Intégration avec les autres équipes](#-intégration-avec-les-autres-équipes)

</details>

## 💡 Le projet en bref

Projet du module **Développement Orienté Service (DOS)**, 3 IDL, ISI.
Équipe : **Farah Ghazouani**, **Siwar Mrayhi** et **Safa Douma**.

IDL-DOS Campus réunit trois domaines métier sur **une même authentification** et **une même API Gateway** :

| | Domaine | Ce qu'on y fait |
|---|---|---|
| 💼 | **Stages et PFE** | Publier des offres, postuler, affecter un encadrant, tenir un journal de stage, recevoir du feedback |
| 📊 | **Notes et bulletins** | Créer des matières, saisir des notes, calculer moyennes pondérées, mentions, rang et statistiques |
| 💚 | **Bien-être et santé** | Check-ins quotidiens, tendances, carnet de santé confidentiel avec journal d'accès (données fictives) |

Chaque domaine est découpé en **microservices indépendants** : chacun a son propre code, sa propre base
MongoDB et son propre contrat OpenAPI. Ils ne partagent qu'une chose : le **secret JWT** qui leur permet de
vérifier l'identité et le rôle de l'utilisateur sans rappeler le service d'authentification.

## 🚀 Démarrage en 30 secondes

Aucune base de données à installer : en **mode démo**, chaque service garde ses données en mémoire.

```bash
pip install -r requirements.txt
python scripts/run_all.py --seed
```

C'est tout. Ouvrez **http://localhost:8501** et cliquez sur un des comptes de démonstration.

<details>
<summary>Que fait cette commande ?</summary>

1. Elle démarre les **6 microservices** et la **gateway** (ports 8000 à 8006), chacun dans son propre processus.
2. Elle attend que `GET /health` de la gateway confirme que les 6 services répondent.
3. `--seed` remplit la plateforme avec des données réalistes **en passant par l'API**, comme un vrai client :
   9 comptes, 5 offres, des candidatures, une affectation, un journal de stage commenté, 4 matières,
   48 notes, 8 jours de check-ins et une consultation.
4. Elle lance la console Streamlit sur le port 8501.

`Ctrl+C` arrête tout proprement. Options : `--no-ui` (API seule), `--quiet` (sans logs).
Pour garder les données, mettez un `MONGO_URI` dans `.env` : la même commande utilisera alors MongoDB.

</details>

### Comptes de démonstration

| Rôle | E-mail | Mot de passe |
|---|---|---|
| 🎒 Étudiant | `etu@isi.tn` | `Passw0rd!` |
| 🏢 Entreprise | `rh@acme.tn` | `Passw0rd!` |
| 🧭 Encadrant | `enc@isi.tn` | `Passw0rd!` |
| 📚 Enseignant | `prof@isi.tn` | `Passw0rd!` |
| 🩺 Personnel de santé | `inf@isi.tn` | `Passw0rd!` |
| 🛡️ Administrateur | `admin@isi.tn` | `Admin1234!` (ou `ADMIN_PASSWORD`) |

> ⚠️ Ces comptes servent uniquement à la démonstration locale. Ne réutilisez jamais ces mots de passe.

## 👥 Fonctionnalités par rôle

<table>
<tr><td width="50%" valign="top">

### 🎒 Étudiant
- Offres **classées par taux de correspondance** avec ses compétences
- Recherche partielle (« micro » trouve « microservices »), filtres type, mode, compétence
- Candidature avec **lettre de motivation**, suivi en **Kanban**, retrait tant qu'elle est en attente
- **Frise de progression** du stage : candidature → acceptation → encadrant → journal → retour → terminé
- Journal de stage (journal, rapport, réunion, livrable) et feedback noté
- Bulletin pondéré, **mention, rang dans la promotion**, graphique et **export CSV**
- Check-ins avec **série de jours consécutifs** 🔥, courbes humeur/stress, rattrapage jusqu'à 7 jours
- Carnet de santé et **journal de qui l'a consulté**

</td><td width="50%" valign="top">

### 🏢 Entreprise
- Publication d'offres : mode (sur site, hybride, télétravail), compétences, **date limite**
- **Tableaux Kanban** : offres (ouvertes, fermées, pourvues) et candidatures (à examiner, acceptées, refusées)
- Fermer, rouvrir ou supprimer une offre, nombre de candidatures par offre
- Lecture des lettres, acceptation ou refus **avec un message au candidat**
- Suivi de ses stagiaires et clôture d'un stage

### 🧭 Encadrant
- Liste de ses stagiaires et entrées **en attente de retour**
- Commentaire et note sur chaque entrée du journal

</td></tr>
<tr><td valign="top">

### 📚 Enseignant
- Matières avec coefficient et semestre
- Saisie de notes en **choisissant l'étudiant par son nom** (plus d'identifiant à copier)
- Correction et suppression de ses propres notes
- Statistiques : moyenne, **médiane, taux de réussite, distribution** en graphique
- Bulletin et rang de n'importe quel étudiant

</td><td valign="top">

### 🩺 Personnel de santé
- Ouverture d'un carnet (accès **journalisé** et visible par l'étudiant)
- Ajout de consultations
- Statistiques **anonymisées** : répartition des humeurs, évolution, nombre d'étudiants à surveiller

### 🛡️ Administrateur
- Affectation des encadrants (vérifiés auprès de l'auth-service)
- Utilisateurs par rôle, dernière connexion
- **État des services** en direct : statut, base, latence

</td></tr>
</table>

## 🖼️ Captures d'écran

<table>
<tr>
<td align="center"><img src="docs/screenshots/01-connexion.png" alt="Connexion"><br><sub>Connexion et comptes de démo</sub></td>
<td align="center"><img src="docs/screenshots/02-accueil-etudiant.png" alt="Accueil étudiant"><br><sub>Tableau de bord et frise de stage</sub></td>
</tr>
<tr>
<td align="center"><img src="docs/screenshots/03-offres.png" alt="Offres"><br><sub>Offres recommandées</sub></td>
<td align="center"><img src="docs/screenshots/04-candidature.png" alt="Candidature"><br><sub>Lettre de motivation</sub></td>
</tr>
<tr>
<td align="center"><img src="docs/screenshots/05-bulletin.png" alt="Bulletin"><br><sub>Bulletin pondéré, rang, export CSV</sub></td>
<td align="center"><img src="docs/screenshots/06-bien-etre.png" alt="Bien-être"><br><sub>Tendances de bien-être</sub></td>
</tr>
<tr>
<td align="center"><img src="docs/screenshots/07-candidatures.png" alt="Candidatures reçues"><br><sub>Candidatures reçues par l'entreprise</sub></td>
<td align="center"><img src="docs/screenshots/08-statistiques-notes.png" alt="Statistiques"><br><sub>Distribution des notes</sub></td>
</tr>
<tr>
<td align="center" colspan="2"><img src="docs/screenshots/09-etat-services.png" alt="État des services" width="50%"><br><sub>État des microservices en direct</sub></td>
</tr>
</table>

## 🏗️ Architecture

<p align="center">
  <img src="docs/assets/architecture.svg" alt="Architecture animée de la plateforme" width="100%">
</p>

Le client ne parle **qu'à la gateway**. La gateway lit le premier segment du chemin (`/offers/...`,
`/grades/...`) et relaie la requête au bon service. Les points bleus sont les requêtes des utilisateurs,
les points orange les appels internes entre services, protégés par une clé partagée.

| Service | Rôle | Port | Base MongoDB |
|---|---|---|---|
| 🚪 api-gateway | Point d'entrée unique, routage par préfixe, traçage, `/health` agrégé | 8000 | aucune |
| 🔐 auth-service | Inscription, connexion, JWT, profils et compétences, annuaire des étudiants | 8001 | `stages_auth` |
| 💼 offer-service | Offres de stage et de PFE (CRUD, recherche, statut, date limite) | 8002 | `stages_offers` |
| 📨 assignment-service | Candidatures, décisions, affectations, encadrants | 8003 | `stages_assignments` |
| 📝 followup-service | Journal de stage, rapports, feedback de l'encadrant | 8004 | `stages_followups` |
| 📊 grades-service | Matières, notes, statistiques, bulletins et rang | 8005 | `stages_grades` |
| 💚 wellbeing-service | Check-ins, tendances, carnet de santé, journal d'accès | 8006 | `stages_wellbeing` |

**Technologies :** Python 3.12, FastAPI, Pydantic v2, REST, OpenAPI/Swagger, JWT (HS256), bcrypt,
MongoDB Atlas (ou mongomock en démo), httpx, Docker Compose, Streamlit et Altair, pytest, GitHub Actions.

### Ce que fait la gateway

```mermaid
flowchart LR
    C([Client]) -->|"GET /offers?q=micro<br/>Authorization: Bearer …"| G{{API Gateway}}
    G -->|"segment « internal » ?"| X[404, jamais exposé]
    G -->|"retire X-Service-Key<br/>ajoute X-Request-ID"| S[offer-service]
    S -->|réponse| G
    G -->|"+ X-Request-ID<br/>+ X-Response-Time"| C
```

- **Routage par préfixe** : `auth`, `offers`, `applications`, `assignments`, `followups`, `grades`, `wellbeing`.
- **Défense en profondeur** : tout chemin contenant `internal` est refusé, et l'en-tête `X-Service-Key`
  envoyé par un client est supprimé avant de relayer.
- **Traçage** : chaque réponse porte `X-Request-ID` (identifiant de requête) et `X-Response-Time`
  (durée mesurée). La console les affiche dans son journal technique.
- **Santé** : `GET /health` interroge les 6 services **en parallèle** et renvoie leur statut, l'état de leur
  base et leur latence.
- **Performance** : un seul client HTTP asynchrone est réutilisé pour toutes les requêtes (connexions persistantes).

### Communication entre services

| Appelant | Appelé | Pourquoi |
|---|---|---|
| assignment-service | offer-service | Lire l'offre (statut, date limite) à la candidature, puis la passer à `filled` (route interne) |
| assignment-service | auth-service | Vérifier que l'encadrant existe et a le rôle `supervisor`, récupérer son nom (route interne) |
| followup-service | assignment-service | Déléguer le contrôle d'accès à l'affectation (le token de l'utilisateur est transmis) |
| grades-service | auth-service | Vérifier que l'étudiant existe avant d'enregistrer une note (route interne) |
| wellbeing-service | auth-service | Vérifier que l'étudiant existe avant d'ouvrir un carnet ou d'ajouter une consultation |

Les routes `/internal/...` ne sont **pas exposées** par la gateway et exigent l'en-tête `X-Service-Key`
(comparé en temps constant avec `hmac.compare_digest`).

## 🧭 Parcours d'un stage, étape par étape

```mermaid
sequenceDiagram
    autonumber
    actor E as 🎒 Étudiant
    actor R as 🏢 Entreprise
    actor A as 🛡️ Admin
    actor S as 🧭 Encadrant
    participant GW as Gateway
    participant OF as offer
    participant AS as assignment
    participant AU as auth
    participant FU as followup

    R->>GW: POST /offers
    GW->>OF: crée l'offre (status = open)
    E->>GW: POST /applications (lettre de motivation)
    GW->>AS: candidature
    AS->>OF: GET /offers/{id} : ouverte ? date limite ?
    AS-->>E: 201 pending
    R->>GW: PATCH /applications/{id}/decision accepted
    GW->>AS: décision
    AS->>AS: crée l'affectation, refuse les autres candidatures
    AS->>OF: PATCH /internal/offers/{id}/status filled
    A->>GW: PATCH /assignments/{id}/supervisor
    GW->>AS: assignation
    AS->>AU: GET /internal/users/{id} : est-ce un encadrant ?
    E->>GW: POST /followups (journal)
    GW->>FU: entrée
    FU->>AS: GET /assignments/{id} avec le token de l'étudiant
    S->>GW: PATCH /followups/{id}/feedback (commentaire, note)
```

Le cycle de vie d'une candidature :

```mermaid
stateDiagram-v2
    [*] --> pending: l'étudiant postule
    pending --> [*]: l'étudiant retire sa candidature
    pending --> accepted: l'entreprise accepte
    pending --> rejected: l'entreprise refuse
    pending --> rejected: un autre candidat est accepté (automatique)
    accepted --> confirmed: affectation créée
    confirmed --> completed: stage marqué terminé
```

## 📐 Règles métier expliquées

<details open>
<summary><b>📊 Bulletin, mention et rang</b></summary>

Le bulletin **n'est jamais stocké** : il est recalculé à chaque appel, donc toujours à jour.

1. Pour chaque matière, la moyenne est celle de toutes les notes de l'étudiant dans cette matière.
2. La moyenne générale est **pondérée par les coefficients** :
   `moyenne = Σ (moyenne_matière × coefficient) / Σ coefficients`
3. Une matière est **validée** si sa moyenne est ≥ 10.
4. Le **rang** compare la moyenne générale à celle de tous les étudiants notés sur le même périmètre
   (même semestre si un semestre est demandé).

| Moyenne | Mention |
|---|---|
| ≥ 16 | Très bien |
| ≥ 14 | Bien |
| ≥ 12 | Assez bien |
| ≥ 10 | Passable |
| < 10 | Ajourné |

Exemple : DOS 15,5 (coef 3), BDA 14,5 (coef 2), IA 17,5 (coef 2,5), Anglais 16,17 (coef 1)
→ (46,5 + 29 + 43,75 + 16,17) / 8,5 = **15,93**, mention **Bien**.

</details>

<details>
<summary><b>🎯 Taux de correspondance d'une offre</b></summary>

L'étudiant renseigne ses compétences dans « Mon profil ». Pour chaque offre :

`correspondance = nombre de compétences demandées que l'étudiant possède / nombre de compétences demandées`

La comparaison ignore la casse (« python » = « Python »). Les offres sont triées de la plus pertinente à la
moins pertinente et les compétences communes sont surlignées.

</details>

<details>
<summary><b>💼 Offres : statuts et date limite</b></summary>

- `open` : visible et ouverte aux candidatures ; `closed` : fermée par l'entreprise (elle peut la rouvrir) ;
  `filled` : pourvue, ne peut plus changer ni être supprimée.
- Une offre dont la **date limite est passée** disparaît de la liste des offres ouvertes et refuse les
  candidatures (409). Une date limite déjà passée est refusée à la création (422).
- Une seule affectation par offre : accepter un deuxième candidat renvoie 409.

</details>

<details>
<summary><b>💚 Bien-être : série, tendance et signal d'attention</b></summary>

- **Série** : nombre de jours consécutifs avec au moins un check-in, jusqu'à aujourd'hui (ou hier).
- **Tendance** : moyenne d'humeur, de stress et de sommeil par jour sur 30 jours.
- **Attention** : si la moyenne d'humeur des 3 derniers check-ins est ≤ 2 **ou** leur stress moyen ≥ 4,
  le résumé suggère de contacter le service de santé. Aucun diagnostic n'est posé.
- Un check-in oublié peut être rattrapé jusqu'à **7 jours** en arrière.

</details>

<details>
<summary><b>📝 Journal de stage</b></summary>

- Seul l'étudiant de l'affectation écrit dans le journal ; l'encadrant assigné, l'entreprise et l'admin le lisent.
- Une entrée peut être supprimée par l'étudiant **tant qu'elle n'a pas reçu de retour**.
- Le feedback contient un commentaire et une note facultative sur 20.

</details>

## 🔒 Sécurité et rôles

| Rôle | Description |
|---|---|
| `student` | Consulte les offres, postule, tient son journal, consulte notes et bulletin, gère check-ins et carnet |
| `company` | Publie et gère ses offres, décide des candidatures, suit ses stagiaires |
| `supervisor` | Encadrant : consulte les affectations qui lui sont assignées, donne son feedback |
| `teacher` | Crée des matières, saisit, modifie et supprime ses notes, consulte bulletins et statistiques |
| `health_staff` | Lit les carnets (accès journalisé), ajoute des consultations, voit les statistiques anonymisées |
| `admin` | Assigne les encadrants, gère les matières. Créé par `seed_admin.py`, **jamais via l'API** |

### Contrat JWT

Émis par `POST /auth/login`, valable **2 h**, transmis dans `Authorization: Bearer <token>`.

| Champ | Contenu |
|---|---|
| `sub` | Identifiant de l'utilisateur (utilisé comme `student_id` par tous les services) |
| `email` | Adresse e-mail |
| `name` | Nom complet |
| `role` | `student`, `company`, `supervisor`, `teacher`, `health_staff` ou `admin` |
| `exp` | Date d'expiration |

Autres protections : mots de passe hachés avec **bcrypt**, e-mails validés et normalisés en minuscules,
validation stricte des corps de requête (longueurs, plages de valeurs), conteneurs exécutés **sans root**.

## 📡 Endpoints

Toutes les routes passent par la gateway `http://localhost:8000`. Un fichier [`tests.http`](tests.http)
(extension REST Client de VS Code) permet de les essayer une par une.

<details>
<summary><b>🚪 Gateway</b></summary>

| Méthode | Route | Accès |
|---|---|---|
| GET | `/health` | Public : statut, base et latence de chaque service |

</details>

<details>
<summary><b>🔐 Auth</b></summary>

| Méthode | Route | Accès |
|---|---|---|
| POST | `/auth/register` | Public (tous les rôles sauf `admin`) |
| POST | `/auth/login` | Public |
| GET | `/auth/me` | Utilisateur connecté (contenu du token) |
| GET | `/auth/profile` | Utilisateur connecté |
| PUT | `/auth/profile` | Utilisateur connecté : nom, compétences, présentation |
| GET | `/auth/users?role=` | `admin` |
| GET | `/auth/students?q=` | `teacher`, `health_staff`, `supervisor`, `admin` (id, nom, e-mail) |

</details>

<details>
<summary><b>💼 Offres</b></summary>

| Méthode | Route | Accès |
|---|---|---|
| POST | `/offers` | `company`, `admin` |
| GET | `/offers?type=&skill=&q=&status=&location=&work_mode=` | Utilisateur connecté |
| GET | `/offers/mine` | `company` (ses offres, tous statuts), `admin` |
| GET | `/offers/{id}` | Utilisateur connecté |
| PUT | `/offers/{id}` | Propriétaire (`company`) ou `admin` |
| PATCH | `/offers/{id}/status` | Propriétaire ou `admin` : `open` ou `closed` |
| DELETE | `/offers/{id}` | Propriétaire ou `admin` (409 si pourvue) |

</details>

<details>
<summary><b>📨 Candidatures et affectations</b></summary>

| Méthode | Route | Accès |
|---|---|---|
| POST | `/applications` | `student` |
| GET | `/applications/me` | `student` |
| DELETE | `/applications/{id}` | `student` propriétaire, si encore en attente |
| GET | `/applications?offer_id=` | `company` (ses offres), `admin` |
| PATCH | `/applications/{id}/decision` | `company` propriétaire, `admin` : décision et message |
| GET | `/assignments/me` | `student` |
| GET | `/assignments` | `company`, `supervisor`, `admin` (filtrées par rôle) |
| GET | `/assignments/{id}` | Participants de l'affectation, `admin` |
| PATCH | `/assignments/{id}/supervisor` | `admin` |
| PATCH | `/assignments/{id}/status` | Participants (`company`, `supervisor`), `admin` : `confirmed` ou `completed` |

</details>

<details>
<summary><b>📝 Suivi de stage</b></summary>

| Méthode | Route | Accès |
|---|---|---|
| POST | `/followups` | `student` de l'affectation |
| GET | `/followups?assignment_id=` | Participants de l'affectation |
| PATCH | `/followups/{id}/feedback` | `supervisor`, `company`, `admin` |
| DELETE | `/followups/{id}` | `student` auteur, si pas encore de retour |

</details>

<details>
<summary><b>📊 Notes et bulletins</b></summary>

| Méthode | Route | Accès |
|---|---|---|
| POST | `/grades/subjects` | `teacher`, `admin` |
| GET | `/grades/subjects?semester=` | Utilisateur connecté |
| GET | `/grades/subjects/{id}/stats` | `teacher`, `admin` : moyenne, médiane, réussite, distribution |
| DELETE | `/grades/subjects/{id}` | `admin` (409 si des notes existent) |
| POST | `/grades` | `teacher`, `admin` |
| GET | `/grades?student_id=&subject_id=&mine=` | `teacher`, `admin` |
| GET | `/grades/me` | `student` |
| PUT | `/grades/{id}` | Enseignant auteur de la note, `admin` |
| DELETE | `/grades/{id}` | Enseignant auteur de la note, `admin` |
| GET | `/grades/report/me?semester=` | `student` |
| GET | `/grades/report/{student_id}?semester=` | `teacher`, `admin` |

</details>

<details>
<summary><b>💚 Bien-être et carnet de santé</b></summary>

| Méthode | Route | Accès |
|---|---|---|
| POST | `/wellbeing/checkins` | `student` (`days_ago` de 0 à 7) |
| GET | `/wellbeing/checkins/me?days=` | `student` |
| GET | `/wellbeing/summary/me` | `student` : moyennes, série, tendance, attention |
| GET | `/wellbeing/record/me` | `student` |
| PUT | `/wellbeing/record/me` | `student` |
| GET | `/wellbeing/record/me/access-log` | `student` |
| GET | `/wellbeing/records/{student_id}` | `health_staff` (consultation journalisée) |
| POST | `/wellbeing/records/{student_id}/consultations` | `health_staff` (écriture journalisée) |
| GET | `/wellbeing/stats` | `health_staff`, `admin` (statistiques anonymisées) |

</details>

### Codes d'erreur

| Code | Cas |
|---|---|
| 401 | Token absent, invalide ou expiré |
| 403 | Rôle non autorisé, ou ressource d'un autre utilisateur |
| 404 | Ressource, étudiant ou encadrant introuvable, route inconnue ou interne |
| 409 | Candidature en double, offre fermée, pourvue ou expirée, candidature déjà traitée, code de matière existant, matière avec des notes, entrée de journal déjà commentée |
| 422 | Corps invalide : e-mail mal formé, note hors de 0 à 20, humeur hors de 1 à 5, date limite passée… |
| 503 | Service en aval indisponible |

## 🩺 Confidentialité du carnet de santé

Le carnet est une fonctionnalité pédagogique de gestion d'informations. Il utilise uniquement des données
**fictives ou anonymisées**. Ce n'est pas un système de diagnostic, de prescription ou de décision médicale :
chaque réponse du service le rappelle dans le champ `notice`.

Principe du **moindre privilège** :

| Rôle | Accès au carnet |
|---|---|
| `student` | Son propre carnet, et le journal de **tous** les accès à ce carnet |
| `health_staff` | Lecture et consultations ; chaque accès est enregistré (identité, rôle, horodatage) |
| `admin` | Statistiques anonymisées uniquement, jamais le contenu d'un carnet |
| `teacher`, `company`, `supervisor` | Aucun accès |

Les statistiques n'exposent **aucun identifiant** : elles donnent par exemple le *nombre* d'étudiants dont
les derniers check-ins sont difficiles, jamais *qui*.

## ⚙️ Installation détaillée

### Option 1 : mode démo, sans base de données

```bash
python -m venv .venv
source .venv/bin/activate            # Windows : .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/run_all.py --seed
```

### Option 2 : Docker (MongoDB inclus)

```bash
docker compose up -d --build
docker compose ps                    # 9 conteneurs démarrés
python scripts/seed_demo.py          # facultatif : données de démonstration
```

| Adresse | Contenu |
|---|---|
| http://localhost:8501 | Console web |
| http://localhost:8000 | API Gateway (seul port d'API exposé) |
| http://localhost:8000/health | État des services |

Sans fichier `.env`, Docker utilise un conteneur **MongoDB local** (données conservées dans un volume)
et des secrets de développement. Le compte admin est créé automatiquement au démarrage.
Pour MongoDB Atlas, copiez `.env.example` en `.env` et renseignez `MONGO_URI`, `JWT_SECRET`, `SERVICE_KEY`
et `ADMIN_PASSWORD`. Chaque conteneur a un **healthcheck** : la gateway ne démarre qu'une fois les 6 services
prêts, et la console qu'une fois la gateway prête.

### Option 3 : un terminal par service (développement)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cd services\auth-service
python seed_admin.py
uvicorn main:app --port 8001 --reload
```

Répéter `uvicorn main:app --port <port> --reload` dans un terminal par service (8002 à 8006, puis 8000 pour
la gateway), puis `python -m streamlit run ui\app.py`. Swagger de chaque service :
`http://localhost:<port>/docs`.

### Variables d'environnement

| Variable | Rôle | Défaut |
|---|---|---|
| `MONGO_URI` | Connexion MongoDB ; `mongomock://localhost` = base en mémoire | mémoire (run_all), conteneur `mongo` (Docker) |
| `JWT_SECRET` | Secret de signature des tokens, partagé par tous les services | obligatoire hors démo |
| `SERVICE_KEY` | Clé des appels internes entre services | obligatoire hors démo |
| `ADMIN_PASSWORD` | Mot de passe de `admin@isi.tn` | `Admin1234!` |
| `CORS_ORIGINS` | Origines autorisées par la gateway | `*` |
| `GATEWAY_URL` | Adresse de la gateway pour la console | `http://localhost:8000` |

## ✅ Tests et intégration continue

```bash
pip install -r requirements-dev.txt
pytest -v
```

Les tests de bout en bout démarrent la plateforme complète en mode démo et vérifient, **à travers la gateway** :

- le blocage des routes internes, les en-têtes de traçage et le `/health` agrégé ;
- la validation des e-mails, l'interdiction de s'inscrire en `admin`, les doublons ;
- le parcours complet d'un stage (candidature, acceptation, refus automatique des autres, encadrant, journal, feedback) ;
- le retrait de candidature, la fermeture d'offre, la date limite ;
- le bulletin (moyenne, mention, rang), les statistiques et la propriété des notes ;
- la confidentialité du carnet (403 pour un enseignant, journal d'accès, statistiques sans identifiant).

Pour tester une plateforme déjà lancée : `TEST_GATEWAY=http://localhost:8000 pytest`.
GitHub Actions exécute ces tests et construit les images Docker à chaque push
([`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

## 🗂️ Structure du dépôt

```
gestion-stages-pfe/
├── services/
│   ├── api-gateway/          # routage, traçage, /health agrégé
│   ├── auth-service/         # + seed_admin.py
│   ├── offer-service/
│   ├── assignment-service/
│   ├── followup-service/
│   ├── grades-service/
│   └── wellbeing-service/    # chaque service : main.py, db.py, security.py
├── ui/app.py                 # console Streamlit (6 espaces, graphiques Altair)
├── scripts/
│   ├── run_all.py            # lance toute la plateforme en une commande
│   └── seed_demo.py          # jeu de données de démonstration (via l'API)
├── tests/test_e2e.py         # tests de bout en bout
├── docs/
│   ├── openapi/              # contrat OpenAPI exporté de chaque service
│   ├── demo/                 # démo GIF et vidéo MP4
│   ├── screenshots/
│   └── assets/               # bannière et schéma d'architecture animés (SVG)
├── tests.http                # requêtes prêtes à l'emploi (REST Client)
├── docker-compose.yml        # 6 services + gateway + MongoDB + console
├── Dockerfile / Dockerfile.ui
└── .github/workflows/ci.yml
```

## 🤝 Intégration avec les autres équipes

- Même JWT et mêmes rôles : le secret est partagé **hors dépôt**, jamais dans Git.
- Les autres services référencent un étudiant par `student_id`, qui est la valeur `sub` du token.
- Pour ajouter un service : l'ajouter à `SERVICES` et `ROUTES` dans `services/api-gateway/main.py`
  (avec son préfixe), à `docker-compose.yml`, et exposer un `GET /health`. Il apparaît alors
  automatiquement dans la page « État des services ».
- Les contrats générés par FastAPI sont exportés dans [`docs/openapi/`](docs/openapi) (un fichier JSON par service).

---

<p align="center"><sub>ISI · 3 IDL · Module Développement Orienté Service · Farah Ghazouani, Siwar Mrayhi, Safa Douma</sub></p>
