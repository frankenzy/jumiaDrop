import { formatDay, formatPrice } from './utils.js';

const SVG_NS = 'http://www.w3.org/2000/svg';
const HEIGHT = 180;
const PADDING = { top: 16, right: 96, bottom: 28, left: 8 };  // À droite : place pour le prix actuel.
const INK = '#171717';       // neutral-900 : la courbe.
const HAIRLINE = '#e5e5e5';  // neutral-200 : ligne de base et repère de survol.

function svgElement(name, attributes) {
    const element = document.createElementNS(SVG_NS, name);
    Object.entries(attributes).forEach(([key, value]) => element.setAttribute(key, value));
    return element;
}

function note(text) {
    const paragraph = document.createElement('p');
    paragraph.className = 'text-sm text-neutral-500';
    paragraph.textContent = text;
    return paragraph;
}

/**
 * Courbe du prix dans le temps (une série, sans légende).
 * Tracé « en escalier » : un prix relevé reste valable jusqu'au relevé suivant.
 */
export function renderPriceChart(container, history) {
    container.replaceChildren();

    if (history.length === 0) {
        container.append(note("Pas encore de relevé pour cet article."));
        return;
    }
    if (history.length === 1) {
        container.append(note(`Un seul relevé : ${formatPrice(history[0].price_value)} le ${formatDay(history[0].day)}. `
            + 'La courbe se construit au fil des recherches et des vérifications.'));
        return;
    }

    const prices = history.map((point) => point.price_value);
    const times = history.map((point) => new Date(`${point.day}T00:00:00`).getTime());
    const lowest = Math.min(...prices);
    const highest = Math.max(...prices);

    container.append(note(`Plus bas ${formatPrice(lowest)} · Plus haut ${formatPrice(highest)} · ${history.length} relevés`));

    const width = container.clientWidth || 600;
    const margin = (highest - lowest) * 0.15 || highest * 0.05;
    const plotBottom = HEIGHT - PADDING.bottom;
    const x = (time) => PADDING.left + ((time - times[0]) / (times.at(-1) - times[0])) * (width - PADDING.left - PADDING.right);
    const y = (price) => PADDING.top + ((highest + margin - price) / (highest - lowest + 2 * margin)) * (plotBottom - PADDING.top);

    let path = `M${x(times[0])},${y(prices[0])}`;
    for (let i = 1; i < history.length; i++) {
        path += `H${x(times[i])}V${y(prices[i])}`;
    }

    const svg = svgElement('svg', { width, height: HEIGHT, class: 'mt-3 block overflow-visible', role: 'img',
        'aria-label': `Évolution du prix : de ${formatPrice(prices[0])} à ${formatPrice(prices.at(-1))}` });
    const endX = x(times.at(-1));
    const endY = y(prices.at(-1));

    svg.append(
        svgElement('line', { x1: PADDING.left, x2: endX, y1: plotBottom, y2: plotBottom, stroke: HAIRLINE, 'stroke-width': 1 }),
        svgElement('path', { d: path, fill: 'none', stroke: INK, 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }),
        svgElement('circle', { cx: endX, cy: endY, r: 4, fill: INK, stroke: '#fff', 'stroke-width': 2 }),
    );

    const endLabel = svgElement('text', { x: endX + 10, y: endY + 4, 'font-size': 13, 'font-weight': 600, fill: INK });
    endLabel.textContent = formatPrice(prices.at(-1));
    const firstDay = svgElement('text', { x: PADDING.left, y: HEIGHT - 6, 'font-size': 11, fill: '#737373' });
    firstDay.textContent = formatDay(history[0].day);
    const lastDay = svgElement('text', { x: endX, y: HEIGHT - 6, 'font-size': 11, fill: '#737373', 'text-anchor': 'end' });
    lastDay.textContent = formatDay(history.at(-1).day);
    svg.append(endLabel, firstDay, lastDay);

    // Survol : un repère vertical se cale sur le relevé le plus proche du pointeur.
    const crosshair = svgElement('line', { y1: PADDING.top, y2: plotBottom, stroke: HAIRLINE, 'stroke-width': 1, visibility: 'hidden' });
    const marker = svgElement('circle', { r: 4, fill: INK, stroke: '#fff', 'stroke-width': 2, visibility: 'hidden' });
    const hitArea = svgElement('rect', { x: 0, y: 0, width, height: HEIGHT, fill: 'transparent' });
    svg.append(crosshair, marker, hitArea);

    const tooltip = document.createElement('div');
    tooltip.className = 'pointer-events-none absolute rounded-xl bg-white px-3 py-2 text-xs shadow-lg ring-1 ring-neutral-200';
    tooltip.hidden = true;

    hitArea.addEventListener('pointermove', (event) => {
        const pointerX = event.clientX - svg.getBoundingClientRect().left;
        let nearest = 0;
        times.forEach((time, i) => {
            if (Math.abs(x(time) - pointerX) < Math.abs(x(times[nearest]) - pointerX)) nearest = i;
        });

        const pointX = x(times[nearest]);
        const pointY = y(prices[nearest]);
        crosshair.setAttribute('x1', pointX);
        crosshair.setAttribute('x2', pointX);
        marker.setAttribute('cx', pointX);
        marker.setAttribute('cy', pointY);
        crosshair.setAttribute('visibility', 'visible');
        marker.setAttribute('visibility', 'visible');

        tooltip.textContent = `${formatDay(history[nearest].day)} · ${formatPrice(prices[nearest])}`;
        tooltip.hidden = false;
        tooltip.style.left = `${Math.min(pointX + 12, width - tooltip.offsetWidth)}px`;
        // Les éléments SVG n'ont pas d'offsetTop : on mesure l'écart avec le conteneur.
        const svgTop = svg.getBoundingClientRect().top - container.getBoundingClientRect().top;
        tooltip.style.top = `${svgTop + Math.max(pointY - 44, 0)}px`;
    });
    hitArea.addEventListener('pointerleave', () => {
        crosshair.setAttribute('visibility', 'hidden');
        marker.setAttribute('visibility', 'hidden');
        tooltip.hidden = true;
    });

    // Vue tableau : chaque relevé reste lisible sans survol (clavier, lecteur d'écran).
    const details = document.createElement('details');
    details.className = 'mt-2 text-sm text-neutral-500';
    const summary = document.createElement('summary');
    summary.className = 'cursor-pointer';
    summary.textContent = 'Voir les relevés';
    const list = document.createElement('ul');
    list.className = 'mt-2 space-y-1';
    [...history].reverse().forEach((point) => {
        const item = document.createElement('li');
        item.textContent = `${formatDay(point.day)} — ${formatPrice(point.price_value)}`;
        list.append(item);
    });
    details.append(summary, list);

    container.append(svg, tooltip, details);
}
