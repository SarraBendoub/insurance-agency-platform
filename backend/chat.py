import sqlite3
import uuid
from transformers import pipeline
from datetime import datetime

# === Configuration de la base de données ===
DB_PATH = "reclamations.db"

# === Structure de la table ===
TABLE_SCHEMA = """
CREATE TABLE IF NOT EXISTS reclamations (
    id TEXT PRIMARY KEY,
    type_reclamation TEXT,
    nom TEXT,
    prenom TEXT,
    telephone TEXT,
    email TEXT,
    description TEXT,
    priorite TEXT,
    statut TEXT,
    date_creation DATETIME DEFAULT CURRENT_TIMESTAMP
)
"""

# === Réinitialisation de la base ===
def reset_db():
    """Supprime et recrée la base de données"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("DROP TABLE IF EXISTS reclamations")
        conn.commit()
        conn.close()
        print("✅ Base de données réinitialisée avec succès!")
        return True
    except Exception as e:
        print(f"❌ Erreur lors de la réinitialisation: {e}")
        return False

# === Vérification de la structure de la table ===
def check_table_structure():
    """Vérifie que la table a la bonne structure"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()

        # Vérifier si la table existe
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='reclamations'")
        if not cur.fetchone():
            return False

        # Vérifier les colonnes
        cur.execute("PRAGMA table_info(reclamations)")
        columns = [column[1] for column in cur.fetchall()]
        required_columns = ['id', 'type_reclamation', 'nom', 'prenom', 'telephone', 'email', 'description', 'priorite', 'statut', 'date_creation']

        conn.close()
        return all(col in columns for col in required_columns)

    except Exception as e:
        print(f"❌ Erreur lors de la vérification de la structure: {e}")
        return False

# === Initialisation de la base ===
def init_db():
    """Initialise la structure de la base de données"""
    try:
        # Vérifier si la table a la bonne structure
        if check_table_structure():
            print("✅ Structure de la base de données correcte!")
            return True

        # Si la structure est incorrecte, réinitialiser
        print("🔄 Structure de la table incorrecte, réinitialisation...")
        if reset_db():
            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()
            cur.execute(TABLE_SCHEMA)
            conn.commit()
            conn.close()
            print("✅ Base de données initialisée avec succès!")
            return True
        else:
            return False

    except Exception as e:
        print(f"❌ Erreur lors de l'initialisation: {e}")
        return False

# === LLM zero-shot pour détecter l'intention ===
print("🤖 Chargement du modèle de classification...")
try:
    classifier = pipeline("zero-shot-classification", model="facebook/bart-large-mnli")
    print("✅ Modèle Transformers chargé avec succès!")
except Exception as e:
    print(f"⚠️ Erreur lors du chargement du modèle: {e}")
    print("🔄 Utilisation du mode de classification par mots-clés...")
    classifier = None

def detect_intention(message):
    """Détecte l'intention derrière un message en utilisant l'IA ou les mots-clés"""
    if classifier is None:
        # Classification basique par mots-clés si le modèle n'est pas disponible
        message_lower = message.lower()
        if any(word in message_lower for word in ['accident', 'sinistre', 'dégât', 'crash', 'collision', 'vol', 'incendie']):
            return "Sinistre"
        elif any(word in message_lower for word in ['remboursement', 'rembourser', 'argent', 'facture', 'paiement', 'coût']):
            return "Remboursement"
        elif any(word in message_lower for word in ['contrat', 'police', 'clause', 'avenant', 'résiliation']):
            return "Problème de contrat"
        elif any(word in message_lower for word in ['aide', 'assistance', 'support', 'question', 'information']):
            return "Assistance"
        else:
            return "Inconnue"

    try:
        candidate_labels = ["Sinistre", "Remboursement", "Assistance", "Problème de contrat"]
        result = classifier(message, candidate_labels)
        label = result['labels'][0]
        score = result['scores'][0]

        # Seuil augmenté pour éviter les faux positifs
        if score < 0.7:
            return "Inconnue"
        return label
    except Exception as e:
        print(f"❌ Erreur de classification: {e}")
        return "Inconnue"

# === Création d'une réclamation ===
def creer_reclamation(type_reclamation, nom, prenom, telephone, email, description, priorite="Normale"):
    """Crée une nouvelle réclamation dans la base de données"""
    try:
        # Vérifier que la base a la bonne structure
        if not check_table_structure():
            print("❌ Structure de la table incorrecte. Veuillez réinitialiser la base de données.")
            return None

        ticket_id = str(uuid.uuid4())[:8].upper()
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()

        cur.execute("""
            INSERT INTO reclamations (id, type_reclamation, nom, prenom, telephone, email, description, priorite, statut)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (ticket_id, type_reclamation, nom, prenom, telephone, email, description, priorite, "En attente"))

        conn.commit()
        conn.close()
        return ticket_id
    except Exception as e:
        print(f"❌ Erreur lors de la création de la réclamation: {e}")
        return None

# === Chatbot console ===
def chatbot():
    """Interface de chatbot pour créer une nouvelle réclamation"""
    print("\n" + "="*60)
    print("🤖 ASSISTANT IA - ASSURANCEPLUS")
    print("="*60)
    print("Bonjour ! Je suis votre assistant intelligent pour les réclamations.")
    print("Mon système d'IA analyse automatiquement votre problème.")
    print("="*60)

    # Étape 1 : Description du problème
    print("\n🔍 ANALYSE AUTOMATIQUE DU PROBLÈME")
    plainte = input("👉 Décrivez votre problème en détail :\n> ")

    print("\n🧠 Analyse en cours...")
    intention = detect_intention(plainte)

    if intention == "Inconnue":
        print("🤔 Mon IA n'a pas pu identifier le type exact de problème.")
        print("➡️ Pas de souci, je vais enregistrer votre réclamation comme 'Générale'.")
        intention = "Général"
    else:
        print(f"✨ Parfait ! Mon IA a identifié : **{intention}**")
        print(f"🎯 Confiance de l'analyse : Élevée")

    # Étape 2 : Collecte des informations personnelles
    print("\n📋 INFORMATIONS CLIENT")
    nom = input("🔹 Nom de famille : ")
    prenom = input("🔹 Prénom : ")
    telephone = input("🔹 Numéro de téléphone : ")
    email = input("🔹 Adresse email : ")

    # Étape 3 : Priorité
    print("\n⚡ NIVEAU DE PRIORITÉ")
    print("1. 🟢 Normale - Traitement standard")
    print("2. 🟡 Haute - Traitement prioritaire")
    print("3. 🔴 Urgente - Traitement immédiat")

    while True:
        choix_priorite = input("👉 Choisissez le niveau (1-3) : ")
        priorite_map = {"1": "Normale", "2": "Haute", "3": "Urgente"}
        if choix_priorite in priorite_map:
            priorite = priorite_map[choix_priorite]
            break
        else:
            print("❌ Choix invalide. Veuillez choisir 1, 2 ou 3.")

    # Étape 4 : Description détaillée
    print(f"\n📝 DÉTAILS SUPPLÉMENTAIRES (Type: {intention})")
    description_complete = input("👉 Ajoutez des détails supplémentaires si nécessaire :\n> ")
    if description_complete.strip():
        description_finale = f"{plainte}\n\nDétails supplémentaires: {description_complete}"
    else:
        description_finale = plainte

    # Étape 5 : Création du ticket
    print("\n⚙️ Création du ticket en cours...")
    ticket = creer_reclamation(intention, nom, prenom, telephone, email, description_finale, priorite)

    if ticket:
        print("\n" + "="*60)
        print("✅ RÉCLAMATION CRÉÉE AVEC SUCCÈS")
        print("="*60)
        print(f"👤 Client : {prenom} {nom}")
        print(f"🎫 Numéro de ticket : {ticket}")
        print(f"🏷️ Type : {intention}")
        print(f"⚡ Priorité : {priorite}")
        print(f"📅 Date de création : {datetime.now().strftime('%d/%m/%Y à %H:%M')}")
        print("="*60)
        print("📞 Un de nos agents va analyser votre dossier.")
        print("📧 Vous recevrez une réponse par email.")
        print("🙏 Merci de votre confiance !")
    else:
        print("❌ Erreur lors de la création de la réclamation. Veuillez réessayer.")

# === Menu principal ===
def main():
    """Fonction principale du programme"""
    print("🏢 SYSTÈME DE RÉCLAMATIONS ASSURANCEPLUS")
    print("="*50)
    print("🤖 Propulsé par Intelligence Artificielle")
    print("📊 Base de données SQLite")
    print("="*50)

    # Initialisation de la base de données
    if not init_db():
        print("❌ Erreur critique: Impossible d'initialiser la base de données.")
        return

    while True:
        print("\n🎯 MENU PRINCIPAL")
        print("1. 💬 Nouvelle réclamation (Chatbot IA)")
        print("2. ℹ️ À propos du système")
        print("3. 🚪 Quitter")

        choix = input("\n👉 Votre choix (1-3) : ")

        if choix == "1":
            chatbot()
        elif choix == "2":
            print("\n" + "="*60)
            print("ℹ️ À PROPOS DU SYSTÈME")
            print("="*60)
            print("🤖 Intelligence Artificielle : Classification automatique")
            print("🗄️ Base de données : SQLite")
            print("🌐 Interface web : Flask (voir app.py)")
            print("📦 Framework IA : Transformers (Hugging Face)")
            print("👨‍💻 Développé pour AssurancePlus")
            print("="*60)
        elif choix == "3":
            print("\n👋 Merci d'avoir utilisé notre système !")
            print("🙏 Au revoir et à bientôt !")
            break
        else:
            print("❌ Choix invalide, veuillez réessayer.")

# === Point d'entrée principal ===
if __name__ == "__main__":
    print("🔄 Initialisation du système...")

   
    main()