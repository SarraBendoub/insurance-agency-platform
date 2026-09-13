// ===== FONCTIONS DE GESTION DE L'AUTHENTIFICATION =====

/**
 * Affiche le formulaire d'inscription et masque le formulaire de connexion
 */
function showSignup() {
    document.getElementById('loginPage').style.display = 'none';
    document.getElementById('signupPage').style.display = 'flex';
}

/**
 * Affiche le formulaire de connexion et masque le formulaire d'inscription
 */
function showLogin() {
    document.getElementById('signupPage').style.display = 'none';
    document.getElementById('loginPage').style.display = 'block';
}

/**
 * Remplit automatiquement les champs de connexion avec des identifiants de démonstration
 * @param {string} username - Nom d'utilisateur de démonstration
 * @param {string} password - Mot de passe de démonstration
 */
function fillDemoCredentials(username, password) {
    document.getElementById('username').value = username;
    document.getElementById('password').value = password;
}

// NOTE : la connexion et la déconnexion sont gérées plus bas, par les
// fonctions loginUser() / showApp() / logout() qui interrogent l'API Flask.
// Les versions qui se trouvaient ici comparaient les identifiants en dur
// dans le navigateur : elles s'exécutaient EN PLUS de la vraie connexion et
// ouvraient l'application sans démarrer l'assistant ni charger le profil.

// ===== FONCTIONS DE NAVIGATION =====

// NOTE : showSection() est définie plus bas, dans la section consacrée à la
// navigation de l'application. La version qui se trouvait ici faisait doublon
// et s'appuyait sur la variable globale `event`, indisponible lors d'un appel
// programmatique (depuis showApp) : aucun onglet n'était alors surligné.

// ===== GESTION DU FORMULAIRE DE RÉCLAMATION =====

/**
 * Gère la soumission du formulaire de réclamation
 */
document.getElementById('reclamationForm').addEventListener('submit', function(e) {
    e.preventDefault();
    document.getElementById('formSuccess').innerHTML = 
        '<div class="success-message">Votre réclamation a été soumise avec succès !</div>';
});

// NOTE : la gestion du chat se trouve plus bas, dans la section
// « ASSISTANT CONVERSATIONNEL ». L'ancienne version simulée (qui répondait
// toujours « Notre équipe vous répondra bientôt ») a été supprimée : elle
// faisait doublon et masquait la vraie implémentation.

// ===== FONCTIONS DE FILTRAGE POUR LE DASHBOARD ADMIN =====

/**
 * Filtre les réclamations en fonction des critères de recherche
 * (Fonction à implémenter selon les besoins réels)
 */
function filterReclamations() {
    // Implémentation à compléter selon les besoins
    console.log("Filtrage des réclamations...");
}

// ===== INITIALISATION =====

// Initialisation des écouteurs d'événements supplémentaires
document.addEventListener('DOMContentLoaded', function() {
    // Initialisations supplémentaires peuvent être ajoutées ici
});

// Configuration API avec détection automatique
let API_BASE_URL = 'http://localhost:5000/api';
let API_AVAILABLE = false;

// Base de données simulée d'utilisateurs (extensible)
let users = [
    { id: 1, username: 'user', password: 'pass', nom: 'Dupont', prenom: 'Jean', role: 'client', email: 'jean.dupont@email.com' },
    { id: 2, username: 'madame_manel', password: 'admin', nom: 'Manel', prenom: 'Madame', role: 'admin', email: 'madame.manel@admin.com' }
];


// Stockage local pour simuler une session (sans localStorage)
const storage = {
    data: {},
    setItem: (key, value) => {
        storage.data[key] = JSON.stringify(value);
    },
    getItem: (key) => {
        const item = storage.data[key];
        return item ? JSON.parse(item) : null;
    },
    removeItem: (key) => {
        delete storage.data[key];
    }
};

// Variables globales
let reclamations = [];
let currentUser = null;
let currentSection = 'chatbot';

// Fonctions utilitaires pour les appels API
async function apiCall(endpoint, options = {}) {
    try {
        const response = await fetch(`${API_BASE_URL}${endpoint}`, {
            headers: {
                'Content-Type': 'application/json',
                ...options.headers
            },
            ...options
        });
        
        if (!response.ok) {
            throw new Error(`Erreur API: ${response.status}`);
        }
        
        return await response.json();
    } catch (error) {
        console.error('Erreur API:', error);
        throw error;
    }
}

// Test de connexion à l'API au démarrage
async function testApiConnection() {
    try {
        const response = await fetch(`${API_BASE_URL}/health`);
        if (response.ok) {
            const data = await response.json();
            API_AVAILABLE = true;
            console.log('✅ Connexion à l\'API Flask établie:', data.message);
            return true;
        }
    } catch (error) {
        console.warn('⚠️ Impossible de se connecter à l\'API Flask sur port 5000');
        
        // Tenter sur le port 3000 au cas où
        try {
            API_BASE_URL = 'http://localhost:3000/api';
            const response = await fetch(`${API_BASE_URL}/health`);
            if (response.ok) {
                API_AVAILABLE = true;
                console.log('✅ API Flask trouvée sur port 3000');
                return true;
            }
        } catch (error2) {
            console.warn('⚠️ API non trouvée sur port 3000 non plus');
        }
        
        API_AVAILABLE = false;
        console.warn('⚠️ Mode hors ligne activé - utilisation des données simulées');
        return false;
    }
}

// Vérifier l'état d'authentification au chargement
function checkAuth() {
    const user = storage.getItem('currentUser');
    if (user) {
        currentUser = user;
        showApp();
    } else {
        showLogin();
    }
}

// Afficher la page de connexion
function showLogin() {
    document.getElementById('loginPage').style.display = 'block';
    document.getElementById('signupPage').style.display = 'none';
    document.getElementById('app').style.display = 'none';
    
    // Afficher les identifiants de démonstration
    showDemoCredentials();
}

// Afficher la page d'inscription
function showSignup() {
    document.getElementById('loginPage').style.display = 'none';
    document.getElementById('signupPage').style.display = 'block';
    document.getElementById('app').style.display = 'none';
}

// Afficher les identifiants de démonstration
function showDemoCredentials() {
    const loginPage = document.getElementById('loginPage');
    if (!document.getElementById('demoCredentials')) {
        const demoDiv = document.createElement('div');
        demoDiv.id = 'demoCredentials';
        demoDiv.innerHTML = `
            <div style="background: #e3f2fd; padding: 15px; border-radius: 8px; margin-top: 15px; border-left: 4px solid #2196f3;">
                <h4 style="margin: 0 0 10px 0; color: #1976d2;">🔑 Comptes de démonstration :</h4>
                <div style="display: flex; gap: 20px; flex-wrap: wrap;">
                    <div style="background: white; padding: 10px; border-radius: 5px; border: 1px solid #ddd;">
                        <strong>👤 Client :</strong><br>
                        Utilisateur: <code>user</code><br>
                        Mot de passe: <code>pass</code>
                        <button onclick="fillLogin('user', 'pass')" style="margin-left: 10px; padding: 2px 8px; font-size: 12px;">Remplir</button>
                    </div>
                    <div style="background: white; padding: 10px; border-radius: 5px; border: 1px solid #ddd;">
                        <strong>👨‍💼 Admin :</strong><br>
                        Utilisateur: <code>admin</code><br>
                        Mot de passe: <code>admin</code>
                        <button onclick="fillLogin('admin', 'admin')" style="margin-left: 10px; padding: 2px 8px; font-size: 12px;">Remplir</button>
                    </div>
                </div>
                <p style="margin: 10px 0 0 0; font-size: 14px; color: #666;">
                    Ou <a href="#" onclick="showSignup()" style="color: #2196f3;">créez un nouveau compte</a>
                </p>
            </div>
        `;
        loginPage.appendChild(demoDiv);
    }
}

// Remplir automatiquement les champs de connexion
function fillLogin(username, password) {
    document.getElementById('username').value = username;
    document.getElementById('password').value = password;
}

// Afficher l'application
async function showApp() {
    document.getElementById('loginPage').style.display = 'none';
    document.getElementById('signupPage').style.display = 'none';
    document.getElementById('app').style.display = 'block';
    
    // Afficher les informations utilisateur
    document.getElementById('userWelcome').textContent = `Bienvenue ${currentUser.prenom} ${currentUser.nom}`;
    
    // Charger les réclamations depuis l'API
    await loadReclamations();
    
    // Démarrer l'assistant (message d'accueil personnalisé)
    await initialiserChat();

    // Afficher l'interface appropriée selon le rôle
    if (currentUser.role === 'client') {
        document.getElementById('clientTabs').style.display = 'flex';
        document.getElementById('adminTabs').style.display = 'none';
        showSection('chatbot');
    } else if (currentUser.role === 'admin') {
        document.getElementById('clientTabs').style.display = 'none';
        document.getElementById('adminTabs').style.display = 'flex';
        showSection('dashboard');
        updateDashboard();
    }
}

// Charger les réclamations depuis l'API
async function loadReclamations() {
    if (!API_AVAILABLE) {
        console.log('📂 Utilisation des données simulées (API non disponible)');
        // Données simulées plus complètes
        reclamations = [
            { id: "REC001", nom: "Dupont", prenom: "Jean", email: "jean.dupont@email.com", telephone: "0123456789", description: "Problème de connexion", priorite: "Haute", statut: "En attente", dateCreation: "15/05/2023", typeReclamation: "Service client" },
            { id: "REC002", nom: "Martin", prenom: "Sophie", email: "sophie.martin@email.com", telephone: "0987654321", description: "Demande de remboursement", priorite: "Normale", statut: "Traitée", dateCreation: "14/05/2023", typeReclamation: "Remboursement" },
            { id: "REC003", nom: "Bernard", prenom: "Pierre", email: "pierre.bernard@email.com", telephone: "0654321987", description: "Produit défectueux", priorite: "Urgente", statut: "En attente", dateCreation: "16/05/2023", typeReclamation: "Produit défectueux" }
        ];
        return;
    }
    
    try {
        const data = await apiCall('/reclamations');
        reclamations = data;
        console.log('📋 Réclamations chargées depuis l\'API:', reclamations.length);
    } catch (error) {
        console.error('❌ Erreur lors du chargement des réclamations:', error);
        // Fallback avec données simulées
        reclamations = [
            { id: "REC001", nom: "Dupont", prenom: "Jean", email: "jean.dupont@email.com", telephone: "0123456789", description: "Problème de connexion", priorite: "Haute", statut: "En attente", dateCreation: "15/05/2023", typeReclamation: "Service client" },
            { id: "REC002", nom: "Martin", prenom: "Sophie", email: "sophie.martin@email.com", telephone: "0987654321", description: "Demande de remboursement", priorite: "Normale", statut: "Traitée", dateCreation: "14/05/2023", typeReclamation: "Remboursement" },
            { id: "REC003", nom: "Bernard", prenom: "Pierre", email: "pierre.bernard@email.com", telephone: "0654321987", description: "Produit défectueux", priorite: "Urgente", statut: "En attente", dateCreation: "16/05/2023", typeReclamation: "Produit défectueux" }
        ];
    }
}

// Fonction d'inscription avec appel API
async function registerUser(userData) {
    if (!API_AVAILABLE) {
        // Fallback local si API non disponible
        const existingUser = users.find(u => u.username === userData.username || u.email === userData.email);
        if (existingUser) {
            return { success: false, message: 'Un utilisateur avec ce nom ou email existe déjà (mode local)' };
        }
        
        const newUser = {
            id: users.length + 1,
            username: userData.username,
            password: userData.password,
            nom: userData.nom,
            prenom: userData.prenom,
            email: userData.email,
            role: 'client'
        };
        
        users.push(newUser);
        return { success: true, message: 'Compte créé avec succès (mode local)' };
    }
    
    try {
        // Appel à l'API Flask pour l'inscription
        const response = await apiCall('/auth/register', {
            method: 'POST',
            body: JSON.stringify(userData)
        });
        
        console.log('✅ Inscription réussie:', response.username);
        return { success: true, message: response.message };
        
    } catch (error) {
        console.error('❌ Erreur inscription:', error);
        
        // Extraire le message d'erreur de l'API
        let errorMessage = 'Erreur lors de la création du compte';
        if (error.message.includes('409')) {
            errorMessage = 'Un utilisateur avec ce nom d\'utilisateur ou email existe déjà';
        } else if (error.message.includes('400')) {
            errorMessage = 'Tous les champs sont obligatoires';
        }
        
        return { success: false, message: errorMessage };
    }
}

// Gérer la connexion avec API
async function loginUser(username, password) {
    if (!API_AVAILABLE) {
        // Authentification locale si API non disponible
        const user = users.find(u => u.username === username && u.password === password);
        return user ? { success: true, user: {...user} } : { success: false, message: 'Identifiants incorrects (mode local)' };
    }
    
    try {
        // Appel à l'API Flask pour la connexion
        const response = await apiCall('/auth/login', {
            method: 'POST',
            body: JSON.stringify({ username, password })
        });
        
        console.log('✅ Connexion API réussie:', response.user.username);
        return { success: true, user: response.user };
        
    } catch (error) {
        console.error('❌ Erreur connexion API:', error);
        
        // Fallback vers l'authentification locale
        console.log('🔄 Tentative d\'authentification locale...');
        const user = users.find(u => u.username === username && u.password === password);
        
        if (user) {
            return { success: true, user: {...user} };
        } else {
            return { success: false, message: 'Identifiants incorrects' };
        }
    }
}

// Gérer la soumission du formulaire de connexion
document.addEventListener('DOMContentLoaded', function() {
    // Formulaire de connexion
    const loginForm = document.getElementById('loginForm');
    if (loginForm) {
        loginForm.addEventListener('submit', async function(e) {
            e.preventDefault();
            const username = document.getElementById('username').value;
            const password = document.getElementById('password').value;
            
            // Désactiver le bouton pendant la connexion
            const submitBtn = loginForm.querySelector('button[type="submit"]');
            const originalText = submitBtn.textContent;
            submitBtn.disabled = true;
            submitBtn.textContent = 'Connexion...';
            
            try {
                const result = await loginUser(username, password);
                
                if (result.success) {
                    // Connexion réussie
                    currentUser = result.user;
                    delete currentUser.password; // Sécurité
                    
                    storage.setItem('currentUser', currentUser);
                    document.getElementById('loginError').style.display = 'none';
                    showApp();
                } else {
                    // Échec de la connexion
                    document.getElementById('loginError').textContent = result.message;
                    document.getElementById('loginError').style.display = 'block';
                }
            } catch (error) {
                document.getElementById('loginError').textContent = 'Erreur de connexion. Veuillez réessayer.';
                document.getElementById('loginError').style.display = 'block';
            } finally {
                // Réactiver le bouton
                submitBtn.disabled = false;
                submitBtn.textContent = originalText;
            }
        });
    }
    
    // Formulaire d'inscription
    const signupForm = document.getElementById('signupForm');
    if (signupForm) {
        signupForm.addEventListener('submit', async function(e) {
            e.preventDefault();
            
            // Désactiver le bouton pendant l'inscription
            const submitBtn = signupForm.querySelector('button[type="submit"]');
            const originalText = submitBtn.textContent;
            submitBtn.disabled = true;
            submitBtn.textContent = 'Création...';
            
            const userData = {
                username: document.getElementById('signupUsername').value,
                password: document.getElementById('signupPassword').value,
                nom: document.getElementById('signupNom').value,
                prenom: document.getElementById('signupPrenom').value,
                email: document.getElementById('signupEmail').value
            };
            
            try {
                const result = await registerUser(userData);
                
                if (result.success) {
                    alert('✅ ' + result.message + '\nVous pouvez maintenant vous connecter.');
                    signupForm.reset();
                    document.getElementById('signupError').style.display = 'none';
                    showLogin();
                } else {
                    document.getElementById('signupError').textContent = result.message;
                    document.getElementById('signupError').style.display = 'block';
                }
            } catch (error) {
                document.getElementById('signupError').textContent = 'Erreur lors de la création du compte.';
                document.getElementById('signupError').style.display = 'block';
            } finally {
                // Réactiver le bouton
                submitBtn.disabled = false;
                submitBtn.textContent = originalText;
            }
        });
    }
});

// Déconnexion
function logout() {
    storage.removeItem('currentUser');
    currentUser = null;

    // La conversation appartient à l'utilisateur qui part : on la referme
    // pour que le client suivant reparte d'une session vierge
    viderHistorique();
    chatSessionId = null;
    try { sessionStorage.removeItem(CHAT_SESSION_KEY); } catch (e) {}
    const fil = document.getElementById('chatMessages');
    if (fil) fil.innerHTML = '';

    showLogin();
}

/**
 * Affiche une section et surligne l'onglet correspondant.
 * @param {string} section - id de la section ('chatbot', 'form', 'dashboard')
 * @param {HTMLElement} [onglet] - l'onglet cliqué (passé via `this`)
 */
function showSection(section, onglet) {
    document.querySelectorAll('.chatbot-section, .form-section, .dashboard-section')
        .forEach(el => el.classList.remove('active'));
    document.querySelectorAll('.tab').forEach(tab => tab.classList.remove('active'));

    const cible = document.getElementById(section);
    if (cible) cible.classList.add('active');

    // Appel programmatique (depuis showApp) : on retrouve l'onglet visible
    // qui pointe vers cette section, faute de clic à l'origine de l'appel.
    if (!onglet) {
        onglet = Array.from(document.querySelectorAll('.tab')).find(tab =>
            (tab.getAttribute('onclick') || '').includes(`'${section}'`) &&
            tab.offsetParent !== null);
    }
    if (onglet) onglet.classList.add('active');

    currentSection = section;

    if (section === 'dashboard') {
        updateDashboard();
    }
}

// =====================================================================
// ASSISTANT CONVERSATIONNEL
// =====================================================================
// L'identifiant de session est la clé de tout : c'est lui qui permet au
// serveur de se souvenir de l'étape en cours (ancienne version : il n'était
// jamais envoyé, le bot repartait donc de zéro à chaque message).

const CHAT_SESSION_KEY = 'chatSessionId';
const CHAT_HISTORIQUE_KEY = 'chatHistorique';
const CHAT_SUGGESTIONS_KEY = 'chatSuggestions';

let chatSessionId = null;
let chatEnCours = false;          // évite les doubles envois
let chatEtape = 'idle';

/**
 * Récupère (ou crée) l'identifiant de session, conservé pendant la durée
 * de l'onglet pour survivre à un rafraîchissement de page.
 */
function getChatSessionId() {
    if (chatSessionId) return chatSessionId;
    try {
        chatSessionId = sessionStorage.getItem(CHAT_SESSION_KEY);
    } catch (e) {
        chatSessionId = null;      // navigation privée : on reste en mémoire
    }
    if (!chatSessionId) {
        chatSessionId = 'sess-' + Date.now() + '-' +
            Math.random().toString(36).slice(2, 10);
        try { sessionStorage.setItem(CHAT_SESSION_KEY, chatSessionId); } catch (e) {}
    }
    return chatSessionId;
}

/** Coordonnées du client connecté : le bot ne les redemandera pas. */
function getChatUtilisateur() {
    if (!currentUser) return null;
    return {
        nom: currentUser.nom || '',
        prenom: currentUser.prenom || '',
        email: currentUser.email || '',
        telephone: currentUser.telephone || '',
        role: currentUser.role || 'client'
    };
}

/**
 * Rendu du texte de l'assistant : **gras**, `code`, listes à puces et
 * sauts de ligne. Tout est échappé au préalable : aucun HTML venant du
 * serveur n'est interprété.
 */
function formaterMessage(texte) {
    const echappe = String(texte)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;');

    return echappe
        .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
        .replace(/`([^`]+)`/g, '<code>$1</code>')
        .replace(/\n/g, '<br>');
}

/** Heure courte affichée sous chaque message. */
function heureCourante() {
    return new Date().toLocaleTimeString('fr-FR',
        { hour: '2-digit', minute: '2-digit' });
}

/**
 * Ajoute une bulle dans le fil de discussion.
 * @param {string} texte - contenu du message
 * @param {string} auteur - 'user' ou 'bot'
 * @param {boolean} historiser - false pour les messages volatils
 */
function addMessage(texte, auteur, historiser = true) {
    const fil = document.getElementById('chatMessages');
    if (!fil) return;

    const bulle = document.createElement('div');
    bulle.className = `message ${auteur}-message`;

    const contenu = document.createElement('div');
    contenu.className = 'message-content';
    // L'utilisateur ne peut pas injecter de HTML : son texte reste du texte
    if (auteur === 'bot') {
        contenu.innerHTML = formaterMessage(texte);
    } else {
        contenu.textContent = texte;
    }
    bulle.appendChild(contenu);

    const heure = document.createElement('span');
    heure.className = 'message-time';
    heure.textContent = heureCourante();
    bulle.appendChild(heure);

    fil.appendChild(bulle);
    defilerEnBas();

    if (historiser) enregistrerHistorique(texte, auteur);
}

/** Défilement fluide vers le dernier message. */
function defilerEnBas() {
    const fil = document.getElementById('chatMessages');
    if (fil) fil.scrollTo({ top: fil.scrollHeight, behavior: 'smooth' });
}

/** Trois points animés pendant que le serveur réfléchit. */
function afficherIndicateurFrappe() {
    const fil = document.getElementById('chatMessages');
    if (!fil || document.getElementById('typingIndicator')) return;

    const bulle = document.createElement('div');
    bulle.id = 'typingIndicator';
    bulle.className = 'message bot-message typing-indicator';
    bulle.setAttribute('aria-label', 'L\'assistant écrit');
    bulle.innerHTML = '<span></span><span></span><span></span>';
    fil.appendChild(bulle);
    defilerEnBas();
}

function masquerIndicateurFrappe() {
    const indicateur = document.getElementById('typingIndicator');
    if (indicateur) indicateur.remove();
}

/** Boutons de réponse rapide proposés par l'assistant. */
function afficherSuggestions(suggestions) {
    const zone = document.getElementById('chatSuggestions');
    if (!zone) return;

    // Mémorisées pour être restaurées après un rafraîchissement de page
    try {
        sessionStorage.setItem(CHAT_SUGGESTIONS_KEY,
            JSON.stringify(suggestions || []));
    } catch (e) {}

    zone.innerHTML = '';
    if (!suggestions || !suggestions.length) {
        zone.hidden = true;
        return;
    }

    suggestions.forEach(libelle => {
        const bouton = document.createElement('button');
        bouton.type = 'button';
        bouton.className = 'suggestion-chip';
        bouton.textContent = libelle;
        bouton.onclick = () => sendMessage(libelle);
        zone.appendChild(bouton);
    });
    zone.hidden = false;
}

/** Barre de progression pendant la collecte des informations. */
function afficherProgression(progression) {
    const barre = document.getElementById('chatProgress');
    const remplissage = document.getElementById('chatProgressFill');
    const libelle = document.getElementById('chatProgressLabel');
    if (!barre || !remplissage || !libelle) return;

    if (!progression) {
        barre.hidden = true;
        return;
    }
    const pourcentage = Math.round(100 * progression.etape / progression.total);
    remplissage.style.width = pourcentage + '%';
    libelle.textContent = `Réclamation — étape ${progression.etape}/${progression.total}`;
    barre.hidden = false;
}

/** Indicateur « En ligne » / « Hors ligne » de l'en-tête. */
function majStatutChat(enLigne) {
    const statut = document.getElementById('chatStatus');
    if (!statut) return;
    statut.classList.toggle('offline', !enLigne);
    statut.innerHTML = '<i class="status-dot"></i> ' +
        (enLigne ? 'En ligne' : 'Hors ligne — réponses limitées');
}

// ----- Historique local : la conversation survit à un changement d'onglet --

function enregistrerHistorique(texte, auteur) {
    try {
        const historique = JSON.parse(
            sessionStorage.getItem(CHAT_HISTORIQUE_KEY) || '[]');
        historique.push({ texte, auteur, heure: heureCourante() });
        // On borne la taille pour ne pas saturer le stockage de l'onglet
        sessionStorage.setItem(CHAT_HISTORIQUE_KEY,
            JSON.stringify(historique.slice(-60)));
    } catch (e) { /* stockage indisponible : on continue sans historique */ }
}

function restaurerHistorique() {
    let historique = [];
    try {
        historique = JSON.parse(
            sessionStorage.getItem(CHAT_HISTORIQUE_KEY) || '[]');
    } catch (e) { return false; }
    if (!historique.length) return false;

    const fil = document.getElementById('chatMessages');
    fil.innerHTML = '';
    historique.forEach(entree => {
        const bulle = document.createElement('div');
        bulle.className = `message ${entree.auteur}-message`;
        const contenu = document.createElement('div');
        contenu.className = 'message-content';
        if (entree.auteur === 'bot') {
            contenu.innerHTML = formaterMessage(entree.texte);
        } else {
            contenu.textContent = entree.texte;
        }
        bulle.appendChild(contenu);
        const heure = document.createElement('span');
        heure.className = 'message-time';
        heure.textContent = entree.heure || '';
        bulle.appendChild(heure);
        fil.appendChild(bulle);
    });

    // On remet aussi les réponses rapides de la dernière question posée
    try {
        afficherSuggestions(JSON.parse(
            sessionStorage.getItem(CHAT_SUGGESTIONS_KEY) || '[]'));
    } catch (e) {}

    defilerEnBas();
    return true;
}

function viderHistorique() {
    try {
        sessionStorage.removeItem(CHAT_HISTORIQUE_KEY);
        sessionStorage.removeItem(CHAT_SUGGESTIONS_KEY);
    } catch (e) {}
}

// ----- Envoi d'un message -------------------------------------------------

/**
 * Envoie un message à l'assistant.
 * @param {string} [texteImpose] - utilisé par les boutons de suggestion
 */
async function sendMessage(texteImpose) {
    const champ = document.getElementById('chatInput');
    const bouton = document.getElementById('chatSendBtn');
    const message = (texteImpose !== undefined ? texteImpose : champ.value).trim();

    if (!message || chatEnCours) return;

    // La puce « Réessayer » relance la connexion plutôt que d'envoyer un
    // message que l'assistant ne saurait pas interpréter
    if (message === 'Réessayer') {
        afficherSuggestions([]);
        await initialiserChat();
        return;
    }

    addMessage(message, 'user');
    if (texteImpose === undefined) {
        champ.value = '';
        ajusterHauteurChamp();
    }
    afficherSuggestions([]);

    chatEnCours = true;
    if (bouton) bouton.disabled = true;
    afficherIndicateurFrappe();

    try {
        const reponse = await apiCall('/chatbot', {
            method: 'POST',
            body: JSON.stringify({
                message: message,
                session_id: getChatSessionId(),
                user: getChatUtilisateur()
            })
        });

        masquerIndicateurFrappe();
        addMessage(reponse.response, 'bot');
        afficherSuggestions(reponse.suggestions);
        afficherProgression(reponse.progression);
        chatEtape = reponse.etape || 'idle';
        majStatutChat(true);

        // Une réclamation vient d'être créée : le dashboard doit la voir
        if (reponse.ticket && reponse.intention === 'reclamation_creee') {
            await loadReclamations();
            if (currentUser && currentUser.role === 'admin') updateDashboard();
        }
    } catch (erreur) {
        console.error('❌ Erreur chatbot:', erreur);
        masquerIndicateurFrappe();
        majStatutChat(false);
        addMessage(
            "Je n'arrive pas à joindre le serveur pour le moment. " +
            "Vérifiez que l'API est démarrée (`python app.py`), ou contactez " +
            "l'agence au **71 902 818**.", 'bot');
        afficherSuggestions(['Réessayer']);
    } finally {
        chatEnCours = false;
        if (bouton) bouton.disabled = false;
        if (champ) champ.focus();
    }
}

/** Entrée = envoyer, Maj+Entrée = nouvelle ligne. */
function handleChatKeyPress(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        sendMessage();
    }
}

/** La zone de saisie grandit avec le texte, jusqu'à 5 lignes. */
function ajusterHauteurChamp() {
    const champ = document.getElementById('chatInput');
    if (!champ) return;
    champ.style.height = 'auto';
    champ.style.height = Math.min(champ.scrollHeight, 120) + 'px';
}

/** Repart d'une conversation vierge (état serveur compris). */
async function resetConversation() {
    const fil = document.getElementById('chatMessages');
    if (fil) fil.innerHTML = '';
    viderHistorique();
    afficherProgression(null);

    try {
        const reponse = await apiCall('/chatbot/reset', {
            method: 'POST',
            body: JSON.stringify({ session_id: getChatSessionId() })
        });
        addMessage(reponse.response, 'bot');
        afficherSuggestions(reponse.suggestions);
        majStatutChat(true);
    } catch (erreur) {
        majStatutChat(false);
        afficherAccueilLocal();
    }
}

/** Message d'accueil de secours quand l'API est injoignable. */
function afficherAccueilLocal() {
    addMessage(
        "Bonjour ! Je suis l'assistant virtuel de l'**agence Raouf Guiga**.\n\n" +
        "⚠️ Le serveur est actuellement injoignable : démarrez l'API avec " +
        "`python app.py` pour que je puisse répondre.", 'bot');
    afficherSuggestions(['Réessayer']);
}

/** Initialise le chat à l'ouverture de l'application. */
async function initialiserChat() {
    const champ = document.getElementById('chatInput');
    if (champ) {
        champ.addEventListener('keydown', handleChatKeyPress);
        champ.addEventListener('input', ajusterHauteurChamp);
    }

    // Conversation déjà en cours dans cet onglet : on la réaffiche
    if (restaurerHistorique()) {
        majStatutChat(API_AVAILABLE);
        return;
    }

    try {
        const reponse = await apiCall('/chatbot/accueil', {
            method: 'POST',
            body: JSON.stringify({ user: getChatUtilisateur() })
        });
        addMessage(reponse.response, 'bot');
        afficherSuggestions(reponse.suggestions);
        majStatutChat(true);
    } catch (erreur) {
        majStatutChat(false);
        afficherAccueilLocal();
    }
}

// Formulaire de réclamation modifié pour utiliser l'API Flask
document.addEventListener('DOMContentLoaded', function() {
    const reclamationForm = document.getElementById('reclamationForm');
    if (reclamationForm) {
        reclamationForm.addEventListener('submit', async function(e){
            e.preventDefault();
            
            // Récupérer les données du formulaire
            const reclamationData = {
                nom: document.getElementById('nom').value,
                prenom: document.getElementById('prenom').value,
                email: document.getElementById('email').value,
                telephone: document.getElementById('telephone').value,
                description: document.getElementById('description').value,
                priorite: document.getElementById('priorite').value
            };
            
            try {
                // Envoyer les données à l'API Flask
                const response = await apiCall('/reclamations', {
                    method: 'POST',
                    body: JSON.stringify(reclamationData)
                });
                
                // Afficher message de succès
                const successDiv = document.getElementById('formSuccess');
                successDiv.innerHTML = `
                    <div class="success-message">
                        ✅ Votre réclamation a été créée avec succès !<br>
                        <strong>Numéro de ticket :</strong> ${response.ticket_id}<br>
                        <strong>Date de création :</strong> ${response.date_creation}
                    </div>
                `;
                successDiv.style.display = 'block';
                
                // Réinitialiser le formulaire
                reclamationForm.reset();
                
                // Recharger les réclamations pour mettre à jour l'affichage admin
                await loadReclamations();
                if (currentUser && currentUser.role === 'admin') {
                    updateDashboard();
                }
                
                // Masquer le message après 5 secondes
                setTimeout(() => {
                    successDiv.style.display = 'none';
                }, 5000);
                
            } catch (error) {
                console.error('Erreur lors de la création de la réclamation:', error);
                
                // Afficher message d'erreur
                const successDiv = document.getElementById('formSuccess');
                successDiv.innerHTML = `
                    <div class="error-message" style="background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb;">
                        ❌ Erreur lors de la création de votre réclamation. Veuillez réessayer.
                    </div>
                `;
                successDiv.style.display = 'block';
                
                setTimeout(() => {
                    successDiv.style.display = 'none';
                }, 5000);
            }
        });
    }
});

// Fonctions pour le dashboard admin
function updateDashboard() {
    // Mettre à jour les statistiques
    const total = reclamations.length;
    const enAttente = reclamations.filter(r => r.statut === 'En attente').length;
    const traitee = reclamations.filter(r => r.statut === 'Traitée').length;
    const urgent = reclamations.filter(r => r.priorite === 'Urgente').length;
    
    document.getElementById('totalReclamations').textContent = total;
    document.getElementById('enAttenteCount').textContent = enAttente;
    document.getElementById('traiteeCount').textContent = traitee;
    document.getElementById('urgentCount').textContent = urgent;
    
    // Mettre à jour le tableau
    filterReclamations();
}

function filterReclamations() {
    const searchTerm = document.getElementById('searchBox').value.toLowerCase();
    const statusFilter = document.getElementById('statusFilter').value;
    const priorityFilter = document.getElementById('priorityFilter').value;
    
    let filteredReclamations = reclamations.filter(reclamation => {
        const matchesSearch = !searchTerm || 
            reclamation.nom.toLowerCase().includes(searchTerm) ||
            reclamation.prenom.toLowerCase().includes(searchTerm) ||
            reclamation.email.toLowerCase().includes(searchTerm) ||
            reclamation.telephone.toLowerCase().includes(searchTerm) ||
            reclamation.id.toLowerCase().includes(searchTerm);
            
        const matchesStatus = !statusFilter || reclamation.statut === statusFilter;
        const matchesPriority = !priorityFilter || reclamation.priorite === priorityFilter;
        
        return matchesSearch && matchesStatus && matchesPriority;
    });
    
    const tableBody = document.getElementById('reclamationsTableBody');
    tableBody.innerHTML = '';
    
    filteredReclamations.forEach(reclamation => {
        const row = tableBody.insertRow();
        row.innerHTML = `
            <td><strong>${reclamation.id}</strong></td>
            <td>${reclamation.nom}</td>
            <td>${reclamation.prenom}</td>
            <td>${reclamation.telephone || 'Non renseigné'}</td>
            <td>${reclamation.email}</td>
            <td><span style="color: ${reclamation.priorite === 'Urgente' ? '#dc3545' : reclamation.priorite === 'Haute' ? '#fd7e14' : '#28a745'}">${reclamation.priorite}</span></td>
            <td><span class="status-badge status-${reclamation.statut.toLowerCase().replace(' ', '-')}">${reclamation.statut}</span></td>
            <td>${reclamation.dateCreation}</td>
            <td>
                <button onclick="toggleStatus('${reclamation.id}', '${reclamation.statut}')" style="background: ${reclamation.statut === 'En attente' ? '#28a745' : '#ffc107'}; color: white; border: none; padding: 5px 10px; border-radius: 5px; cursor: pointer; font-size: 12px;">
                    ${reclamation.statut === 'En attente' ? 'Traiter' : 'Remettre en attente'}
                </button>
            </td>
            <td>
                <button onclick="showReclamationDetails('${reclamation.id}')" style="background: #007bff; color: white; border: none; padding: 5px 10px; border-radius: 5px; cursor: pointer; font-size: 12px;">
                    Détails
                </button>
            </td>
        `;
    });
    
    if (filteredReclamations.length === 0) {
        const row = tableBody.insertRow();
        row.innerHTML = `<td colspan="10" style="text-align: center; color: #666; padding: 40px;">Aucune réclamation trouvée</td>`;
    }
}


// fonction d'affichage les details
function showReclamationDetails(reclamationId) {
    // Trouver la réclamation dans les données
    const reclamation = reclamations.find(r => r.id === reclamationId);
    
    if (!reclamation) {
        alert('Réclamation non trouvée');
        return;
    }
    
    // Créer une modale pour afficher les détails
    const modalHtml = `
        <div id="detailsModal" style="position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); display: flex; justify-content: center; align-items: center; z-index: 1000;">
            <div style="background: white; padding: 20px; border-radius: 10px; width: 80%; max-width: 600px; max-height: 80%; overflow-y: auto;">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">
                    <h2>Détails de la réclamation ${reclamation.id}</h2>
                    <button onclick="closeDetailsModal()" style="background: #dc3545; color: white; border: none; padding: 5px 10px; border-radius: 5px; cursor: pointer;">×</button>
                </div>
                
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 15px; margin-bottom: 20px;">
                    <div><strong>Nom:</strong> ${reclamation.nom}</div>
                    <div><strong>Prénom:</strong> ${reclamation.prenom}</div>
                    <div><strong>Téléphone:</strong> ${reclamation.telephone || 'Non renseigné'}</div>
                    <div><strong>Email:</strong> ${reclamation.email}</div>
                    <div><strong>Priorité:</strong> <span style="color: ${reclamation.priorite === 'Urgente' ? '#dc3545' : reclamation.priorite === 'Haute' ? '#fd7e14' : '#28a745'}">${reclamation.priorite}</span></div>
                    <div><strong>Statut:</strong> <span class="status-badge status-${reclamation.statut.toLowerCase().replace(' ', '-')}">${reclamation.statut}</span></div>
                    <div><strong>Date de création:</strong> ${reclamation.dateCreation}</div>
                    <div><strong>Type:</strong> ${reclamation.typeReclamation || 'Non spécifié'}</div>
                </div>
                
                <div style="margin-bottom: 20px;">
                    <strong>Description:</strong>
                    <div style="background: #f8f9fa; padding: 15px; border-radius: 5px; margin-top: 10px;">
                        ${reclamation.description}
                    </div>
                </div>
                
                <div style="text-align: right;">
                    <button onclick="closeDetailsModal()" style="background: #6c757d; color: white; border: none; padding: 8px 15px; border-radius: 5px; cursor: pointer;">Fermer</button>
                </div>
            </div>
        </div>
    `;
    
    // Ajouter la modale au document
    document.body.insertAdjacentHTML('beforeend', modalHtml);
}


//////////////////////////////////////////////////
async function loadReclamations() {
    if (!API_AVAILABLE) {
        console.log('📂 Utilisation des données simulées (API non disponible)');
        // Données simulées avec toutes les informations
        reclamations = [
            { 
                id: "REC001", 
                nom: "Dupont", 
                prenom: "Jean", 
                email: "jean.dupont@email.com", 
                telephone: "0123456789", 
                description: "Problème de connexion", 
                priorite: "Haute", 
                statut: "En attente", 
                dateCreation: "15/05/2023", 
                typeReclamation: "Service client" 
            },
            // ... autres réclamations
        ];
        return;
    }
    
    try {
        const data = await apiCall('/reclamations');
        reclamations = data;
        console.log('📋 Réclamations chargées depuis l\'API:', reclamations.length);
    } catch (error) {
        console.error('❌ Erreur lors du chargement des réclamations:', error);
        // Fallback avec données simulées
        reclamations = [
            { 
                id: "REC001", 
                nom: "Dupont", 
                prenom: "Jean", 
                email: "jean.dupont@email.com", 
                telephone: "0123456789", 
                description: "Problème de connexion", 
                priorite: "Haute", 
                statut: "En attente", 
                dateCreation: "15/05/2023", 
                typeReclamation: "Service client" 
            },
            // ... autres réclamations
        ];
    }
}

function closeDetailsModal() {
    const modal = document.getElementById('detailsModal');
    if (modal) {
        modal.remove();
    }
}

// Fonction modifiée pour utiliser l'API Flask
async function toggleStatus(id, currentStatus) {
    const newStatus = currentStatus === 'En attente' ? 'Traitée' : 'En attente';
    
    try {
        // Appel à l'API pour mettre à jour le statut
        await apiCall(`/reclamations/${id}`, {
            method: 'PUT',
            body: JSON.stringify({ statut: newStatus })
        });
        
        // Mettre à jour les données locales
        const reclamation = reclamations.find(r => r.id === id);
        if (reclamation) {
            reclamation.statut = newStatus;
            updateDashboard();
        }
        
        console.log(`Statut de ${id} mis à jour vers: ${newStatus}`);
        
    } catch (error) {
        console.error('Erreur lors de la mise à jour du statut:', error);
        alert('Erreur lors de la mise à jour du statut. Veuillez réessayer.');
    }
}

// Initialisation
document.addEventListener('DOMContentLoaded', async function() {
    console.log('🚀 Initialisation de l\'application...');
    await testApiConnection();
    checkAuth();
});

// Vérifier l'authentification au chargement (pour compatibilité)
checkAuth();







