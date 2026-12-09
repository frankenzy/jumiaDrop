import json
from flask import Blueprint, Response, current_app, render_template, request
from app.services.scraper_service import ScraperService

product_bp = Blueprint('product', __name__)
scraper_service = ScraperService()


def server_sent_event(event: str, data) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@product_bp.route('/')
def home():
    # La recherche elle-même est lancée par app.js, qui ouvre le flux /search/stream.
    return render_template('index.html', keyword=request.args.get('q', '').strip())


@product_bp.route('/search/stream')
def search_stream():
    keyword = request.args.get('q', '').strip()
    if not keyword:
        return {"error": "Paramètre q manquant"}, 400

    max_pages = current_app.config['MAX_PAGES']

    def events():
        try:
            for products in scraper_service.stream_search(keyword, max_pages):
                yield server_sent_event('products', [product.to_dict() for product in products])
        except Exception as e:
            yield server_sent_event('failure', {"message": f"Erreur lors de la récupération des données : {e}"})
        yield server_sent_event('done', {})

    # X-Accel-Buffering : empêche un éventuel proxy Nginx de retenir les événements jusqu'à la fin.
    return Response(events(), mimetype='text/event-stream',
                    headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})
