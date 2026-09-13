# Assistant conversationnel — documentation technique

L'assistant du site (onglet **Chat Support**) ne se contente plus de classer un
message : il tient une conversation, répond aux questions courantes et
**enregistre réellement une réclamation** en base de données.

---

## 1. Architecture

```
Navigateur                        Serveur Flask                  SQLite
──────────                        ─────────────                  ──────
reclamation.html   ──POST──▶  /api/chatbot          ──▶  chatbot_engine.py
reclamation.js       {message,        │                   (moteur de dialogue)
  · session_id        session_id,     │                          │
  · historique        user}           │                          ▼
  · suggestions                       └────────────────▶  reclamations.db
  · progression                                          + discussions
```

| Fichier | Rôle |
|---|---|
| `chatbot_engine.py` | **Toute l'intelligence** : compréhension du français, FAQ, machine à états. Aucune dépendance externe. |
| `app.py` | Expose le moteur en HTTP et le relie à la base. |
| `reclamation.js` | Interface de chat (section « ASSISTANT CONVERSATIONNEL »). |
| `test_chatbot.py` | Tests du moteur — `python test_chatbot.py`. |

---

## 2. Ce que sait faire l'assistant

1. **Répondre aux questions fréquentes** — horaires, adresse, contacts, déclaration
   d'un sinistre, pièces à fournir, délais d'indemnisation, attestation,
   résiliation, devis, produits, assistance routière, franchise, cotisations,
   expertise. (14 fiches dans `BASE_CONNAISSANCES`.)
2. **Ouvrir une réclamation** en dialoguant : il détecte le problème, propose
   d'ouvrir un dossier, demande les précisions puis les coordonnées manquantes,
   valide chaque saisie, affiche un récapitulatif, puis enregistre et renvoie un
   **numéro de suivi**.
3. **Suivre un dossier** : « où en est REC1A2B3C4D ? » renvoie le statut, le type,
   la priorité et la date.
4. **Reconnaître la politesse**, orienter vers un conseiller, et annuler la
   procédure à tout moment (« annuler »).

---

## 3. Comment le message est compris

L'ordre d'aiguillage (`MoteurChatbot._nouveau_sujet`) départage les cas ambigus :

| # | Test | Exemple |
|---|---|---|
| 1 | Numéro de dossier détecté | `REC1A2B3C4D` |
| 2 | Demande de suivi | « où en est mon dossier ? » |
| 3 | Politesse / aide / conseiller | « bonjour », « un conseiller » |
| 4 | **Question** + FAQ | « comment déclarer un sinistre ? » |
| 5 | Demande explicite de dossier | « je veux faire une réclamation » |
| 6 | FAQ quasi exacte, **sans grief** | « je veux résilier mon contrat » |
| 7 | Situation personnelle + problème | « j'ai eu un accident hier » |
| 8 | FAQ | « délai de remboursement » |
| 9-10 | Problème identifié, ou long récit personnel | filet de sécurité |
| 11 | Incompris → reformulation, puis orientation | |

Trois notions font la différence entre **informer** et **ouvrir un dossier** :

- `est_une_question()` — « comment… ? », « quel… ? », « ? »
- `demande_une_procedure()` — « je veux… », « je voudrais… »
- `exprime_un_grief()` — « toujours pas », « deux fois », « inadmissible »…

Le texte est normalisé (minuscules, accents et ponctuation retirés) : le moteur
comprend « réclamation » comme « reclamation ». La FAQ tolère les fautes de
frappe grâce à un score combinant recouvrement de mots (Dice) et `difflib`.

---

## 4. Le modèle Transformers est devenu facultatif

`facebook/bart-large-mnli` (1,6 Go, entraîné en **anglais**) était chargé au
démarrage : plusieurs dizaines de secondes d'attente et 1 à 3 s par message.

Désormais le moteur de règles français répond en **moins de 50 ms** et le modèle
n'est chargé que sur demande, en arrière-plan, comme simple **arbitre** quand les
règles hésitent sur la catégorie :

```bash
set CHATBOT_IA=1 && python app.py
```

Sans cette variable, aucun téléchargement, aucune attente.

---

## 5. API

| Méthode | Route | Corps | Réponse |
|---|---|---|---|
| POST | `/api/chatbot` | `{message, session_id, user}` | `{response, intention, etape, suggestions, progression, ticket}` |
| POST | `/api/chatbot/accueil` | `{user}` | message d'accueil personnalisé |
| POST | `/api/chatbot/reset` | `{session_id}` | repart d'une conversation vierge |
| GET | `/api/reclamations/<id>` | — | détail d'un dossier |

`session_id` est **indispensable** : c'est lui qui permet au serveur de se
souvenir de l'étape en cours. Le front en génère un et le conserve dans
`sessionStorage`.

`user` est facultatif : si le client est connecté, ses nom, prénom et email ne
lui sont pas redemandés (le parcours passe de 6 questions à 2).

---

## 6. Enrichir l'assistant

- **Nouvelle question fréquente** → ajouter une fiche dans `BASE_CONNAISSANCES`
  (`questions` : plusieurs formulations ; `bonus` : mots décisifs).
- **Nouveau vocabulaire** → compléter `TYPES_RECLAMATION` ou `INTENTIONS`
  (expression, poids). Le seuil de déclenchement est 3.
- **Nouvelle information à collecter** → ajouter l'étape dans `ETAPES_COLLECTE`,
  `CHAMP_PAR_ETAPE` et la question dans `_demander()`.

Après toute modification : `python test_chatbot.py`.
