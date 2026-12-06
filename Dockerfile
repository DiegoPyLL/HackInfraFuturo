# API de «Lo que viene» (hif/zona/api.py) para un servidor: Render, Railway, Fly.io o cualquier VM con Docker.
# El frontend (dashboard/) va aparte, en Vercel. Guía completa: docs/DESPLIEGUE.md.
#
#   docker build -t lo-que-viene-api .
#   docker run -p 8765:8765 lo-que-viene-api        # http://localhost:8765/api/salud
FROM python:3.12-slim

# tzdata: la hora de Chile (hif/zona/afectacion.py usa ZoneInfo("America/Santiago"))
RUN apt-get update && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1

# Primero solo las dependencias, para que Docker las reutilice mientras no cambie uv.lock
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY hif ./hif
COPY prompts ./prompts
# data/lentes, data/comunas y data/grupos vienen del repo; data/nacional, si existe al construir (.dockerignore saca data/cache)
COPY data ./data
RUN uv sync --frozen --no-dev

# Modo público por defecto: solo lo precargado, sin servicios pagados y con tope por IP (hif/zona/publico.py).
ENV ZONA_PUBLICO=1 ZONA_API_HOST=0.0.0.0 PORT=8765
EXPOSE 8765
CMD ["/app/.venv/bin/python", "-m", "hif.zona.api"]
