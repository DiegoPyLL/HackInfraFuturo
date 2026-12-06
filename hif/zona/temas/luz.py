"""Luz nocturna (#105): el brillo nocturno VIIRS como imagen del globo y como celda del tablero (`ruido_luz`).

Lee `data/lentes/<slug>/luz.json` y `luz.png`, que escribe `scripts/precargar_luz.py` desde NASA GIBS (Black Marble
VNP46A2, sin cuenta; ver hif/lentes/luz.py). Sin esa precarga no suma nada: la norma lumínica y las Áreas
Astronómicas ya tienen su celda en el peritaje (#119), y aquí no se repiten.

La capa no trae features: trae `imagen` = {url (data URL del PNG, para no necesitar otro endpoint), oeste, sur, este,
norte, unidad, tope, leyenda}. El globo la dibuja como una imagen sobre el terreno; el mapa plano la ignora.
"""
from __future__ import annotations

import base64
from typing import Any

from hif.zona import herramientas, lentes
from hif.zona.temas import Zona

ID = "luz"
TITULO = "Luz nocturna (VIIRS)"
INDICADOR = "Radiancia nocturna (VIIRS)"
ESTANDAR = ("Ninguna norma pone un límite a este valor: la norma lumínica (D.S. 1/2022 MMA) regula luminarias, "
            "avisos y faenas, no la luz que ve el satélite.")
SIN_GLOBO = "En el modo Google 3D no hay superficie de globo y la imagen no se dibuja."
SATURADA_PCT = 5  # si más de esto de la comuna pasó el tope de la escala, su media es solo un piso


def _precarga(z: Zona) -> dict[str, Any] | None:
    d = herramientas._leer(z.slug, "luz.json") if z.slug else None
    return d if d and (lentes.DATOS / z.slug / d.get("imagen", "luz.png")).is_file() else None


def _num(x: float) -> str:
    texto = f"{x:.1f}" if x >= 10 else f"{x:.2f}".rstrip("0").rstrip(".")
    return texto.replace(".", ",")


def _pct(x: float) -> str:
    return f"{x:.0f}" if x >= 10 else _num(x)


def _noches(d: dict[str, Any]) -> str:
    return f"{len(d['fechas'])} noches de {d['anio']} (una por mes)"


def capas(z: Zona) -> list[dict[str, Any]]:
    d = _precarga(z)
    if not d:
        return []
    png = (lentes.DATOS / z.slug / d.get("imagen", "luz.png")).read_bytes()
    capa = herramientas._capa(
        ID, TITULO, "luz", {"fuente": d["fuente"], "url": d["url"], "responsable": d["responsable"]}, str(d["anio"]), [],
        visible=False, certeza="aproximado",
        nota=f"Radiancia media de {_noches(d)}, en {d['unidad']}. Es la luz que sale hacia arriba, no el brillo del "
             f"cielo desde el suelo. {SIN_GLOBO}")
    capa["imagen"] = {"url": "data:image/png;base64," + base64.b64encode(png).decode("ascii"), **d["rectangulo"],
                      "unidad": d["unidad"], "tope": d["tope"], "leyenda": d["rampa"]}
    return [capa]


def celdas(z: Zona) -> list[dict[str, Any]]:
    d = _precarga(z)
    c, r = (d or {}).get("comuna") or {}, (d or {}).get("region") or {}
    if not d or c.get("media") is None:
        return []
    saturada = (c.get("sobre_tope_pct") or 0) >= SATURADA_PCT
    valor = f"≈ {_num(c['media'])} {d['unidad']}{' o más' if saturada else ''} de radiancia media en {c['nombre']} en {d['anio']}"
    if r.get("media") and saturada:  # la media de la comuna es solo un piso: la razón con la región no se sostiene
        valor += f"; la de la {r['nombre']} es {_num(r['media'])}, con la misma escala"
    elif r.get("media"):
        veces = c["media"] / r["media"]
        if 0.9 <= veces <= 1.1:
            valor += f", parecida a la de la {r['nombre']} ({_num(r['media'])})"
        elif veces > 1:
            valor += f", {_num(round(veces, 1))} veces la de la {r['nombre']} ({_num(r['media'])})"
        else:
            valor += f", menos que la de la {r['nombre']} ({_num(r['media'])})"
    valor += "."
    if c.get("maxima") is not None and not saturada:
        valor += (f" El punto más brillante llega al tope de la escala ({_num(d['tope'])} o más)."
                  if c["maxima"] >= d["tope"] else f" El punto más brillante llega a {_num(c['maxima'])}.")
    nota = (f"Promedio de {_noches(d)} del satélite VIIRS, leído de la imagen de NASA GIBS: mide la luz que sale hacia "
            f"arriba, no el brillo del cielo que ve una persona desde el suelo.")
    if c.get("sobre_tope_pct"):
        nota += (f" El {_pct(c['sobre_tope_pct'])} % de la comuna pasó el tope de la escala ({_num(d['tope'])}) alguna "
                 f"noche: ahí la radiancia real es mayor y la media se queda corta.")
    return [herramientas._celda("ruido_luz", INDICADOR, valor, fuente=d["fuente"], url=d["url"], fecha=str(d["anio"]),
                                responsable=d["responsable"], certeza="aproximado", estandar=ESTANDAR, nota=nota)]
