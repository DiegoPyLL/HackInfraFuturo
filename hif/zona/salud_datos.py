"""Salud de los datos: qué sabemos de cada comuna, qué falta traer y qué no está en línea (ruta `/api/salud-datos`,
página `/salud-datos`).

Por cada comuna y cada dato del catálogo (`DATOS`) se decide un estado:

- **con_dato**: la fuente se consultó para esa comuna y trajo registros;
- **cero**: la fuente se consultó y dice que no hay (sin relaves, sin estación de aire). Es un dato, no una falta;
- **falta**: no lo hemos traído para esa comuna (sin precarga, base nacional sin versionar o no cruzó por código);
- **no_publicado**: la fuente no lo publica en línea para esa comuna (captcha, sin datos abiertos, bajo su umbral):
  hay que pedirlo por transparencia o convenio;
- **revisar**: dos fuentes se contradicen, o un registro cae fuera de su comuna. No se esconde: se muestra.

Reglas para no equivocarse:

1. **La ausencia de un archivo o de una fila nunca es cero.** Cero solo cuando la fuente se consultó para esa comuna
   y lo dijo. Así «no tenemos datos de minería en Aysén» no se lee como «en Aysén no hay minería».
2. **No hay reglas del tipo «X no puede estar en Y».** No se supone que en el norte no hay salmoneras ni que en el sur
   no hay minería (hay pisciculturas tierra adentro y minas en Aysén). Lo único que se compara son hechos:
   un punto con coordenadas frente al polígono oficial de su comuna, y el conteo de una fuente frente al de otra.
3. **Lo dudoso se marca, no se corrige.** Una contradicción queda como `revisar` con su detalle, para que una persona
   decida.

La medición se guarda en `data/salud/estado.json` (la foto completa, comuna por dato) y en `data/salud/historial.jsonl`
(una línea por medición con los totales, para ver cómo avanza). La escribe `scripts/medir_salud_datos.py`; la API solo
la lee (si falta, la calcula en memoria sin guardar).
"""

from __future__ import annotations

import json
import math
import time
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable

from hif import config

LENTES_DIR = config.ROOT / "data" / "lentes"
COMUNAS_DIR = config.ROOT / "data" / "comunas"
SALUD_DIR = config.ROOT / "data" / "salud"
ESTADO = SALUD_DIR / "estado.json"
HISTORIAL = SALUD_DIR / "historial.jsonl"

# Más grave primero: el orden con que se resume una comuna o un tema.
ESTADOS: dict[str, dict[str, str]] = {
    "revisar": {"etiqueta": "Se contradice", "icono": "!",
                "significa": "Dos fuentes no cuadran o un registro cae fuera de su comuna. Hay que revisarlo a mano."},
    "no_publicado": {"etiqueta": "No está en línea", "icono": "⊘",
                     "significa": "La fuente no lo publica abierto para esta comuna: se pide por transparencia o convenio."},
    "falta": {"etiqueta": "Falta traerlo", "icono": "…",
              "significa": "Está en línea, pero no lo hemos traído para esta comuna. No quiere decir que no exista."},
    "cero": {"etiqueta": "La fuente dice cero", "icono": "0",
             "significa": "Se consultó la fuente para esta comuna y no hay registros. Es un dato, no una falta."},
    "con_dato": {"etiqueta": "Hay datos", "icono": "✔",
                 "significa": "Se consultó la fuente para esta comuna y trajo registros."},
}
ORDEN = list(ESTADOS)
SABEMOS = ("con_dato", "cero")  # estados en que la pregunta tiene respuesta

# Tolerancias de la revisión geográfica (en km). Holgadas a propósito: un centro de cultivo en un canal o un proyecto
# lineal pueden quedar fuera del polígono terrestre sin estar mal.
LEJOS_KM = 50.0
CHILE = (-56.6, -17.4, -110.0, -66.0)  # lat mín, lat máx, lon mín (Rapa Nui), lon máx


# ---------- lectura ----------

def _leer(ruta: Path, defecto: Any = None) -> Any:
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defecto


def _features(dato: Any) -> list[dict[str, Any]] | None:
    if isinstance(dato, dict) and isinstance(dato.get("features"), list):
        return dato["features"]
    return None


@dataclass
class Comuna:
    """Todo lo que se sabe de una comuna, leído una vez. `slug` es None si no tiene lente precargada."""
    cut: str
    comuna: str
    cut_reg: str
    region: str
    slug: str | None = None
    indice: dict[str, Any] = field(default_factory=dict)
    precios: dict[str, Any] = field(default_factory=dict)
    _cache: dict[str, Any] = field(default_factory=dict, repr=False)

    def archivo(self, nombre: str) -> Any:
        """Un archivo de la lente, o None si no hay lente o no está el archivo (que no es lo mismo que vacío)."""
        if not self.slug:
            return None
        if nombre not in self._cache:
            self._cache[nombre] = _leer(LENTES_DIR / self.slug / nombre)
        return self._cache[nombre]

    @property
    def resumen(self) -> dict[str, Any]:
        r = self.archivo("resumen.json")
        return r if isinstance(r, dict) else {}

    @property
    def fuentes(self) -> dict[str, dict[str, Any]]:
        if "_fuentes" not in self._cache:
            lista = self.archivo("fuentes.json")
            self._cache["_fuentes"] = {f["id"]: f for f in lista or [] if isinstance(f, dict) and f.get("id")}
        return self._cache["_fuentes"]


@dataclass
class Celda:
    estado: str
    n: int | None = None
    detalle: str = ""

    def json(self) -> list[Any]:
        return [self.estado, self.n, self.detalle] if self.detalle else [self.estado, self.n]


def _registros(valor: Any) -> int:
    if isinstance(valor, bool):
        return 0
    if isinstance(valor, (int, float)):
        return int(valor)
    if isinstance(valor, dict):
        return sum(_registros(v) for v in valor.values())
    if isinstance(valor, list):
        return len(valor)
    return 0


SIN_LENTE = Celda("falta", None, "Sin precarga de la comuna (data/lentes/).")


def _por_fuente(id_: str) -> Callable[[Comuna], Celda]:
    """La fuente `id_` de fuentes.json: sin la fila, falta; con registros 0, cero."""
    def revisar(c: Comuna) -> Celda:
        if not c.slug:
            return SIN_LENTE
        f = c.fuentes.get(id_)
        if not f:
            return Celda("falta", None, f"La precarga de la comuna no consultó «{id_}».")
        n = _registros(f.get("registros"))
        leido = f.get("leido") or f.get("fecha_consulta") or ""
        return Celda("con_dato" if n else "cero", n, f"Leído {leido}." if leido else "")
    return revisar


def _por_capa(archivo: str, filtro: Callable[[dict[str, Any]], bool] | None = None,
              vacio: str = "cero") -> Callable[[Comuna], Celda]:
    """Una capa .geojson de la lente: sin el archivo, falta; sin features, `vacio`."""
    def revisar(c: Comuna) -> Celda:
        if not c.slug:
            return SIN_LENTE
        fs = _features(c.archivo(archivo))
        if fs is None:
            return Celda("falta", None, f"No está {archivo} en la precarga.")
        n = sum(1 for f in fs if not filtro or filtro(f.get("properties") or {}))
        return Celda("con_dato" if n else vacio, n)
    return revisar


# ---------- revisiones por dato ----------

def _seia(c: Comuna) -> Celda:
    celda = _por_fuente("seia")(c)
    lista = c.archivo("seia_proyectos.json")
    esperado = (c.resumen.get("seia") or {}).get("proyectos")
    if celda.estado == "con_dato" and isinstance(lista, list) and esperado is not None and esperado != len(lista):
        return Celda("revisar", len(lista), f"El resumen dice {esperado} proyectos y el listado trae {len(lista)}.")
    return celda


def _sma(c: Comuna) -> Celda:
    celda = _por_fuente("sma")(c)
    lista = c.archivo("sma_unidades.json")
    esperado = (c.resumen.get("sma") or {}).get("unidades")
    if celda.estado != "falta" and isinstance(lista, list) and esperado is not None and esperado != len(lista):
        return Celda("revisar", len(lista), f"El resumen dice {esperado} unidades y el listado trae {len(lista)}.")
    return celda


def _snifa(c: Comuna) -> Celda:
    if not c.slug:
        return SIN_LENTE
    sancionatorios = int((c.resumen.get("sma") or {}).get("sancionatorios") or 0)
    fichas = c.archivo("sancionatorios_snifa.json")
    if fichas is None:
        return Celda("cero", 0) if sancionatorios == 0 and "sma" in c.fuentes else \
            Celda("falta", None, "No se leyeron las fichas de los sancionatorios.")
    n = len(fichas) if isinstance(fichas, (dict, list)) else 0
    if n:
        return Celda("con_dato", n)
    if sancionatorios:
        return Celda("revisar", 0, f"La SMA tiene {sancionatorios} sancionatorios y no se leyó ninguna ficha.")
    return Celda("cero", 0)


def _aire(c: Comuna) -> Celda:
    if not c.slug:
        return SIN_LENTE
    a = c.archivo("aire.json")
    if not isinstance(a, dict):
        return Celda("falta", None, "No está aire.json en la precarga.")
    n = int(a.get("estaciones_en_comuna") or 0)
    if n:
        return Celda("con_dato", n)
    cerca = len(a.get("estaciones") or [])
    return Celda("cero", 0, f"No hay estación SINCA en la comuna ({cerca} a menos de {a.get('radio_km', '?')} km).")


def _relaves(c: Comuna) -> Celda:
    if not c.slug:
        return SIN_LENTE
    r = c.resumen.get("relaves")
    if not isinstance(r, dict) or "relaves" not in c.fuentes:
        return Celda("falta", None, "La precarga no consultó el catastro de relaves.")
    n = int(r.get("en_comuna") or 0)
    return Celda("con_dato" if n else "cero", n, "" if n else f"{int(r.get('cercanos') or 0)} a menos de "
                                                                f"{r.get('radio_km', '?')} km.")


def _agua_resultados(c: Comuna) -> Celda:
    if not c.slug:
        return SIN_LENTE
    fs = _features(c.archivo("calidad_agua.geojson"))
    if fs is None:
        return Celda("falta", None, "No está calidad_agua.geojson en la precarga.")
    if not fs:
        return Celda("cero", 0, "No hay estaciones de calidad de agua cerca.")
    con = sum(1 for f in fs if (f.get("properties") or {}).get("mediciones"))
    if con:
        return Celda("con_dato", con)
    return Celda("no_publicado", 0, "Los resultados de laboratorio están en el Banco Nacional de Aguas de la DGA, "
                                    "detrás de un captcha: se piden a la DGA por transparencia.")


def _salud_lente(c: Comuna) -> Celda:
    celda = _por_capa("salud.geojson")(c)
    aps_lente = _aps_lente(c)
    valor = (c.indice.get("valores") or {}).get("salud_aps")
    if celda.estado == "cero" and valor:
        return Celda("revisar", 0, "La capa no trae establecimientos y el índice nacional sí cuenta atención primaria.")
    if aps_lente is not None and celda.estado == "con_dato":
        celda.detalle = f"{aps_lente} de atención primaria."
    return celda


def _aps_lente(c: Comuna) -> int | None:
    fs = _features(c.archivo("salud.geojson")) if c.slug else None
    return None if fs is None else sum(1 for f in fs if (f.get("properties") or {}).get("categoria") == "aps")


def _areas_verdes_osm(c: Comuna) -> Celda:
    celda = _por_capa("areas_verdes.geojson")(c)
    sinim = (c.indice.get("valores") or {}).get("areas_verdes")
    if celda.estado == "cero" and sinim:
        return Celda("revisar", 0, f"OpenStreetMap no tiene plazas mapeadas y el SINIM informa {sinim} m²/hab.: "
                                   "falta mapearlas en OSM.")
    return celda


def _conectividad(c: Comuna) -> Celda:
    if not c.slug:
        return SIN_LENTE
    x = c.archivo("conectividad.json")
    if not isinstance(x, dict):
        return Celda("falta", None, "No está conectividad.json en la precarga.")
    n = int(x.get("residenciales") or 0)
    return Celda("con_dato" if n else "cero", n, f"Mes {x.get('mes', '?')}.")


def _luz(c: Comuna) -> Celda:
    if not c.slug:
        return SIN_LENTE
    x = c.archivo("luz.json")
    return Celda("con_dato", 1, f"Año {x.get('anio', '?')}.") if isinstance(x, dict) else \
        Celda("falta", None, "No está luz.json en la precarga.")


def _seguridad_lente(c: Comuna) -> Celda:
    if not c.slug:
        return SIN_LENTE
    x = c.archivo("seguridad.json")
    if not isinstance(x, dict):
        return Celda("falta", None, "No está seguridad.json en la precarga.")
    cead = x.get("cead")
    return Celda("con_dato", 1, f"Corte {cead.get('corte', '?')}.") if isinstance(cead, dict) and cead else \
        Celda("falta", None, "La precarga no trae casos policiales del CEAD.")


def _censo(c: Comuna) -> Celda:
    celda = _por_fuente("censo2024")(c)
    pob = (c.resumen.get("censo") or {}).get("poblacion")
    pob_indice = c.indice.get("poblacion")
    if pob and pob_indice and abs(float(pob) - float(pob_indice)) > 0.02 * float(pob_indice):
        return Celda("revisar", int(pob), f"La precarga dice {int(pob):,} habitantes y el índice "
                                          f"{int(pob_indice):,}.".replace(",", "."))
    return Celda("con_dato", int(pob), "") if pob and celda.estado != "falta" else celda


def _acuicultura(c: Comuna) -> Celda:
    if c.slug and _features(c.archivo("concesiones_acuicultura.geojson")) is not None:
        return _por_capa("concesiones_acuicultura.geojson")(c)
    return Celda("falta", None, "Solo está precargada para algunas comunas (lente mar). Que no esté no quiere decir "
                                "que no haya concesiones: el catastro de SUBPESCA es nacional y está en línea.")


def _mineria(_: Comuna) -> Celda:
    return Celda("falta", None, "La base nacional de Sernageomin (data/nacional/) no se versiona: no se guarda por "
                                "comuna. Que no esté no quiere decir que no haya minería.")


def _sosafe(_: Comuna) -> Celda:
    return Celda("no_publicado", None, "SoSafe no tiene datos abiertos: solo por convenio o a través del municipio "
                                       "(docs/solicitudes/sosafe.md).")


def _indice(clave: str, cero_es_sospechoso: Callable[[Comuna], str] | None = None) -> Callable[[Comuna], Celda]:
    """Un indicador del índice nacional (data/comunas/indice.json). None = no cruzó: falta, nunca cero."""
    def revisar(c: Comuna) -> Celda:
        if not c.indice:
            return Celda("falta", None, "La comuna no está en el índice nacional.")
        valores = c.indice.get("valores") or {}
        if clave not in valores or valores[clave] is None:
            return Celda("falta", None, "La base nacional no trae esta comuna (o no cruzó por código).")
        v = valores[clave]
        if v == 0 and cero_es_sospechoso:
            motivo = cero_es_sospechoso(c)
            if motivo:
                return Celda("revisar", 0, motivo)
        return Celda("con_dato" if v else "cero", None, f"Valor {v}.")
    return revisar


def _aps_contradice(c: Comuna) -> str:
    n = _aps_lente(c)
    return (f"El índice dice 0, pero la capa MINSAL de la comuna trae {n} establecimientos de atención primaria: "
            "probablemente no cruzó por código.") if n else ""


def _sii(c: Comuna) -> Celda:
    s = c.precios.get("sii") if c.precios else None
    return Celda("con_dato", int(s.get("predios") or 0)) if isinstance(s, dict) and s else \
        Celda("falta", None, "No está en las estadísticas de bienes raíces del SII precargadas.")


def _aguila(c: Comuna) -> Celda:
    a = c.precios.get("aguila") if c.precios else None
    if isinstance(a, dict) and any(a.get(k) for k in ("venta", "arriendo")):
        avisos = sum(int(t.get("avisos") or 0) for op in a.values() if isinstance(op, dict)
                     for t in op.values() if isinstance(t, dict))
        return Celda("con_dato", avisos)
    return Celda("no_publicado", None, "Aguila publica la mediana solo con 30 avisos o más por tipo.")


@dataclass(frozen=True)
class Dato:
    id: str
    nombre: str
    tema: str
    fuente: str
    acceso: str  # abierto | con_traba | no_en_linea
    revisar: Callable[[Comuna], Celda]
    como: str = ""

    def json(self) -> dict[str, str]:
        return {"id": self.id, "nombre": self.nombre, "tema": self.tema, "fuente": self.fuente, "acceso": self.acceso,
                "como": self.como}


DATOS: tuple[Dato, ...] = (
    Dato("seia", "Proyectos con evaluación ambiental", "Proyectos y fiscalización", "SEA · SEIA", "abierto", _seia),
    Dato("sma", "Unidades fiscalizables", "Proyectos y fiscalización", "SMA · SNIFA datos abiertos", "abierto", _sma),
    Dato("snifa", "Fichas de sancionatorios", "Proyectos y fiscalización", "SMA · SNIFA", "abierto", _snifa),
    Dato("acuicultura", "Concesiones de acuicultura", "Proyectos y fiscalización", "SUBPESCA", "abierto", _acuicultura,
         "Catastro nacional en línea: falta precargarlo por comuna."),
    Dato("mineria", "Minería (instalaciones, pasivos, exploración)", "Proyectos y fiscalización", "Sernageomin",
         "abierto", _mineria, "scripts/precargar_nacional.py mineria pasivos sigex, y guardarlo por comuna."),
    Dato("censo", "Población y viviendas", "Población", "INE · Censo 2024", "abierto", _censo),
    Dato("agua_derechos", "Derechos de agua", "Agua", "DGA", "abierto", _por_fuente("dga")),
    Dato("agua_estaciones", "Estaciones de calidad del agua", "Agua", "DGA · Red hidrométrica", "abierto",
         _por_capa("calidad_agua.geojson")),
    Dato("agua_resultados", "Resultados de calidad del agua", "Agua", "DGA · Banco Nacional de Aguas", "con_traba",
         _agua_resultados, "Solicitud por Ley de Transparencia a la DGA."),
    Dato("sanitaria", "Territorio de la sanitaria", "Agua", "SISS", "abierto", _por_capa("territorio_sanitario.geojson")),
    Dato("aire", "Estación de calidad del aire", "Ambiente", "MMA · SINCA", "abierto", _aire),
    Dato("relaves", "Depósitos de relaves", "Ambiente", "Sernageomin · Catastro 2026", "abierto", _relaves),
    Dato("luz", "Luz nocturna", "Ambiente", "NASA · Black Marble", "abierto", _luz),
    Dato("salud", "Establecimientos de salud", "Servicios", "MINSAL · DEIS", "abierto", _salud_lente),
    Dato("comisarias", "Carabineros y PDI", "Servicios", "Carabineros · CEAD", "abierto",
         _por_capa("comisarias.geojson")),
    Dato("areas_verdes", "Plazas y parques mapeados", "Servicios", "OpenStreetMap", "abierto", _areas_verdes_osm),
    Dato("internet_fija", "Internet fija", "Conectividad", "SUBTEL", "abierto", _conectividad),
    Dato("movil", "Cobertura móvil declarada", "Conectividad", "SUBTEL", "abierto",
         _por_capa("cobertura_movil.geojson")),
    Dato("seguridad", "Casos policiales", "Seguridad", "CEAD", "abierto", _seguridad_lente),
    Dato("sosafe", "Reportes vecinales (SoSafe)", "Seguridad", "SoSafe", "no_en_linea", _sosafe,
         "Convenio con SoSafe o el municipio."),
    Dato("ind_alcantarillado", "Índice: alcantarillado", "Índice nacional", "INE · Censo 2024", "abierto",
         _indice("alcantarillado")),
    Dato("ind_agua_red", "Índice: agua de red", "Índice nacional", "INE · Censo 2024", "abierto", _indice("agua_red")),
    Dato("ind_delitos", "Índice: casos policiales", "Índice nacional", "CEAD", "abierto", _indice("delitos")),
    Dato("ind_mp25", "Índice: emisiones MP2,5", "Índice nacional", "MMA · RETC", "abierto", _indice("mp25")),
    Dato("ind_areas_verdes", "Índice: áreas verdes", "Índice nacional", "SUBDERE · SINIM", "abierto",
         _indice("areas_verdes")),
    Dato("ind_salud_aps", "Índice: atención primaria", "Índice nacional", "MINSAL · DEIS", "abierto",
         _indice("salud_aps", _aps_contradice)),
    Dato("ind_colegios", "Índice: colegios", "Índice nacional", "MINEDUC", "abierto", _indice("colegios")),
    Dato("sii", "Avalúo fiscal", "Vivienda", "SII · Bienes raíces", "abierto", _sii),
    Dato("aguila", "Precio por m² de avisos", "Vivienda", "Aguila (CC BY 4.0)", "abierto", _aguila),
)


# ---------- geometría: ¿el punto cae en su comuna? ----------

def _anillos(geom: dict[str, Any]) -> list[list[list[float]]]:
    """Los anillos exteriores de un Polygon o MultiPolygon (los hoyos no cambian la respuesta a esta escala)."""
    if geom.get("type") == "Polygon":
        return [geom["coordinates"][0]]
    if geom.get("type") == "MultiPolygon":
        return [p[0] for p in geom["coordinates"]]
    return []


def _dentro(lon: float, lat: float, anillo: list[list[float]]) -> bool:
    adentro = False
    j = len(anillo) - 1
    for i in range(len(anillo)):
        xi, yi = anillo[i][0], anillo[i][1]
        xj, yj = anillo[j][0], anillo[j][1]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-12) + xi:
            adentro = not adentro
        j = i
    return adentro


def _km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    x = math.radians(lon2 - lon1) * math.cos(math.radians((lat1 + lat2) / 2))
    return 6371.0 * math.hypot(x, math.radians(lat2 - lat1))


@dataclass
class Poligono:
    cut: str
    comuna: str
    cut_reg: str
    anillos: list[list[list[float]]]
    caja: tuple[float, float, float, float]  # lon mín, lat mín, lon máx, lat máx

    def contiene(self, lon: float, lat: float) -> bool:
        x0, y0, x1, y1 = self.caja
        return x0 <= lon <= x1 and y0 <= lat <= y1 and any(_dentro(lon, lat, a) for a in self.anillos)

    def distancia_km(self, lon: float, lat: float) -> float:
        """Distancia aproximada al vértice más cercano (basta para decidir si está a más de LEJOS_KM)."""
        return min(_km(lat, lon, p[1], p[0]) for a in self.anillos for p in a)


@lru_cache(maxsize=1)
def poligonos() -> dict[str, Poligono]:
    salida: dict[str, Poligono] = {}
    for ruta in sorted((COMUNAS_DIR / "limites").glob("*.geojson")):
        for f in _features(_leer(ruta, {})) or []:
            p = f.get("properties") or {}
            anillos = _anillos(f.get("geometry") or {})
            if not anillos or not p.get("cut"):
                continue
            xs = [q[0] for a in anillos for q in a]
            ys = [q[1] for a in anillos for q in a]
            salida[p["cut"]] = Poligono(p["cut"], p.get("comuna", ""), p.get("cut_reg", ""), anillos,
                                        (min(xs), min(ys), max(xs), max(ys)))
    return salida


def _puntos(c: Comuna) -> list[tuple[str, str, float, float]]:
    """(capa, nombre, lat, lon) de los registros que dicen estar EN la comuna: unidades SMA y proyectos SEIA.
    No entran las capas que traen a propósito lo cercano (aire, relaves cercanos, calidad del agua)."""
    salida = []
    for u in c.archivo("sma_unidades.json") or []:
        if isinstance(u, dict) and u.get("lat") is not None and u.get("lon") is not None:
            tipo = u.get("subcategoria") or u.get("categoria") or ""
            salida.append(("Unidad SMA", f"{u.get('nombre', '')}" + (f" ({tipo})" if tipo else ""),
                           float(u["lat"]), float(u["lon"])))
    for f in _features(c.archivo("proyectos.geojson")) or []:
        p = f.get("properties") or {}
        if p.get("tipo") == "proyecto_seia" and p.get("lat") is not None and p.get("lon") is not None:
            salida.append(("Proyecto SEIA", str(p.get("nombre", "")), float(p["lat"]), float(p["lon"])))
    return salida


def ubicaciones(c: Comuna) -> list[dict[str, Any]]:
    """Registros con coordenadas imposibles, en otra región o lejos de su comuna. Se comparan con los polígonos
    oficiales (DPA): no se supone qué actividad puede o no puede haber en cada zona."""
    pols = poligonos()
    propio = pols.get(c.cut)
    if not c.slug or not propio:
        return []
    alertas = []
    for capa, nombre, lat, lon in _puntos(c):
        base = {"capa": capa, "nombre": nombre[:140], "lat": round(lat, 5), "lon": round(lon, 5)}
        if not (CHILE[0] <= lat <= CHILE[1] and CHILE[2] <= lon <= CHILE[3]):
            alertas.append({**base, "tipo": "coordenada_imposible",
                            "detalle": "Fuera de Chile: coordenadas invertidas, en otro sistema o vacías."})
            continue
        if propio.contiene(lon, lat):
            continue
        otra = next((p for p in pols.values() if p.cut != c.cut and p.contiene(lon, lat)), None)
        if otra and otra.cut_reg != propio.cut_reg:
            alertas.append({**base, "tipo": "otra_region",
                            "detalle": f"Cae en {otra.comuna}, en otra región."})
        elif not otra:
            km = propio.distancia_km(lon, lat)
            if km > LEJOS_KM:
                alertas.append({**base, "tipo": "lejos", "detalle": f"A {round(km)} km de la comuna y fuera de todo límite comunal (mar o país vecino)."})
    return alertas


# ---------- medición ----------

def _comunas() -> list[Comuna]:
    indice = (_leer(COMUNAS_DIR / "indice.json", {}) or {}).get("comunas") or {}
    precios = (_leer(COMUNAS_DIR / "precios.json", {}) or {}).get("comunas") or {}
    slugs: dict[str, str] = {}
    if LENTES_DIR.exists():
        for carpeta in sorted(p for p in LENTES_DIR.iterdir() if p.is_dir()):
            s = _leer(carpeta / "seguridad.json")
            cut = s.get("cut") if isinstance(s, dict) else None
            if cut:
                slugs[str(cut)] = carpeta.name
    pols = poligonos()
    salida = []
    for cut in sorted(set(pols) | set(indice)):  # también las que no tienen polígono (Antártica): van a la tabla
        d, pol = indice.get(cut) or {}, pols.get(cut)
        salida.append(Comuna(cut=cut, comuna=d.get("comuna") or (pol.comuna if pol else cut),
                             cut_reg=pol.cut_reg if pol else str(d.get("cut_reg") or cut[:2]),
                             region=d.get("region", ""), slug=slugs.get(cut), indice=d, precios=precios.get(cut) or {}))
    return salida


def _peor(estados: list[str]) -> str:
    return min(estados, key=ORDEN.index) if estados else "falta"


def calcular(con_ubicaciones: bool = True) -> dict[str, Any]:
    comunas: dict[str, Any] = {}
    por_dato: dict[str, Counter[str]] = {d.id: Counter() for d in DATOS}
    alertas: list[dict[str, Any]] = []
    for c in _comunas():
        celdas = {}
        for d in DATOS:
            try:
                celda = d.revisar(c)
            except Exception as e:  # un archivo raro no tumba la medición: queda para revisar
                celda = Celda("revisar", None, f"No se pudo leer: {type(e).__name__}: {e}"[:200])
            celdas[d.id] = celda
            por_dato[d.id][celda.estado] += 1
            if celda.estado == "revisar":
                alertas.append({"cut": c.cut, "comuna": c.comuna, "dato": d.id, "tipo": "contradiccion",
                                "detalle": celda.detalle})
        ubic = ubicaciones(c) if con_ubicaciones else []
        for a in ubic:
            alertas.append({"cut": c.cut, "comuna": c.comuna, "dato": "seia" if a["capa"] == "Proyecto SEIA" else "sma",
                            **a})
        cuenta = Counter(x.estado for x in celdas.values())
        comunas[c.cut] = {
            "comuna": c.comuna, "cut_reg": c.cut_reg, "region": c.region, "slug": c.slug,
            "celdas": {k: v.json() for k, v in celdas.items()},
            "cuenta": {e: cuenta.get(e, 0) for e in ORDEN},
            "sabemos": round(100 * sum(cuenta.get(e, 0) for e in SABEMOS) / len(DATOS), 1),
            "ubicaciones": len(ubic),
        }
    total = Counter()
    for k in por_dato.values():
        total.update(k)
    comun = _compactar(comunas)
    return {
        "generado": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "estados": [{"id": e, **ESTADOS[e]} for e in ORDEN],
        "datos": [{**d.json(), "comun": comun.get(d.id, {})} for d in DATOS],
        "temas": list(dict.fromkeys(d.tema for d in DATOS)),
        "regiones": _regiones(comunas),
        "resumen": {"comunas": len(comunas), "con_lente": sum(1 for c in comunas.values() if c["slug"]),
                    "celdas": {e: total.get(e, 0) for e in ORDEN},
                    "por_dato": {k: {e: v.get(e, 0) for e in ORDEN} for k, v in por_dato.items()},
                    "alertas": Counter(a["tipo"] for a in alertas)},
        "comunas": comunas,
        "alertas": alertas,
    }


def _compactar(comunas: dict[str, Any]) -> dict[str, dict[str, str]]:
    """El detalle que se repite en muchas celdas de un dato (p. ej. el de SoSafe en las 346) se guarda una vez, en
    `datos[i].comun[estado]`, y se quita de las celdas. Una celda sin detalle usa el común de su estado."""
    cuenta: dict[tuple[str, str, str], int] = Counter()
    for c in comunas.values():
        for dato, celda in c["celdas"].items():
            if len(celda) > 2:
                cuenta[(dato, celda[0], celda[2])] += 1
    comun: dict[str, dict[str, str]] = {}
    for (dato, est, texto), n in cuenta.items():
        if n >= 10 and n > cuenta.get((dato, est, comun.get(dato, {}).get(est, "")), 0):
            comun.setdefault(dato, {})[est] = texto
    for c in comunas.values():
        for dato, celda in c["celdas"].items():
            if len(celda) > 2 and comun.get(dato, {}).get(celda[0]) == celda[2]:
                del celda[2:]
    return comun


def _regiones(comunas: dict[str, Any]) -> list[dict[str, str]]:
    vistas: dict[str, str] = {}
    for c in comunas.values():
        vistas.setdefault(c["cut_reg"], c["region"])
    return [{"cut_reg": k, "region": v} for k, v in sorted(vistas.items())]


# ---------- guardar y leer ----------

def _linea_historial(m: dict[str, Any]) -> dict[str, Any]:
    r = m["resumen"]
    return {"generado": m["generado"], "comunas": r["comunas"], "con_lente": r["con_lente"], "celdas": r["celdas"],
            "por_dato": r["por_dato"], "alertas": dict(r["alertas"])}


def guardar(m: dict[str, Any]) -> bool:
    """Escribe la foto completa y agrega una línea al historial si los totales cambiaron. Devuelve si cambió."""
    SALUD_DIR.mkdir(parents=True, exist_ok=True)
    ESTADO.write_text(json.dumps(m, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    linea = _linea_historial(m)
    ultima = historial()[-1:] or [{}]
    cambio = {k: v for k, v in ultima[0].items() if k != "generado"} != {k: v for k, v in linea.items()
                                                                         if k != "generado"}
    if cambio:
        with HISTORIAL.open("a", encoding="utf-8") as f:
            f.write(json.dumps(linea, ensure_ascii=False, separators=(",", ":")) + "\n")
    return cambio


def historial() -> list[dict[str, Any]]:
    try:
        lineas = HISTORIAL.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    salida = []
    for linea in lineas:
        try:
            salida.append(json.loads(linea))
        except ValueError:
            continue
    return salida


_cache: dict[str, Any] = {"mtime": None, "datos": None}


def estado() -> dict[str, Any]:
    """La última medición guardada (se relee si el archivo cambió). Si no hay, se calcula sin guardar."""
    try:
        mtime = ESTADO.stat().st_mtime
    except OSError:
        mtime = None
    if _cache["datos"] is None or _cache["mtime"] != mtime:
        guardado = _leer(ESTADO) if mtime else None
        _cache["datos"] = guardado if isinstance(guardado, dict) else {**calcular(), "sin_guardar": True}
        _cache["mtime"] = mtime
    return _cache["datos"]


@lru_cache(maxsize=1)
def limites() -> dict[str, Any]:
    """Los polígonos de las comunas, solo con su código (los estados van aparte, en `estado()`)."""
    features = []
    for ruta in sorted((COMUNAS_DIR / "limites").glob("*.geojson")):
        for f in _features(_leer(ruta, {})) or []:
            p = f.get("properties") or {}
            features.append({"type": "Feature", "geometry": f["geometry"],
                             "properties": {"cut": p.get("cut"), "comuna": p.get("comuna"),
                                            "cut_reg": p.get("cut_reg")}})
    return {"type": "FeatureCollection", "features": features}
