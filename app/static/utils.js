export const { animate, inView, stagger } = window.Motion;

export const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
export const easeOut = [0.22, 1, 0.36, 1];

const numberFormat = new Intl.NumberFormat('fr-FR');
const dayFormat = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'short' });

export const formatPrice = (value) => `${numberFormat.format(value)} FCFA`;

// « 2026-12-09 » → « 9 déc. » (lu en heure locale pour ne pas décaler d'un jour).
export const formatDay = (isoDay) => dayFormat.format(new Date(`${isoDay}T00:00:00`));

/** Identifiant anonyme du visiteur, créé au premier passage et conservé dans le navigateur. */
export function getVisitorId() {
    let visitorId = localStorage.getItem('cbon.visitorId');
    if (!visitorId) {
        visitorId = crypto.randomUUID().replaceAll('-', '');
        localStorage.setItem('cbon.visitorId', visitorId);
    }
    return visitorId;
}

/** Appel à l'API JSON de C'BON ; lève une Error avec le message du serveur en cas d'échec. */
export async function fetchJson(url, options = {}) {
    const response = await fetch(url, {
        ...options,
        headers: { 'Content-Type': 'application/json', ...options.headers },
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
        throw new Error(data.error || `Erreur ${response.status}`);
    }
    return data;
}

export function openDialog(dialog) {
    dialog.showModal();
    if (!reduceMotion) {
        animate(dialog, { opacity: [0, 1], scale: [0.97, 1] }, { duration: 0.35, ease: easeOut });
    }
}

/** Fermeture par le bouton × ou par un clic sur le fond assombri. */
export function setupDialogClose(dialog) {
    dialog.querySelector('[data-close]').addEventListener('click', () => dialog.close());
    dialog.addEventListener('click', (event) => {
        if (event.target === dialog) dialog.close();
    });
}
