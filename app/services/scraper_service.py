import re
import unicodedata
from typing import List, Optional
from bs4 import BeautifulSoup
from playwright.sync_api import Page, sync_playwright, TimeoutError as PlaywrightTimeoutError
from app.models.product import Product

class ScraperService:
    def __init__(self, base_url: str = "https://www.jumia.ci"):
        self.base_url = base_url

    @staticmethod
    def normalize_text(text: str) -> str:
        return ''.join(c for c in unicodedata.normalize('NFD', text) 
                      if unicodedata.category(c) != 'Mn').lower()

    def fetch_page(self, browser_page: Page, url: str) -> str:
        # Jumia est protégé par Cloudflare, qui renvoie 403 aux requêtes HTTP simples :
        # un vrai navigateur est nécessaire pour passer la vérification.
        response = browser_page.goto(url, wait_until="domcontentloaded")
        if response is None or response.status >= 400:
            status = response.status if response else "aucune réponse"
            raise RuntimeError(f"Réponse HTTP {status} pour {url}")

        try:
            browser_page.wait_for_selector("article.prd", timeout=15000)
        except PlaywrightTimeoutError:
            pass  # Page sans produit (fin des résultats) : parse_products renverra une liste vide.

        return browser_page.content()

    def parse_products(self, html: str) -> List[Product]:
        soup = BeautifulSoup(html, "html.parser")
        products = soup.find_all("article", class_="prd")
        product_list = []
        
        for product in products:
            product_data = self._extract_product_data(product)
            product_list.append(Product.from_dict(product_data))
        
        return product_list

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
        seen_urls = set()

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            browser_page = browser.new_page(locale="fr-FR")

            for page in range(1, max_pages + 1):
                try:
                    url = f"{self.base_url}/catalog/?q={keyword.replace(' ', '+')}&sort=lowest-price&page={page}"
                    html = self.fetch_page(browser_page, url)
                    products = self.parse_products(html)

                    if not products:
                        break

                    for product in products:
                        # Jumia répète les annonces sponsorisées d'une page à l'autre.
                        if product.product_url not in seen_urls:
                            seen_urls.add(product.product_url)
                            all_products.append(product)
                    print(f"Page {page}: {len(products)} produits trouvés")

                except Exception as e:
                    print(f"Erreur lors de la récupération de la page {page}: {str(e)}")
                    break

            browser.close()

        # Tri sur l'ensemble des pages : trier page par page ne donne pas un ordre global.
        return sorted(all_products, key=lambda x: x.price_value)
