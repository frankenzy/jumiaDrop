import { openDialog, setupDialogClose } from './utils.js';

const WARNING_THRESHOLD = 10;   // Au-delà, on demande confirmation avant de lancer la recherche.
const SECONDS_PER_PAGE = 3.2;   // Mesuré : ~16 s pour 5 pages (une page Jumia lue par Chromium).
const ARTICLES_PER_PAGE = 40;

const button = document.getElementById('pages-button');
const sheet = document.getElementById('pages-sheet');
const range = document.getElementById('pages-range');
const valueText = document.getElementById('pages-value');
const estimateText = document.getElementById('pages-estimate');
const applyButton = document.getElementById('pages-apply');
const presets = [...document.querySelectorAll('[data-pages-preset]')];
const confirmDialog = document.getElementById('pages-confirm');
const confirmText = document.getElementById('pages-confirm-text');

const defaultPages = Number(range.dataset.default);
const maxPages = Number(range.max);
const numberFormat = new Intl.NumberFormat('fr-FR');

let pages = defaultPages;
let onChange = () => {};

setupDialogClose(sheet);

export const getPages = () => pages;
export const getDefaultPages = () => defaultPages;

/** Fixe le nombre de pages sans relancer de recherche (ex. lu dans l'URL au chargement). */
export function setPages(value) {
    pages = clamp(value);
    updateButton();
}

export function onPagesChange(callback) {
    onChange = callback;
}

function clamp(value) {
    const number = Math.round(Number(value));
    return Number.isFinite(number) && number >= 1 ? Math.min(number, maxPages) : defaultPages;
}

function formatDuration(seconds) {
    return seconds < 60 ? `environ ${Math.round(seconds)} s` : `environ ${Math.round(seconds / 60)} min`;
}

function updateButton() {
    button.textContent = pages === 1 ? 'Page 1' : `Pages 1–${pages}`;
}

function showSelection(value) {
    valueText.textContent = value;
    estimateText.textContent = `${value === 1 ? 'Page 1' : `Pages 1 à ${value}`}`
        + ` · jusqu’à ${numberFormat.format(value * ARTICLES_PER_PAGE)} articles · ${formatDuration(value * SECONDS_PER_PAGE)}`;
    range.value = value;
    // Partie grisée du rail : de la page 1 jusqu'à la valeur choisie.
    range.style.setProperty('--fill', `${((value - 1) / (maxPages - 1)) * 100}%`);
    presets.forEach((preset) => preset.setAttribute('aria-pressed', String(Number(preset.dataset.pagesPreset) === value)));
}

function commit(value) {
    sheet.close();
    if (value === pages) return;
    pages = value;
    updateButton();
    onChange(pages);
}

button.addEventListener('click', () => {
    showSelection(pages);
    openDialog(sheet);
});

range.addEventListener('input', () => showSelection(Number(range.value)));

presets.forEach((preset) => {
    preset.addEventListener('click', () => showSelection(Number(preset.dataset.pagesPreset)));
});

applyButton.addEventListener('click', () => {
    const value = Number(range.value);
    if (value <= WARNING_THRESHOLD) {
        commit(value);
        return;
    }
    confirmText.textContent = `La recherche sur ${value} pages peut prendre plus de temps `
        + `(${formatDuration(value * SECONDS_PER_PAGE)}). Voulez-vous continuer ?`;
    confirmDialog.showModal();
});

document.getElementById('pages-confirm-cancel').addEventListener('click', () => confirmDialog.close());
document.getElementById('pages-confirm-continue').addEventListener('click', () => {
    confirmDialog.close();
    commit(Number(range.value));
});
