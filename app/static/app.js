import { animate, easeOut, formatPrice, inView, reduceMotion, stagger } from './utils.js';
import { openProductSheet } from './product-sheet.js';
import './favorites.js';
import { getRange, isDefaultRange, onPagesChange, rangeParameter, setRangeFromParameter } from './pages.js';

const $ = (id) => document.getElementById(id);
const hero = $('hero');
const form = $('search-form');
const input = $('search-input');
const searchButton = $('search-button');
const statusBox = $('status');
const statusText = $('status-text');
const errorBox = $('error');
const toolbar = $('toolbar');
const resultsCount = $('results-count');
const relevantToggle = $('relevant-toggle');
const sortSelect = $('sort');
const filtersButton = $('filters-button');
const filtersPanel = $('filters');
const minPriceInput = $('min-price');
const maxPriceInput = $('max-price');
const brandSelect = $('brand');
const onlyDiscount = $('only-discount');
const onlyExpress = $('only-express');
const minRating = $('min-rating');
const grid = $('grid');
const emptyMessage = $('empty');
const cardTemplate = $('card-template');

let products = [];        // Tous les produits reçus pour la recherche en cours.
const cards = new Map();  // product_url → carte <li> déjà créée, réutilisée à chaque affichage.
let eventSource = null;
let searching = false;
let pagesReceived = 0;    // Blocs reçus du flux : un par page Jumia (un seul si la recherche vient du cache).


/* ---------- Cartes ---------- */

function fillField(card, field, text) {
    const element = card.querySelector(`[data-field="${field}"]`);
    element.textContent = text || '';
    element.hidden = !text;
}

function createCard(product) {
    const card = cardTemplate.content.firstElementChild.cloneNode(true);

    card.querySelector('[data-field="open"]').addEventListener('click', () => openProductSheet(product));

    const image = card.querySelector('[data-field="image"]');
    image.src = product.image_url;
    image.alt = product.title;
    image.addEventListener('error', () => { image.style.visibility = 'hidden'; }, { once: true });

    fillField(card, 'title', product.title);
    fillField(card, 'brand', product.brand);
    fillField(card, 'price', formatPrice(product.price_value));
    fillField(card, 'old-price', product.old_price_value ? formatPrice(product.old_price_value) : '');
    fillField(card, 'discount', product.discount ? `-${product.discount} %` : '');
    fillField(card, 'express', product.express ? 'Express' : '');
    fillField(card, 'rating', product.rating !== null ? `★ ${product.rating.toFixed(1)} (${product.reviews_count} avis)` : '');
    fillField(card, 'lowest', product.lowest_in_30_days ? '↓ Prix le plus bas depuis 30 jours' : '');

    return card;
}


/* ---------- Filtres et tri ---------- */

function matchesFilters(product) {
    const minPrice = Number(minPriceInput.value) || 0;
    const maxPrice = Number(maxPriceInput.value) || Infinity;

    if (relevantToggle.getAttribute('aria-pressed') === 'true' && !product.relevant) return false;
    if (product.price_value < minPrice || product.price_value > maxPrice) return false;
    if (brandSelect.value && product.brand !== brandSelect.value) return false;
    if (onlyDiscount.checked && !product.discount) return false;
    if (onlyExpress.checked && !product.express) return false;
    if (minRating.checked && !(product.rating >= 4)) return false;
    return true;
}

function compareProducts(a, b) {
    switch (sortSelect.value) {
        case 'price-desc':
            return b.price_value - a.price_value;
        case 'discount':
            return b.discount - a.discount || a.price_value - b.price_value;
        case 'rating':
            // Articles sans note en dernier ; à note égale, le plus d'avis d'abord.
            return (b.rating ?? -1) - (a.rating ?? -1) || b.reviews_count - a.reviews_count;
        default:
            return a.price_value - b.price_value;
    }
}

function refreshBrandOptions() {
    const counts = new Map();
    products.forEach((product) => {
        if (product.brand) counts.set(product.brand, (counts.get(product.brand) || 0) + 1);
    });

    const selected = brandSelect.value;
    const options = [...counts.entries()]
        .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
        .map(([brand, count]) => new Option(`${brand} (${count})`, brand));
    brandSelect.replaceChildren(new Option('Toutes les marques', ''), ...options);
    brandSelect.value = counts.has(selected) ? selected : '';
}

function revealCards(newCards) {
    if (reduceMotion) return;
    newCards.forEach((card) => {
        card.style.opacity = 0;
        inView(card, () => {
            animate(card, { opacity: [0, 1], y: [24, 0] }, { duration: 0.6, ease: easeOut });
        });
    });
}

function render() {
    const visible = products.filter(matchesFilters).sort(compareProducts);

    const newCards = [];
    const visibleCards = visible.map((product) => {
        if (!cards.has(product.product_url)) {
            const card = createCard(product);
            cards.set(product.product_url, card);
            newCards.push(card);
        }
        return cards.get(product.product_url);
    });
    grid.replaceChildren(...visibleCards);
    revealCards(newCards);

    const offTopic = products.filter((product) => !product.relevant).length;
    const offTopicHidden = relevantToggle.getAttribute('aria-pressed') === 'true' && offTopic > 0;
    resultsCount.textContent = `${visible.length} résultat${visible.length > 1 ? 's' : ''} pour « ${input.value.trim()} »`
        + (offTopicHidden ? ` · ${offTopic} hors sujet masqué${offTopic > 1 ? 's' : ''}` : '');
    toolbar.hidden = products.length === 0;

    if (searching || visible.length > 0) {
        emptyMessage.hidden = true;
    } else {
        emptyMessage.hidden = false;
        emptyMessage.textContent = products.length === 0
            ? `Aucun article trouvé pour « ${input.value.trim()} ».`
            : 'Aucun article ne correspond à ces filtres.';
    }
}


/* ---------- Recherche en direct ---------- */

function setSearching(isSearching) {
    searching = isSearching;
    searchButton.disabled = isSearching;
    statusBox.hidden = !isSearching;
}

function finishSearch() {
    if (eventSource) {
        eventSource.close();
        eventSource = null;
    }
    setSearching(false);
    render();
}

function showError(message) {
    errorBox.textContent = message;
    errorBox.hidden = false;
}

function startSearch(keyword) {
    if (eventSource) eventSource.close();

    products = [];
    cards.clear();
    grid.replaceChildren();
    errorBox.hidden = true;
    emptyMessage.hidden = true;
    toolbar.hidden = true;
    hero.classList.replace('pt-40', 'pt-16');
    hero.classList.replace('pb-16', 'pb-12');

    setSearching(true);
    statusText.textContent = 'Recherche en cours…';
    pagesReceived = 0;

    eventSource = new EventSource(`/search/stream?q=${encodeURIComponent(keyword)}&pages=${rangeParameter()}`);

    eventSource.addEventListener('products', (event) => {
        products.push(...JSON.parse(event.data));
        pagesReceived += 1;
        const { first, last } = getRange();
        statusText.textContent = `Recherche en cours… page ${first + pagesReceived - 1} (${pagesReceived} sur ${last - first + 1})`
            + ` · ${products.length} articles trouvés`;
        refreshBrandOptions();
        render();
    });
    eventSource.addEventListener('failure', (event) => {
        showError(JSON.parse(event.data).message);
    });
    eventSource.addEventListener('done', finishSearch);
    // Sans cette fermeture, EventSource se reconnecterait et relancerait la recherche en boucle.
    eventSource.onerror = () => {
        showError('La connexion au serveur a été interrompue.');
        finishSearch();
    };
}


/* ---------- Événements ---------- */

// URL partageable : l'intervalle de pages n'y figure que s'il diffère du réglage par défaut.
function searchUrl(keyword) {
    const pagesParameter = isDefaultRange() ? '' : `&pages=${rangeParameter()}`;
    return `/?q=${encodeURIComponent(keyword)}${pagesParameter}`;
}

form.addEventListener('submit', (event) => {
    event.preventDefault();
    const keyword = input.value.trim();
    if (!keyword) return;
    history.pushState(null, '', searchUrl(keyword));
    startSearch(keyword);
});

window.addEventListener('popstate', () => {
    const parameters = new URLSearchParams(location.search);
    const keyword = parameters.get('q') || '';
    input.value = keyword;
    setRangeFromParameter(parameters.get('pages'));
    if (keyword) startSearch(keyword);
});

// Nouvel intervalle validé dans la fenêtre « Pages » : la recherche en cours est relancée.
onPagesChange(() => {
    const keyword = input.value.trim();
    if (!keyword) return;
    history.pushState(null, '', searchUrl(keyword));
    startSearch(keyword);
});

relevantToggle.addEventListener('click', () => {
    const pressed = relevantToggle.getAttribute('aria-pressed') === 'true';
    relevantToggle.setAttribute('aria-pressed', String(!pressed));
    render();
});

filtersButton.addEventListener('click', () => {
    const open = filtersPanel.hidden;
    filtersPanel.hidden = !open;
    filtersButton.setAttribute('aria-expanded', String(open));
    if (open && !reduceMotion) {
        animate(filtersPanel, { opacity: [0, 1], y: [-8, 0] }, { duration: 0.3, ease: easeOut });
    }
});

[sortSelect, minPriceInput, maxPriceInput, brandSelect, onlyDiscount, onlyExpress, minRating].forEach((control) => {
    control.addEventListener('input', render);
});

$('reset-filters').addEventListener('click', () => {
    minPriceInput.value = '';
    maxPriceInput.value = '';
    brandSelect.value = '';
    onlyDiscount.checked = false;
    onlyExpress.checked = false;
    minRating.checked = false;
    render();
});


/* ---------- Démarrage ---------- */

if (!reduceMotion) {
    animate('[data-animate="hero"] > *', { opacity: [0, 1], y: [16, 0] }, { duration: 0.7, delay: stagger(0.08), ease: easeOut });
}

// Page ouverte avec ?q=… (lien partagé, rechargement) : la recherche démarre directement.
setRangeFromParameter(new URLSearchParams(location.search).get('pages'));
if (input.value.trim()) {
    startSearch(input.value.trim());
}
