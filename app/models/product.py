from dataclasses import dataclass
from typing import Optional

@dataclass
class Product:
    title: str
    price: str
    price_value: int
    product_url: str
    image_url: str

    @classmethod
    def from_dict(cls, data: dict) -> 'Product':
        return cls(
            title=data.get('title', 'Titre non trouvé'),
            price=data.get('price', 'Prix non trouvé'),
            price_value=data.get('price_value', 0),
            product_url=data.get('product_url', 'URL non trouvée'),
            image_url=data.get('image_url', 'Pas d\'image')
        )

    def to_dict(self) -> dict:
        return {
            'title': self.title,
            'price': self.price,
            'price_value': self.price_value,
            'product_url': self.product_url,
            'image_url': self.image_url
        } 