#!/usr/bin/env bash
# Publica chile-law (servidor MCP) en internet: lo levanta en HTTP y abre el túnel de ngrok con el dominio fijo.
#
#   scripts/publicar_mcp.sh                       # usa NGROK_DOMINIO del .env
#   scripts/publicar_mcp.sh tu-nombre.ngrok-free.app 8000
#
# Requisitos (una vez, ver docs/PUBLICAR_MCP.md): ngrok instalado y `ngrok config add-authtoken <token>`.
set -euo pipefail
cd "$(dirname "$0")/.."
DOMINIO="${1:-${NGROK_DOMINIO:-$(grep -E '^\s*NGROK_DOMINIO=' .env 2>/dev/null | head -1 | cut -d= -f2- | tr -d '[:space:]')}}"
PUERTO="${2:-8000}"
[ -n "$DOMINIO" ] || { echo "Falta el dominio: NGROK_DOMINIO=tu-nombre.ngrok-free.app en .env o como argumento."; exit 1; }
command -v ngrok >/dev/null || { echo "No encuentro ngrok: https://ngrok.com/download"; exit 1; }
ngrok config check >/dev/null 2>&1 || { echo "ngrok no tiene authtoken: ngrok config add-authtoken <tu token>"; exit 1; }

mkdir -p out
uv run python -m hif.servidor_mcp --http --port "$PUERTO" 2> out/servidor_mcp.log &
SERVIDOR=$!
trap 'kill $SERVIDOR 2>/dev/null; echo "Servidor y túnel cerrados."' EXIT
for _ in $(seq 1 40); do (echo > /dev/tcp/127.0.0.1/"$PUERTO") 2>/dev/null && break; sleep 0.5; done

echo
echo "  URL para claude.ai:  https://$DOMINIO/mcp"
echo "  Probar desde otra terminal:  uv run python scripts/probar_mcp_publico.py https://$DOMINIO/mcp"
echo
ngrok http "--url=https://$DOMINIO" "$PUERTO"
