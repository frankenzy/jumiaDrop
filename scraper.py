import re
import requests
import unicodedata
from bs4 import BeautifulSoup
from flask import Flask, render_template, request

app = Flask(__name__)
app.secret_key = "votre_cle_secrete"

def normalize_text(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text) if unicodedata.category(c) != 'Mn').lower()

def fetch_page(url, headers):
    response = requests.get(url, headers=headers)
    response.raise_for_status()
    return response.text

def fetch_all_pages(base_url, headers, max_pages=20):
    all_products = []
    for page in range(1, max_pages + 1):
        try:
            url = f"{base_url}&page={page}"
            html = fetch_page(url, headers)
            products = parse_products(html)
            if not products:  # Si aucun produit trouvé, on arrête
                break
            all_products.extend(products)
            print(f"Page {page}: {len(products)} produits trouvés")
        except Exception as e:
            print(f"Erreur lors de la récupération de la page {page}: {str(e)}")
            break
    return all_products

def parse_products(html):
    soup = BeautifulSoup(html, "html.parser")
    products = soup.find_all("article", class_="prd")
    product_list = []
    
    for product in products:
        title_tag = product.find("h3", class_="name")
        title = title_tag.text.strip() if title_tag else "Titre non trouvé"
        
        price_tag = product.find("div", class_="prc")
        price = price_tag.text.strip() if price_tag else "Prix non trouvé"

        link_tag = product.find("a", class_="core")
        product_url = f"https://www.jumia.ci{link_tag['href']}" if link_tag and link_tag.has_attr("href") else "URL non trouvée"
        
        image_tag = product.find("img", class_="img")
        image_url = image_tag["data-src"] if image_tag and image_tag.has_attr("data-src") else (
                    image_tag["src"] if image_tag else "Pas d'image")
        
        # Nettoyage du prix
        price_value = 0
        if price_tag:
            price_text = price_tag.text.strip()
            numeric_price = re.sub(r'[^\d]', '', price_text)
            price_value = int(numeric_price) if numeric_price else 0
            
        product_list.append({
            "title": title,
            "price": price,
            "price_value": price_value,
            "product_url": product_url,
            "image_url": image_url
        })
    
    return sorted(product_list, key=lambda x: x['price_value'])

@app.route('/', methods=['GET', 'POST'])
def home():
    if request.method == 'POST':
        keyword = request.form['keyword']
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"}
        
        try:
            base_url = f"https://www.jumia.ci/catalog/?q={keyword.replace(' ', '+')}"
            products = fetch_all_pages(base_url, headers)
            return render_template('index.html', products=products, keyword=keyword)
        
        except Exception as e:
            error = f"Erreur lors de la récupération des données : {str(e)}"
            return render_template('index.html', error=error)
    
    return render_template('index.html')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)