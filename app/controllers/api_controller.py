import re
from flask import Blueprint, request
from app.config.config import Config
from app.services.alert_service import AlertService
from app.services.price_history_service import PriceHistoryService
from app.services.scraper_service import ScraperService
from app.services.telegram_service import TelegramService

api_bp = Blueprint('api', __name__, url_prefix='/api')

price_history = PriceHistoryService(Config.DATABASE_PATH)
alert_service = AlertService(Config.DATABASE_PATH)
telegram = TelegramService(Config.TELEGRAM_BOT_TOKEN, Config.TELEGRAM_BOT_USERNAME)
scraper_service = ScraperService(Config.BASE_URL)

# Même jeu de caractères que le paramètre « start » des liens Telegram.
VISITOR_ID_PATTERN = re.compile(r'^[A-Za-z0-9_-]{16,64}$')
MAX_PRICES_PER_REQUEST = 200
MAX_LIVE_REFRESH = 20  # Chaque fiche est lue par un navigateur (~2 s) : on limite la charge par requête.


def error(message: str, status: int = 400):
    return {"error": message}, status


def is_product_url(url) -> bool:
    return isinstance(url, str) and url.startswith(f"{Config.BASE_URL}/")


def product_urls_from_body():
    urls = (request.get_json(silent=True) or {}).get('urls')
    if not isinstance(urls, list) or not all(is_product_url(url) for url in urls):
        return None
    return list(dict.fromkeys(urls))  # Sans doublons, ordre conservé.


def visitor_id_from(value):
    return value if isinstance(value, str) and VISITOR_ID_PATTERN.match(value) else None


@api_bp.get('/history')
def history():
    url = request.args.get('url', '')
    if not is_product_url(url):
        return error("URL produit invalide.")
    return {"history": price_history.history(url)}


@api_bp.post('/prices')
def latest_prices():
    urls = product_urls_from_body()
    if urls is None or len(urls) > MAX_PRICES_PER_REQUEST:
        return error("Liste d'URL produit invalide.")
    return {"prices": price_history.latest(urls)}


@api_bp.post('/prices/refresh')
def refresh_prices():
    urls = product_urls_from_body()
    if urls is None or len(urls) > MAX_LIVE_REFRESH:
        return error(f"Liste d'URL produit invalide ({MAX_LIVE_REFRESH} au maximum).")

    live_prices = scraper_service.fetch_product_prices(urls)
    price_history.record({url: price for url, price in live_prices.items() if price})
    return {"prices": price_history.latest(urls)}


@api_bp.get('/alerts')
def list_alerts():
    visitor_id = visitor_id_from(request.args.get('visitor'))
    if not visitor_id:
        return error("Identifiant visiteur invalide.")

    return {
        "alerts": alert_service.list_for_visitor(visitor_id),
        "telegram": {
            "configured": telegram.configured,
            "linked": alert_service.telegram_chat_id(visitor_id) is not None,
            "link_url": telegram.link_url(visitor_id) if telegram.configured else None,
        },
    }


@api_bp.post('/alerts')
def create_alert():
    if not telegram.configured:
        return error("Les alertes Telegram ne sont pas configurées sur ce serveur.", 503)

    body = request.get_json(silent=True) or {}
    visitor_id = visitor_id_from(body.get('visitor'))
    product_url = body.get('product_url')
    title = body.get('title')
    image_url = body.get('image_url') or ''
    target_price = body.get('target_price')

    if not visitor_id:
        return error("Identifiant visiteur invalide.")
    if not is_product_url(product_url) or not isinstance(title, str) or not title.strip():
        return error("Produit invalide.")
    if not isinstance(image_url, str):
        return error("Image invalide.")
    if not isinstance(target_price, int) or isinstance(target_price, bool) or target_price <= 0:
        return error("Le prix cible doit être un nombre entier positif.")

    try:
        alert = alert_service.create(visitor_id, product_url, title.strip()[:300], image_url[:500], target_price)
    except ValueError as e:
        return error(str(e))
    return {"alert": alert}, 201


@api_bp.delete('/alerts/<int:alert_id>')
def delete_alert(alert_id: int):
    visitor_id = visitor_id_from(request.args.get('visitor'))
    if not visitor_id:
        return error("Identifiant visiteur invalide.")
    if not alert_service.delete(visitor_id, alert_id):
        return error("Alerte introuvable.", 404)
    return {"deleted": alert_id}
