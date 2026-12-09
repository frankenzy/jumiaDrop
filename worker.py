"""Worker C'BON : relie les visiteurs à Telegram et envoie les alertes de baisse de prix.

À lancer à côté du site, dans un second terminal : python worker.py
"""
import html
import re
import sys
import time

from app.config.config import Config
from app.database import init_db
from app.services.alert_service import AlertService
from app.services.price_history_service import PriceHistoryService
from app.services.scraper_service import ScraperService
from app.services.telegram_service import TelegramService

START_COMMAND = re.compile(r'^/start\s+([A-Za-z0-9_-]{16,64})$')

alert_service = AlertService(Config.DATABASE_PATH)
price_history = PriceHistoryService(Config.DATABASE_PATH)
scraper_service = ScraperService(Config.BASE_URL)
telegram = TelegramService(Config.TELEGRAM_BOT_TOKEN, Config.TELEGRAM_BOT_USERNAME)


def format_price(value: int) -> str:
    return f"{value:,}".replace(",", " ") + " FCFA"


def handle_update(update: dict) -> None:
    message = update.get("message") or {}
    chat_id = (message.get("chat") or {}).get("id")
    text = (message.get("text") or "").strip()
    if not chat_id:
        return

    match = START_COMMAND.match(text)
    if match:
        alert_service.link_telegram(match.group(1), chat_id)
        telegram.send_message(chat_id, "✅ C'BON est connecté. Vous recevrez ici vos alertes de baisse de prix.")
    else:
        telegram.send_message(chat_id, "Pour recevoir des alertes, créez-en une depuis une fiche produit sur C'BON, "
                                       "puis utilisez le lien Telegram proposé.")


def check_alerts() -> None:
    alerts = alert_service.alerts_to_check()
    if not alerts:
        return

    urls = list(dict.fromkeys(alert["product_url"] for alert in alerts))
    print(f"Vérification de {len(alerts)} alerte(s) sur {len(urls)} produit(s)…")
    prices = scraper_service.fetch_product_prices(urls)
    price_history.record({url: price for url, price in prices.items() if price})

    for alert in alerts:
        price = prices.get(alert["product_url"])
        if price is None:
            continue

        triggered = price <= alert["target_price"]
        if triggered:
            try:
                telegram.send_message(alert["chat_id"], (
                    f"📉 <b>Baisse de prix sur C'BON</b>\n\n"
                    f"{html.escape(alert['title'])}\n"
                    f"Prix actuel : <b>{format_price(price)}</b> (votre seuil : {format_price(alert['target_price'])})\n\n"
                    f"{html.escape(alert['product_url'])}"
                ))
            except Exception as e:
                # L'alerte reste active : elle sera renvoyée à la prochaine vérification.
                print(f"Envoi impossible pour l'alerte {alert['id']} : {e}")
                triggered = False
        alert_service.record_check(alert["id"], price, triggered)


def main() -> None:
    if not telegram.configured:
        sys.exit("TELEGRAM_BOT_TOKEN et TELEGRAM_BOT_USERNAME doivent être renseignés dans .env (voir .env.example).")

    init_db(Config.DATABASE_PATH)
    interval_seconds = Config.ALERT_CHECK_INTERVAL_MINUTES * 60
    next_check = 0.0
    offset = None
    print(f"Worker C'BON démarré (@{Config.TELEGRAM_BOT_USERNAME}, alertes vérifiées toutes les "
          f"{Config.ALERT_CHECK_INTERVAL_MINUTES} min).")

    while True:
        try:
            for update in telegram.get_updates(offset):
                offset = update["update_id"] + 1
                handle_update(update)
        except Exception as e:
            print(f"Erreur Telegram : {e}")
            time.sleep(5)

        if time.monotonic() >= next_check:
            try:
                check_alerts()
            except Exception as e:
                print(f"Erreur pendant la vérification des alertes : {e}")
            next_check = time.monotonic() + interval_seconds


if __name__ == "__main__":
    main()
