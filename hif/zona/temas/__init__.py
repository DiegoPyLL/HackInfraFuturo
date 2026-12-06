"""Temas del globo y del tablero (épica #104): un archivo por indicador, sin tocar herramientas.py.

Cada tema es un módulo de este paquete (`hif/zona/temas/<tema>.py`) y define una o las dos funciones:

    def capas(z: Zona) -> list[dict]    # capas del globo, armadas con herramientas._capa(...)
    def celdas(z: Zona) -> list[dict]   # celdas del tablero, armadas con herramientas._celda(...)

El paquete los descubre solo (los que empiezan con «_» no cuentan) y los llama en orden alfabético desde
`herramientas.buscar_proyectos()` (capas) y `herramientas.indicadores()` (celdas). Las capas llegan al front en
`proyectos.capas`: el globo las dibuja y el control de capas las muestra en «En la zona».

Reglas de cada tema:
- Lee lo precargado en `data/lentes/<slug>/` (la demo funciona sin red). Sin precarga: `[]` o la celda «Sin dato»
  con su `_solicitud(...)`, nunca un número inventado.
- Para colorear, `_capa(..., color="#rrggbb")` pinta toda la capa y la propiedad `color` de un feature pinta ese feature.
- Si un tema falla, se registra el error y la investigación sigue sin él: pruébalo en `tests/` llamándolo directo.
"""
from __future__ import annotations

import importlib
import logging
import pkgutil
from dataclasses import dataclass
from types import ModuleType
from typing import Any

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Zona:
    """Lo que un tema necesita saber del lugar consultado."""
    slug: str            # precarga en data/lentes/ («mejillones»); "" si la comuna no está precargada
    comuna: str
    lente: str           # ciudad · industria · mar
    fecha: str = ""      # fecha de la precarga
    lat: float | None = None
    lon: float | None = None
    radio_m: int = 0     # 0 = toda la comuna


def modulos() -> list[ModuleType]:
    """Los temas de este paquete, en orden alfabético."""
    return [importlib.import_module(f"{__name__}.{m.name}")
            for m in sorted(pkgutil.iter_modules(__path__), key=lambda m: m.name) if not m.name.startswith("_")]


def _juntar(funcion: str, z: Zona) -> list[dict[str, Any]]:
    salida: list[dict[str, Any]] = []
    for modulo in modulos():
        f = getattr(modulo, funcion, None)
        if f is None:
            continue
        try:
            salida += f(z) or []
        except Exception:  # noqa: BLE001  (un tema roto no bota la investigación)
            log.exception("El tema %s falló en %s(%s)", modulo.__name__, funcion, z.slug or z.comuna)
    return salida


def capas(z: Zona) -> list[dict[str, Any]]:
    return _juntar("capas", z)


def celdas(z: Zona) -> list[dict[str, Any]]:
    return _juntar("celdas", z)
