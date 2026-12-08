"""Métricas de todo lo que «Lo que viene» tiene listo (ruta `/api/metricas`, página `/metricas`).

Se calculan con lo versionado, sin red ni Firecrawl:

- **territorio**: por cada lente precargada (`data/lentes/<slug>/resumen.json`), proyectos SEIA, unidades y
  sancionatorios de la SMA, multas y población del Censo 2024;
- **dónde se puede actuar hoy**: proyectos en calificación (se puede opinar en el SEIA) y sancionatorios en curso
  (se puede denunciar si siguen incumpliendo), los mismos que alimentan «Toma acción»;
- **fuentes**: cada fuente oficial, en cuántas lentes está, cuántos registros se leyeron y cuándo;
- **Toma acción**: el catálogo de canales (`actuar.CANALES`) con su plazo legal y a quién reclamar si no responden;
- **vecinos**: cuántos reportes anónimos hay en el mapa, por lente y tipo (sin su texto ni su ubicación);
- **región y ciudad**: cada comuna lleva su región y su ciudad (el Gran Santiago cuenta como una ciudad), para sumar;
- **verificación**: cuántos datos precargados son ✔ (de la fuente), ≈ (aproximados) o ? (sin confirmar), y cuántas
  pruebas automáticas cuidan el código (si la carpeta tests/ está, como en el repo; en el servidor puede no estar).

Los trámites de cada persona viven solo en su navegador: esta ruta no los conoce (la página los suma ahí mismo).
"""

from __future__ import annotations

import json
import re
import time
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any

from hif import calle, config
from hif.lentes.capitales import CAPITALES, GRAN_SANTIAGO
from hif.zona import actuar, lentes

LENTES_DIR = config.ROOT / "data" / "lentes"
INDICE_COMUNAS = config.ROOT / "data" / "comunas" / "indice.json"
TESTS_DIR = config.ROOT / "tests"
# Las comunas de la demo que no son capitales ni del Gran Santiago (hif/lentes/capitales.py trae la región de esas)
REGION_DEMO = {"calbuco": "Los Lagos", "mejillones": "Antofagasta", "colina": "Metropolitana",
               "estacion-central": "Metropolitana"}
# El índice de comunas trae el nombre oficial y largo de cuatro regiones; aquí se usa el corto, el de la tabla de capitales
REGION_CORTA = {"Aysén del General Carlos Ibáñez del Campo": "Aysén", "Libertador General Bernardo O'Higgins": "O'Higgins",
                "Magallanes y de la Antártica Chilena": "Magallanes", "Metropolitana de Santiago": "Metropolitana"}
CERTEZAS = {"✔": "verificado", "≈": "aproximado", "?": "sin_confirmar"}
# Cómo empieza cada certeza en los JSON y GeoJSON de data/lentes, con o sin espacio después de los dos puntos. Sin la
# comilla de cierre: algunas traen texto después del símbolo («✔ oficial»)
_MARCAS = {nombre: tuple(f'"certeza":{espacio}"{simbolo}'.encode() for espacio in (" ", ""))
           for simbolo, nombre in CERTEZAS.items()}
# Áreas de las pruebas, por el nombre del archivo (tests/test_<area>_*.py)
AREAS_TESTS = (("test_zona_", "Agente y API del globo"), ("test_tema_", "Capas del globo"),
               ("test_precargar_", "Precargas de datos"), ("test_verify", "Verificación de citas"),
               ("test_evaluar_citas", "Verificación de citas"), ("test_privacidad", "Privacidad"),
               ("test_calle", "Reportes de vecinos"), ("test_reportes", "Reportes de vecinos"))
VIGENCIA_S = 60  # se recalcula como mucho una vez por minuto

GRUPOS = ("Gran Santiago", "Capitales regionales", "Casos de la demo", "Resto del país")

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
    return "Casos de la demo" if slug in REGION_DEMO else "Resto del país"


def _sin_tildes(nombre: str) -> str:
    plano = unicodedata.normalize("NFD", nombre.lower())
    return "".join(c for c in plano if c.isalnum())


@lru_cache(maxsize=1)
def _regiones_del_indice() -> dict[str, str]:
    """Región de cada comuna según el índice comparativo (las 346), por el nombre de la comuna sin tildes."""
    indice = _leer(INDICE_COMUNAS, {})
    comunas = indice.get("comunas") if isinstance(indice, dict) else None
    filas = comunas.values() if isinstance(comunas, dict) else comunas or []
    return {_sin_tildes(str(f.get("comuna") or "")): REGION_CORTA.get(f.get("region"), f.get("region"))
            for f in filas if isinstance(f, dict) and f.get("region")}


def _region(slug: str, comuna: str = "") -> str:
    """La región de una comuna: la de la tabla de capitales y, para el resto del país, la del índice de comunas."""
    c = CAPITALES.get(slug) or GRAN_SANTIAGO.get(slug)
    conocida = (c or {}).get("region") or REGION_DEMO.get(slug)
    return conocida or _regiones_del_indice().get(_sin_tildes(comuna or slug), "Sin región")


def _ciudad(slug: str, comuna: str) -> str:
    return "Gran Santiago" if slug in GRAN_SANTIAGO or slug in ("santiago", "estacion-central") else comuna


def _certezas(carpeta: Path) -> dict[str, int]:
    """Cuántos datos de la lente traen certeza ✔, ≈ o ? (en todos sus JSON y GeoJSON). Cuenta sobre los bytes, sin
    decodificar ni interpretar el JSON: las 345 lentes pesan cerca de 500 MB y así se recorren en un par de segundos."""
    cuenta = dict.fromkeys(CERTEZAS.values(), 0)
    for ruta in carpeta.rglob("*.*json"):
        try:
            datos = ruta.read_bytes()
        except OSError:
            continue
        for nombre, marcas in _MARCAS.items():
            cuenta[nombre] += sum(datos.count(m) for m in marcas)
    return cuenta


_certezas_cache: dict[str, tuple[float, dict[str, int]]] = {}


def _certezas_al_dia(carpeta: Path) -> dict[str, int]:
    """Leer 180 MB cada minuto es caro: se recuenta solo si cambió algún archivo de la lente."""
    marca = max((r.stat().st_mtime for r in carpeta.rglob("*.*json")), default=0.0)
    previo = _certezas_cache.get(carpeta.name)
    if previo and previo[0] == marca:
        return previo[1]
    cuenta = _certezas(carpeta)
    _certezas_cache[carpeta.name] = (marca, cuenta)
    return cuenta


def _pruebas() -> dict[str, Any] | None:
    """Pruebas automáticas (pytest) por área, contadas en el código de tests/. None si la carpeta no está."""
    if not TESTS_DIR.is_dir():
        return None
    por_area: Counter[str] = Counter()
    archivos = sorted(TESTS_DIR.glob("test_*.py"))
    for ruta in archivos:
        try:
            cuantas = len(re.findall(r"^\s*(?:async\s+)?def test_", ruta.read_text(encoding="utf-8"), re.M))
        except OSError:
            continue
        area = next((a for prefijo, a in AREAS_TESTS if ruta.name.startswith(prefijo)), "Fuentes y lentes")
        por_area[area] += cuantas
    return {"total": sum(por_area.values()), "archivos": len(archivos), "por_area": dict(por_area.most_common())}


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
        "lente": lentes.LENTE_DE_PRECARGA.get(carpeta.name, "ciudad"),  # lo mismo que lentes.precargas(), sin releer el disco
        "region": _region(carpeta.name, r.get("comuna") or ""), "ciudad": _ciudad(carpeta.name, r.get("comuna") or carpeta.name),
        "certeza": _certezas_al_dia(carpeta),
        "generado": r.get("generado", ""), "poblacion": int(censo.get("poblacion") or 0),
        "seia_proyectos": int(seia.get("proyectos") or 0), "seia_aprobados": int(estados.get("Aprobado") or 0),
        "seia_por_estado": {k: int(v) for k, v in estados.items()},
        "en_calificacion": en_calificacion,
        "sma_unidades": int(sma.get("unidades") or 0), "sancionatorios": int(sma.get("sancionatorios") or 0),
        "sancionatorios_en_curso": en_curso, "fiscalizaciones": int(sma.get("fiscalizaciones") or 0),
        "multa_uta": round(float(sma.get("multa_total_uta") or 0), 1),
        "acciones_abiertas": en_calificacion + en_curso,
        "fuentes": len(fuentes), "registros": sum(_registros(f.get("registros")) for f in fuentes),
        "viviendas": int(censo.get("viviendas") or 0), "viviendas_desocupadas": int(censo.get("viviendas_desocupadas") or 0),
        "agua_derechos": int((r.get("agua") or {}).get("derechos") or 0),
        "agua_caudal_l_s": round(float((r.get("agua") or {}).get("caudal_total_l_s") or 0), 1),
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
        "pruebas": _pruebas(),
    }


def metricas(forzar: bool = False) -> dict[str, Any]:
    """Las métricas, recalculadas como mucho una vez por minuto (las lentes cambian solo al precargar)."""
    if forzar or _cache["datos"] is None or time.monotonic() - _cache["en"] > VIGENCIA_S:
        _cache["datos"], _cache["en"] = calcular(), time.monotonic()
    return _cache["datos"]
