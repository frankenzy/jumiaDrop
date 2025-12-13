import requests
from bs4 import BeautifulSoup

# URL du site à scraper
url = "https://www.jumia.ci/"

# Ajouter un User-Agent pour éviter un éventuel blocage
headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.114 Safari/537.36"}

# Faire une requête pour récupérer la page
response = requests.get(url, headers=headers)

# Vérifier si la requête a réussi (code 200 = OK)
if response.status_code == 200:
    # Analyser le HTML avec BeautifulSoup
    soup = BeautifulSoup(response.text, "html.parser")
    
    # Trouver tous les produits
    products = soup.find_all("article", class_="prd")
    
    # Boucle pour extraire titre, prix et remise de chaque produit
    for product in products:
        # Titre
        title_tag = product.find("div", class_="name")
        title = title_tag.text.strip() if title_tag else "Titre non trouvé"
        
        # Prix actuel
        price_tag = product.find("div", class_="prc")
        price = price_tag.text.strip() if price_tag else "Prix non trouvé"
        
        # Prix original (facultatif)
        original_price = price_tag.get("data-oprc", "Non disponible") if price_tag else "Non disponible"
        
        # Remise (facultatif)
        discount_tag = product.find("div", class_="bdg _dsct")
        discount = discount_tag.text.strip() if discount_tag else "Pas de remise"
        
        print(f"Titre : {title}")
        print(f"Prix : {price}")
        print(f"Prix original : {original_price}")
        print(f"Remise : {discount}")
        print("---")
else:
    print(f"Erreur : impossible de charger la page - Code {response.status_code}")