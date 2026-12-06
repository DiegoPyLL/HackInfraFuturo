"""Minería de Sernageomin para la precarga nacional: instalaciones mineras, pasivos ambientales mineros y proyectos de
exploración del SIGEX.

Fuentes: los visores mineros (https://www.sernageomin.cl/visores-mineros/) y el SIGEX, Sistema de Información Geológica
de Exploración (https://www.sernageomin.cl/sigex/), publicados como capas de ArcGIS Online de Sernageomin (la misma
organización del catastro de relaves que ya consulta la búsqueda), sin llave:

- Instalaciones mineras catastradas (corte del 26 de noviembre de 2025): minas, plantas, depósitos, campamentos…,
  con su faena, categoría (A a D), recurso y estado (activa, abandonada, proyectada…).
- Pasivos ambientales mineros, con el nivel de riesgo de su evaluación multicriterio (AHP).
- Proyectos de exploración informados al SIGEX, con su estado, recursos y la ficha pública de cada uno.

Datos personales (Ley 21.719): en la pequeña minería muchos titulares son personas naturales. No se guarda ningún RUT,
y el titular o la empresa solo se guardan si es una persona jurídica (S.A., SpA, Ltda., SLM, SCM, Codelco…), salvo
las empresas individuales (E.I.R.L.), que llevan el nombre de su dueño. Del SIGEX se omiten los registros marcados
como confidenciales, y de los nombres, las anotaciones entre corchetes (traen identificadores internos).

    python scripts/precargar_nacional.py mineria pasivos sigex
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

import httpx

from hif.lentes.sma import normalizar
from hif.privacidad import ocultar_datos

ORG = "https://services1.arcgis.com/OyjvVdFTl5hfSdX3/arcgis/rest/services"
INSTALACIONES = f"{ORG}/INSTALACIONES_MINERAS_20251126/FeatureServer/0"
CORTE_INSTALACIONES = "2025-11-26"  # el nombre de la capa cambia con cada corte: actualizar los dos juntos
PASIVOS = f"{ORG}/Pasivos_Ambientales_Mineros/FeatureServer/0"
SIGEX = f"{ORG}/Visor_SIGEX_Publico/FeatureServer/0"
VISORES = "https://www.sernageomin.cl/visores-mineros/"
SIGEX_PAGINA = "https://www.sernageomin.cl/sigex/"
RESPONSABLE = "Servicio Nacional de Geología y Minería (Sernageomin)"
USER_AGENT = "hif-zona-prototipo/0.1"

# Forma jurídica en el nombre: si no la tiene, puede ser una persona natural y no se guarda.
_JURIDICA = re.compile(
    r"(\bS\.?\s?A\.?(?=\s|$|,)|\bS\.?\s?P\.?\s?A\.?(?=\s|$|,)|\bLTDA\b|\bLIMITADA\b|\bE\.?\s?I\.?\s?R\.?\s?L\b|"
    r"\bS\.?\s?[CL]\.?\s?M\b|\bSOC\b|\bSOCIEDAD|\bCOMPA[NÑ]I?A\b|\bC[IÍ]A\b|\bMINERA\b|\bMRA\b|\bCORPORACI[OÓ]N\b|"
    r"\bCODELCO\b|\bENAMI\b|\bENAP\b|\bCOOPERATIVA\b|\bSINDICATO\b|\bASOCIACI[OÓ]N\b|\bINVERSIONES\b|\bINV\b|"
    r"\bEMPRESAS?\b|\bINC\b|\bCORP\b|\bLTD\b|\bLLC\b|\bHOLDING\b|\bGROUP\b|\bMUNICIPALIDAD\b|\bFISCO\b|"
    r"\bCONSTRUCTORA\b|\bSERVICIOS\b|\bCOMERCIAL\b|\bINDUSTRIAL\b|\bEXPLORACIONES\b|\bRESOURCES\b|\bMINING\b|"
    r"\bMINERALS?\b|\bGOLD\b|\bCOPPER\b|\bLITHIUM\b)", re.I)
_SIGLAS = {"S.A.", "SA", "SPA", "LTDA", "LTDA.", "SLM", "SCM", "S.C.M.", "EIRL", "E.I.R.L.", "CODELCO", "ENAMI", "ENAP",
           "SQM", "BHP", "II", "III", "IV", "VI", "VII", "VIII", "IX", "XI", "XII", "N°"}
_PREPOSICIONES = {"de", "del", "y", "e", "en", "a", "con", "por", "para"}
_ARTICULOS = {"la", "las", "los", "el"}  # en minúscula solo después de una preposición: «Mina La Esperanza»
# Latitudes de cada región (con holgura): un proyecto del SIGEX fuera de la región que declara tiene la ubicación mal
# («Quebrada Salitrosa», de Atacama, aparece en Santiago). Se marca como dudoso y la búsqueda no lo usa.
LATITUDES_REGION = {
    "Arica y Parinacota": (-19.6, -17.1), "Tarapacá": (-22.0, -18.6), "Antofagasta": (-26.4, -20.6),
    "Atacama": (-29.9, -24.9), "Coquimbo": (-32.6, -28.7), "Valparaíso": (-34.2, -31.7),
    "Metropolitana de Santiago": (-34.6, -32.6), "Libertador General Bernardo O'Higgins": (-35.4, -33.5),
    "Maule": (-36.9, -34.3), "Ñuble": (-37.6, -35.7), "Biobío": (-38.9, -36.1), "La Araucanía": (-40.0, -37.2),
    "Los Ríos": (-41.1, -38.9), "Los Lagos": (-44.4, -39.9),
    "Aysén del General Carlos Ibáñez del Campo": (-49.5, -43.3),
    "Magallanes y de la Antártica Chilena": (-56.5, -48.2)}
RIESGOS = {"MUY_ALTO": "muy alto", "ALTO": "alto", "MODERADO": "moderado", "BAJO": "bajo", "MUY_BAJO": "muy bajo"}


_INDIVIDUAL = re.compile(r"\bE\.?\s?I\.?\s?R\.?\s?L\b", re.I)  # empresa individual: lleva el nombre de su dueño


def persona_juridica(nombre: Any) -> bool:
    return bool(_JURIDICA.search(str(nombre or "")))


def titular(nombre: Any) -> str:
    """El nombre solo si es una persona jurídica y no una empresa individual; si no, vacío (puede ser una persona
    natural o llevar su nombre)."""
    t = " ".join(str(nombre or "").split())
    return t if t and persona_juridica(t) and not _INDIVIDUAL.search(t) else ""


def nombre_propio(texto: Any) -> str:
    """«MINA LA ESPERANZA II» ▶ «Mina La Esperanza II»; lo que ya viene en minúsculas y mayúsculas queda igual."""
    t = " ".join(re.sub(r"\[[^\]]*\]", " ", str(texto or "")).split())
    if not t or t != t.upper():
        return t
    palabras = []
    for i, p in enumerate(t.split()):
        if p.strip("().,;") in _SIGLAS or re.fullmatch(r"[IVX]+|\d+\w*", p):
            palabras.append(p)
        elif i and (p.lower() in _PREPOSICIONES or
                    (p.lower() in _ARTICULOS and palabras[-1].lower() in _PREPOSICIONES)):
            palabras.append(p.lower())
        else:
            palabras.append(p.capitalize())
    return " ".join(palabras)


def nombre_lugar(texto: Any) -> str:
    """Nombre de una faena, instalación o proyecto: sin RUT, correos ni teléfonos; vacío si nombra una empresa
    individual («Leonel … EIRL Mina Porvenir»), que lleva el nombre de una persona."""
    t = str(texto or "")
    if _INDIVIDUAL.search(t):
        return ""
    return nombre_propio(re.sub(r"\[(RUT|CORREO|TELÉFONO)\]", " ", ocultar_datos(t)))


def _texto(v: Any) -> str:
    return " ".join(str(v or "").split())


def _minusculas(v: Any) -> str:
    return _texto(v).lower()


def _fecha_ms(ms: Any) -> str:
    try:
        return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).date().isoformat()
    except (TypeError, ValueError, OSError):
        return ""


def ultima_edicion(info: dict[str, Any]) -> str:
    return _fecha_ms((info.get("editingInfo") or {}).get("lastEditDate"))


def dominios(info: dict[str, Any]) -> dict[str, dict[Any, str]]:
    """campo ▶ {código: nombre} de los dominios de la capa (el SIGEX guarda «EST_02» por «Finalizado»)."""
    return {f["name"]: {v["code"]: v["name"] for v in (f.get("domain") or {}).get("codedValues") or []}
            for f in info.get("fields") or [] if (f.get("domain") or {}).get("codedValues")}


def descargar(url: str, cliente: httpx.Client | None = None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """(info de la capa, features con geometría en WGS84), página a página."""
    propio = cliente is None
    c = cliente or httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=120, follow_redirects=True)
    try:
        info = c.get(url, params={"f": "json"}).json()
        pagina = int(info.get("maxRecordCount") or 1000)
        features: list[dict[str, Any]] = []
        while True:
            r = c.get(f"{url}/query", params={"where": "1=1", "outFields": "*", "returnGeometry": "true", "outSR": 4326,
                                              "orderByFields": "OBJECTID", "resultOffset": len(features),
                                              "resultRecordCount": pagina, "f": "json"}).json()
            if r.get("error"):
                raise RuntimeError(f"{url}: {r['error']}")
            nuevas = r.get("features") or []
            features += nuevas
            if not nuevas or not r.get("exceededTransferLimit"):
                return info, features
    finally:
        if propio:
            c.close()


def _punto(f: dict[str, Any]) -> tuple[float, float] | None:
    g = f.get("geometry") or {}
    try:
        lat, lon = float(g["y"]), float(g["x"])
    except (KeyError, TypeError, ValueError):
        return None
    return (round(lat, 6), round(lon, 6)) if -57 < lat < -17 and -110 < lon < -66 else None


def filas_instalaciones(features: list[dict[str, Any]]) -> list[dict[str, Any]]:
    filas = []
    for f in features:
        a, p = f.get("attributes") or {}, _punto(f)
        if not p:
            continue
        filas.append({"id": _texto(a.get("IdInstalacion")), "instalacion": nombre_lugar(a.get("NombreInstalacion")),
                      "tipo": _minusculas(a.get("TipoInstalacion")), "faena": nombre_lugar(a.get("NombreFaena")),
                      "categoria": _texto(a.get("CategoriaFaena")).upper().replace("CATEGORIA", "").strip(),
                      "recurso": _minusculas(a.get("RecursoPrimarioInstalacion")),
                      "estado": _minusculas(a.get("Estado")), "empresa": nombre_propio(titular(a.get("NombreEmpresa"))),
                      "comuna": nombre_propio(a.get("ComunaInstalacion")), "lat": p[0], "lon": p[1]})
    return filas


def filas_pasivos(features: list[dict[str, Any]]) -> list[dict[str, Any]]:
    filas = []
    for f in features:
        a, p = f.get("attributes") or {}, _punto(f)
        if not p:
            continue
        filas.append({"id": _texto(a.get("ID")), "instalacion": nombre_lugar(a.get("NOMBRE_INS")),
                      "tipo": _minusculas(a.get("TIPO_INSTA")), "faena": nombre_lugar(a.get("NOMBRE_FAE")),
                      "recurso": _minusculas(a.get("RECURSO_PR")), "estado": _minusculas(a.get("ESTADO")),
                      "riesgo": RIESGOS.get(_texto(a.get("NIVEL_RIESGO")).upper(), ""),
                      "empresa": nombre_propio(titular(a.get("NOMBRE_EMP"))),
                      "comuna": nombre_propio(a.get("COMUNA_FAE")), "lat": p[0], "lon": p[1]})
    return filas


def fuera_de_region(region: str, lat: float) -> bool:
    """True si la latitud no calza con la región declarada; sin región conocida, no se juzga."""
    rango = LATITUDES_REGION.get(region)
    return bool(rango) and not rango[0] <= lat <= rango[1]


def filas_sigex(features: list[dict[str, Any]], codigos: dict[str, dict[Any, str]]) -> list[dict[str, Any]]:
    """Proyectos de exploración del SIGEX, con los códigos traducidos; sin los confidenciales."""
    def leer(a: dict[str, Any], campo: str) -> str:
        v = a.get(campo)
        return _texto(codigos.get(campo, {}).get(v, v))

    filas = []
    for f in features:
        a, p = f.get("attributes") or {}, _punto(f)
        if not p or normalizar(leer(a, "CONFIDENCIAL")) in ("si", "sn_02"):
            continue
        recursos = [leer(a, f"RECURSO_{i}") for i in range(1, 6)]
        filas.append({"id": _texto(a.get("ID")), "proyecto": nombre_lugar(a.get("NOMBRE_PROYECTO")),
                      "titular": titular(a.get("TITULAR")), "estado": leer(a, "ESTADO").lower(),
                      "tramite": leer(a, "TIPO_TRAMITE"), "fecha": _fecha_ms(a.get("FECHA")),
                      "tipo_recurso": leer(a, "TIPO_RECURSO").lower(),
                      "recursos": ", ".join(dict.fromkeys(r for r in recursos if r)),
                      "enlace": _texto(a.get("ENLACE")), "region": leer(a, "REGION"), "lat": p[0], "lon": p[1],
                      "ubicacion_dudosa": fuera_de_region(leer(a, "REGION"), p[0])})
    return filas
