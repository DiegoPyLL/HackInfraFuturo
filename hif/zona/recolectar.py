"""Etapa 2a: recolección automática, sin IA. Cada recolector consulta un servicio público en vivo y devuelve `Dato`s.

Todos los servicios son abiertos (sin llave): OpenStreetMap (Nominatim), GeoIDE del MINVU, el servicio de permisos
de edificación del INE y el catastro de relaves de Sernageomin. Los recolectores del peritaje ciudadano (tsunami,
volcanes, agua, contaminación, servicios cercanos y datos de la comuna) están en `hif.zona.peritaje`; los de aeródromos,
helipuertos y aerovías de la DGAC, en `hif.zona.aereo`. Una fuente que falla no bota a las demás: el
orquestador (`hif.zona.investigar`) la registra como error y sigue.
"""

from __future__ import annotations

import json
import math
import re
import threading
import time
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import httpx

from hif.http import ServiceError, json_or_raise
from hif.zona import referencia as ref
from hif.zona import territorio
from hif.zona.tipos import Dato, Lugar

# Identificación genérica, sin datos personales (política de uso de Nominatim).
USER_AGENT = "hif-zona-prototipo/0.1"
TIMEOUT = httpx.Timeout(25.0, connect=8.0)

NOMINATIM = "https://nominatim.openstreetmap.org"
INE = ("https://services9.arcgis.com/kKJR3Qt68ohAWuet/ArcGIS/rest/services/permisos_2022_2023/FeatureServer/0")
INE_PAGINA = "https://www.ine.gob.cl/estadisticas/economia/edificacion-y-construccion/permisos-de-edificacion"
RELAVES = ("https://services1.arcgis.com/OyjvVdFTl5hfSdX3/arcgis/rest/services/Catastro_Relaves_Dashboard/"
           "FeatureServer/30")
RADIO_RIESGO_M = 4000
RADIO_RELAVES_M = 25000
MAX_RIESGOS = 4


class SinLugar(ValueError):
    """OpenStreetMap no encontró el lugar en Chile."""


# ---------- HTTP (los tests reemplazan `_get`) ----------

def _get(servicio: str, url: str, params: dict[str, Any]) -> Any:
    with httpx.Client(headers={"User-Agent": USER_AGENT, "Accept": "application/json"}, timeout=TIMEOUT,
                      follow_redirects=True) as h:
        datos = json_or_raise(servicio, h.get(url, params=params))
    if isinstance(datos, dict) and datos.get("error"):
        raise ServiceError(servicio, str(datos["error"].get("message") or datos["error"])[:200])
    return datos


_candado_osm = threading.Lock()
_ultima_osm = [0.0]


def _osm(ruta: str, params: dict[str, Any]) -> Any:
    """Nominatim permite 1 petición por segundo: las serializa."""
    with _candado_osm:
        espera = 1.05 - (time.monotonic() - _ultima_osm[0])
        if espera > 0:
            time.sleep(espera)
        try:
            return _get("nominatim", f"{NOMINATIM}{ruta}", {"format": "jsonv2", "addressdetails": 1, **params})
        finally:
            _ultima_osm[0] = time.monotonic()


# ---------- utilidades ----------

def _sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def _limpio(valor: Any) -> str:
    texto = " ".join(str(valor or "").replace("\\t", " ").split())
    return "" if not texto.strip("-. ") or texto in ("Null", "null", "None") else texto


def _attr(attrs: dict[str, Any], *claves: str) -> str:
    """Primer atributo no vacío entre `claves`, sin importar mayúsculas, tildes ni espacios (GeoIDE mezcla alias)."""
    indice = {_sin_tildes(k).lower().replace(" ", "").replace("_", ""): v for k, v in attrs.items()}
    for clave in claves:
        valor = _limpio(indice.get(_sin_tildes(clave).lower().replace(" ", "").replace("_", "")))
        if valor:
            return valor
    return ""


def _miles(n: float | int) -> str:
    return f"{int(round(n)):,}".replace(",", ".")


def distancia_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _distancia_txt(m: float) -> str:
    return f"{_miles(m)} m" if m < 1000 else f"{m / 1000:.1f} km".replace(".", ",")


def _punto(lugar: Lugar) -> str:
    return f"{lugar.lon},{lugar.lat}"


def _extension(lugar: Lugar, grados: float = 0.05) -> str:
    return f"{lugar.lon - grados},{lugar.lat - grados},{lugar.lon + grados},{lugar.lat + grados}"


def _identify(servicio: str, lugar: Lugar, tolerancia: int = 1) -> list[dict[str, Any]]:
    datos = _get("geoide", f"{territorio.GEOIDE}/{servicio}/MapServer/identify", {
        "geometry": _punto(lugar), "geometryType": "esriGeometryPoint", "sr": 4326, "layers": "all",
        "tolerance": tolerancia, "mapExtent": _extension(lugar), "imageDisplay": "800,600,96",
        "returnGeometry": "false", "f": "json"})
    return datos.get("results") or []


def _consulta(url: str, lugar: Lugar, distancia: int, servicio: str, **extra: Any) -> list[dict[str, Any]]:
    params = {"geometry": _punto(lugar), "geometryType": "esriGeometryPoint", "inSR": 4326, "outSR": 4326,
              "spatialRel": "esriSpatialRelIntersects", "outFields": "*", "returnGeometry": "false", "f": "json",
              **({"distance": distancia, "units": "esriSRUnit_Meter"} if distancia else {}), **extra}
    return _get(servicio, f"{url}/query", params).get("features") or []


def _unicos(datos: list[Dato]) -> list[Dato]:
    """Un punto en el borde de dos zonas devuelve ambas; el mismo texto no se repite."""
    vistos, salida = set(), []
    for d in datos:
        if d.valor not in vistos:
            vistos.add(d.valor)
            salida.append(d)
    return salida


# ---------- 1. ubicar ----------

def _comuna_en(lat: float, lon: float, direccion: dict[str, Any]) -> str:
    """Búsqueda inversa a nivel comunal: «Alto Jahuel» es un sector de Buin, no una comuna."""
    inversa = _osm("/reverse", {"lat": lat, "lon": lon, "zoom": 10})
    return (inversa or {}).get("name") or direccion.get("city") or direccion.get("town") or ""


CANDIDATOS_COMUNA = 10  # resultados que se piden cuando el texto dice en qué comuna buscar


@lru_cache(maxsize=1)
def _nombres_comunas() -> dict[str, str]:
    """Clave ▶ nombre oficial de las 346 comunas (de sus límites precargados, sin red)."""
    from hif.zona import lugar as limites  # aquí y no arriba: ese módulo importa este
    return {_clave_comuna(p.get("comuna") or ""): p.get("comuna") or "" for p, _, _ in limites._limites()}


def _comuna_llamada(texto: str) -> str | None:
    """El nombre oficial si el texto es exactamente una comuna («Providencia», «comuna de Providencia»)."""
    t = re.sub(r"^\s*comuna\s+de\s+", "", texto, flags=re.IGNORECASE).strip()
    return _nombres_comunas().get(_clave_comuna(t)) if t else None


def _en_comuna(r: dict[str, Any], comuna: str) -> bool:
    from hif.zona import lugar as limites
    c = limites.comuna_en(float(r["lat"]), float(r["lon"]))
    return bool(c) and _clave_comuna(c.get("nombre") or "") == _clave_comuna(comuna)


def _preferido(r: dict[str, Any]) -> tuple[int, int]:
    """Entre los de la comuna pedida: primero el que tiene el número, después una calle (no un local que solo está
    en esa calle: «Avenida Matta 500» devolvía primero una parroquia de una avenida Matta de Quilicura)."""
    return (0 if (r.get("address") or {}).get("house_number") else 1, 0 if r.get("category") == "highway" else 1)


def _buscar(texto: str, **extra: Any) -> tuple[Lugar, dict[str, Any]]:
    """Texto ▶ (`Lugar`, el resultado crudo de Nominatim, con su caja y, si se pidió, su polígono).

    Nominatim lee «Santiago» como todo el Gran Santiago, así que lo que va después de la coma no lo ubica. Por eso:
    - si lo de antes de la coma es una comuna y no trae número, se busca esa comuna: «Providencia, Santiago» es la
      comuna de Providencia, no la calle Providencia de Maipú;
    - si lo último nombra una comuna, se elige un resultado que caiga dentro de ella."""
    partes = [x.strip() for x in texto.split(",") if x.strip()]
    sola = _comuna_llamada(partes[0]) if partes and not re.search(r"\d", partes[0]) else None
    if sola and (len(partes) >= 2 or _clave_comuna(partes[0]) != _clave_comuna(sola)):  # también «comuna de X»
        lugar, r = _buscar(sola, **extra)
        lugar.texto = texto
        return lugar, r
    pedida = _comuna_llamada(partes[-1]) if len(partes) >= 2 else None
    resultados = _osm("/search", {"q": texto, "limit": CANDIDATOS_COMUNA if pedida else 1, "countrycodes": "cl",
                                  **extra})
    if not resultados:
        raise SinLugar(f"No encontramos «{texto}» en Chile. Prueba con calle y número, o con el nombre de la comuna.")
    r = resultados[0]
    dentro = sorted((x for x in resultados if _en_comuna(x, pedida)), key=_preferido) if pedida else []
    if dentro:
        r = dentro[0]
    direccion = r.get("address") or {}
    lat, lon = float(r["lat"]), float(r["lon"])
    if direccion.get("road") or direccion.get("house_number"):
        alcance = "punto"
    elif r.get("category") == "boundary" and (r.get("addresstype") in ("city", "town", "municipality", "village")):
        alcance = "comuna"
    else:
        alcance = "sector"
    comuna = (r.get("name") if alcance == "comuna" else "") or (pedida if dentro else "") or _comuna_en(lat, lon, direccion)
    nombre = r.get("name") or texto
    if alcance == "punto":
        nombre = " ".join(x for x in (direccion.get("road"), direccion.get("house_number")) if x) or nombre
    return Lugar(texto=texto, lat=lat, lon=lon, comuna=comuna, region=direccion.get("ISO3166-2-lvl4", ""),
                 region_nombre=direccion.get("state", ""), nombre=nombre, alcance=alcance), r


def _referencia_cerca(referencia: str, base: dict[str, Any], nombre_base: str) -> dict[str, Any] | None:
    """La referencia en la caja de la base y en su dirección («plaza, Buin»: Nominatim ignora una palabra tan común
    si no va con una dirección); si no está, en lo que se ve desde la base. Nunca en todo Chile: «el aeropuerto» de
    quien vive en Quilicura es el de Santiago, no el de Punta Arenas."""
    q = ref.consulta(referencia)
    candidatos = (_osm("/search", {"q": q, "limit": 5, "countrycodes": "cl",
                                   "viewbox": ref.caja(base, ref.MARGEN_CERCANO_M), "bounded": 1}) or []) + \
                 (_osm("/search", {"q": f"{q}, {nombre_base}", "limit": 5, "countrycodes": "cl"}) or [])
    if elegido := ref.elegir(candidatos, referencia, base):
        return elegido
    amplia = _osm("/search", {"q": q, "limit": 5, "countrycodes": "cl",
                              "viewbox": ref.caja(base, ref.MARGEN_AMPLIO_M), "bounded": 1})
    return ref.elegir(amplia or [], referencia, base)


# En luz.png (hif/lentes/luz.py) la transparencia crece con el brillo: menos de esto es menos de ~1 nW/cm²/sr, un
# lugar donde casi no vive nadie.
OSCURO_ALFA = 115
CANDIDATOS_LUZ = 300  # los píxeles más brillantes que se revisan buscando uno que caiga dentro de la comuna


@lru_cache(maxsize=64)
def _luz(slug: str) -> tuple[float, float, float, list[list[tuple[int, int, int, int]]]] | None:
    """(oeste, norte, paso en grados, filas RGBA) de la luz nocturna precargada de la comuna, o None."""
    from hif.lentes import luz
    from hif.zona import lentes
    try:
        meta = json.loads((lentes.DATOS / slug / "luz.json").read_text(encoding="utf-8"))
        _, _, filas = luz.leer_png((lentes.DATOS / slug / meta.get("imagen", "luz.png")).read_bytes())
        r = meta["rectangulo"]
        return float(r["oeste"]), float(r["norte"]), float(meta["paso_grados"]), filas
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _clave_comuna(nombre: str) -> str:
    return territorio.clave(nombre.replace("’", "'"))  # «O’Higgins» y «O'Higgins» son la misma comuna


@lru_cache(maxsize=1)
def _cabeceras() -> dict[str, dict[str, Any]]:
    """Comuna ▶ su ciudad cabecera (data/comunas/cabeceras.json, de scripts/precargar_cabeceras.py)."""
    from hif import config
    try:
        datos = json.loads((config.ROOT / "data" / "comunas" / "cabeceras.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {_clave_comuna(c["comuna"]): c for c in (datos.get("comunas") or {}).values()}


def _al_centro_poblado(lugar: Lugar) -> None:
    """Quien busca una comuna busca su ciudad. Nominatim da el centro del polígono, que puede quedar lejos de donde
    vive la gente: en Isla de Pascua, el medio de la isla, a 7 km de Hanga Roa («Tu cuadra» partía donde no vive nadie
    y el consultorio «más cercano» salía en Juan Fernández); en Aysén, los fiordos, a 140 km de Puerto Aysén.

    1. La cabecera de la comuna que marca OpenStreetMap (data/comunas/cabeceras.json): Hanga Roa, Puerto Aysén,
       Puerto Williams, Villa O'Higgins…
    2. Si no está, y el punto de Nominatim está a oscuras en la luz nocturna precargada (VIIRS), el píxel más brillante
       que cae dentro de la misma comuna. Si tiene luz no se toca.

    Vale para lo que Nominatim da como comuna y para lo que se llama igual que su comuna: «Isla de Pascua» le llega
    como isla (un sector), no como comuna. Una dirección o un sector con otro nombre no se mueven."""
    from hif.zona import lentes
    from hif.zona import lugar as limites  # aquí y no arriba: ese módulo importa este
    if lugar.alcance == "punto" or not lugar.comuna:
        return
    if lugar.alcance != "comuna" and _clave_comuna(lugar.nombre) != _clave_comuna(lugar.comuna):
        return
    if cabecera := _cabeceras().get(_clave_comuna(lugar.comuna)):
        lugar.lat, lugar.lon = float(cabecera["lat"]), float(cabecera["lon"])
        return
    slug = lentes.slug(lugar.comuna)
    mapa = _luz(slug)
    if not mapa:
        return
    oeste, norte, paso, filas = mapa
    x, y = int((lugar.lon - oeste) / paso), int((norte - lugar.lat) / paso)
    if 0 <= y < len(filas) and 0 <= x < len(filas[y]) and filas[y][x][3] >= OSCURO_ALFA:
        return  # tiene luz: ahí vive gente

    def centro(px: int, py: int) -> tuple[float, float]:
        return norte - (py + 0.5) * paso, oeste + (px + 0.5) * paso

    # del más brillante al menos; a igual brillo, el más cercano al punto de Nominatim
    luces = sorted(((fila[px][3], -distancia_m(lugar.lat, lugar.lon, *centro(px, py)), px, py)
                    for py, fila in enumerate(filas) for px in range(len(fila)) if fila[px][3] >= OSCURO_ALFA),
                   reverse=True)
    for _, _, px, py in luces[:CANDIDATOS_LUZ]:
        la, lo = centro(px, py)
        c = limites.comuna_en(la, lo)
        if c and (c.get("slug") == slug or lentes.slug(c.get("nombre") or "") == slug):
            lugar.lat, lugar.lon = round(la, 6), round(lo, 6)
            return


def geocodificar(texto: str) -> Lugar:
    """Texto libre (dirección, sector o comuna) ▶ `Lugar` con comuna y región.

    Un lugar relativo («Quilicura cerca del aeropuerto») se resuelve en tres pasos (`hif.zona.referencia`): se ubica
    la base con su polígono, se busca la referencia alrededor de la base y se elige el punto de búsqueda con un radio
    que la alcanza."""
    base_txt, relacion, referencia = ref.separar(texto)
    if not referencia:
        try:
            lugar = _buscar(base_txt)[0]
        except SinLugar:
            # «Alonso de Camargo con Av. Padre Hurtado, Las Condes»: Nominatim no entiende esquinas. Se busca el cruce
            # en OpenStreetMap y, si no aparece, la primera calle en la comuna (hif/zona/referencias.py lo dice).
            from hif.zona import referencias
            r = referencias.interpretar(texto)
            if not (r.esquina or r.entre):
                raise
            return referencias.ubicar(texto)
        lugar.texto = texto
        _al_centro_poblado(lugar)
        return lugar
    if not base_txt:
        if not ref.es_nombre_propio(referencia):
            raise SinLugar(f"«{texto}» puede estar en cualquier parte de Chile. Dinos la comuna o el sector: por "
                           f"ejemplo, «Quilicura, {relacion} {referencia}».")
        lugar, crudo = _buscar(referencia)  # «cerca del Estadio Nacional»: la referencia es el lugar
        nombre_ref = crudo.get("name") or referencia  # el estadio, no la avenida de su dirección
        lugar.texto, lugar.nombre, lugar.alcance = texto, f"{relacion.capitalize()} {nombre_ref}", "sector"
        lugar.radio, lugar.referencia = ref.RADIO_CERCA_M, nombre_ref
        lugar.nota = f"Buscamos a menos de {_distancia_txt(ref.RADIO_CERCA_M)} de {nombre_ref}."
        return lugar

    base, crudo = _buscar(base_txt, polygon_geojson=1, polygon_threshold=0.001)
    base.texto = texto
    if base.alcance == "punto":  # una dirección ya es el punto: la referencia no lo mueve
        return base
    elegido = _referencia_cerca(referencia, crudo, base.nombre)
    if elegido is None:
        base.nota = (f"No encontramos «{referencia}» en {base.nombre} ni en sus alrededores: buscamos en todo "
                     f"{base.nombre}.")
        return base

    centro_base, punto_ref = (base.lat, base.lon), (float(elegido["lat"]), float(elegido["lon"]))
    nombre_ref = elegido.get("name") or referencia
    centro, como = ref.punto_de_busqueda(centro_base, punto_ref, ref.poligonos(crudo.get("geojson")))
    radio = ref.radio(centro, punto_ref)
    lejos = _distancia_txt(ref.distancia_m(centro, punto_ref))
    nota = {
        "referencia": f"Buscamos a menos de {_distancia_txt(radio)} de {nombre_ref}, en {base.nombre}.",
        "borde": f"{nombre_ref} queda fuera de {base.nombre}: buscamos en el lado de {base.nombre} más cercano, a "
                 f"{lejos}, en un radio de {_distancia_txt(radio)}.",
        "medio": f"Buscamos entre {base.nombre} y {nombre_ref} (a {lejos} de cada uno), en un radio de "
                 f"{_distancia_txt(radio)}.",
    }[como]
    comuna = base.comuna if base.alcance == "comuna" and como != "medio" else _comuna_en(*centro, {})
    return Lugar(texto=texto, lat=round(centro[0], 6), lon=round(centro[1], 6), comuna=comuna or base.comuna,
                 region=base.region, region_nombre=base.region_nombre, nombre=f"{base.nombre}, {relacion} {nombre_ref}",
                 alcance="sector", radio=radio, referencia=nombre_ref, nota=nota)


# ---------- 2. norma ----------

def plan_comunal(lugar: Lugar) -> list[Dato]:
    servicios = territorio.prc(lugar.region)
    base = dict(capa="norma", responsable=f"Municipalidad de {lugar.comuna} (publica MINVU en GeoIDE)")
    if not servicios:
        return [Dato("plan_comunal.zona", etiqueta="Plan regulador comunal", certeza="sin_dato",
                     valor=f"GeoIDE no tiene planes reguladores comunales para la región de {lugar.region_nombre}.",
                     fuente="GeoIDE MINVU", url=territorio.VISOR, **base)]
    datos: list[Dato] = []
    for servicio in servicios:
        url = f"{territorio.GEOIDE}/{servicio}/MapServer"
        for r in _identify(servicio, lugar):
            a, capa = r.get("attributes") or {}, str(r.get("layerName") or "")
            if _sin_tildes(lugar.comuna).lower() not in _sin_tildes(_attr(a, "Comuna", "COMUNA") or capa).lower():
                continue
            doc = " ".join(x for x in (_attr(a, "Tipo de documento", "Tipo documento"),
                                        _attr(a, "Número de documento", "N° documento")) if x)
            fecha = _attr(a, "Fecha publicación en DO", "Fecha publicación Diario Oficial")
            origen = f"{doc}, publicado en el Diario Oficial el {fecha}" if doc and fecha else doc or "sin fecha"
            if "limite" in _sin_tildes(capa).lower():
                datos.append(Dato("plan_comunal.limite", etiqueta="Límite urbano comunal",
                                  valor=f"El lugar está dentro del límite urbano del plan regulador comunal de "
                                        f"{lugar.comuna} ({origen}).", fuente=f"GeoIDE MINVU · {servicio}",
                                  url=url, fecha=fecha, **base))
                continue
            codigo, nombre = _attr(a, "Zona", "ZONA"), _attr(a, "Nombre de zona", "NOMBRE")
            zona = nombre if codigo and codigo in nombre else " · ".join(x for x in (codigo, nombre) if x)
            partes = [f"Según el plan regulador comunal de {lugar.comuna} ({origen}), el lugar está en la zona {zona}."]
            if permitido := _attr(a, "Uso permitido", "UPERM"):
                partes.append(f"Uso permitido: {permitido}.")
            if prohibido := _attr(a, "Uso prohibido", "UPROH"):
                partes.append(f"Uso prohibido: {prohibido}.")
            datos.append(Dato("plan_comunal.zona", etiqueta="Zona del plan regulador comunal",
                              valor=" ".join(partes).replace("..", "."), fuente=f"GeoIDE MINVU · {servicio}", url=url,
                              fecha=fecha, **base,
                              advertencia="GeoIDE muestra el plan publicado. Si la comuna aprobó una modificación "
                                          "más reciente, puede no estar reflejada: confírmalo en la Dirección de Obras."))
    if any(d.clave == "plan_comunal.zona" for d in datos):
        return _con_plan_conocido(lugar, _unicos(datos))
    # Sin zona en el punto: ¿la comuna tiene una capa de plan comunal en GeoIDE?
    tiene_capa = False
    for servicio in servicios:
        capas = _get("geoide", f"{territorio.GEOIDE}/{servicio}/MapServer", {"f": "json"}).get("layers") or []
        clave = _sin_tildes(lugar.comuna).lower().replace(" ", "_")
        tiene_capa |= any(clave in _sin_tildes(c.get("name", "")).lower() for c in capas)
    texto = (f"{lugar.comuna} tiene plan regulador comunal en GeoIDE, pero este lugar queda fuera de sus zonas "
             f"(puede ser área rural o de extensión urbana): rige el plan intercomunal."
             if tiene_capa else
             f"GeoIDE no tiene un plan regulador comunal publicado para {lugar.comuna}: en el área urbana rige el "
             f"plan intercomunal o metropolitano.")
    return _con_plan_conocido(lugar, datos + [Dato(
        "plan_comunal.zona", etiqueta="Plan regulador comunal", valor=texto, certeza="sin_dato", fuente="GeoIDE MINVU",
        url=territorio.VISOR, **base, advertencia="Un plan comunal en elaboración no aparece en GeoIDE hasta que se publica.")])


def _fecha_iso(texto: str) -> str:
    """«29/09/1993» o «1993-09-29» ▶ «1993-09-29»; vacío si no se entiende."""
    if m := re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", texto or ""):
        return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    return m.group(0) if (m := re.search(r"\d{4}-\d{2}-\d{2}", texto or "")) else ""


def _con_plan_conocido(lugar: Lugar, datos: list[Dato]) -> list[Dato]:
    """Cruza GeoIDE con el registro de planes (planes.csv). Si GeoIDE muestra un decreto más viejo que el plan
    vigente, la zona baja a ≈ y se dice; si hay un plan en elaboración, se informa como ≈."""
    plan = territorio.plan_conocido(lugar.comuna)
    if plan is None:
        return datos
    fecha_plan = _fecha_es(plan.fecha)
    if plan.estado == "vigente":
        for d in datos:
            if d.clave == "plan_comunal.zona" and d.certeza == "oficial" and _fecha_iso(d.fecha) < plan.fecha:
                d.certeza = "aproximado"
                d.advertencia = (f"GeoIDE todavía muestra el plan del {d.fecha}, pero el vigente es el {plan.documento} "
                                 f"({fecha_plan}): la zona y sus normas pueden haber cambiado. Confírmalo con un "
                                 f"Certificado de Informaciones Previas.")
        datos.append(Dato("plan_comunal.vigente", capa="norma", etiqueta="Plan regulador comunal vigente",
                          valor=f"El plan regulador comunal vigente de {lugar.comuna} es la «{plan.instrumento}», "
                                f"{plan.documento}, publicado el {fecha_plan}.",
                          fuente="Diario Oficial" if "diariooficial" in plan.url else plan.responsable, url=plan.url,
                          fecha=plan.fecha, responsable=plan.responsable))
    else:
        datos.append(Dato("plan_comunal.en_elaboracion", capa="norma", etiqueta="Plan regulador en elaboración",
                          valor=f"{lugar.comuna} está elaborando un nuevo plan regulador comunal: «{plan.instrumento}» "
                                f"({plan.documento.lower()}, {fecha_plan}).", certeza="aproximado",
                          fuente=f"{plan.responsable} (sitio web)", url=plan.url, fecha=plan.fecha,
                          responsable=plan.responsable,
                          advertencia="Mientras no se apruebe y publique, no cambia lo que se puede construir. Las "
                                      "etapas de participación se anuncian en el sitio de la municipalidad."))
    return datos


_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
          "noviembre", "diciembre")


def _fecha_es(iso: str) -> str:
    a, m, d = (int(x) for x in iso.split("-"))
    return f"{d} de {_MESES[m - 1]} de {a}"


def plan_intercomunal(lugar: Lugar) -> list[Dato]:
    datos: list[Dato] = []
    for servicio in territorio.intercomunal(lugar.region):
        plan, url = territorio.nombre_plan(servicio), f"{territorio.GEOIDE}/{servicio}/MapServer"
        base = dict(capa="norma", fuente=f"GeoIDE MINVU · {plan}", url=url,
                    responsable=f"SEREMI MINVU {lugar.region_nombre}".strip())
        for r in _identify(servicio, lugar):
            a, capa = r.get("attributes") or {}, _sin_tildes(str(r.get("layerName") or "")).lower()
            if "riesgo" in capa:
                continue  # va al radar, con radio
            version = _attr(a, servicio, "PRMS", "Número de documento", "DECRETO")
            nombre = _attr(a, "NOMBRE", "Nombre de zona", "Zona", "ZONA")
            if "lu" == capa.split("_")[-1] or "limite" in capa:
                localidad = _attr(a, "LOCALIDAD", "Localidad") or lugar.comuna
                datos.append(Dato(f"plan_intercomunal.limite", etiqueta="Límite urbano",
                                  valor=f"El lugar está dentro del límite urbano «{localidad}» del {plan}.", **base))
                continue
            if "rural" in capa:
                datos.append(Dato("plan_intercomunal.rural", etiqueta="Área rural",
                                  valor=f"Según el {plan}, el lugar está en área rural: «{nombre}».", **base))
                continue
            if "resguardo" in capa:
                datos.append(Dato("plan_intercomunal.resguardo", etiqueta="Área de resguardo",
                                  valor=f"Según el {plan}, el lugar está en un área de resguardo: «{nombre}».", **base))
                continue
            partes = [f"Según el {plan}{f' ({version})' if version else ''}, el lugar está en «{nombre}»."]
            for etiqueta, claves in (("Uso preferente", ("UPREF",)), ("Usos permitidos", ("UPERM", "Uso permitido")),
                                     ("Usos prohibidos", ("UPROH", "Uso prohibido")), ("Normas", ("NORMA",))):
                if valor := _attr(a, *claves):
                    partes.append(f"{etiqueta}: {valor.rstrip('.')}.")
            datos.append(Dato("plan_intercomunal.uso_suelo", etiqueta="Uso de suelo", valor=" ".join(partes), **base,
                              extra={"documento": _attr(a, "URL")}))
    datos = _unicos(datos)
    if not datos:
        nombres = ", ".join(territorio.nombre_plan(s) for s in territorio.intercomunal(lugar.region))
        datos.append(Dato("plan_intercomunal.uso_suelo", capa="norma", etiqueta="Plan intercomunal",
                          certeza="sin_dato", fuente="GeoIDE MINVU", url=territorio.VISOR,
                          valor=(f"El lugar no cae en ninguna zona del {nombres}." if nombres else
                                 f"GeoIDE no tiene un plan intercomunal para la región de {lugar.region_nombre}.")))
    return datos


# ---------- 3. construcción (INE) ----------

def permisos(lugar: Lugar) -> list[Dato]:
    nombres = sorted({lugar.comuna.upper(), _sin_tildes(lugar.comuna).upper()})
    donde = "GLOSA_COMU IN (" + ",".join("'" + n.replace("'", "''") + "'" for n in nombres) + ")"
    estadisticas = '[{"statisticType":"count","onStatisticField":"FID","outStatisticFieldName":"permisos"},' \
                   '{"statisticType":"sum","onStatisticField":"CANTIDAD_U","outStatisticFieldName":"viviendas"},' \
                   '{"statisticType":"max","onStatisticField":"NUM_PISOS","outStatisticFieldName":"pisos_max"}]'
    filas = _get("ine", f"{INE}/query", {"where": donde, "outStatistics": estadisticas,
                                         "groupByFieldsForStatistics": "AÑO", "f": "json"}).get("features") or []
    base = dict(capa="construccion", fuente="INE · Permisos de edificación 2022–2023", url=INE, certeza="aproximado",
                responsable="Instituto Nacional de Estadísticas (INE)",
                advertencia="Datos del INE de 2022 y 2023, leídos de un servicio ArcGIS publicado por terceros. "
                            "No incluye permisos de 2024 en adelante: pídelos a la Dirección de Obras.")
    datos: list[Dato] = []
    serie = sorted(((f["attributes"] or {}) for f in filas), key=lambda a: a.get("AÑO") or 0)
    for a in serie:
        ano = a.get("AÑO")
        datos.append(Dato(f"permisos_comuna.{ano}", etiqueta=f"Permisos {ano} en la comuna", fecha=str(ano), **base,
                          valor=f"En {ano} el INE registró {_miles(a.get('permisos') or 0)} permisos de edificación "
                                f"en {lugar.comuna}, con {_miles(a.get('viviendas') or 0)} unidades y edificios de hasta "
                                f"{a.get('pisos_max') or '?'} pisos.",
                          extra={"ano": ano, "permisos": a.get("permisos"), "viviendas": a.get("viviendas"),
                                 "pisos_max": a.get("pisos_max")}))
    if not datos:
        datos.append(Dato("permisos_comuna.0", etiqueta="Permisos en la comuna", certeza="sin_dato",
                          valor=f"El servicio del INE no trae permisos de edificación de {lugar.comuna} en 2022–2023.",
                          **{k: v for k, v in base.items() if k != "certeza"}))
    # En el radio: con geometría, para el mapa.
    radio = lugar.radio_m
    cercanos = _consulta(INE, lugar, radio, "ine", returnGeometry="true", resultRecordCount=300,
                         outFields="AÑO,CANTIDAD_U,GLOSA_DEST,USO_DESTIN,NUM_PISOS,SUPERFICIE")
    if cercanos:
        attrs = [f.get("attributes") or {} for f in cercanos]
        unidades = sum(a.get("CANTIDAD_U") or 0 for a in attrs)
        mayor = max(attrs, key=lambda a: a.get("CANTIDAD_U") or 0)
        pisos = max(a.get("NUM_PISOS") or 0 for a in attrs)
        puntos = [{"lat": f["geometry"]["y"], "lon": f["geometry"]["x"], "tipo": "permiso",
                   "peso": (f.get("attributes") or {}).get("CANTIDAD_U") or 1,
                   "etiqueta": f"{(f.get('attributes') or {}).get('AÑO')} · {(f.get('attributes') or {}).get('GLOSA_DEST')}"
                               f" · {(f.get('attributes') or {}).get('CANTIDAD_U')} unidades · "
                               f"{(f.get('attributes') or {}).get('NUM_PISOS')} pisos"}
                  for f in cercanos if f.get("geometry")]
        datos.append(Dato("permisos_radio.total", etiqueta=f"Permisos a menos de {_distancia_txt(radio)}", **base,
                          valor=f"A menos de {_distancia_txt(radio)} del lugar, el INE registró {len(attrs)} permisos de "
                                f"edificación en 2022 y 2023, con {_miles(unidades)} unidades en total y hasta {pisos} "
                                f"pisos. El más grande: {_miles(mayor.get('CANTIDAD_U') or 0)} unidades "
                                f"({_limpio(mayor.get('GLOSA_DEST')).lower()}, {mayor.get('NUM_PISOS')} pisos, "
                                f"{mayor.get('AÑO')}).", puntos=puntos))
    else:
        datos.append(Dato("permisos_radio.total", etiqueta=f"Permisos a menos de {_distancia_txt(radio)}", **base,
                          valor=f"El INE no registró permisos de edificación a menos de {_distancia_txt(radio)} del "
                                f"lugar en 2022 y 2023."))
    return datos


# ---------- 4. entorno: patrimonio y áreas verdes ----------

def patrimonio(lugar: Lugar) -> list[Dato]:
    servicio, capas = territorio.PATRIMONIO
    url, radio = f"{territorio.GEOIDE}/{servicio}/MapServer", lugar.radio_m
    nombres: list[str] = []
    for capa in capas:
        for f in _consulta(f"{url}/{capa}", lugar, radio, "geoide", resultRecordCount=20):
            a = f.get("attributes") or {}
            nombre = _attr(a, "NOMBRE", "Nombre", "Nombre de zona", "ZONA", "Zona")
            nombres.append(f"{'zona' if capa == 1 else 'inmueble'} «{nombre}»" if nombre else
                           ("una zona" if capa == 1 else "un inmueble") + " sin nombre")
    base = dict(capa="entorno", etiqueta="Patrimonio en los planes reguladores", fuente="GeoIDE MINVU · Patrimonio",
                url=url, responsable="Municipalidad (planes reguladores) · MINVU",
                advertencia="Incluye inmuebles y zonas de conservación histórica de los planes reguladores. "
                            "Los monumentos nacionales y zonas típicas los declara el Consejo de Monumentos Nacionales.")
    if nombres:
        return [Dato("patrimonio.cercano", valor=f"A menos de {_distancia_txt(radio)} hay {len(nombres)} elementos de "
                                                 f"conservación histórica: {', '.join(nombres[:6])}.", **base)]
    return [Dato("patrimonio.cercano", valor=f"GeoIDE no registra inmuebles ni zonas de conservación histórica a menos "
                                             f"de {_distancia_txt(radio)} del lugar.", **base)]


# ---------- 5. alertas: riesgo y relaves (datos oficiales del radar) ----------

# Las cuatro clases de área de riesgo de la OGUC (art. 2.1.17), más incendios. El orden importa: un área «de
# inundación por quebradas» es inundación (lo dice el plan), una «quebrada» sola es remoción (aluvión). Lo que no
# calza queda sin tema: sale en la ficha, pero no enciende un tema del radar que el plan no dice.
_TEMAS_RIESGO = (
    ("incendios", r"incend"),
    ("tsunami", r"tsunami|maremoto"),
    ("volcanico", r"volcan|lava|lahar|piroclast|falla geol"),
    ("inundacion", r"inund|anegamiento|\bcauces?\b|\bnapas?\b|\brios?\b|\besteros?\b|\blecho"),
    ("remocion", r"remocion|aluvi|desliz|rodado|avalancha|erosion|ladera|quebrada|derrumbe"),
    ("industrial", r"antropic|peligros|industri|intervencion humana|relleno|vertedero"),
)


def _tema_riesgo(texto: str) -> str:
    t = _sin_tildes(texto).lower()
    return next((tema for tema, patron in _TEMAS_RIESGO if re.search(patron, t)), "")


def riesgo(lugar: Lugar) -> list[Dato]:
    servicio, capas = territorio.RIESGO
    url = f"{territorio.GEOIDE}/{servicio}/MapServer"
    cerca: dict[str, dict[str, Any]] = {}
    dentro: set[str] = set()
    for capa in capas:
        for f in _consulta(f"{url}/{capa}", lugar, RADIO_RIESGO_M, "geoide", resultRecordCount=20):
            a = f.get("attributes") or {}
            nombre = _attr(a, "NOMBRE", "Nombre", "ZONA")
            if nombre:
                cerca.setdefault(nombre, {"norma": _attr(a, "UPERM", "NORMA"), "cat": _attr(a, "CAT")})
        for f in _consulta(f"{url}/{capa}", lugar, 0, "geoide", resultRecordCount=20):
            if nombre := _attr(f.get("attributes") or {}, "NOMBRE", "Nombre", "ZONA"):
                dentro.add(nombre)
    base = dict(capa="alertas", fuente="GeoIDE MINVU · Áreas de riesgo de los planes reguladores", url=url,
                responsable="MINVU · municipios y SEREMI MINVU (planes reguladores)")
    if not cerca:
        return [Dato("riesgo.cercano", etiqueta="Áreas de riesgo", **base,
                     valor=f"Los planes reguladores publicados en GeoIDE no definen áreas de riesgo a menos de "
                           f"{_distancia_txt(RADIO_RIESGO_M)} del lugar.",
                     advertencia="Que no haya un área de riesgo en el plan no significa que no haya riesgo.")]
    datos = []
    orden = sorted(cerca.items(), key=lambda kv: kv[0] not in dentro)[:MAX_RIESGOS]
    for i, (nombre, info) in enumerate(orden):
        donde = "El lugar está DENTRO de" if nombre in dentro else \
            f"A menos de {_distancia_txt(RADIO_RIESGO_M)} del lugar hay"
        categoria = f" (categoría: {info['cat'].lower()})" if info["cat"] else ""
        norma = f" Norma: {info['norma'].rstrip('.')}." if info["norma"] else ""
        datos.append(Dato(f"riesgo.area_{i + 1}", etiqueta="Área de riesgo" + (" · tu lugar" if nombre in dentro else ""),
                          tema=_tema_riesgo(nombre + " " + info["cat"]), extra={"hallazgo": True}, **base,
                          valor=f"{donde} un área de riesgo definida en los planes reguladores: «{nombre}»{categoria}."
                                f"{norma}"))
    return datos


def relaves(lugar: Lugar) -> list[Dato]:
    filas = _consulta(RELAVES, lugar, RADIO_RELAVES_M, "sernageomin", resultRecordCount=50)
    base = dict(capa="alertas", tema="relaves", fuente="Sernageomin · Catastro de depósitos de relaves 2026",
                url=RELAVES, responsable="Servicio Nacional de Geología y Minería (Sernageomin)")
    if not filas:
        return [Dato("relaves.cercanos", etiqueta="Relaves mineros", **base,
                     valor=f"El catastro 2026 de Sernageomin no registra depósitos de relaves a menos de "
                           f"{_distancia_txt(RADIO_RELAVES_M)} del lugar.")]
    depositos = []
    for f in filas:
        a = f.get("attributes") or {}
        lat, lon = a.get("LATITUD"), a.get("LONGITUD")
        geo = f.get("geometry") or {}
        lat, lon = (geo.get("y"), geo.get("x")) if geo else (lat, lon)
        d = distancia_m(lugar.lat, lugar.lon, float(lat), float(lon)) if lat and lon else None
        depositos.append((d if d is not None else 1e9, a, lat, lon))
    depositos.sort(key=lambda x: x[0])
    descripciones, puntos = [], []
    for d, a, lat, lon in depositos[:5]:
        estado = _limpio(a.get("ESTADO_INSTALACION_2026")).lower() or "estado sin informar"
        texto = (f"{_limpio(a.get('NOMBRE_INSTALACION')).lower()} de la faena «{_limpio(a.get('NOMBRE_FAENA'))}» en "
                 f"{_limpio(a.get('COMUNA'))} ({_limpio(a.get('RECURSO')).lower()}, {estado}"
                 f"{', a ' + _distancia_txt(d) if d < 1e9 else ''})")
        descripciones.append(texto)
        if lat and lon:
            puntos.append({"lat": float(lat), "lon": float(lon), "tipo": "relave", "etiqueta": texto, "peso": 1})
    return [Dato("relaves.cercanos", etiqueta="Relaves mineros", puntos=puntos, extra={"hallazgo": True}, **base,
                 valor=f"A menos de {_distancia_txt(RADIO_RELAVES_M)} hay {len(filas)} depósito"
                       f"{'s' if len(filas) != 1 else ''} de relaves en el catastro 2026 de Sernageomin. "
                       f"El más cercano: {descripciones[0]}." +
                       (f" Otros: {'; '.join(descripciones[1:])}." if len(descripciones) > 1 else ""))]


# ---------- registro ----------

@dataclass(frozen=True)
class Recolector:
    id: str
    nombre: str  # lo que ve la persona mientras se consulta
    funcion: Callable[[Lugar], list[Dato]]


def _de_peritaje(nombre: str) -> Callable[[Lugar], list[Dato]]:
    """Recolectores de `hif.zona.peritaje`: se buscan al llamarlos (peritaje importa este módulo)."""
    def llamar(lugar: Lugar) -> list[Dato]:
        from hif.zona import peritaje
        return getattr(peritaje, nombre)(lugar)
    llamar.__name__ = nombre
    return llamar


def aereo(lugar: Lugar) -> list[Dato]:
    """Aeródromos, helipuertos y aerovías de la DGAC. `hif.zona.aereo` importa este módulo: se busca al llamarlo."""
    from hif.zona import aereo as modulo
    return modulo.datos(lugar)


def mineria(lugar: Lugar) -> list[Dato]:
    """Instalaciones, pasivos y exploración de Sernageomin (`hif.zona.mineria`, que importa este módulo)."""
    from hif.zona import mineria as modulo
    return modulo.datos(lugar)


RECOLECTORES = (
    Recolector("plan_comunal", "Plan regulador comunal (GeoIDE MINVU)", plan_comunal),
    Recolector("plan_intercomunal", "Plan intercomunal (GeoIDE MINVU)", plan_intercomunal),
    Recolector("permisos", "Permisos de edificación (INE)", permisos),
    Recolector("patrimonio", "Patrimonio (GeoIDE MINVU)", patrimonio),
    Recolector("riesgo", "Áreas de riesgo (GeoIDE MINVU)", riesgo),
    Recolector("relaves", "Relaves mineros (Sernageomin)", relaves),
    Recolector("mineria", "Minería: instalaciones, pasivos y exploración SIGEX (Sernageomin)", mineria),
    Recolector("tsunami", "Tsunami (SENAPRED · SHOA)", _de_peritaje("tsunami")),
    Recolector("volcan", "Peligro volcánico (SENAPRED · Sernageomin)", _de_peritaje("volcan")),
    Recolector("quebradas", "Quebradas y cauces cercanos (OpenStreetMap)", _de_peritaje("quebradas")),
    Recolector("agua", "Agua: escasez, acuíferos y sanitaria (DGA · SISS · DOH)", _de_peritaje("agua")),
    Recolector("contaminacion", "Zona saturada y ruido (MMA · SMA)", _de_peritaje("contaminacion")),
    Recolector("aereo", "Aeródromos, helipuertos y rutas aéreas (DGAC)", aereo),
    Recolector("emisiones", "Emisiones industriales (RETC · MMA)", _de_peritaje("emisiones")),
    Recolector("servicios", "Colegios, salud y Carabineros (MINEDUC · MINSAL · Carabineros)",
               _de_peritaje("servicios")),
    Recolector("comuna", "La comuna: Censo 2024, CEAD, SINIM, ICVU, norma lumínica e índice comparativo",
               _de_peritaje("comuna")),
)


def sin_fuente(datos: list[Dato]) -> bool:
    return all(d.certeza == "sin_dato" for d in datos)


def nombre_servicio(exc: Exception) -> str:
    return getattr(exc, "service", "") or re.sub(r"Error$", "", type(exc).__name__)
