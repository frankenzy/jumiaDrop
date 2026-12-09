from flask import Blueprint, current_app, render_template, request
from app.services.scraper_service import ScraperService

product_bp = Blueprint('product', __name__)
scraper_service = ScraperService()

@product_bp.route('/', methods=['GET', 'POST'])
def home():
    if request.method == 'POST':
        keyword = request.form['keyword']
        
        try:
            products = scraper_service.search_products(keyword, max_pages=current_app.config['MAX_PAGES'])
            return render_template('index.html', products=products, keyword=keyword)
        
        except Exception as e:
            error = f"Erreur lors de la récupération des données : {str(e)}"
            return render_template('index.html', error=error)
    
    return render_template('index.html') 