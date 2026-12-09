import { fetchJson, formatDay, formatPrice, getVisitorId, openDialog, setupDialogClose } from './utils.js';
import { getFavorites, onFavoritesChange, toggleFavorite } from './favorites-store.js';
import { openProductSheet } from './product-sheet.js';

const MAX_LIVE_REFRESH = 20;  // Même limite que l'API /api/prices/refresh.

const sheet = document.getElementById('favorites-sheet');
const openButton = document.getElementById('favorites-button');
const countBadge = document.getElementById('favorites-count');
const list = document.getElementById('favorites-list');
const emptyMessage = document.getElementById('favorites-empty');
const refreshButton = document.getElementById('favorites-refresh');
const statusText = document.getElementById('favorites-status');
const telegramStatus = document.getElementById('telegram-status');
const alertsList = document.getElementById('alerts-list');

let latestPrices = {};  // product_url → { price_value, day } : dernier relevé connu du serveur.

setupDialogClose(sheet);

function updateCount() {
    countBadge.textContent = getFavorites().length;
}

function priceChange(favorite) {
    const latest = latestPrices[favorite.product.product_url];
    const span = document.createElement('span');
    if (!latest) return span;

    const difference = latest.price_value - favorite.price_at_add;
    if (difference < 0) {
        span.className = 'text-emerald-700';
        span.textContent = `↓ ${formatPrice(-difference)} depuis l’ajout`;
    } else if (difference > 0) {
        span.className = 'text-neutral-500';
        span.textContent = `↑ ${formatPrice(difference)} depuis l’ajout`;
    } else {
        span.className = 'text-neutral-500';
        span.textContent = 'Prix inchangé';
    }
    span.textContent += ` · relevé le ${formatDay(latest.day)}`;
    return span;
}

function favoriteRow(favorite) {
    const { product } = favorite;
    const row = document.createElement('li');
    row.className = 'flex items-center gap-4 py-4';

    const image = document.createElement('img');
    image.src = product.image_url;
    image.alt = '';
    image.className = 'size-16 shrink-0 rounded-2xl bg-neutral-100 object-contain p-1 mix-blend-multiply';

    const details = document.createElement('div');
    details.className = 'min-w-0 flex-1 text-sm';
    const title = document.createElement('button');
    title.type = 'button';
    title.className = 'line-clamp-2 text-left hover:underline';
    title.textContent = product.title;
    title.addEventListener('click', () => {
        sheet.close();
        openProductSheet(product);
    });
    const price = document.createElement('p');
    price.className = 'mt-1 flex flex-wrap gap-x-2';
    const current = document.createElement('span');
    current.className = 'font-semibold';
    current.textContent = formatPrice(latestPrices[product.product_url]?.price_value ?? favorite.price_at_add);
    price.append(current, priceChange(favorite));
    details.append(title, price);

    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'text-sm text-neutral-400 transition hover:text-red-600';
    remove.textContent = 'Retirer';
    remove.addEventListener('click', () => toggleFavorite(product));

    row.append(image, details, remove);
    return row;
}

function renderFavorites() {
    const favorites = getFavorites();
    list.replaceChildren(...favorites.map(favoriteRow));
    emptyMessage.hidden = favorites.length > 0;
    refreshButton.hidden = favorites.length === 0;
}

async function loadLatestPrices() {
    const urls = getFavorites().map((favorite) => favorite.product.product_url);
    if (urls.length === 0) return;
    try {
        latestPrices = (await fetchJson('/api/prices', { method: 'POST', body: JSON.stringify({ urls }) })).prices;
        renderFavorites();
    } catch (error) {
        statusText.textContent = `Prix indisponibles : ${error.message}`;
    }
}

function alertRow(alert) {
    const row = document.createElement('li');
    row.className = 'flex items-center gap-4 py-3 text-sm';

    const text = document.createElement('div');
    text.className = 'min-w-0 flex-1';
    const title = document.createElement('p');
    title.className = 'truncate';
    title.textContent = alert.title;
    const state = document.createElement('p');
    state.className = alert.triggered_at ? 'text-emerald-700' : 'text-neutral-500';
    state.textContent = alert.triggered_at
        ? `Envoyée le ${formatDay(alert.triggered_at.slice(0, 10))} à ${formatPrice(alert.last_price)}`
        : `Active sous ${formatPrice(alert.target_price)}`
          + (alert.last_price ? ` · dernier prix vérifié ${formatPrice(alert.last_price)}` : '');
    text.append(title, state);

    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'text-neutral-400 transition hover:text-red-600';
    remove.textContent = 'Supprimer';
    remove.addEventListener('click', async () => {
        await fetchJson(`/api/alerts/${alert.id}?visitor=${getVisitorId()}`, { method: 'DELETE' });
        loadAlerts();
    });

    row.append(text, remove);
    return row;
}

async function loadAlerts() {
    let data;
    try {
        data = await fetchJson(`/api/alerts?visitor=${getVisitorId()}`);
    } catch (error) {
        telegramStatus.textContent = `Alertes indisponibles : ${error.message}`;
        return;
    }

    alertsList.replaceChildren(...data.alerts.map(alertRow));

    if (!data.telegram.configured) {
        telegramStatus.textContent = 'Les alertes Telegram ne sont pas encore disponibles sur ce serveur.';
    } else if (data.telegram.linked) {
        telegramStatus.textContent = 'Telegram connecté ✓ Les alertes sont envoyées sur votre compte.';
    } else if (data.alerts.length > 0) {
        const link = document.createElement('a');
        link.href = data.telegram.link_url;
        link.target = '_blank';
        link.rel = 'noopener';
        link.className = 'font-medium text-neutral-900 underline underline-offset-4';
        link.textContent = 'Connectez Telegram';
        telegramStatus.replaceChildren(link, ' pour recevoir ces alertes (appuyez sur « Démarrer »).');
    } else {
        telegramStatus.textContent = 'Créez une alerte depuis la fiche d’un article.';
    }
}

refreshButton.addEventListener('click', async () => {
    const urls = getFavorites().slice(0, MAX_LIVE_REFRESH).map((favorite) => favorite.product.product_url);
    refreshButton.disabled = true;
    statusText.textContent = `Actualisation en cours (environ 2 s par article)…`;
    try {
        const { prices } = await fetchJson('/api/prices/refresh', { method: 'POST', body: JSON.stringify({ urls }) });
        latestPrices = { ...latestPrices, ...prices };
        renderFavorites();
        statusText.textContent = getFavorites().length > MAX_LIVE_REFRESH
            ? `Les ${MAX_LIVE_REFRESH} favoris les plus récents ont été actualisés.`
            : 'Prix actualisés.';
    } catch (error) {
        statusText.textContent = `Actualisation impossible : ${error.message}`;
    } finally {
        refreshButton.disabled = false;
    }
});

openButton.addEventListener('click', () => {
    statusText.textContent = '';
    renderFavorites();
    openDialog(sheet);
    loadLatestPrices();
    loadAlerts();
});

onFavoritesChange(() => {
    updateCount();
    if (sheet.open) renderFavorites();
});

updateCount();
