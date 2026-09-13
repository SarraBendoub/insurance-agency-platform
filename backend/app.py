from flask import Flask, request, jsonify
from flask_cors import CORS
import sqlite3
import uuid
import os
import sys
import datetime
import hashlib
import threading

from chatbot_engine import MoteurChatbot, detecter_type_reclamation

# Sous Windows la sortie bascule en cp1252 dès qu'elle est redirigée vers un
# fichier : les print() contenant des emojis feraient alors planter le serveur
# au démarrage (UnicodeEncodeError).
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

app = Flask(__name__)
CORS(app)  # Active CORS pour toutes les routes

# Chemin absolu de la base : l'application fonctionne quel que soit le
# répertoire depuis lequel on lance `python app.py`.
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reclamations.db")

# === Initialisation de la base ===
def init_db(force=False):
    """Crée les tables manquantes. force=True repart d'une base vierge."""

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    if force:
        for table in ("discussions", "conversations", "reclamations", "utilisateurs"):
            cur.execute("DROP TABLE IF EXISTS " + table)

    # Table des réclamations
    cur.execute("""
    CREATE TABLE IF NOT EXISTS reclamations (
        id TEXT PRIMARY KEY,
        type_reclamation TEXT,
        nom TEXT,
        prenom TEXT,
        email TEXT,
        telephone TEXT,
        description TEXT,
        priorite TEXT,
        statut TEXT,
        date_creation TEXT
    )
    """)
    
    # Table des utilisateurs
    cur.execute("""
    CREATE TABLE IF NOT EXISTS utilisateurs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        nom TEXT NOT NULL,
        prenom TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        role TEXT DEFAULT 'client',
        date_creation TEXT,
        actif INTEGER DEFAULT 1
    )
    """)
    
    # Table des discussions (améliorée)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS discussions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        reclamation_id TEXT NOT NULL,
        auteur_id INTEGER,
        auteur_nom TEXT NOT NULL,
        auteur_role TEXT DEFAULT 'client',
        message TEXT NOT NULL,
        timestamp TEXT NOT NULL,
        lu INTEGER DEFAULT 0,
        FOREIGN KEY (reclamation_id) REFERENCES reclamations(id),
        FOREIGN KEY (auteur_id) REFERENCES utilisateurs(id)
    )
    """)
    
    # Table des conversations chatbot (conservée)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS conversations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        message TEXT NOT NULL,
        response TEXT NOT NULL,
        timestamp TEXT NOT NULL
    )
    """)
    
    # Insérer les utilisateurs par défaut s'ils n'existent pas
    cur.execute("SELECT COUNT(*) FROM utilisateurs")
    if cur.fetchone()[0] == 0:
        default_users = [
            ('user', hash_password('pass'), 'Dupont', 'Jean', 'jean.dupont@email.com', 'client'),
            ('admin', hash_password('admin'), 'Madame', 'Manel', 'madame.manel@admin.com', 'admin'),
            ('agent', hash_password('agent'), 'Durand', 'Paul', 'paul.durand@support.com', 'agent')
        ]
        
        for username, password_hash, nom, prenom, email, role in default_users:
            cur.execute("""
                INSERT INTO utilisateurs (username, password_hash, nom, prenom, email, role, date_creation)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (username, password_hash, nom, prenom, email, role, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    
    conn.commit()
    conn.close()
    print("✅ Base de données initialisée avec tables utilisateurs, réclamations, discussions et conversations")

# === Fonctions utilitaires ===
def hash_password(password):
    """Hash un mot de passe avec SHA-256"""
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(password, password_hash):
    """Vérifie un mot de passe"""
    return hash_password(password) == password_hash

def get_user_by_credentials(username, password):
    """Récupère un utilisateur par ses identifiants"""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT * FROM utilisateurs WHERE username = ? AND actif = 1", (username,))
    user = cur.fetchone()
    conn.close()
    
    if user and verify_password(password, user[2]):  # user[2] est password_hash
        return {
            'id': user[0],
            'username': user[1],
            'nom': user[3],
            'prenom': user[4],
            'email': user[5],
            'role': user[6]
        }
    return None

def get_user_by_id(user_id):
    """Récupère un utilisateur par son ID"""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT * FROM utilisateurs WHERE id = ? AND actif = 1", (user_id,))
    user = cur.fetchone()
    conn.close()
    
    if user:
        return {
            'id': user[0],
            'username': user[1],
            'nom': user[3],
            'prenom': user[4],
            'email': user[5],
            'role': user[6]
        }
    return None

def user_exists(username, email):
    """Vérifie si un utilisateur existe déjà"""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM utilisateurs WHERE username = ? OR email = ?", (username, email))
    count = cur.fetchone()[0]
    conn.close()
    return count > 0

# === Classification : moteur de règles français + IA optionnelle ===
#
# Le moteur de règles (chatbot_engine) répond instantanément et comprend le
# français. Le modèle Transformers `bart-large-mnli` reste disponible mais :
#   - il n'est PLUS chargé au démarrage (1,6 Go téléchargés + ~30 s d'attente),
#   - il est chargé en arrière-plan uniquement si CHATBOT_IA=1,
#   - il ne sert que d'arbitre quand les règles hésitent.
#
#   Windows :  set CHATBOT_IA=1 && python app.py
#   Linux   :  CHATBOT_IA=1 python app.py

classifier = None
IA_ACTIVEE = os.environ.get("CHATBOT_IA", "0") == "1"


def _charger_modele_ia():
    """Chargement du modèle Transformers, hors du thread principal."""
    global classifier
    try:
        from transformers import pipeline
        classifier = pipeline("zero-shot-classification",
                              model="facebook/bart-large-mnli")
        print("✅ Modèle Transformers chargé (arbitre de classification)")
    except Exception as e:
        print(f"⚠️ Modèle IA indisponible ({e}) — moteur de règles seul")


if IA_ACTIVEE:
    print("🤖 Chargement du modèle IA en arrière-plan...")
    threading.Thread(target=_charger_modele_ia, daemon=True).start()
else:
    print("⚡ Classification par moteur de règles français "
          "(CHATBOT_IA=1 pour ajouter Transformers)")


def classifieur_ia(message, etiquettes):
    """Arbitre optionnel, appelé seulement si les règles n'ont pas tranché."""
    if classifier is None:
        return None
    resultat = classifier(message, etiquettes)
    return resultat['labels'][0] if resultat['scores'][0] >= 0.7 else None


def detect_intention(message: str) -> str:
    """Type d'une réclamation : Sinistre, Remboursement, Assistance,
    Problème de contrat ou Général."""
    if not message:
        return "Général"
    return detecter_type_reclamation(message, classifieur_ia)

# === Fonctions de gestion des discussions ===
def ajouter_discussion(reclamation_id, auteur_id, auteur_nom, auteur_role, message):
    """Ajoute un message à la discussion d'une réclamation"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        cur.execute("""
            INSERT INTO discussions (reclamation_id, auteur_id, auteur_nom, auteur_role, message, timestamp)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (reclamation_id, auteur_id, auteur_nom, auteur_role, message, timestamp))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"❌ Erreur ajout discussion: {e}")
        return False

def get_discussions(reclamation_id):
    """Récupère toutes les discussions d'une réclamation"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        
        cur.execute("""
            SELECT id, auteur_nom, auteur_role, message, timestamp, lu
            FROM discussions 
            WHERE reclamation_id = ? 
            ORDER BY timestamp ASC
        """, (reclamation_id,))
        
        discussions = cur.fetchall()
        conn.close()
        
        return [{
            "id": d[0],
            "auteur_nom": d[1],
            "auteur_role": d[2],
            "message": d[3],
            "timestamp": d[4],
            "lu": bool(d[5])
        } for d in discussions]
    except Exception as e:
        print(f"❌ Erreur récupération discussions: {e}")
        return []

def marquer_discussion_lue(discussion_id):
    """Marque une discussion comme lue"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("UPDATE discussions SET lu = 1 WHERE id = ?", (discussion_id,))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"❌ Erreur marquage lu: {e}")
        return False

def compter_discussions_non_lues(reclamation_id, role_exclus=None):
    """Compte les discussions non lues pour une réclamation (optionnellement exclut un rôle)"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        
        if role_exclus:
            cur.execute("""
                SELECT COUNT(*) FROM discussions 
                WHERE reclamation_id = ? AND lu = 0 AND auteur_role != ?
            """, (reclamation_id, role_exclus))
        else:
            cur.execute("""
                SELECT COUNT(*) FROM discussions 
                WHERE reclamation_id = ? AND lu = 0
            """, (reclamation_id,))
        
        count = cur.fetchone()[0]
        conn.close()
        return count
    except Exception as e:
        print(f"❌ Erreur comptage non lues: {e}")
        return 0

# === Gestion des conversations chatbot (conservée) ===
def save_conversation(session_id, message, response):
    """Sauvegarde une conversation dans la base de données"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        cur.execute("""
            INSERT INTO conversations (session_id, message, response, timestamp)
            VALUES (?, ?, ?, ?)
        """, (session_id, message, response, timestamp))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"❌ Erreur sauvegarde conversation: {e}")
        return False

def get_conversation_history(session_id, limit=10):
    """Récupère l'historique des conversations pour une session"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        
        cur.execute("""
            SELECT message, response, timestamp 
            FROM conversations 
            WHERE session_id = ? 
            ORDER BY timestamp DESC 
            LIMIT ?
        """, (session_id, limit))
        
        history = cur.fetchall()
        conn.close()
        
        return [{"message": h[0], "response": h[1], "timestamp": h[2]} for h in reversed(history)]
    except Exception as e:
        print(f"❌ Erreur récupération historique: {e}")
        return []

# === Branchement du moteur conversationnel sur la base ===

# Colonnes de `reclamations` dans l'ordre logique : on les nomme explicitement
# car l'ordre physique de la table diffère selon la façon dont elle a été créée.
COLONNES_RECLAMATION = ("id, type_reclamation, nom, prenom, email, telephone, "
                        "description, priorite, statut, date_creation")


def _ligne_vers_reclamation(ligne):
    """Transforme une ligne SQL (ordre COLONNES_RECLAMATION) en dictionnaire."""
    if not ligne:
        return None
    try:
        date_affichee = datetime.datetime.strptime(
            ligne[9], "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y")
    except (ValueError, TypeError):
        date_affichee = ligne[9] or ""
    return {
        "id": ligne[0],
        "type_reclamation": ligne[1],
        "typeReclamation": ligne[1],
        "nom": ligne[2],
        "prenom": ligne[3],
        "email": ligne[4],
        "telephone": ligne[5],
        "description": ligne[6],
        "priorite": ligne[7],
        "statut": ligne[8],
        "date_creation": date_affichee,
        "dateCreation": date_affichee,
    }


def chercher_reclamation(ticket_id):
    """Récupère une réclamation par son numéro (pour le suivi via le chat)."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("SELECT %s FROM reclamations WHERE id = ? COLLATE NOCASE"
                    % COLONNES_RECLAMATION, (ticket_id,))
        ligne = cur.fetchone()
        conn.close()
        return _ligne_vers_reclamation(ligne)
    except Exception as e:
        print(f"❌ Erreur recherche réclamation: {e}")
        return None


def enregistrer_reclamation(donnees):
    """Crée une réclamation en base. Utilisé par le chatbot ET par le
    formulaire ; renvoie le numéro de ticket ou None."""
    try:
        ticket_id = 'REC' + str(uuid.uuid4())[:8].upper()
        date_creation = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO reclamations (id, type_reclamation, nom, prenom, email,
                                      telephone, description, priorite, statut,
                                      date_creation)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (ticket_id,
              donnees.get('type_reclamation') or detect_intention(donnees.get('description', '')),
              donnees.get('nom', ''), donnees.get('prenom', ''),
              donnees.get('email', ''), donnees.get('telephone', ''),
              donnees.get('description', ''),
              donnees.get('priorite', 'Normale'),
              "En attente", date_creation))
        conn.commit()
        conn.close()

        # Le message initial ouvre le fil de discussion du dossier
        auteur = f"{donnees.get('prenom', '')} {donnees.get('nom', '')}".strip()
        ajouter_discussion(ticket_id, None, auteur or "Client", 'client',
                           donnees.get('description', ''))
        return ticket_id
    except Exception as e:
        print(f"❌ Erreur création réclamation: {e}")
        return None


# Instance unique du chatbot : elle conserve l'état des conversations
moteur_chatbot = MoteurChatbot(
    creer_ticket=enregistrer_reclamation,
    chercher_ticket=chercher_reclamation,
    classifieur_ia=classifieur_ia,
)


# === Routes API ===

@app.route('/', methods=['GET'])
def home():
    return jsonify({
        "message": "API de gestion des réclamations avec discussions et authentification",
        "status": "running",
        "endpoints": [
            "/api/health",
            "/api/auth/login (POST)",
            "/api/auth/register (POST)",
            "/api/reclamations (GET, POST)",
            "/api/reclamations/<id> (PUT)",
            "/api/discussions/<reclamation_id> (GET, POST)",
            "/api/discussions/mark-read/<discussion_id> (PUT)",
            "/api/reclamations/<id> (GET, PUT)",
            "/api/chatbot (POST)",
            "/api/chatbot/accueil (POST)",
            "/api/chatbot/reset (POST)",
            "/api/conversation/<session_id> (GET)"
        ]
    })

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({"status": "OK", "message": "API is running"})

# === Routes d'authentification ===

@app.route('/api/auth/login', methods=['POST'])
def login():
    try:
        data = request.json
        if not data or 'username' not in data or 'password' not in data:
            return jsonify({"error": "Username et password requis"}), 400
        
        user = get_user_by_credentials(data['username'], data['password'])
        if user:
            print(f"✅ Connexion réussie: {user['username']} ({user['role']})")
            return jsonify({
                "message": "Connexion réussie",
                "user": user
            })
        else:
            print(f"❌ Échec de connexion pour: {data['username']}")
            return jsonify({"error": "Identifiants incorrects"}), 401
            
    except Exception as e:
        print(f"❌ Erreur login: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/auth/register', methods=['POST'])
def register():
    try:
        data = request.json
        if not data:
            return jsonify({"error": "Aucune donnée reçue"}), 400
        
        # Vérification des champs obligatoires
        required_fields = ['username', 'password', 'nom', 'prenom', 'email']
        for field in required_fields:
            if field not in data or not data[field].strip():
                return jsonify({"error": f"Le champ '{field}' est obligatoire"}), 400
        
        # Vérifier si l'utilisateur existe déjà
        if user_exists(data['username'], data['email']):
            return jsonify({"error": "Un utilisateur avec ce nom d'utilisateur ou email existe déjà"}), 409
        
        # Créer le nouvel utilisateur
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        
        user_data = (
            data['username'],
            hash_password(data['password']),
            data['nom'],
            data['prenom'],
            data['email'],
            'client',  # Rôle par défaut
            datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
        
        cur.execute("""
            INSERT INTO utilisateurs (username, password_hash, nom, prenom, email, role, date_creation)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, user_data)
        
        conn.commit()
        user_id = cur.lastrowid
        conn.close()
        
        print(f"✅ Nouveau utilisateur créé: {data['username']} (ID: {user_id})")
        
        return jsonify({
            "message": "Compte créé avec succès",
            "user_id": user_id,
            "username": data['username']
        }), 201
        
    except sqlite3.IntegrityError as e:
        print(f"❌ Erreur intégrité BD: {e}")
        return jsonify({"error": "Un utilisateur avec ces informations existe déjà"}), 409
    except Exception as e:
        print(f"❌ Erreur inscription: {e}")
        return jsonify({"error": str(e)}), 500

# === Routes réclamations ===

@app.route('/api/reclamations', methods=['POST'])
def creer_reclamation():
    try:
        data = request.json
        if not data:
            return jsonify({"error": "Aucune donnée reçue"}), 400
            
        # Vérification des champs obligatoires
        required_fields = ['nom', 'prenom', 'email', 'description']
        for field in required_fields:
            if field not in data or not data[field].strip():
                return jsonify({"error": f"Le champ '{field}' est obligatoire"}), 400
        
        # Même chemin d'enregistrement que le chatbot : une seule logique
        type_reclamation = detect_intention(data.get('description', ''))
        ticket_id = enregistrer_reclamation({
            'type_reclamation': type_reclamation,
            'nom': data['nom'],
            'prenom': data['prenom'],
            'email': data['email'],
            'telephone': data.get('telephone', ''),
            'description': data['description'],
            'priorite': data.get('priorite', 'Normale'),
        })
        if not ticket_id:
            return jsonify({"error": "Enregistrement impossible"}), 500

        print(f"✅ Réclamation créée: {ticket_id} - {type_reclamation}")

        return jsonify({
            "message": "Réclamation créée avec succès",
            "ticket_id": ticket_id,
            "date_creation": datetime.datetime.now().strftime("%d/%m/%Y"),
            "type_reclamation": type_reclamation
        }), 201

    except Exception as e:
        print(f"❌ Erreur création réclamation: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/reclamations', methods=['GET'])
def get_reclamations():
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        # Colonnes nommées explicitement : selon le script qui a créé la base,
        # `telephone` et `email` ne sont pas dans le même ordre physique, et un
        # SELECT * les intervertissait dans le dashboard.
        cur.execute("SELECT %s FROM reclamations ORDER BY date_creation DESC"
                    % COLONNES_RECLAMATION)
        rows = cur.fetchall()
        conn.close()

        result = []
        for r in rows:
            reclamation = _ligne_vers_reclamation(r)
            reclamation["discussionsNonLues"] = compter_discussions_non_lues(r[0])
            result.append(reclamation)

        print(f"✅ {len(result)} réclamations chargées")
        return jsonify(result)

    except Exception as e:
        print(f"❌ Erreur chargement réclamations: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/reclamations/<ticket_id>', methods=['GET'])
def get_reclamation(ticket_id):
    """Détail d'une réclamation (utilisé pour le suivi de dossier)."""
    reclamation = chercher_reclamation(ticket_id)
    if not reclamation:
        return jsonify({"error": "Réclamation non trouvée"}), 404
    return jsonify(reclamation)


@app.route('/api/reclamations/<ticket_id>', methods=['PUT'])
def update_reclamation(ticket_id):
    try:
        data = request.json
        if not data or 'statut' not in data:
            return jsonify({"error": "Le champ 'statut' est requis"}), 400

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("UPDATE reclamations SET statut = ? WHERE id = ?", (data['statut'], ticket_id))
        
        if cur.rowcount == 0:
            conn.close()
            return jsonify({"error": "Réclamation non trouvée"}), 404
            
        conn.commit()
        conn.close()

        # Ajouter un message automatique dans la discussion si fourni
        if 'user_id' in data and 'message_statut' in data:
            user = get_user_by_id(data['user_id'])
            if user:
                auteur_nom = f"{user['prenom']} {user['nom']}"
                message = data.get('message_statut', f"Statut modifié vers: {data['statut']}")
                ajouter_discussion(ticket_id, user['id'], auteur_nom, user['role'], message)

        print(f"✅ Statut mis à jour: {ticket_id} -> {data['statut']}")
        return jsonify({"message": "Statut mis à jour avec succès"})

    except Exception as e:
        print(f"❌ Erreur mise à jour: {e}")
        return jsonify({"error": str(e)}), 500

# === Routes discussions (nouvelles) ===

@app.route('/api/discussions/<reclamation_id>', methods=['GET'])
def get_discussions_route(reclamation_id):
    """Récupère toutes les discussions d'une réclamation"""
    try:
        discussions = get_discussions(reclamation_id)
        return jsonify({"discussions": discussions})
    except Exception as e:
        print(f"❌ Erreur récupération discussions: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/discussions/<reclamation_id>', methods=['POST'])
def add_discussion(reclamation_id):
    """Ajoute un nouveau message à la discussion"""
    try:
        data = request.json
        if not data:
            return jsonify({"error": "Aucune donnée reçue"}), 400
        
        required_fields = ['user_id', 'message']
        for field in required_fields:
            if field not in data or not str(data[field]).strip():
                return jsonify({"error": f"Le champ '{field}' est obligatoire"}), 400
        
        # Récupérer l'utilisateur
        user = get_user_by_id(data['user_id'])
        if not user:
            return jsonify({"error": "Utilisateur non trouvé"}), 404
        
        # Vérifier que la réclamation existe
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM reclamations WHERE id = ?", (reclamation_id,))
        if cur.fetchone()[0] == 0:
            conn.close()
            return jsonify({"error": "Réclamation non trouvée"}), 404
        conn.close()
        
        # Ajouter le message
        auteur_nom = f"{user['prenom']} {user['nom']}"
        if ajouter_discussion(reclamation_id, user['id'], auteur_nom, user['role'], data['message']):
            print(f"✅ Discussion ajoutée: {reclamation_id} par {auteur_nom}")
            return jsonify({"message": "Message ajouté avec succès"}), 201
        else:
            return jsonify({"error": "Erreur lors de l'ajout du message"}), 500
            
    except Exception as e:
        print(f"❌ Erreur ajout discussion: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/discussions/mark-read/<int:discussion_id>', methods=['PUT'])
def mark_discussion_read(discussion_id):
    """Marque une discussion comme lue"""
    try:
        if marquer_discussion_lue(discussion_id):
            return jsonify({"message": "Discussion marquée comme lue"})
        else:
            return jsonify({"error": "Erreur lors du marquage"}), 500
    except Exception as e:
        print(f"❌ Erreur marquage lecture: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/discussions/count-unread/<reclamation_id>', methods=['GET'])
def count_unread_discussions(reclamation_id):
    """Compte les discussions non lues pour une réclamation"""
    try:
        # Optionnellement exclure un rôle des comptages
        role_exclus = request.args.get('exclude_role')
        count = compter_discussions_non_lues(reclamation_id, role_exclus)
        return jsonify({"count": count})
    except Exception as e:
        print(f"❌ Erreur comptage non lues: {e}")
        return jsonify({"error": str(e)}), 500

# === Routes chatbot (conservées et améliorées) ===

@app.route('/api/chatbot', methods=['POST'])
def chatbot_response():
    """Un tour de dialogue.

    Attend {message, session_id, user}. `session_id` est indispensable :
    c'est lui qui permet au bot de se souvenir de l'étape en cours (le
    front en génère un et le conserve). `user` est facultatif : si le
    client est connecté, ses coordonnées ne lui sont pas redemandées.
    """
    try:
        data = request.json or {}
        message = (data.get('message') or '').strip()
        session_id = data.get('session_id') or str(uuid.uuid4())
        utilisateur = data.get('user') if isinstance(data.get('user'), dict) else None

        reponse = moteur_chatbot.traiter(session_id, message, utilisateur)
        reponse['session_id'] = session_id

        if message:
            save_conversation(session_id, message, reponse['response'])
            print(f"💬 Chatbot [{session_id[:8]}] {reponse['intention']} "
                  f"← {message[:60]}")
        return jsonify(reponse)

    except Exception as e:
        print(f"❌ Erreur chatbot: {e}")
        return jsonify({
            "response": "Désolé, je rencontre un problème technique. "
                        "Pouvez-vous réessayer ?",
            "intention": "erreur",
            "etape": "idle",
            "suggestions": [],
        }), 500


@app.route('/api/chatbot/accueil', methods=['POST'])
def chatbot_accueil():
    """Message d'accueil, personnalisé si le client est connecté."""
    data = request.json or {}
    utilisateur = data.get('user') if isinstance(data.get('user'), dict) else None
    return jsonify(moteur_chatbot.message_accueil(utilisateur))


@app.route('/api/chatbot/reset', methods=['POST'])
def chatbot_reset():
    """Repart de zéro : oublie l'étape en cours et les données collectées."""
    data = request.json or {}
    session_id = data.get('session_id')
    if not session_id:
        return jsonify({"error": "session_id requis"}), 400
    reponse = moteur_chatbot.reinitialiser(session_id)
    reponse['session_id'] = session_id
    return jsonify(reponse)

@app.route('/api/conversation/<session_id>', methods=['GET'])
def get_conversation(session_id):
    """Récupère l'historique d'une conversation"""
    try:
        history = get_conversation_history(session_id)
        return jsonify({"history": history})
    except Exception as e:
        print(f"❌ Erreur récupération conversation: {e}")
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    print("🚀 Initialisation du serveur Flask avec discussions, authentification et chatbot IA...")
    init_db()
    print("🌐 Serveur Flask démarré sur http://localhost:5000")
    print("📋 Endpoints disponibles:")
    print("   - GET  / (page d'accueil)")
    print("   - GET  /api/health (test de santé)")
    print("   - POST /api/auth/login (connexion)")
    print("   - POST /api/auth/register (inscription)")
    print("   - POST /api/reclamations (créer)")
    print("   - GET  /api/reclamations (lister)")
    print("   - PUT  /api/reclamations/<id> (modifier)")
    print("   - GET  /api/discussions/<reclamation_id> (voir discussions)")
    print("   - POST /api/discussions/<reclamation_id> (ajouter message)")
    print("   - PUT  /api/discussions/mark-read/<discussion_id> (marquer lu)")
    print("   - GET  /api/discussions/count-unread/<reclamation_id> (compter non lues)")
    print("   - GET  /api/reclamations/<id> (detail / suivi)")
    print("   - POST /api/chatbot (dialogue)")
    print("   - POST /api/chatbot/accueil (message d'accueil)")
    print("   - POST /api/chatbot/reset (nouvelle conversation)")
    print("   - GET  /api/conversation/<session_id> (historique)")
    app.run(debug=True, port=5000, host='0.0.0.0')