FROM python:3.11-slim

# Dépendances système : compilation de paquets pip, git (carte/serveur de /admin),
# ffmpeg (audio du lore).
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc python3-dev musl-dev git ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Seul requirements.txt entre dans l'image : le code est monté en volume par le compose.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Logs Python affichés en direct dans Container Manager.
ENV PYTHONUNBUFFERED=1
