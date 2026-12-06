#!/usr/bin/env bash
# Chatbot en modo demo en el primer puerto libre desde 8080 (o $PUERTO),
# para que dos workspaces no choquen.
set -eu
export PATH="$HOME/.local/bin:$PATH"
export PYTHONUNBUFFERED=1
puerto="$(python3 - "${PUERTO:-8080}" <<'PY'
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
exec uv run python -m chatbot.servidor --demo --puerto "$puerto"
