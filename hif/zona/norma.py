"""La altura que permite el plan regulador en un punto, donde está publicada como dato abierto.

    norma(lat, lon, radio_m)  → zona del plan, altura máxima si el MINVU la publica, y el decreto que aprobó el plan

GeoIDE (MINVU) publica la zona y los usos de cada plan regulador comunal. Desde 2025, en las comunas que actualizan su
plan, publica también las **normas urbanísticas por zona**: altura máxima de edificación, constructibilidad,
ocupación de suelo y densidad. Al 7-dic-2026 son cuatro comunas (Lo Barnechea, El Quisco, Puerto Varas y Nueva
Imperial), revisadas las 483 capas del país; el código no las nombra: lee la altura donde la capa la traiga.

Donde no hay altura publicada **no se inventa ni se lee de una ordenanza antigua**: muchos planes vigentes en GeoIDE
son de los años 80 y 90 y han sido modificados, y una altura derogada es peor que ninguna. En ese caso se entrega la
zona, el decreto que aprobó el plan (con su enlace en Ley Chile, buscado por número y fecha) y dónde se confirma: el
Certificado de Informaciones Previas de la Dirección de Obras.
"""

from __future__ import annotations

import json
import logging
import re
import time
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path
from typing import Any

import httpx

from hif.zona import cuadra, geo, territorio

log = logging.getLogger(__name__)

# Código de región del CUT ▶ código ISO que usa el registro de fuentes (hif/zona/fuentes.csv).
ISO = {"15": "CL-AP", "01": "CL-TA", "02": "CL-AN", "03": "CL-AT", "04": "CL-CO", "05": "CL-VS", "13": "CL-RM",
       "06": "CL-LI", "07": "CL-ML", "16": "CL-NB", "08": "CL-BI", "09": "CL-AR", "14": "CL-LR", "10": "CL-LL",
       "11": "CL-AI", "12": "CL-MA"}
BCN_BUSCAR = "https://www.leychile.cl/Consulta/obtxml"
BCN_NORMA = "https://www.bcn.cl/leychile/navegar?idNorma={}"
VIGENCIA_S = 30 * 24 * 3600
MESES = {"ENE": 1, "FEB": 2, "MAR": 3, "ABR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AGO": 8, "SEP": 9, "OCT": 10, "NOV": 11,
         "DIC": 12}
AVISO = ("La norma de una zona puede tener excepciones y condiciones. Antes de decidir algo, confírmala con el "
         "Certificado de Informaciones Previas de la Dirección de Obras.")


def _get(url: str, params: dict[str, Any]) -> Any:
    """Los tests reemplazan esta función."""
    from hif.zona import recolectar
    return recolectar._get("geoide", url, params)


def _xml(url: str, params: dict[str, Any]) -> str:
    """Los tests reemplazan esta función."""
    with httpx.Client(headers={"User-Agent": "hif-zona-prototipo/0.1"}, timeout=httpx.Timeout(20.0, connect=8.0),
                      follow_redirects=True) as h:
        r = h.get(url, params=params)
    r.raise_for_status()
    return r.text


def _attr(a: dict[str, Any], *claves: str) -> str:
    for k in claves:
        v = a.get(k)
        if v is not None and str(v).strip() and str(v).strip().lower() not in ("null", "none"):
            return str(v).strip()
    return ""


def _metros(texto: str) -> float | None:
    try:
        n = float(str(texto).replace(",", "."))
    except ValueError:
        return None
    return n if 0 < n <= 500 else None


def _fecha(texto: str) -> date | None:
    """«24/10/2019», «13-12-2019» o «24-OCT-2019» ▶ fecha. None si no se entiende."""
    m = re.match(r"\s*(\d{1,2})[/-](\d{1,2}|[A-Za-z]{3})[/-](\d{4})", texto or "")
    if not m:
        return None
    mes = MESES.get(m.group(2).upper()) if m.group(2).isalpha() else int(m.group(2))
    try:
        return date(int(m.group(3)), int(mes or 0), int(m.group(1)))
    except ValueError:
        return None


def _numero_doc(texto: str) -> str:
    return re.sub(r"\D", "", texto or "").lstrip("0")


def decreto_en_ley_chile(comuna: str, numero: str, publicado: str) -> str | None:
    """El enlace en Ley Chile del decreto que aprobó el plan, buscado por comuna y calzado por número y fecha de
    publicación. "" si no aparece: nunca se enlaza un decreto parecido. None si la búsqueda de la BCN no respondió
    (así la respuesta no queda guardada sin el enlace)."""
    num, cuando = _numero_doc(numero), _fecha(publicado)
    if not comuna or not num or not cuando:
        return ""
    try:
        raiz = ET.fromstring(_xml(BCN_BUSCAR, {"opt": 61, "cadena": f"plan regulador comunal {comuna}", "cantidad": 100}))
    except Exception:  # noqa: BLE001  (la BCN caída no bota la consulta)
        log.info("La búsqueda de Ley Chile no respondió para %s", comuna)
        return None
    for n in raiz.iter("Norma"):
        numeros = {_numero_doc(x.text or "") for x in n.iter("Numero")}
        if num in numeros and _fecha(n.findtext("FechaPublicacion") or "") == cuando and (idn := n.findtext("IdNorma")):
            return BCN_NORMA.format(idn.strip())
    return ""


def _zona_del_punto(lat: float, lon: float, comuna: dict[str, str]) -> dict[str, Any] | None:
    """La zona del plan regulador comunal en el punto, con lo que GeoIDE publique de ella."""
    from hif.zona.tipos import Lugar
    from hif.zona import recolectar
    region = ISO.get(comuna["cut"][:2], "")
    lugar = Lugar(texto="", lat=lat, lon=lon, comuna=comuna["comuna"], region=region)
    nombre = recolectar._sin_tildes(comuna["comuna"]).lower()
    for servicio in territorio.prc(region):
        datos = _get(f"{territorio.GEOIDE}/{servicio}/MapServer/identify", {
            "geometry": f"{lon},{lat}", "geometryType": "esriGeometryPoint", "sr": 4326, "layers": "all", "tolerance": 1,
            "mapExtent": recolectar._extension(lugar), "imageDisplay": "800,600,96", "returnGeometry": "false", "f": "json"})
        for r in datos.get("results") or []:
            a, capa = r.get("attributes") or {}, str(r.get("layerName") or "")
            if "limite" in recolectar._sin_tildes(capa).lower():
                continue
            if nombre not in recolectar._sin_tildes(_attr(a, "Comuna", "COMUNA", "COM") or capa).lower():
                continue
            codigo = _attr(a, "Zona", "ZONA")
            if not codigo:
                continue
            return {"servicio": servicio, "capa": r.get("layerId"), "codigo": codigo,
                    "nombre": _attr(a, "Nombre de zona", "Nombre de Zona", "NOM", "NOMBRE"),
                    "altura_max_m": _metros(_attr(a, "Altura máxima de edificación (m)", "AMAXED")),
                    "altura_obs": _attr(a, "Altura máxima observación", "OBS_AMAXED"),
                    "constructibilidad": _attr(a, "Coeficiente de Constructibilidad", "CC"),
                    "ocupacion": _attr(a, "Coeficiente de ocuapción de suelo", "Coeficiente de ocupación de suelo", "COS"),
                    "densidad": _attr(a, "Densidad (hab/ha)", "DEN"),
                    "documento": {"tipo": _attr(a, "Tipo de documento", "Tipo documento", "T_DO"),
                                  "numero": _attr(a, "Número de documento", "N° documento", "N° Documento", "N_DOC", "N_DO"),
                                  "publicado": _attr(a, "Fecha publicación en DO", "Publicación en DO", "Públicación DO", "P_DO")}}
    return None


def _zonas_con_altura(zona: dict[str, Any], lat: float, lon: float, radio_m: int) -> dict[str, Any] | None:
    """Los polígonos de las zonas alrededor del punto, cada uno con su altura máxima (para pintar los edificios)."""
    oeste, sur, este, norte = geo.Plano(lat, lon).caja(radio_m + 50)
    datos = _get(f"{territorio.GEOIDE}/{zona['servicio']}/MapServer/{zona['capa']}/query", {
        "geometry": f"{oeste},{sur},{este},{norte}", "geometryType": "esriGeometryEnvelope", "inSR": 4326, "outSR": 4326,
        "spatialRel": "esriSpatialRelIntersects", "outFields": "ZONA,NOM,AMAXED", "returnGeometry": "true",
        "geometryPrecision": 6, "f": "json"})
    feats = []
    for f in datos.get("features") or []:
        a = f.get("attributes") or {}
        altura = _metros(_attr(a, "AMAXED"))
        anillos = [[[float(x), float(y)] for x, y, *_ in r] for r in (f.get("geometry") or {}).get("rings") or [] if len(r) >= 4]
        if altura is None or not anillos:
            continue
        partes: list[list[list[list[float]]]] = []
        for r in anillos:  # formato Esri: en el sentido del reloj abre una parte; al revés es un hueco
            if geo.area_anillo([(x, y) for x, y in r]) <= 0 or not partes:
                partes.append([r])
            else:
                partes[-1].append(r)
        feats.append({"type": "Feature", "geometry": {"type": "MultiPolygon", "coordinates": partes},
                      "properties": {"zona": _attr(a, "ZONA"), "nombre": _attr(a, "NOM"), "altura_max_m": altura}})
    return {"type": "FeatureCollection", "features": feats} if feats else None


def _calcular(lat: float, lon: float, radio_m: int) -> dict[str, Any]:
    comuna = cuadra.comuna_de(lat, lon)
    base = {"fuente": "GeoIDE MINVU · planes reguladores comunales", "url": territorio.VISOR, "fecha": ""}
    if not comuna or comuna["cut"][:2] not in ISO:
        return {"certeza": "sin_dato", "zona": None, "decreto": None, "zonas": None, "aviso": AVISO, "datos": [cuadra._dato(
            "norma.altura", "Altura máxima que permite el plan regulador", "Sin dato", certeza="sin_dato", fuente=base,
            detalle="Este punto queda fuera de las comunas con plan regulador en GeoIDE.")]}
    zona = _zona_del_punto(lat, lon, comuna)
    if not zona:
        return {"certeza": "sin_dato", "zona": None, "decreto": None, "zonas": None, "aviso": AVISO, "datos": [cuadra._dato(
            "norma.altura", "Altura máxima que permite el plan regulador", "Sin dato", certeza="sin_dato", fuente=base,
            detalle=f"GeoIDE no tiene una zona del plan regulador comunal de {comuna['comuna']} en este punto (puede "
                    "ser área rural, o un plan que el MINVU aún no publica). Pregunta en la Dirección de Obras.")]}
    doc = zona["documento"]
    enlace = decreto_en_ley_chile(comuna["comuna"], doc["numero"], doc["publicado"])
    decreto = {**doc, "url": enlace or "", "buscado": enlace is not None}
    origen = " ".join(x for x in (doc["tipo"], doc["numero"]) if x)
    origen = f"{origen}, Diario Oficial del {doc['publicado']}" if origen and doc["publicado"] else origen or "sin fecha"
    nombre_zona = zona["nombre"] if zona["codigo"] in zona["nombre"] else " · ".join(x for x in (zona["codigo"], zona["nombre"]) if x)
    nombre_zona = re.sub(r"^zona\s+", "", nombre_zona, flags=re.I)  # «Zona ZE1 …» ya dice zona
    fuente = {**base, "fuente": f"GeoIDE MINVU · {zona['servicio'].replace('_', ' ')}",
              "url": f"{territorio.GEOIDE}/{zona['servicio']}/MapServer/{zona['capa']}"}
    if zona["altura_max_m"] is None:
        return {"certeza": "sin_dato", "zona": zona, "decreto": decreto, "zonas": None, "aviso": AVISO, "datos": [cuadra._dato(
            "norma.altura", "Altura máxima que permite el plan regulador", "No está publicada aquí", certeza="sin_dato",
            fuente={**fuente, "url": decreto["url"] or fuente["url"]},
            detalle=(f"Este punto está en la zona {nombre_zona} del plan regulador de {comuna['comuna']} ({origen}). "
                     "El MINVU publica la altura por zona solo en las comunas que han actualizado su plan hace poco. "
                     "La de esta zona está en la ordenanza del plan"
                     + (": el enlace lleva al decreto en Ley Chile." if decreto["url"] else ".")),
            nota="Pídela en la Dirección de Obras con el Certificado de Informaciones Previas.")]}
    m = cuadra._miles
    altura = zona["altura_max_m"]
    partes = [f"Zona {nombre_zona}, según el plan regulador de {comuna['comuna']} ({origen})"]
    if zona["constructibilidad"]:
        partes.append(f"constructibilidad {zona['constructibilidad'].replace('.', ',')}")
    if _metros(zona["densidad"]):
        partes.append(f"densidad máxima {m(float(zona['densidad']))} hab/ha")
    if zona["altura_obs"]:
        partes.append(f"observación del plan: {zona['altura_obs']}")
    zonas = None
    try:
        zonas = _zonas_con_altura(zona, lat, lon, radio_m)
    except Exception:  # noqa: BLE001  (sin los polígonos igual se entrega la altura del punto)
        log.info("GeoIDE no entregó los polígonos de las zonas de %s", comuna["comuna"])
    return {"certeza": "oficial", "zona": zona, "decreto": decreto, "zonas": zonas, "aviso": AVISO, "datos": [cuadra._dato(
        "norma.altura", "Altura máxima que permite el plan regulador", f"{m(altura, 0 if altura.is_integer() else 1)} m",
        fuente={**fuente, "fecha": (_fecha(doc["publicado"]).isoformat() if _fecha(doc["publicado"]) else "")},
        detalle=" · ".join(partes) + ".", nota=AVISO)]}


def norma(lat: float, lon: float, radio_m: int = 0) -> dict[str, Any]:
    """La norma del punto, con caché de 30 días. Lanza `cuadra.SinServicio` si GeoIDE no responde."""
    ruta: Path = cuadra.CACHE / "norma" / f"{lat:.4f}_{lon:.4f}_{radio_m}.json"
    if ruta.is_file() and time.time() - ruta.stat().st_mtime < VIGENCIA_S:
        try:
            return json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    try:
        salida = _calcular(lat, lon, radio_m)
    except Exception as exc:  # noqa: BLE001
        raise cuadra.SinServicio(str(exc)[:200]) from exc
    if (salida.get("decreto") or {}).get("buscado") is False:
        return salida  # Ley Chile no respondió: no se guarda, para volver a buscar el enlace la próxima vez
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps(salida, ensure_ascii=False), encoding="utf-8")
    except OSError:
        log.warning("No se pudo guardar la caché de la norma en %s", ruta)
    return salida
