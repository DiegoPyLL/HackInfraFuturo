"""Registro de las fuentes que el agente leyó en una consulta (#7).

El modelo solo puede citar un `fuente_id` que esté aquí. Cada fuente guarda URL, fecha de descarga, hash del contenido,
si es de un dominio oficial y su texto por partes (artículos) ya normalizado para comparar citas.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from urllib.parse import urlparse

DOMINIOS_OFICIALES = (
    "bcn.cl", "leychile.cl", "diariooficial.interior.gob.cl", "camara.cl", "senado.cl", "pjud.cl", "gob.cl",
    "cmfchile.cl", "contraloria.cl", "sii.cl",
    # servicios del Estado de Chile que no usan gob.cl (el flujo del #9 los consulta a menudo)
    "sernac.cl", "suseso.cl", "spensiones.cl", "mineduc.cl", "supereduc.cl", "minsal.cl", "fonasa.cl", "ispch.cl",
    "registrocivil.cl", "servel.cl", "cplt.cl", "portaltransparencia.cl", "tribunalconstitucional.cl",
    "fiscaliadechile.cl", "dpp.cl", "inapi.cl", "junaeb.cl", "sence.cl", "chilecompra.cl", "mercadopublico.cl",
    "tesoreria.cl", "aduana.cl", "bcentral.cl", "tdlc.cl", "conaf.cl", "minvu.cl",
    # otros países: diarios oficiales y congresos
    "boe.es", "dof.gob.mx", "argentina.gob.ar", "infoleg.gob.ar", "gov.co", "gob.pe", "congress.gov", "europa.eu",
)

_EQUIVALENCIAS = str.maketrans({'"': None, "'": None, "“": None, "”": None, "«": None, "»": None, "‘": None,
                                "’": None, "–": "-", "—": "-", "º": "°", " ": " "})


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes ni comillas, guiones unificados y espacios colapsados. Igual que La Ley Clara."""
    texto = unicodedata.normalize("NFKD", str(texto).translate(_EQUIVALENCIAS).lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", texto).strip()


def oficial(url: str) -> bool:
    partes = urlparse(url or "")
    host = (partes.hostname or "").lower()
    return partes.scheme == "https" and any(host == d or host.endswith("." + d) for d in DOMINIOS_OFICIALES)


@dataclass
class Parte:
    articulo: str  # "Artículo 14", "Artículo 1 transitorio", "Encabezado"
    texto: str
    derogada: bool = False
    norm: str = ""

    def __post_init__(self):
        self.norm = normalizar(self.texto)


@dataclass
class Fuente:
    fuente_id: str  # "croma:141599", "web:https://…"
    titulo: str
    url: str
    partes: list[Parte] = field(default_factory=list)
    derogada: bool = False
    vigencia: str = ""  # fecha de la versión vigente, si la fuente la informa
    descargada: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))

    @property
    def oficial(self) -> bool:
        return oficial(self.url)

    @property
    def hash(self) -> str:
        return hashlib.sha256("\n".join(p.texto for p in self.partes).encode()).hexdigest()[:16]


class Registro:
    def __init__(self):
        self.fuentes: dict[str, Fuente] = {}

    def agregar(self, fuente: Fuente) -> Fuente:
        """Agrega o completa una fuente: leer otra página de la misma norma suma partes, no la reemplaza."""
        previa = self.fuentes.get(fuente.fuente_id)
        if previa is None:
            self.fuentes[fuente.fuente_id] = fuente
            return fuente
        vistas = {(p.articulo, p.norm) for p in previa.partes}
        previa.partes += [p for p in fuente.partes if (p.articulo, p.norm) not in vistas]
        previa.derogada = previa.derogada or fuente.derogada
        previa.vigencia = previa.vigencia or fuente.vigencia
        return previa

    def get(self, fuente_id: str) -> Fuente | None:
        return self.fuentes.get(fuente_id)

    def resumen(self) -> list[dict]:
        return [{"fuente_id": f.fuente_id, "titulo": f.titulo, "url": f.url, "oficial": f.oficial,
                 "derogada": f.derogada, "vigencia": f.vigencia, "descargada": f.descargada, "hash": f.hash}
                for f in self.fuentes.values()]
