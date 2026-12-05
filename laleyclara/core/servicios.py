"""Puente con la plantilla de Hack Infra Futuro (paquete `hif/`, en la raíz del repo).

`hif` es el único lugar que lee llaves (archivo `.env` de la raíz, creado con `scripts/set_keys.py`) y tiene los
clientes de los sponsors. La Ley Clara no habla directo con ninguna API de sponsor: pasa siempre por aquí.
"""
import sys
from pathlib import Path

_RAIZ = Path(__file__).resolve().parents[2]
if (_RAIZ / "hif").is_dir() and str(_RAIZ) not in sys.path:  # funciona aunque no se haya hecho `pip install -e .`
    sys.path.insert(0, str(_RAIZ))

from hif import config  # noqa: E402  (al importarlo carga el .env de la raíz)
from hif.http import ServiceError  # noqa: E402,F401
from hif.services import croma, elevenlabs, firecrawl  # noqa: E402,F401


def disponible(servicio):
    """True si el servicio tiene sus llaves obligatorias. No toca la red."""
    return not config.missing(servicio)
