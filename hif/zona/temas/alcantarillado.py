"""Alcantarillado (#107): dónde se tratan y se descargan las aguas servidas de la zona.

Capa del globo con las plantas de tratamiento de aguas servidas y los emisarios submarinos que la SMA registra como
unidades fiscalizables (`data/lentes/<slug>/sma_unidades.json`, ya precargado: funciona sin red), cada una con su
historial: RCA, fiscalizaciones y procedimientos sancionatorios.

No suma celdas: la cobertura de alcantarillado (Censo 2024) y el territorio operacional de la sanitaria (SISS) ya
están en el tablero desde `hif/zona/peritaje.py` (#119).
"""
from __future__ import annotations

import re
from typing import Any

from hif.zona import herramientas as h
from hif.zona import lentes
from hif.zona.recolectar import distancia_m
from hif.zona.temas import Zona

AGUAS_SERVIDAS = re.compile(r"aguas servidas|\bptas\b", re.I)
EMISARIO = re.compile(r"emisario", re.I)
MAX_KM = 60  # como hif/lentes/precarga.MAX_KM_UNIDAD: una unidad más lejos del centro de la comuna está mal ubicada
COLOR = {"planta_aguas_servidas": "#1f6fb2", "emisario": "#7b4fa6"}


def tipo(u: dict[str, Any]) -> str | None:
    """«planta_aguas_servidas», «emisario» o None (RILes, agua potable, rellenos sanitarios y lo demás no cuentan)."""
    if EMISARIO.search(u.get("nombre") or ""):
        return "emisario"
    if AGUAS_SERVIDAS.search(f"{u.get('nombre') or ''} {u.get('subcategoria') or ''}"):
        return "planta_aguas_servidas"
    return None


def _n(n: int, uno: str, varios: str) -> str:
    return f"{h._miles(n)} {uno if n == 1 else varios}"


def _rca(descripcion: str) -> str:
    """«RCA 636-2007-XIII» ▶ «636/2007»; «RCA -1998-XIII» (sin número) ▶ «de 1998»."""
    m = re.match(r"(?:RCA\s*)?(\d*)(?:/\d{4})?-(\d{4})", descripcion or "")
    if not m:
        return descripcion
    return f"{m[1]}/{m[2]}" if m[1] else f"de {m[2]}"


def historial(u: dict[str, Any]) -> str:
    """RCA, fiscalizaciones y sancionatorios de la unidad, en una línea."""
    partes = []
    rca = [i for i in u.get("instrumentos") or [] if i.get("sigla") == "RCA"]
    if rca:
        partes.append(_n(len(rca), "RCA", "RCA") + f" ({', '.join(_rca(i['descripcion']) for i in rca)})")
    f = u.get("fiscalizaciones") or {}
    anios = sorted(f.get("por_anio") or {})
    if f.get("total"):
        rango = anios[0] if len(anios) == 1 else f"{anios[0]}–{anios[-1]}"
        partes.append(_n(f["total"], "fiscalización", "fiscalizaciones") + (f" ({rango})" if anios else ""))
    else:
        partes.append("sin fiscalizaciones registradas")
    s = u.get("sancionatorios") or []
    if s:
        multa = u.get("multa_total_uta") or 0
        partes.append(_n(len(s), "procedimiento sancionatorio", "procedimientos sancionatorios")
                      + (f" (multas por {h._miles(multa)} UTA)" if multa else ""))
    else:
        partes.append("sin procedimientos sancionatorios")
    return "SMA: " + ", ".join(partes) + "."


def _detalle(u: dict[str, Any], t: str) -> str:
    if t == "planta_aguas_servidas":
        que = "Planta de tratamiento de aguas servidas"
    elif AGUAS_SERVIDAS.search(u.get("subcategoria") or ""):
        que = "Emisario de aguas servidas"
    else:
        que = (f"Emisario de una industria ({(u.get('subcategoria') or 'otra').lower()}): descarga residuos "
               f"industriales líquidos, no las aguas servidas de las casas")
    return f"{que} · {historial(u)}"


def _fecha_sma(slug: str, z: Zona) -> str:
    return next((f.get("leido") for f in h._leer(slug, "fuentes.json") or [] if f.get("id") == "sma"), "") or z.fecha


def capas(z: Zona) -> list[dict[str, Any]]:
    unidades = h._leer(z.slug, "sma_unidades.json") if z.slug else None
    if unidades is None:
        return []
    centro = (lentes.precargas().get(z.slug) or {}).get("centroide")
    fecha = _fecha_sma(z.slug, z)
    feats = []
    for u in unidades:
        t = tipo(u)
        if not t or u.get("lat") is None or u.get("lon") is None:
            continue
        if centro and distancia_m(*centro, u["lat"], u["lon"]) > MAX_KM * 1000:
            continue
        if z.radio_m and z.lat is not None and z.lon is not None and \
                distancia_m(z.lat, z.lon, u["lat"], u["lon"]) > z.radio_m + 2000:
            continue
        feats.append(h._feature({"type": "Point", "coordinates": [u["lon"], u["lat"]]},
                                id=f"alcantarillado:{u['id']}", nombre=str(u.get("nombre") or "").title(), tipo=t,
                                estado=None, detalle=_detalle(u, t), fuente=h.SMA["fuente"], fecha=fecha,
                                url=u.get("link") or h.SMA["url"], certeza="✔", color=COLOR[t],
                                lat=u["lat"], lon=u["lon"], fiscalizaciones=(u.get("fiscalizaciones") or {}).get("total", 0),
                                procedimientos=len(u.get("sancionatorios") or []),
                                multa_uta=u.get("multa_total_uta") or 0))
    plantas = sum(1 for f in feats if f["properties"]["tipo"] == "planta_aguas_servidas")
    if feats:
        hay = [texto for n, texto in ((plantas, _n(plantas, "planta", "plantas") + " de tratamiento de aguas servidas "
                                                "(azul)"),
                                      (len(feats) - plantas, _n(len(feats) - plantas, "emisario", "emisarios")
                                       + " (morado)")) if n]
        nota = (f"La SMA registra {' y '.join(hay)}, con su historial de fiscalización. Fuera del "
                f"territorio operacional de la sanitaria no hay red concesionada: ahí el agua y el alcantarillado, si "
                f"existen, los dan Servicios Sanitarios Rurales (Ley 20.998) o soluciones particulares (fosa, pozo).")
    else:
        nota = (f"La SMA no registra plantas de tratamiento de aguas servidas ni emisarios en {z.comuna}: las aguas "
                f"servidas de la comuna pueden tratarse en otra.")
    return [h._capa("alcantarillado", "Aguas servidas: plantas de tratamiento y emisarios", "planta_aguas_servidas",
                    h.SMA, fecha, feats, visible=False, nota=nota, color=COLOR["planta_aguas_servidas"])]
