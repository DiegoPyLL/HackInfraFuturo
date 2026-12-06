#!/usr/bin/env bash
# Dashboard «¿Qué pasa en tu zona?» (pnpm dev): la API en el primer puerto libre desde 8765 (o $ZONA_API_PORT)
# y Vite desde 5173 (si está ocupado, Vite toma el siguiente), para que dos workspaces no choquen.
set -eu
export PATH="$HOME/.local/bin:$PATH"
export PYTHONUNBUFFERED=1
ZONA_API_PORT="$(python3 - "${ZONA_API_PORT:-8765}" <<'PY'
import socket, sys
p = int(sys.argv[1])
while True:
    with socket.socket() as s:
        try:
            s.bind(("127.0.0.1", p)); break
        except OSError:
            p += 1
print(p)
PY
)"
export ZONA_API_PORT
cd dashboard
npx --yes pnpm install --frozen-lockfile
exec npx --yes pnpm dev
