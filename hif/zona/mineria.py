"""Minería cerca de un lugar, de Sernageomin: instalaciones mineras, pasivos ambientales mineros y proyectos de
exploración (SIGEX).

Lee los archivos nacionales de `scripts/precargar_nacional.py mineria pasivos sigex` (data/nacional/, ver
`hif.lentes.sernageomin`): la búsqueda funciona sin red y en cualquier lugar de Chile. Sin RUT, y el titular o la
empresa solo si es una persona jurídica.

- `datos(lugar)`: el recolector de la búsqueda (`recolectar.RECOLECTORES`). Tres frases citables, cada una con su
  fuente: las instalaciones mineras a menos de 10 km (por estado), los pasivos ambientales mineros (con su nivel de
  riesgo; uno alto o muy alto enciende el tema «Relaves y derrames mineros» del radar) y los proyectos de exploración.
- `capas(lat, lon, radio_m)`: las tres capas del globo (`hif/zona/temas/mineria.py`).

Sin los archivos, todo devuelve [] y la búsqueda sigue.
"""

from __future__ import annotations

from typing import Any

from hif.zona import cercanos, herramientas
from hif.zona import recolectar as rc
from hif.zona.tipos import Dato, Lugar

RADIO_M = 10000
RADIO_TXT = f"{RADIO_M // 1000} km"
CERCANO_MAX_M = 50000  # en el mapa, el más cercano entra aunque quede fuera del radio, hasta aquí
MAX_MAPA = 300  # puntos por capa: en un distrito minero hay cientos de instalaciones a menos de 10 km
MAX_NOMBRES = 3

INSTALACIONES, PASIVOS, SIGEX = "mineria_instalaciones", "mineria_pasivos", "sigex_proyectos"
ESTADOS = {  # grupo ▶ (estados del catastro, cómo se cuentan, color)
    "activa": ({"activa", "irregular operativa"}, ("activa", "activas"), "#c2410c"),
    "proyectada": ({"proyectada", "en revisión de proyecto"}, ("proyectada o en revisión", "proyectadas o en revisión"),
                   "#7c3aed"),
    "paralizada": ({"paralizada por sancion", "paralización por medida provisional"},
                   ("paralizada por la autoridad", "paralizadas por la autoridad"), "#dc2626"),
    "cerrada": (set(), ("abandonada, inactiva o cerrada", "abandonadas, inactivas o cerradas"), "#6b7280"),
}
RIESGOS = {"muy alto": "#7f1d1d", "alto": "#dc2626", "moderado": "#f59e0b", "bajo": "#facc15", "muy bajo": "#84cc16"}
COLOR_SIGEX = "#0d9488"
ADVERTENCIA_INSTALACIONES = ("Catastro de Sernageomin con corte en la fecha indicada: una instalación nueva puede no "
                             "estar. Distancias en línea recta. Que esté catastrada no dice si cumple sus permisos "
                             "ambientales: eso lo fiscaliza la SMA.")
ADVERTENCIA_PASIVOS = ("El nivel de riesgo es el de la evaluación multicriterio (AHP) de Sernageomin, no una medición "
                       "en terreno. Para saber si un pasivo tiene plan de cierre o riesgo de derrumbe, pregunta a "
                       "Sernageomin.")
ADVERTENCIA_SIGEX = ("Explorar no es explotar: un proyecto de exploración puede no llegar nunca a ser una mina. Si "
                     "llega, pasa antes por el SEIA. Solo están los proyectos que no se informaron como "
                     "confidenciales.")


# ---------- texto ----------

def _n(n: int, uno: str, varios: str) -> str:
    return f"{n} {uno if n == 1 else varios}"


def _donde(lugar: Lugar) -> str:
    return f"del centro de {lugar.comuna}" if lugar.alcance == "comuna" and lugar.comuna else "del lugar"


def _grupo(estado: str) -> str:
    return next((g for g, (estados, *_) in ESTADOS.items() if estado in estados), "cerrada")


def _nombre(f: dict[str, str]) -> str:
    """«Mina La Esperanza» (mina subterránea, faena «La Esperanza»); sin nombre (privacidad), solo el tipo."""
    nombre = f.get("instalacion") or ""
    extra = [x for x in (f.get("tipo"), f"faena «{f['faena']}»" if f.get("faena") and f["faena"] != nombre else "")
             if x]
    if not nombre:
        return f"una instalación ({', '.join(extra)})" if extra else "una instalación sin nombre"
    return f"«{nombre}»" + (f" ({', '.join(extra)})" if extra else "")


def _base(archivo: str, capa: str) -> dict[str, str]:
    f = cercanos.fuente(archivo)
    return dict(capa=capa, fuente=f["fuente"], url=f["url"], fecha=f["fecha"], responsable=f["responsable"])


def _corte(archivo: str) -> str:
    fecha = cercanos.fuente(archivo)["fecha"]
    try:
        return f" (corte del {rc._fecha_es(fecha)})"
    except (ValueError, IndexError):
        return ""


# ---------- recolector: frases citables para la ficha ----------

def datos(lugar: Lugar) -> list[Dato]:
    if lugar.lat is None or lugar.lon is None:
        return []
    salida: list[Dato] = []
    if cercanos.tabla(INSTALACIONES):
        salida.append(_instalaciones(lugar))
    if cercanos.tabla(PASIVOS):
        salida.append(_pasivos(lugar))
    if cercanos.tabla(SIGEX):
        salida.append(_exploracion(lugar))
    return salida


def _instalaciones(lugar: Lugar) -> Dato:
    todas = cercanos.cerca(INSTALACIONES, lugar.lat, lugar.lon)
    cerca = [(d, f) for d, f in todas if d <= RADIO_M]
    radio, donde = RADIO_TXT, _donde(lugar)
    if cerca:
        conteo = {g: sum(1 for _, f in cerca if _grupo(f["estado"]) == g) for g in ESTADOS}
        partes = [_n(n, *ESTADOS[g][1]) for g, n in conteo.items() if n]
        reparto = f"{', '.join(partes[:-1])} y {partes[-1]}" if len(partes) > 1 else partes[0]
        d, f = cerca[0]
        texto = (f"A menos de {radio} {donde} hay {_n(len(cerca), 'instalación minera', 'instalaciones mineras')} en "
                 f"el catastro de Sernageomin{_corte(INSTALACIONES)}: {reparto}. La más cercana es {_nombre(f)}, "
                 f"{f['estado']}, a {rc._distancia_txt(d)}.")
    elif todas:
        d, f = todas[0]
        texto = (f"El catastro de Sernageomin{_corte(INSTALACIONES)} no registra instalaciones mineras a menos de "
                 f"{radio} {donde}. La más cercana es {_nombre(f)}, {f['estado']}, a {rc._distancia_txt(d)}.")
    else:
        texto = f"El catastro de Sernageomin no registra instalaciones mineras a menos de {radio} {donde}."
    return Dato("instalaciones_mineras.cercanas", etiqueta="Instalaciones mineras", valor=texto,
                advertencia=ADVERTENCIA_INSTALACIONES, **_base(INSTALACIONES, "entorno"))


def _pasivos(lugar: Lugar) -> Dato:
    todos = cercanos.cerca(PASIVOS, lugar.lat, lugar.lon)
    cerca = [(d, f) for d, f in todos if d <= RADIO_M]
    radio, donde = RADIO_TXT, _donde(lugar)
    altos = [(d, f) for d, f in cerca if f["riesgo"] in ("alto", "muy alto")]
    if cerca:
        d, f = cerca[0]
        cuantos = _n(len(cerca), "pasivo ambiental minero", "pasivos ambientales mineros")
        texto = (f"A menos de {radio} {donde} hay {cuantos} en el catastro de Sernageomin, {len(altos) or 'ninguno'} "
                 f"con riesgo alto o muy alto. El más cercano es {_nombre(f)}, con riesgo "
                 f"{f['riesgo'] or 'sin evaluar'}, a {rc._distancia_txt(d)}.")
    else:
        texto = (f"El catastro de pasivos ambientales mineros de Sernageomin no registra pasivos a menos de {radio} "
                 f"{donde}" + (f"; el más cercano está a {rc._distancia_txt(todos[0][0])}." if todos else "."))
    return Dato("pasivos_mineros.cercanos", etiqueta="Pasivos ambientales mineros", valor=texto, tema="relaves",
                extra={"hallazgo": bool(altos)}, advertencia=ADVERTENCIA_PASIVOS, **_base(PASIVOS, "alertas"))


def _proyecto(d: float, f: dict[str, str]) -> str:
    informado = f"informado en {f['fecha'][:4]}" if f.get("fecha") else ""
    detalle = [x for x in (f.get("titular"), f.get("recursos"), f.get("estado"), informado,
                           f"a {rc._distancia_txt(d)}") if x]
    return f"«{f['proyecto'] or 'sin nombre'}» ({', '.join(detalle)})"


def _exploracion(lugar: Lugar) -> Dato:
    cerca = cercanos.cerca(SIGEX, lugar.lat, lugar.lon, RADIO_M, _ubicado)
    radio, donde = RADIO_TXT, _donde(lugar)
    if cerca:
        lista = "; ".join(_proyecto(d, f) for d, f in cerca[:MAX_NOMBRES])
        cola = f": {lista}." if len(cerca) <= MAX_NOMBRES else f". Los {MAX_NOMBRES} más cercanos: {lista}."
        texto = (f"A menos de {radio} {donde} hay {_n(len(cerca), 'proyecto', 'proyectos')} de exploración minera "
                 f"{'informado' if len(cerca) == 1 else 'informados'} a Sernageomin en el SIGEX{cola}")
    else:
        texto = f"Sernageomin no registra proyectos de exploración minera (SIGEX) a menos de {radio} {donde}."
    return Dato("exploracion_minera.sigex", etiqueta="Exploración minera (SIGEX)", valor=texto,
                advertencia=ADVERTENCIA_SIGEX, **_base(SIGEX, "construccion"))


# ---------- capas del globo ----------

def _ubicado(f: dict[str, str]) -> bool:
    """Los proyectos del SIGEX con la ubicación fuera de su región declarada no se usan (hif.lentes.sernageomin)."""
    return str(f.get("ubicacion_dudosa", "")).lower() != "true"


def _en_mapa(archivo: str, lat: float, lon: float, radio_m: int) -> list[tuple[float, dict[str, str]]]:
    todas = cercanos.cerca(archivo, lat, lon, 0, _ubicado)
    dentro = [(d, f) for d, f in todas if d <= max(radio_m, RADIO_M)][:MAX_MAPA]
    return dentro or [x for x in todas[:1] if x[0] <= CERCANO_MAX_M]


def capas(lat: float, lon: float, radio_m: int = 0) -> list[dict[str, Any]]:
    salida = []
    if cercanos.tabla(INSTALACIONES):
        salida.append(_capa_instalaciones(lat, lon, radio_m))
    if cercanos.tabla(PASIVOS):
        salida.append(_capa_pasivos(lat, lon, radio_m))
    if cercanos.tabla(SIGEX):
        salida.append(_capa_sigex(lat, lon, radio_m))
    return [c for c in salida if c]


def _capa(id_: str, titulo: str, tipo: str, archivo: str, feats: list[dict[str, Any]], color: str,
          nota: str) -> dict[str, Any] | None:
    if not feats:
        return None
    f = cercanos.fuente(archivo)
    base = {"fuente": f["fuente"], "url": f["url"], "responsable": f["responsable"]}
    return herramientas._capa(id_, titulo, tipo, base, f["fecha"], feats, visible=False, color=color, nota=nota)


def _punto(f: dict[str, str]) -> dict[str, Any]:
    return {"type": "Point", "coordinates": [float(f["lon"]), float(f["lat"])]}


def _capa_instalaciones(lat: float, lon: float, radio_m: int) -> dict[str, Any] | None:
    fuente = cercanos.fuente(INSTALACIONES)
    feats = []
    for d, f in _en_mapa(INSTALACIONES, lat, lon, radio_m):
        detalle = " · ".join(x for x in (f["tipo"].capitalize(), f"faena «{f['faena']}»" if f["faena"] else "",
                                         f"categoría {f['categoria']}" if f["categoria"] else "", f["recurso"],
                                         f["estado"], f["empresa"], f"a {rc._distancia_txt(d)} del lugar consultado")
                             if x)
        feats.append(herramientas._feature(
            _punto(f), id=f"instalacion_minera:{f['id']}", nombre=f["instalacion"] or f["tipo"].capitalize(),
            tipo="instalacion_minera", estado=None, detalle=detalle, estado_mina=f["estado"],
            distancia_km=round(d / 1000, 1), fuente=fuente["fuente"], fecha=fuente["fecha"], url=fuente["url"],
            certeza="✔", color=ESTADOS[_grupo(f["estado"])][2]))
    leyenda = ". ".join(f"{nombres[1].capitalize()}: {color}" for _, nombres, color in ESTADOS.values())
    return _capa("instalaciones_mineras", "Instalaciones mineras (Sernageomin)", "instalacion_minera", INSTALACIONES,
                 feats, ESTADOS["activa"][2],
                 f"{leyenda}. Catastro de Sernageomin; las de más de 10 km no se muestran, salvo la más cercana.")


def _capa_pasivos(lat: float, lon: float, radio_m: int) -> dict[str, Any] | None:
    fuente = cercanos.fuente(PASIVOS)
    feats = []
    for d, f in _en_mapa(PASIVOS, lat, lon, radio_m):
        faena = f"faena «{f['faena']}»" if f["faena"] else ""
        riesgo = f"riesgo {f['riesgo']}" if f["riesgo"] else ""
        detalle = " · ".join(x for x in ("Pasivo ambiental minero", f["tipo"], faena, riesgo, f["estado"],
                                         f"a {rc._distancia_txt(d)} del lugar consultado") if x)
        feats.append(herramientas._feature(
            _punto(f), id=f"pasivo_minero:{f['id']}",
            nombre=f["instalacion"] or f["faena"] or "Pasivo ambiental minero",
            tipo="pasivo_minero", estado=None, detalle=detalle, riesgo=f["riesgo"], distancia_km=round(d / 1000, 1),
            fuente=fuente["fuente"], fecha=fuente["fecha"], url=fuente["url"], certeza="✔",
            color=RIESGOS.get(f["riesgo"], "#6b7280")))
    return _capa("pasivos_mineros", "Pasivos ambientales mineros (Sernageomin)", "pasivo_minero", PASIVOS, feats,
                 RIESGOS["alto"], "Color según el nivel de riesgo de la evaluación de Sernageomin: muy alto (granate), "
                                  "alto (rojo), moderado (naranjo), bajo (amarillo) y muy bajo (verde).")


def _capa_sigex(lat: float, lon: float, radio_m: int) -> dict[str, Any] | None:
    fuente = cercanos.fuente(SIGEX)
    feats = []
    for d, f in _en_mapa(SIGEX, lat, lon, radio_m):
        detalle = " · ".join(x for x in ("Exploración minera (SIGEX)", f["titular"], f["recursos"], f["estado"],
                                         f"informado el {f['fecha']}" if f["fecha"] else "",
                                         f"a {rc._distancia_txt(d)} del lugar consultado") if x)
        feats.append(herramientas._feature(
            _punto(f), id=f"sigex:{f['id']}", nombre=f["proyecto"] or "Proyecto de exploración",
            tipo="exploracion_minera", estado=None, detalle=detalle, distancia_km=round(d / 1000, 1),
            fuente=fuente["fuente"], fecha=f["fecha"] or fuente["fecha"], url=f["enlace"] or fuente["url"], certeza="✔",
            color=COLOR_SIGEX))
    return _capa("exploracion_sigex", "Exploración minera · SIGEX (Sernageomin)", "exploracion_minera", SIGEX, feats,
                 COLOR_SIGEX,
                 f"Proyectos de exploración informados a Sernageomin, con el enlace a su ficha en el SIGEX. "
                 f"{ADVERTENCIA_SIGEX}")
