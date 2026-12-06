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
from functools import lru_cache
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


# ---------- área de las capas: la comuna sola o toda su ciudad ----------
# Las precargas se recortan por comuna, pero una ciudad no termina en el límite comunal: en el Gran Santiago las capas
# del globo juntan las 34 comunas precargadas (las 32 de GRAN_SANTIAGO más Santiago y Estación Central), así la
# cobertura, las plazas o las comisarías se ven en toda la ciudad y no solo en la comuna consultada. Las celdas del
# tablero siguen siendo de la comuna. Las capas tampoco se cortan por radio: el radio es para contar y comparar.

GRUPO_GRAN_SANTIAGO = "gran-santiago"


def _gran_santiago() -> tuple[str, ...]:
    from hif.lentes.capitales import GRAN_SANTIAGO
    return ("santiago", "estacion-central", *GRAN_SANTIAGO)


def grupo(z: Zona) -> str:
    """El grupo de comunas del lugar («gran-santiago»), o "" si la comuna va sola."""
    return GRUPO_GRAN_SANTIAGO if z.slug and z.slug in _gran_santiago() else ""


def slugs(z: Zona) -> list[str]:
    """Las precargas que dibujan las capas del lugar: la comuna primero y luego el resto de su ciudad."""
    if not z.slug:
        return []
    if not grupo(z):
        return [z.slug]
    from hif.zona import lentes
    return [z.slug, *(s for s in _gran_santiago() if s != z.slug and (lentes.DATOS / s).is_dir())]


def leer_grupo(z: Zona, archivo: str) -> Any:
    """El archivo ya unido para todo el grupo (`data/grupos/<grupo>/`, scripts/precargar_grupos.py), o None."""
    g = grupo(z)
    if not g:
        return None
    from hif.zona import lentes
    ruta = lentes.DATOS.parent / "grupos" / g / archivo
    return _leer_ruta(str(ruta)) if ruta.is_file() else None


@lru_cache(maxsize=16)
def _leer_ruta(ruta: str) -> Any:
    import json
    from pathlib import Path
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


def features_grupo(z: Zona, archivo: str, *, clave=None) -> list[tuple[str, dict[str, Any], dict[str, Any]]]:
    """(slug, archivo leído, feature) de todas las precargas del lugar, sin repetir: las comunas vecinas traen a
    veces los mismos puntos (las comisarías o los hospitales de alrededor). `clave(feature)` dice cuándo dos son el
    mismo; por omisión, el `id` del feature o de sus propiedades, o su geometría."""
    import json
    from hif.zona import herramientas
    vistos: set[str] = set()
    salida = []
    for s in slugs(z):
        datos = herramientas._leer(s, archivo)
        if not isinstance(datos, dict):
            continue
        for f in datos.get("features") or []:
            p = f.get("properties") or {}
            k = clave(f) if clave else (f.get("id") or p.get("id") or p.get("osm_id")
                                        or json.dumps(f.get("geometry"), sort_keys=True)[:200])
            k = str(k)
            if k in vistos:
                continue
            vistos.add(k)
            salida.append((s, datos, f))
    return salida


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
