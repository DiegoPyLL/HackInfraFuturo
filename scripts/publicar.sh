#!/usr/bin/env bash
# Probar en local y pasar a producción, en ese orden (docs/DESPLIEGUE.md).
#
# Regla: ningún cambio se prueba en producción. Primero se levanta en local, se valida, y recién entonces se publica.
#
#   bash scripts/publicar.sh prueba   # levanta la API de prueba con el código de esta carpeta: http://127.0.0.1:8798
#   bash scripts/publicar.sh globo-local   # el globo de prueba en http://127.0.0.1:8788, contra la API de prueba
#   bash scripts/publicar.sh api      # pasa la API a producción SIN CORTE: la nueva parte al lado, se comprueba y
#                                     # recién ahí reemplaza a la anterior. Si no responde, producción no se toca.
#   bash scripts/publicar.sh globo    # publica el globo en Cloudflare (pide CLOUDFLARE_API_TOKEN y CLOUDFLARE_ACCOUNT_ID)
#   bash scripts/publicar.sh estado   # qué está corriendo y si responde
#
# Corre en el computador que hace de servidor (Docker). Las llaves salen del .env de esta carpeta: no van en el repo.
set -euo pipefail

RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
cd "$RAIZ"
export MSYS_NO_PATHCONV=1  # Git Bash en Windows: que no convierta /datos/... en C:/Program Files/Git/datos/...
[ -d "/c/Program Files/Docker/Docker/resources/bin" ] && export PATH="/c/Program Files/Docker/Docker/resources/bin:$PATH"

RED=barrioscopio
PRODUCCION=barrioscopio-api      # el nombre con que el túnel de Cloudflare busca la API
PRUEBA=barrioscopio-prueba
IMAGEN=barrioscopio-api
PUERTO_PRUEBA=8798
PYTHON="$RAIZ/.venv/Scripts/python.exe"; [ -x "$PYTHON" ] || PYTHON="$RAIZ/.venv/bin/python"

# Las variables de la API: llaves del .env y los interruptores del sitio público.
entorno() {
  local archivo; archivo="$(mktemp)"
  "$PYTHON" - > "$archivo" <<'PY'
from hif import config
for k in ("CESIUM_ION_TOKEN", "FIRECRAWL_API_KEY", "FIRECRAWL_API_KEY_RESPALDO", "SUPABASE_URL", "SUPABASE_SECRET_KEY",
          "ELEVENLABS_API_KEY", "ELEVENLABS_AGENT_ID", "ELEVENLABS_VOICE_ID", "GOOGLE_API_KEY", "MISTRAL_API_KEY"):
    v = config.value(k)
    if v:
        print(f"{k}={v}")
PY
  cat >> "$archivo" <<'EOF'
PORT=10000
ZONA_TOPE_IP=60
ZONA_PUBLICO_IA=1
ZONA_IA_LLAMADAS_DIA=300
ZONA_PUBLICO_NOTICIAS=1
ZONA_NOTICIAS_TOPE_DIA=200
ZONA_PUBLICO_VOZ=1
ZONA_VOZ_SESIONES_DIA=40
ZONA_VOZ_CARACTERES_DIA=3000
EOF
  echo "$archivo"
}

ruta_docker() { if command -v cygpath >/dev/null; then cygpath -w "$1"; else echo "$1"; fi; }

construir() {
  local version; version="$(git rev-parse --short HEAD)$(git diff --quiet HEAD -- hif prompts data Dockerfile pyproject.toml uv.lock || echo -sin-commit)"
  if [ ! -f data/nacional/escuelas.csv ] || [ ! -f data/nacional/delitos_comunas.csv ]; then
    echo "Falta data/nacional (colegios, salud, Carabineros, Censo, CEAD): la ficha saldría sin esos datos." >&2
    echo "Genérala antes: uv run python scripts/precargar_nacional.py todo" >&2
    exit 1
  fi
  echo "Construyendo la imagen ($version)…" >&2
  docker build -q -t "$IMAGEN:$version" -t "$IMAGEN:candidata" --label "barrioscopio.version=$version" . >/dev/null
  echo "$version"
}

# Espera a que un contenedor responda /api/salud en modo público. $1: contenedor.
sano() {
  local i
  for i in $(seq 1 60); do
    if docker exec "$1" python -c "import urllib.request,sys; d=urllib.request.urlopen('http://127.0.0.1:10000/api/salud',timeout=5).read(); sys.exit(0 if b'\"publico\":true' in d else 1)" 2>/dev/null; then
      return 0
    fi
    sleep 2
  done
  return 1
}

case "${1:-}" in
  prueba)
    version="$(construir)"
    archivo="$(entorno)"; mkdir -p data/prueba-vivo
    docker rm -f "$PRUEBA" >/dev/null 2>&1 || true
    docker run -d --name "$PRUEBA" --memory=1500m --env-file "$(ruta_docker "$archivo")" \
      -v "$(ruta_docker "$RAIZ/data/prueba-vivo"):/datos" -e MEJORAS_ARCHIVO=/datos/mejoras.jsonl \
      -e CONSULTAS_DB=/datos/consultas.sqlite -e ALMACEN_DB=/datos/almacen.sqlite \
      -e SUPABASE_URL= -e SUPABASE_SECRET_KEY= \
      -p "127.0.0.1:$PUERTO_PRUEBA:10000" "$IMAGEN:candidata" >/dev/null
    rm -f "$archivo"
    if sano "$PRUEBA"; then echo "API de prueba ($version): http://127.0.0.1:$PUERTO_PRUEBA/api/docs (no copia a Supabase)"
    else echo "La API de prueba no respondió:"; docker logs --tail 30 "$PRUEBA"; exit 1; fi
    ;;

  globo-local)
    cd dashboard
    npx pnpm build
    echo "Globo de prueba: http://127.0.0.1:8788 (Ctrl+C para cerrarlo)"
    npx --yes wrangler@4 dev --port 8788 --var "API_ORIGEN:http://127.0.0.1:$PUERTO_PRUEBA"
    ;;

  api)
    docker network inspect "$RED" >/dev/null 2>&1 || docker network create "$RED" >/dev/null
    version="$(construir)"
    archivo="$(entorno)"; mkdir -p data/demo-vivo
    nueva="$PRODUCCION-$version-$(date +%H%M%S)"
    # 1. La nueva parte al lado, sin el nombre que usa el túnel: todavía no recibe visitas.
    docker run -d --name "$nueva" --network "$RED" --restart unless-stopped --memory=1500m \
      --env-file "$(ruta_docker "$archivo")" -v "$(ruta_docker "$RAIZ/data/demo-vivo"):/datos" \
      -e MEJORAS_ARCHIVO=/datos/mejoras.jsonl -e CONSULTAS_DB=/datos/consultas.sqlite -e ALMACEN_DB=/datos/almacen.sqlite \
      --label barrioscopio.produccion=1 "$IMAGEN:candidata" >/dev/null
    rm -f "$archivo"
    # 2. Se comprueba. Si no responde, se descarta y producción queda como estaba.
    if ! sano "$nueva"; then
      echo "La versión nueva no respondió: producción NO se tocó."; docker logs --tail 30 "$nueva"; docker rm -f "$nueva" >/dev/null; exit 1
    fi
    # 3. Recién ahora toma el nombre del túnel (un alias en la red) y la anterior se retira.
    docker network disconnect "$RED" "$nueva"
    docker network connect --alias "$PRODUCCION" "$RED" "$nueva"
    for vieja in $(docker ps -aq --filter "label=barrioscopio.produccion=1" --filter "network=$RED"; docker ps -aq --filter "name=^${PRODUCCION}$"); do
      [ "$(docker inspect -f '{{.Name}}' "$vieja")" = "/$nueva" ] || docker rm -f "$vieja" >/dev/null 2>&1 || true
    done
    echo "API en producción: $version (contenedor $nueva)"
    ;;

  globo)
    : "${CLOUDFLARE_API_TOKEN:?Falta CLOUDFLARE_API_TOKEN}" "${CLOUDFLARE_ACCOUNT_ID:?Falta CLOUDFLARE_ACCOUNT_ID}"
    cd dashboard
    npx pnpm build
    npx --yes wrangler@4 deploy
    ;;

  estado)
    docker ps --format '{{.Names}} · {{.Status}} · {{.Label "barrioscopio.version"}}' | grep -E "barrioscopio" || echo "(ningún contenedor de Barrioscopio)"
    for u in "http://127.0.0.1:$PUERTO_PRUEBA/api/salud" https://api-barrioscopio.volutus.cl/api/salud https://barrioscopio.volutus.cl/; do
      printf '%s  %s\n' "$(curl -s -m 15 -o /dev/null -w '%{http_code}' "$u" || true)" "$u"
    done
    ;;

  *)
    sed -n '2,13p' "$0"; exit 1 ;;
esac
