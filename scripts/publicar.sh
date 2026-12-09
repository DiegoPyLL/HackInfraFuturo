#!/usr/bin/env bash
# Probar en local y pasar a producción, en ese orden (docs/DESPLIEGUE.md).
#
# Regla: ningún cambio se prueba en producción. Primero se levanta en local, se valida, y recién entonces se publica.
#
# La API son dos contenedores: Rust delante (api-rust/), que responde las rutas ya migradas y le pasa el resto a
# Python, detrás. El túnel de Cloudflare llega a Rust.
#
#   bash scripts/publicar.sh prueba   # levanta la API de prueba con el código de esta carpeta: http://127.0.0.1:8797
#                                     # (Rust delante; Python solo, para comparar, en http://127.0.0.1:8798)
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
PRODUCCION=barrioscopio-api      # el nombre con que el túnel de Cloudflare busca la API: desde Rust, el de Rust
PYTHON=barrioscopio-python       # el nombre con que Rust busca a Python en la red
PRUEBA=barrioscopio-prueba
PRUEBA_RUST=barrioscopio-prueba-rust
RED_PRUEBA=barrioscopio-prueba
IMAGEN=barrioscopio-api
IMAGEN_RUST=barrioscopio-rust
PUERTO_PRUEBA=8798
PUERTO_PRUEBA_RUST=8797
PY="$RAIZ/.venv/Scripts/python.exe"; [ -x "$PY" ] || PY="$RAIZ/.venv/bin/python"

# Las variables de la API: llaves del .env y los interruptores del sitio público.
entorno() {
  local archivo; archivo="$(mktemp)"
  "$PY" - > "$archivo" <<'PY'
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

# La llave que comparten Rust y Python para anotar en la bitácora las solicitudes que atiende Rust
# (POST /interno/solicitud). Se crea una vez y queda en data/servidor/, fuera de git.
llave_interna() {
  local archivo="$RAIZ/data/servidor/interno.llave"
  if [ ! -s "$archivo" ]; then
    mkdir -p "$(dirname "$archivo")"
    "$PY" -c "import secrets; print(secrets.token_urlsafe(32))" > "$archivo"
  fi
  tr -d '\r\n' < "$archivo"
}

# Lo que necesita Rust del entorno de Python: las llaves de NAVEGADOR del mapa (/api/mapa/config) y el modo público
# con su tope por IP («Tu cuadra»). $1: el archivo
# de entorno de Python; escribe el de Rust y dice dónde quedó.
entorno_rust() {
  local archivo; archivo="$(mktemp)"
  grep -E '^(CESIUM_ION_TOKEN|GOOGLE_MAPS_BROWSER_KEY|ZONA_PUBLICO|ZONA_TOPE_IP)=' "$1" > "$archivo" || true
  echo "$archivo"
}

ruta_docker() { if command -v cygpath >/dev/null; then cygpath -w "$1"; else echo "$1"; fi; }

construir() {
  local version; version="$(git rev-parse --short HEAD)$(git diff --quiet HEAD -- hif prompts data Dockerfile pyproject.toml uv.lock api-rust || echo -sin-commit)"
  if [ ! -f data/nacional/escuelas.csv ] || [ ! -f data/nacional/delitos_comunas.csv ]; then
    echo "Falta data/nacional (colegios, salud, Carabineros, Censo, CEAD): la ficha saldría sin esos datos." >&2
    echo "Genérala antes: uv run python scripts/precargar_nacional.py todo" >&2
    exit 1
  fi
  echo "Construyendo la imagen ($version)…" >&2
  docker build -q -t "$IMAGEN:$version" -t "$IMAGEN:candidata" --label "barrioscopio.version=$version" . >/dev/null
  echo "Construyendo la imagen de Rust ($version)…" >&2
  docker build -q -f api-rust/Dockerfile -t "$IMAGEN_RUST:$version" -t "$IMAGEN_RUST:candidata" \
    --label "barrioscopio.version=$version" . >/dev/null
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

# Espera a que Rust responda y a que llegue a Python: /api/salud pasa por Rust hasta Python. $1: contenedor de Rust.
sano_rust() {
  local i
  for i in $(seq 1 30); do
    docker exec "$1" barrioscopio --sano /api/salud 2>/dev/null && return 0
    sleep 2
  done
  return 1
}

case "${1:-}" in
  prueba)
    version="$(construir)"
    archivo="$(entorno)"; mkdir -p data/prueba-vivo
    archivo_rust="$(entorno_rust "$archivo")"
    llave="$(llave_interna)"
    docker network inspect "$RED_PRUEBA" >/dev/null 2>&1 || docker network create "$RED_PRUEBA" >/dev/null
    docker rm -f "$PRUEBA" "$PRUEBA_RUST" >/dev/null 2>&1 || true
    docker run -d --name "$PRUEBA" --network "$RED_PRUEBA" --memory=1500m --env-file "$(ruta_docker "$archivo")" \
      -v "$(ruta_docker "$RAIZ/data/prueba-vivo"):/datos" -e MEJORAS_ARCHIVO=/datos/mejoras.jsonl \
      -e CONSULTAS_DB=/datos/consultas.sqlite -e ALMACEN_DB=/datos/almacen.sqlite \
      -e SUPABASE_URL= -e SUPABASE_SECRET_KEY= -e INTERNO_LLAVE="$llave" -e GIT_SHA="$version" \
      -p "127.0.0.1:$PUERTO_PRUEBA:10000" "$IMAGEN:candidata" >/dev/null
    rm -f "$archivo"
    if ! sano "$PRUEBA"; then echo "La API de prueba (Python) no respondió:"; docker logs --tail 30 "$PRUEBA"; exit 1; fi
    docker run -d --name "$PRUEBA_RUST" --network "$RED_PRUEBA" --memory=256m --env-file "$(ruta_docker "$archivo_rust")" \
      -e PYTHON_ORIGEN="http://$PRUEBA:10000" -e INTERNO_LLAVE="$llave" -e GIT_SHA="$version" \
      -p "127.0.0.1:$PUERTO_PRUEBA_RUST:10000" "$IMAGEN_RUST:candidata" >/dev/null
    rm -f "$archivo_rust"
    if ! sano_rust "$PRUEBA_RUST"; then echo "La API de prueba (Rust) no respondió:"; docker logs --tail 30 "$PRUEBA_RUST"; exit 1; fi
    echo "API de prueba ($version): http://127.0.0.1:$PUERTO_PRUEBA_RUST/api/docs (Rust delante; no copia a Supabase)"
    echo "Python solo, para comparar: http://127.0.0.1:$PUERTO_PRUEBA/api/docs"
    ;;

  globo-local)
    cd dashboard
    npx pnpm build
    echo "Globo de prueba: http://127.0.0.1:8788 (Ctrl+C para cerrarlo)"
    npx --yes wrangler@4 dev --port 8788 --var "API_ORIGEN:http://127.0.0.1:$PUERTO_PRUEBA_RUST"
    ;;

  api)
    docker network inspect "$RED" >/dev/null 2>&1 || docker network create "$RED" >/dev/null
    version="$(construir)"
    archivo="$(entorno)"; mkdir -p data/demo-vivo
    archivo_rust="$(entorno_rust "$archivo")"
    llave="$(llave_interna)"
    hora="$(date +%H%M%S)"
    py_nueva="$PYTHON-$version-$hora"
    rs_nueva="$PRODUCCION-rust-$version-$hora"
    # 1. Python nuevo al lado, sin nombre en la red: todavía no recibe visitas.
    docker run -d --name "$py_nueva" --network "$RED" --restart unless-stopped --memory=1500m \
      --env-file "$(ruta_docker "$archivo")" -v "$(ruta_docker "$RAIZ/data/demo-vivo"):/datos" \
      -e MEJORAS_ARCHIVO=/datos/mejoras.jsonl -e CONSULTAS_DB=/datos/consultas.sqlite -e ALMACEN_DB=/datos/almacen.sqlite \
      -e INTERNO_LLAVE="$llave" -e GIT_SHA="$version" --label barrioscopio.produccion=python "$IMAGEN:candidata" >/dev/null
    rm -f "$archivo"
    # 2. Se comprueba. Si no responde, se descarta y producción queda como estaba.
    if ! sano "$py_nueva"; then
      echo "Python nuevo no respondió: producción NO se tocó."; docker logs --tail 30 "$py_nueva"; docker rm -f "$py_nueva" >/dev/null; exit 1
    fi
    # 3. Python toma el nombre con que lo busca Rust, y Rust nuevo parte al lado, todavía sin el nombre del túnel.
    docker network disconnect "$RED" "$py_nueva"
    docker network connect --alias "$PYTHON" "$RED" "$py_nueva"
    docker run -d --name "$rs_nueva" --network "$RED" --restart unless-stopped --memory=256m \
      --env-file "$(ruta_docker "$archivo_rust")" \
      -e PYTHON_ORIGEN="http://$PYTHON:10000" -e INTERNO_LLAVE="$llave" -e GIT_SHA="$version" \
      --label barrioscopio.produccion=rust "$IMAGEN_RUST:candidata" >/dev/null
    rm -f "$archivo_rust"
    if ! sano_rust "$rs_nueva"; then
      echo "Rust nuevo no respondió o no llega a Python: producción NO se tocó."; docker logs --tail 30 "$rs_nueva"
      docker rm -f "$rs_nueva" "$py_nueva" >/dev/null; exit 1
    fi
    # 4. Recién ahora Rust toma el nombre del túnel y las versiones anteriores se retiran (las de Python solo, de
    #    antes de Rust, tienen la etiqueta barrioscopio.produccion=1).
    docker network disconnect "$RED" "$rs_nueva"
    docker network connect --alias "$PRODUCCION" "$RED" "$rs_nueva"
    for vieja in $(docker ps -aq --filter "label=barrioscopio.produccion" --filter "network=$RED"; docker ps -aq --filter "name=^${PRODUCCION}$"); do
      nombre="$(docker inspect -f '{{.Name}}' "$vieja")"
      [ "$nombre" = "/$py_nueva" ] || [ "$nombre" = "/$rs_nueva" ] || docker rm -f "$vieja" >/dev/null 2>&1 || true
    done
    echo "API en producción: $version (Rust $rs_nueva delante de Python $py_nueva)"
    ;;

  globo)
    : "${CLOUDFLARE_API_TOKEN:?Falta CLOUDFLARE_API_TOKEN}" "${CLOUDFLARE_ACCOUNT_ID:?Falta CLOUDFLARE_ACCOUNT_ID}"
    cd dashboard
    npx pnpm build
    npx --yes wrangler@4 deploy
    ;;

  estado)
    docker ps --format '{{.Names}} · {{.Status}} · {{.Label "barrioscopio.version"}}' | grep -E "barrioscopio" || echo "(ningún contenedor de Barrioscopio)"
    for u in "http://127.0.0.1:$PUERTO_PRUEBA_RUST/rust/salud" "http://127.0.0.1:$PUERTO_PRUEBA/api/salud" \
             https://api-barrioscopio.volutus.cl/rust/salud https://api-barrioscopio.volutus.cl/api/salud https://barrioscopio.volutus.cl/; do
      printf '%s  %s\n' "$(curl -s -m 15 -o /dev/null -w '%{http_code}' "$u" || true)" "$u"
    done
    ;;

  *)
    sed -n '2,16p' "$0"; exit 1 ;;
esac
