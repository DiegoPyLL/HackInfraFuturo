"""La API por comuna y recurso (`/v1/comunas/{comuna}/{recurso}`): lo precargado en `data/`, ordenado como pregunta la
gente («ñuñoa / hospitales») y con la misma envoltura en cada respuesta.

    GET /v1/comunas                         las 346, y cuáles tienen datos completos
    GET /v1/comunas/ñuñoa                   ficha: población, índice y recursos disponibles
    GET /v1/comunas/ñuñoa/hospitales        ?cercanos=true  ?tipo=…  ?estado=…  ?q=…  ?lat&lon&radio  ?formato=geojson

Cada respuesta trae `comuna`, `recurso`, `cobertura` (completa · parcial · sin_datos), `total`, `datos[]`, `fuentes[]`,
`certeza`, `consultado`, `no_sabemos[]` y `avisos[]`. Así la fuente y la certeza vienen siempre, se pregunte lo que se
pregunte. Las comunas de `data/lentes/` (345 de 346) tienen todos los recursos; el resto, el índice y los precios.

Sin red ni IA: todo sale de archivos. Para sumar un recurso, una entrada en `CATALOGO`; la API, Swagger y el MCP lo
toman solos. Los titulares que no se reconocen como empresa u organismo se ocultan (`privacidad.titular_publico`).
"""

from __future__ import annotations

import difflib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from hif import config
from hif.privacidad import titular_publico
from hif.zona import cercanos, lentes

LENTES_DIR = config.ROOT / "data" / "lentes"
INDICE = config.ROOT / "data" / "comunas" / "indice.json"
LIMITE_DEFECTO = 100
LIMITE_MAXIMO = 1000
CERTEZAS = {"✔": "oficial", "oficial": "oficial", "≈": "aproximado", "aproximado": "aproximado",
            "?": "sin_confirmar", "sin_dato": "sin_confirmar", "sin_confirmar": "sin_confirmar"}


class ComunaDesconocida(LookupError):
    def __init__(self, nombre: str, sugerencias: list[str]):
        super().__init__(nombre)
        self.nombre, self.sugerencias = nombre, sugerencias


class RecursoDesconocido(LookupError):
    def __init__(self, nombre: str, sugerencias: list[str]):
        super().__init__(nombre)
        self.nombre, self.sugerencias = nombre, sugerencias


# ---------- lectura con caché (se invalida si cambia el archivo) ----------

@lru_cache(maxsize=32)  # acotada: el servidor público tiene 512 MB y hay más de 7.000 archivos
def _json_cache(ruta: str, _mtime: float) -> Any:
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


def _leer(ruta: Path) -> Any:
    return _json_cache(str(ruta), ruta.stat().st_mtime) if ruta.is_file() else None


# ---------- comunas ----------

@lru_cache(maxsize=1)
def _indice_cache(_mtime: float) -> dict[str, Any]:
    return json.loads(INDICE.read_text(encoding="utf-8"))


def indice() -> dict[str, Any]:
    return _indice_cache(INDICE.stat().st_mtime) if INDICE.is_file() else {"comunas": {}, "fuentes": {}}


def _todas() -> dict[str, dict[str, Any]]:
    """clave ▶ {slug, nombre, cut, region, precargada, centroide, lente}. Las 346 del índice más las precargadas."""
    precargas = lentes.precargas()
    salida: dict[str, dict[str, Any]] = {}
    for cut, c in indice().get("comunas", {}).items():
        k = cercanos.clave(c["comuna"])
        salida[k] = {"slug": lentes.slug(c["comuna"]), "nombre": c["comuna"], "cut": cut, "region": c.get("region"),
                     "precargada": False, "centroide": None, "lente": None}
    for s, p in precargas.items():
        k = cercanos.clave(p["comuna"])
        base = salida.get(k) or {"slug": s, "nombre": p["comuna"], "cut": None, "region": None}
        salida[k] = {**base, "slug": s, "precargada": True, "centroide": p.get("centroide"), "lente": p.get("lente"),
                     "generado": p.get("generado")}
    return salida


def resolver(nombre: str) -> dict[str, Any]:
    """«ñuñoa», «Ñuñoa», «nunoa» o el código CUT ▶ la comuna. Si no existe, `ComunaDesconocida` con sugerencias."""
    texto = str(nombre or "").strip()
    todas = _todas()
    por_cut = {c["cut"]: c for c in todas.values() if c.get("cut")}
    if texto in por_cut:
        return por_cut[texto]
    k = cercanos.clave(texto.replace("_", " "))
    if k in todas:
        return todas[k]
    por_slug = {c["slug"]: c for c in todas.values()}
    if lentes.slug(texto) in por_slug:
        return por_slug[lentes.slug(texto)]
    parecidas = difflib.get_close_matches(k, list(todas), n=3, cutoff=0.6)
    raise ComunaDesconocida(texto, [todas[p]["nombre"] for p in parecidas])


def listar() -> list[dict[str, Any]]:
    filas = []
    for c in sorted(_todas().values(), key=lambda c: (not c["precargada"], c["nombre"])):
        filas.append({"slug": c["slug"], "nombre": c["nombre"], "cut": c["cut"], "region": c["region"],
                      "cobertura": "completa" if c["precargada"] else "parcial",
                      "url": f"/v1/comunas/{c['slug']}"})
    return filas


# ---------- fuentes ----------

def _fuente(fuente: str = "", url: str = "", responsable: str = "", fecha: str = "", consultado: str = "",
            certeza: str = "", nota: str = "") -> dict[str, str]:
    return {"fuente": fuente, "url": url, "responsable": responsable, "fecha": fecha, "consultado": consultado,
            "certeza": CERTEZAS.get(certeza, certeza), "nota": nota}


def _de_meta(m: dict[str, Any] | None) -> dict[str, str]:
    """Los metadatos de un archivo, en cualquiera de las formas que usan las precargas."""
    m = m or {}
    return _fuente(str(m.get("fuente") or m.get("nombre") or ""), str(m.get("url") or ""),
                   str(m.get("responsable") or ""), str(m.get("corte") or m.get("fecha_corte") or m.get("fecha") or ""),
                   str(m.get("consultado") or m.get("fecha_consulta") or m.get("leido") or ""),
                   str(m.get("certeza") or ""), str(m.get("nota") or m.get("advertencia") or ""))


def _de_lista(carpeta: Path, id_: str) -> dict[str, str]:
    """Una fuente de `fuentes.json` de la comuna («Nombre (https://…)»)."""
    for f in _leer(carpeta / "fuentes.json") or []:
        if f.get("id") == id_:
            nombre = str(f.get("nombre") or "")
            m = re.match(r"(.*?)\s*\((https?://[^)]+)\)?\s*$", nombre)
            return _fuente(m.group(1) if m else nombre, m.group(2) if m else "", consultado=str(f.get("leido") or ""))
    return _fuente(id_)


# ---------- extractores: (carpeta, comuna) ▶ (filas, fuentes, extra) ----------

Extraccion = tuple[list[dict[str, Any]], list[dict[str, str]], dict[str, Any]]


def _props(fc: dict[str, Any] | None) -> list[dict[str, Any]]:
    filas = []
    for f in (fc or {}).get("features") or []:
        p = dict(f.get("properties") or {})
        g = f.get("geometry") or {}
        if g.get("type") == "Point" and "lat" not in p:
            p["lon"], p["lat"] = g["coordinates"][:2]
        filas.append(p)
    return filas


def _salud(filtro: Callable[[dict[str, Any]], bool]) -> Callable[[Path, dict], Extraccion]:
    def leer(carpeta: Path, _c: dict) -> Extraccion:
        fc = _leer(carpeta / "salud.geojson")
        filas = [p | {"certeza": "oficial"} for p in _props(fc) if filtro(p)]
        return filas, [_de_meta((fc or {}).get("fuente"))], {}
    return leer


def _comisarias(carpeta: Path, _c: dict) -> Extraccion:
    fc = _leer(carpeta / "comisarias.geojson") or {}
    return _props(fc), [_de_meta(m) for m in (fc.get("fuentes") or {}).values()], {}


def _delitos(carpeta: Path, _c: dict) -> Extraccion:
    s = _leer(carpeta / "seguridad.json") or {}
    cead = s.get("cead") or {}
    filas = [{"anio": x.get("ano"), "tasa_comuna": x.get("comuna"), "tasa_region": x.get("region"),
              "tasa_pais": x.get("pais"), "certeza": "oficial"} for x in cead.get("serie") or []]
    return filas, [_de_meta(cead)], {"medida": cead.get("medida"), "avisos": [s["advertencia"]]
                                     if s.get("advertencia") else []}


def _proyectos(carpeta: Path, c: dict) -> Extraccion:
    from hif.zona import herramientas
    fc = _leer(carpeta / "proyectos.geojson") or {}
    filas = []
    for f in fc.get("features") or []:
        p = f.get("properties") or {}
        if p.get("tipo") != "proyecto_seia":
            continue
        fila = herramientas._proyecto(f, c["slug"], c.get("generado") or "") or {
            "id": f"seia:{p.get('id')}", "tipo": "proyecto_seia", "nombre": p.get("nombre"), "titular": p.get("titular"),
            "estado": "otro", "estado_fuente": p.get("estado") or "", "fecha": herramientas._iso(p.get("fecha_presentacion")),
            "url": p.get("link"), "lat": p.get("lat"), "lon": p.get("lon"),
            "certeza": p.get("certeza_ubicacion") or "≈", "inversion_mmusd": p.get("inversion_mmusd"),
            "tipologia": p.get("tipologia_descripcion") or ""}
        fila["titular"] = titular_publico(fila.get("titular"))
        fila["certeza_ubicacion"] = CERTEZAS.get(fila.pop("certeza", "≈"), "aproximado")
        fila["certeza"] = "oficial"  # el estado y el titular vienen del SEIA; la ubicación puede ser ≈
        filas.append(fila)
    return filas, [_de_lista(carpeta, "seia"), _de_lista(carpeta, "sma")], {}


def _unidades(carpeta: Path, _c: dict) -> Extraccion:
    filas = []
    for u in _leer(carpeta / "sma_unidades.json") or []:
        fz = u.get("fiscalizaciones") or {}
        filas.append({"id": f"sma:{u.get('id')}", "nombre": u.get("nombre"), "categoria": u.get("categoria"),
                      "subcategoria": u.get("subcategoria"), "lat": u.get("lat"), "lon": u.get("lon"),
                      "url": u.get("link"), "instrumentos": len(u.get("instrumentos") or []),
                      "fiscalizaciones": fz.get("total", 0) if isinstance(fz, dict) else fz,
                      "ultima_fiscalizacion": max((fz.get("por_anio") or {}), default=None) if isinstance(fz, dict)
                      else None,
                      "sancionatorios": len(u.get("sancionatorios") or []),
                      "multa_total_uta": u.get("multa_total_uta") or 0, "certeza": "oficial"})
    return filas, [_de_lista(carpeta, "sma")], {}


def _sanciones(carpeta: Path, _c: dict) -> Extraccion:
    filas = []
    for s in (_leer(carpeta / "sancionatorios_snifa.json") or {}).values():
        filas.append({"id": s.get("id"), "expediente": s.get("expediente"), "estado": s.get("estado"),
                      "inicio": s.get("inicio"), "termino": s.get("termino"), "multa_uta": s.get("multa_uta"),
                      "estado_pago": s.get("estado_pago"), "titular": titular_publico(s.get("titular")),
                      "unidad": (s.get("unidad") or {}).get("nombre"), "unidad_url": (s.get("unidad") or {}).get("link"),
                      "hechos": s.get("hechos") if isinstance(s.get("hechos"), int) else len(s.get("hechos") or []),
                      "url": s.get("url"), "leido": s.get("leido"), "certeza": "oficial"})
    filas.sort(key=lambda f: f.get("inicio") or "", reverse=True)
    return filas, [_de_lista(carpeta, "snifa_fichas")], {}


def _agua(carpeta: Path, _c: dict) -> Extraccion:
    filas = [{**d, "titular": titular_publico(d.get("titular")), "certeza": "oficial"}
             for d in _leer(carpeta / "agua.json") or []]
    return filas, [_de_lista(carpeta, "dga")], {}


def _geo_con_metadatos(archivo: str, clave: str = "metadatos") -> Callable[[Path, dict], Extraccion]:
    def leer(carpeta: Path, _c: dict) -> Extraccion:
        fc = _leer(carpeta / archivo) or {}
        meta = fc.get(clave) or {}
        fuentes = [_de_meta(f) for f in meta.get("fuentes") or []] or [_de_meta(meta) if meta else _de_meta(fc)]
        certeza = fuentes[0]["certeza"] if fuentes else ""
        filas = [p | ({"certeza": CERTEZAS.get(p["certeza"], p["certeza"])} if p.get("certeza") else
                      {"certeza": certeza}) for p in _props(fc)]
        extra = {k: meta[k] for k in ("total", "por_clase", "superficie_m2", "normas") if k in meta}
        return filas, fuentes, ({"resumen": extra} if extra else {})
    return leer


def _aire(carpeta: Path, _c: dict) -> Extraccion:
    a = _leer(carpeta / "aire.json") or {}
    filas = [{k: v for k, v in e.items() if k not in ("lat_utm", "lon_utm")} | {
        "certeza": CERTEZAS.get(e.get("certeza"), e.get("certeza") or "oficial")} for e in a.get("estaciones") or []]
    avisos = []
    if a.get("parametros_que_se_dejaron_de_medir_en_comuna"):
        avisos.append("Se dejaron de medir en la comuna: " + ", ".join(a["parametros_que_se_dejaron_de_medir_en_comuna"]))
    return filas, [_de_lista(carpeta, "sinca")], {
        "resumen": {"estaciones_en_comuna": a.get("estaciones_en_comuna"),
                    "parametros_medidos_hoy_en_comuna": a.get("parametros_medidos_hoy_en_comuna")},
        "avisos": avisos, "en_comuna": lambda f: f.get("en_comuna", True)}


def _relaves(carpeta: Path, _c: dict) -> Extraccion:
    r = _leer(carpeta / "relaves.json") or {}
    return [d | {"certeza": "oficial"} for d in r.get("depositos") or []], [_de_lista(carpeta, "relaves")], {
        "resumen": {"en_comuna": r.get("en_comuna"), "por_estado": r.get("por_estado"), "radio_km": r.get("radio_km")}}


def _internet(carpeta: Path, _c: dict) -> Extraccion:
    x = _leer(carpeta / "conectividad.json") or {}
    fila = {k: x.get(k) for k in ("mes", "residenciales", "residenciales_hace_un_ano", "totales")} | {"certeza": "oficial"}
    return ([fila] if x else []), [_de_lista(carpeta, "subtel_internet_fija")], {
        "resumen": {"serie_residenciales": x.get("serie_residenciales"), "tecnologias_region": x.get("tecnologias_region"),
                    "proveedores_region": x.get("proveedores_region")},
        "avisos": [x["advertencia"]] if x.get("advertencia") else []}


def _cobertura_movil(carpeta: Path, _c: dict) -> Extraccion:
    fc = _leer(carpeta / "cobertura_movil.geojson") or {}
    return [p | {"certeza": "aproximado"} for p in _props(fc)], [_de_meta(fc)], {}


def _luz(carpeta: Path, _c: dict) -> Extraccion:
    x = _leer(carpeta / "luz.json") or {}
    fila = {k: x.get(k) for k in ("anio", "fechas", "unidad", "producto", "capa_gibs")} | {
        "certeza": CERTEZAS.get(x.get("certeza"), "aproximado")}
    aviso = "Radiancia nocturna desde satélite: indica dónde hay luz, no mide la norma lumínica."
    return ([fila] if x else []), [_de_meta(x)], {"avisos": [aviso]}


def _censo(carpeta: Path, _c: dict) -> Extraccion:
    x = _leer(carpeta / "censo.json") or {}
    filas = []
    for tabla, valor in x.items():
        nombre = re.sub(r"^[A-Z]\d\.\d+\s+\d+\.\s*", "", tabla).rstrip(".")
        for v in (valor if isinstance(valor, list) else [valor]):
            if isinstance(v, dict):
                filas.append({"tabla": nombre, **v, "certeza": "oficial"})
    return filas, [_de_lista(carpeta, "censo2024")], {}


def _indicadores(carpeta: Path, c: dict) -> Extraccion:
    from hif.zona import herramientas
    r = herramientas.indicadores(c.get("lente") or "ciudad", c["slug"])
    filas = [t | {"certeza": CERTEZAS.get(t.get("certeza"), t.get("certeza"))} for t in r.get("tablero") or []]
    fuentes, vistas = [], set()
    for t in filas:
        if t.get("fuente") and t["fuente"] not in vistas:
            vistas.add(t["fuente"])
            fuentes.append(_fuente(t["fuente"], t.get("url") or "", t.get("responsable") or "", t.get("fecha") or ""))
    return filas, fuentes, {"resumen": {"escenarios": r.get("escenarios")}}


def _indice(_carpeta: Path | None, c: dict) -> Extraccion:
    i = indice()
    fila = (i.get("comunas") or {}).get(c.get("cut") or "")
    fuentes = [_de_meta(f) for f in (i.get("fuentes") or {}).values()]
    return ([fila | {"certeza": "oficial"}] if fila else []), fuentes, {"avisos": [i["nota"]] if i.get("nota") else []}


def _reportes(_carpeta: Path | None, c: dict) -> Extraccion:
    from hif import calle
    if not c.get("centroide"):
        return [], [], {}
    r = calle.reportes_vecinos(*c["centroide"], 6000, None, None)
    filas = [x | {"certeza": "sin_confirmar"} for x in r.get("reportes") or []]
    return filas, [_fuente("Capa Calle · reportes de vecinos", responsable="Lo que viene", certeza="sin_confirmar",
                           nota="Anónimos, se guardan 90 días.")], {
        "avisos": ["Reportes de vecinos: anónimos y NO verificados. Preséntalos como reportes, nunca como hechos."]}


def _vivienda(_carpeta: Path | None, c: dict) -> Extraccion:
    from hif.zona import precios
    if not precios.disponible():
        return [], [], {}
    r = precios.de_comuna(c["nombre"]) or {}
    valores, pct = r.get("valores") or {}, r.get("percentiles") or {}
    filas, fuentes, vistas = [], [], set()
    for ind in precios.indicadores():
        if valores.get(ind["id"]) is None:
            continue
        filas.append({"indicador": ind["id"], "nombre": ind["nombre"], "valor": round(valores[ind["id"]], 2),
                      "unidad": ind["unidad"], "percentil": pct.get(ind["id"]), "advertencia": ind["advertencia"],
                      "certeza": "oficial" if "SII" in ind["fuente"] else "aproximado"})
        if ind["fuente"] not in vistas:
            vistas.add(ind["fuente"])
            fuentes.append(_fuente(ind["fuente"], ind["url"], fecha=ind["fecha"]))
    aviso = ("El precio no entra al índice: «más caro» no es «mejor». El precio de mercado (avisos) solo está en las "
             "comunas con 30 avisos o más.")
    return filas, fuentes, {"avisos": [aviso]}


# ---------- catálogo ----------

@dataclass(frozen=True)
class Recurso:
    id: str
    grupo: str
    titulo: str
    descripcion: str
    leer: Callable[[Path | None, dict], Extraccion]
    filtros: tuple[str, ...] = ()           # campos por los que se puede filtrar con ?campo=valor
    todas: bool = False                      # también para comunas sin precarga
    archivo: str = ""                        # el archivo del que depende (para saber si está)
    ejemplo: str = field(default="", compare=False)


def _es(*valores: str) -> Callable[[dict[str, Any]], bool]:
    return lambda p: p.get("categoria") in valores


CATALOGO: dict[str, Recurso] = {r.id: r for r in [
    Recurso("salud", "Salud", "Establecimientos de salud",
            "Hospitales, clínicas, atención primaria (CESFAM, CECOSF, postas) y urgencias (SAPU, SAR) vigentes.",
            _salud(lambda p: True), ("categoria", "tipo", "prestador"), archivo="salud.geojson"),
    Recurso("hospitales", "Salud", "Hospitales", "Hospitales públicos y de las Fuerzas Armadas y de Orden.",
            _salud(_es("hospital")), ("prestador",), archivo="salud.geojson"),
    Recurso("cesfam", "Salud", "Atención primaria", "CESFAM, CECOSF y postas de salud rural.",
            _salud(_es("aps")), ("tipo",), archivo="salud.geojson"),
    Recurso("urgencias", "Salud", "Urgencias", "SAPU, SAR y hospitales o clínicas con servicio de urgencia.",
            _salud(lambda p: p.get("categoria") == "urgencia" or bool(p.get("urgencia"))), ("tipo",),
            archivo="salud.geojson"),
    Recurso("clinicas", "Salud", "Clínicas", "Clínicas privadas.", _salud(_es("clinica")), archivo="salud.geojson"),
    Recurso("comisarias", "Seguridad", "Comisarías y cuarteles",
            "Comisarías, subcomisarías, tenencias y retenes de Carabineros, y cuarteles de la PDI.",
            _comisarias, ("institucion", "tipo_unidad"), archivo="comisarias.geojson"),
    Recurso("delitos", "Seguridad", "Casos policiales",
            "Tasa anual de casos policiales (CEAD) de la comuna frente a la región y el país.", _delitos,
            archivo="seguridad.json"),
    Recurso("proyectos", "Proyectos", "Proyectos evaluados (SEIA)",
            "Proyectos del SEIA con su estado normalizado (aprobado, en_tramite, sancionado, otro), titular e inversión. "
            "Lo que viene a la comuna.", _proyectos, ("estado", "tipologia"), archivo="proyectos.geojson"),
    Recurso("unidades-fiscalizables", "Proyectos", "Unidades fiscalizables (SMA)",
            "Lo que fiscaliza la SMA en la comuna: fiscalizaciones, sancionatorios y multas de cada unidad.",
            _unidades, ("categoria", "subcategoria"), archivo="sma_unidades.json"),
    Recurso("sanciones", "Proyectos", "Procedimientos sancionatorios (SMA)",
            "Fichas del SNIFA: estado, multa, pago, titular y unidad. Lo más reciente primero.", _sanciones,
            ("estado", "estado_pago"), archivo="sancionatorios_snifa.json"),
    Recurso("derechos-agua", "Agua", "Derechos de agua (DGA)",
            "Derechos de aprovechamiento concedidos: uso, caudal, naturaleza y cuenca.", _agua,
            ("uso", "naturaleza", "tipo"), archivo="agua.json"),
    Recurso("calidad-agua", "Agua", "Estaciones de calidad del agua (DGA)",
            "Estaciones de la red hidrométrica con su vigencia. Los resultados de laboratorio se piden a la DGA.",
            _geo_con_metadatos("calidad_agua.geojson"), ("vigente", "medio"), archivo="calidad_agua.geojson"),
    Recurso("sanitario", "Agua", "Agua potable y alcantarillado (SISS)",
            "Territorios operacionales de las sanitarias, con cobertura de agua potable, alcantarillado y tratamiento.",
            _geo_con_metadatos("territorio_sanitario.geojson"), ("empresa",), archivo="territorio_sanitario.geojson"),
    Recurso("aire", "Entorno", "Calidad del aire (SINCA)",
            "Estaciones de monitoreo en la comuna y cerca, con lo que miden y si siguen activas.", _aire,
            archivo="aire.json"),
    Recurso("areas-verdes", "Entorno", "Plazas y parques",
            "Plazas y parques de OpenStreetMap con su superficie. No es el catastro municipal.",
            _geo_con_metadatos("areas_verdes.geojson", "metadata"), ("clase",), archivo="areas_verdes.geojson"),
    Recurso("relaves", "Entorno", "Depósitos de relaves", "Catastro de Sernageomin cerca de la comuna.", _relaves,
            ("estado",), archivo="relaves.json"),
    Recurso("luz", "Entorno", "Luz nocturna", "Radiancia nocturna de NASA Black Marble: metadatos de la capa.",
            _luz, archivo="luz.json"),
    Recurso("internet", "Conectividad", "Internet fija",
            "Conexiones de internet fija residenciales (SUBTEL), su evolución y los proveedores de la región.",
            _internet, archivo="conectividad.json"),
    Recurso("cobertura-movil", "Conectividad", "Cobertura móvil",
            "Porcentaje de la comuna con cobertura por operador y tecnología (SUBTEL).", _cobertura_movil,
            ("operador", "tecnologia"), archivo="cobertura_movil.geojson"),
    Recurso("censo", "Población", "Censo 2024", "Población por sexo y edad, viviendas y hogares (INE).", _censo,
            ("tabla",), archivo="censo.json"),
    Recurso("indicadores", "Población", "Tablero de calidad de vida",
            "Indicadores por dimensión, con estándar, fuente y fecha. «Sin dato» trae la solicitud sugerida.",
            _indicadores, ("dimension",), archivo="resumen.json"),
    Recurso("indice", "Población", "Índice comparativo",
            "Puntaje 0–100 y lugar entre las 346 comunas, con percentil por indicador y dimensión.", _indice,
            todas=True),
    Recurso("vivienda", "Población", "Precio de la vivienda",
            "Precio de venta y arriendo por m² (avisos, Índice Aguila), % de predios exentos y avalúo fiscal (SII), y "
            "calidad de vida frente al precio.", _vivienda, ("indicador",), todas=True),
    Recurso("reportes", "Vecinos", "Reportes de vecinos",
            "Lo que contaron vecinos (capa Calle), anónimo y no verificado.", _reportes, ("tema", "gravedad")),
]}


# Los que son puntos en el mapa (cada fila trae lat/lon): se pueden pedir por lugar (hif/zona/lugar.py, /v1/lugar).
# El resto es de toda la comuna (censo, índice, delitos…) y se pide por comuna.
PUNTUALES = ("salud", "hospitales", "cesfam", "urgencias", "clinicas", "comisarias", "proyectos",
             "unidades-fiscalizables", "derechos-agua", "calidad-agua", "aire", "areas-verdes", "relaves", "reportes")


def _sugerir(nombre: str) -> list[str]:
    return difflib.get_close_matches(nombre, list(CATALOGO), n=3, cutoff=0.5)


def _carpeta(c: dict[str, Any]) -> Path | None:
    return LENTES_DIR / c["slug"] if c.get("precargada") else None


def disponibles(c: dict[str, Any]) -> list[str]:
    carpeta = _carpeta(c)
    return [r.id for r in CATALOGO.values()
            if r.todas or (carpeta and (not r.archivo or (carpeta / r.archivo).is_file()))]


# ---------- consultas ----------

def ficha(nombre: str) -> dict[str, Any]:
    c = resolver(nombre)
    filas, _, _ = _indice(None, c)
    idx = filas[0] if filas else {}
    hay = set(disponibles(c))
    return {
        "comuna": _comuna_publica(c),
        "cobertura": "completa" if c["precargada"] else "parcial",
        "poblacion": idx.get("poblacion"),
        "indice": {k: idx.get(k) for k in ("puntaje", "lugar", "de", "dimensiones")} if idx else None,
        "recursos": [{"id": r.id, "grupo": r.grupo, "titulo": r.titulo, "descripcion": r.descripcion,
                      "url": f"/v1/comunas/{c['slug']}/{r.id}", "disponible": r.id in hay}
                     for r in CATALOGO.values()],
        "acciones": [{"id": a, "url": f"/v1/comunas/{c['slug']}/{a}", "metodo": "POST", "descripcion": d}
                     for a, d in ACCIONES.items()],
        "no_sabemos": [] if c["precargada"] else [_falta_precarga(c)],
    }


ACCIONES = {
    "preguntar": "Investigación completa con IA: pregunta en lenguaje natural ▶ reporte verificado (usa Mistral).",
    "reclamar": "Un problema concreto ▶ organismo competente, canal y borrador. No guarda nada ni envía nada.",
    "plan-de-accion": "Lo encontrado en un reporte ▶ pasos con plazo legal y fundamento.",
    "comparar": "Esta comuna frente a otras, con el índice comparativo (sin IA).",
}


def _antiguedad(fecha: Any) -> int | None:
    """Días desde que se cargaron los datos de la comuna: lo precargado es una foto, y quien la usa (una persona o
    un agente) tiene que saber de cuándo es."""
    from datetime import date
    try:
        return max(0, (date.today() - date.fromisoformat(str(fecha)[:10])).days)
    except ValueError:
        return None


def _comuna_publica(c: dict[str, Any]) -> dict[str, Any]:
    return {"slug": c["slug"], "nombre": c["nombre"], "cut": c.get("cut"), "region": c.get("region"),
            "centroide": c.get("centroide"), "datos_al": c.get("generado"),
            "antiguedad_dias": _antiguedad(c.get("generado"))}


def _falta_precarga(c: dict[str, Any]) -> dict[str, str]:
    return {"que": f"Datos detallados de {c['nombre']} (proyectos, salud, agua, seguridad…)",
            "por_que": "La comuna no está entre las precargadas.",
            "como": "Pedirla con POST /v1/comunas/{comuna}/preguntar, que consulta las fuentes en vivo, o agregarla a "
                    "hif/lentes/capitales.py y correr la precarga."}


def _coincide(valor: Any, buscado: str) -> bool:
    if isinstance(valor, bool):
        return str(valor).lower() == buscado.lower()
    return cercanos.clave(str(valor or "")) == cercanos.clave(buscado) or \
        cercanos.clave(buscado) in cercanos.clave(str(valor or "")).split("-")


def consultar(nombre: str, recurso: str, *, filtros: dict[str, str] | None = None, cercanos_: bool = False,
              q: str = "", lat: float | None = None, lon: float | None = None, radio_m: float = 0,
              limite: int = LIMITE_DEFECTO, desde: int = 0) -> dict[str, Any]:
    from hif.zona.recolectar import distancia_m

    c = resolver(nombre)
    r = CATALOGO.get(recurso)
    if r is None:
        raise RecursoDesconocido(recurso, _sugerir(recurso))
    carpeta = _carpeta(c)
    base = {"comuna": _comuna_publica(c), "recurso": r.id, "titulo": r.titulo, "descripcion": r.descripcion}
    if not r.todas and (carpeta is None or (r.archivo and not (carpeta / r.archivo).is_file())):
        return base | {"cobertura": "sin_datos" if carpeta else "parcial", "total": 0, "desde": 0, "mostrados": 0,
                       "datos": [], "fuentes": [], "certeza": None, "consultado": None,
                       "no_sabemos": [_falta_precarga(c) if carpeta is None else
                                      {"que": r.titulo, "por_que": f"La precarga de {c['nombre']} no trae este archivo.",
                                       "como": "Volver a correr la precarga de la comuna."}],
                       "avisos": []}

    filas, fuentes, extra = r.leer(carpeta, c)
    avisos = list(extra.get("avisos") or [])

    # Dentro de la comuna salvo ?cercanos=true (las precargas traen también lo de las comunas vecinas).
    en_comuna = extra.get("en_comuna") or (lambda f: f.get("en_comuna", True))
    fuera = sum(1 for f in filas if not en_comuna(f))
    if not cercanos_:
        filas = [f for f in filas if en_comuna(f)]
    for campo, valor in (filtros or {}).items():
        if campo in r.filtros and valor:
            filas = [f for f in filas if _coincide(f.get(campo), valor)]
    if q:
        k = cercanos.clave(q)
        filas = [f for f in filas if k in cercanos.clave(" ".join(str(f.get(x) or "") for x in
                                                                   ("nombre", "tipo", "unidad", "titular", "direccion")))]
    if (lat is None) != (lon is None):
        avisos.append("Falta lat o lon: no se ordenó por distancia.")
    if lat is not None and lon is not None:
        con_punto = [(distancia_m(lat, lon, f["lat"], f["lon"]), f) for f in filas
                     if isinstance(f.get("lat"), (int, float)) and isinstance(f.get("lon"), (int, float))]
        sin_punto = len(filas) - len(con_punto)
        if radio_m:
            con_punto = [x for x in con_punto if x[0] <= radio_m]
        filas = [f | {"distancia_m": round(d)} for d, f in sorted(con_punto, key=lambda x: x[0])]
        if sin_punto:
            avisos.append(f"{sin_punto} sin coordenadas quedaron fuera del filtro por distancia.")

    limite = max(1, min(int(limite or LIMITE_DEFECTO), LIMITE_MAXIMO))
    desde = max(0, int(desde or 0))
    pagina = filas[desde:desde + limite]
    certezas = {f.get("certeza") for f in filas if f.get("certeza")}
    consultado = max((f.get("consultado") or "" for f in fuentes), default="") or c.get("generado")
    resumen = dict(extra.get("resumen") or {})
    for campo in ("estado", "categoria", "tipo", "institucion", "clase"):
        if filas and campo in filas[0] and campo in (*r.filtros, "categoria"):
            conteo: dict[str, int] = {}
            for f in filas:
                conteo[str(f.get(campo))] = conteo.get(str(f.get(campo)), 0) + 1
            resumen[f"por_{campo}"] = dict(sorted(conteo.items(), key=lambda x: -x[1]))
            break
    if fuera and not cercanos_:
        resumen["fuera_de_la_comuna"] = fuera
    return base | {
        "cobertura": "completa", "total": len(filas), "desde": desde, "mostrados": len(pagina), "datos": pagina,
        "resumen": resumen, "fuentes": fuentes,
        "certeza": certezas.pop() if len(certezas) == 1 else ("mixta" if certezas else None),
        "consultado": consultado, "no_sabemos": [], "avisos": avisos,
        "filtros_posibles": list(r.filtros),
        "siguiente": f"/v1/comunas/{c['slug']}/{r.id}?desde={desde + limite}" if desde + limite < len(filas) else None,
    }


def geojson(respuesta: dict[str, Any]) -> dict[str, Any]:
    """La respuesta como FeatureCollection de puntos (lo que no tiene coordenadas queda fuera)."""
    feats = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [f["lon"], f["lat"]]},
              "properties": {k: v for k, v in f.items() if k not in ("lat", "lon")}}
             for f in respuesta.get("datos") or []
             if isinstance(f.get("lat"), (int, float)) and isinstance(f.get("lon"), (int, float))]
    meta = {k: v for k, v in respuesta.items() if k not in ("datos",)}
    return {"type": "FeatureCollection", "features": feats, **meta}


# ---------- proyectos ----------

@lru_cache(maxsize=1)
def _donde(_firma: tuple) -> dict[str, str]:
    """id del proyecto o de la unidad ▶ slug de su comuna. Solo eso: guardar las filas de todas las comunas ocupa
    unos 140 MB, y el servidor público tiene 512. Lee los archivos sin pasar por la caché, para no llenarla."""
    salida: dict[str, str] = {}
    for carpeta in sorted(d for d in LENTES_DIR.iterdir() if d.is_dir()):
        ruta = carpeta / "proyectos.geojson"
        if ruta.is_file():
            for f in json.loads(ruta.read_text(encoding="utf-8")).get("features") or []:
                p = f.get("properties") or {}
                if p.get("tipo") == "proyecto_seia" and p.get("id") is not None:
                    salida.setdefault(f"seia:{p['id']}", carpeta.name)
        ruta = carpeta / "sma_unidades.json"
        if ruta.is_file():
            for u in json.loads(ruta.read_text(encoding="utf-8")) or []:
                if u.get("id") is not None:
                    salida.setdefault(f"sma:{u['id']}", carpeta.name)
    return salida


def proyecto(id_: str) -> dict[str, Any] | None:
    """Un proyecto SEIA (`seia:891`) o una unidad SMA (`sma:10522`), con la comuna donde está precargado."""
    archivos = list(LENTES_DIR.glob("*/proyectos.geojson"))
    firma = (len(archivos), max((a.stat().st_mtime for a in archivos), default=0.0))
    id_ = id_.strip()
    if ":" not in id_ and id_.isdigit():
        id_ = f"seia:{id_}"
    slug = _donde(firma).get(id_)
    if not slug:
        return None
    c = next((x for x in _todas().values() if x["slug"] == slug), None)
    if c is None:
        return None
    leer = _proyectos if id_.startswith("seia:") else _unidades
    fila = next((f for f in leer(LENTES_DIR / slug, c)[0] if f["id"] == id_), None)
    if fila is None:
        return None
    return {"proyecto": fila, "comuna": _comuna_publica(c),
            "relacionados": {"fiscalizacion": f"/v1/proyectos/{id_}/fiscalizacion",
                             "satelite": f"/v1/proyectos/{id_}/satelite",
                             "paginas": f"/v1/almacen/buscar?entidad={id_}"}}


# ---------- acciones ----------

def comparar(nombre: str, otras: list[str]) -> dict[str, Any]:
    """Esta comuna frente a otras con el índice comparativo: sin IA, las cifras salen tal cual del índice."""
    filas, desconocidas = [], []
    for n in [nombre, *otras][:10]:
        try:
            c = resolver(n)
        except ComunaDesconocida as e:
            desconocidas.append({"nombre": n, "sugerencias": e.sugerencias})
            continue
        idx = (_indice(None, c)[0] or [{}])[0]
        filas.append({"comuna": _comuna_publica(c), "puntaje": idx.get("puntaje"), "lugar": idx.get("lugar"),
                      "de": idx.get("de"), "dimensiones": idx.get("dimensiones"), "percentiles": idx.get("percentiles"),
                      "valores": idx.get("valores")})
    con_puntaje = [f for f in filas if f["puntaje"] is not None]
    mejor = max(con_puntaje, key=lambda f: f["puntaje"]) if con_puntaje else None
    i = indice()
    return {"comunas": filas, "mejor": mejor["comuna"]["nombre"] if mejor else None, "desconocidas": desconocidas,
            "fuentes": [_de_meta(f) for f in (i.get("fuentes") or {}).values()],
            "avisos": [i.get("nota") or "", "El índice no mide empleo, ingresos ni vivienda, que el ICVU sí mide."]}
