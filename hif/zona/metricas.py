"""Métricas de todo lo que «Lo que viene» tiene listo (ruta `/api/metricas`, página `/metricas`).

Se calculan con lo versionado, sin red ni Firecrawl:

- **territorio**: por cada lente precargada (`data/lentes/<slug>/resumen.json`), proyectos SEIA, unidades y
  sancionatorios de la SMA, multas y población del Censo 2024;
- **dónde se puede actuar hoy**: proyectos en calificación (se puede opinar en el SEIA) y sancionatorios en curso
  (se puede denunciar si siguen incumpliendo), los mismos que alimentan «Toma acción»;
- **fuentes**: cada fuente oficial, en cuántas lentes está, cuántos registros se leyeron y cuándo;
- **Toma acción**: el catálogo de canales (`actuar.CANALES`) con su plazo legal y a quién reclamar si no responden;
- **vecinos**: cuántos reportes anónimos hay en el mapa, por lente y tipo (sin su texto ni su ubicación).

Los trámites de cada persona viven solo en su navegador: esta ruta no los conoce (la página los suma ahí mismo).
"""

from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path
from typing import Any

from hif import calle, config
from hif.lentes.capitales import CAPITALES, GRAN_SANTIAGO
from hif.zona import actuar

LENTES_DIR = config.ROOT / "data" / "lentes"
INDICE_COMUNAS = config.ROOT / "data" / "comunas" / "indice.json"
VIGENCIA_S = 60  # se recalcula como mucho una vez por minuto

GRUPOS = ("Gran Santiago", "Capitales regionales", "Casos de la demo")

_cache: dict[str, Any] = {"en": 0.0, "datos": None}


def _leer(ruta: Path, defecto: Any) -> Any:
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defecto


def _grupo(slug: str) -> str:
    if slug in GRAN_SANTIAGO or slug == "santiago":
        return "Gran Santiago"
    if slug in CAPITALES:
        return "Capitales regionales"
    return "Casos de la demo"


def _registros(valor: Any) -> int:
    """`registros` de una fuente: un número o un diccionario de tablas con su número."""
    if isinstance(valor, bool):
        return 0
    if isinstance(valor, (int, float)):
        return int(valor)
    if isinstance(valor, dict):
        return sum(_registros(v) for v in valor.values())
    return 0


def _en_curso(promesa: list[dict[str, Any]]) -> int:
    return sum(1 for u in promesa for s in u.get("sancionatorios") or []
               if str(s.get("estado", "")).lower().startswith("en curso"))


def _lente(carpeta: Path) -> tuple[dict[str, Any], list[dict[str, Any]]] | None:
    r = _leer(carpeta / "resumen.json", None)
    if not isinstance(r, dict):
        return None
    fuentes = _leer(carpeta / "fuentes.json", [])
    fuentes = fuentes if isinstance(fuentes, list) else []
    seia, sma, censo = r.get("seia") or {}, r.get("sma") or {}, r.get("censo") or {}
    estados = seia.get("por_estado") or {}
    en_calificacion = int(seia.get("en_calificacion") or 0)
    en_curso = _en_curso(r.get("promesa_vs_historial") or [])
    fila = {
        "slug": carpeta.name, "comuna": r.get("comuna") or carpeta.name, "grupo": _grupo(carpeta.name),
        "generado": r.get("generado", ""), "poblacion": int(censo.get("poblacion") or 0),
        "seia_proyectos": int(seia.get("proyectos") or 0), "seia_aprobados": int(estados.get("Aprobado") or 0),
        "seia_por_estado": {k: int(v) for k, v in estados.items()},
        "en_calificacion": en_calificacion,
        "sma_unidades": int(sma.get("unidades") or 0), "sancionatorios": int(sma.get("sancionatorios") or 0),
        "sancionatorios_en_curso": en_curso, "fiscalizaciones": int(sma.get("fiscalizaciones") or 0),
        "multa_uta": round(float(sma.get("multa_total_uta") or 0), 1),
        "acciones_abiertas": en_calificacion + en_curso,
        "fuentes": len(fuentes), "registros": sum(_registros(f.get("registros")) for f in fuentes),
    }
    return fila, fuentes


def _canales() -> list[dict[str, Any]]:
    salida = []
    for id_, c in actuar.CANALES.items():
        plazo, escalar = c.get("plazo") or {}, c.get("si_no_responden") or {}
        salida.append({
            "id": id_, "organismo": c["organismo"].replace("{comuna}", "tu comuna"), "modo": c.get("modo", ""),
            "plazo_dias": plazo.get("dias"), "plazo": plazo.get("texto", ""), "fundamento": plazo.get("fundamento", ""),
            "escalar": (escalar.get("organismo") or "").replace("{comuna}", "tu comuna"),
            "escalar_dias": escalar.get("dias"), "colectivo": bool(c.get("colectivo")),
            "en_linea": bool(c.get("web")), "verificado": c.get("verificado", ""),
        })
    return salida


def _vecinos() -> dict[str, Any]:
    reportes = calle.listar_reportes()
    return {"total": len(reportes), "ejemplos": sum(1 for r in reportes if r.get("ejemplo")),
            "por_lente": dict(Counter(str(r.get("lente") or "sin lente") for r in reportes).most_common()),
            "por_tema": dict(Counter(str(r.get("tema_etiqueta") or r.get("tema") or "otro")
                                     for r in reportes).most_common(8))}


def calcular() -> dict[str, Any]:
    filas: list[dict[str, Any]] = []
    por_fuente: dict[str, dict[str, Any]] = {}
    carpetas = sorted(p for p in LENTES_DIR.iterdir() if p.is_dir()) if LENTES_DIR.exists() else []
    for carpeta in carpetas:
        leido = _lente(carpeta)
        if not leido:
            continue
        fila, fuentes = leido
        filas.append(fila)
        for f in fuentes:
            if not isinstance(f, dict) or not f.get("id"):
                continue
            x = por_fuente.setdefault(f["id"], {"id": f["id"], "nombre": f.get("nombre") or f["id"], "lentes": 0,
                                                "registros": 0, "leido": ""})
            x["lentes"] += 1
            x["registros"] += _registros(f.get("registros"))
            x["leido"] = max(x["leido"], str(f.get("leido") or ""))
    indice = _leer(INDICE_COMUNAS, {})
    comunas = indice.get("comunas") if isinstance(indice, dict) else None
    canales = _canales()
    return {
        "generado": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "grupos": list(GRUPOS),
        "lentes": filas,
        "fuentes": sorted(por_fuente.values(), key=lambda f: (-f["lentes"], -f["registros"], f["id"])),
        "canales": canales,
        "vecinos": _vecinos(),
        "comunas_con_indice": len(comunas) if isinstance(comunas, (list, dict)) else 0,
        "indice_fuentes": len(indice.get("fuentes") or {}) if isinstance(indice, dict) else 0,
    }


def metricas(forzar: bool = False) -> dict[str, Any]:
    """Las métricas, recalculadas como mucho una vez por minuto (las lentes cambian solo al precargar)."""
    if forzar or _cache["datos"] is None or time.monotonic() - _cache["en"] > VIGENCIA_S:
        _cache["datos"], _cache["en"] = calcular(), time.monotonic()
    return _cache["datos"]
