import re
import requests
import unicodedata
from typing import List, Optional
from bs4 import BeautifulSoup
from app.models.product import Product

class ScraperService:
    def __init__(self, base_url: str = "https://www.jumia.ci"):
        self.base_url = base_url
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }

    @staticmethod
    def normalize_text(text: str) -> str:
        return ''.join(c for c in unicodedata.normalize('NFD', text) 
                      if unicodedata.category(c) != 'Mn').lower()

    def fetch_page(self, url: str) -> str:
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        return response.text

    def parse_products(self, html: str) -> List[Product]:
        soup = BeautifulSoup(html, "html.parser")
        products = soup.find_all("article", class_="prd")
        product_list = []
        
        for product in products:
            product_data = self._extract_product_data(product)
            product_list.append(Product.from_dict(product_data))
        
        return sorted(product_list, key=lambda x: x.price_value)

    def _extract_product_data(self, product_element) -> dict:
        title = self._get_title(product_element)
        price_data = self._get_price(product_element)
        product_url = self._get_product_url(product_element)
        image_url = self._get_image_url(product_element)
        
        return {
            "title": title,
            "price": price_data["price"],
            "price_value": price_data["price_value"],
            "product_url": product_url,
            "image_url": image_url
        }

    def _get_title(self, product_element) -> str:
        title_tag = product_element.find("h3", class_="name")
        return title_tag.text.strip() if title_tag else "Titre non trouvé"

    def _get_price(self, product_element) -> dict:
        price_tag = product_element.find("div", class_="prc")
        price = price_tag.text.strip() if price_tag else "Prix non trouvé"
        
        price_value = 0
        if price_tag:
            price_text = price_tag.text.strip()
            numeric_price = re.sub(r'[^\d]', '', price_text)
            price_value = int(numeric_price) if numeric_price else 0
            
        return {"price": price, "price_value": price_value}

    def _get_product_url(self, product_element) -> str:
        link_tag = product_element.find("a", class_="core")
        return f"{self.base_url}{link_tag['href']}" if link_tag and link_tag.has_attr("href") else "URL non trouvée"

    def _get_image_url(self, product_element) -> str:
        image_tag = product_element.find("img", class_="img")
        return (image_tag["data-src"] if image_tag and image_tag.has_attr("data-src") 
                else (image_tag["src"] if image_tag else "Pas d'image"))
    

    def search_products(self, keyword: str, max_pages: int = 100) -> List[Product]:
        all_products = []
        
        for page in range(1, max_pages + 1):
            try:
                url = f"{self.base_url}/catalog/?q={keyword.replace(' ', '+')}&page={page}"
                html = self.fetch_page(url)
                products = self.parse_products(html)
                
                if not products:
                    break
                    
                all_products.extend(products)
                print(f"Page {page}: {len(products)} produits trouvés")
                
            except Exception as e:
                print(f"Erreur lors de la récupération de la page {page}: {str(e)}")
                break
                
        return all_products 