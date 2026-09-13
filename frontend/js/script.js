// script.js

// Initialisation AOS
AOS.init({
    duration: 1000,
    once: true,
    offset: 100,
    easing: 'ease-in-out'
});

// Fonction de comptage animé
function animateCounter(element, target, duration = 2000) {
    const start = 0;
    const increment = target / (duration / 16); // 60 FPS approximatif
    let current = start;
    
    const timer = setInterval(() => {
        current += increment;
        
        if (current >= target) {
            current = target;
            clearInterval(timer);
        }
        
        // Formatage du nombre avec séparateurs de milliers
        const formattedNumber = Math.floor(current).toLocaleString('fr-FR');
        element.textContent = formattedNumber;
    }, 16);
}

// Observer pour déclencher les animations au scroll
const observerOptions = {
    threshold: 0.5,
    rootMargin: '0px 0px -100px 0px'
};

const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
        if (entry.isIntersecting) {
            const element = entry.target;
            const target = parseInt(element.getAttribute('data-target'));
            
            // Démarrer l'animation de comptage
            animateCounter(element, target);
            
            // Arrêter d'observer cet élément
            observer.unobserve(element);
        }
    });
}, observerOptions);

// Fonction d'initialisation
function initializeCounters() {
    // Sélectionner tous les éléments avec data-target
    const counters = document.querySelectorAll('[data-target]');
    
    counters.forEach(counter => {
        // Réinitialiser le contenu
        counter.textContent = '0';
        
        // Ajouter l'observer
        observer.observe(counter);
    });
}

// Fonction pour créer des particules flottantes supplémentaires
function createFloatingParticles() {
    const container = document.querySelector('.floating-elements');
    const colors = ['#ffd700', '#ff4757', '#9c27b0'];
    
    // Créer 5 particules aléatoires
    for (let i = 0; i < 5; i++) {
        const particle = document.createElement('div');
        particle.className = 'floating-particle';
        
        // Styles pour les particules
        particle.style.position = 'absolute';
        particle.style.width = Math.random() * 20 + 10 + 'px';
        particle.style.height = particle.style.width;
        particle.style.backgroundColor = colors[Math.floor(Math.random() * colors.length)];
        particle.style.borderRadius = '50%';
        particle.style.opacity = '0.2';
        particle.style.left = Math.random() * 100 + '%';
        particle.style.top = Math.random() * 100 + '%';
        particle.style.animation = `float ${Math.random() * 4 + 4}s ease-in-out infinite`;
        particle.style.animationDelay = Math.random() * 2 + 's';
        
        container.appendChild(particle);
    }
}

// Fonction pour ajouter des effets de survol améliorés
function enhanceHoverEffects() {
    const statCards = document.querySelectorAll('.stat-card');
    
    statCards.forEach(card => {
        // Effet de brillance au survol
        card.addEventListener('mouseenter', function() {
            this.style.background = 'linear-gradient(135deg, #fff 0%, #f8f9fa 100%)';
        });
        
        card.addEventListener('mouseleave', function() {
            this.style.background = '#ffffff';
        });
        
        // Effet de pulsation pour les icônes
        const icon = card.querySelector('.stat-icon');
        card.addEventListener('mouseenter', function() {
            icon.style.animation = 'pulse 1s infinite';
        });
        
        card.addEventListener('mouseleave', function() {
            icon.style.animation = 'none';
        });
    });
}

// Fonction pour créer un effet de parallax léger
function createParallaxEffect() {
    const floatingElements = document.querySelectorAll('.floating-circle, .floating-triangle');
    
    window.addEventListener('scroll', () => {
        const scrolled = window.pageYOffset;
        const rate = scrolled * -0.1;
        
        floatingElements.forEach((element, index) => {
            const speed = (index + 1) * 0.05;
            element.style.transform = `translateY(${rate * speed}px)`;
        });
    });
}

// Fonction pour ajouter des effets de clic
function addClickEffects() {
    const ctaButton = document.querySelector('.cta-button');
    
    ctaButton.addEventListener('click', function(e) {
        e.preventDefault();
        
        // Effet de ripple
        const ripple = document.createElement('span');
        const rect = this.getBoundingClientRect();
        const size = Math.max(rect.width, rect.height);
        const x = e.clientX - rect.left - size / 2;
        const y = e.clientY - rect.top - size / 2;
        
        ripple.style.cssText = `
            position: absolute;
            width: ${size}px;
            height: ${size}px;
            left: ${x}px;
            top: ${y}px;
            background: rgba(255, 255, 255, 0.6);
            border-radius: 50%;
            transform: scale(0);
            animation: ripple 0.6s ease-out;
            pointer-events: none;
        `;
        
        this.appendChild(ripple);
        
        // Supprimer l'élément après l'animation
        setTimeout(() => ripple.remove(), 600);
        
        // Simulation d'action (remplacer par votre logique)
        setTimeout(() => {
            alert('Redirection vers la page de contact...');
        }, 300);
    });
}

// Fonction pour optimiser les performances
function optimizePerformance() {
    // Throttle pour les événements de scroll
    let ticking = false;
    
    function updateOnScroll() {
        // Logique de scroll optimisée
        ticking = false;
    }
    
    window.addEventListener('scroll', () => {
        if (!ticking) {
            requestAnimationFrame(updateOnScroll);
            ticking = true;
        }
    });
}

// CSS pour l'animation de ripple (ajouté dynamiquement)
const style = document.createElement('style');
style.textContent = `
    @keyframes ripple {
        to {
            transform: scale(2);
            opacity: 0;
        }
    }
    
    @keyframes pulse {
        0%, 100% { transform: scale(1); }
        50% { transform: scale(1.1); }
    }
    
    .floating-particle {
        pointer-events: none;
    }
`;
document.head.appendChild(style);

// Initialisation au chargement de la page
document.addEventListener('DOMContentLoaded', function() {
    // Initialiser les compteurs
    initializeCounters();
    
    // Créer les particules flottantes
    createFloatingParticles();
    
    // Améliorer les effets de survol
    enhanceHoverEffects();
    
    // Créer l'effet de parallax
    createParallaxEffect();
    
    // Ajouter les effets de clic
    addClickEffects();
    
    // Optimiser les performances
    optimizePerformance();
    
    // Message de débogage
    console.log('🎉 Section statistiques initialisée avec succès !');
});

// Fonction pour réinitialiser les animations (utile pour les tests)
function resetAnimations() {
    const counters = document.querySelectorAll('[data-target]');
    counters.forEach(counter => {
        counter.textContent = '0';
        observer.observe(counter);
    });
}

// Fonction pour ajouter des statistiques dynamiques (optionnel)
function updateStats(newStats) {
    const statNumbers = document.querySelectorAll('[data-target]');
    
    if (newStats && newStats.length === statNumbers.length) {
        statNumbers.forEach((element, index) => {
            element.setAttribute('data-target', newStats[index]);
        });
        
        // Réinitialiser les animations
        resetAnimations();
    }
}

// Exporter les fonctions pour utilisation externe
window.AgencyStats = {
    reset: resetAnimations,
    update: updateStats,
    init: function() {
        initializeCounters();
        createFloatingParticles();
        enhanceHoverEffects();
    }
};

// Gestion du redimensionnement de la fenêtre
window.addEventListener('resize', function() {
    // Réajuster les éléments si nécessaire
    const isMobile = window.innerWidth < 768;
    
    if (isMobile) {
        // Optimisations pour mobile
        const floatingElements = document.querySelectorAll('.floating-circle, .floating-triangle, .floating-particle');
        floatingElements.forEach(element => {
            element.style.display = 'none';
        });
    } else {
        // Restaurer les éléments sur desktop
        const floatingElements = document.querySelectorAll('.floating-circle, .floating-triangle, .floating-particle');
        floatingElements.forEach(element => {
            element.style.display = 'block';
        });
    }
});

// Préchargement des ressources
function preloadResources() {
    // Précharger les icônes Font Awesome
    const iconClasses = [
        'fas fa-users', 'fas fa-project-diagram', 'fas fa-award', 
        'fas fa-star', 'fas fa-clock', 'fas fa-globe', 'fas fa-rocket'
    ];
    
    iconClasses.forEach(iconClass => {
        const tempIcon = document.createElement('i');
        tempIcon.className = iconClass;
        tempIcon.style.position = 'absolute';
        tempIcon.style.left = '-9999px';
        document.body.appendChild(tempIcon);
        
        // Supprimer après un court délai
        setTimeout(() => document.body.removeChild(tempIcon), 100);
    });
}

// Fonction pour créer des animations en chaîne
function createChainAnimations() {
    const statCards = document.querySelectorAll('.stat-card');
    const delay = 200; // Délai entre chaque animation
    
    statCards.forEach((card, index) => {
        setTimeout(() => {
            card.style.animation = `fadeInUp 0.8s ease-out forwards`;
            
            // Ajouter l'effet de brillance après l'animation
            setTimeout(() => {
                card.classList.add('animated');
            }, 800);
        }, index * delay);
    });
}

// Fonction pour gérer les états de chargement
function handleLoadingStates() {
    const statsSection = document.querySelector('.stats-section');
    
    // Ajouter un spinner de chargement
    const loader = document.createElement('div');
    loader.className = 'stats-loader';
    loader.innerHTML = `
        <div class="spinner-border text-primary" role="status">
            <span class="visually-hidden">Chargement...</span>
        </div>
    `;
    loader.style.cssText = `
        position: fixed;
        top: 50%;
        left: 50%;
        transform: translate(-50%, -50%);
        z-index: 9999;
        background: rgba(255, 255, 255, 0.9);
        padding: 20px;
        border-radius: 10px;
        backdrop-filter: blur(10px);
    `;
    
    document.body.appendChild(loader);
    
    // Supprimer le loader après initialisation
    setTimeout(() => {
        loader.style.opacity = '0';
        setTimeout(() => loader.remove(), 500);
    }, 1500);
}

// Fonction pour créer des tooltips interactifs
function createInteractiveTooltips() {
    const statCards = document.querySelectorAll('.stat-card');
    
    const tooltipData = [
        { title: 'Clients Satisfaits', details: 'Plus de 1250 clients nous font confiance depuis 2008' },
        { title: 'Projets Réalisés', details: 'Projets web, mobile et marketing digital réalisés avec succès' },
        { title: 'Années d\'Expérience', details: '15 ans d\'expertise dans le développement digital' },
        { title: 'Taux de Satisfaction', details: 'Basé sur les avis clients et les enquêtes de satisfaction' }
    ];
    
    statCards.forEach((card, index) => {
        const tooltip = document.createElement('div');
        tooltip.className = 'custom-tooltip';
        tooltip.innerHTML = `
            <div class="tooltip-content">
                <h5>${tooltipData[index].title}</h5>
                <p>${tooltipData[index].details}</p>
            </div>
        `;
        
        tooltip.style.cssText = `
            position: absolute;
            background: rgba(44, 62, 80, 0.95);
            color: white;
            padding: 15px;
            border-radius: 8px;
            font-size: 0.9rem;
            opacity: 0;
            visibility: hidden;
            transform: translateY(10px);
            transition: all 0.3s ease;
            z-index: 1000;
            max-width: 250px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.3);
            backdrop-filter: blur(10px);
        `;
        
        card.appendChild(tooltip);
        
        card.addEventListener('mouseenter', function() {
            tooltip.style.opacity = '1';
            tooltip.style.visibility = 'visible';
            tooltip.style.transform = 'translateY(0)';
        });
        
        card.addEventListener('mouseleave', function() {
            tooltip.style.opacity = '0';
            tooltip.style.visibility = 'hidden';
            tooltip.style.transform = 'translateY(10px)';
        });
    });
}

// Fonction pour créer des animations de particules avancées
function createAdvancedParticles() {
    const container = document.querySelector('.floating-elements');
    const particleCount = 20;
    
    for (let i = 0; i < particleCount; i++) {
        const particle = document.createElement('div');
        particle.className = 'advanced-particle';
        
        const size = Math.random() * 6 + 2;
        const color = ['#ffd700', '#ff4757', '#9c27b0'][Math.floor(Math.random() * 3)];
        const opacity = Math.random() * 0.3 + 0.1;
        
        particle.style.cssText = `
            position: absolute;
            width: ${size}px;
            height: ${size}px;
            background: ${color};
            border-radius: 50%;
            opacity: ${opacity};
            left: ${Math.random() * 100}%;
            top: ${Math.random() * 100}%;
            animation: floatAdvanced ${Math.random() * 10 + 10}s linear infinite;
            animation-delay: ${Math.random() * 5}s;
            pointer-events: none;
        `;
        
        container.appendChild(particle);
    }
}

// Fonction pour gérer les animations au défilement
function handleScrollAnimations() {
    const elements = document.querySelectorAll('[data-aos]');
    
    const scrollObserver = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                const element = entry.target;
                element.classList.add('aos-animate');
                
                // Ajouter des effets supplémentaires
                if (element.classList.contains('stat-card')) {
                    setTimeout(() => {
                        element.style.boxShadow = '0 20px 40px rgba(0,0,0,0.15)';
                    }, 500);
                }
            }
        });
    }, {
        threshold: 0.1,
        rootMargin: '0px 0px -50px 0px'
    });
    
    elements.forEach(element => {
        scrollObserver.observe(element);
    });
}

// Fonction pour créer des sons d'interaction (optionnel)
function createInteractionSounds() {
    // Créer des sons légers pour les interactions
    const audioContext = new (window.AudioContext || window.webkitAudioContext)();
    
    function playSound(frequency, duration) {
        const oscillator = audioContext.createOscillator();
        const gainNode = audioContext.createGain();
        
        oscillator.connect(gainNode);
        gainNode.connect(audioContext.destination);
        
        oscillator.frequency.value = frequency;
        oscillator.type = 'sine';
        
        gainNode.gain.setValueAtTime(0.1, audioContext.currentTime);
        gainNode.gain.exponentialRampToValueAtTime(0.01, audioContext.currentTime + duration);
        
        oscillator.start(audioContext.currentTime);
        oscillator.stop(audioContext.currentTime + duration);
    }
    
    // Ajouter des sons aux cartes
    const statCards = document.querySelectorAll('.stat-card');
    statCards.forEach(card => {
        card.addEventListener('mouseenter', () => {
            playSound(800, 0.1);
        });
    });
    
    // Son pour le bouton CTA
    const ctaButton = document.querySelector('.cta-button');
    ctaButton.addEventListener('mouseenter', () => {
        playSound(1000, 0.1);
    });
}

// Fonction pour optimiser les performances sur mobile
function optimizeMobilePerformance() {
    if (window.innerWidth < 768) {
        // Réduire les animations sur mobile
        const style = document.createElement('style');
        style.textContent = `
            .floating-elements * {
                animation-duration: 20s !important;
            }
            
            .stat-card {
                transition: transform 0.2s ease !important;
            }
            
            .advanced-particle {
                display: none !important;
            }
        `;
        document.head.appendChild(style);
    }
}

// Fonction pour créer des micro-interactions
function createMicroInteractions() {
    const statNumbers = document.querySelectorAll('.stat-number');
    
    statNumbers.forEach(number => {
        number.addEventListener('mouseenter', function() {
            this.style.transform = 'scale(1.05)';
            this.style.transition = 'transform 0.2s ease';
        });
        
        number.addEventListener('mouseleave', function() {
            this.style.transform = 'scale(1)';
        });
    });
}

// Ajouter les animations CSS avancées
const advancedStyle = document.createElement('style');
advancedStyle.textContent = `
    @keyframes fadeInUp {
        from {
            opacity: 0;
            transform: translateY(30px);
        }
        to {
            opacity: 1;
            transform: translateY(0);
        }
    }
    
    @keyframes floatAdvanced {
        0% {
            transform: translateY(0px) rotate(0deg);
            opacity: 0.1;
        }
        50% {
            opacity: 0.3;
        }
        100% {
            transform: translateY(-1000px) rotate(360deg);
            opacity: 0;
        }
    }
    
    .stat-card.animated {
        position: relative;
        overflow: hidden;
    }
    
    .stat-card.animated::after {
        content: '';
        position: absolute;
        top: -50%;
        left: -50%;
        width: 200%;
        height: 200%;
        background: linear-gradient(45deg, transparent, rgba(255, 255, 255, 0.1), transparent);
        animation: shine 3s infinite;
    }
    
    @keyframes shine {
        0% { transform: translateX(-100%) translateY(-100%) rotate(45deg); }
        100% { transform: translateX(100%) translateY(100%) rotate(45deg); }
    }
    
    .custom-tooltip h5 {
        margin: 0 0 8px 0;
        font-size: 1rem;
        font-weight: 600;
    }
    
    .custom-tooltip p {
        margin: 0;
        font-size: 0.85rem;
        opacity: 0.9;
    }
`;
document.head.appendChild(advancedStyle);

// Mise à jour de l'initialisation principale
const originalInit = window.AgencyStats.init;
window.AgencyStats.init = function() {
    originalInit();
    
    // Nouvelles fonctionnalités
    handleLoadingStates();
    preloadResources();
    createChainAnimations();
    createInteractiveTooltips();
    createAdvancedParticles();
    handleScrollAnimations();
    createMicroInteractions();
    optimizeMobilePerformance();
    
    // Sons d'interaction (optionnel - décommenter si souhaité)
    // createInteractionSounds();
    
    console.log('🚀 Section statistiques avec fonctionnalités avancées initialisée !');
};

// Gestion des erreurs globales
window.addEventListener('error', function(e) {
    console.error('Erreur dans la section statistiques:', e.error);
});

// Fonction de nettoyage pour éviter les fuites mémoire
function cleanup() {
    // Supprimer les observers
    if (observer) {
        observer.disconnect();
    }
    
    // Supprimer les event listeners
    window.removeEventListener('scroll', createParallaxEffect);
    window.removeEventListener('resize', optimizeMobilePerformance);
}

// Nettoyage avant déchargement de la page
window.addEventListener('beforeunload', cleanup);




document.addEventListener('DOMContentLoaded', function () {
    const navLinks = document.querySelectorAll('.nav-link');
    const navbarCollapse = document.querySelector('.navbar-collapse');

    navLinks.forEach(link => {
      link.addEventListener('click', () => {
        if (navbarCollapse.classList.contains('show')) {
          new bootstrap.Collapse(navbarCollapse).hide();
        }
      });
    });
  });





  