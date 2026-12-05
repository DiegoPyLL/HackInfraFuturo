"""Puente con la plantilla de Hack Infra Futuro (paquete `hif/`, en la raíz del repo).

La Ley Clara usa los sponsors SOLO por MCP (`hif/mcp.py`): Firecrawl y ElevenLabs corren como servidores MCP locales
(npx y uvx) y Croma con su servidor MCP alojado. Las llaves salen del `.env` de la raíz (`scripts/set_keys.py`).
"""
import sys
from pathlib import Path

_RAIZ = Path(__file__).resolve().parents[2]
if (_RAIZ / "hif").is_dir() and str(_RAIZ) not in sys.path:  # funciona aunque no se haya hecho `pip install -e .`
    sys.path.insert(0, str(_RAIZ))

from hif import config  # noqa: E402,F401  (al importarlo carga el .env de la raíz)
from hif import mcp  # noqa: E402
from hif.http import ServiceError  # noqa: E402,F401


def disponible(servicio):
    """True si el servidor MCP del sponsor tiene llave y comando. No toca la red."""
    return mcp.disponible(servicio)
