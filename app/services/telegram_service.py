from typing import List, Optional
import requests


class TelegramService:
    """Appels à l'API Bot de Telegram (https://core.telegram.org/bots/api)."""

    def __init__(self, token: str, bot_username: str):
        self.token = token
        self.bot_username = bot_username

    @property
    def configured(self) -> bool:
        return bool(self.token and self.bot_username)

    def link_url(self, visitor_id: str) -> str:
        # Ouvrir ce lien puis appuyer sur « Démarrer » envoie « /start <visitor_id> » au bot.
        return f"https://t.me/{self.bot_username}?start={visitor_id}"

    def send_message(self, chat_id: int, text: str) -> None:
        self._call("sendMessage", {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}, timeout=15)

    def get_updates(self, offset: Optional[int], timeout: int = 25) -> List[dict]:
        # Long polling : Telegram garde la requête ouverte jusqu'à `timeout` secondes en attendant un message.
        return self._call("getUpdates", {"offset": offset, "timeout": timeout}, timeout=timeout + 10)

    def _call(self, method: str, payload: dict, timeout: int):
        response = requests.post(f"https://api.telegram.org/bot{self.token}/{method}", json=payload, timeout=timeout)
        data = response.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram {method} : {data.get('description', response.status_code)}")
        return data["result"]
