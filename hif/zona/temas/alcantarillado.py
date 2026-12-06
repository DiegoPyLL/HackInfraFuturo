"""Alcantarillado (#107): dónde se tratan y se descargan las aguas servidas de la zona.

Dos capas del globo, sin red:
- `alcantarillado`: las plantas de tratamiento de aguas servidas y los emisarios submarinos que la SMA registra como
  unidades fiscalizables (`data/lentes/<slug>/sma_unidades.json`), cada una con su historial: RCA, fiscalizaciones y
  procedimientos sancionatorios.
- `alcantarillado_territorio`: el territorio operacional de cada sanitaria (SISS), con la cobertura 2024 de su
  localidad (`territorio_sanitario.geojson`, de `scripts/precargar_territorio_sanitario.py`). Certeza ≈.

No suma celdas: la cobertura de alcantarillado (Censo 2024) y el territorio operacional de la sanitaria (SISS) ya
están en el tablero desde `hif/zona/peritaje.py` (#119).
"""
from __future__ import annotations

import math
import re
from typing import Any

from hif.zona import herramientas as h
from hif.zona import lentes
from hif.zona.recolectar import distancia_m
from hif.zona import temas
from hif.zona.temas import Zona

AGUAS_SERVIDAS = re.compile(r"aguas servidas|\bptas\b", re.I)
EMISARIO = re.compile(r"emisario", re.I)
MAX_KM = 60  # como hif/lentes/precarga.MAX_KM_UNIDAD: una unidad más lejos del centro de la comuna está mal ubicada
COLOR = {"planta_aguas_servidas": "#1f6fb2", "emisario": "#7b4fa6", "territorio": "#9cc3e6"}
ARCHIVO_TERRITORIO = "territorio_sanitario.geojson"  # scripts/precargar_territorio_sanitario.py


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
    fecha = _fecha_sma(z.slug, z)
    feats = []
    vistas: set[str] = set()
    for slug in temas.slugs(z):  # la comuna y, en el Gran Santiago, toda la ciudad (sin cortar por radio)
        centro = (lentes.precargas().get(slug) or {}).get("centroide")
        for u in (unidades if slug == z.slug else h._leer(slug, "sma_unidades.json")) or []:
            t = tipo(u)
            if not t or u.get("lat") is None or u.get("lon") is None or str(u.get("id")) in vistas:
                continue
            if centro and distancia_m(*centro, u["lat"], u["lon"]) > MAX_KM * 1000:
                continue
            vistas.add(str(u.get("id")))
            feats.append(h._feature({"type": "Point", "coordinates": [u["lon"], u["lat"]]},
                                    id=f"alcantarillado:{u['id']}", nombre=str(u.get("nombre") or "").title(), tipo=t,
                                    estado=None, detalle=_detalle(u, t), fuente=h.SMA["fuente"], fecha=fecha,
                                    url=u.get("link") or h.SMA["url"], certeza="✔", color=COLOR[t],
                                    lat=u["lat"], lon=u["lon"],
                                    fiscalizaciones=(u.get("fiscalizaciones") or {}).get("total", 0),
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
                    h.SMA, fecha, feats, visible=False, nota=nota, color=COLOR["planta_aguas_servidas"],
                    leyenda=[(COLOR[t], n) for t, n in (("planta_aguas_servidas", "Planta de tratamiento"),
                                                        ("emisario", "Emisario"))
                             if any(f["properties"]["tipo"] == t for f in feats)]),
            *_territorio(z)]


def _pct(v: float | None) -> str:
    """0,9995 ▶ «99,9 %» (redondea hacia abajo: no promete el 100 % que no hay); 1 ▶ «100 %»."""
    if v is None:
        return "?"
    return f"{math.floor(v * 1000) / 10:.1f} %".replace(".", ",").replace(",0 %", " %")


def _territorio(z: Zona) -> list[dict[str, Any]]:
    """El territorio operacional de cada sanitaria (SISS) con la cobertura 2024 de su localidad. Es ≈: la SISS lo
    publica como referencial (los límites oficiales están en los decretos de concesión) y estar dentro no garantiza
    que cada casa esté conectada."""
    # en el Gran Santiago, el archivo unido de toda la ciudad (scripts/precargar_grupos.py); si no, el de la comuna
    datos = temas.leer_grupo(z, ARCHIVO_TERRITORIO) or h._leer(z.slug, ARCHIVO_TERRITORIO)
    if datos is None:
        return []
    fuentes = {f["id"]: f for f in (datos.get("metadatos") or {}).get("fuentes") or []}
    to, cob = fuentes.get("siss_territorio", {}), fuentes.get("siss_coberturas", {})
    feats = []
    for f in datos.get("features") or []:
        p = f["properties"]
        if p.get("cobertura_alc") is not None:
            detalle = (f"Territorio operacional de {p['empresa']} · cobertura dentro del territorio a dic. 2024: agua "
                       f"potable {_pct(p.get('cobertura_ap'))}, alcantarillado {_pct(p['cobertura_alc'])} "
                       f"({_n(p.get('no_conectados_alc') or 0, 'inmueble', 'inmuebles')} sin conectar), tratamiento "
                       f"{_pct(p.get('cobertura_tas'))} (SISS)")
            fecha = cob.get("fecha_corte", "")
        else:
            detalle = f"Territorio operacional de {p['empresa']} · sin cobertura 2024 en el informe de la SISS"
            fecha = to.get("fecha_consulta", "")
        feats.append(h._feature(f["geometry"], id=p["id"], nombre=f"{p['localidad']} ({p['empresa']})",
                                tipo="territorio_sanitario", estado=None, detalle=detalle, fuente=to.get("nombre", ""),
                                fecha=fecha, url=cob.get("url") or to.get("url", ""), certeza="≈",
                                color=COLOR["territorio"]))
    base = {"fuente": to.get("nombre", ""), "url": to.get("url", ""), "responsable": to.get("responsable", "")}
    nota = ("Dentro del polígono la sanitaria debe dar agua potable y alcantarillado a quien lo pida; eso no garantiza "
            "que cada casa esté conectada. Fuera no hay red concesionada (no quiere decir «sin alcantarillado»): ahí "
            "operan Servicios Sanitarios Rurales (Ley 20.998) o soluciones particulares. Límites referenciales de la "
            f"SISS, recortados al área {'del Gran Santiago' if temas.grupo(z) else 'de la lente'}.")
    return [h._capa("alcantarillado_territorio", "Territorio operacional de las sanitarias (SISS)",
                    "territorio_sanitario", base, to.get("fecha_consulta", ""), feats, visible=False,
                    certeza="aproximado", nota=nota, color=COLOR["territorio"])]
