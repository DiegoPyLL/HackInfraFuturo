"""Qué fuentes aplican a cada lugar, leídas del registro de fuentes (`fuentes.csv`) y del registro de planes
reguladores conocidos (`planes.csv`). Sumar un territorio o una fuente es agregar una fila: no hay que programar.

`fuentes.csv`: id, tipo (prc, intercomunal, riesgo…), capa de la ficha, servicio, url, cobertura (`CL`, código ISO de
región como `CL-RM`, o `comuna:<slug>`), lentes, responsable, certeza base y nota.
`planes.csv`: el último plan comunal conocido de una comuna (vigente o en elaboración), con su documento y fecha.
Si GeoIDE muestra un decreto más viejo que el vigente, el dato baja a ≈ y se dice.
"""

from __future__ import annotations

import csv
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

CARPETA = Path(__file__).resolve().parent
GEOIDE = "https://geoide.minvu.cl/server/rest/services/IPT"
VISOR = "https://geoide.minvu.cl"

# Capas nacionales de GeoIDE (todas las regiones).
RIESGO = ("IPT_AREA_RIESGO", (0, 2))  # 0: riesgo en planes comunales · 2: riesgo en planes intercomunales
PATRIMONIO = ("Patrimonio", (0, 1))  # 0: inmuebles de conservación histórica · 1: zonas de conservación histórica


@dataclass(frozen=True)
class Fuente:
    id: str
    tipo: str
    capa: str
    servicio: str
    url: str
    cobertura: str
    lentes: tuple[str, ...]
    responsable: str
    certeza: str
    nota: str


@dataclass(frozen=True)
class Plan:
    comuna: str
    estado: str  # vigente o en_elaboracion
    instrumento: str
    documento: str
    fecha: str  # ISO
    url: str
    responsable: str


def clave(texto: str) -> str:
    """«Estación Central» ▶ «estacion-central» (el slug de data/lentes/)."""
    t = "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))
    return "-".join(t.replace("'", "").split())


@lru_cache(maxsize=1)
def fuentes() -> tuple[Fuente, ...]:
    with (CARPETA / "fuentes.csv").open(encoding="utf-8") as f:
        return tuple(Fuente(r["id"], r["tipo"], r["capa"], r["servicio"], r["url"], r["cobertura"],
                            tuple(x for x in r["lentes"].split("|") if x), r["responsable"], r["certeza"], r["nota"])
                     for r in csv.DictReader(f))


@lru_cache(maxsize=1)
def planes() -> dict[str, Plan]:
    with (CARPETA / "planes.csv").open(encoding="utf-8") as f:
        return {clave(r["comuna"]): Plan(**r) for r in csv.DictReader(f)}


def aplican(region: str = "", comuna: str = "", tipo: str = "") -> list[Fuente]:
    """Fuentes que cubren el lugar: nacionales, de su región y de su comuna."""
    coberturas = {"CL", region, f"comuna:{clave(comuna)}"} - {"", "comuna:"}
    return [f for f in fuentes() if f.cobertura in coberturas and (not tipo or f.tipo == tipo)]


def prc(region: str) -> list[str]:
    return [f.servicio for f in aplican(region, tipo="prc")]


def intercomunal(region: str) -> list[str]:
    return [f.servicio for f in aplican(region, tipo="intercomunal")]


def nombre_plan(servicio: str) -> str:
    fila = next((f for f in fuentes() if f.servicio == servicio and f.tipo == "intercomunal"), None)
    if fila and fila.nota:
        return fila.nota
    return servicio.replace("PRI_", "Plan Regulador Intercomunal ").replace("_", " ")


def plan_conocido(comuna: str) -> Plan | None:
    return planes().get(clave(comuna))


def resumen(region: str, comuna: str) -> list[dict[str, str]]:
    """El registro aplicado a un lugar, para mostrar qué se revisa (y que otro agente lo use por MCP)."""
    return [{"id": f.id, "tipo": f.tipo, "capa": f.capa, "servicio": f.servicio, "url": f.url, "cobertura": f.cobertura,
             "responsable": f.responsable, "certeza": f.certeza, "nota": f.nota} for f in aplican(region, comuna)]
