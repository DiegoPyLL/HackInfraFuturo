"""«Tu cuadra»: lo que hay alrededor de un punto exacto del mapa, no de toda la comuna.

    resumen(lat, lon, radio_m)  → población del Censo 2024 por manzana, proyectos, salud, Carabineros y plazas
                                  dentro del radio, cada cifra con su fuente y su certeza.

La población sale de la cartografía censal por manzana del Censo 2024 (INE), consultada en vivo y sin llave en el
servicio que publica Esri Chile; cada respuesta queda guardada en `data/cache/cuadra/` (el censo no cambia). Entra una
manzana si su centro cae dentro del radio. Los proyectos y los servicios salen de lo precargado en `data/lentes/`.

Reglas de siempre: sin dato no hay número. Si el INE no responde, la población va como «sin dato» con el motivo y lo
demás se entrega igual. El INE publica estas cifras agregadas por manzana, bajo secreto estadístico: aquí solo se
suman y nunca se muestra una persona ni un hogar.
"""

from __future__ import annotations

import json
import logging
import math
from functools import lru_cache
from pathlib import Path
from typing import Any

from hif import config
from hif.zona import geo, territorio
from hif.zona.recolectar import distancia_m

log = logging.getLogger(__name__)

INE_MANZANAS = "https://services.arcgis.com/r7t1P5pnkoOLRdhr/arcgis/rest/services/Microdatos_Censo_2024/FeatureServer/0"
INE = {"fuente": "INE · Censo 2024, cartografía por manzana", "url": "https://censo2024.ine.gob.cl/resultados/",
       "responsable": "Instituto Nacional de Estadísticas (INE)", "fecha": "2024"}
CACHE = config.ROOT / "data" / "cache" / "cuadra"
LIMITES = config.ROOT / "data" / "comunas" / "limites"

RADIO_MINIMO, RADIO_MAXIMO, RADIO_POR_DEFECTO = 100, 1500, 500
PAGINA = 1000

SUMAS = {"personas": "n_per", "hogares": "n_hog", "viviendas": "n_vp", "ninos_0_5": "n_edad_0_5",
         "escolares_6_13": "n_edad_6_13", "escolares_14_17": "n_edad_14_17", "mayores_60": "n_edad_60_mas",
         "ocupados": "n_ocupado", "en_auto": "n_transporte_auto", "en_publico": "n_transporte_publico",
         "a_pie": "n_transporte_camina", "en_bici": "n_transporte_bicicleta", "en_moto": "n_transporte_motocicleta",
         "deptos": "n_tipo_viv_depto", "casas": "n_tipo_viv_casa"}
TRASLADOS = (("en_publico", "transporte público"), ("en_auto", "auto"), ("a_pie", "a pie"), ("en_bici", "bicicleta o scooter"),
             ("en_moto", "moto"))
ESTADOS = {"aprobado": "aprobados", "en_tramite": "en trámite", "sancionado": "con sanción", "fiscalizado": "fiscalizados"}


class SinServicio(RuntimeError):
    """El servicio del INE no respondió o respondió con error."""


def _miles(n: float, decimales: int = 0) -> str:
    texto = f"{n:,.{decimales}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return texto


def _distancia(m: float) -> str:
    if m < 1000:
        return f"{_miles(round(m / 10) * 10)} m"
    km = round(m / 1000, 1)
    return f"{_miles(km, 0 if km.is_integer() else 1)} km"


def validar(lat: Any, lon: Any, radio: Any = None) -> tuple[float, float, int]:
    """(lat, lon, radio) limpios, o `ValueError` con un mensaje para la persona. Solo Chile."""
    try:
        la, lo = float(lat), float(lon)
    except (TypeError, ValueError):
        raise ValueError("Falta lat y lon (el punto del mapa).") from None
    if not (math.isfinite(la) and math.isfinite(lo)) or not (-57 <= la <= -17 and -110 <= lo <= -66):
        raise ValueError("El punto queda fuera de Chile.")
    try:
        r = int(float(radio)) if radio not in (None, "") else RADIO_POR_DEFECTO
    except (TypeError, ValueError):
        r = RADIO_POR_DEFECTO
    return la, lo, max(RADIO_MINIMO, min(RADIO_MAXIMO, r))


# ---------- la comuna del punto ----------

@lru_cache(maxsize=1)
def _comunas() -> tuple[tuple[tuple[float, float, float, float], dict[str, str], list[list[list[geo.Punto]]]], ...]:
    """(caja, propiedades, polígonos) de cada comuna de `data/comunas/limites/`. Coordenadas en grados."""
    salida = []
    for ruta in sorted(LIMITES.glob("*.geojson")) if LIMITES.is_dir() else []:
        for f in json.loads(ruta.read_text(encoding="utf-8")).get("features") or []:
            g = f.get("geometry") or {}
            poligonos = [g["coordinates"]] if g.get("type") == "Polygon" else g.get("coordinates") or []
            partes = [[[(float(x), float(y)) for x, y, *_ in anillo] for anillo in p] for p in poligonos]
            if partes:
                salida.append((geo.caja(pt for p in partes for pt in p[0]), f.get("properties") or {}, partes))
    return tuple(salida)


def comuna_de(lat: float, lon: float) -> dict[str, str] | None:
    """{cut, comuna, region} de la comuna que contiene el punto, o None (mar, o falta `data/comunas/limites/`)."""
    for (oeste, sur, este, norte), props, partes in _comunas():
        if oeste <= lon <= este and sur <= lat <= norte and any(geo.en_poligono(lon, lat, p) for p in partes):
            return {"cut": str(props.get("cut") or ""), "comuna": str(props.get("comuna") or ""),
                    "region": str(props.get("region") or "")}
    return None


def comunas_cerca(lat: float, lon: float, radio_m: float) -> list[str]:
    """Nombres de las comunas que el círculo puede tocar (por caja: de más, nunca de menos), la del punto primero."""
    oeste, sur, este, norte = geo.Plano(lat, lon).caja(radio_m)
    propia = comuna_de(lat, lon)
    nombres = [propia["comuna"]] if propia else []
    for (o, s, e, n), props, _ in _comunas():
        nombre = str(props.get("comuna") or "")
        if nombre and nombre not in nombres and o <= este and e >= oeste and s <= norte and n >= sur:
            nombres.append(nombre)
    return nombres


# ---------- manzanas del Censo 2024 ----------

def _get(url: str, params: dict[str, Any]) -> Any:
    """Los tests reemplazan esta función: nada de aquí sale a la red en la suite."""
    from hif.zona import recolectar
    return recolectar._get("ine", url, params)


def _ruta_cache(lat: float, lon: float, radio_m: int) -> Path:
    return CACHE / "manzanas" / f"{lat:.4f}_{lon:.4f}_{radio_m}.json"


def _numero(valor: Any) -> int | None:
    return int(valor) if isinstance(valor, (int, float)) and valor >= 0 else None


def _pedir_manzanas(lat: float, lon: float, radio_m: int) -> list[dict[str, Any]]:
    oeste, sur, este, norte = geo.Plano(lat, lon).caja(radio_m)
    filas: list[dict[str, Any]] = []
    for pagina in range(8):  # como mucho 8.000 manzanas: un radio de 1,5 km en el centro de Santiago trae ~1.500
        datos = _get(f"{INE_MANZANAS}/query", {
            "geometry": f"{oeste},{sur},{este},{norte}", "geometryType": "esriGeometryEnvelope", "inSR": 4326,
            "outSR": 4326, "spatialRel": "esriSpatialRelIntersects", "returnGeometry": "true", "geometryPrecision": 6,
            "outFields": ",".join(["MANZENT", "NOM_COMUNA", *SUMAS.values()]), "orderByFields": "MANZENT",
            "resultOffset": pagina * PAGINA, "resultRecordCount": PAGINA, "f": "json"})
        tanda = datos.get("features") or []
        filas += tanda
        if not datos.get("exceededTransferLimit") or not tanda:
            break
    plano = geo.Plano(lat, lon)
    salida = []
    for f in filas:
        a = f.get("attributes") or {}
        anillos = [[(float(x), float(y)) for x, y, *_ in anillo] for anillo in (f.get("geometry") or {}).get("rings") or []
                   if len(anillo) >= 4]
        if not anillos:
            continue
        mayor = max(anillos, key=lambda r: abs(geo.area_anillo([plano.a_metros(x, y) for x, y in r])))
        cx, cy = geo.centro([plano.a_metros(x, y) for x, y in mayor])
        clon, clat = plano.a_grados(cx, cy)
        salida.append({"id": str(a.get("MANZENT") or ""), "comuna": str(a.get("NOM_COMUNA") or ""),
                       "centro": [round(clon, 6), round(clat, 6)], "anillos": anillos,
                       **{clave: _numero(a.get(campo)) for clave, campo in SUMAS.items()}})
    return salida


def manzanas(lat: float, lon: float, radio_m: int) -> list[dict[str, Any]]:
    """Manzanas del Censo 2024 cuyo centro cae dentro del radio. Lanza `SinServicio` si el INE no responde."""
    ruta = _ruta_cache(lat, lon, radio_m)
    if ruta.is_file():
        try:
            todas = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            todas = None
    else:
        todas = None
    if todas is None:
        try:  # centro redondeado como el nombre del archivo, y 20 m de margen: sirve a cualquier punto de esa celda
            todas = _pedir_manzanas(round(lat, 4), round(lon, 4), radio_m + 20)
        except Exception as exc:  # noqa: BLE001  (httpx, ServiceError, JSON roto: todo es «el INE no respondió»)
            raise SinServicio(str(exc)[:200]) from exc
        try:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            temporal = ruta.with_suffix(".tmp")
            temporal.write_text(json.dumps(todas, ensure_ascii=False), encoding="utf-8")
            temporal.replace(ruta)
        except OSError:  # disco de solo lectura (servidor): se sigue sin caché
            log.warning("No se pudo guardar la caché de manzanas en %s", ruta)
    return [m for m in todas if distancia_m(lat, lon, m["centro"][1], m["centro"][0]) <= radio_m]


def sumar(lista: list[dict[str, Any]]) -> dict[str, int]:
    """Suma de cada variable sobre las manzanas (una manzana sin dato publicado suma cero)."""
    return {clave: sum(m.get(clave) or 0 for m in lista) for clave in SUMAS}


def _dato(clave: str, etiqueta: str, valor: str, *, detalle: str = "", certeza: str = "oficial",
          fuente: dict[str, str] | None = None, nota: str = "") -> dict[str, str]:
    f = fuente or {}
    return {"clave": clave, "etiqueta": etiqueta, "valor": valor, "detalle": detalle, "certeza": certeza,
            "fuente": f.get("fuente", ""), "url": f.get("url", ""), "fecha": f.get("fecha", ""), "nota": nota}


def poblacion(lat: float, lon: float, radio_m: int) -> dict[str, Any]:
    """La gente que vive dentro del radio: totales, datos para mostrar y las manzanas para pintar en el globo."""
    try:
        lista = manzanas(lat, lon, radio_m)
    except SinServicio as exc:
        return {"certeza": "sin_dato", "totales": None, "manzanas": [], "motivo": str(exc),
                "datos": [_dato("poblacion", "Personas que viven aquí", "Sin dato ahora", certeza="sin_dato", fuente=INE,
                                detalle="El servicio de manzanas del Censo 2024 no respondió. Prueba de nuevo en un rato.")]}
    t = sumar(lista)
    con_dato = [m for m in lista if m.get("personas") is not None]
    if not con_dato or not t["personas"]:
        return {"certeza": "oficial", "totales": t, "manzanas": lista, "motivo": "",
                "datos": [_dato("poblacion", "Personas que viven aquí", "0", fuente=INE,
                                detalle=f"El Censo 2024 no registra personas en las manzanas a menos de "
                                        f"{_distancia(radio_m)} de este punto (zona sin viviendas, rural o sin manzanas).")]}
    por_hogar = t["personas"] / t["hogares"] if t["hogares"] else None
    escolares = t["escolares_6_13"] + t["escolares_14_17"]
    datos = [_dato("poblacion", "Personas que viven aquí", _miles(t["personas"]), fuente=INE,
                   detalle=f"en {_miles(t['viviendas'])} viviendas y {_miles(t['hogares'])} hogares, sumando las "
                           f"{_miles(len(con_dato))} manzanas con centro a menos de {_distancia(radio_m)}"),
             _dato("edades", "Niños, escolares y personas mayores",
                   f"{_miles(t['ninos_0_5'])} · {_miles(escolares)} · {_miles(t['mayores_60'])}", fuente=INE,
                   detalle="de 0 a 5 años · de 6 a 17 años · de 60 años o más")]
    if t["viviendas"]:
        datos.append(_dato("viviendas", "Departamentos entre las viviendas",
                           f"{_miles(100 * t['deptos'] / t['viviendas'])} %", fuente=INE,
                           detalle=f"{_miles(t['deptos'])} departamentos y {_miles(t['casas'])} casas"))
    viajan = sum(t[k] for k, _ in TRASLADOS)
    if viajan:
        orden = sorted(TRASLADOS, key=lambda par: -t[par[0]])
        datos.append(_dato("traslados", "Cómo van a trabajar",
                           " · ".join(f"{_miles(100 * t[k] / viajan)} % {nombre}" for k, nombre in orden if t[k]),
                           fuente=INE, detalle=f"de las {_miles(viajan)} personas ocupadas que declararon cómo se trasladan"))
    return {"certeza": "oficial", "totales": {**t, "personas_por_hogar": por_hogar}, "manzanas": lista, "motivo": "",
            "datos": datos}


# ---------- lo precargado alrededor del punto ----------

def _precargas(nombres: list[str]) -> list[str]:
    from hif.zona import lentes
    return [s for s in dict.fromkeys(territorio.clave(n) for n in nombres) if (lentes.DATOS / s).is_dir()]


def proyectos(lat: float, lon: float, radio_m: int, slugs: list[str]) -> dict[str, Any]:
    """Proyectos del SEIA e instalaciones fiscalizadas por la SMA con coordenadas propias (✔) dentro del radio."""
    from hif.zona import herramientas
    vistos: dict[str, dict[str, Any]] = {}
    fecha = ""
    for slug in slugs:
        precarga = (herramientas._leer(slug, "resumen.json") or {})
        fecha = fecha or str(precarga.get("generado") or "")
        for f in herramientas._features(slug, "proyectos.geojson"):
            p = herramientas._proyecto(f, slug, str(precarga.get("generado") or ""))
            if p is None or p["certeza"] != "✔" or p.get("lat") is None or p["id"] in vistos:
                continue
            d = distancia_m(lat, lon, p["lat"], p["lon"])
            if d <= radio_m:
                vistos[p["id"]] = {**{k: p.get(k) for k in ("id", "nombre", "titular", "estado", "fecha", "url", "lat",
                                                             "lon", "fuente", "tipologia", "procedimientos", "tipo",
                                                             "multa_uta")},
                                   "distancia_m": round(d)}
    lista = sorted(vistos.values(), key=lambda p: p["distancia_m"])
    por_estado = {e: sum(1 for p in lista if p["estado"] == e) for e in ESTADOS}
    return {"total": len(lista), "por_estado": por_estado, "lista": lista[:12], "fecha": fecha}


# Lo «más cercano» se busca hasta aquí. La precarga de una comuna trae también lo de sus vecinas, y en una isla la
# vecina puede estar al otro lado del mar: en Isla de Pascua, que no tiene consultorio en el registro del MINSAL,
# salía el CESFAM de Juan Fernández «a 3.003,8 km».
CERCANO_MAX_M = 100_000


def _cercano(features: list[dict[str, Any]], lat: float, lon: float, filtro=None,
             maximo: float = CERCANO_MAX_M) -> tuple[float, dict[str, Any]] | None:
    mejor: tuple[float, dict[str, Any]] | None = None
    for f in features:
        g = f.get("geometry") or {}
        p = f.get("properties") or {}
        if g.get("type") != "Point" or (filtro and not filtro(p)):
            continue
        x, y = g["coordinates"][:2]
        d = distancia_m(lat, lon, y, x)
        if d <= maximo and (mejor is None or d < mejor[0]):
            mejor = (d, {**p, "lat": y, "lon": x})
    return mejor


def servicios(lat: float, lon: float, radio_m: int, slugs: list[str], personas: int | None) -> dict[str, Any]:
    """Salud, Carabineros y plazas alrededor del punto, de lo precargado en la comuna y sus vecinas."""
    from hif.zona import herramientas
    datos: list[dict[str, str]] = []
    puntos: list[dict[str, Any]] = []
    salud: list[dict[str, Any]] = []
    comisarias: list[dict[str, Any]] = []
    verdes: dict[str, dict[str, Any]] = {}
    fuente_salud = fuente_verdes = None
    for slug in slugs:
        s = herramientas._leer(slug, "salud.geojson") or {}
        salud += s.get("features") or []
        fuente_salud = fuente_salud or (s.get("fuente") if isinstance(s.get("fuente"), dict) else None)
        comisarias += (herramientas._leer(slug, "comisarias.geojson") or {}).get("features") or []
        v = herramientas._leer(slug, "areas_verdes.geojson") or {}
        fuente_verdes = fuente_verdes or (v.get("metadata") if isinstance(v.get("metadata"), dict) else None)
        for f in v.get("features") or []:
            p = f.get("properties") or {}
            if p.get("lat") is not None:
                verdes[str(p.get("osm_id") or f"{p.get('lat')},{p.get('lon')}")] = p
    base_salud = {"fuente": (fuente_salud or {}).get("fuente") or "MINSAL · Establecimientos de salud",
                  "url": (fuente_salud or {}).get("url", ""), "fecha": (fuente_salud or {}).get("fecha", "")}
    for clave, etiqueta, filtro in (
            ("aps", "Consultorio más cercano", lambda p: p.get("categoria") == "aps"),
            ("urgencia", "Urgencia más cercana", lambda p: p.get("categoria") == "urgencia" or p.get("urgencia") is True),
            ("hospital", "Hospital más cercano", lambda p: p.get("categoria") == "hospital")):
        c = _cercano(salud, lat, lon, filtro)
        if c:
            d, p = c
            datos.append(_dato(f"salud.{clave}", etiqueta, f"a {_distancia(d)}", fuente=base_salud,
                               detalle=f"{p.get('nombre')} · {p.get('prestador') or p.get('tipo') or ''}".strip(" ·"),
                               nota="Distancia en línea recta, no por calle."))
            puntos.append({"lat": p["lat"], "lon": p["lon"], "tipo": "salud", "nombre": p.get("nombre") or etiqueta})
        elif salud:
            otro = _cercano(salud, lat, lon)
            datos.append(_dato(f"salud.{clave}", etiqueta, "Ninguno cerca", certeza="sin_dato", fuente=base_salud,
                               detalle=f"El registro del MINSAL no tiene uno a menos de {_distancia(CERCANO_MAX_M)}."
                                       + (f" El establecimiento de salud más cercano es {otro[1].get('nombre')}, "
                                          f"a {_distancia(otro[0])}."
                                          if otro else "")))
    c = _cercano(comisarias, lat, lon, lambda p: p.get("institucion", "").startswith("Carabineros"))
    if c:
        d, p = c
        datos.append(_dato("carabineros", "Cuartel de Carabineros más cercano", f"a {_distancia(d)}", certeza="aproximado",
                           fuente={"fuente": p.get("fuente") or "Carabineros de Chile · Cuarteles", "url": "", "fecha": ""},
                           detalle=f"{p.get('nombre')} ({p.get('tipo_unidad') or 'cuartel'})",
                           nota="Distancia en línea recta. Emergencias: 133."))
        puntos.append({"lat": p["lat"], "lon": p["lon"], "tipo": "comisaria", "nombre": p.get("nombre") or "Carabineros"})
    adentro = [p for p in verdes.values() if distancia_m(lat, lon, float(p["lat"]), float(p["lon"])) <= radio_m]
    m2 = sum(float(p.get("superficie_m2") or 0) for p in adentro)
    base_verdes = {"fuente": (fuente_verdes or {}).get("fuente") or "OpenStreetMap · plazas y parques",
                   "url": (fuente_verdes or {}).get("url", ""), "fecha": (fuente_verdes or {}).get("fecha", "")}
    if verdes:
        por_persona = m2 / personas if personas else None
        datos.append(_dato("areas_verdes", "Plazas y parques", f"{_miles(m2)} m²", certeza="aproximado", fuente=base_verdes,
                           detalle=(f"en {_miles(len(adentro))} plazas o parques con centro a menos de {_distancia(radio_m)}"
                                    + (f": {_miles(por_persona, 1)} m² por persona que vive aquí" if por_persona is not None else "")),
                           nota="Lo que está dibujado en OpenStreetMap; puede faltar o sobrar una plaza."))
    return {"datos": datos, "puntos": puntos, "verde_m2": m2 if verdes else None}


def resumen(lat: float, lon: float, radio_m: int = RADIO_POR_DEFECTO) -> dict[str, Any]:
    """Todo lo de «Tu cuadra» para un punto y un radio."""
    comuna = comuna_de(lat, lon)
    slugs = _precargas(comunas_cerca(lat, lon, radio_m + 2000))
    gente = poblacion(lat, lon, radio_m)
    personas = (gente["totales"] or {}).get("personas") if gente["totales"] else None
    obras = proyectos(lat, lon, radio_m, slugs)
    entorno = servicios(lat, lon, radio_m, slugs, personas)
    datos = list(gente["datos"])
    from hif.zona import capacidad  # aquí y no arriba: capacidad importa este módulo
    fila_colegios, _ = capacidad.dato_colegios(lat, lon)
    fila_consultorio, _ = capacidad.dato_consultorio(lat, lon)
    if slugs:
        partes = [f"{_miles(n)} {ESTADOS[e]}" for e, n in obras["por_estado"].items() if n]
        datos.append(_dato("proyectos", "Proyectos con evaluación ambiental", _miles(obras["total"]),
                           fuente={"fuente": "SEIA y SMA (precarga)", "url": "https://seia.sea.gob.cl/busqueda/buscarProyecto.php",
                                   "fecha": obras["fecha"]},
                           detalle=(", ".join(partes) if partes else f"ninguno a menos de {_distancia(radio_m)}"),
                           nota="Solo los que tienen coordenadas propias. Los que el SEIA ubica en el centro de la "
                                "comuna no se pueden contar por cuadra."))
        datos += entorno["datos"]
        # el consultorio del territorio va junto al más cercano; los colegios, al final de los servicios
        if fila_consultorio:
            lugar = next((i for i, d in enumerate(datos) if d["clave"] == "salud.aps"), len(datos) - 1)
            datos.insert(lugar + 1, fila_consultorio)
        if fila_colegios:
            datos.append(fila_colegios)
    else:
        datos.append(_dato("proyectos", "Proyectos y servicios", "Sin dato", certeza="sin_dato",
                           detalle="Este punto queda fuera de las comunas que tenemos cargadas."))
        datos += [d for d in (fila_consultorio, fila_colegios) if d]
    return {"punto": {"lat": lat, "lon": lon}, "radio_m": radio_m, "comuna": comuna, "precargas": slugs,
            "poblacion": {"certeza": gente["certeza"], "totales": gente["totales"], "motivo": gente["motivo"]},
            "datos": datos, "proyectos": obras, "puntos": entorno["puntos"], "verde_m2": entorno["verde_m2"],
            "manzanas": capa_manzanas(gente["manzanas"]),
            "aviso": "Cifras de las manzanas con centro dentro del radio. El INE las publica agregadas y con resguardo "
                     "del secreto estadístico: en manzanas con muy poca gente algunos valores vienen ocultos."}


def capa_manzanas(lista: list[dict[str, Any]], extra: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    """Las manzanas como GeoJSON para el globo: personas, viviendas y lo que se quiera sumar por manzana (`extra`)."""
    feats = []
    for m in lista:
        # En el servicio (formato Esri) un anillo en el sentido del reloj abre una parte y los que van al revés son
        # sus huecos: así una manzana partida en dos no queda dibujada como una sola con un hueco.
        partes: list[list[list[list[float]]]] = []
        for a in m["anillos"]:
            if geo.area_anillo(a) <= 0 or not partes:
                partes.append([[list(p) for p in a]])
            else:
                partes[-1].append([list(p) for p in a])
        feats.append({"type": "Feature", "geometry": {"type": "MultiPolygon", "coordinates": partes},
                      "properties": {"id": m["id"], "personas": m.get("personas"), "viviendas": m.get("viviendas"),
                                     **((extra or {}).get(m["id"]) or {})}})
    return {"type": "FeatureCollection", "features": feats}
