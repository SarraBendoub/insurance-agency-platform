# -*- coding: utf-8 -*-
"""Tests du moteur conversationnel (aucune dépendance externe)."""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from chatbot_engine import MoteurChatbot, detecter_intention, chercher_faq, extraire_telephone

TICKETS = {}


def creer_ticket(donnees):
    tid = "REC%08X" % (len(TICKETS) + 0xA1B2C3)
    TICKETS[tid] = dict(donnees, id=tid, statut="En attente",
                        date_creation="05/09/2026")
    return tid


def chercher(tid):
    return TICKETS.get(tid)


moteur = MoteurChatbot(creer_ticket=creer_ticket, chercher_ticket=chercher)

echecs = []


def verifier(libelle, condition, detail=""):
    if condition:
        print("  OK   %s" % libelle)
    else:
        print("  FAIL %s  %s" % (libelle, detail))
        echecs.append(libelle)


print("\n=== 1. Aiguillage des messages ===")
CAS = [
    # (message, intention attendue -> prefixe)
    ("bonjour", "salutation"),
    ("Bonjour, ça va ?", "salutation"),
    ("merci beaucoup", "remerciement"),
    ("au revoir", "au_revoir"),
    ("que peux-tu faire ?", "aide"),
    ("quels sont vos horaires ?", "faq:horaires"),
    ("Vos horaires", "faq:horaires"),
    ("où se trouve votre agence ?", "faq:adresse"),
    ("Vos numéros de téléphone", "faq:contact"),
    ("comment déclarer un sinistre ?", "faq:declarer_sinistre"),
    ("quels documents dois-je fournir ?", "faq:documents_sinistre"),
    ("Délai de remboursement", "faq:delai_remboursement"),
    ("comment obtenir une attestation ?", "faq:attestation"),
    ("je veux résilier mon contrat", "faq:resiliation"),
    ("combien coûte une assurance auto ?", "faq:devis"),
    ("quelles assurances proposez-vous ?", "faq:produits"),
    ("c'est quoi une franchise ?", "faq:franchise"),
    ("comment payer ma cotisation ?", "faq:cotisation"),
    ("je veux parler à un conseiller", "agent_humain"),
    ("je veux faire une réclamation", "collecte"),
    ("Déclarer un sinistre", "collecte"),
    ("j'ai eu un accident de voiture hier", "proposition_reclamation"),
    ("Je n'ai pas été remboursé depuis 2 mois", "proposition_reclamation"),
    ("Suivre ma réclamation", "suivi_ticket"),
    ("où en est mon dossier ?", "suivi_ticket"),
    ("blablabla xyz", "inconnue"),
    # Sans accents : très fréquent, et « reclamation » ne doit pas être pris
    # pour un numéro de dossier (REC + 8 caractères)
    ("je veux faire une reclamation", "collecte"),
    ("bonjour je voudrais deposer une reclamation", "collecte"),
    ("ou en est ma reclamation ?", "suivi_ticket"),
]
for i, (message, attendu) in enumerate(CAS):
    r = moteur.traiter("aiguillage-%d" % i, message)
    verifier("%-45s -> %s" % (repr(message)[:45], r["intention"]),
             r["intention"] == attendu, "(attendu %s)" % attendu)

print("\n=== 2. Parcours complet : création d'une réclamation ===")
S = "parcours"
etapes = [
    ("Bonjour", None),
    ("je veux faire une réclamation", "rec_description"),
    ("court", "rec_description"),          # description trop courte -> re-demande
    ("Mon pare-brise a été brisé par une pierre sur la route de Sousse le 2 septembre",
     "rec_nom"),
    ("Ben123", "rec_nom"),                 # nom invalide
    ("Ben Doub", "rec_prenom"),
    ("Sarra", "rec_email"),
    ("pas-un-email", "rec_email"),         # email invalide
    ("sarra@exemple.tn", "rec_telephone"),
    ("98 765 432", "rec_priorite"),
    ("🔴 Urgente", "rec_confirmation"),
]
for message, etape_attendue in etapes:
    r = moteur.traiter(S, message)
    if etape_attendue:
        verifier("%-40s -> étape %s" % (repr(message)[:40], r["etape"]),
                 r["etape"] == etape_attendue,
                 "(attendu %s)" % etape_attendue)

r = moteur.traiter(S, "✅ Confirmer")
verifier("Confirmation crée le ticket", r["ticket"] is not None, str(r)[:200])
ticket_id = (r["ticket"] or {}).get("id")
print("     -> ticket %s" % ticket_id)
enregistre = TICKETS.get(ticket_id, {})
verifier("Type détecté = Sinistre",
         enregistre.get("type_reclamation") == "Sinistre",
         str(enregistre.get("type_reclamation")))
verifier("Priorité = Urgente", enregistre.get("priorite") == "Urgente",
         str(enregistre.get("priorite")))
verifier("Téléphone normalisé", enregistre.get("telephone") == "98765432",
         str(enregistre.get("telephone")))
verifier("Email conservé", enregistre.get("email") == "sarra@exemple.tn")

print("\n=== 3. Suivi du dossier créé ===")
r = moteur.traiter("suivi", "où en est %s ?" % ticket_id)
verifier("Retrouve le dossier par son numéro",
         r["intention"] == "suivi_ticket" and ticket_id in r["response"])
r = moteur.traiter("suivi", "et le dossier REC99999999 ?")
verifier("Signale un numéro inconnu", "ne trouve aucune" in r["response"])

print("\n=== 4. Client déjà connecté : parcours raccourci ===")
utilisateur = {"nom": "Dupont", "prenom": "Jean", "email": "jean.dupont@email.com",
               "telephone": "22334455"}
r = moteur.traiter("connecte", "je veux faire une réclamation", utilisateur)
verifier("Demande directement la description", r["etape"] == "rec_description")
r = moteur.traiter("connecte", "Ma cotisation a été prélevée deux fois ce mois-ci",
                   utilisateur)
verifier("Saute nom/prénom/email/téléphone -> priorité",
         r["etape"] == "rec_priorite", r["etape"])
r = moteur.traiter("connecte", "haute", utilisateur)
verifier("Récapitulatif affiché", r["etape"] == "rec_confirmation")
verifier("Récap contient le nom du client connecté", "Jean Dupont" in r["response"])
r = moteur.traiter("connecte", "oui", utilisateur)
verifier("Ticket créé pour le client connecté", r["ticket"] is not None)

print("\n=== 5. Annulation et modification ===")
moteur.traiter("annul", "je veux faire une réclamation")
r = moteur.traiter("annul", "annuler")
verifier("Annulation à tout moment", r["intention"] == "annulation")
verifier("Retour à l'état initial", r["etape"] == "idle")

S2 = "modif"
moteur.traiter(S2, "je veux faire une réclamation", utilisateur)
moteur.traiter(S2, "Mon contrat auto comporte une erreur sur l'immatriculation",
               utilisateur)
moteur.traiter(S2, "normale", utilisateur)
r = moteur.traiter(S2, "✏️ Modifier", utilisateur)
verifier("Propose de choisir le champ", r["etape"] == "rec_modification")
r = moteur.traiter(S2, "Email", utilisateur)
verifier("Redemande l'email", r["etape"] == "rec_email")
r = moteur.traiter(S2, "autre@mail.tn", utilisateur)
verifier("Revient au récapitulatif", r["etape"] == "rec_confirmation")
verifier("Nouvel email pris en compte", "autre@mail.tn" in r["response"])

print("\n=== 6a. Offre acceptée : étape de précisions ===")
S3 = "precisions"
r = moteur.traiter(S3, "j'ai eu un accident de voiture hier")
verifier("Propose d'ouvrir un dossier", r["etape"] == "offre_reclamation")
r = moteur.traiter(S3, "oui")
verifier("Demande des précisions", r["etape"] == "rec_precisions", r["etape"])
r = moteur.traiter(S3, "Choc arrière au feu rouge à Bizerte, constat rempli")
verifier("Précisions acceptées puis passage au nom",
         r["etape"] == "rec_nom", r["etape"])
for m in ["Ben Doub", "Sarra", "s@ex.tn", "passer", "haute"]:
    r = moteur.traiter(S3, m)
verifier("Récap = message initial + précisions",
         "accident de voiture" in r["response"] and "Précisions" in r["response"],
         r["response"][:150])
r = moteur.traiter(S3, "oui")
verifier("Description complète enregistrée",
         "Précisions" in TICKETS[r["ticket"]["id"]]["description"])

S4 = "sans-precisions"
moteur.traiter(S4, "j'ai eu un dégât des eaux dans mon salon")
moteur.traiter(S4, "oui")
r = moteur.traiter(S4, "Non, c'est tout")
verifier("« Non c'est tout » passe à la suite", r["etape"] == "rec_nom", r["etape"])

print("\n=== 6. Proposition puis refus ===")
r = moteur.traiter("refus", "j'ai eu un dégât des eaux dans mon appartement")
verifier("Propose d'ouvrir un dossier", r["etape"] == "offre_reclamation")
r = moteur.traiter("refus", "Non merci")
verifier("Le refus n'enregistre rien", r["etape"] == "idle")

print("\n=== 7. Détails techniques ===")
verifier("Téléphone +216", extraire_telephone("+216 98 765 432") == "98765432")
verifier("Téléphone 00216", extraire_telephone("00216-22-334-455") == "22334455")
verifier("Téléphone trop court rejeté", extraire_telephone("1234") is None)
verifier("Tolérance aux fautes de frappe",
         (chercher_faq("quels son vos horaire") or {}).get("id") == "horaires")
verifier("Insensible aux accents",
         (chercher_faq("QUELS SONT VOS HORAIRES") or {}).get("id") == "horaires")
verifier("Message vide géré",
         moteur.traiter("vide", "   ")["response"] != "")

print("\n" + "=" * 60)
if echecs:
    print("%d test(s) en échec :" % len(echecs))
    for e in echecs:
        print("   - %s" % e)
    sys.exit(1)
print("Tous les tests passent ✅")
