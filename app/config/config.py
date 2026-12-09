import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'votre_cle_secrete')
    DEBUG = os.environ.get('FLASK_DEBUG', True)
    BASE_URL = "https://www.jumia.ci"
    MAX_PAGES = 5  # Résultats triés par prix croissant côté Jumia : les premières pages suffisent. 