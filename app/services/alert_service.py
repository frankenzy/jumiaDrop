from datetime import datetime
from typing import List, Optional
from app.database import connection

MAX_ALERTS_PER_VISITOR = 50


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class AlertService:
    def __init__(self, db_path: str):
        self.db_path = db_path

    def create(self, visitor_id: str, product_url: str, title: str, image_url: str, target_price: int) -> dict:
        with connection(self.db_path) as conn:
            count = conn.execute(
                "SELECT COUNT(*) FROM alerts WHERE visitor_id = ? AND triggered_at IS NULL", (visitor_id,)
            ).fetchone()[0]
            if count >= MAX_ALERTS_PER_VISITOR:
                raise ValueError(f"Limite de {MAX_ALERTS_PER_VISITOR} alertes actives atteinte.")

            cursor = conn.execute(
                """INSERT INTO alerts (visitor_id, product_url, title, image_url, target_price, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (visitor_id, product_url, title, image_url, target_price, _now()),
            )
            row = conn.execute("SELECT * FROM alerts WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return dict(row)

    def list_for_visitor(self, visitor_id: str) -> List[dict]:
        with connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM alerts WHERE visitor_id = ? ORDER BY triggered_at IS NOT NULL, created_at DESC",
                (visitor_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def delete(self, visitor_id: str, alert_id: int) -> bool:
        with connection(self.db_path) as conn:
            cursor = conn.execute("DELETE FROM alerts WHERE id = ? AND visitor_id = ?", (alert_id, visitor_id))
        return cursor.rowcount > 0

    def link_telegram(self, visitor_id: str, chat_id: int) -> None:
        with connection(self.db_path) as conn:
            conn.execute(
                """INSERT INTO telegram_subscribers (visitor_id, chat_id, linked_at) VALUES (?, ?, ?)
                   ON CONFLICT (visitor_id) DO UPDATE SET chat_id = excluded.chat_id, linked_at = excluded.linked_at""",
                (visitor_id, chat_id, _now()),
            )

    def telegram_chat_id(self, visitor_id: str) -> Optional[int]:
        with connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT chat_id FROM telegram_subscribers WHERE visitor_id = ?", (visitor_id,)
            ).fetchone()
        return row["chat_id"] if row else None

    def alerts_to_check(self) -> List[dict]:
        """Alertes pas encore déclenchées dont le visiteur a relié son Telegram (sinon personne à prévenir)."""
        with connection(self.db_path) as conn:
            rows = conn.execute(
                """SELECT alerts.*, telegram_subscribers.chat_id FROM alerts
                   JOIN telegram_subscribers USING (visitor_id)
                   WHERE alerts.triggered_at IS NULL"""
            ).fetchall()
        return [dict(row) for row in rows]

    def record_check(self, alert_id: int, price: int, triggered: bool) -> None:
        with connection(self.db_path) as conn:
            conn.execute(
                "UPDATE alerts SET last_checked_at = ?, last_price = ?, triggered_at = ? WHERE id = ?",
                (_now(), price, _now() if triggered else None, alert_id),
            )
