from dataclasses import asdict, dataclass
from typing import Optional

@dataclass
class Product:
    title: str
    price: str
    price_value: int
    product_url: str
    image_url: str
    brand: str = ""  # Vide pour les articles sans marque (« Generic », « Autre »… chez Jumia).
    old_price_value: Optional[int] = None
    discount: int = 0  # Remise en pourcentage.
    rating: Optional[float] = None
    reviews_count: int = 0
    express: bool = False  # Badge « Jumia Express ».
    relevant: bool = True  # Le titre contient tous les mots recherchés.
    lowest_in_30_days: bool = False  # Prix actuel inférieur à tous les relevés des 30 derniers jours.

    @classmethod
    def from_dict(cls, data: dict) -> 'Product':
        return cls(
            title=data.get('title', 'Titre non trouvé'),
            price=data.get('price', 'Prix non trouvé'),
            price_value=data.get('price_value', 0),
            product_url=data.get('product_url', 'URL non trouvée'),
            image_url=data.get('image_url', 'Pas d\'image'),
            brand=data.get('brand', ''),
            old_price_value=data.get('old_price_value'),
            discount=data.get('discount', 0),
            rating=data.get('rating'),
            reviews_count=data.get('reviews_count', 0),
            express=data.get('express', False),
        )

    def to_dict(self) -> dict:
        return asdict(self)
