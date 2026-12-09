import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Les secrets (jeton du bot Telegram…) sont lus dans un fichier .env non versionné.
load_dotenv(PROJECT_ROOT / ".env")


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'votre_cle_secrete')
    DEBUG = os.environ.get('FLASK_DEBUG', '1') == '1'
    BASE_URL = "https://www.jumia.ci"
    MAX_PAGES = 5  # Résultats triés par prix croissant côté Jumia : les premières pages suffisent.
    MAX_PAGES_LIMIT = 200  # Plafond du réglage « Pages » proposé au visiteur (~3 s par page).

    DATABASE_PATH = os.environ.get('DATABASE_PATH', str(PROJECT_ROOT / "instance" / "cbon.db"))

    TELEGRAM_BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN', '')
    TELEGRAM_BOT_USERNAME = os.environ.get('TELEGRAM_BOT_USERNAME', '')  # Sans le « @ ».
    ALERT_CHECK_INTERVAL_MINUTES = int(os.environ.get('ALERT_CHECK_INTERVAL_MINUTES', 180))
