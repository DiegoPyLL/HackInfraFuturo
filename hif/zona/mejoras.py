"""Las sugerencias de mejora que deja la gente con `/mejoras` en el chat: le llegan al equipo, no a AnIA.

    POST /api/mejoras {texto, lugar?, pregunta?, motivo?, consulta?}   → guarda una sugerencia
    GET  /api/mejoras                               → las sugerencias guardadas, la más nueva primero (no en el sitio público)
    uv run python scripts/ver_mejoras.py            → lo mismo, en la terminal
    uv run python scripts/ver_mejoras.py --pendientes docs/PENDIENTES.md   → las preguntas sin respuesta, en Markdown

Dos motivos:
- `sugerencia`: lo que alguien escribe con `/mejoras` en el chat.
- `sin_respuesta`: el botón «Pedir que aprendamos a responderlo» del reporte, que aparece cuando no hay una respuesta
  escrita para la pregunta o cuando la persona dice que no le sirvió. Guarda la pregunta, el lugar y el id de la
  consulta en la bitácora (hif/consultas.py), que tiene la traza completa: qué entendió el motor, qué fuentes respondieron
  y qué devolvió. Con eso, quien la trabaje ve exactamente qué faltó.

Se guardan en `data/mejoras.jsonl` (fuera de git; `MEJORAS_ARCHIVO` lo cambia), una por línea, con la fecha y lo que
la persona estaba mirando (el lugar y la pregunta), para que quien la implemente entienda de qué habla.

Privacidad: al guardar se quitan RUT, correos, teléfonos y los nombres que vienen tras «don», «señora», etc.
(hif/privacidad.py). No se guarda la IP ni nada que identifique a quien escribe.

En el sitio público también se aceptan, con su propio tope por IP, porque no se muestran a nadie: solo las lee el
equipo. Ojo: en Render el disco se borra con cada despliegue, así que allá hay que bajarlas antes (o pasarlas a una
base de datos, que es la siguiente iteración del almacén).
"""
from __future__ import annotations

import json
import os
import re
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hif import config
from hif.privacidad import ocultar_datos, ocultar_nombres

MAX_TEXTO = 1000
MOTIVOS = ("sugerencia", "sin_respuesta")
MAX_CONTEXTO = 200
_candado = threading.Lock()


class MejoraInvalida(ValueError):
    pass


def ruta() -> Path:
    return Path(os.environ.get("MEJORAS_ARCHIVO") or config.ROOT / "data" / "mejoras.jsonl")


def _limpio(texto: Any, largo: int) -> str:
    return ocultar_nombres(ocultar_datos(" ".join(str(texto or "").split())))[:largo].strip()


def guardar(texto: str, *, lugar: str = "", pregunta: str = "", pantalla: str = "", motivo: str = "sugerencia",
            consulta: str = "") -> dict[str, Any]:
    """Guarda una sugerencia. Devuelve lo que quedó guardado (ya sin datos personales). `consulta` es el id de la
    consulta en la bitácora (como «20261209-000338.930-14d562»): solo letras, números, puntos y guiones."""
    t = _limpio(texto, MAX_TEXTO)
    if len(t) < 3:
        raise MejoraInvalida("Escribe tu idea después de /mejoras, por ejemplo: «/mejoras que se pueda descargar el mapa».")
    fila = {"id": uuid.uuid4().hex[:8], "fecha": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "texto": t,
            "lugar": _limpio(lugar, MAX_CONTEXTO), "pregunta": _limpio(pregunta, MAX_CONTEXTO),
            "pantalla": _limpio(pantalla, 40), "motivo": motivo if motivo in MOTIVOS else "sugerencia",
            "consulta": re.sub(r"[^0-9A-Za-z_.-]", "", str(consulta or ""))[:40], "estado": "nueva"}
    archivo = ruta()
    archivo.parent.mkdir(parents=True, exist_ok=True)
    with _candado, archivo.open("a", encoding="utf-8") as f:
        f.write(json.dumps(fila, ensure_ascii=False) + "\n")
    from hif.services import supabase
    supabase.enviar("mejoras", fila)  # copia en la nube, si está configurada (hif/services/supabase.py)
    return fila


def listar(limite: int = 200) -> list[dict[str, Any]]:
    """Las sugerencias guardadas, la más nueva primero. Una línea dañada se salta."""
    archivo = ruta()
    if not archivo.is_file():
        return []
    filas = []
    for linea in archivo.read_text(encoding="utf-8").splitlines():
        try:
            filas.append(json.loads(linea))
        except ValueError:
            continue
    return list(reversed(filas))[:max(1, limite)]
