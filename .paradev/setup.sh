#!/usr/bin/env bash
# Prepara un workspace nuevo de Paradev: .env y dependencias.
# Rápido, se puede correr de nuevo, y no falla si falta el .env o uv.
set -u
export PATH="$HOME/.local/bin:$PATH"
raiz="${PARADEV_ROOT_PATH:-${SUPERSET_ROOT_PATH:-}}"

# 1. .env: del checkout principal si existe; si no, la plantilla. Nunca pisa uno existente.
if [ -f .env ]; then
  echo "setup: .env ya existe, no se toca"
elif [ -n "$raiz" ] && [ -f "$raiz/.env" ]; then
  cp "$raiz/.env" .env && echo "setup: .env copiado desde $raiz"
elif [ -f .env.example ]; then
  cp .env.example .env && echo "setup: sin .env en la raíz; copiado .env.example (modo demo, sin llaves)"
else
  echo "setup: AVISO no hay .env ni .env.example"
fi

# 2. Dependencias Python con uv (usa uv.lock).
if command -v uv >/dev/null 2>&1; then
  uv sync || echo "setup: AVISO uv sync falló; corre 'uv sync' a mano"
else
  echo "setup: AVISO uv no está instalado (~/.local/bin/uv); salto 'uv sync'"
fi
exit 0
