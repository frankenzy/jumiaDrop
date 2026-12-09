const { animate, inView, stagger } = Motion;

const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const easeOut = [0.22, 1, 0.36, 1];

if (!reduceMotion) {
    animate('[data-animate="hero"] > *', { opacity: [0, 1], y: [16, 0] }, { duration: 0.7, delay: stagger(0.08), ease: easeOut });

    // Les cartes apparaissent au fur et à mesure qu'elles entrent dans l'écran.
    document.querySelectorAll('[data-animate="card"]').forEach((card) => { card.style.opacity = 0; });
    inView('[data-animate="card"]', (card) => {
        animate(card, { opacity: [0, 1], y: [24, 0] }, { duration: 0.6, ease: easeOut });
    });
}

// Le formulaire recharge la page : on montre l'attente et on estompe les anciens résultats.
document.getElementById('search-form').addEventListener('submit', () => {
    document.getElementById('search-button').disabled = true;

    const loading = document.getElementById('loading');
    loading.hidden = false;
    animate(loading, { opacity: [0, 1] }, { duration: 0.3 });

    const results = document.getElementById('results');
    if (results) {
        animate(results, { opacity: 0.3 }, { duration: 0.3 });
    }
});
