import json
import re
import time
import unicodedata
from typing import Dict, Iterable, Iterator, List, Optional
from bs4 import BeautifulSoup
from playwright.sync_api import Page, sync_playwright, TimeoutError as PlaywrightTimeoutError
from app.models.product import Product

# Valeurs que Jumia met dans le champ « marque » des articles qui n'en ont pas.
NO_BRAND_VALUES = {"", "generic", "autre", "no", "none", "no brand"}


class ScraperService:
    def __init__(self, base_url: str = "https://www.jumia.ci", cache_ttl_seconds: int = 1800):
        self.base_url = base_url
        self.cache_ttl_seconds = cache_ttl_seconds
        # Recherches terminées : clé (mot-clé normalisé, première page, dernière page) → (heure d'enregistrement, produits).
        self._cache = {}

    @staticmethod
    def normalize_text(text: str) -> str:
        return ''.join(c for c in unicodedata.normalize('NFD', text)
                      if unicodedata.category(c) != 'Mn').lower()

    def is_relevant(self, title: str, keyword: str) -> bool:
        # Un article est pertinent si son titre contient chaque mot recherché (sans accents ni casse).
        # Les mots d'une lettre (« à », « a ») sont ignorés.
        normalized_title = self.normalize_text(title)
        words = [word for word in re.split(r'\W+', self.normalize_text(keyword)) if len(word) > 1]
        return all(word in normalized_title for word in words)

    def fetch_page(self, browser_page: Page, url: str) -> str:
        # Jumia est protégé par Cloudflare, qui renvoie 403 aux requêtes HTTP simples :
        # un vrai navigateur est nécessaire pour passer la vérification.
        # Jumia (ou sa vérification Cloudflare) ne répond parfois pas à temps : un second essai suffit en général.
        for attempt in (1, 2):
            try:
                response = browser_page.goto(url, wait_until="domcontentloaded")
            except PlaywrightTimeoutError:
                if attempt == 2:
                    raise
                continue
            if response is not None and response.status < 400:
                break
            if attempt == 2:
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
        rating_data = self._get_rating(product_element)

        return {
            "title": title,
            "price": price_data["price"],
            "price_value": price_data["price_value"],
            "product_url": product_url,
            "image_url": image_url,
            "brand": self._get_brand(product_element),
            "old_price_value": self._get_old_price_value(product_element),
            "discount": self._get_discount(product_element),
            "rating": rating_data["rating"],
            "reviews_count": rating_data["reviews_count"],
            "express": product_element.find(class_="_xprs") is not None,
        }

    @staticmethod
    def _to_int(text: str) -> Optional[int]:
        digits = re.sub(r'[^\d]', '', text)
        return int(digits) if digits else None

    def _get_title(self, product_element) -> str:
        title_tag = product_element.find("h3", class_="name")
        return title_tag.text.strip() if title_tag else "Titre non trouvé"

    def _get_price(self, product_element) -> dict:
        price_tag = product_element.find("div", class_="prc")
        price = price_tag.text.strip() if price_tag else "Prix non trouvé"
        price_value = (self._to_int(price_tag.text) if price_tag else None) or 0
        return {"price": price, "price_value": price_value}

    def _get_old_price_value(self, product_element) -> Optional[int]:
        old_price_tag = product_element.find("div", class_="old")
        return self._to_int(old_price_tag.text) if old_price_tag else None

    def _get_discount(self, product_element) -> int:
        discount_tag = product_element.find(class_="_dsct")
        return (self._to_int(discount_tag.text) if discount_tag else None) or 0

    def _get_rating(self, product_element) -> dict:
        average_tag = product_element.find(class_="rv-avg")
        count_tag = product_element.find(class_="rv-cnt")
        try:
            rating = float(average_tag.text.strip().replace(',', '.')) if average_tag else None
        except ValueError:
            rating = None
        reviews_count = (self._to_int(count_tag.text) if count_tag else None) or 0
        return {"rating": rating, "reviews_count": reviews_count}

    def _get_brand(self, product_element) -> str:
        link_tag = product_element.find("a", class_="core")
        brand = (link_tag.get("data-ga4-item_brand") or "").strip() if link_tag else ""
        return "" if brand.lower() in NO_BRAND_VALUES else brand

    def _get_product_url(self, product_element) -> str:
        link_tag = product_element.find("a", class_="core")
        return f"{self.base_url}{link_tag['href']}" if link_tag and link_tag.has_attr("href") else "URL non trouvée"

    def _get_image_url(self, product_element) -> str:
        image_tag = product_element.find("img", class_="img")
        return (image_tag["data-src"] if image_tag and image_tag.has_attr("data-src")
                else (image_tag["src"] if image_tag else "Pas d'image"))

    def stream_search(self, keyword: str, first_page: int, last_page: int) -> Iterator[List[Product]]:
        """Renvoie les produits page par page, au fur et à mesure de leur récupération.

        Une recherche identique terminée depuis moins de cache_ttl_seconds est renvoyée
        d'un bloc depuis le cache, sans solliciter Jumia.
        """
        cache_key = (self.normalize_text(keyword).strip(), first_page, last_page)
        cached = self._cache.get(cache_key)
        if cached and time.monotonic() - cached[0] < self.cache_ttl_seconds:
            yield cached[1]
            return

        all_products = []
        for products in self._fetch_pages(keyword, first_page, last_page):
            all_products.extend(products)
            yield products

        # Mise en cache seulement si la recherche est allée au bout (pas d'erreur, client toujours connecté).
        # Les entrées expirées sont retirées au passage pour que le cache ne grossisse pas indéfiniment.
        now = time.monotonic()
        self._cache = {key: entry for key, entry in self._cache.items() if now - entry[0] < self.cache_ttl_seconds}
        self._cache[cache_key] = (now, all_products)

    def _fetch_pages(self, keyword: str, first_page: int, last_page: int) -> Iterator[List[Product]]:
        seen_urls = set()

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                browser_page = browser.new_page(locale="fr-FR")

                for page in range(first_page, last_page + 1):
                    url = f"{self.base_url}/catalog/?q={keyword.replace(' ', '+')}&sort=lowest-price&page={page}"
                    products = self.parse_products(self.fetch_page(browser_page, url))
                    if not products:
                        break

                    new_products = []
                    for product in products:
                        # Jumia répète les annonces sponsorisées d'une page à l'autre.
                        if product.product_url not in seen_urls:
                            seen_urls.add(product.product_url)
                            product.relevant = self.is_relevant(product.title, keyword)
                            new_products.append(product)

                    print(f"Page {page}: {len(products)} produits trouvés")
                    yield new_products
            finally:
                browser.close()

    def fetch_product_prices(self, product_urls: Iterable[str]) -> Dict[str, Optional[int]]:
        """Prix actuel de chaque fiche produit (None si la page n'a pas pu être lue)."""
        prices = {}
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                browser_page = browser.new_page(locale="fr-FR")
                for url in product_urls:
                    try:
                        response = browser_page.goto(url, wait_until="domcontentloaded")
                        if response is None or response.status >= 400:
                            raise RuntimeError(f"réponse HTTP {response.status if response else 'absente'}")
                        browser_page.wait_for_selector('script[type="application/ld+json"]', state="attached", timeout=15000)
                        prices[url] = self.parse_product_price(browser_page.content())
                    except Exception as e:
                        print(f"Prix illisible pour {url} : {e}")
                        prices[url] = None
            finally:
                browser.close()
        return prices

    @staticmethod
    def parse_product_price(html: str) -> Optional[int]:
        # Les données structurées schema.org sont plus stables que les classes CSS de Jumia.
        soup = BeautifulSoup(html, "html.parser")
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "")
            except ValueError:
                continue
            nodes = data.get("@graph", [data]) if isinstance(data, dict) else data
            for node in nodes:
                if isinstance(node, dict) and node.get("@type") == "Product":
                    offers = node.get("offers") or {}
                    offer = offers[0] if isinstance(offers, list) and offers else offers
                    if not isinstance(offer, dict):
                        continue
                    price = offer.get("price") or offer.get("lowPrice")
                    if price:
                        return round(float(price))
        return None
