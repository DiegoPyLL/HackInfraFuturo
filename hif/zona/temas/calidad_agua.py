"""Calidad del agua (#106): las estaciones donde se mide, coloreadas según cumplan o no la norma, y una celda.

Lee `data/lentes/<slug>/calidad_agua.geojson` (`scripts/precargar_calidad_agua.py`): estaciones de calidad de aguas
de la DGA (ríos, canales, pozos y fuentes de agua potable rural) y, en el mar, las del POAL de DIRECTEMAR. El color
sigue la escala de `dashboard/src/globo/colores.ts` (la de las columnas SINCA del aire) según la razón valor/límite;
gris = sin resultados abiertos (los de la DGA están tras un captcha en el Banco Nacional de Aguas: se piden).

No es `agua.json`: esos son derechos de agua de la DGA (cuánta agua se otorga), no calidad.
"""
from __future__ import annotations

from typing import Any

from hif.zona import herramientas as h
from hif.zona import lentes
from hif.zona.recolectar import distancia_m
from hif.zona import temas
from hif.zona.temas import Zona

ARCHIVO = "calidad_agua.geojson"
STATUS = {"bueno": "#1f9d55", "aviso": "#f2a600", "serio": "#dc3c3d"}  # = STATUS de dashboard/src/globo/colores.ts
SIN_RESULTADO = "#8a8f98"
DGA = {"fuente": "DGA · Red Hidrométrica Nacional, estaciones de calidad de aguas",
       "url": "https://snia.mop.gob.cl/BNAConsultas/reportes", "responsable": "Dirección General de Aguas (DGA, MOP)"}
DIRECTEMAR = "Dirección General del Territorio Marítimo y de Marina Mercante (DIRECTEMAR)"


def color_norma(r: float | None) -> str:
    """La misma escala que `colorNorma()` del globo: sobre la norma, desde la mitad, bajo la mitad."""
    if r is None:
        return SIN_RESULTADO
    return STATUS["serio"] if r >= 1 else STATUS["aviso"] if r >= 0.5 else STATUS["bueno"]


def _km(m: float) -> str:
    return f"{m / 1000:.1f} km".replace(".", ",")


def _pct(r: float) -> str:
    return "menos del 1 %" if r < 0.01 else f"{h._miles(round(r * 100))} %"


def _medicion(p: dict[str, Any]) -> dict[str, Any] | None:
    """La medición que manda: la más cerca (o más sobre) su norma."""
    con = [m for m in p.get("mediciones") or [] if m.get("razon_norma") is not None]
    return max(con, key=lambda m: m["razon_norma"]) if con else None


def _detalle(p: dict[str, Any]) -> str:
    if m := _medicion(p):
        lado = "sobre" if m["razon_norma"] >= 1 else "bajo"
        return (f"{p['red']} · {p['medio']} · {m['parametro'].lower()} {m['valor']} {m['unidad']} el {m['fecha']}: "
                f"{lado} el límite de {h._miles(m['limite'])} de la {m['norma']} ({_pct(m['razon_norma'])} del límite)")
    estado = ("vigente" + (f" desde {p['desde'][:4]}" if p.get("desde") else "")) if p.get("vigente") else \
        ("suspendida" + (f" en {p['hasta'][:4]}" if p.get("hasta") else ""))
    return f"{p['red']} · {p['medio']} · {estado} · sin resultados abiertos: se piden a la DGA"


def _datos(z: Zona) -> dict[str, Any] | None:
    return h._leer(z.slug, ARCHIVO) if z.slug else None


def _fuente(datos: dict[str, Any], id_: str) -> dict[str, Any]:
    return next((f for f in (datos.get("metadatos") or {}).get("fuentes") or [] if f.get("id") == id_), {})


def capas(z: Zona) -> list[dict[str, Any]]:
    datos = _datos(z)
    if datos is None:
        return []
    feats = []
    for _, _, f in temas.features_grupo(z, ARCHIVO):  # la comuna y, en el Gran Santiago, toda la ciudad
        p = f["properties"]
        feats.append(h._feature(f["geometry"], id=p["id"], nombre=p["nombre"], tipo="calidad_agua", estado=None,
                                detalle=_detalle(p), fuente=p["fuente"], url=p["url"], certeza=p["certeza"],
                                fecha=p.get("fecha") or _fuente(datos, "dga_calidad").get("fecha_consulta", ""),
                                color=color_norma(p.get("razon_norma")), lat=p["lat"], lon=p["lon"]))
    dga = _fuente(datos, "dga_calidad")
    nota = ("Verde: bajo la mitad del límite de la norma; amarillo: desde la mitad; rojo: sobre la norma; gris: sin "
            "resultados abiertos (los de la DGA están en el Banco Nacional de Aguas, tras un captcha: se piden por "
            "transparencia).")
    if not feats:
        nota = f"La DGA no tiene estaciones de calidad de aguas en {z.comuna} ni a su alrededor."
    elif temas.grupo(z):
        nota += " Se muestran las estaciones de todo el Gran Santiago."
    return [h._capa("calidad_agua", "Calidad del agua: estaciones de medición (DGA · POAL)", "calidad_agua", DGA,
                    dga.get("fecha_consulta", ""), feats, visible=False, nota=nota, color=SIN_RESULTADO,
                    leyenda=[(STATUS["bueno"], "Bajo la mitad de la norma"), (STATUS["aviso"], "Desde la mitad de la norma"),
                             (STATUS["serio"], "Sobre la norma"), (SIN_RESULTADO, "Sin resultados abiertos")])]


def _referencia(z: Zona) -> tuple[float, float] | None:
    if z.lat is not None and z.lon is not None:
        return z.lat, z.lon
    c = (lentes.precargas().get(z.slug) or {}).get("centroide")
    return tuple(c) if c else None


def celdas(z: Zona) -> list[dict[str, Any]]:
    datos = _datos(z)
    indicador = "Calidad del agua (DGA)"
    if datos is None:
        return [h._celda("agua", indicador, nota="Las estaciones de calidad de aguas no están precargadas para esta "
                                                 "comuna.",
                         solicitud=h._solicitud(DGA["responsable"],
                                                f"los resultados de las estaciones de calidad de aguas de la Red "
                                                f"Hidrométrica más cercanas a {z.comuna}, de los últimos tres años, "
                                                f"con los parámetros que superan la norma aplicable."))]
    ref = _referencia(z)
    # copias: lo que devuelve `_leer` queda en caché y no se toca
    estaciones = [{**f["properties"], "_m": distancia_m(*ref, f["properties"]["lat"], f["properties"]["lon"])
                   if ref else 0} for f in datos.get("features") or []]
    dga = sorted((p for p in estaciones if p["red"] == "DGA"), key=lambda p: (not p["vigente"], p["_m"]))
    medidas = sorted((p for p in estaciones if _medicion(p)), key=lambda p: p["_m"])
    f_dga = _fuente(datos, "dga_calidad")
    consulta = f"DGA, Red Hidrométrica, consultada el {f_dga.get('fecha_consulta', '')}"
    cerca = (f"La estación de calidad de aguas de la DGA vigente más cercana es «{dga[0]['nombre']}», "
             f"{dga[0]['medio']}, a {_km(dga[0]['_m'])}; hay {h._miles(len(dga))} en {z.comuna} y sus alrededores "
             f"({consulta}). Sus resultados no son datos abiertos descargables.") if dga and dga[0]["vigente"] else ""
    if medidas:
        p, m = medidas[0], _medicion(medidas[0])
        f_poal = _fuente(datos, "poal")
        lado = "sobre" if m["razon_norma"] >= 1 else "bajo"
        indicador = "Calidad del agua (DGA · POAL)"
        valor = (f"La medición más reciente publicada cerca es del POAL de DIRECTEMAR en «{p['nombre']}», a "
                 f"{_km(p['_m'])}, del {m['fecha']}: {m['parametro'].lower()} {m['valor']} {m['unidad']}, {lado} el "
                 f"límite de {h._miles(m['limite'])} de la {m['norma']}.")
        return [h._celda("agua", indicador, valor, fuente=p["fuente"], url=f_poal.get("archivo") or p["url"],
                         fecha=m["fecha"], responsable=DIRECTEMAR, certeza="aproximado", estandar=m["norma"],
                         nota=f"Medición de {m['fecha'][:4]}: es la última planilla de agua de mar que DIRECTEMAR "
                              f"publica para {z.comuna} y puede no reflejar el agua de hoy. " + cerca)]
    codigos = ", ".join(f"{p['nombre']} ({p['cod_bna']})" for p in dga[:5])
    if dga:
        return [h._celda("agua", indicador, fuente=DGA["fuente"], url=DGA["url"], responsable=DGA["responsable"],
                         fecha=f_dga.get("fecha_consulta", ""),
                         nota=cerca or f"Las estaciones de la DGA cercanas están suspendidas ({consulta}).",
                         solicitud=h._solicitud(DGA["responsable"],
                                                f"los resultados de laboratorio de los últimos tres años de las "
                                                f"estaciones de calidad de aguas {codigos}, con los parámetros que "
                                                f"superan la norma aplicable."))]
    costa = bool((h._leer(z.slug, "base.geojson") or {}).get("costa"))
    return [h._celda("agua", indicador, fuente=DGA["fuente"], url=DGA["url"], fecha=f_dga.get("fecha_consulta", ""),
                     nota=f"La DGA no tiene estaciones de calidad de aguas en {z.comuna} ni a su alrededor ({consulta})."
                          + (" En el mar mide el POAL de DIRECTEMAR, que no publica en su sitio "
                             "resultados de esta bahía." if costa else ""),
                     solicitud=h._solicitud(DIRECTEMAR, f"los resultados del Programa de Observación del Ambiente "
                                                        f"Litoral (POAL) en la bahía de {z.comuna} de los últimos "
                                                        f"tres años, por estación y parámetro.") if costa else
                     h._solicitud(DGA["responsable"], f"las mediciones de calidad de aguas superficiales y "
                                                      f"subterráneas disponibles para {z.comuna}."))]
