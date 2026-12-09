import { openDialog, setupDialogClose } from './utils.js';

const WARNING_THRESHOLD = 10;   // Au-delà de 10 pages, on demande confirmation avant de lancer la recherche.
const SECONDS_PER_PAGE = 3.2;   // Mesuré : ~16 s pour 5 pages (une page Jumia lue par Chromium).
const ARTICLES_PER_PAGE = 40;
const PAGES_PER_BLOCK = 50;     // Comme un mois de calendrier : une grille de 10 colonnes × 5 lignes.
const COLUMNS = 10;

const button = document.getElementById('pages-button');
const sheet = document.getElementById('pages-sheet');
const grid = document.getElementById('pages-grid');
const valueText = document.getElementById('pages-value');
const estimateText = document.getElementById('pages-estimate');
const blockLabel = document.getElementById('pages-block-label');
const previousButton = document.getElementById('pages-previous');
const nextButton = document.getElementById('pages-next');
const applyButton = document.getElementById('pages-apply');
const presets = [...document.querySelectorAll('[data-pages-preset]')];
const confirmDialog = document.getElementById('pages-confirm');
const confirmText = document.getElementById('pages-confirm-text');

const limit = Number(grid.dataset.limit);
const defaultRange = { first: 1, last: Number(grid.dataset.default) };
const numberFormat = new Intl.NumberFormat('fr-FR');

let range = { ...defaultRange };  // Intervalle validé, utilisé pour la recherche.
let draft = { ...range };         // Intervalle en cours de choix ; last = null tant que la 2e page n'est pas touchée.
let hoveredPage = null;           // Aperçu de l'intervalle au survol, avant le 2e clic.
let block = 0;                    // Bloc de 50 pages affiché (0 → pages 1 à 50).
let onChange = () => {};

setupDialogClose(sheet);


/* ---------- API du module ---------- */

export const getRange = () => ({ ...range });

export const isDefaultRange = () => range.first === defaultRange.first && range.last === defaultRange.last;

/** Valeur du paramètre d'URL « pages » : « 20 » pour 1 à 20, « 6-10 » sinon (même format que le serveur). */
export const rangeParameter = () => (range.first === 1 ? String(range.last) : `${range.first}-${range.last}`);

/** Fixe l'intervalle depuis l'URL, sans relancer de recherche. */
export function setRangeFromParameter(value) {
    range = parseRange(value);
    updateButton();
}

export function onPagesChange(callback) {
    onChange = callback;
}


/* ---------- Outils ---------- */

function parseRange(value) {
    if (!value) return { ...defaultRange };
    const [firstText, lastText] = String(value).split('-');
    const first = lastText === undefined ? 1 : Number(firstText);
    const last = Number(lastText === undefined ? firstText : lastText);
    if (!Number.isInteger(first) || !Number.isInteger(last)) return { ...defaultRange };

    const clampedFirst = Math.min(Math.max(first, 1), limit);
    return { first: clampedFirst, last: Math.min(Math.max(last, clampedFirst), limit) };
}

const rangeLabel = ({ first, last }) => (first === last ? `Page ${first}` : `Pages ${first}–${last}`);
const pageCount = ({ first, last }) => last - first + 1;

function formatDuration(seconds) {
    return seconds < 60 ? `environ ${Math.round(seconds)} s` : `environ ${Math.round(seconds / 60)} min`;
}

function updateButton() {
    button.textContent = rangeLabel(range);
}


/* ---------- Affichage de la fenêtre ---------- */

/** Intervalle à colorer : celui choisi, ou l'aperçu de la 1re page jusqu'à la page survolée. */
function shownRange() {
    if (draft.last !== null) return draft;
    const last = hoveredPage !== null && hoveredPage >= draft.first ? hoveredPage : draft.first;
    return { first: draft.first, last };
}

function renderSummary() {
    if (draft.last === null) {
        valueText.textContent = `Page ${draft.first} → …`;
        estimateText.textContent = 'Touchez maintenant la dernière page de l’intervalle.';
        applyButton.disabled = true;
    } else {
        const count = pageCount(draft);
        valueText.textContent = rangeLabel(draft);
        estimateText.textContent = `${count} page${count > 1 ? 's' : ''} · jusqu’à ${numberFormat.format(count * ARTICLES_PER_PAGE)} articles`
            + ` · ${formatDuration(count * SECONDS_PER_PAGE)}`;
        applyButton.disabled = false;
    }
    presets.forEach((preset) => {
        const selected = draft.first === 1 && draft.last === Number(preset.dataset.pagesPreset);
        preset.setAttribute('aria-pressed', String(selected));
    });
}

function pageCell(page, shown) {
    const column = (page - 1) % COLUMNS;
    const inRange = page >= shown.first && page <= shown.last;
    const isEdge = page === shown.first || page === shown.last;

    // Bande grisée continue sur la ligne, arrondie au début et à la fin de l'intervalle comme dans un calendrier.
    const cell = document.createElement('div');
    cell.className = 'flex justify-center';
    if (inRange) cell.classList.add('bg-neutral-100');
    if (inRange && (page === shown.first || column === 0)) cell.classList.add('rounded-l-full');
    if (inRange && (page === shown.last || column === COLUMNS - 1)) cell.classList.add('rounded-r-full');

    const pageButton = document.createElement('button');
    pageButton.type = 'button';
    pageButton.dataset.page = page;
    pageButton.textContent = page;
    pageButton.setAttribute('aria-label', `Page ${page}`);
    pageButton.setAttribute('aria-pressed', String(isEdge));
    pageButton.className = isEdge
        ? 'aspect-square w-full max-w-10 rounded-full bg-neutral-900 font-semibold text-white'
        : 'aspect-square w-full max-w-10 rounded-full transition hover:bg-neutral-200';

    cell.append(pageButton);
    return cell;
}

function render() {
    const firstOfBlock = block * PAGES_PER_BLOCK + 1;
    const lastOfBlock = Math.min(firstOfBlock + PAGES_PER_BLOCK - 1, limit);
    const shown = shownRange();

    blockLabel.textContent = `Pages ${firstOfBlock} – ${lastOfBlock}`;
    previousButton.disabled = block === 0;
    nextButton.disabled = lastOfBlock >= limit;

    const cells = [];
    for (let page = firstOfBlock; page <= lastOfBlock; page++) {
        cells.push(pageCell(page, shown));
    }
    grid.replaceChildren(...cells);
    renderSummary();
}

/** 1er clic : début de l'intervalle ; 2e clic : fin (ou nouveau début si la page est avant le début). */
function selectPage(page) {
    draft = draft.last === null && page >= draft.first
        ? { first: draft.first, last: page }
        : { first: page, last: null };
    hoveredPage = null;
    render();
}

function commit() {
    sheet.close();
    if (draft.first === range.first && draft.last === range.last) return;
    range = { ...draft };
    updateButton();
    onChange(getRange());
}


/* ---------- Événements ---------- */

button.addEventListener('click', () => {
    draft = { ...range };
    hoveredPage = null;
    block = Math.floor((range.first - 1) / PAGES_PER_BLOCK);
    render();
    openDialog(sheet);
});

grid.addEventListener('click', (event) => {
    const pageButton = event.target.closest('[data-page]');
    if (pageButton) selectPage(Number(pageButton.dataset.page));
});

grid.addEventListener('pointerover', (event) => {
    const pageButton = event.target.closest('[data-page]');
    if (!pageButton || draft.last !== null || Number(pageButton.dataset.page) === hoveredPage) return;
    hoveredPage = Number(pageButton.dataset.page);
    render();
});

grid.addEventListener('pointerleave', () => {
    if (hoveredPage === null) return;
    hoveredPage = null;
    render();
});

previousButton.addEventListener('click', () => { block -= 1; render(); });
nextButton.addEventListener('click', () => { block += 1; render(); });

presets.forEach((preset) => {
    preset.addEventListener('click', () => {
        draft = { first: 1, last: Number(preset.dataset.pagesPreset) };
        block = 0;
        render();
    });
});

applyButton.addEventListener('click', () => {
    if (draft.last === null) return;
    const count = pageCount(draft);
    if (count <= WARNING_THRESHOLD) {
        commit();
        return;
    }
    confirmText.textContent = `La recherche sur ${count} pages (${rangeLabel(draft).toLowerCase()}) peut prendre plus de temps `
        + `(${formatDuration(count * SECONDS_PER_PAGE)}). Voulez-vous continuer ?`;
    confirmDialog.showModal();
});

document.getElementById('pages-confirm-cancel').addEventListener('click', () => confirmDialog.close());
document.getElementById('pages-confirm-continue').addEventListener('click', () => {
    confirmDialog.close();
    commit();
});
