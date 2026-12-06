"""Cobertura de red móvil declarada por las operadoras ante SUBTEL (#111): capas del globo y celda `conectividad`.

Lee `data/lentes/<slug>/cobertura_movil.geojson` (`scripts/precargar_cobertura.py`, sin red en la demo):

- capas: una por tecnología (`cobertura_4g`, `cobertura_5g`), apagadas (son polígonos grandes), con un polígono por
  operador pintado con el color que usa el visor de SUBTEL. El control de capas del globo hace de selector.
- celda: qué operadores declaran 4G y 5G en el punto consultado; sin punto (o fuera de la comuna), en el centro de la
  comuna. Es cobertura **declarada**, no medida: certeza «aproximado» y nunca «señal garantizada».

Para una dirección exacta está el Registro Nacional de Conectividad de SUBTEL (rnc.subtel.gob.cl): tiene captcha,
así que solo se enlaza. Internet en el hogar (Censo) es otro dato y va en otra celda.
"""
from __future__ import annotations

from typing import Any

from hif.zona import herramientas
from hif.zona import temas
from hif.zona.temas import Zona

ARCHIVO = "cobertura_movil.geojson"
VISOR = ("https://licancabur.subtel.gob.cl/portal/apps/webappviewer/index.html"
         "?id=a37e8753e4c149b39e6d1cab8379e9d5&locale=es")
RNC = "https://rnc.subtel.gob.cl"
SUBTEL = {"fuente": "SUBTEL · Coberturas Operadoras Móviles (visor ArcGIS)", "url": VISOR,
          "responsable": "Subsecretaría de Telecomunicaciones (SUBTEL)"}
# Los colores del visor de SUBTEL, para que el globo y el visor se lean igual.
OPERADORES = {"Claro": ("#e60000", "rojo"), "Entel": ("#005ce6", "azul"), "Movistar": ("#4ce600", "verde"),
              "WOM": ("#a900e6", "morado")}
TECNOLOGIAS = ("4G", "5G")
INDICADOR = "Cobertura móvil declarada (SUBTEL)"
DECLARADA = ("Es cobertura declarada por las operadoras ante SUBTEL, no señal medida ni garantizada: la señal real "
             "puede variar, por ejemplo dentro de edificios.")
DIRECCION = f"Para una dirección exacta, consulta el Registro Nacional de Conectividad de SUBTEL ({RNC})."


def _datos(slug: str) -> dict[str, Any] | None:
    return herramientas._leer(slug, ARCHIVO) if slug else None


def _miles(n: float) -> str:
    return herramientas._miles(round(n, 1))


def _lista(nombres: list[str]) -> str:
    return nombres[0] if len(nombres) == 1 else ", ".join(nombres[:-1]) + " y " + nombres[-1]


def _leyenda(feats: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """Un color por operador, los mismos del visor de SUBTEL."""
    return [(f["properties"]["color"], f["properties"]["operador"]) for f in feats]


def _colores(feats: list[dict[str, Any]]) -> str:
    ops = [f["properties"]["operador"] for f in feats]
    return _lista([f"{op} en {OPERADORES[op][1]}" if op in OPERADORES else op for op in ops])


# ---------- punto en polígono (sin dependencias: la demo corre sin shapely) ----------

def _en_anillo(x: float, y: float, anillo: list[list[float]]) -> bool:
    dentro = False
    for (x1, y1), (x2, y2) in zip(anillo, anillo[1:] + anillo[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            dentro = not dentro
    return dentro


def _dentro(lon: float, lat: float, geometria: dict[str, Any] | None) -> bool:
    """¿El punto cae en el polígono (respetando los huecos)?"""
    if not geometria:
        return False
    tipo, c = geometria.get("type"), geometria.get("coordinates") or []
    poligonos = c if tipo == "MultiPolygon" else [c] if tipo == "Polygon" else []
    return any(p and _en_anillo(lon, lat, p[0]) and not any(_en_anillo(lon, lat, h) for h in p[1:]) for p in poligonos)


# ---------- capas del globo ----------

def capas(z: Zona) -> list[dict[str, Any]]:
    # en el Gran Santiago, la cobertura ya unida de toda la ciudad (scripts/precargar_grupos.py); la celda sigue
    # siendo de la comuna
    d = temas.leer_grupo(z, ARCHIVO) or _datos(z.slug)
    if not d:
        return []
    fecha = d.get("fecha_corte") or ""
    salida = []
    for tec in d.get("tecnologias") or TECNOLOGIAS:
        feats = []
        for f in d.get("features") or []:
            p = f.get("properties") or {}
            if p.get("tecnologia") != tec:
                continue
            op = p.get("operador") or ""
            feats.append(herramientas._feature(
                f["geometry"], id=f"cobertura_{tec.lower()}:{op.lower()}", nombre=f"Cobertura {tec} declarada · {op}",
                tipo="cobertura_movil", estado=None,
                detalle=f"{op} declara {tec} en el {_miles(p.get('pct_comuna') or 0)} % de {d.get('comuna') or z.comuna}",
                fuente=SUBTEL["fuente"], fecha=p.get("publicado") or fecha, url=VISOR, certeza="≈",
                color=OPERADORES.get(op, ("#8a8f98",))[0], operador=op, tecnologia=tec))
        if feats:
            salida.append(herramientas._capa(
                f"cobertura_{tec.lower()}", f"Cobertura móvil {tec} declarada (SUBTEL)", "cobertura_movil", SUBTEL,
                fecha, feats, visible=False, certeza="aproximado", leyenda=_leyenda(feats),
                leyenda_nota="Los colores se superponen: donde se mezclan, declaran cobertura varias operadoras.",
                nota=f"Un color por operador: {_colores(feats)}. {DECLARADA}"))
    return salida


# ---------- celda del tablero ----------

def _sin_dato(comuna: str, nota: str) -> dict[str, Any]:
    return herramientas._celda(
        "conectividad", INDICADOR, url=VISOR, responsable=SUBTEL["responsable"],
        nota=f"{nota} Puedes verla en el visor de SUBTEL ({VISOR}). {DIRECCION}",
        solicitud=herramientas._solicitud(
            "Subsecretaría de Telecomunicaciones (SUBTEL)",
            f"los polígonos de cobertura móvil 2G, 3G, 4G y 5G declarados por cada operadora en la comuna de "
            f"{comuna}, con su fecha de corte, en un formato abierto (GeoJSON o shapefile)."))


def celdas(z: Zona) -> list[dict[str, Any]]:
    d = _datos(z.slug)
    if not d or not d.get("resumen"):
        return [_sin_dato(z.comuna, "La cobertura móvil declarada no está precargada para esta comuna.")]
    comuna = d.get("comuna") or z.comuna
    tecnologias = d.get("tecnologias") or list(TECNOLOGIAS)
    en_punto = z.lat is not None and z.lon is not None and _dentro(z.lon, z.lat, d.get("limite"))
    if en_punto:
        donde = "En el punto consultado"
        hay = {t: [f["properties"]["operador"] for f in d.get("features") or []
                   if f["properties"].get("tecnologia") == t and _dentro(z.lon, z.lat, f.get("geometry"))]
               for t in tecnologias}
    else:
        donde = f"En el centro de {comuna}"
        hay = {t: [op for op, v in (d["resumen"].get(t) or {}).items() if v.get("en_centro")] for t in tecnologias}
    partes = [f"{t} de {_lista(sorted(hay[t]))}" for t in tecnologias if hay[t]]
    nadie = [t for t in tecnologias if not hay[t]]
    if partes:
        valor = f"{donde} hay cobertura declarada {'; '.join(partes)}."
        if nadie:
            valor += f" Ninguna operadora declara {' ni '.join(nadie)} ahí."
    else:
        valor = f"{donde} ninguna operadora declara cobertura {' ni '.join(tecnologias)}."
    comuna_pct = "; ".join(
        f"{t}: " + ", ".join(f"{op} {_miles(v.get('pct_comuna') or 0)} %"
                             for op, v in sorted((d["resumen"].get(t) or {}).items()))
        for t in tecnologias)
    nota = (f"Superficie de {comuna} con cobertura declarada · {comuna_pct}. {DECLARADA} "
            + ("" if en_punto else "El punto de referencia es el centro de la comuna de la precarga. ")
            + DIRECCION)
    return [herramientas._celda("conectividad", INDICADOR, valor, fuente=SUBTEL["fuente"], url=VISOR,
                                fecha=d.get("fecha_corte") or "", responsable=SUBTEL["responsable"],
                                certeza="aproximado", nota=nota)]
