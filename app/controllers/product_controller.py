import json
from flask import Blueprint, Response, current_app, render_template, request
from app.config.config import Config
from app.services.price_history_service import PriceHistoryService
from app.services.scraper_service import ScraperService

product_bp = Blueprint('product', __name__)
scraper_service = ScraperService()
price_history = PriceHistoryService(Config.DATABASE_PATH)


def server_sent_event(event: str, data) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@product_bp.route('/')
def home():
    # La recherche elle-même est lancée par app.js, qui ouvre le flux /search/stream.
    return render_template('index.html', keyword=request.args.get('q', '').strip(),
                           default_pages=current_app.config['MAX_PAGES'],
                           max_pages_limit=current_app.config['MAX_PAGES_LIMIT'])


@product_bp.route('/search/stream')
def search_stream():
    keyword = request.args.get('q', '').strip()
    if not keyword:
        return {"error": "Paramètre q manquant"}, 400

    # Nombre de pages choisi par le visiteur (bouton « Pages »), ramené entre 1 et MAX_PAGES_LIMIT.
    requested_pages = request.args.get('pages', type=int) or current_app.config['MAX_PAGES']
    max_pages = min(max(requested_pages, 1), current_app.config['MAX_PAGES_LIMIT'])

    def events():
        try:
            for products in scraper_service.stream_search(keyword, max_pages):
                # Chaque recherche alimente l'historique des prix (un relevé par produit et par jour).
                prices = {product.product_url: product.price_value for product in products}
                price_history.record(prices)
                lowest = price_history.lowest_in_30_days(prices)
                for product in products:
                    product.lowest_in_30_days = product.product_url in lowest
                yield server_sent_event('products', [product.to_dict() for product in products])
        except Exception as e:
            yield server_sent_event('failure', {"message": f"Erreur lors de la récupération des données : {e}"})
        yield server_sent_event('done', {})

    # X-Accel-Buffering : empêche un éventuel proxy Nginx de retenir les événements jusqu'à la fin.
    return Response(events(), mimetype='text/event-stream',
                    headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})
