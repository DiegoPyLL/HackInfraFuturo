"""Aeródromos, helipuertos y rutas aéreas del AIP Chile (DGAC), para la precarga nacional.

Fuente: el mapa interactivo del AIP Chile de la Dirección General de Aeronáutica Civil (https://aipchile.dgac.gob.cl/),
que publica dos listas en JSON, sin llave:

- `api/aerodrome`: cada aeródromo y helipuerto, con su designador OACI (y el IATA si tiene), uso, elevación,
  horario, el enlace a su página del AIP y la fecha en que la DGAC lo actualizó.
- `api/localAirways`: las rutas ATS (aerovías), cada una como una lista ordenada de puntos con coordenadas.

No es un portal de datos abiertos: si la API cambia, la precarga falla y queda la última copia en data/nacional/.
Las observaciones de cada aeródromo traen el administrador (a veces una persona) y teléfonos: no se guardan; de ese
campo solo se lee la línea «Uso». Las rutas de llegada y salida (SID y STAR) y los corredores visuales de helicópteros
están solo en las cartas del AIP (PDF): no vienen aquí.

    python scripts/precargar_nacional.py aerodromos aerovias
"""
from __future__ import annotations

import re
from typing import Any

from hif.lentes.sma import normalizar

PAGINA = "https://aipchile.dgac.gob.cl/"
AERODROMOS = "https://aipchile.dgac.gob.cl/api/aerodrome"
AEROVIAS = "https://aipchile.dgac.gob.cl/api/localAirways"
RESPONSABLE = "Dirección General de Aeronáutica Civil (DGAC)"
HELIPUERTO = 7  # AerodromoTipoId de los helipuertos; los demás tipos son aeródromos

_SUFIJO = re.compile(r"\s*\((PUB|PVT|MIL)\)\s*$")
_USO = re.compile(r"Uso\s*:\s*([^\r\n]+)", re.I)
_ELEVACION = re.compile(r"\s*(-?\d+(?:[.,]\d+)?)\s*m\b")
USOS = {"PUB": "público", "PVT": "privado", "MIL": "militar"}


def nombre(texto: Any) -> str:
    """«Marcel Marchant B.(PUB)» ▶ «Marcel Marchant B.»: el uso va en su propia columna."""
    return " ".join(_SUFIJO.sub("", str(texto or "")).split())


def uso(registro: dict[str, Any]) -> str:
    """público, privado, militar o «público (o privado) con fines asistenciales», el de los helipuertos de hospitales.

    Manda la línea «Uso» de las observaciones (lo demás de ese campo no se lee); si no está, el sufijo del nombre
    («(PUB)») y, al final, la marca de uso público de la DGAC."""
    m = _USO.search(str(registro.get("Observaciones") or ""))
    t = normalizar(m.group(1)) if m else ""
    privado = t.startswith(("pvt", "priv"))
    publico = not privado if t.startswith(("pub", "pvt", "priv")) else bool(registro.get("Publico"))
    if "asistencial" in t or "hospitalari" in t:
        return f"{'público' if publico else 'privado'} con fines asistenciales"
    if t.startswith("mil"):
        return "militar"
    if privado:
        return "privado"
    if t.startswith("pub"):
        return "público"
    if sufijo := _SUFIJO.search(str(registro.get("Aerodromo") or "")):
        return USOS[sufijo.group(1)]
    return "público" if registro.get("Publico") else "privado"


def _elevacion(texto: Any) -> str:
    """«207 m / 680» ▶ «207» (metros; el segundo número son pies)."""
    m = _ELEVACION.match(str(texto or ""))
    return m.group(1).replace(",", ".") if m else ""


def filas_aerodromos(registros: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Una fila por aeródromo o helipuerto vigente con coordenadas. Sin observaciones: ni administrador ni teléfonos."""
    filas = []
    for r in registros:
        lat, lon = r.get("Latitud"), r.get("Longitud")
        if r.get("Cerrado") or lat is None or lon is None:
            continue
        filas.append({
            "oaci": str(r.get("DesignadorOaci") or "").strip(),
            "iata": str(r.get("DesignadorIata") or "").strip(),
            "nombre": nombre(r.get("Aerodromo")),
            "tipo": "helipuerto" if r.get("AerodromoTipoId") == HELIPUERTO else "aerodromo",
            "uso": uso(r),
            "elevacion_m": _elevacion(r.get("Elevacion")),
            "horas": " ".join(str(r.get("HorasOperacion") or "").split()),
            "aip": str(r.get("AipLink") or "").strip(),
            "actualizado": str(r.get("UpdatedAt") or "")[:10],
            "lat": round(float(lat), 6),
            "lon": round(float(lon), 6),
        })
    return sorted(filas, key=lambda f: (f["tipo"], normalizar(f["nombre"]), f["oaci"]))


def filas_aerovias(registros: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Una fila por punto de cada ruta ATS, en orden. El prefijo U marca las rutas del espacio aéreo superior (OACI)."""
    filas = []
    for a in registros:
        designador = str(a.get("airway") or "").strip()
        if not designador:
            continue
        for p in a.get("points") or []:
            if p.get("latitude") is None or p.get("longitude") is None:
                continue
            filas.append({"aerovia": designador, "orden": int(p.get("number") or 0),
                          "punto": str(p.get("point") or "").strip(),
                          "lat": round(float(p["latitude"]), 6), "lon": round(float(p["longitude"]), 6),
                          "espacio": "superior" if designador.upper().startswith("U") else "inferior"})
    return sorted(filas, key=lambda f: (f["aerovia"], f["orden"]))
