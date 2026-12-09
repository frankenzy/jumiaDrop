from datetime import date, timedelta
from typing import Dict, List, Set
from app.database import connection


class PriceHistoryService:
    def __init__(self, db_path: str):
        self.db_path = db_path

    def record(self, prices: Dict[str, int]) -> None:
        """Enregistre le prix du jour de chaque produit (product_url → prix). Les prix inconnus (0) sont ignorés."""
        today = date.today().isoformat()
        rows = [(url, today, price) for url, price in prices.items() if price]
        with connection(self.db_path) as conn:
            conn.executemany(
                """INSERT INTO price_history (product_url, day, price_value) VALUES (?, ?, ?)
                   ON CONFLICT (product_url, day) DO UPDATE SET price_value = excluded.price_value""",
                rows,
            )

    def history(self, product_url: str, days: int = 90) -> List[dict]:
        since = (date.today() - timedelta(days=days)).isoformat()
        with connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT day, price_value FROM price_history WHERE product_url = ? AND day >= ? ORDER BY day",
                (product_url, since),
            ).fetchall()
        return [dict(row) for row in rows]

    def latest(self, product_urls: List[str]) -> Dict[str, dict]:
        """Dernier prix connu de chaque produit : product_url → {price_value, day}."""
        if not product_urls:
            return {}
        placeholders = ",".join("?" * len(product_urls))
        with connection(self.db_path) as conn:
            rows = conn.execute(
                f"""SELECT product_url, price_value, day FROM price_history AS h
                    WHERE product_url IN ({placeholders})
                      AND day = (SELECT MAX(day) FROM price_history WHERE product_url = h.product_url)""",
                product_urls,
            ).fetchall()
        return {row["product_url"]: {"price_value": row["price_value"], "day": row["day"]} for row in rows}

    def lowest_in_30_days(self, prices: Dict[str, int]) -> Set[str]:
        """Produits dont le prix actuel est strictement inférieur à tous les relevés des 30 jours précédents.

        Un produit sans relevé antérieur n'est pas retenu : on ne peut pas parler de baisse.
        """
        if not prices:
            return set()
        today = date.today()
        since = (today - timedelta(days=30)).isoformat()
        placeholders = ",".join("?" * len(prices))
        with connection(self.db_path) as conn:
            rows = conn.execute(
                f"""SELECT product_url, MIN(price_value) AS lowest FROM price_history
                    WHERE product_url IN ({placeholders}) AND day >= ? AND day < ?
                    GROUP BY product_url""",
                [*prices.keys(), since, today.isoformat()],
            ).fetchall()
        return {row["product_url"] for row in rows if 0 < prices[row["product_url"]] < row["lowest"]}
