# Backend image: the FastAPI application, migrations and administration scripts.
# Build context is the repository root (see docker-compose.yml).
FROM python:3.14-slim

# No .pyc files in the image, log lines appear at once.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dependencies first: this layer is rebuilt only when requirements.txt changes.
COPY backend/requirements.txt backend/requirements.txt
RUN pip install -r backend/requirements.txt

# The same layout as the repository, so paths in the code and scripts stay valid.
COPY backend/app backend/app
COPY backend/migrations backend/migrations
COPY backend/alembic.ini backend/alembic.ini
COPY scripts/manage_users.py scripts/manage_users.py
COPY scripts/refresh_tmdb.py scripts/refresh_tmdb.py

# Run as an unprivileged user; /data (database and uploaded files) is a volume it owns.
RUN useradd --system --uid 10001 --home-dir /app lifebase \
    && mkdir /data \
    && chown lifebase /data
USER lifebase

ENV DATABASE_URL=sqlite:////data/lifebase.db \
    STORAGE_DIR=/data/files

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4)"]

# One process: SQLite has a single writer. Caddy is the only client and sits on the
# private Compose network, so its X-Forwarded-* headers (real client address and
# scheme) are trusted.
CMD ["python", "-m", "uvicorn", "app.main:app", "--app-dir", "backend", \
     "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips", "*"]
