"""Nominatim (OpenStreetMap): buscador de direcciones gratuito, sin cuenta ni llave. Acotado a Chile.

`https://nominatim.openstreetmap.org/search`. Es el buscador del mapa cuando no hay llave de Google
(`GOOGLE_MAPS_API_KEY`). Como no usa llave, no está en `hif.services.REGISTRY` ni en `config.SPECS`.

Política de uso (https://operations.osmfoundation.org/policies/nominatim/): máximo 1 consulta por
segundo, User-Agent que identifique la aplicación, guardar los resultados en caché y atribuir
«© OpenStreetMap». El límite se aplica aquí; la caché, si hace falta, va en quien llama.
"""

from __future__ import annotations

import threading
import time
from typing import Any

import httpx

from hif.http import client, json_or_raise
from hif.services.google_maps import Lugar, en_chile

BASE_URL = "https://nominatim.openstreetmap.org"
SERVICIO = "nominatim"
ATRIBUCION = "© OpenStreetMap"
INTERVALO_S = 1.0  # política de uso: una consulta por segundo como máximo

_candado = threading.Lock()
_ultima = 0.0


def _esperar_turno() -> None:
    """Espacia las consultas a una por segundo, también entre hilos del servidor."""
    global _ultima
    with _candado:
        espera = _ultima + INTERVALO_S - time.monotonic()
        if espera > 0:
            time.sleep(espera)
        _ultima = time.monotonic()


def _http() -> httpx.Client:
    return client(BASE_URL)


def _lugar(r: dict[str, Any]) -> Lugar:
    a = r.get("address", {})
    # En Gran Santiago, OSM deja city = "Santiago" y la comuna en suburb (Estación Central, Ñuñoa…).
    # En el resto del país, la comuna viene en city, town o village.
    if a.get("city") == "Santiago" and a.get("suburb"):
        comuna = a["suburb"]
    else:
        comuna = next((a[k] for k in ("city", "town", "village", "municipality") if a.get(k)), "")
    return Lugar(
        lat=float(r["lat"]),
        lon=float(r["lon"]),
        direccion=r.get("display_name", ""),
        place_id=f"osm:{r.get('osm_type', '')}/{r.get('osm_id', '')}",
        precision=r.get("addresstype", ""),  # house, road, suburb, city…: qué tan exacto es el punto
        comuna=comuna,
        region=a.get("state", ""),
    )


def geocodificar(direccion: str, limite: int = 5) -> list[Lugar]:
    """Dirección escrita por una persona → lugares en Chile, el más probable primero."""
    direccion = direccion.strip()
    if not direccion:
        return []
    _esperar_turno()
    with _http() as h:
        datos = json_or_raise(SERVICIO, h.get("/search", params={
            "q": direccion, "format": "jsonv2", "countrycodes": "cl", "addressdetails": 1,
            "limit": limite, "accept-language": "es",
        }))
    lugares = [_lugar(r) for r in datos if "lat" in r and "lon" in r]
    return [l for l in lugares if en_chile(l.lat, l.lon)][:limite]
