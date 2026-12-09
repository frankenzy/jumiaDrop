FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
# libatomic1 : requis par le pilote Node de Playwright, absent de l'image slim.
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir -r requirements.txt \
    && playwright install --with-deps chromium

COPY . .

# Render fournit le port dans $PORT. Un seul worker (Chromium est gourmand en mémoire),
# des threads pour servir les flux SSE en parallèle, et pas de timeout : une recherche
# sur 200 pages dure une dizaine de minutes.
CMD gunicorn run:app --bind 0.0.0.0:${PORT:-5000} --workers 1 --threads 8 --timeout 0
