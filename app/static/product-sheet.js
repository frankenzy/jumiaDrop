import { animate, fetchJson, formatDay, formatPrice, getVisitorId, openDialog, reduceMotion, setupDialogClose } from './utils.js';
import { isFavorite, onFavoritesChange, toggleFavorite } from './favorites-store.js';
import { renderPriceChart } from './price-chart.js';

const sheet = document.getElementById('product-sheet');
const field = (name) => sheet.querySelector(`[data-sheet="${name}"]`);
const favoriteButton = field('favorite');
const alertForm = field('alert-form');
const alertTarget = document.getElementById('alert-target');
const alertMessage = field('alert-message');
const alertsBox = field('alerts');

let currentProduct = null;

setupDialogClose(sheet);

function setText(name, text) {
    const element = field(name);
    element.textContent = text || '';
    element.hidden = !text;
}

function refreshFavoriteButton() {
    const favorite = isFavorite(currentProduct.product_url);
    favoriteButton.setAttribute('aria-pressed', String(favorite));
    favoriteButton.textContent = favorite ? '♥ Dans vos favoris' : '♡ Ajouter aux favoris';
}

export function openProductSheet(product) {
    currentProduct = product;

    const image = field('image');
    image.src = product.image_url;
    image.alt = product.title;
    setText('brand', product.brand);
    setText('title', product.title);
    setText('price', formatPrice(product.price_value));
    setText('old-price', product.old_price_value ? formatPrice(product.old_price_value) : '');
    setText('discount', product.discount ? `-${product.discount} %` : '');
    setText('rating', product.rating !== null && product.rating !== undefined
        ? `★ ${product.rating.toFixed(1)} (${product.reviews_count} avis)` : '');
    setText('lowest', product.lowest_in_30_days ? '↓ Prix le plus bas depuis 30 jours' : '');
    field('link').href = product.product_url;
    refreshFavoriteButton();

    alertTarget.value = '';
    alertTarget.placeholder = String(Math.round(product.price_value * 0.9));
    alertMessage.replaceChildren();
    alertsBox.replaceChildren();
    field('chart').textContent = 'Chargement de l’historique…';

    openDialog(sheet);
    loadHistory(product);
    loadAlerts(product);
}

async function loadHistory(product) {
    const chart = field('chart');
    try {
        const { history } = await fetchJson(`/api/history?url=${encodeURIComponent(product.product_url)}`);
        if (currentProduct === product) renderPriceChart(chart, history);
    } catch (error) {
        chart.textContent = `Historique indisponible : ${error.message}`;
    }
}

function telegramLinkMessage(linkUrl) {
    const link = document.createElement('a');
    link.href = linkUrl;
    link.target = '_blank';
    link.rel = 'noopener';
    link.className = 'font-medium text-neutral-900 underline underline-offset-4';
    link.textContent = 'ouvrez C’BON sur Telegram';
    return ['Dernière étape : ', link, ' et appuyez sur « Démarrer » pour recevoir vos alertes.'];
}

function alertRow(alert, product) {
    const row = document.createElement('div');
    row.className = 'flex items-center justify-between gap-4 rounded-2xl bg-white px-4 py-3';

    const label = document.createElement('span');
    label.textContent = alert.triggered_at
        ? `Alerte envoyée le ${formatDay(alert.triggered_at.slice(0, 10))} (prix relevé : ${formatPrice(alert.last_price)})`
        : `Alerte active sous ${formatPrice(alert.target_price)}`;

    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'text-neutral-400 transition hover:text-red-600';
    remove.textContent = 'Supprimer';
    remove.addEventListener('click', async () => {
        await fetchJson(`/api/alerts/${alert.id}?visitor=${getVisitorId()}`, { method: 'DELETE' });
        loadAlerts(product);
    });

    row.append(label, remove);
    return row;
}

async function loadAlerts(product) {
    let data;
    try {
        data = await fetchJson(`/api/alerts?visitor=${getVisitorId()}`);
    } catch (error) {
        alertMessage.textContent = `Alertes indisponibles : ${error.message}`;
        return;
    }
    if (currentProduct !== product) return;

    if (!data.telegram.configured) {
        alertForm.hidden = true;
        alertMessage.textContent = 'Les alertes Telegram ne sont pas encore disponibles sur ce serveur.';
        return;
    }

    alertForm.hidden = false;
    const productAlerts = data.alerts.filter((alert) => alert.product_url === product.product_url);
    alertsBox.replaceChildren(...productAlerts.map((alert) => alertRow(alert, product)));

    if (productAlerts.length > 0 && !data.telegram.linked) {
        alertMessage.replaceChildren(...telegramLinkMessage(data.telegram.link_url));
    }
}

favoriteButton.addEventListener('click', () => {
    toggleFavorite(currentProduct);
    if (!reduceMotion) {
        animate(favoriteButton, { scale: [0.92, 1] }, { type: 'spring', stiffness: 400, damping: 15 });
    }
});

onFavoritesChange(() => {
    if (sheet.open) refreshFavoriteButton();
});

alertForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    const product = currentProduct;
    const submitButton = alertForm.querySelector('button[type="submit"]');
    submitButton.disabled = true;

    try {
        await fetchJson('/api/alerts', {
            method: 'POST',
            body: JSON.stringify({
                visitor: getVisitorId(),
                product_url: product.product_url,
                title: product.title,
                image_url: product.image_url,
                target_price: Number.parseInt(alertTarget.value, 10),
            }),
        });
        alertTarget.value = '';
        alertMessage.textContent = 'Alerte créée.';
        await loadAlerts(product);
    } catch (error) {
        alertMessage.textContent = error.message;
    } finally {
        submitButton.disabled = false;
    }
});
