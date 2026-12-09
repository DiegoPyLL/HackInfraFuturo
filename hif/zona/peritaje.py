"""Peritaje ciudadano: lo que revisa un perito, además de la norma y los proyectos, con fuentes oficiales.

Recolectores en vivo (servicios ArcGIS públicos, sin llave):

- `tsunami`: área a evacuar de SENAPRED y profundidad de inundación de las cartas del SHOA (vía BCN).
- `volcan`: áreas de peligro volcánico y volcanes activos de SENAPRED (mapas de Sernageomin).
- `quebradas`: quebradas, esteros y ríos a menos de 300 m (OpenStreetMap: aproximado, no hay capa oficial).
- `agua`: decretos de escasez hídrica, agotamiento y restricción de acuíferos (DGA), territorio operacional de la
  sanitaria (SISS) y sistemas de agua potable rural (DOH).
- `contaminacion`: zonas saturadas o latentes (MMA) y zonificación de ruido (SMA), de la IDE de la SMA.

Recolectores sobre archivos nacionales (`hif.zona.cercanos`, data/nacional/):

- `servicios`: colegios (MINEDUC), salud (MINSAL) y Carabineros cercanos.
- `emisiones`: emisiones al aire declaradas al RETC (MMA) cerca del lugar.
- `comuna`: Censo 2024 (agua, alcantarillado, internet, leña), casos policiales (CEAD), ICVU y norma lumínica.

Todos usan `recolectar._get`/`_consulta` (los tests los reemplazan) y devuelven `Dato`s citables, como el resto de la
ficha. Lo que no hay se dice como «sin dato», nunca como «no hay riesgo».
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from hif.zona import cercanos
from hif.zona import recolectar as rc
from hif.zona.tipos import Dato, Lugar

SENAPRED = "https://services5.arcgis.com/i7S5PSnIJAUcWvSE/ArcGIS/rest/services"
TSUNAMI = f"{SENAPRED}/Amenaza_por_Tsunami_2024/FeatureServer/3"
VOLCAN_AREAS = f"{SENAPRED}/AMENAZA_VOLC%C3%81NICA_2024/FeatureServer/2"
VOLCANES = f"{SENAPRED}/AMENAZA_VOLC%C3%81NICA_2024/FeatureServer/3"
VISOR_SENAPRED = "https://senapred.cl/visor-preparado/"
SHOA = "https://arcgiswebad.bcn.cl/arcgis/rest/services/SIIT/Tsunamis/FeatureServer/1"
SHOA_CITSU = "https://www.shoa.cl/php/citsu.php"
MOP = "https://rest-sit.mop.gob.cl/arcgis/rest/services"
ESCASEZ = f"{MOP}/DGA/Decretos_Escasez_Hidrica/MapServer/0"
AGOTAMIENTO = f"{MOP}/DGA/Declaracion_de_Agotamiento/MapServer/0"
RESTRICCION = f"{MOP}/DGA/Areas_de_Restriccion_y_Zonas_de_Prohibicion/MapServer/0"
APR = f"{MOP}/DOH/APR/MapServer/0"
SISS = ("https://services5.arcgis.com/XizgAQ0wnOHjuKcQ/arcgis/rest/services/Territorios_Operacionales_2026/"
        "FeatureServer/6")
SMA_IDE = "https://ideserver.sma.gob.cl/arcgis/rest/services/IDE/Monitoreo_ambiental/MapServer"
OVERPASS = "https://overpass-api.de/api/interpreter"
AGENCIA = "https://www.agenciaeducacion.cl/categoria_desempeno/"

RADIO_TSUNAMI_M = 1000
RADIO_VOLCANES_M = 30000
RADIO_QUEBRADAS_M = 300
RADIO_APR_M = 3000
RADIO_EMISIONES_M = 5000

R_SENAPRED = "Servicio Nacional de Prevención y Respuesta ante Desastres (SENAPRED)"
R_DGA = "Dirección General de Aguas (DGA, MOP)"


def _pct(parte: float, total: float) -> str:
    return f"{100 * parte / total:.1f} %".replace(".", ",") if total else "?"


def _fecha_ms(ms: Any) -> str:
    try:
        return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).date().isoformat()
    except (TypeError, ValueError, OSError):
        return ""


def _attrs(filas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [f.get("attributes") or {} for f in filas]


def _en_caja(url: str, lugar: Lugar, radio_m: float, servicio: str) -> list[dict[str, Any]]:
    """Capas de puntos que no aceptan `distance` (el servidor del MOP): se pide un rectángulo y se mide aquí."""
    g = radio_m / 111000
    caja = {"xmin": lugar.lon - g * 1.5, "ymin": lugar.lat - g, "xmax": lugar.lon + g * 1.5, "ymax": lugar.lat + g,
            "spatialReference": {"wkid": 4326}}
    datos = rc._get(servicio, f"{url}/query", {
        "geometry": json.dumps(caja), "geometryType": "esriGeometryEnvelope", "inSR": 4326, "outSR": 4326,
        "spatialRel": "esriSpatialRelIntersects", "outFields": "*", "returnGeometry": "true", "f": "json",
        "resultRecordCount": 200})
    return datos.get("features") or []


# ---------- tsunami ----------

def tsunami(lugar: Lugar) -> list[Dato]:
    base = dict(capa="alertas", tema="tsunami", fuente="SENAPRED · Amenaza por tsunami (área a evacuar)",
                url=VISOR_SENAPRED, responsable=R_SENAPRED)
    dentro = _attrs(rc._consulta(TSUNAMI, lugar, 0, "senapred"))
    datos: list[Dato] = []
    if dentro:
        sector = dentro[0].get("sector") or lugar.comuna
        datos.append(Dato("tsunami.zona", etiqueta="Tsunami · tu lugar", extra={"hallazgo": True}, **base,
                          valor=f"El lugar está dentro del área que SENAPRED manda evacuar ante una alerta de tsunami "
                                f"(sector {sector}). La zona segura empieza sobre la cota de 30 metros.",
                          advertencia="Revisa tu vía de evacuación y el punto de encuentro en el Visor Chile Preparado."))
    else:
        cerca = _attrs(rc._consulta(TSUNAMI, lugar, RADIO_TSUNAMI_M, "senapred"))
        if cerca:
            datos.append(Dato("tsunami.zona", etiqueta="Tsunami", **base,
                              valor=f"El lugar no está en el área de evacuación por tsunami de SENAPRED, pero esa área "
                                    f"empieza a menos de {rc._distancia_txt(RADIO_TSUNAMI_M)} (sector "
                                    f"{cerca[0].get('sector') or lugar.comuna})."))
        else:
            return [Dato("tsunami.zona", etiqueta="Tsunami", **base,
                         valor=f"El lugar no está en un área de evacuación por tsunami de SENAPRED, ni a menos de "
                               f"{rc._distancia_txt(RADIO_TSUNAMI_M)}.")]
    for a in _attrs(rc._consulta(SHOA, lugar, 0, "bcn")):
        profundidad = rc._limpio(a.get("inund_mts")).replace("Profundidad de la inundación: ", "")
        carta = rc._limpio(a.get("folderpath")).split("/")[0].replace("_", " ")
        if profundidad:
            datos.append(Dato("tsunami.profundidad", capa="alertas", etiqueta="Tsunami · profundidad estimada",
                              tema="tsunami", certeza="aproximado", url=SHOA_CITSU,
                              fuente="SHOA · Cartas de inundación por tsunami (compiladas por la BCN)",
                              responsable="Servicio Hidrográfico y Oceanográfico de la Armada (SHOA)",
                              valor=f"La carta de inundación por tsunami del SHOA ({carta}) estima en este punto una "
                                    f"profundidad de inundación de {profundidad}.",
                              advertencia="Copia de la BCN de 2017: el SHOA publica las cartas vigentes en su sitio."))
            break
    return datos


# ---------- volcanes ----------

def volcan(lugar: Lugar) -> list[Dato]:
    base = dict(capa="alertas", tema="volcanico", url=VISOR_SENAPRED, responsable=R_SENAPRED,
                fuente="SENAPRED · Amenaza volcánica (mapas de peligro de Sernageomin)")
    volcanes = []
    for a in _attrs(rc._consulta(VOLCANES, lugar, RADIO_VOLCANES_M, "senapred")):
        if a.get("lat") and a.get("long"):
            d = rc.distancia_m(lugar.lat, lugar.lon, float(a["lat"]), float(a["long"]))
            volcanes.append((d, a))
    volcanes.sort(key=lambda x: x[0])
    rango = {"muy alta": 0, "alta": 1, "moderada": 2, "baja": 3, "muy baja": 4}

    def describir(d: float, a: dict[str, Any]) -> str:
        return (f"el volcán {a.get('volcan')}, a {rc._distancia_txt(d)} (peligrosidad "
                f"{str(a.get('categoria') or 'sin categoría').lower()} en el ranking de Sernageomin)")

    mas_cerca = ""
    if volcanes:
        mas_cerca = describir(*volcanes[0])
        peor = min(volcanes, key=lambda x: (rango.get(str(x[1].get("categoria") or "").lower(), 9), x[0]))
        if peor is not volcanes[0]:
            mas_cerca += f"; el de mayor peligrosidad cerca es {describir(*peor)}"
    orden = {"alto": 0, "medio": 1, "bajo": 2}
    areas = sorted({str(a.get("peligro") or "").lower() for a in _attrs(rc._consulta(VOLCAN_AREAS, lugar, 0, "senapred"))
                    } - {""}, key=lambda p: orden.get(p, 9))
    if areas:
        return [Dato("volcan.peligro", etiqueta="Peligro volcánico · tu lugar", extra={"hallazgo": True}, **base,
                     valor=f"El lugar está en un área de peligro volcánico {areas[0]} según SENAPRED."
                           + (f" El volcán activo más cercano es {mas_cerca}." if mas_cerca else ""),
                     advertencia="Revisa las vías de evacuación volcánica en el Visor Chile Preparado.")]
    if mas_cerca:
        return [Dato("volcan.cercano", etiqueta="Volcanes cercanos", **base,
                     valor=f"El lugar no está en un área de peligro volcánico de SENAPRED. A menos de "
                           f"{rc._distancia_txt(RADIO_VOLCANES_M)} está {mas_cerca}.")]
    return [Dato("volcan.cercano", etiqueta="Volcanes cercanos", **base,
                 valor=f"El lugar no está en un área de peligro volcánico de SENAPRED y no hay volcanes activos a "
                       f"menos de {rc._distancia_txt(RADIO_VOLCANES_M)}.")]


# ---------- quebradas ----------

def quebradas(lugar: Lugar) -> list[Dato]:
    """OpenStreetMap: no hay una red hidrográfica oficial consultable. Solo para una dirección o un sector."""
    if lugar.alcance == "comuna":
        return []
    consulta = (f'[out:json][timeout:10];way["waterway"~"^(stream|river|canal|ditch|drain)$"]'
                f"(around:{RADIO_QUEBRADAS_M},{lugar.lat},{lugar.lon});out tags center;")
    try:
        elementos = rc._get("overpass", OVERPASS, {"data": consulta}).get("elements") or []
    except Exception:  # noqa: BLE001  (Overpass se satura seguido: se dice, no bota la fuente)
        return [Dato("quebradas.cercanas", capa="alertas", etiqueta="Quebradas y cauces", certeza="sin_dato",
                     fuente="OpenStreetMap · cauces (waterway)", url="https://www.openstreetmap.org",
                     valor="OpenStreetMap no respondió: no pudimos revisar quebradas y cauces cercanos.")]
    cauces = []
    for e in elementos:
        tags, c = e.get("tags") or {}, e.get("center") or {}
        nombre = tags.get("name") or ""
        d = rc.distancia_m(lugar.lat, lugar.lon, c["lat"], c["lon"]) if c else RADIO_QUEBRADAS_M
        tipo = {"river": "río", "canal": "canal", "ditch": "acequia", "drain": "canal de desagüe"}.get(
            tags.get("waterway"), "quebrada o estero")
        cauces.append((d, nombre, tipo))
    base = dict(capa="alertas", certeza="aproximado", fuente="OpenStreetMap · cauces (waterway)",
                url="https://www.openstreetmap.org", responsable="OpenStreetMap (mapa colaborativo)",
                advertencia="Mapa colaborativo, no oficial: confirma en el plan regulador (áreas de riesgo) y en la "
                            "Dirección de Obras si el cauce tiene una franja de protección o riesgo de crecida.")
    if not cauces:
        return [Dato("quebradas.cercanas", etiqueta="Quebradas y cauces", tema="remocion", **base,
                     valor=f"OpenStreetMap no dibuja quebradas, esteros, ríos ni canales a menos de "
                           f"{rc._distancia_txt(RADIO_QUEBRADAS_M)} del lugar.")]
    cauces.sort()
    con_nombre = list(dict.fromkeys(f"{n} ({t}, a {rc._distancia_txt(d)})" for d, n, t in cauces if n))
    quebrada = any("quebrada" in n.lower() for _, n, _ in cauces) or any(t == "quebrada o estero" for *_, t in cauces)
    return [Dato("quebradas.cercanas", etiqueta="Quebradas y cauces", tema="remocion" if quebrada else "inundacion",
                 **base, valor=f"OpenStreetMap dibuja {len(cauces)} cauce{'s' if len(cauces) != 1 else ''} a menos de "
                               f"{rc._distancia_txt(RADIO_QUEBRADAS_M)} del lugar"
                               + (f": {'; '.join(con_nombre[:3])}." if con_nombre else ", sin nombre en el mapa."))]


# ---------- agua: disponibilidad, sanitaria y agua potable rural ----------

def agua(lugar: Lugar) -> list[Dato]:
    datos: list[Dato] = []
    dga = dict(capa="entorno", responsable=R_DGA)
    decretos = _attrs(rc._consulta(ESCASEZ, lugar, 0, "dga"))
    vigentes = [a for a in decretos if str(a.get("VIGENTE") or "").upper() in ("SI", "SÍ")]
    url_escasez = "https://dga.mop.gob.cl/administracionrecursoshidricos/decretosZonasEscasez/"
    if vigentes:
        a = max(vigentes, key=lambda x: x.get("FECHA_CADUCIDAD") or 0)
        datos.append(Dato("agua.escasez", etiqueta="Escasez hídrica · decreto vigente", fuente="DGA · Decretos de escasez hídrica",
                          url=a.get("LINK_DOC") or url_escasez, fecha=_fecha_ms(a.get("FECHA_DECRETO")),
                          extra={"hallazgo": True}, tema="agua", **dga,
                          valor=f"Rige el decreto de escasez hídrica N° {a.get('NUM_DECRETO')} de {a.get('ANO_DECRETO')} "
                                f"de la DGA, que incluye este lugar ({str(a.get('TERRITORIO') or '').lower()} de "
                                f"{a.get('NOM_TERRITORIO')}), hasta el {a.get('FT_CADUCIDAD')}."))
    elif decretos:
        ultimo = max(decretos, key=lambda x: x.get("FECHA_CADUCIDAD") or 0)
        anos = sorted({a.get("ANO_DECRETO") for a in decretos if a.get("ANO_DECRETO")})
        datos.append(Dato("agua.escasez", etiqueta="Escasez hídrica", fuente="DGA · Decretos de escasez hídrica",
                          url=url_escasez, **dga,
                          valor=f"No hay un decreto de escasez hídrica vigente en este lugar, pero la DGA lo incluyó en "
                                f"{len(decretos)} decreto{'s' if len(decretos) != 1 else ''} de escasez entre "
                                f"{anos[0]} y {anos[-1]}; el último venció el {ultimo.get('FT_CADUCIDAD')}."))
    else:
        datos.append(Dato("agua.escasez", etiqueta="Escasez hídrica", fuente="DGA · Decretos de escasez hídrica",
                          url=url_escasez, **dga,
                          valor="La DGA no registra decretos de escasez hídrica que incluyan este lugar."))
    for a in _attrs(rc._consulta(AGOTAMIENTO, lugar, 0, "dga"))[:1]:
        nombre = rc._attr(a, "NOMBRE", "NOM_CAUCE", "CAUCE", "NOM_CUENCA", "NOMBRE_AREA") or "un cauce"
        datos.append(Dato("agua.agotamiento", etiqueta="Agotamiento de aguas superficiales", fuente="DGA · Declaraciones de agotamiento",
                          url=AGOTAMIENTO, **dga,
                          valor=f"El lugar está en una zona con declaración de agotamiento de la DGA ({nombre}): no se "
                                f"otorgan nuevos derechos permanentes de aguas superficiales."))
    for a in _attrs(rc._consulta(RESTRICCION, lugar, 0, "dga"))[:1]:
        tipo = rc._limpio(a.get("TIPO_LIMIT")) or "Área de restricción"
        prohibicion = "prohibici" in tipo.lower()
        datos.append(Dato("agua.acuifero", etiqueta="Agua subterránea", fuente="DGA · Áreas de restricción y zonas de prohibición",
                          url=RESTRICCION, fecha=_fecha_ms(a.get("F_PUB_DO")), tema="agua",
                          extra={"hallazgo": prohibicion}, **dga,
                          valor=f"El acuífero bajo el lugar (sector «{rc._limpio(a.get('SHAC'))}», {rc._limpio(a.get('NOM_ACUIF'))}) "
                                f"es «{tipo}» de la DGA (resolución {a.get('RES_DGA')}): "
                                + ("no se otorgan nuevos derechos de aguas subterráneas."
                                   if prohibicion else "hay más demanda que agua disponible y los derechos nuevos "
                                                       "son solo provisionales.")))
    siss = _attrs(rc._consulta(SISS, lugar, 0, "siss"))
    if siss:
        a = siss[0]
        empresa = rc._limpio(a.get("EMPRESA")).title()
        datos.append(Dato("agua.sanitaria", etiqueta="Agua potable y alcantarillado", url=SISS,
                          fuente="SISS · Territorios operacionales 2026", capa="entorno",
                          responsable="Superintendencia de Servicios Sanitarios (SISS)",
                          valor=f"El lugar está dentro del territorio operacional de {empresa} (localidad "
                                f"{rc._limpio(a.get('LOCALIDAD')).title()}): la sanitaria debe dar agua potable y "
                                f"alcantarillado a quien lo pida dentro de ese territorio.",
                          advertencia="La calidad del agua potable la fiscaliza la SISS con la norma NCh 409. Para "
                                      "construir, pide el certificado de factibilidad a la sanitaria."))
    else:
        rurales = []
        for f in _en_caja(APR, lugar, RADIO_APR_M, "doh"):
            a = f.get("attributes") or {}
            lat, lon = a.get("LATITUD"), a.get("LONGITUD")
            if lat and lon:
                rurales.append((rc.distancia_m(lugar.lat, lugar.lon, float(lat), float(lon)), a))
        rurales.sort(key=lambda x: x[0])
        texto = ("El lugar está fuera de los territorios operacionales de las sanitarias (SISS): el agua potable no la "
                 "garantiza una sanitaria y depende de un sistema rural, un pozo o camión aljibe.")
        if rurales and rurales[0][0] <= RADIO_APR_M:
            d, a = rurales[0]
            texto += (f" El sistema de agua potable rural más cercano es «{rc._limpio(a.get('NOMBRE_SSR')).title()}», a "
                      f"{rc._distancia_txt(d)}, con {rc._miles(a.get('CANT_ARR') or 0)} arranques.")
        datos.append(Dato("agua.rural", etiqueta="Agua potable", fuente="SISS · Territorios operacionales y DOH · Agua potable rural",
                          url=APR, capa="entorno", tema="agua",
                          responsable="SISS y Dirección de Obras Hidráulicas (DOH, MOP)", valor=texto,
                          advertencia="Pide al comité o cooperativa de agua potable rural la factibilidad antes de "
                                      "comprar o construir."))
    return datos


# ---------- contaminación: zona saturada y ruido ----------

def contaminacion(lugar: Lugar) -> list[Dato]:
    base = dict(capa="entorno", responsable="Ministerio del Medio Ambiente y Superintendencia del Medio Ambiente",
                fuente="SMA · IDE, monitoreo ambiental")
    datos: list[Dato] = []
    for a in _attrs(rc._consulta(f"{SMA_IDE}/8", lugar, 0, "sma"))[:1]:
        tipo = rc._limpio(a.get("zona_decla")) or "Saturada"
        contaminantes = rc._limpio(a.get("contaminan")).replace(" - ", ", ")
        datos.append(Dato("contaminacion.zona_saturada", etiqueta="Zona saturada o latente", url=f"{SMA_IDE}/8",
                          fecha=_fecha_ms(a.get("fecha_de_p")), tema="agua",
                          extra={"hallazgo": "saturada" in tipo.lower()}, **base,
                          valor=f"El lugar está en una zona declarada «{tipo}» ({rc._limpio(a.get('nombre_zon'))}) por "
                                f"{contaminantes}, según el {rc._limpio(a.get('decreto_zo'))}.",
                          advertencia="Saturada: se superan normas de calidad del aire; latente: se está entre el 80 % "
                                      "y el 100 % de la norma. Ambas obligan a un plan de prevención o descontaminación."))
    for a in _attrs(rc._consulta(f"{SMA_IDE}/9", lugar, 0, "sma"))[:1]:
        if a.get("Zona") and a.get("Limite_dia"):
            datos.append(Dato("contaminacion.ruido", etiqueta="Zonificación de ruido", url=f"{SMA_IDE}/9", **base,
                              certeza="aproximado",
                              valor=f"Según la zonificación de ruido de la SMA, el lugar está en {a['Zona']}: el ruido "
                                    f"de fuentes fijas no puede superar {a['Limite_dia']} dB(A) de día ni "
                                    f"{a.get('Limite_noche')} dB(A) de noche (D.S. 38/2011).",
                              advertencia="La SMA homologa la zona según el plan regulador; confírmala en la Dirección de "
                                          "Obras antes de una denuncia."))
    return datos


# ---------- archivos nacionales: emisiones, servicios y la comuna ----------

def _base_nacional(nombre: str, capa: str = "entorno") -> dict[str, str]:
    f = cercanos.fuente(nombre)
    return dict(capa=capa, fuente=f["fuente"], url=f["url"], fecha=f["fecha"], responsable=f["responsable"])


def emisiones(lugar: Lugar) -> list[Dato]:
    if not cercanos.tabla("emisiones_retc"):
        return []
    filas = cercanos.cerca("emisiones_retc", lugar.lat, lugar.lon, RADIO_EMISIONES_M)
    base = _base_nacional("emisiones_retc")
    if not filas:
        return [Dato("emisiones.retc", etiqueta="Emisiones industriales declaradas", **base,
                     valor=f"Ningún establecimiento declara al RETC emisiones al aire de material particulado, NOx o SO2 "
                           f"a menos de {rc._distancia_txt(RADIO_EMISIONES_M)} del lugar.")]

    def carga(f: dict[str, str]) -> float:
        return sum(cercanos.numero(f[c]) for c in ("mp25_t", "nox_t", "so2_t"))

    mayores = sorted(filas, key=lambda x: -carga(x[1]))[:3]
    detalle = []
    for d, f in mayores:
        detalle.append(f"{f['establecimiento']} ({f['rubro'].lower()}, a {rc._distancia_txt(d)}): "
                       f"MP2,5 {_t(f['mp25_t'])}, NOx {_t(f['nox_t'])} y SO2 {_t(f['so2_t'])} al año")
    puntos = [{"lat": float(f["lat"]), "lon": float(f["lon"]), "tipo": "emision", "peso": max(carga(f), 0.1),
               "etiqueta": f"{f['establecimiento']} · {f['rubro']} · MP2,5 {_t(f['mp25_t'])}, NOx {_t(f['nox_t'])}, "
                           f"SO2 {_t(f['so2_t'])} por año"} for _, f in filas[:60]]
    ano = filas[0][1].get("ano") or ""
    return [Dato("emisiones.retc", etiqueta="Emisiones industriales declaradas", puntos=puntos, **base,
                 valor=f"A menos de {rc._distancia_txt(RADIO_EMISIONES_M)} hay {len(filas)} establecimiento"
                       f"{'s' if len(filas) != 1 else ''} que declaran emisiones al aire al RETC en {ano}. Los que más "
                       f"emiten: {'; '.join(detalle)}.",
                 advertencia="Son toneladas declaradas por las empresas y validadas por el MMA, no mediciones de lo que "
                             "se respira en el lugar.")]


CUARTELES = {"reten": ("retén", "retenes"), "comisaria": ("comisaría", "comisarías"),
             "subcomisaria": ("subcomisaría", "subcomisarías"), "tenencia": ("tenencia", "tenencias"),
             "tenencia carreteras": ("tenencia de carreteras", "tenencias de carreteras")}


def _cuartel(tipo: str, n: int = 1) -> str:
    uno, varios = CUARTELES.get(tipo.lower(), (tipo.lower(), tipo.lower()))
    return uno if n == 1 else varios


def _n(n: int, uno: str, varios: str) -> str:
    return f"{n} {uno if n == 1 else varios}"


def _prestador(f: dict[str, str]) -> str:
    p = (f.get("prestador") or "").lower()
    return f" ({p})" if p in ("público", "privado") else ""


def _t(texto: str) -> str:
    v = cercanos.numero(texto)
    if v >= 10:
        return f"{rc._miles(v)} t"
    return f"{v:.1f} t".replace(".", ",") if v >= 0.1 else "menos de 0,1 t"


def _lista(filas: list[tuple[float, dict[str, str]]], formato) -> str:
    return "; ".join(formato(d, f) for d, f in filas)


def servicios(lugar: Lugar) -> list[Dato]:
    datos: list[Dato] = []
    if lugar.alcance == "comuna" or lugar.lat is None:
        return servicios_comuna(lugar.comuna)
    radio = 1000 if lugar.alcance == "punto" else 2000
    if cercanos.tabla("escuelas"):
        filas = cercanos.cerca("escuelas", lugar.lat, lugar.lon, radio)
        base = _base_nacional("escuelas")
        puntos = [{"lat": float(f["lat"]), "lon": float(f["lon"]), "tipo": "escuela", "peso": 1,
                   "etiqueta": f"{f['nombre']} · {f['dependencia']} · {f['niveles'].replace('|', ', ')} · RBD {f['rbd']}"}
                  for _, f in filas[:80]]
        if filas:
            tipos: dict[str, int] = {}
            for _, f in filas:
                tipos[f["dependencia"]] = tipos.get(f["dependencia"], 0) + 1
            reparto = ", ".join(f"{n} {t}" for t, n in sorted(tipos.items(), key=lambda x: -x[1]))
            valor = (f"A menos de {rc._distancia_txt(radio)} hay {len(filas)} establecimiento"
                     f"{'s' if len(filas) != 1 else ''} educacional{'es' if len(filas) != 1 else ''} funcionando "
                     f"({reparto}). Los más cercanos: "
                     + _lista(filas[:3], lambda d, f: f"{f['nombre']} ({f['niveles'].replace('|', ', ') or 'sin niveles'}"
                                                       f", {f['pago_mensual'] or 'pago sin informar'}, a "
                                                       f"{rc._distancia_txt(d)}, RBD {f['rbd']})") + ".")
        else:
            d, f = cercanos.cerca("escuelas", lugar.lat, lugar.lon)[0]
            valor = (f"No hay establecimientos educacionales a menos de {rc._distancia_txt(radio)}. El más cercano es "
                     f"{f['nombre']} ({f['dependencia']}), a {rc._distancia_txt(d)}.")
        datos.append(Dato("escuelas.cercanas", etiqueta="Colegios y jardines", puntos=puntos, **base, valor=valor,
                          advertencia=f"La categoría de desempeño de cada colegio se consulta con su RBD en {AGENCIA}"))
    if cercanos.tabla("salud"):
        base = _base_nacional("salud")
        partes, puntos = [], []
        for etiqueta, filtro in (("el hospital más cercano", lambda f: f["categoria"] == "hospital"),
                                 ("la atención primaria (CESFAM, CECOSF o posta) más cercana",
                                  lambda f: f["categoria"] == "aps"),
                                 ("la urgencia más cercana (SAPU, SAR, SUR o urgencia de hospital)",
                                  lambda f: f["categoria"] == "urgencia" or f["urgencia"] == "SI")):
            cerca = cercanos.cerca("salud", lugar.lat, lugar.lon, 0, filtro)[:1]
            for d, f in cerca:
                partes.append(f"{etiqueta} es {f['nombre']}{_prestador(f)}, a {rc._distancia_txt(d)}")
                puntos.append({"lat": float(f["lat"]), "lon": float(f["lon"]), "tipo": "salud", "peso": 1,
                               "etiqueta": f"{f['nombre']} · {f['tipo']} · {f['prestador']}"})
        if partes:
            texto = "; ".join(partes)
            datos.append(Dato("salud.cercana", etiqueta="Salud", puntos=puntos, **base,
                              valor=texto[:1].upper() + texto[1:] + ".",
                              advertencia="Distancia en línea recta, no por calle."))
    if cercanos.tabla("carabineros"):
        base = _base_nacional("carabineros")
        todos = cercanos.cerca("carabineros", lugar.lat, lugar.lon)
        if todos:
            d, f = todos[0]
            en_radio = sum(1 for x, _ in todos if x <= 3000)
            datos.append(Dato("carabineros.cercano", etiqueta="Carabineros", certeza="aproximado", **base,
                              puntos=[{"lat": float(f["lat"]), "lon": float(f["lon"]), "tipo": "comisaria", "peso": 1,
                                       "etiqueta": f"{f['nombre']} · {f['tipo']}"}],
                              valor=f"El cuartel de Carabineros más cercano es {f['nombre']} ({_cuartel(f['tipo'])}), "
                                    f"a {rc._distancia_txt(d)}; hay {_n(en_radio, 'cuartel', 'cuarteles')} a menos de "
                                    f"3 km.",
                              advertencia="Ubicación de la capa de Carabineros; distancia en línea recta. Emergencias: 133."))
    return datos


def servicios_comuna(comuna: str) -> list[Dato]:
    """Para una comuna entera: cuántos hay, no el más cercano a un centro que nadie habita."""
    datos: list[Dato] = []
    escuelas = cercanos.en_comuna("escuelas", comuna)
    if escuelas:
        tipos: dict[str, int] = {}
        for f in escuelas:
            tipos[f["dependencia"]] = tipos.get(f["dependencia"], 0) + 1
        datos.append(Dato("escuelas.comuna", etiqueta="Colegios y jardines de la comuna", **_base_nacional("escuelas"),
                          valor=f"En {comuna} funcionan {len(escuelas)} establecimientos educacionales: "
                                + ", ".join(f"{n} {t}" for t, n in sorted(tipos.items(), key=lambda x: -x[1])) + ".",
                          advertencia=f"La categoría de desempeño de cada colegio se consulta con su RBD en {AGENCIA}"))
    salud = cercanos.en_comuna("salud", comuna)
    if salud:
        n = {c: sum(1 for f in salud if f["categoria"] == c) for c in ("hospital", "clinica", "aps", "urgencia")}
        datos.append(Dato("salud.comuna", etiqueta="Salud en la comuna", **_base_nacional("salud"),
                          valor=f"En {comuna} hay {_n(n['hospital'], 'hospital', 'hospitales')}, "
                                f"{_n(n['clinica'], 'clínica', 'clínicas')}, {_n(n['aps'], 'centro', 'centros')} de "
                                f"atención primaria (CESFAM, CECOSF o postas) y {_n(n['urgencia'], 'urgencia', 'urgencias')}"
                                f" de atención primaria (SAPU, SAR o SUR)."))
    cuarteles = cercanos.en_comuna("carabineros", comuna)
    if cuarteles:
        tipos = {}
        for f in cuarteles:
            tipos[f["tipo"]] = tipos.get(f["tipo"], 0) + 1
        datos.append(Dato("carabineros.comuna", etiqueta="Carabineros en la comuna", certeza="aproximado",
                          **_base_nacional("carabineros"),
                          valor=f"En {comuna} hay {_n(len(cuarteles), 'cuartel', 'cuarteles')} de Carabineros: "
                                + ", ".join(f"{n} {_cuartel(t, n)}" for t, n in sorted(tipos.items(), key=lambda x: -x[1]))
                                + "."))
    return datos


def comuna(lugar: Lugar) -> list[Dato]:
    return datos_comuna(lugar.comuna)


def internet_fija(nombre: str) -> list[Dato]:
    """Internet fija en el hogar (SUBTEL, #99): conexiones residenciales de la comuna (✔) y proveedores con presencia
    en la región (≈: SUBTEL no publica empresas por comuna). Capa «conectividad» de la ficha."""
    from hif.lentes import conectividad as subtel
    c = subtel.de_comuna(nombre)
    if not c or not c.get("residenciales"):
        return []
    base = dict(capa="conectividad", fuente="SUBTEL · Series de conexiones de internet fija", url=subtel.PAGINA,
                responsable=subtel.RESPONSABLE)
    datos = [Dato("conectividad.internet_fija", etiqueta="Internet fija en el hogar (SUBTEL)", **base,
                  fecha=f"{c['mes']}-01", valor=subtel.frase_conexiones(c),
                  advertencia=" ".join(x for x in (c.get("advertencia"), "Son las conexiones que informan las "
                                       "empresas; algunas las asignan a la comuna de su cabecera.") if x))]
    if c.get("proveedores_region"):
        datos.append(Dato("conectividad.proveedores", etiqueta="Proveedores de internet fija (región)", **base,
                          fecha=f"{c.get('periodo_proveedores') or c['mes']}-01", certeza="aproximado",
                          valor=subtel.frase_proveedores(c),
                          extra={"proveedores": c["proveedores_region"], "rnc": subtel.RNC}))
    return datos


def datos_comuna(nombre: str) -> list[Dato]:
    """Lo que se sabe de la comuna entera: Censo 2024, casos policiales, ICVU y norma lumínica."""
    datos: list[Dato] = []
    if c := cercanos.de_comuna("censo2024_comunas", nombre):
        base = _base_nacional("censo2024_comunas")
        n = {k: cercanos.numero(v) for k, v in c.items() if k not in ("cut", "comuna", "region")}
        viv, hog = n["viviendas"], n["hogares"]
        datos.append(Dato("censo.agua", etiqueta="Origen del agua (Censo 2024)", **base,
                          tema="agua" if n["agua_camion"] / (viv or 1) >= 0.05 else "",
                          extra={"hallazgo": n["agua_camion"] / (viv or 1) >= 0.05},
                          valor=f"En {nombre}, el {_pct(n['agua_red'], viv)} de las viviendas recibe agua de la red "
                                f"pública; el {_pct(n['agua_pozo'], viv)}, de pozo o noria; el "
                                f"{_pct(n['agua_camion'], viv)}, de camión aljibe, y el {_pct(n['agua_rio'], viv)}, de "
                                f"río, vertiente, estero o lluvia (Censo 2024)."))
        datos.append(Dato("censo.alcantarillado", etiqueta="Alcantarillado (Censo 2024)", **base,
                          valor=f"En {nombre}, el {_pct(n['sh_alcantarillado'], viv)} de las viviendas tiene el baño "
                                f"conectado a alcantarillado; el {_pct(n['sh_fosa'], viv)}, a fosa séptica; el "
                                f"{_pct(n['sh_pozo_negro'], viv)}, a pozo negro, y el {_pct(n['sh_ninguno'], viv)} no "
                                f"tiene servicio higiénico (Censo 2024)."))
        datos.append(Dato("censo.internet", etiqueta="Internet en los hogares (Censo 2024)", **base,
                          valor=f"En {nombre}, el {_pct(n['internet_fija'], hog)} de los hogares tiene internet fija, el "
                                f"{_pct(n['internet_movil'], hog)} internet móvil y el "
                                f"{_pct(n['internet_satelital'], hog)} internet satelital (Censo 2024)."))
        if n["calef_lena"]:
            datos.append(Dato("censo.lena", etiqueta="Calefacción a leña (Censo 2024)", **base,
                              valor=f"En {nombre}, el {_pct(n['calef_lena'], hog)} de los hogares se calefacciona "
                                    f"principalmente con leña (Censo 2024)."))
    datos += internet_fija(nombre)
    if d := cercanos.de_comuna("delitos_comunas", nombre):
        base = _base_nacional("delitos_comunas")
        tasa = lambda k: rc._miles(cercanos.numero(d.get(k)))  # noqa: E731
        antes = cercanos.numero(d.get("tasa_total_anterior"))
        datos.append(Dato("seguridad.comuna", etiqueta=f"Casos policiales {d['ano']} (CEAD)", **base,
                          valor=f"En {nombre}, la tasa de casos policiales fue de {tasa('tasa_total')} por 100 mil "
                                f"habitantes en {d['ano']} (región: {tasa('tasa_region')}; país: {tasa('tasa_pais')}). "
                                f"Delitos violentos: {tasa('tasa_violentos')}; contra la propiedad no violentos: "
                                f"{tasa('tasa_propiedad')}."
                                + (f" En {int(d['ano']) - 1} la tasa total fue de {rc._miles(antes)}." if antes else ""),
                          advertencia="Casos policiales = denuncias + detenciones en flagrancia, para toda la comuna: "
                                      "no mide victimización ni dice nada de una calle o un barrio."))
    if i := cercanos.de_comuna("icvu_comunas", nombre):
        base = _base_nacional("icvu_comunas")
        datos.append(Dato("calidad_vida.icvu", etiqueta="Calidad de vida urbana (ICVU 2025)", certeza="aproximado", **base,
                          valor=f"En el Índice de Calidad de Vida Urbana 2025, {nombre} tiene nivel "
                                f"{i['nivel_2025'].lower()} (en 2015 era {i['nivel_2015'].lower()}).",
                          advertencia="Estudio de la CChC y la UC (no estadística oficial): mide condiciones urbanas "
                                      "(trabajo, servicios, movilidad, salud, vivienda), no la felicidad de las personas."))
    elif cercanos.tabla("icvu_comunas"):
        datos.append(Dato("calidad_vida.icvu", etiqueta="Calidad de vida urbana (ICVU 2025)", certeza="sin_dato",
                          **_base_nacional("icvu_comunas"),
                          valor=f"El Índice de Calidad de Vida Urbana 2025 no incluye a {nombre}: cubre 99 comunas "
                                f"(todas las de 50 mil habitantes o más y 9 más chicas)."))
    if v := cercanos.de_comuna("areas_verdes_comunas", nombre):
        base = _base_nacional("areas_verdes_comunas")
        m2 = cercanos.numero(v["m2_por_habitante"])
        if v.get("dudoso") == "True":
            datos.append(Dato("areas_verdes.comuna", etiqueta="Áreas verdes por habitante (SINIM)", certeza="sin_dato",
                              **base, valor=f"La superficie de áreas verdes que {nombre} declaró al SINIM cambió más de "
                                            f"5 veces de un año a otro: el dato no es confiable y no se usa.",
                              advertencia="Pide a la municipalidad la superficie de áreas verdes con mantenimiento."))
        else:
            datos.append(Dato("areas_verdes.comuna", etiqueta="Áreas verdes por habitante (SINIM)", certeza="aproximado",
                              **{**base, "fecha": f"{v['ano']}-12-31"},
                              valor=f"{nombre} declaró al SINIM {rc._miles(cercanos.numero(v['m2_areas_verdes']))} m² "
                                    f"de áreas verdes con mantenimiento en {v['ano']}: "
                                    f"{f'{m2:.1f}'.replace('.', ',')} m² por habitante según el Censo 2024 (el "
                                    f"estándar del SIEDU es 10 m² por habitante).",
                              advertencia="Dato que declara cada municipio: no incluye cerros, parques nacionales ni "
                                          "áreas verdes sin mantención."))
    from hif.zona import indice  # el índice lee los mismos archivos; se importa aquí para no cargarlo si no se usa
    if r := indice.texto_comuna(nombre):
        texto, falta = r
        datos.append(Dato("indice.comuna", etiqueta="Índice comparativo de comunas", certeza="aproximado",
                          capa="entorno", fuente="Índice comparativo «Lo que viene» (Censo 2024, CEAD, RETC, SINIM, "
                                                 "MINSAL, MINEDUC)",
                          url="https://github.com/VolutusDevelopment/Barrioscopio/blob/main/docs/INDICE.md",
                          responsable="Lo que viene (cálculo propio con bases oficiales)",
                          fecha=cercanos.fuente("delitos_comunas")["fecha"], valor=texto,
                          advertencia=(falta + " " if falta else "") + "No mide empleo, ingresos, negocios ni "
                                      "vivienda, que sí pesan en el ICVU."))
    from hif.zona import precios  # precio de la vivienda: eje aparte del índice, no entra a su puntaje
    if texto := precios.texto_comuna(nombre):
        f = precios.fuente("aguila" if precios.de_comuna(nombre)["valores"]["venta_m2"] is not None
                           else "sii_bienes_raices")
        datos.append(Dato("precios.comuna", etiqueta="Precio de la vivienda", certeza="aproximado", capa="entorno",
                          fuente="Índice de precios Aguila (CC BY 4.0) y SII, Estadísticas de Bienes Raíces",
                          url=f["url"], responsable="Aguila Inmobiliaria y Servicio de Impuestos Internos (SII)",
                          fecha=f["fecha"], valor=texto,
                          advertencia="Precios pedidos en avisos, no de compraventas cerradas. No entra al puntaje "
                                      "del índice: más caro no es mejor."))
    if cercanos.tabla("luminica_comunas"):
        base = _base_nacional("luminica_comunas", capa="norma")
        if cercanos.de_comuna("luminica_comunas", nombre):
            datos.append(Dato("luminica.norma", etiqueta="Norma lumínica", **base,
                              valor=f"{nombre} es Área Astronómica (D.S. 2/2023 MINCIENCIA): rige la exigencia más "
                                    f"estricta de la norma lumínica (D.S. 1/2022 MMA), que restringe la luz azul y la "
                                    f"que se emite hacia el cielo en alumbrado, avisos y faenas."))
        else:
            datos.append(Dato("luminica.norma", etiqueta="Norma lumínica", **base,
                              valor=f"En {nombre} rige la norma lumínica general (D.S. 1/2022 MMA, vigente desde el 19 "
                                    f"de octubre de 2024), que limita la luz que se emite hacia el cielo."))
    return datos


def locales(lugar: Lugar) -> list[Dato]:
    """Lo que sale de archivos (sin red): para el tablero cuando no viene la ficha completa."""
    salida = datos_comuna(lugar.comuna) if lugar.comuna else []
    if lugar.lat is not None:
        salida += servicios(lugar) + emisiones(lugar)
    return salida
