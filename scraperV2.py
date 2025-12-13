import requests
from bs4 import BeautifulSoup
import unicodedata
import re

def normalize_text(text):
    """Normalise le texte en supprimant les accents et en mettant en minuscules."""
    return ''.join(c for c in unicodedata.normalize('NFD', text) if unicodedata.category(c) != 'Mn').lower()

def fetch_page(url, headers):
    """Récupère le contenu HTML d'une page."""
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        return response.text
    else:
        raise Exception(f"Erreur : impossible de charger la page - Code {response.status_code}")

def parse_products(html):
    """Extrait tous les produits de la page HTML."""
    soup = BeautifulSoup(html, "html.parser")
    products = soup.find_all("article", class_="prd")
    print(f"Nombre de produits trouvés avant filtrage : {len(products)}")
    product_list = []
    
    for product in products:
        title_tag = product.find("h3", class_="name")
        title = title_tag.text.strip() if title_tag else "Titre non trouvé"
        
        price_tag = product.find("div", class_="prc")
        price = price_tag.text.strip() if price_tag else "Prix non trouvé"
        
        original_price = price_tag.get("old", "Non disponible") if price_tag else "Non disponible"
        
        discount_tag = product.find("div", class_="bdg _dsct")
        discount = discount_tag.text.strip() if discount_tag else "Pas de remise"
        
        # Extraction de la valeur numérique du prix
        if price_tag:
            price_text = price_tag.text.strip()
            numeric_price_str = re.sub(r'[^\d]', '', price_text)  # Supprime tout sauf les chiffres
            price_value = int(numeric_price_str) if numeric_price_str else 0
        else:
            price_value = 0  # Valeur par défaut si le prix est manquant
        
        product_list.append({
            "title": title,
            "price": price,
            "original_price": original_price,
            "discount": discount,
            "price_value": price_value  # Nouvelle clé pour le tri
        })
    
    print("Titres trouvés avant filtrage :")
    for p in product_list:
        print(f"- {p['title']}")
    return product_list

def filter_products(products, keyword):
    """Filtre les produits en fonction d'un mot-clé normalisé."""
    normalized_keyword = normalize_text(keyword)
    return [product for product in products if normalized_keyword in normalize_text(product["title"])]

def display_products(products):
    """Affiche les produits filtrés."""
    if not products:
        print("Aucun produit trouvé pour ce mot-clé.")
    for product in products:
        print(f"Titre : {product['title']}")
        print(f"Prix : {product['price']}")
        print(f"Prix original : {product['original_price']}")
        print(f"Remise : {product['discount']}")
        print("---")

if __name__ == "__main__":
    keyword = input("Entrez le nom de l'article à chercher (ex. 'corde', 'téléphone') : ")
    url = f"https://www.jumia.ci/catalog/?q={keyword.replace(' ', '+')}"
    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.114 Safari/537.36"}

    try:
        html = fetch_page(url, headers)
        products = parse_products(html)
        products.sort(key=lambda x: x['price_value'])  # Tri par prix numérique
        display_products(products)
    except Exception as e:
        print(e)