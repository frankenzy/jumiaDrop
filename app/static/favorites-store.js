// Favoris enregistrés dans le navigateur : pas de compte, donc rien n'est stocké côté serveur.
const STORAGE_KEY = 'cbon.favorites';
const listeners = new Set();

/** Liste des favoris : { product, price_at_add, added_at }, le plus récent en premier. */
export function getFavorites() {
    try {
        return JSON.parse(localStorage.getItem(STORAGE_KEY)) || [];
    } catch {
        return [];
    }
}

function save(favorites) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(favorites));
    listeners.forEach((listener) => listener(favorites));
}

export function isFavorite(productUrl) {
    return getFavorites().some((favorite) => favorite.product.product_url === productUrl);
}

export function toggleFavorite(product) {
    const favorites = getFavorites();
    if (isFavorite(product.product_url)) {
        save(favorites.filter((favorite) => favorite.product.product_url !== product.product_url));
    } else {
        save([{ product, price_at_add: product.price_value, added_at: new Date().toISOString() }, ...favorites]);
    }
}

export function onFavoritesChange(listener) {
    listeners.add(listener);
}
