# -*- coding: utf-8 -*-
"""
=========================================================================
 MOTEUR CONVERSATIONNEL — Assistant GAT Assurances (Agence Raouf Guiga)
=========================================================================
Ce module contient toute l'intelligence du chatbot :

  1. Normalisation du francais (accents, ponctuation, apostrophes)
  2. Detection d'intention par scoring de mots-cles et d'expressions
  3. Base de connaissances (FAQ) avec appariement flou
  4. Machine a etats : le bot collecte les informations puis cree
     reellement la reclamation en base de donnees
  5. Suivi de dossier ("ou en est ma reclamation RECAB12CD34 ?")

Il n'utilise QUE la bibliotheque standard Python : reponse instantanee,
fonctionne hors ligne, aucun modele de 1,6 Go a telecharger.

Un classifieur IA externe (Transformers, Groq, ...) peut etre branche en
option depuis app.py : il ne sert alors que d'arbitre quand le moteur de
regles hesite sur la categorie d'une reclamation.
"""

import re
import difflib
import threading
import unicodedata
from datetime import datetime, timedelta


# =========================================================================
# 1. OUTILS DE NORMALISATION DU TEXTE
# =========================================================================

# Mots vides : ils fausseraient le calcul de similarite s'ils etaient comptes
MOTS_VIDES = {
    "le", "la", "les", "un", "une", "des", "du", "de", "d", "l", "au", "aux",
    "et", "ou", "a", "en", "dans", "pour", "par", "sur", "avec", "sans",
    "je", "j", "me", "moi", "tu", "te", "toi", "il", "elle", "on", "nous",
    "vous", "ils", "elles", "mon", "ma", "mes", "ton", "ta", "tes", "son",
    "sa", "ses", "notre", "nos", "votre", "vos", "leur", "leurs", "ce",
    "cet", "cette", "ces", "que", "qui", "quoi", "dont", "est", "sont",
    "etre", "ete", "ai", "as", "avez", "avons", "avoir", "fait", "faire",
    "plus", "moins", "tres", "bien", "aussi", "si", "ne", "pas", "y",
    "s", "c", "n", "m", "t", "qu", "se", "the",
}

_CACHE_MOTIFS = {}


def normaliser(texte):
    """Minuscules, sans accent, sans ponctuation : la forme canonique
    utilisee par toutes les comparaisons du moteur."""
    if not texte:
        return ""
    texte = unicodedata.normalize("NFD", str(texte).lower())
    texte = "".join(c for c in texte if unicodedata.category(c) != "Mn")
    texte = re.sub(r"[^a-z0-9]+", " ", texte)
    return re.sub(r"\s+", " ", texte).strip()


def mots_significatifs(texte):
    """Ensemble des mots porteurs de sens (mots vides retires)."""
    return {m for m in normaliser(texte).split()
            if m not in MOTS_VIDES and len(m) > 1}


def similarite(texte_a, texte_b):
    """Similarite 0..1 entre deux phrases.

    Combine deux mesures complementaires :
      - Dice sur les mots significatifs -> robuste a l'ordre des mots
      - difflib sur les caracteres      -> robuste aux fautes de frappe
    """
    mots_a, mots_b = mots_significatifs(texte_a), mots_significatifs(texte_b)
    if not mots_a or not mots_b:
        return 0.0
    dice = 2.0 * len(mots_a & mots_b) / (len(mots_a) + len(mots_b))
    ratio = difflib.SequenceMatcher(None, normaliser(texte_a),
                                    normaliser(texte_b)).ratio()
    return max(dice, ratio * 0.85)


def contient(texte_normalise, expression):
    """Presence d'un mot / d'une expression en respectant les frontieres
    de mots : 'auto' ne doit pas declencher sur 'automatique'."""
    motif = _CACHE_MOTIFS.get(expression)
    if motif is None:
        motif = re.compile(r"\b" + r"\s+".join(re.escape(m)
                           for m in expression.split()) + r"\b")
        _CACHE_MOTIFS[expression] = motif
    return motif.search(texte_normalise) is not None


# =========================================================================
# 2. INTENTIONS — ce que l'utilisateur VEUT faire
# =========================================================================
# Chaque intention = des expressions ponderees. Le score d'une intention est
# la somme des poids trouves ; la gagnante doit depasser le seuil.

INTENTIONS = {
    "salutation": [
        ("bonjour", 3), ("bonsoir", 3), ("salut", 3), ("coucou", 3),
        ("hello", 3), ("bonne journee", 2), ("aslema", 3), ("ahla", 2),
        ("ca va", 2), ("comment allez vous", 3), ("bjr", 3),
    ],
    "remerciement": [
        ("merci", 3), ("merci beaucoup", 4), ("c est gentil", 3),
        ("parfait", 2), ("super", 2), ("genial", 2), ("nickel", 2),
        ("tres utile", 3),
    ],
    "au_revoir": [
        ("au revoir", 4), ("bye", 3), ("a bientot", 3), ("bonne soiree", 3),
        ("a plus", 2), ("j ai fini", 3), ("c est tout", 3), ("aurevoir", 4),
    ],
    "aide": [
        ("aidez moi", 3), ("que peux tu faire", 4), ("qui es tu", 3),
        ("que pouvez vous faire", 4), ("comment ca marche", 3),
        ("menu", 2), ("options", 2), ("possibilites", 2), ("help", 2),
        ("tes fonctions", 3), ("que sais tu faire", 4),
        ("tu sers a quoi", 4),
    ],
    "creer_reclamation": [
        ("reclamation", 3), ("reclamer", 3), ("porter plainte", 4),
        ("deposer une plainte", 4), ("ouvrir un dossier", 4),
        ("creer un ticket", 4), ("nouveau dossier", 3), ("me plaindre", 4),
        ("signaler un probleme", 4), ("declarer", 3), ("declaration", 3),
        ("faire une reclamation", 5), ("deposer un dossier", 4),
        ("deposer une reclamation", 5), ("ouvrir une reclamation", 5),
    ],
    "suivi_ticket": [
        ("suivi", 3), ("ou en est", 4), ("statut", 3), ("avancement", 3),
        ("etat de mon dossier", 4), ("mon ticket", 4), ("mon numero", 2),
        ("numero de ticket", 3), ("mon dossier", 3), ("suivre", 2),
        ("toujours en attente", 3), ("suivre ma demande", 4),
        # Formulations completes : elles doivent battre "creer_reclamation",
        # qui reagit lui aussi au mot "reclamation"
        ("suivre ma reclamation", 6), ("suivi de ma reclamation", 6),
        ("suivre mon dossier", 5), ("ou en est ma reclamation", 6),
    ],
    "agent_humain": [
        ("parler a un agent", 5), ("un conseiller", 4), ("un humain", 4),
        ("une vraie personne", 5), ("vous appeler", 3), ("rendez vous", 3),
        ("contacter l agence", 4), ("numero de telephone", 3),
        ("parler a quelqu un", 5),
    ],
}

# Types de reclamation (colonne `type_reclamation` en base).
# Les 4 libelles historiques sont conserves pour rester compatible avec
# les enregistrements deja presents dans reclamations.db.
TYPES_RECLAMATION = {
    "Sinistre": [
        ("sinistre", 4), ("accident", 4), ("collision", 4), ("degat", 3),
        ("degats", 3), ("degat des eaux", 5), ("incendie", 4), ("vol", 3),
        ("cambriolage", 4), ("bris de glace", 5), ("pare brise", 4),
        ("constat", 3), ("constat amiable", 5), ("choc", 2), ("crash", 3),
        ("expertise", 3), ("carambolage", 4), ("inondation", 4),
        ("voiture endommagee", 4), ("catastrophe naturelle", 4),
        ("j ai eu un accident", 5), ("ma voiture", 2),
        # Vocabulaire courant des dommages
        ("raye", 3), ("rayee", 3), ("rayure", 3), ("rayures", 3),
        ("endommage", 3), ("endommagee", 3), ("abime", 3), ("abimee", 3),
        ("casse", 3), ("cassee", 3), ("brise", 3), ("brisee", 3),
        ("fissure", 3), ("enfonce", 3), ("accrochage", 4), ("percute", 4),
        ("percutee", 4), ("tamponne", 3), ("vandalisme", 4), ("grele", 3),
        ("tempete", 3), ("fuite d eau", 4), ("dommage", 3), ("dommages", 3),
        ("vole", 3), ("volee", 3), ("sinistree", 4),
    ],
    "Remboursement": [
        ("remboursement", 4), ("rembourser", 4), ("rembourse", 4),
        ("remboursee", 4), ("indemnisation", 4), ("remboursements", 4),
        ("indemnite", 4), ("dedommagement", 4), ("virement", 3),
        ("facture", 3), ("frais", 2), ("montant", 2), ("cheque", 3),
        ("delai de paiement", 4), ("toujours rien recu", 4), ("argent", 2),
        ("versement", 3), ("pas encore paye", 4), ("dossier de soins", 4),
        ("indemnise", 4), ("indemniser", 4), ("indemnisee", 4),
        ("prise en charge", 3), ("trop percu", 4), ("preleve", 3),
        ("prelevement", 3), ("preleve deux fois", 5), ("paye deux fois", 5),
    ],
    "Problème de contrat": [
        ("contrat", 4), ("police d assurance", 4), ("avenant", 4),
        ("resiliation", 4), ("resilier", 4), ("echeance", 3), ("clause", 3),
        ("garantie", 3), ("cotisation", 3), ("prime", 3), ("souscription", 3),
        ("attestation", 3), ("carte verte", 4), ("renouvellement", 3),
        ("changer de formule", 4), ("erreur sur mon contrat", 5),
    ],
    "Assistance": [
        ("assistance", 4), ("depannage", 4), ("remorquage", 4), ("panne", 4),
        ("bloque sur la route", 5), ("aide sur la route", 4),
        ("vehicule immobilise", 4), ("renseignement", 2), ("urgence", 3),
        ("batterie a plat", 4), ("creve", 3),
    ],
}

# Reponses courtes attendues pendant un dialogue guide
OUI = {"oui", "ouais", "yes", "ok", "okay", "d accord", "daccord", "bien sur",
       "avec plaisir", "je veux", "allons y", "vas y", "c est ca", "exact",
       "exactement", "affirmatif", "confirmer", "je confirme", "valider",
       "confirme", "parfait", "volontiers"}
NON = {"non", "nan", "no", "pas maintenant", "plus tard", "pas besoin",
       "negatif", "ce n est pas ca", "faux", "non merci"}
ANNULATION = {"annuler", "annule", "stop", "arreter", "arrete",
              "laisse tomber", "abandonner", "quitter", "recommencer",
              "reset", "annulation"}
PASSER = {"passer", "aucun", "je n en ai pas", "pas de telephone", "skip",
          "sans", "suivant", "non"}


def _scores(message, tableau):
    """Score de chaque entree d'un tableau {nom: [(expression, poids)]}."""
    texte = normaliser(message)
    resultat = {}
    for nom, expressions in tableau.items():
        total = sum(poids for expression, poids in expressions
                    if contient(texte, expression))
        if total:
            resultat[nom] = total
    return resultat


# Intentions de politesse : elles ne doivent jamais masquer une vraie demande
INTENTIONS_COURTOISIE = {"salutation", "remerciement", "au_revoir"}


def detecter_intention(message, seuil=3):
    """Intention principale du message, ou 'inconnue' si rien de net."""
    scores = _scores(message, INTENTIONS)
    if not scores:
        return "inconnue", 0

    # « Bonjour, je voudrais déposer une réclamation » : on répond à la
    # demande, pas au bonjour.
    autres = {nom: score for nom, score in scores.items()
              if nom not in INTENTIONS_COURTOISIE}
    if autres and max(autres.values()) >= seuil:
        scores = autres

    nom, score = max(scores.items(), key=lambda couple: couple[1])
    return (nom, score) if score >= seuil else ("inconnue", score)


def detecter_type_reclamation(message, classifieur_ia=None, seuil=3):
    """Categorise une reclamation.

    Les regles decident en premier (instantane, francais) ; le classifieur
    IA optionnel n'est sollicite que si les regles hesitent.
    """
    scores = _scores(message, TYPES_RECLAMATION)
    if scores:
        libelle, score = max(scores.items(), key=lambda couple: couple[1])
        if score >= seuil:
            return libelle
    if classifieur_ia:
        try:
            propose = classifieur_ia(message, list(TYPES_RECLAMATION.keys()))
            if propose:
                return propose
        except Exception as erreur:      # l'IA ne doit jamais casser le chat
            print("Classifieur IA indisponible : %s" % erreur)
    return "Général"


def _accord(texte_normalise, vocabulaire):
    """Reconnait un oui / un non.

    Sur une phrase longue on n'accepte que l'egalite stricte : sinon
    « je veux plutot un devis » passerait pour un « oui » a cause de
    l'expression « je veux ».
    """
    if texte_normalise in vocabulaire:
        return True
    if len(texte_normalise.split()) > 6:
        return False
    return any(contient(texte_normalise, mot) for mot in vocabulaire)


def _repond_oui(texte_normalise):
    return _accord(texte_normalise, OUI)


def _repond_non(texte_normalise):
    return _accord(texte_normalise, NON)


MOTS_INTERROGATIFS = ("comment", "quel", "quelle", "quels", "quelles", "quand",
                      "combien", "pourquoi", "est ce que", "c est quoi",
                      "que faire", "dois je", "puis je", "faut il", "ou est",
                      "ou se trouve", "ou puis je", "qu est ce")


def est_une_question(message):
    """Distingue « comment déclarer un sinistre ? » (demande d'information)
    de « je veux déclarer un sinistre » (demande d'action)."""
    if "?" in (message or ""):
        return True
    texte = normaliser(message)
    return any(contient(texte, mot) for mot in MOTS_INTERROGATIFS)


MOTIF_PREMIERE_PERSONNE = re.compile(
    r"\b(j ai|je suis|je n ai|mon|ma|mes|nous avons|on m a|je viens)\b")

MOTIF_DEMANDE = re.compile(
    r"\b(je veux|je voudrais|je souhaite|j aimerais|je desire|"
    r"comment|puis je|est il possible)\b")


def parle_de_son_cas(message):
    """Le message raconte-t-il une situation personnelle ?"""
    return MOTIF_PREMIERE_PERSONNE.search(normaliser(message)) is not None


def demande_une_procedure(message):
    """« je veux résilier mon contrat » demande une marche a suivre,
    alors que « je n'ai pas été remboursé » est une plainte."""
    return MOTIF_DEMANDE.search(normaliser(message)) is not None


# Marqueurs de mecontentement : ils signalent une reclamation plutot qu'une
# simple demande d'information, meme quand la FAQ contient une reponse proche.
GRIEFS = ("pas ete", "toujours pas", "jamais", "aucune reponse", "sans reponse",
          "mecontent", "mecontente", "insatisfait", "insatisfaite", "erreur",
          "deux fois", "trop", "refuse", "refusee", "retard", "scandaleux",
          "inadmissible", "anormal", "deplorable", "j attends depuis",
          "ne repond", "ne fonctionne pas", "rien recu", "abusif",
          "je me plains", "inacceptable", "trompe", "facture a tort")


def exprime_un_grief(message):
    """Le message se plaint-il de quelque chose ?"""
    texte = normaliser(message)
    return any(contient(texte, expression) for expression in GRIEFS)


def _veut_annuler(texte_normalise):
    return any(contient(texte_normalise, mot) for mot in ANNULATION)


# =========================================================================
# 3. VALIDATION ET EXTRACTION DES DONNEES
# =========================================================================

MOTIF_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# Format exact des numéros émis par app.py : REC + 8 caractères hexadécimaux
# (issus d'un uuid4). Un motif plus large ferait passer le mot « reclamation »
# écrit sans accent pour un numéro de dossier.
MOTIF_TICKET = re.compile(r"\bREC[0-9A-F]{8}\b", re.IGNORECASE)
MOTIF_PRESENTATION = re.compile(
    r"(?:je m'appelle|je m appelle|je me nomme|mon nom est)\s+"
    r"([A-Za-zÀ-ÿ'\-]+(?:\s+[A-Za-zÀ-ÿ'\-]+)?)", re.IGNORECASE)


def extraire_email(texte):
    trouve = MOTIF_EMAIL.search(texte or "")
    return trouve.group(0) if trouve else None


def extraire_telephone(texte):
    """Accepte 12 345 678, +216 12345678, 12-345-678, ..."""
    chiffres = re.sub(r"[^\d]", "", texte or "")
    if chiffres.startswith("00216"):
        chiffres = chiffres[5:]
    elif chiffres.startswith("216") and len(chiffres) == 11:
        chiffres = chiffres[3:]
    return chiffres if 8 <= len(chiffres) <= 15 else None


def extraire_ticket(texte):
    trouve = MOTIF_TICKET.search(texte or "")
    return trouve.group(0).upper() if trouve else None


def valider_nom(texte):
    """Un nom : lettres, tirets et apostrophes uniquement, 2 a 40 signes."""
    valeur = (texte or "").strip(" .,!?")
    if not 2 <= len(valeur) <= 40:
        return None
    if re.search(r"\d", valeur):
        return None
    if not re.fullmatch(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ' \-]*", valeur):
        return None
    return " ".join(mot.capitalize() for mot in valeur.split())


def extraire_priorite(texte):
    valeur = normaliser(texte)
    if valeur == "3" or any(contient(valeur, mot) for mot in
                            ("urgent", "urgente", "immediat", "tres grave",
                             "critique")):
        return "Urgente"
    if valeur == "2" or any(contient(valeur, mot) for mot in
                            ("haute", "haut", "prioritaire", "important",
                             "importante")):
        return "Haute"
    if valeur == "1" or any(contient(valeur, mot) for mot in
                            ("normale", "normal", "standard", "classique",
                             "pas urgent")):
        return "Normale"
    return None


def extraire_identite(texte):
    """Repere « je m'appelle Sarra Ben Doub » -> ('Sarra', 'Ben Doub')."""
    trouve = MOTIF_PRESENTATION.search(texte or "")
    if not trouve:
        return None, None
    morceaux = trouve.group(1).split()
    if len(morceaux) == 1:
        return morceaux[0].capitalize(), None
    return morceaux[0].capitalize(), " ".join(m.capitalize()
                                              for m in morceaux[1:])


# =========================================================================
# 4. BASE DE CONNAISSANCES (FAQ)
# =========================================================================
# `questions` : formulations types. `bonus` : expressions decisives qui
# augmentent le score. `reponse` : texte affiche (gras avec **...**).

AGENCE = {
    "nom": "GAT Assurances — Agence Raouf Guiga",
    "adresse": "Rue Habib Bourguiba, Imm. GAT Assurances, 1er étage, Tunis 1000",
    "standard": "71 902 818",
    "urgence": "98 765 432",
    "email": "reclamations@gat-guigaraouf.tn",
    "horaires": "Lundi à vendredi de 8h00 à 18h00 (fermé samedi et dimanche)",
}

BASE_CONNAISSANCES = [
    {
        "id": "horaires",
        "questions": ["quels sont vos horaires", "a quelle heure ouvrez vous",
                      "vous etes ouverts quand", "horaires d ouverture",
                      "vous fermez a quelle heure", "ouvert le samedi"],
        "bonus": ["horaire", "horaires", "ouvert", "ouverture", "fermeture", "fermes"],
        "reponse": ("🕘 **Horaires de l'agence**\n"
                    "• Lundi à vendredi : 8h00 – 18h00\n"
                    "• Samedi et dimanche : fermé\n\n"
                    "En dehors de ces horaires, l'**assistance d'urgence "
                    "reste joignable 24h/24 au %s**." % AGENCE["urgence"]),
        "suggestions": ["Où se trouve l'agence ?", "Vos numéros de téléphone"],
    },
    {
        "id": "adresse",
        "questions": ["ou se trouve votre agence", "quelle est votre adresse",
                      "comment venir chez vous", "localisation de l agence",
                      "vous etes ou"],
        "bonus": ["adresse", "agence", "localisation", "situe", "venir"],
        "reponse": ("📍 **Notre agence**\n%s\n\n"
                    "%s\nUn parking est disponible à proximité immédiate."
                    % (AGENCE["adresse"], AGENCE["horaires"])),
        "suggestions": ["Vos horaires", "Prendre rendez-vous"],
    },
    {
        "id": "contact",
        "questions": ["comment vous contacter", "quel est votre numero",
                      "numero de telephone", "votre email",
                      "je veux vous appeler"],
        "bonus": ["contact", "telephone", "numero", "numeros", "coordonnees", "appeler", "mail", "email"],
        "reponse": ("📞 **Nous joindre**\n"
                    "• Standard : **%s** (8h–18h)\n"
                    "• Urgence / assistance : **%s** (24h/24)\n"
                    "• Réclamations : **%s**"
                    % (AGENCE["standard"], AGENCE["urgence"], AGENCE["email"])),
        "suggestions": ["Vos horaires", "Créer une réclamation"],
    },
    {
        "id": "declarer_sinistre",
        "questions": ["comment declarer un sinistre",
                      "que faire apres un accident",
                      "j ai eu un accident que faire",
                      "quelle est la procedure de declaration",
                      "delai pour declarer un sinistre"],
        "bonus": ["declarer", "declaration", "procedure", "apres un accident"],
        "reponse": ("🚗 **Déclarer un sinistre — la marche à suivre**\n"
                    "1. Remplissez le **constat amiable** sur place, signé "
                    "par les deux conducteurs\n"
                    "2. Prenez des **photos** des dégâts et des véhicules\n"
                    "3. Déclarez le sinistre sous **5 jours ouvrables** "
                    "(3 jours en cas de vol)\n"
                    "4. Un **expert** est mandaté sous 48h pour évaluer les "
                    "dommages\n\n"
                    "Je peux enregistrer votre déclaration tout de suite si "
                    "vous le souhaitez."),
        "suggestions": ["Déclarer mon sinistre", "Documents à fournir"],
    },
    {
        "id": "documents_sinistre",
        "questions": ["quels documents fournir", "quelles pieces a fournir",
                      "documents necessaires pour un sinistre",
                      "que dois je apporter", "liste des papiers"],
        "bonus": ["document", "documents", "pieces", "papiers", "justificatif"],
        "reponse": ("📄 **Pièces à fournir pour un sinistre auto**\n"
                    "• Constat amiable rempli et signé\n"
                    "• Copie de la carte grise et du permis de conduire\n"
                    "• Attestation d'assurance en cours de validité\n"
                    "• Photos des dommages\n"
                    "• Procès-verbal de police en cas de vol ou de blessés\n"
                    "• Factures de réparation ou devis du garage"),
        "suggestions": ["Délai de remboursement", "Déclarer mon sinistre"],
    },
    {
        "id": "delai_remboursement",
        "questions": ["quel est le delai de remboursement",
                      "quand serai je rembourse", "combien de temps pour etre paye",
                      "delai d indemnisation", "je n ai pas ete rembourse"],
        "bonus": ["delai", "delais", "rembourse", "remboursement", "indemnisation",
                  "combien de temps"],
        "reponse": ("💰 **Délais d'indemnisation**\n"
                    "• Dossier complet : règlement sous **15 jours ouvrables** "
                    "après accord d'expertise\n"
                    "• Frais de santé : **7 à 10 jours** après réception des "
                    "justificatifs\n"
                    "• Dossier incomplet : le délai repart à la réception des "
                    "pièces manquantes\n\n"
                    "Un retard anormal ? Ouvrez une réclamation, je m'en occupe."),
        "suggestions": ["Créer une réclamation", "Suivre mon dossier"],
    },
    {
        "id": "attestation",
        "questions": ["comment obtenir une attestation d assurance",
                      "je veux ma carte verte", "duplicata d attestation",
                      "j ai perdu mon attestation"],
        "bonus": ["attestation", "carte verte", "duplicata"],
        "reponse": ("🧾 **Attestation d'assurance / carte verte**\n"
                    "Elle est délivrée **immédiatement à l'agence** sur "
                    "présentation d'une pièce d'identité, ou envoyée par email "
                    "sous 24h ouvrées.\n\n"
                    "Écrivez à **%s** en précisant votre numéro de contrat "
                    "et votre immatriculation." % AGENCE["email"]),
        "suggestions": ["Vos horaires", "Créer une réclamation"],
    },
    {
        "id": "resiliation",
        "questions": ["comment resilier mon contrat", "je veux resilier",
                      "quel est le preavis de resiliation",
                      "arreter mon assurance"],
        "bonus": ["resilier", "resiliation", "preavis", "arreter mon contrat"],
        "reponse": ("📕 **Résiliation d'un contrat**\n"
                    "• Demande par lettre recommandée avec un **préavis de "
                    "2 mois** avant l'échéance annuelle\n"
                    "• Résiliation immédiate possible en cas de vente du "
                    "véhicule, de déménagement ou de changement de situation "
                    "(justificatif à fournir)\n\n"
                    "L'agence vous confirme la résiliation par écrit sous 8 jours."),
        "suggestions": ["Créer une réclamation", "Parler à un conseiller"],
    },
    {
        "id": "devis",
        "questions": ["je veux un devis", "combien coute une assurance auto",
                      "quels sont vos tarifs", "prix d une assurance",
                      "faire une simulation"],
        "bonus": ["devis", "tarif", "tarifs", "prix", "cout", "combien coute",
                  "simulation"],
        "reponse": ("🧮 **Devis personnalisé**\n"
                    "Le tarif dépend du véhicule, de la formule choisie et de "
                    "votre bonus-malus. Un conseiller établit un devis gratuit "
                    "sous 24h.\n\n"
                    "Appelez le **%s** ou passez à l'agence avec votre carte "
                    "grise." % AGENCE["standard"]),
        "suggestions": ["Vos produits d'assurance", "Vos horaires"],
    },
    {
        "id": "produits",
        "questions": ["quelles assurances proposez vous",
                      "quels sont vos produits", "vos offres",
                      "vous assurez quoi"],
        "bonus": ["produits", "offres", "formules", "proposez", "gamme"],
        "reponse": ("🛡️ **Nos assurances**\n"
                    "• **Auto** — responsabilité civile, tous risques, bris de glace\n"
                    "• **Habitation (MRH)** — incendie, dégât des eaux, vol\n"
                    "• **Santé** — soins, hospitalisation, optique et dentaire\n"
                    "• **Vie, épargne et retraite**\n"
                    "• **Voyage** — assistance et Schengen\n"
                    "• **Professionnelle** — multirisque, flotte, NAVIS"),
        "suggestions": ["Demander un devis", "Vos horaires"],
    },
    {
        "id": "assistance_route",
        "questions": ["je suis en panne", "assistance depannage",
                      "ma voiture ne demarre pas", "je suis bloque sur la route",
                      "remorquage"],
        "bonus": ["panne", "depannage", "remorquage", "bloque", "demarre pas"],
        "reponse": ("🛠️ **Assistance routière 24h/24**\n"
                    "Appelez immédiatement le **%s**.\n\n"
                    "Restez près du véhicule, gilet et triangle en place. "
                    "Le remorquage est pris en charge si votre contrat inclut "
                    "la garantie assistance." % AGENCE["urgence"]),
        "suggestions": ["Créer une réclamation", "Déclarer un sinistre"],
    },
    {
        "id": "franchise",
        "questions": ["c est quoi une franchise", "que signifie franchise",
                      "definition de la franchise"],
        "bonus": ["franchise"],
        "reponse": ("ℹ️ **La franchise**\n"
                    "C'est la part du sinistre qui reste à votre charge. "
                    "Exemple : dommages de 1 000 DT avec une franchise de "
                    "200 DT → l'assurance verse 800 DT.\n\n"
                    "Son montant est indiqué aux conditions particulières de "
                    "votre contrat."),
        "suggestions": ["Délai de remboursement", "Parler à un conseiller"],
    },
    {
        "id": "cotisation",
        "questions": ["comment payer ma cotisation", "moyens de paiement",
                      "j ai oublie de payer ma prime", "echeance de paiement"],
        "bonus": ["cotisation", "prime", "payer", "paiement", "echeance"],
        "reponse": ("💳 **Paiement des cotisations**\n"
                    "• À l'agence : espèces, chèque ou carte bancaire\n"
                    "• Par virement sur le compte de l'agence\n"
                    "• Par prélèvement automatique mensuel ou trimestriel\n\n"
                    "⚠️ Un retard de plus de 30 jours peut suspendre vos "
                    "garanties : contactez-nous avant l'échéance."),
        "suggestions": ["Vos horaires", "Créer une réclamation"],
    },
    {
        "id": "expertise",
        "questions": ["quand passe l expert", "comment se passe l expertise",
                      "je conteste l expertise", "role de l expert"],
        "bonus": ["expert", "expertise", "contre expertise"],
        "reponse": ("🔍 **L'expertise**\n"
                    "L'expert est mandaté sous **48h** après la déclaration et "
                    "évalue les dommages sur place ou au garage.\n\n"
                    "Vous pouvez contester ses conclusions et demander une "
                    "**contre-expertise** à vos frais ; en cas de désaccord "
                    "persistant, un troisième expert est désigné."),
        "suggestions": ["Créer une réclamation", "Délai de remboursement"],
    },
]


# En dessous : aucune reponse. Au-dessus de SEUIL_FAQ_SUR, la FAQ est jugee
# assez proche pour primer sur toute autre interpretation du message.
SEUIL_FAQ = 0.52
SEUIL_FAQ_SUR = 0.78


def evaluer_faq(message):
    """(meilleure entree, score) — le score sert a arbitrer entre repondre
    a une question et proposer l'ouverture d'un dossier."""
    texte = normaliser(message)
    meilleure, meilleur_score = None, 0.0
    for entree in BASE_CONNAISSANCES:
        score = max(similarite(message, question)
                    for question in entree["questions"])
        for expression in entree.get("bonus", []):
            if contient(texte, expression):
                score += 0.22
        if score > meilleur_score:
            meilleure, meilleur_score = entree, score
    if meilleur_score < SEUIL_FAQ:
        return None, meilleur_score
    return meilleure, meilleur_score


def chercher_faq(message, seuil=SEUIL_FAQ):
    """Meilleure entree de la FAQ pour un message, ou None."""
    entree, score = evaluer_faq(message)
    return entree if entree and score >= seuil else None


# =========================================================================
# 5. MACHINE A ETATS DU DIALOGUE
# =========================================================================

IDLE = "idle"                       # aucune procedure en cours
OFFRE = "offre_reclamation"         # "voulez-vous ouvrir une reclamation ?"
PRECISIONS = "rec_precisions"       # details ajoutes au message initial
DESCRIPTION = "rec_description"
NOM = "rec_nom"
PRENOM = "rec_prenom"
EMAIL = "rec_email"
TELEPHONE = "rec_telephone"
PRIORITE = "rec_priorite"
CONFIRMATION = "rec_confirmation"
MODIFICATION = "rec_modification"
ATTENTE_TICKET = "suivi_ticket"

# Ordre de collecte des informations
ETAPES_COLLECTE = [DESCRIPTION, NOM, PRENOM, EMAIL, TELEPHONE, PRIORITE]

CHAMP_PAR_ETAPE = {
    DESCRIPTION: "description",
    NOM: "nom",
    PRENOM: "prenom",
    EMAIL: "email",
    TELEPHONE: "telephone",
    PRIORITE: "priorite",
}

SUGGESTIONS_ACCUEIL = [
    "Déclarer un sinistre",
    "Suivre ma réclamation",
    "Délai de remboursement",
    "Vos horaires",
]


class EtatConversation(object):
    """Memoire d'une session de chat : etape en cours et champs collectes."""

    def __init__(self, session_id):
        self.session_id = session_id
        self.etape = IDLE
        self.donnees = {}
        self.parcours = []           # etapes reellement a poser (progression)
        self.tentatives = 0          # nombre d'echecs de validation d'affilee
        self.incompris = 0           # messages non compris d'affilee
        self.derniere_activite = datetime.now()

    def remplir_depuis_utilisateur(self, utilisateur):
        """Pre-remplit les coordonnees d'un client deja connecte."""
        if not utilisateur:
            return
        for champ in ("nom", "prenom", "email", "telephone"):
            valeur = (utilisateur.get(champ) or "").strip()
            if valeur and not self.donnees.get(champ):
                self.donnees[champ] = valeur

    def reinitialiser_flux(self):
        self.etape = IDLE
        self.donnees = {}
        self.parcours = []
        self.tentatives = 0


class MoteurChatbot(object):
    """Point d'entree unique : `traiter(session_id, message)`.

    Deux fonctions optionnelles relient le moteur a la base :
      - creer_ticket(donnees)   -> identifiant du ticket cree (ou None)
      - chercher_ticket(id)     -> dictionnaire de la reclamation (ou None)
    """

    def __init__(self, creer_ticket=None, chercher_ticket=None,
                 classifieur_ia=None, duree_session_minutes=90):
        self.creer_ticket = creer_ticket
        self.chercher_ticket = chercher_ticket
        self.classifieur_ia = classifieur_ia
        self.duree_session = timedelta(minutes=duree_session_minutes)
        self._sessions = {}
        self._verrou = threading.Lock()

    # ---------------------------------------------------------------- API

    def brancher_classifieur_ia(self, fonction):
        """Branche un classifieur externe utilise seulement en cas de doute."""
        self.classifieur_ia = fonction

    def message_accueil(self, utilisateur=None):
        prenom = (utilisateur or {}).get("prenom")
        salutation = "Bonjour %s !" % prenom if prenom else "Bonjour !"
        return self._reponse(
            "%s Je suis l'assistant virtuel de l'**agence Raouf Guiga**.\n\n"
            "Je peux **déclarer un sinistre**, **ouvrir une réclamation**, "
            "**suivre un dossier** et répondre à vos questions sur les "
            "garanties, les délais ou les documents à fournir.\n\n"
            "Que puis-je faire pour vous ?" % salutation,
            intention="accueil", suggestions=SUGGESTIONS_ACCUEIL)

    def reinitialiser(self, session_id):
        with self._verrou:
            self._sessions.pop(session_id, None)
        return self.message_accueil()

    def traiter(self, session_id, message, utilisateur=None):
        """Traite un message et renvoie la reponse structuree du bot."""
        message = (message or "").strip()
        if not message:
            return self._reponse(
                "Je n'ai rien reçu 🙂 Posez-moi votre question, "
                "je vous réponds tout de suite.",
                suggestions=SUGGESTIONS_ACCUEIL)

        etat = self._etat(session_id)
        etat.remplir_depuis_utilisateur(utilisateur)
        texte = normaliser(message)

        # Annulation possible a tout moment pendant une procedure
        if etat.etape != IDLE and _veut_annuler(texte):
            etat.reinitialiser_flux()
            etat.remplir_depuis_utilisateur(utilisateur)
            return self._reponse(
                "C'est annulé, rien n'a été enregistré. "
                "Je reste disponible pour autre chose 🙂",
                intention="annulation", suggestions=SUGGESTIONS_ACCUEIL)

        if etat.etape != IDLE:
            return self._poursuivre_dialogue(etat, message, texte)
        return self._nouveau_sujet(etat, message, texte)

    # ------------------------------------------------- gestion des sessions

    def _etat(self, session_id):
        with self._verrou:
            self._purger()
            etat = self._sessions.get(session_id)
            if etat is None:
                etat = EtatConversation(session_id)
                self._sessions[session_id] = etat
            etat.derniere_activite = datetime.now()
            return etat

    def _purger(self):
        """Oublie les sessions inactives pour ne pas gonfler la memoire."""
        limite = datetime.now() - self.duree_session
        for identifiant in [c for c, e in self._sessions.items()
                            if e.derniere_activite < limite]:
            del self._sessions[identifiant]

    # ------------------------------------------------- construction reponse

    @staticmethod
    def _reponse(texte, intention="inconnue", suggestions=None, etape=IDLE,
                 ticket=None, progression=None):
        return {
            "response": texte,
            "intention": intention,
            "etape": etape,
            "suggestions": suggestions or [],
            "ticket": ticket,
            "progression": progression,
        }

    # ------------------------------------------------- hors procedure

    def _nouveau_sujet(self, etat, message, texte):
        """Aiguillage d'un message hors procedure.

        L'ordre compte : une question d'information ("comment declarer un
        sinistre ?") doit recevoir une reponse de la FAQ, alors qu'une
        demande d'action ("je veux declarer un sinistre") doit lancer la
        creation du dossier.
        """
        intention, _ = detecter_intention(message)
        grief = exprime_un_grief(message)

        # 1. Un numero de ticket dans le message -> suivi direct
        ticket_id = extraire_ticket(message)
        if ticket_id:
            return self._repondre_suivi(etat, ticket_id)

        # 2. Suivi de dossier sans numero. Exception : un message qui se
        #    plaint longuement du traitement ("personne ne répond, c'est
        #    inadmissible") appelle un dossier, pas une demande de numéro.
        if intention == "suivi_ticket" and not (grief and len(message) >= 40):
            etat.etape = ATTENTE_TICKET
            return self._reponse(
                "Bien sûr. Indiquez-moi votre **numéro de réclamation** "
                "(il ressemble à `REC1A2B3C4D`, il vous a été envoyé à la "
                "création du dossier).",
                intention=intention, etape=ATTENTE_TICKET,
                suggestions=["Je ne l'ai plus", "Annuler"])

        # 3. Politesse et meta-questions
        if intention == "salutation":
            etat.incompris = 0
            return self._reponse(
                "Bonjour 👋 Comment puis-je vous aider aujourd'hui ?",
                intention=intention, suggestions=SUGGESTIONS_ACCUEIL)
        if intention == "remerciement":
            return self._reponse(
                "Avec plaisir 😊 Autre chose pour vous ?",
                intention=intention, suggestions=SUGGESTIONS_ACCUEIL)
        if intention == "au_revoir":
            return self._reponse(
                "Merci de votre confiance et à très bientôt ! 👋\n"
                "L'agence reste joignable au **%s**." % AGENCE["standard"],
                intention=intention, suggestions=[])
        if intention == "aide":
            return self._message_aide(intention)
        if intention == "agent_humain":
            return self._reponse(
                "👤 **Parler à un conseiller**\n"
                "• Standard : **%s** (%s)\n"
                "• Urgence 24h/24 : **%s**\n"
                "• Sur place : %s\n\n"
                "Je peux aussi transmettre votre demande par écrit en ouvrant "
                "une réclamation : un conseiller vous rappelle."
                % (AGENCE["standard"], AGENCE["horaires"], AGENCE["urgence"],
                   AGENCE["adresse"]),
                intention=intention,
                suggestions=["Créer une réclamation", "Vos horaires"])

        entree, score_faq = evaluer_faq(message)
        scores = _scores(message, TYPES_RECLAMATION)
        categorie, score = (max(scores.items(), key=lambda c: c[1])
                            if scores else (None, 0))

        # 4. Question d'information : la FAQ passe avant toute action
        if entree and est_une_question(message):
            etat.incompris = 0
            return self._reponse(entree["reponse"],
                                 intention="faq:%s" % entree["id"],
                                 suggestions=entree.get("suggestions", []))

        # 5. Demande explicite d'ouvrir un dossier
        if intention == "creer_reclamation":
            return self._demarrer_reclamation(etat)

        # 6. Reponse quasi exacte en base pour une demande d'information :
        #    "je veux resilier mon contrat" ou "j'ai perdu mon attestation"
        #    attendent la procedure, pas l'ouverture d'un dossier. Un message
        #    qui exprime un mecontentement, lui, merite un dossier.
        if entree and score_faq >= SEUIL_FAQ_SUR and not grief:
            etat.incompris = 0
            return self._reponse(entree["reponse"],
                                 intention="faq:%s" % entree["id"],
                                 suggestions=entree.get("suggestions", []))

        # 7. Recit d'une situation personnelle -> proposer un dossier
        if parle_de_son_cas(message) and (score >= 4 or (score >= 3 and grief)):
            return self._proposer_reclamation(etat, message, categorie)

        # 8. Base de connaissances
        if entree:
            etat.incompris = 0
            return self._reponse(entree["reponse"],
                                 intention="faq:%s" % entree["id"],
                                 suggestions=entree.get("suggestions", []))

        # 9. Probleme identifie mais formule autrement
        if score >= 3 and len(message) >= 12:
            return self._proposer_reclamation(etat, message, categorie)

        # 10. Filet de securite : un long recit a la premiere personne est
        #     presque toujours une reclamation, meme si aucun mot-cle connu
        #     n'y figure. Mieux vaut proposer un dossier que dire "je n'ai
        #     pas compris".
        if len(message) >= 40 and parle_de_son_cas(message):
            return self._proposer_reclamation(etat, message,
                                              categorie or "Général")

        # 11. Rien compris
        etat.incompris += 1
        if etat.incompris >= 2:
            return self._reponse(
                "Je n'arrive pas à vous aider sur ce point 😕\n\n"
                "Un conseiller sera plus efficace : **%s** (%s). "
                "Je peux aussi ouvrir une réclamation pour qu'on vous rappelle."
                % (AGENCE["standard"], AGENCE["horaires"]),
                suggestions=["Créer une réclamation", "Que peux-tu faire ?"])
        return self._reponse(
            "Je n'ai pas bien saisi votre demande. Pouvez-vous la reformuler ?\n\n"
            "Voici ce que je traite le mieux :",
            suggestions=SUGGESTIONS_ACCUEIL)

    def _proposer_reclamation(self, etat, message, categorie):
        """Le message decrit un probleme : on garde le texte comme
        description et on propose d'ouvrir le dossier."""
        etat.donnees["description"] = message
        etat.donnees["type_reclamation"] = categorie or "Général"
        etat.etape = OFFRE
        etat.incompris = 0
        return self._reponse(
            "Je comprends, il s'agit d'un problème de type **%s** et je suis "
            "désolé pour la gêne occasionnée.\n\n"
            "Voulez-vous que **j'ouvre une réclamation officielle** ? Vous "
            "recevrez un numéro de suivi et un conseiller traitera votre "
            "dossier." % (categorie or "Général"),
            intention="proposition_reclamation", etape=OFFRE,
            suggestions=["Oui, ouvrir un dossier", "Non merci"])

    def _message_aide(self, intention="aide"):
        return self._reponse(
            "🤖 **Voici ce que je sais faire**\n"
            "• **Ouvrir une réclamation** et vous donner un numéro de suivi\n"
            "• **Suivre un dossier** existant à partir de son numéro\n"
            "• Expliquer la **déclaration d'un sinistre** et les pièces à fournir\n"
            "• Renseigner les **délais de remboursement**, les garanties, "
            "les franchises\n"
            "• Donner les **coordonnées et horaires** de l'agence\n\n"
            "Écrivez simplement votre demande en français courant.",
            intention=intention, suggestions=SUGGESTIONS_ACCUEIL)

    # ------------------------------------------------- suivi de dossier

    def _repondre_suivi(self, etat, ticket_id):
        etat.etape = IDLE
        if not self.chercher_ticket:
            return self._reponse(
                "Le suivi des dossiers n'est pas disponible pour le moment. "
                "Contactez l'agence au **%s**." % AGENCE["standard"],
                intention="suivi_ticket", suggestions=SUGGESTIONS_ACCUEIL)

        dossier = self.chercher_ticket(ticket_id)
        if not dossier:
            return self._reponse(
                "Je ne trouve aucune réclamation portant le numéro **%s** 🔎\n\n"
                "Vérifiez le numéro reçu à la création du dossier, ou "
                "contactez l'agence au **%s**."
                % (ticket_id, AGENCE["standard"]),
                intention="suivi_ticket",
                suggestions=["Créer une réclamation", "Parler à un conseiller"])

        etiquette = {"En attente": "🟡 En attente de traitement",
                     "Traitée": "🟢 Traitée",
                     "En cours": "🔵 En cours de traitement"}
        statut = dossier.get("statut", "En attente")
        return self._reponse(
            "📋 **Réclamation %s**\n"
            "• Statut : **%s**\n"
            "• Type : %s\n"
            "• Priorité : %s\n"
            "• Créée le : %s\n"
            "• Objet : %s\n\n%s"
            % (dossier.get("id", ticket_id),
               etiquette.get(statut, statut),
               dossier.get("type_reclamation", "Général"),
               dossier.get("priorite", "Normale"),
               dossier.get("date_creation", "—"),
               (dossier.get("description") or "")[:180],
               "Votre dossier a été traité, un conseiller vous a répondu."
               if statut == "Traitée" else
               "Un conseiller étudie votre dossier. Délai moyen : 48h ouvrées."),
            intention="suivi_ticket", ticket=dossier,
            suggestions=["Créer une réclamation", "Parler à un conseiller"])

    # ------------------------------------------------- procedure en cours

    def _poursuivre_dialogue(self, etat, message, texte):
        etape = etat.etape

        if etape == ATTENTE_TICKET:
            ticket_id = extraire_ticket(message)
            if ticket_id:
                return self._repondre_suivi(etat, ticket_id)
            etat.etape = IDLE
            return self._reponse(
                "Ce n'est pas un numéro de réclamation valide (format "
                "`REC` suivi de 8 caractères).\n\n"
                "Sans ce numéro, appelez l'agence au **%s** avec votre nom et "
                "votre date de déclaration." % AGENCE["standard"],
                intention="suivi_ticket",
                suggestions=["Créer une réclamation", "Parler à un conseiller"])

        if etape == PRECISIONS:
            # L'utilisateur complete (ou non) le message qui a declenche
            # l'ouverture du dossier
            if _repond_non(texte) or contient(texte, "c est tout") \
                    or contient(texte, "rien") or contient(texte, "suffisant"):
                return self._avancer(etat)
            if len(message.strip()) >= 5:
                etat.donnees["description"] = "%s\n\nPrécisions : %s" % (
                    etat.donnees.get("description", ""), message.strip())
                etat.donnees["type_reclamation"] = detecter_type_reclamation(
                    etat.donnees["description"], self.classifieur_ia)
            return self._avancer(etat)

        if etape == OFFRE:
            if _repond_oui(texte):
                return self._demarrer_reclamation(etat, precisions=True)
            if _repond_non(texte):
                etat.reinitialiser_flux()
                return self._reponse(
                    "Très bien, aucune réclamation n'a été créée. "
                    "Dites-moi si je peux vous aider autrement 🙂",
                    suggestions=SUGGESTIONS_ACCUEIL)
            # Ni oui ni non : on repart sur le message comme nouveau sujet
            etat.etape = IDLE
            return self._nouveau_sujet(etat, message, texte)

        if etape == CONFIRMATION:
            if _repond_oui(texte):
                return self._enregistrer_reclamation(etat)
            if contient(texte, "modifier") or contient(texte, "corriger"):
                etat.etape = MODIFICATION
                return self._reponse(
                    "Quelle information voulez-vous corriger ?",
                    intention="modification", etape=MODIFICATION,
                    suggestions=["Nom", "Prénom", "Email", "Téléphone",
                                 "Priorité", "Description"])
            if _repond_non(texte):
                etat.reinitialiser_flux()
                return self._reponse(
                    "D'accord, j'abandonne cette réclamation. "
                    "Rien n'a été enregistré.",
                    suggestions=SUGGESTIONS_ACCUEIL)
            return self._recapitulatif(etat,
                                       "Je n'ai pas compris. On valide ?")

        if etape == MODIFICATION:
            correspondances = {
                "nom": NOM, "prenom": PRENOM, "email": EMAIL, "mail": EMAIL,
                "telephone": TELEPHONE, "tel": TELEPHONE,
                "priorite": PRIORITE, "description": DESCRIPTION,
                "probleme": DESCRIPTION,
            }
            for mot, cible in correspondances.items():
                if contient(texte, mot):
                    etat.donnees.pop(CHAMP_PAR_ETAPE[cible], None)
                    etat.etape = cible
                    return self._demander(etat, cible)
            return self._reponse(
                "Précisez le champ à corriger.",
                intention="modification", etape=MODIFICATION,
                suggestions=["Nom", "Prénom", "Email", "Téléphone",
                             "Priorité", "Description"])

        # Etapes de collecte classiques
        return self._collecter(etat, message, texte)

    def _demarrer_reclamation(self, etat, precisions=False):
        etat.tentatives = 0
        etat.incompris = 0
        # Les informations déjà connues (client connecté, message initial) ne
        # seront pas redemandées : la progression ne compte donc que les
        # questions qui seront réellement posées.
        etat.parcours = [etape for etape in ETAPES_COLLECTE
                         if not etat.donnees.get(CHAMP_PAR_ETAPE[etape])]
        # Le dossier part du message spontané de l'utilisateur : on lui laisse
        # la possibilité de le compléter avant de passer aux coordonnées.
        if precisions and etat.donnees.get("description"):
            etat.etape = PRECISIONS
            return self._reponse(
                "Parfait, j'ouvre le dossier 📂\n\n"
                "Souhaitez-vous **ajouter des précisions** (date, lieu, "
                "immatriculation, montant, numéro de contrat) ? Sinon "
                "répondez « non » et je passe à vos coordonnées.",
                intention="collecte", etape=PRECISIONS,
                suggestions=["Non, c'est tout", "Annuler"])
        return self._avancer(etat)

    def _prochaine_etape(self, etat):
        """Premiere information encore manquante, sinon la confirmation."""
        for etape in ETAPES_COLLECTE:
            if not etat.donnees.get(CHAMP_PAR_ETAPE[etape]):
                return etape
        return CONFIRMATION

    def _avancer(self, etat):
        etape = self._prochaine_etape(etat)
        etat.etape = etape
        if etape == CONFIRMATION:
            return self._recapitulatif(etat)
        return self._demander(etat, etape)

    def _progression(self, etat):
        parcours = etat.parcours or ETAPES_COLLECTE
        total = len(parcours)
        if not total:
            return None
        position = (parcours.index(etat.etape) + 1
                    if etat.etape in parcours else total)
        return {"etape": position, "total": total}

    def _demander(self, etat, etape, prefixe=""):
        """Question posee pour obtenir l'information de l'etape en cours."""
        questions = {
            DESCRIPTION: ("📝 Décrivez-moi votre problème le plus précisément "
                          "possible (dates, montants, immatriculation, "
                          "numéro de contrat...).", []),
            NOM: ("👤 Quel est votre **nom de famille** ?", []),
            PRENOM: ("👤 Et votre **prénom** ?", []),
            EMAIL: ("📧 Votre **adresse email** ? C'est là que sera envoyée "
                    "la confirmation.", []),
            TELEPHONE: ("📱 Votre **numéro de téléphone** ? "
                        "(vous pouvez écrire « passer »)",
                        ["Passer cette étape"]),
            PRIORITE: ("⚡ Quel est le **niveau d'urgence** ?",
                       ["🟢 Normale", "🟡 Haute", "🔴 Urgente"]),
        }
        texte, suggestions = questions[etape]
        return self._reponse(prefixe + texte, intention="collecte", etape=etape,
                             suggestions=suggestions or ["Annuler"],
                             progression=self._progression(etat))

    def _collecter(self, etat, message, texte):
        """Valide la reponse de l'utilisateur pour l'etape en cours."""
        etape = etat.etape
        valeur, erreur = None, None

        if etape == DESCRIPTION:
            if len(message.strip()) < 10:
                erreur = ("Quelques mots de plus m'aideraient à qualifier "
                          "votre dossier (au moins une phrase).")
            else:
                valeur = message.strip()
                etat.donnees["type_reclamation"] = detecter_type_reclamation(
                    valeur, self.classifieur_ia)
                # Coordonnees glissees dans la description : on les recupere
                email = extraire_email(message)
                if email and not etat.donnees.get("email"):
                    etat.donnees["email"] = email
                prenom, nom = extraire_identite(message)
                if prenom and not etat.donnees.get("prenom"):
                    etat.donnees["prenom"] = prenom
                if nom and not etat.donnees.get("nom"):
                    etat.donnees["nom"] = nom

        elif etape in (NOM, PRENOM):
            valeur = valider_nom(message)
            if not valeur:
                erreur = ("Ce %s ne semble pas valide (lettres uniquement, "
                          "2 caractères minimum)."
                          % ("nom" if etape == NOM else "prénom"))

        elif etape == EMAIL:
            valeur = extraire_email(message)
            if not valeur:
                erreur = "Cette adresse email est incorrecte. Exemple : nom@exemple.tn"

        elif etape == TELEPHONE:
            if any(contient(texte, mot) for mot in PASSER):
                valeur = "Non renseigné"
            else:
                valeur = extraire_telephone(message)
                if not valeur:
                    erreur = ("Ce numéro ne semble pas valide : "
                              "8 chiffres attendus (ex. 98 765 432).")

        elif etape == PRIORITE:
            valeur = extraire_priorite(message)
            if not valeur:
                erreur = "Choisissez : Normale, Haute ou Urgente."

        if erreur:
            etat.tentatives += 1
            if etat.tentatives >= 3:
                etat.reinitialiser_flux()
                return self._reponse(
                    "Nous avons du mal à nous comprendre 😅 J'arrête ici pour "
                    "ne rien enregistrer d'erroné.\n\n"
                    "Le formulaire **« Nouvelle Réclamation »** ou l'agence au "
                    "**%s** seront plus simples." % AGENCE["standard"],
                    suggestions=SUGGESTIONS_ACCUEIL)
            return self._reponse("⚠️ %s" % erreur, intention="validation",
                                 etape=etape, suggestions=["Annuler"],
                                 progression=self._progression(etat))

        etat.tentatives = 0
        etat.donnees[CHAMP_PAR_ETAPE[etape]] = valeur
        return self._avancer(etat)

    def _recapitulatif(self, etat, entete=None):
        donnees = etat.donnees
        etat.etape = CONFIRMATION
        description = donnees.get("description", "")
        if len(description) > 200:
            description = description[:200] + "…"
        return self._reponse(
            "%s\n\n"
            "• **Type** : %s\n"
            "• **Nom** : %s %s\n"
            "• **Email** : %s\n"
            "• **Téléphone** : %s\n"
            "• **Priorité** : %s\n"
            "• **Objet** : %s\n\n"
            "Je valide et j'enregistre ?"
            % (entete or "✅ **Récapitulatif de votre réclamation**",
               donnees.get("type_reclamation", "Général"),
               donnees.get("prenom", ""), donnees.get("nom", ""),
               donnees.get("email", "—"),
               donnees.get("telephone", "Non renseigné"),
               donnees.get("priorite", "Normale"), description),
            intention="confirmation", etape=CONFIRMATION,
            suggestions=["✅ Confirmer", "✏️ Modifier", "❌ Annuler"])

    def _enregistrer_reclamation(self, etat):
        donnees = dict(etat.donnees)
        if not self.creer_ticket:
            etat.reinitialiser_flux()
            return self._reponse(
                "Impossible d'enregistrer la réclamation : le service est "
                "momentanément indisponible. Merci d'utiliser l'onglet "
                "**Nouvelle Réclamation** ou d'appeler le **%s**."
                % AGENCE["standard"], suggestions=SUGGESTIONS_ACCUEIL)

        if donnees.get("telephone") == "Non renseigné":
            donnees["telephone"] = ""

        try:
            ticket_id = self.creer_ticket(donnees)
        except Exception as erreur:
            print("Erreur creation reclamation depuis le chatbot : %s" % erreur)
            ticket_id = None

        if not ticket_id:
            etat.reinitialiser_flux()
            return self._reponse(
                "❌ L'enregistrement a échoué. Réessayez dans un instant ou "
                "utilisez l'onglet **Nouvelle Réclamation**.",
                suggestions=SUGGESTIONS_ACCUEIL)

        etat.reinitialiser_flux()
        return self._reponse(
            "🎉 **Votre réclamation est enregistrée !**\n\n"
            "• **Numéro de suivi : %s** — notez-le précieusement\n"
            "• Type : %s\n"
            "• Priorité : %s\n"
            "• Date : %s\n\n"
            "Un conseiller étudie votre dossier (délai moyen **48h ouvrées**) "
            "et vous répond à **%s**.\n\n"
            "Revenez quand vous voulez avec ce numéro pour suivre l'avancement."
            % (ticket_id, donnees.get("type_reclamation", "Général"),
               donnees.get("priorite", "Normale"),
               datetime.now().strftime("%d/%m/%Y à %H:%M"),
               donnees.get("email", "votre email")),
            intention="reclamation_creee",
            ticket={"id": ticket_id,
                    "type_reclamation": donnees.get("type_reclamation"),
                    "priorite": donnees.get("priorite")},
            suggestions=["Suivre ma réclamation", "Merci !"])
