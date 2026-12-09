import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS price_history (
    product_url TEXT NOT NULL,
    day TEXT NOT NULL,              -- AAAA-MM-JJ : un relevé par produit et par jour (le dernier de la journée).
    price_value INTEGER NOT NULL,
    PRIMARY KEY (product_url, day)
);

CREATE TABLE IF NOT EXISTS telegram_subscribers (
    visitor_id TEXT PRIMARY KEY,    -- Identifiant anonyme généré par le navigateur du visiteur.
    chat_id INTEGER NOT NULL,
    linked_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    visitor_id TEXT NOT NULL,
    product_url TEXT NOT NULL,
    title TEXT NOT NULL,
    image_url TEXT NOT NULL,
    target_price INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    last_checked_at TEXT,
    last_price INTEGER,
    triggered_at TEXT               -- Renseigné quand l'alerte a été envoyée : elle n'est plus vérifiée ensuite.
);

CREATE INDEX IF NOT EXISTS alerts_visitor ON alerts (visitor_id);
"""


def init_db(db_path: str) -> None:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with connection(db_path) as conn:
        # WAL : le site et le worker peuvent lire et écrire en même temps sans se bloquer.
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)


@contextmanager
def connection(db_path: str):
    """Connexion SQLite validée en fin de bloc (annulée en cas d'erreur), puis fermée."""
    conn = sqlite3.connect(db_path, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()
