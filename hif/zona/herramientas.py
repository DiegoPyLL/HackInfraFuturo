"""Las herramientas del agente (#33). Son las mismas para el motor, el chatbot y otros agentes (por MCP):

- `buscar_proyectos(lente, lat, lon, radio_m)`: proyectos, concesiones y permisos cerca, cada uno con su estado
  (aprobado, en trámite, en construcción, sancionado), y las capas GeoJSON del mapa.
- `indicadores(lente, zona)`: el tablero de calidad de vida (Aire · Agua · Verde y ecosistema · Servicios · Trabajo ·
  Fiscalización · Riesgos) y los escenarios: hoy, con lo aprobado y con lo que está en trámite.
- `fiscalizacion(proyecto)`: lo que prometió (su RCA) frente a lo que muestra la SMA (fiscalizaciones y sanciones).

Leen `data/lentes/<lugar>/` (SEIA, SMA, SUBPESCA y MMA, precargados) y, en la ciudad, los permisos del INE en vivo.
Cada número trae fuente y fecha. Lo que falta dice «sin dato» y cómo pedirlo; nunca «no hay» ni «sin riesgo».
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any

from hif import config
from hif.zona import lentes
from hif.zona.tipos import Dato, Lugar

ESTADOS = {"aprobado": "Aprobado", "en_tramite": "En trámite", "en_construccion": "En construcción",
           "sancionado": "Sancionado", "fiscalizado": "Fiscalizado"}
_ESTADO_SEIA = {"aprobado": "aprobado", "en calificacion": "en_tramite", "en calificación": "en_tramite"}
_ORDEN = {"en_tramite": 0, "sancionado": 1, "en_construccion": 2, "aprobado": 3, "fiscalizado": 4}

SEIA = {"fuente": "SEIA · buscador de proyectos", "url": "https://seia.sea.gob.cl/busqueda/buscarProyecto.php",
        "responsable": "Servicio de Evaluación Ambiental (SEA)"}
SMA = {"fuente": "SMA · SNIFA datos abiertos", "url": "https://snifa.sma.gob.cl/DatosAbiertos",
       "responsable": "Superintendencia del Medio Ambiente (SMA)"}
SUBPESCA = {"fuente": "SUBPESCA · geoportal IDE", "responsable": "Subsecretaría de Pesca y Acuicultura (SUBPESCA)",
            "url": "https://geoportal.subpesca.cl/server/rest/services/IDE_PUBLICO/SRMPUB_ACUICULTURA/MapServer"}
MMA = {"fuente": "MMA · IDE, centro de descargas", "url": "https://ide.mma.gob.cl",
       "responsable": "Ministerio del Medio Ambiente (MMA)"}
INE = {"fuente": "INE · Permisos de edificación 2022–2023", "responsable": "Instituto Nacional de Estadísticas (INE)",
       "url": "https://www.ine.gob.cl/estadisticas/economia/edificacion-y-construccion/permisos-de-edificacion"}
TRANSPARENCIA = "https://www.portaltransparencia.cl"

_PLURAL = {"Humedal (inventario nacional)": "humedales del inventario nacional",
           "Humedal urbano declarado (Ley 21.202)": "humedales urbanos declarados (Ley 21.202)",
           "Santuario de la naturaleza": "santuarios de la naturaleza",
           "Sitio prioritario (Ley 19.300)": "sitios prioritarios (Ley 19.300)"}

DIMENSIONES = (("aire", "Aire", "💨"), ("agua", "Agua", "💧"), ("verde", "Verde y ecosistema", "🌿"),
                ("servicios", "Servicios", "🏥"), ("trabajo", "Trabajo", "🧰"), ("fiscalizacion", "Fiscalización", "🔎"),
                ("riesgos", "Riesgos", "⚠️"), ("ruido", "Ruido", "🔊"))




# ---------- lectura de las precargas ----------

@lru_cache(maxsize=32)
def _leer(slug: str, archivo: str) -> Any:
    ruta = lentes.DATOS / slug / archivo
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else None


def _features(slug: str, archivo: str) -> list[dict[str, Any]]:
    return (_leer(slug, archivo) or {}).get("features") or []


def _iso(texto: Any) -> str:
    """«15/06/1993» o «18-06-2019» ▶ «1993-06-15». Lo que ya es ISO queda igual."""
    t = str(texto or "").strip()
    if m := re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", t):
        return f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}"
    return t[:10]


def _centro(geometria: dict[str, Any] | None) -> tuple[float, float] | None:
    """(lat, lon) de un punto, o el promedio del anillo exterior de un polígono."""
    if not geometria:
        return None
    c = geometria.get("coordinates")
    tipo = geometria.get("type")
    if tipo == "Point":
        return c[1], c[0]
    anillo = c[0] if tipo == "Polygon" else c[0][0] if tipo == "MultiPolygon" else None
    if not anillo:
        return None
    return sum(p[1] for p in anillo) / len(anillo), sum(p[0] for p in anillo) / len(anillo)


def _sancionado(sancionatorios: list[dict[str, Any]] | None) -> bool:
    return any("sanci" in str(s.get("estado") or "").lower() or (s.get("multa_uta") or 0) > 0
               for s in sancionatorios or [])


def _miles(n: float) -> str:
    return f"{n:,.0f}".replace(",", ".") if float(n).is_integer() else f"{n:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _zona(zona: str = "", lat: float | None = None, lon: float | None = None) -> dict[str, Any] | None:
    return lentes.precarga_para(zona, lat, lon) or (lentes.precargas().get(zona) if zona else None)


# ---------- buscar_proyectos ----------

def _proyecto(f: dict[str, Any], slug: str, fecha: str) -> dict[str, Any] | None:
    p = f.get("properties") or {}
    tipo = p.get("tipo")
    if tipo == "proyecto_seia":
        estado = "sancionado" if _sancionado(p.get("sancionatorios")) else _ESTADO_SEIA.get(str(p.get("estado") or "").lower())
        base = SEIA
    else:
        estado = "sancionado" if _sancionado(p.get("sancionatorios")) else "fiscalizado"
        base = SMA
    if not estado:
        return None
    return {"id": f"{'seia' if tipo == 'proyecto_seia' else 'sma'}:{p.get('id')}", "tipo": tipo, "nombre": p.get("nombre"),
            "titular": p.get("titular") or "", "estado": estado, "estado_fuente": p.get("estado") or "",
            "fecha": _iso(p.get("fecha_presentacion")), "url": p.get("link") or base["url"],
            "lat": p.get("lat"), "lon": p.get("lon"), "certeza": p.get("certeza_ubicacion") or p.get("certeza") or "≈",
            "ubicacion": p.get("origen_ubicacion") or "", "inversion_mmusd": p.get("inversion_mmusd"),
            "tipologia": p.get("tipologia_descripcion") or p.get("subcategoria") or "",
            "procedimientos": len(p.get("sancionatorios") or []), "multa_uta": p.get("multa_total_uta") or 0,
            "fiscalizaciones": p.get("fiscalizaciones") or 0, "fuente": base["fuente"], "responsable": base["responsable"],
            "fecha_consulta": fecha, "precarga": slug}


def _acuicultura(f: dict[str, Any], estado: str) -> dict[str, Any]:
    p = f.get("properties") or {}
    lat, lon = (p.get("lat"), p.get("lon")) if p.get("lat") else (_centro(f.get("geometry")) or (None, None))
    grupo = str(p.get("T_GRUPOESPECIE") or "").lower()
    codigo = p.get("N_CODIGOCENTRO") or p.get("N_PERT")
    sanc = p.get("sma_sancionatorios") or []
    return {"id": f"subpesca:{p.get('N_PERT') or codigo}", "tipo": "concesion" if estado == "aprobado" else "solicitud",
            "nombre": f"{'Centro ' + str(codigo) if p.get('N_CODIGOCENTRO') else 'Solicitud ' + str(p.get('N_PERT'))} · "
                      f"{grupo} · {str(p.get('TOPONIMIO') or '').title()}",
            "titular": p.get("TITULAR") or "", "estado": "sancionado" if _sancionado(sanc) else estado,
            "estado_fuente": p.get("T_ESTADOTRAMITE") or "", "fecha": _iso(p.get("F_RESOLSSP")), "url": SUBPESCA["url"],
            "lat": lat, "lon": lon, "certeza": p.get("certeza") or "✔", "ubicacion": "Polígono SUBPESCA",
            "superficie_ha": p.get("SUPERFICIEPOLIGONO"), "tipologia": grupo, "procedimientos": len(sanc),
            "fiscalizaciones": p.get("sma_fiscalizaciones") or 0, "fuente": SUBPESCA["fuente"],
            "responsable": SUBPESCA["responsable"], "fecha_consulta": p.get("fecha_consulta") or ""}


def _feature(geometria: dict[str, Any], **props: Any) -> dict[str, Any]:
    return {"type": "Feature", "geometry": geometria, "properties": props}


def _punto(p: dict[str, Any]) -> dict[str, Any]:
    return _feature({"type": "Point", "coordinates": [p["lon"], p["lat"]]},
                    **{k: p.get(k) for k in ("id", "nombre", "tipo", "estado", "titular", "fecha", "url", "certeza",
                                             "fuente", "lat", "lon", "procedimientos", "multa_uta", "fiscalizaciones")},
                    fecha_consulta=p.get("fecha_consulta"))


def _capa(id_: str, titulo: str, tipo: str, base: dict[str, str], fecha: str, features: list[dict[str, Any]], *,
          visible: bool = True, certeza: str = "oficial", nota: str = "") -> dict[str, Any]:
    return {"id": id_, "titulo": titulo, "tipo": tipo, "fuente": base["fuente"], "url": base["url"],
            "responsable": base["responsable"], "fecha": fecha, "certeza": certeza, "visible": visible, "nota": nota,
            "total": len(features), "geojson": {"type": "FeatureCollection", "features": features}}


def capa_permisos(puntos: list[dict[str, Any]], fecha: str = "2022–2023") -> dict[str, Any]:
    """Los permisos del INE que ya trajo la ficha, como capa del mapa (un permiso de edificación ya está aprobado)."""
    feats = [_feature({"type": "Point", "coordinates": [p["lon"], p["lat"]]}, id=f"ine:{i}", nombre=p.get("etiqueta"),
                      tipo="permiso", estado="aprobado", fuente=INE["fuente"], fecha=fecha, certeza="≈",
                      peso=p.get("peso"), lat=p["lat"], lon=p["lon"])
             for i, p in enumerate(puntos) if p.get("tipo") == "permiso"]
    return _capa("permisos_ine", "Permisos de edificación (INE)", "permiso", INE, fecha, feats, certeza="aproximado",
                 nota="2022 y 2023, de un servicio ArcGIS publicado por terceros")


def _permisos_en_vivo(lat: float, lon: float, radio_m: int) -> list[dict[str, Any]]:
    from hif.zona import recolectar
    lugar = Lugar(texto="", lat=lat, lon=lon)
    filas = recolectar._consulta(recolectar.INE, lugar, radio_m or 1000, "ine", returnGeometry="true",
                                 resultRecordCount=300, outFields="AÑO,CANTIDAD_U,GLOSA_DEST,NUM_PISOS")
    return [{"lat": f["geometry"]["y"], "lon": f["geometry"]["x"], "tipo": "permiso",
             "peso": (f.get("attributes") or {}).get("CANTIDAD_U") or 1,
             "etiqueta": f"{(f.get('attributes') or {}).get('AÑO')} · {(f.get('attributes') or {}).get('GLOSA_DEST')} · "
                         f"{(f.get('attributes') or {}).get('CANTIDAD_U')} unidades"} for f in filas if f.get("geometry")]


def buscar_proyectos(lente: str, lat: float, lon: float, radio_m: int = 0, *, comuna: str = "",
                     permisos: list[dict[str, Any]] | None = None, max_lista: int = 40) -> dict[str, Any]:
    """Proyectos, concesiones y permisos alrededor de un punto. `radio_m=0` = toda la comuna precargada.

    Lo que tiene ubicación aproximada (≈, el centro de la comuna) se cuenta, pero no se dibuja ni se filtra por radio.
    `permisos`: los puntos del INE ya consultados (para no repetir la consulta); `None` los pide en vivo (ciudad).
    """
    from hif.zona.recolectar import distancia_m
    precarga = _zona(comuna, lat, lon)
    slug = precarga["slug"] if precarga else ""
    fecha = precarga["generado"] if precarga else ""
    proyectos: list[dict[str, Any]] = []
    otros = sin_ubicacion = 0
    capas: list[dict[str, Any]] = []

    def adentro(p: dict[str, Any]) -> bool:
        if p.get("lat") is None:
            return False
        p["distancia_m"] = round(distancia_m(lat, lon, p["lat"], p["lon"]))
        return not radio_m or p["distancia_m"] <= radio_m

    if slug:
        seia_feats, sma_feats = [], []
        for f in _features(slug, "proyectos.geojson"):
            p = _proyecto(f, slug, fecha)
            if p is None:  # rechazados, desistidos, no admitidos: se cuentan, no se listan
                props = f.get("properties") or {}
                if not radio_m or (props.get("certeza_ubicacion") == "✔" and adentro(dict(props))):
                    otros += 1
                continue
            if p["certeza"] != "✔":
                if not radio_m:
                    sin_ubicacion += 1
                    proyectos.append({**p, "distancia_m": None})
                continue
            if adentro(p):
                proyectos.append(p)
                (seia_feats if p["tipo"] == "proyecto_seia" else sma_feats).append(_punto(p))
        capas.append(_capa("seia", "Proyectos con evaluación ambiental (SEIA)", "proyecto_seia", SEIA, fecha, seia_feats,
                           nota="Solo los ubicados con coordenadas de la SMA (✔)"))
        if sma_feats:
            capas.append(_capa("sma", "Instalaciones fiscalizadas por la SMA", "unidad_sma", SMA, fecha, sma_feats))
        for archivo, estado, titulo in (("concesiones_acuicultura.geojson", "aprobado", "Concesiones de acuicultura otorgadas"),
                                        ("solicitudes_acuicultura.geojson", "en_tramite", "Solicitudes de acuicultura en trámite")):
            feats = []
            for f in _features(slug, archivo):
                p = _acuicultura(f, estado)
                if adentro(p):
                    proyectos.append(p)
                    feats.append(_feature(f["geometry"], **{k: p.get(k) for k in (
                        "id", "nombre", "tipo", "estado", "titular", "fecha", "url", "certeza", "fuente", "lat", "lon",
                        "superficie_ha", "procedimientos", "fiscalizaciones")}, fecha_consulta=p["fecha_consulta"]))
            if _leer(slug, archivo) is not None:
                capas.append(_capa(f"acuicultura_{estado}", titulo, "concesion" if estado == "aprobado" else "solicitud",
                                   SUBPESCA, fecha, feats))
        for archivo, id_, titulo, base, visible in (
                ("areas_protegidas.geojson", "areas_protegidas", "Áreas protegidas y humedales", MMA, lente == "mar"),
                ("caletas.geojson", "caletas", "Caletas pesqueras", SUBPESCA, lente == "mar")):
            feats = []
            for f in _features(slug, archivo):
                pr = f.get("properties") or {}
                c = _centro(f.get("geometry"))
                if c and (not radio_m or distancia_m(lat, lon, *c) <= radio_m + 2000):
                    feats.append(_feature(f["geometry"], id=f"{id_}:{len(feats)}", tipo="caleta" if id_ == "caletas" else "area_protegida",
                                          nombre=pr.get("nombre") or str(pr.get("NOMBRE") or "").title(),
                                          detalle=pr.get("tipo") or "", estado=None, fuente=base["fuente"],
                                          fecha=pr.get("fecha_consulta") or str(pr.get("ANIO") or ""), certeza="✔",
                                          url=pr.get("url") or base["url"]))
            if feats:
                capas.append(_capa(id_, titulo, feats[0]["properties"]["tipo"], base,
                                   feats[0]["properties"]["fecha"], feats, visible=visible,
                                   certeza="aproximado" if id_ == "caletas" else "oficial",
                                   nota="Caletas: catastro 2019" if id_ == "caletas" else ""))
    if lente == "ciudad" or permisos:
        if permisos is None:
            try:
                permisos = _permisos_en_vivo(lat, lon, radio_m)
            except Exception:  # noqa: BLE001  (el INE caído no bota la herramienta)
                permisos = []
        capa = capa_permisos(permisos)
        if capa["total"]:
            capas.append(capa)
            proyectos += [{**f["properties"], "titular": "", "url": INE["url"], "responsable": INE["responsable"]}
                          for f in capa["geojson"]["features"]]

    resumen = {e: sum(1 for p in proyectos if p["estado"] == e) for e in ESTADOS}
    resumen.update(otros_estados=otros, sin_ubicacion_precisa=sin_ubicacion)
    proyectos.sort(key=lambda p: (_ORDEN.get(p["estado"], 9), p.get("distancia_m") is None, p.get("distancia_m") or 0))
    return {"lente": lente, "precarga": slug, "lat": lat, "lon": lon, "radio_m": radio_m, "fecha": fecha,
            "resumen": resumen, "proyectos": proyectos[:max_lista], "total": len(proyectos), "capas": capas,
            "no_sabemos": [] if resumen["en_construccion"] else [{
                "dato": "Qué obras están en construcción hoy",
                "solicitud": "Ninguna fuente pública consultable dice qué proyectos aprobados ya se están construyendo. "
                             "Pídelo a la Dirección de Obras (recepciones e inicios de obra) por transparencia."}]}


# ---------- indicadores ----------

def _celda(dimension: str, indicador: str, valor: str = "", *, fuente: str = "", url: str = "", fecha: str = "",
           responsable: str = "", certeza: str = "oficial", estandar: str = "", nota: str = "",
           solicitud: dict[str, str] | None = None, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    nombre, icono = next((n, i) for d, n, i in DIMENSIONES if d == dimension)
    if valor and not (fuente and fecha):  # verificador: sin fuente y fecha, el número no entra
        valor, certeza, nota = "", "sin_dato", "El dato no tenía fuente y fecha: no se muestra."
    if not valor:
        certeza = "sin_dato"
    return {"dimension": dimension, "nombre": nombre, "icono": icono, "indicador": indicador,
            "valor": valor or "Sin dato", "certeza": certeza, "estandar": estandar, "fuente": fuente, "url": url,
            "fecha": fecha, "responsable": responsable, "nota": nota, "solicitud": solicitud,
            "extra": extra or {}}


def _solicitud(destinatario: str, texto: str) -> dict[str, str]:
    return {"destinatario": destinatario, "canal": "Solicitud de transparencia (Ley 20.285)", "url": TRANSPARENCIA,
            "borrador": f"Solicito, conforme a la Ley 20.285, {texto}"}


def _ruido(comuna: str, lente: str, slug: str, fecha: str,
             lat: float | None = None, lon: float | None = None) -> dict[str, Any]:
    """Niveles de ruido ambiental: SINCA real > IoT > mock para demo.
    
    Normativas de referencia:
    - DS 38/2011 (MMA): límites de emisión de ruido (55 dBA día / 45 dBA noche zona residencial)
    - DS 40/2016 (MMA): norma de emisión para fuentes fijas industriales
    - OGUC Art. 4.1.10: aislamiento acústico en edificación
    """
    # 0. Intentar SINCA real vía Firecrawl (solo si hay key y coords)
    sinca_data = None
    if config.value("FIRECRAWL_API_KEY") and lat is not None and lon is not None:
        try:
            from hif.services.sinca import obtener_ruido_sinca
            sinca_data = obtener_ruido_sinca(comuna, lat, lon, 24)
        except Exception as e:
            # Log pero no fallar: cae a IoT/mock
            print(f"[SINCA] Falló: {e}")
    
    # 1. Intentar leer sensores IoT reales (endpoint /api/ruido/sensores)
    sensores_iot = _leer_ruido_iot(lat, lon) if lat is not None and lon is not None else None
    
    # 2. Mock realista por lente para la demo
    mock_por_lente = {
        "ciudad": {"dBA_dia": 58, "dBA_noche": 48, "fuente": "Red de monitoreo de ruido urbano (mock)",
                   "estaciones": 3, "nota": "Valores simulados para demo. Día: 58 dBA (límite 55), Noche: 48 dBA (límite 45)."},
        "industria": {"dBA_dia": 65, "dBA_noche": 55, "fuente": "Estaciones MMA + modelo industrial (mock)",
                      "estaciones": 2, "nota": "Valores simulados. DS 40/2016 fija 70 dBA día / 60 dBA noche para industria."},
        "mar": {"dBA_dia": 52, "dBA_noche": 42, "fuente": "Hidrófonos costeros + modelo portuario (mock)",
                "estaciones": 1, "nota": "Valores simulados. Ruido submarino afecta fauna marina (MMA)."},
    }
    
    # Inicializar estaciones_total con default (mock)
    mock = mock_por_lente.get(lente, mock_por_lente["ciudad"])
    estaciones_total = mock["estaciones"]
    
    # Si hay datos SINCA reales, usarlos (tienen precedencia sobre IoT y mock)
    if sinca_data and "error" not in sinca_data and sinca_data.get("dBA_dia_promedio") is not None:
        dBA_dia = sinca_data["dBA_dia_promedio"]
        dBA_noche = sinca_data["dBA_noche_promedio"]
        fuente = f"SINCA MMA · {sinca_data['estacion']['nombre']} (a {sinca_data['estacion']['distancia_km']} km)"
        certeza = "oficial"
        nota = f"Datos reales SINCA: {sinca_data['lecturas_totales']} lecturas {sinca_data['rango']}. Última: {sinca_data['ultima_lectura']}"
        # Sensores para el mapa
        sensores_extra = [{
            "id": f"sinca_{sinca_data['estacion']['codigo']}", 
            "lat": lat, "lon": lon, "tipo": lente,
            "dBA_dia": dBA_dia, "dBA_noche": dBA_noche,
            "ultima_lectura": sinca_data['ultima_lectura'], "fuente": "sinca"
        }]
        estaciones_total = 1
    else:
        dBA_dia = mock["dBA_dia"]
        dBA_noche = mock["dBA_noche"]
        
        # 3. Si hay datos IoT, usarlos y mezclar con mock
        if sensores_iot and sensores_iot.get("estaciones", 0) > 0:
            dBA_dia = sensores_iot.get("dBA_dia_promedio", dBA_dia)
            dBA_noche = sensores_iot.get("dBA_noche_promedio", dBA_noche)
            fuente = f"{mock['fuente']} + {sensores_iot['estaciones']} sensores IoT"
            certeza = "aproximado"
            nota = f"{mock['nota']} IoT: {sensores_iot['estaciones']} sensores, última lectura {sensores_iot.get('ultima_lectura', 'N/A')}."
            estaciones_total = mock["estaciones"] + sensores_iot.get("estaciones", 0)
        else:
            fuente = mock["fuente"]
            certeza = "aproximado"
            nota = mock["nota"] + " Sin sensores IoT activos."
            # estaciones_total ya está como mock["estaciones"]
    
    # Estándares según lente/zona
    if lente == "industria":
        estandar = "DS 40/2016 MMA: 70 dBA día / 60 dBA noche (fuentes fijas industriales)"
    elif lente == "mar":
        estandar = "Sin estándar nacional publicado para ruido submarino; guía MMA 2023"
    else:
        estandar = "DS 38/2011 MMA: 55 dBA día / 45 dBA noche (zona residencial); 65/55 (mixta); 70/60 (industrial)"
    
    # Determinar si supera la norma
    if lente == "industria":
        supera_dia = dBA_dia > 70
        supera_noche = dBA_noche > 60
    elif lente == "mar":
        supera_dia = dBA_dia > 60  # guía precautoria
        supera_noche = dBA_noche > 50
    else:
        supera_dia = dBA_dia > 55
        supera_noche = dBA_noche > 45
    
    valor = f"Día: {dBA_dia} dBA {'⚠️ SUPERA NORMA' if supera_dia else '✅ dentro de norma'} · Noche: {dBA_noche} dBA {'⚠️ SUPERA NORMA' if supera_noche else '✅ dentro de norma'}"
    
    # Solicitud de transparencia si no hay datos oficiales
    solicitud = _solicitud(
        "SEREMI del Medio Ambiente (MMA)" if lente != "mar" else "Dirección General del Territorio Marítimo (DIRECTEMAR)",
        f"las mediciones de ruido ambiental (dBA día y noche) de las estaciones más cercanas a {comuna} "
        f"de los últimos 12 meses, y los informes de cumplimiento de la norma {'DS 40/2016' if lente == 'industria' else 'DS 38/2011'}."
    )
    
    # Preparar sensores para el frontend (extra)
    # Si SINCA se usó, sensores_extra ya está definido en el bloque SINCA
    sinca_usado = sinca_data and "error" not in sinca_data and sinca_data.get("dBA_dia_promedio") is not None
    
    if not sinca_usado:
        sensores_extra = []
        if sensores_iot and sensores_iot.get("sensores"):
            for s in sensores_iot["sensores"]:
                sensores_extra.append({
                    "id": s["id"], "lat": s["lat"], "lon": s["lon"], "tipo": s.get("tipo", "urbano"),
                    "dBA_dia": s.get("dBA_dia_promedio", dBA_dia), "dBA_noche": s.get("dBA_noche_promedio", dBA_noche),
                    "ultima_lectura": s.get("ultima_lectura", sensores_iot.get("ultima_lectura", "")), "fuente": "iot"
                })
        else:
            # Mock sensors para el mapa (centro de la comuna ± pequeño offset)
            import random
            random.seed(hash(comuna) % 1000)
            for i in range(mock["estaciones"]):
                sensores_extra.append({
                    "id": f"mock_{comuna}_{i}", "lat": lat + random.uniform(-0.02, 0.02) if lat else None,
                    "lon": lon + random.uniform(-0.02, 0.02) if lon else None, "tipo": lente,
                    "dBA_dia": dBA_dia + random.uniform(-3, 3), "dBA_noche": dBA_noche + random.uniform(-3, 3),
                    "ultima_lectura": fecha, "fuente": "mock"
                })
            estaciones_total = mock["estaciones"] + (sensores_iot.get("estaciones", 0) if sensores_iot else 0)
    # Si SINCA se usó, sensores_extra y estaciones_total ya están definidos en el bloque SINCA
    
    return _celda("ruido", "Nivel de ruido ambiental (dBA)", valor,
                  fuente=fuente, url="", fecha=fecha, responsable="Ministerio del Medio Ambiente (MMA)",
                  certeza=certeza, estandar=estandar, nota=nota, solicitud=solicitud,
                  extra={"sensores": sensores_extra, "dBA_dia_promedio": dBA_dia, "dBA_noche_promedio": dBA_noche,
                         "estaciones": estaciones_total,
                         "supera_norma_dia": supera_dia, "supera_norma_noche": supera_noche})


def _leer_ruido_iot(lat: float, lon: float, radio_m: int = 5000) -> dict | None:
    """Lee sensores IoT de ruido desde data/ruido/sensores.json o endpoint externo.
    
    Formato esperado en data/ruido/sensores.json:
    {
        "sensores": [
            {"id": "sensor_001", "lat": -33.45, "lon": -70.69, "tipo": "urbano",
             "lecturas": [{"timestamp": "2026-12-05T14:00:00", "dBA": 57.3}, ...]}
        ]
    }
    """
    # 1. Archivo local (para demo sin red)
    from pathlib import Path
    import json
    ruta = Path(__file__).parent.parent.parent / "data" / "ruido" / "sensores.json"
    if ruta.is_file():
        try:
            data = json.loads(ruta.read_text(encoding="utf-8"))
            sensores = data.get("sensores", [])
            # Filtrar por radio
            from hif.zona.recolectar import distancia_m
            cercanos = []
            for s in sensores:
                d = distancia_m(lat, lon, s["lat"], s["lon"])
                if d <= radio_m:
                    s["distancia_m"] = round(d)
                    cercanos.append(s)
            if cercanos:
                # Calcular promedios día/noche (simplificado: 07-21 = día, resto = noche)
                dia_vals = []
                noche_vals = []
                ultima = ""
                for s in cercanos:
                    for lect in s.get("lecturas", [])[-100:]:  # últimas 100 lecturas
                        try:
                            ts = lect["timestamp"]
                            h = int(ts[11:13])
                            if 7 <= h < 21:
                                dia_vals.append(lect["dBA"])
                            else:
                                noche_vals.append(lect["dBA"])
                            if ts > ultima:
                                ultima = ts
                        except:
                            pass
                return {
                    "estaciones": len(cercanos),
                    "dBA_dia_promedio": round(sum(dia_vals) / len(dia_vals), 1) if dia_vals else None,
                    "dBA_noche_promedio": round(sum(noche_vals) / len(noche_vals), 1) if noche_vals else None,
                    "ultima_lectura": ultima[:16].replace("T", " ") if ultima else "",
                    "sensores": cercanos
                }
        except Exception:
            pass
    
    # 2. Endpoint externo (para sensores reales en producción)
    # import httpx
    # try:
    #     resp = httpx.get(f"https://api.tu-iot.com/ruido?lat={lat}&lon={lon}&radio={radio_m}", timeout=5)
    #     if resp.status_code == 200:
    #         return resp.json()
    # except Exception:
    #     pass
    
    return None


def _riesgos(datos: list[Dato] | None) -> dict[str, Any]:
    if datos is None:
        return _celda("riesgos", "Áreas de riesgo del plan y relaves cercanos", nota="No se consultó en esta llamada.",
                      solicitud=_solicitud("SEREMI MINVU", "las áreas de riesgo definidas en los planes reguladores "
                                                           "vigentes de la comuna."))
    hallazgos = [d for d in datos if d.extra.get("hallazgo") and d.grupo in ("riesgo", "relaves")]
    base = next((d for d in datos if d.grupo in ("riesgo", "relaves")), None)
    if hallazgos:
        d = hallazgos[0]
        return _celda("riesgos", "Áreas de riesgo del plan y relaves cercanos",
                      f"{len(hallazgos)} hallazgo{'s' if len(hallazgos) != 1 else ''}: {d.valor}", fuente=d.fuente,
                      url=d.url, fecha=d.fecha, responsable=d.responsable, certeza=d.certeza,
                      estandar="Las áreas de riesgo restringen o condicionan lo que se puede construir (OGUC art. 2.1.17)")
    if base:
        return _celda("riesgos", "Áreas de riesgo del plan y relaves cercanos",
                      "El plan regulador no dibuja áreas de riesgo cerca. Eso no quiere decir que no haya riesgo.",
                      fuente=base.fuente, url=base.url, fecha=base.fecha, responsable=base.responsable,
                      certeza="aproximado")
    return _celda("riesgos", "Áreas de riesgo del plan y relaves cercanos")


def _aire(slug: str, comuna: str) -> dict[str, Any]:
    """Lo que miden las estaciones SINCA de la precarga; sin precarga, «sin dato» y la solicitud para pedirlo."""
    from hif.zona import afectacion  # afectacion lee las precargas con este módulo
    a = afectacion.estaciones_aire(slug) if slug else None
    if not a:
        return _celda(
            "aire", "Material particulado fino (MP2,5)", estandar="20 µg/m³ como promedio anual (D.S. 12/2011, MMA)",
            nota="La red de monitoreo (SINCA) no está precargada para esta comuna.",
            solicitud=_solicitud("SEREMI del Medio Ambiente", f"las mediciones de MP10, MP2,5 y SO2 de las estaciones "
                                                              f"de monitoreo más cercanas a {comuna} de los últimos "
                                                              f"tres años."))
    en_comuna = [e for e in a["estaciones"] if e["en_comuna"]]
    normas: dict[str, str] = {}
    for e in a["estaciones"]:
        for p in e["parametros"]:
            if p["norma_anual"] and p["parametro"] not in normas:
                normas[p["parametro"]] = f"{p['parametro']}: {_miles(p['norma_anual'])} {p['unidad']} anual ({p['decreto']})"
    if not en_comuna:
        cerca = min(a["estaciones"], key=lambda e: e["distancia_km"] or 1e9)
        valor = (f"Ninguna estación SINCA en {comuna}: la más cercana ({cerca['nombre']}) está a "
                 f"{_miles(cerca['distancia_km'] or 0)} km.")
    else:
        partes = [f"{len(en_comuna)} estaciones SINCA en {comuna}; hoy miden {', '.join(a['medidos_hoy']) or 'nada'}."]
        vigentes = [(e, p) for e in en_comuna for p in e["parametros"] if p["vigente"] and p["razon_norma"] is not None]
        if vigentes:
            e, p = max(vigentes, key=lambda x: x[1]["razon_norma"])
            lado = "sobre" if p["razon_norma"] >= 1 else "bajo"
            partes.append(f"El promedio más alto de {p['parametro']} fue {_miles(p['promedio'])} {p['unidad']} en "
                          f"{p['anio']} ({e['nombre']}), {lado} la norma anual de {_miles(p['norma_anual'])}.")
        if a["dejaron_de_medirse"]:
            partes.append("Se dejaron de medir: " + ", ".join(f"{d['parametro']} (último dato en {d['hasta'][:4]})"
                                                               for d in a["dejaron_de_medirse"]) + ".")
        valor = " ".join(partes)
    return _celda("aire", "Estaciones de calidad del aire (SINCA)", valor, fuente=a["fuente"], url=a["url"],
                  fecha=a["fecha"], responsable=a["responsable"], estandar="; ".join(normas.values()),
                  nota=a["advertencia"])


def indicadores(lente: str, zona: str = "", *, lat: float | None = None, lon: float | None = None,
                datos: list[Dato] | None = None, proyectos: dict[str, Any] | None = None) -> dict[str, Any]:
    """Tablero común de calidad de vida y escenarios. `zona`: comuna o slug de `data/lentes/`."""
    precarga = _zona(zona, lat, lon)
    slug = precarga["slug"] if precarga else ""
    comuna = precarga["comuna"] if precarga else zona
    resumen = _leer(slug, "resumen.json") if slug else None
    fecha = precarga["generado"] if precarga else ""
    tablero: list[dict[str, Any]] = []

    tablero.append(_aire(slug, comuna))
    tablero.append(_celda(
        "agua", "Calidad del agua y del fondo marino" if lente == "mar" else "Agua potable y cauces",
        nota="Sin fuente pública consultable por coordenadas.",
        solicitud=_solicitud("SERNAPESCA", f"los resultados de las INFA de los centros de cultivo de {comuna} de los "
                                           f"últimos tres años.") if lente == "mar" else
        _solicitud("Dirección General de Aguas (DGA)", f"los derechos de aprovechamiento de aguas otorgados en {comuna} "
                                                       f"desde 2020 y las mediciones de calidad de los cauces cercanos.")))
    protegidas = _features(slug, "areas_protegidas.geojson") if slug else []
    if protegidas:
        cerca = sum(1 for f in protegidas if (f.get("properties") or {}).get("concesiones_a_menos_de_2km"))
        tipos: dict[str, int] = {}
        for f in protegidas:
            t = (f.get("properties") or {}).get("tipo") or "otro"
            tipos[t] = tipos.get(t, 0) + 1
        detalle = ", ".join(f"{n} {_PLURAL.get(t, t.lower()) if n != 1 else t[:1].lower() + t[1:]}"
                            for t, n in sorted(tipos.items(), key=lambda x: -x[1]))
        tablero.append(_celda(
            "verde", "Áreas protegidas y humedales a menos de 30 km",
            f"{len(protegidas)} áreas ({detalle}); {cerca} tienen concesiones de acuicultura a menos de 2 km.",
            fuente=MMA["fuente"], url=MMA["url"], responsable=MMA["responsable"],
            fecha=(protegidas[0].get("properties") or {}).get("fecha_consulta") or fecha,
            nota="Que no haya un área marina protegida en la capa es «sin dato», no «no hay»."))
    else:
        tablero.append(_celda(
            "verde", "Área verde pública por habitante", estandar="10 m² por habitante (SIEDU, CNDU e INE)",
            solicitud=_solicitud(f"Municipalidad de {comuna}", "la superficie de áreas verdes públicas mantenidas por "
                                                               "el municipio, por unidad vecinal.")))
    tablero.append(_celda(
        "servicios", "Distancia a colegio, consultorio y plaza", estandar="Estándares de acceso del SIEDU (CNDU e INE)",
        solicitud=_solicitud(f"Municipalidad de {comuna}", "la matrícula y capacidad de los establecimientos de "
                                                           "educación y salud primaria de la comuna, y los proyectos "
                                                           "nuevos aprobados para ampliarlos.")))
    caletas = _features(slug, "caletas.geojson") if slug else []
    if caletas and lente == "mar":
        pescadores = sum((f["properties"].get("NROPESM") or 0) + (f["properties"].get("NROPESH") or 0) for f in caletas)
        botes = sum(f["properties"].get("NROEMBT") or 0 for f in caletas)
        ano = str(caletas[0]["properties"].get("ANIO") or "")
        tablero.append(_celda(
            "trabajo", "Pesca artesanal en caletas", f"{len(caletas)} caletas con {_miles(pescadores)} pescadores y "
                                                     f"{_miles(botes)} embarcaciones registradas.",
            fuente="SUBPESCA · catastro de caletas", url=SUBPESCA["url"], responsable=SUBPESCA["responsable"], fecha=ano,
            certeza="aproximado", nota=f"Catastro de {ano}: puede haber cambiado."))
    else:
        tablero.append(_celda(
            "trabajo", "Empleo local", nota="Sin dato por comuna consultable en línea.",
            solicitud=_solicitud(f"Municipalidad de {comuna} (OMIL)", "el número de personas inscritas y colocadas por "
                                                                      "la Oficina Municipal de Intermediación Laboral en "
                                                                      "los últimos dos años.")))
    if resumen:
        sma = resumen.get("sma") or {}
        tablero.append(_celda(
            "fiscalizacion", "Fiscalización ambiental",
            f"La SMA registra {_miles(sma.get('unidades') or 0)} instalaciones fiscalizables en {comuna}, con "
            f"{_miles(sma.get('fiscalizaciones') or 0)} fiscalizaciones, {_miles(sma.get('sancionatorios') or 0)} "
            f"procedimientos sancionatorios y multas por {_miles(sma.get('multa_total_uta') or 0)} UTA.",
            fuente=SMA["fuente"], url=SMA["url"], responsable=SMA["responsable"], fecha=fecha))
    else:
        tablero.append(_celda(
            "fiscalizacion", "Fiscalización ambiental", nota="Esta comuna no está precargada.",
            solicitud=_solicitud("Superintendencia del Medio Ambiente (SMA)", f"el listado de fiscalizaciones y "
                                                                              f"procedimientos sancionatorios de "
                                                                              f"unidades ubicadas en {comuna}.")))
    # --- Ruido (nueva dimensión) ---
    tablero.append(_ruido(comuna, lente, slug, fecha, lat, lon))
    tablero.append(_riesgos(datos))
    return {"lente": lente, "zona": comuna, "precarga": slug, "tablero": tablero,
            "escenarios": escenarios(lente, slug, datos, proyectos)}


def escenarios(lente: str, slug: str, datos: list[Dato] | None = None,
               proyectos: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Hoy · con lo aprobado · con lo que está en trámite. Lo que no tiene base dice «sin dato», no cero."""
    salida: list[dict[str, Any]] = []
    fecha = (lentes.precargas().get(slug) or {}).get("generado", "")
    if slug and (_leer(slug, "concesiones_acuicultura.geojson") is not None):
        otorgadas = _features(slug, "concesiones_acuicultura.geojson")
        tramite = _features(slug, "solicitudes_acuicultura.geojson")
        ha = sum((f["properties"].get("SUPERFICIEPOLIGONO") or 0) for f in otorgadas)
        ha_t = sum((f["properties"].get("SUPERFICIEPOLIGONO") or 0) for f in tramite)
        nota = "No hay fuente pública de qué centros operan hoy: «hoy» cuenta todas las concesiones otorgadas."
        salida.append({"indicador": "Concesiones de acuicultura", "unidad": "concesiones", "hoy": len(otorgadas),
                       "con_aprobados": len(otorgadas), "con_en_tramite": len(otorgadas) + len(tramite),
                       "estandar": "Sin estándar publicado (la capacidad de carga del mar interior no está publicada)",
                       "fuente": SUBPESCA["fuente"], "url": SUBPESCA["url"], "fecha": fecha, "certeza": "oficial",
                       "nota": nota})
        salida.append({"indicador": "Superficie concesionada", "unidad": "hectáreas", "hoy": round(ha, 1),
                       "con_aprobados": round(ha, 1), "con_en_tramite": round(ha + ha_t, 1),
                       "estandar": "Sin estándar publicado", "fuente": SUBPESCA["fuente"], "url": SUBPESCA["url"],
                       "fecha": fecha, "certeza": "oficial", "nota": nota})
    resumen = _leer(slug, "resumen.json") if slug else None
    if resumen:
        seia = resumen.get("seia") or {}
        aprobados = (seia.get("por_estado") or {}).get("Aprobado", 0)
        en_cal = seia.get("en_calificacion") or (seia.get("por_estado") or {}).get("En Calificación", 0)
        salida.append({"indicador": "Proyectos con evaluación ambiental", "unidad": "proyectos", "hoy": aprobados,
                       "con_aprobados": aprobados, "con_en_tramite": aprobados + en_cal,
                       "estandar": "Sin estándar: el SEIA evalúa proyecto por proyecto, no el total de la zona",
                       "fuente": SEIA["fuente"], "url": SEIA["url"], "fecha": fecha, "certeza": "oficial",
                       "nota": "Aprobado no quiere decir construido: el SEIA no informa cuáles operan."})
        inversion = {"aprobado": 0.0, "en_tramite": 0.0}
        for f in _features(slug, "proyectos.geojson"):
            p = f.get("properties") or {}
            e = _ESTADO_SEIA.get(str(p.get("estado") or "").lower())
            if p.get("tipo") == "proyecto_seia" and e in inversion:
                inversion[e] += p.get("inversion_mmusd") or 0
        salida.append({"indicador": "Inversión evaluada", "unidad": "millones de USD", "hoy": round(inversion["aprobado"], 1),
                       "con_aprobados": round(inversion["aprobado"], 1),
                       "con_en_tramite": round(inversion["aprobado"] + inversion["en_tramite"], 1),
                       "estandar": "—", "fuente": SEIA["fuente"], "url": SEIA["url"], "fecha": fecha,
                       "certeza": "oficial", "nota": "Montos declarados por los titulares al ingresar al SEIA."})
    viviendas = [d for d in datos or [] if d.grupo == "permisos_comuna" and d.extra.get("viviendas") is not None]
    if lente == "ciudad" or viviendas:
        if viviendas:
            total = sum(d.extra["viviendas"] or 0 for d in viviendas)
            anos = "–".join(sorted({str(d.extra.get("ano")) for d in viviendas}))
            salida.append({"indicador": "Unidades nuevas con permiso de edificación", "unidad": "unidades",
                           "hoy": None, "con_aprobados": total, "con_en_tramite": None,
                           "estandar": "—", "fuente": INE["fuente"], "url": INE["url"], "fecha": anos,
                           "certeza": "aproximado",
                           "nota": "«Hoy» queda sin dato: la base de viviendas existentes (Censo 2024) no está conectada. "
                                   "«Con en trámite» también: los anteproyectos los tiene la Dirección de Obras."})
        else:
            salida.append({"indicador": "Unidades nuevas con permiso de edificación", "unidad": "unidades", "hoy": None,
                           "con_aprobados": None, "con_en_tramite": None, "estandar": "—", "fuente": INE["fuente"],
                           "url": INE["url"], "fecha": "", "certeza": "sin_dato", "nota": "Sin datos del INE para la comuna."})
    return salida


# ---------- fiscalizacion: promesa vs. historial ----------

def _normal(texto: str) -> str:
    return lentes._sin_tildes(str(texto or "")).strip()


def _buscar_unidad(slug: str, proyecto: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """(unidad SMA, proyecto SEIA) por id («seia:891», «sma:10522», «891») o por nombre."""
    clave = proyecto.split(":", 1)[-1].strip()
    prefijo = proyecto.split(":", 1)[0] if ":" in proyecto else ""
    unidades = _leer(slug, "sma_unidades.json") or []
    feats = [f.get("properties") or {} for f in _features(slug, "proyectos.geojson")]
    seia = next((p for p in feats if p.get("tipo") == "proyecto_seia" and str(p.get("id")) == clave), None) \
        if prefijo in ("", "seia") else None
    unidad = None
    if prefijo in ("", "sma"):
        unidad = next((u for u in unidades if str(u.get("id")) == clave), None)
    if seia and not unidad:
        ids = set(seia.get("unidades_sma") or [])
        unidad = next((u for u in unidades if str(u.get("id")) in ids or
                       any(str(i.get("id_sea")) == clave for i in u.get("instrumentos") or [])), None)
    if not (seia or unidad) and len(clave) >= 4 and not clave.isdigit():
        q = _normal(clave)
        unidad = next((u for u in unidades if q in _normal(u.get("nombre"))), None)
        seia = next((p for p in feats if p.get("tipo") == "proyecto_seia" and q in _normal(p.get("nombre"))), None)
    return unidad, seia


def fiscalizacion(proyecto: str, zona: str = "") -> dict[str, Any]:
    """Lo que el proyecto prometió (su RCA) frente a lo que la SMA fiscalizó y sancionó."""
    slugs = [zona] if zona in lentes.precargas() else ([p["slug"] for p in [_zona(zona)] if p] or list(lentes.precargas()))
    for slug in slugs:
        unidad, seia = _buscar_unidad(slug, str(proyecto))
        if not (unidad or seia):
            continue
        fecha = lentes.precargas()[slug]["generado"]
        rca = [{"descripcion": i.get("descripcion"), "detalle": i.get("detalle") or "", "url": i.get("link") or "",
                "id_seia": i.get("id_sea")} for i in (unidad or {}).get("instrumentos") or [] if i.get("sigla") == "RCA"]
        if not rca and seia and seia.get("estado") == "Aprobado":
            rca = [{"descripcion": f"RCA del proyecto «{seia.get('nombre')}»", "detalle": "", "url": seia.get("link"),
                    "id_seia": seia.get("id")}]
        fisc = (unidad or {}).get("fiscalizaciones") or {}
        if isinstance(fisc, int):
            fisc = {"total": fisc}
        sanciones = [{"expediente": s.get("expediente"), "tipo": s.get("tipo"), "estado": s.get("estado"),
                      "inicio": _iso(s.get("inicio")), "termino": _iso(s.get("termino")), "pdc": s.get("pdc"),
                      "multa_uta": s.get("multa_uta"), "url": s.get("link"), "sancion": _sancionado([s])}
                     for s in (unidad or seia or {}).get("sancionatorios") or []]
        no_sabemos = [{"dato": "Las condiciones y compromisos de la RCA, uno por uno",
                       "solicitud": "Están en el PDF de la resolución (enlace en la RCA). La SMA fiscaliza esas "
                                    "condiciones: si ves un incumplimiento, puedes denunciarlo."}]
        if not unidad:
            no_sabemos.append({"dato": "Fiscalizaciones de la SMA",
                               "solicitud": "La SMA no tiene una instalación asociada a este proyecto en sus datos "
                                            "abiertos. Puedes preguntarle por transparencia si fue fiscalizado."})
        return {"encontrado": True, "precarga": slug,
                "proyecto": (seia or {}).get("nombre") or (unidad or {}).get("nombre"),
                "titular": (seia or {}).get("titular") or "",
                "id": f"seia:{seia['id']}" if seia else f"sma:{unidad['id']}",
                "unidad_sma": {k: unidad.get(k) for k in ("id", "nombre", "categoria", "subcategoria", "link", "lat",
                                                          "lon")} if unidad else None,
                "compromiso_rca": rca,
                "fiscalizaciones": {"total": fisc.get("total", 0), "por_anio": fisc.get("por_anio") or {},
                                    "ultimas": [{**u, "url": u.get("link")} for u in fisc.get("ultimas") or []][:5]},
                "sanciones": sanciones,
                "multa_total_uta": (unidad or seia or {}).get("multa_total_uta") or 0,
                "fuentes": [SEIA | {"fecha": fecha}, SMA | {"fecha": fecha}], "fecha": fecha, "no_sabemos": no_sabemos}
    return {"encontrado": False, "proyecto": proyecto,
            "no_sabemos": [{"dato": f"El proyecto «{proyecto}»",
                            "solicitud": "No está en las comunas precargadas. Búscalo en el SEIA "
                                         "(seia.sea.gob.cl) y en SNIFA (snifa.sma.gob.cl)."}]}


def promesa_vs_historial(slug: str, lat: float | None = None, lon: float | None = None, radio_m: int = 0,
                         maximo: int = 5) -> list[dict[str, Any]]:
    """Las instalaciones con historial de la precarga (más cercanas y con más sanciones primero), resumidas."""
    from hif.zona.recolectar import distancia_m
    resumen = _leer(slug, "resumen.json") if slug else None
    if not resumen:
        return []
    fecha = resumen.get("generado") or ""
    filas = []
    for u in resumen.get("promesa_vs_historial") or []:
        d = distancia_m(lat, lon, u["lat"], u["lon"]) if lat is not None and u.get("lat") is not None else None
        if radio_m and d is not None and d > max(radio_m, 5000):
            continue
        sancion = _sancionado(u.get("sancionatorios"))
        filas.append((not sancion, -(u.get("multa_total_uta") or 0), -(u.get("fiscalizaciones") or 0), d or 0, u))
    salida = []
    for *_, u in sorted(filas, key=lambda x: x[:4])[:maximo]:
        salida.append({
            "proyecto": (u.get("proyectos_seia") or [{}])[0].get("nombre") or u.get("unidad"),
            "unidad": u.get("unidad"), "id": f"sma:{u.get('id_sma')}", "categoria": u.get("subcategoria") or u.get("categoria"),
            "lat": u.get("lat"), "lon": u.get("lon"), "url": u.get("link_sma"),
            "compromiso_rca": [{"descripcion": r.get("descripcion"), "url": r.get("link")} for r in u.get("rca") or []],
            "fiscalizaciones": u.get("fiscalizaciones") or 0,
            "sanciones": [{"expediente": s.get("expediente"), "estado": s.get("estado"), "inicio": _iso(s.get("inicio")),
                           "multa_uta": s.get("multa_uta"), "url": s.get("link"), "sancion": _sancionado([s])}
                          for s in u.get("sancionatorios") or []],
            "multa_total_uta": u.get("multa_total_uta") or 0, "fuente": SMA["fuente"], "fecha": fecha})
    return salida


# ---------- datos de la precarga para la ficha (citables) ----------

def datos_precarga(lugar: Lugar) -> list[Dato]:
    """Los resúmenes de SEIA, SMA, SUBPESCA y MMA como datos de la ficha, con fuente y fecha de la precarga."""
    precarga = _zona(lugar.comuna, lugar.lat, lugar.lon)
    if not precarga:
        return []
    slug, comuna, fecha = precarga["slug"], precarga["comuna"], precarga["generado"]
    resumen = _leer(slug, "resumen.json") or {}
    datos: list[Dato] = []
    seia = resumen.get("seia") or {}
    por_estado = seia.get("por_estado") or {}
    if seia:
        datos.append(Dato("seia.resumen", capa="construccion", etiqueta="Proyectos en el SEIA", fecha=fecha, **SEIA,
                          valor=f"El SEIA registra {_miles(seia.get('proyectos') or 0)} proyectos en la comuna de "
                                f"{comuna}: {_miles(por_estado.get('Aprobado', 0))} aprobados y "
                                f"{_miles(seia.get('en_calificacion') or 0)} en calificación.",
                          extra={"por_estado": por_estado}))
        en_cal = [f["properties"] for f in _features(slug, "proyectos.geojson")
                  if (f.get("properties") or {}).get("tipo") == "proyecto_seia"
                  and _ESTADO_SEIA.get(str(f["properties"].get("estado") or "").lower()) == "en_tramite"]
        for p in en_cal[:5]:
            datos.append(Dato(f"seia.en_calificacion_{p.get('id')}", capa="construccion", etiqueta="En evaluación ambiental",
                              fuente=SEIA["fuente"], url=p.get("link") or SEIA["url"], fecha=fecha,
                              responsable=SEIA["responsable"],
                              valor=f"«{p.get('nombre')}», de {p.get('titular')}, está en calificación en el SEIA "
                                    f"desde el {_iso(p.get('fecha_presentacion'))} ({p.get('presentacion')}, inversión "
                                    f"declarada de {p.get('inversion_mmusd')} millones de USD).",
                              certeza="oficial" if p.get("certeza_ubicacion") == "✔" else "aproximado",
                              advertencia="" if p.get("certeza_ubicacion") == "✔" else
                              "Ubicación aproximada (centro de la comuna).",
                              puntos=[{"lat": p["lat"], "lon": p["lon"], "tipo": "proyecto", "etiqueta": p.get("nombre")}]
                              if p.get("certeza_ubicacion") == "✔" else []))
    sma = resumen.get("sma") or {}
    if sma:
        datos.append(Dato("sma.resumen", capa="alertas", etiqueta="Fiscalización ambiental (SMA)", fecha=fecha, **SMA,
                          valor=f"La SMA registra {_miles(sma.get('unidades') or 0)} instalaciones fiscalizables en "
                                f"{comuna}, con {_miles(sma.get('fiscalizaciones') or 0)} fiscalizaciones, "
                                f"{_miles(sma.get('sancionatorios') or 0)} procedimientos sancionatorios y multas por "
                                f"{_miles(sma.get('multa_total_uta') or 0)} UTA.", tema="industrial"))
    for u in promesa_vs_historial(slug, maximo=3):
        con_sancion = [s for s in u["sanciones"] if s["sancion"]]
        if not con_sancion:
            continue
        s = con_sancion[0]
        datos.append(Dato(f"sma.sancion_{u['id'].split(':')[-1]}", capa="alertas", etiqueta="Sanción de la SMA",
                          fuente=SMA["fuente"], url=s.get("url") or u["url"], fecha=fecha, responsable=SMA["responsable"],
                          # Frases cortas: la explicación las cita literal y el verificador no acepta citas recortadas.
                          valor=f"La SMA sancionó a «{u['unidad']}»"
                                + (f" con una multa de {_miles(s['multa_uta'])} UTA." if s.get("multa_uta") else ".")
                                + f" Expediente {s['expediente']}, iniciado el {s['inicio']}. Fiscalizaciones de la "
                                  f"SMA a esta instalación: {u['fiscalizaciones']}.",
                          # El rubro va aparte: pegado a la sanción, el modelo lo leía como su causa («por ser…»).
                          extra={"rubro": u.get("categoria")},
                          puntos=[{"lat": u["lat"], "lon": u["lon"], "tipo": "proyecto", "etiqueta": u["unidad"]}]
                          if u.get("lat") is not None else []))
    otorgadas = _features(slug, "concesiones_acuicultura.geojson")
    if otorgadas:
        grupos: dict[str, int] = {}
        for f in otorgadas:
            g = str(f["properties"].get("T_GRUPOESPECIE") or "otros").lower()
            grupos[g] = grupos.get(g, 0) + 1
        tramite = _features(slug, "solicitudes_acuicultura.geojson")
        orden = sorted(grupos.items(), key=lambda x: -x[1])
        detalle = ", ".join(f"{n} de {g}" for g, n in orden[:-1]) + f" y {orden[-1][1]} de {orden[-1][0]}" \
            if len(orden) > 1 else f"{orden[0][1]} de {orden[0][0]}"
        datos.append(Dato("acuicultura.resumen", capa="construccion", etiqueta="Acuicultura", fecha=fecha, **SUBPESCA,
                          valor=f"SUBPESCA registra {len(otorgadas)} concesiones de acuicultura otorgadas en {comuna}: "
                                f"{detalle}. Además, hay {len(tramite)} solicitudes de concesión de acuicultura en "
                                f"trámite en {comuna}.",
                          extra={"grupos": grupos, "solicitudes": len(tramite)}))
    protegidas = _features(slug, "areas_protegidas.geojson")
    if protegidas:
        humedales = sum(1 for f in protegidas if "humedal" in str(f["properties"].get("tipo") or "").lower())
        cerca = sum(1 for f in protegidas if f["properties"].get("concesiones_a_menos_de_2km"))
        datos.append(Dato("areas_protegidas.resumen", capa="entorno", etiqueta="Áreas protegidas", fecha=fecha, **MMA,
                          valor=f"El Ministerio del Medio Ambiente registra {len(protegidas)} áreas protegidas a menos "
                                f"de 30 km del centro de {comuna}, {humedales} de ellas humedales; {cerca} tienen "
                                f"concesiones de acuicultura a menos de 2 km."))
    return datos
