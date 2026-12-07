"""Edificios alrededor de un punto, para dibujarlos en 3D en el globo y pintarlos por altura.

    edificios(lat, lon, radio_m)  → GeoJSON con la planta de cada edificio y, si se sabe, sus pisos y su altura

Salen de OpenStreetMap (ODbL), consultado con Overpass sin llave. Se prueban varios servidores públicos, porque
cualquiera puede estar caído, y la respuesta queda guardada 30 días en `data/cache/cuadra/edificios/`.

La altura es la etiqueta `height` o, si falta, `building:levels` × 2,7 m (≈). En Chile la mayoría de los edificios de
OpenStreetMap no trae ninguna de las dos: esos quedan **sin altura** aquí, nunca con una inventada. Para ellos,
`hif/zona/alturas.py` trae una altura estimada desde satélite, y `hif/zona/norma.py`, la altura que permite el plan
regulador donde el MINVU la publica.
"""

from __future__ import annotations

import json
import logging
import re
import time
from pathlib import Path
from typing import Any

import httpx

from hif.zona import cuadra, geo
from hif.zona.simular import ALTURA_PISO_M

log = logging.getLogger(__name__)

SERVIDORES = ("https://overpass.openstreetmap.fr/api/interpreter",
              "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
              "https://overpass.private.coffee/api/interpreter",
              "https://overpass.kumi.systems/api/interpreter",
              "https://overpass-api.de/api/interpreter")
USER_AGENT = "hif-zona-prototipo/0.1"
OSM = {"fuente": "OpenStreetMap · edificios", "url": "https://www.openstreetmap.org/copyright",
       "licencia": "© colaboradores de OpenStreetMap (ODbL)"}
RADIO_MAXIMO = 600
MAXIMO = 4000
VIGENCIA_S = 30 * 24 * 3600
VUELTAS = 2  # los servidores públicos se caen de a ratos: se recorre la lista dos veces antes de rendirse
PAUSA_S = 1.5
CACHE = cuadra.CACHE / "edificios"

# Tramos de pisos para pintar (el globo usa estos mismos cortes en la leyenda).
TRAMOS = ((2, "1 a 2 pisos"), (5, "3 a 5"), (10, "6 a 10"), (20, "11 a 20"), (10**6, "más de 20"))


class SinServicio(RuntimeError):
    """Ningún servidor de Overpass respondió."""


def _post(url: str, consulta: str) -> Any:
    """Los tests reemplazan esta función."""
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=httpx.Timeout(30.0, connect=6.0)) as h:
        r = h.post(url, data={"data": consulta})
    r.raise_for_status()
    return r.json()


def _pedir(lat: float, lon: float, radio_m: int) -> list[dict[str, Any]]:
    consulta = (f'[out:json][timeout:30];way["building"](around:{radio_m},{lat:.5f},{lon:.5f});'
                f"out tags geom {MAXIMO};")
    errores = []
    for vuelta in range(VUELTAS):
        if vuelta:
            time.sleep(PAUSA_S)
        for url in SERVIDORES:
            try:
                datos = _post(url, consulta)
                if isinstance(datos, dict) and isinstance(datos.get("elements"), list):
                    return datos["elements"]
                errores.append(f"{url.split('/')[2]}: respuesta sin elementos")
            except Exception as exc:  # noqa: BLE001  (caído, 504, HTML en vez de JSON: se prueba el siguiente)
                errores.append(f"{url.split('/')[2]}: {str(exc)[:80]}")
    raise SinServicio("; ".join(errores))


def _metros(texto: Any) -> float | None:
    m = re.match(r"\s*(\d+(?:[.,]\d+)?)\s*(m|metros)?\s*$", str(texto or ""), re.I)
    return float(m.group(1).replace(",", ".")) if m else None


def _edificio(e: dict[str, Any]) -> dict[str, Any] | None:
    g = e.get("geometry") or []
    anillo = [[round(float(p["lon"]), 6), round(float(p["lat"]), 6)] for p in g if "lon" in p]
    if len(anillo) < 4 or anillo[0] != anillo[-1]:
        return None
    t = e.get("tags") or {}
    altura = _metros(t.get("height"))
    pisos = _metros(t.get("building:levels"))
    origen = "altura" if altura else "pisos" if pisos else ""
    if not altura and pisos:
        altura = pisos * ALTURA_PISO_M
    if altura is not None and not 1 <= altura <= 400:  # una etiqueta mal escrita no levanta una torre de 3 km
        altura, pisos, origen = None, None, ""
    uso = t.get("building") if t.get("building") not in (None, "yes") else (t.get("amenity") or t.get("shop") or "")
    return {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [anillo]},
            "properties": {"id": f"osm:way/{e.get('id')}", "nombre": t.get("name") or "",
                           "pisos": int(pisos) if pisos else (round(altura / ALTURA_PISO_M) if altura else None),
                           "altura_m": round(altura, 1) if altura else None, "origen_altura": origen, "uso": uso or ""}}


def edificios(lat: float, lon: float, radio_m: int = 300) -> dict[str, Any]:
    """Los edificios de OpenStreetMap a menos de `radio_m` del punto. Lanza `SinServicio` si Overpass no responde."""
    radio_m = max(50, min(RADIO_MAXIMO, int(radio_m)))
    ruta: Path = CACHE / f"{lat:.4f}_{lon:.4f}_{radio_m}.json"
    elementos = guardados = None
    if ruta.is_file():
        try:
            guardados = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            guardados = None
        if guardados is not None and time.time() - ruta.stat().st_mtime < VIGENCIA_S:
            elementos = guardados
    if elementos is None:
        try:
            elementos = _pedir(round(lat, 4), round(lon, 4), radio_m)
        except SinServicio:
            if guardados is None:
                raise
            elementos = guardados  # sin servicio, vale la copia vencida: los edificios cambian poco
            log.warning("Overpass no respondió: se usa la copia guardada de %s", ruta.name)
    if elementos is not guardados:
        try:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            temporal = ruta.with_suffix(".tmp")
            temporal.write_text(json.dumps(elementos, ensure_ascii=False), encoding="utf-8")
            temporal.replace(ruta)
        except OSError:
            log.warning("No se pudo guardar la caché de edificios en %s", ruta)
    feats = [f for f in (_edificio(e) for e in elementos) if f]
    con_altura = sum(1 for f in feats if f["properties"]["altura_m"])
    plano = geo.Plano(lat, lon)
    mayor = max((f for f in feats if f["properties"]["altura_m"]), key=lambda f: f["properties"]["altura_m"], default=None)
    return {"punto": {"lat": lat, "lon": lon}, "radio_m": radio_m, "total": len(feats), "con_altura": con_altura,
            "mas_alto": ({"nombre": mayor["properties"]["nombre"], "pisos": mayor["properties"]["pisos"],
                          "altura_m": mayor["properties"]["altura_m"],
                          "distancia_m": round((lambda c: (c[0] ** 2 + c[1] ** 2) ** 0.5)(
                              geo.centro([plano.a_metros(x, y) for x, y in mayor["geometry"]["coordinates"][0]])))}
                         if mayor else None),
            "altura_piso_m": ALTURA_PISO_M, "tramos": [{"hasta": h, "texto": t} for h, t in TRAMOS],
            "geojson": {"type": "FeatureCollection", "features": feats}, **OSM,
            "certeza": "aproximado",
            "nota": (f"{cuadra._miles(con_altura)} de {cuadra._miles(len(feats))} edificios traen pisos o altura "
                     "anotados en OpenStreetMap.")}
