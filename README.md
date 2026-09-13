# Site et plateforme de gestion des sinistres d'une agence d'assurance

Deux choses dans un même projet : le **site public** de l'agence, et l'**application de gestion
des sinistres** qui vit derrière, sur une API **Python / Flask** avec **SQLite**. Les demandes
arrivent en texte libre : un assistant conversationnel les comprend en français, ouvre le dossier,
collecte les informations manquantes puis renvoie un **numéro de suivi** que le client peut
réutiliser.

---

## Aperçu

| Le site public de l'agence | L'assistant comprend et classe la demande |
|---|---|
| ![Page d'accueil du site de l'agence](docs/screenshots/site.jpg) | ![L'assistant répond à une question puis classe un sinistre](docs/screenshots/assistant.png) |

| La déclaration créée depuis la conversation | Le back-office de l'agence |
|---|---|
| ![Sinistre déclaré avec son numéro de suivi](docs/screenshots/ticket.png) | ![Liste des sinistres avec priorité et statut](docs/screenshots/dashboard.png) |

---

## Ce que contient le projet

**Le site public** (`frontend/index.html`)

Une page unique d'environ 30 000 pixels, articulée en 13 sections : accueil, chiffres clés,
galerie, présentation de l'agence, équipe, distinctions, partenaires, contact et carte, plus une
section par produit (auto, santé, habitation, vie, loisirs).

**L'espace client** (`frontend/reclamation.html`)

- dialoguer avec l'assistant : poser une question, déclarer un sinistre, suivre un dossier
- créer un compte, se connecter, échanger des messages sur un dossier ouvert

**Côté agence**

- back-office listant tous les dossiers avec leur type, leur priorité et leur statut
- filtrage et recherche, changement de statut, fil de discussion par dossier

**Classification des demandes**

Chaque message est rangé dans l'une des quatre catégories métier : `sinistre`, `remboursement`,
`problème de contrat`, `assistance routière`. La détection repose sur un moteur de règles écrit
pour le français, tolérant aux accents manquants et aux fautes de frappe, qui répond en moins de
50 ms sans aucun appel réseau. Une classification *zero-shot* (`facebook/bart-large-mnli`) reste
disponible en arbitre optionnel quand les règles hésitent. Ce choix se justifie par des catégories
mouvantes et l'absence de jeu de données annoté pour réentraîner un modèle.

---

## Architecture

```
insurance-agency-platform/
├── backend/
│   ├── app.py              API Flask : 16 routes, authentification, dossiers, discussions
│   ├── chatbot_engine.py   moteur de dialogue : compréhension du français, FAQ, machine à états
│   ├── chat.py             script d'essai du classifieur en ligne de commande
│   ├── init_database.py    création ou réinitialisation de la base
│   ├── test_chatbot.py     tests du moteur de dialogue
│   └── reclamations.db     base SQLite de démonstration
├── frontend/
│   ├── index.html          site public de l'agence
│   ├── reclamation.html    espace client, assistant et back-office
│   ├── css/ · js/ · img/ · media/
└── docs/
    └── CHATBOT.md          documentation technique de l'assistant
```

Le frontend est constitué de fichiers statiques : il n'est pas servi par Flask, il appelle l'API
en HTTP depuis le navigateur. Quatre tables SQLite : `reclamations`, `utilisateurs`, `discussions`
et `conversations`.

---

## Démarrage

**1. L'API**

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r ../requirements.txt
python app.py
```

Le serveur écoute sur `http://localhost:5000`. La base est créée au premier démarrage si elle
n'existe pas, avec trois comptes de démonstration.

Pour activer l'arbitre zero-shot, qui télécharge environ 1,6 Go au premier lancement :

```bash
set CHATBOT_IA=1 && python app.py
```

**2. Le site**

Ouvrir `frontend/index.html` dans le navigateur. L'espace client et le back-office se trouvent
dans `frontend/reclamation.html`.

**3. Les tests du moteur de dialogue**

```bash
cd backend
python test_chatbot.py
```

---

## API

| Méthode | Route | Rôle |
|---|---|---|
| POST | `/api/auth/login` · `/api/auth/register` | connexion et création de compte |
| GET · POST | `/api/reclamations` | lister et créer des dossiers |
| GET · PUT | `/api/reclamations/<ticket_id>` | consulter et modifier un dossier |
| GET · POST | `/api/discussions/<reclamation_id>` | fil de discussion d'un dossier |
| POST | `/api/chatbot` | dialogue, avec `session_id` obligatoire |
| POST | `/api/chatbot/accueil` · `/api/chatbot/reset` | message d'accueil, nouvelle conversation |
| GET | `/api/conversation/<session_id>` | historique d'une conversation |
| GET | `/api/health` | test de disponibilité |

Le détail des formats de requête et de réponse est dans [docs/CHATBOT.md](docs/CHATBOT.md).

---

## Comptes de démonstration

| Identifiant | Mot de passe | Rôle |
|---|---|---|
| `user` | `pass` | client |
| `admin` | `admin` | administration de l'agence |
| `agent` | `agent` | agent |

Ces comptes sont recréés automatiquement si la table `utilisateurs` est vide.

---

## Limites connues

- Les mots de passe sont hachés en SHA-256 sans sel, et il n'y a ni session ni jeton signé.
  C'est suffisant pour une démonstration, à remplacer par bcrypt ou argon2 et un jeton JWT pour
  un usage réel.
- CORS est ouvert à toutes les origines, ce qui convient à un usage local uniquement.
- Les versions des dépendances ne sont pas figées. À faire avec `pip freeze` depuis un
  environnement propre.
- La section « partenaires » de `index.html` est incomplète : cinq logos sont référencés sans
  être présents (`cloudtech-logo.png`, `dataanalytics-logo.png`, `globalbiz-logo.png`,
  `mobilefirst-logo.png`, `securenet-logo.png`) et deux balises portent un chemin tronqué
  (`src="i"`). Ces emplacements restent vides à l'affichage.
- Le modèle zero-shot est entraîné en anglais, d'où son rôle de simple arbitre derrière le moteur
  de règles français.

---

## Contexte

Projet réalisé pendant un stage de développement full stack en agence d'assurance,
de juin à août 2025.

**Stack** : Python · Flask · SQLite · Transformers · HTML / CSS / JavaScript · Bootstrap
