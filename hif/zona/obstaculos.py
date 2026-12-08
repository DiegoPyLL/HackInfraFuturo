"""Qué le tapa el sol a un punto: los edificios vecinos y el relieve. Python puro más dos consultas sin llave.

    revisar(lat, lon, cuando)   → a esa hora, ¿algún edificio o un cerro tapa el sol en ese punto?
    del_dia(lat, lon, dia)      → cuántas horas de sol directo le quedan ese día, y cuántas le quitan los vecinos

**Edificios.** El mismo método del estudio de sombras de «Tu cuadra» (y de NETEO, neteo.japs.ing), al revés: a cada
edificio vecino se le proyecta su sombra sobre suelo plano (`hif.zona.sol.sombra`: su planta corrida
`altura / tan(elevación)` metros al lado contrario del sol) y se mira si el punto cae dentro. Las plantas y las
alturas son las de OpenStreetMap (`hif.zona.edificios`); donde no hay altura se usa la estimada por satélite
(`hif.zona.alturas`) si está disponible. **Un edificio sin altura conocida no se cuenta**: no se inventa una; se dice
cuántos quedaron fuera.

**Relieve.** Se mira la altura del terreno hacia donde está el sol, hasta 30 km (Copernicus DEM de 90 m, por la API de
elevación de Open-Meteo): si el cerro se levanta más grados que el sol, lo tapa.

Lo que **no** ve: los árboles (no hay un mapa público con su altura), los edificios que OpenStreetMap no tiene
dibujados y el desnivel entre el punto y sus vecinos. Por eso todo sale como aproximado (≈).
"""

from __future__ import annotations

import logging
import math
from datetime import date, datetime, timedelta
from typing import Any

import httpx

from hif.zona import geo, sol

log = logging.getLogger(__name__)

URL_RELIEVE = "https://api.open-meteo.com/v1/elevation"
FUENTE = ("OpenStreetMap (edificios y alturas) · relieve Copernicus DEM (Open-Meteo) · posición del sol con las "
          "fórmulas de la NOAA")
RADIO_EDIFICIOS = 400        # m: una torre de 70 m con el sol a 10° da una sombra de 400 m
ALTURA_OJO = 1.5             # m sobre el suelo: una ventana baja o alguien de pie en el patio
ELEVACION_MINIMA = 3.0       # con el sol más bajo, casi todo está a la sombra de algo: no se afirma nada
PASO_MIN = 30
# hacia el sol, cada vez más lejos: cerca importa el cerro de al lado; lejos, la cordillera
DISTANCIAS_M = (150, 300, 500, 800, 1200, 1800, 2500, 3500, 5000, 7000, 10_000, 14_000, 20_000, 30_000)
PASO_AZIMUT = 10             # el horizonte se calcula de 10° en 10°
_RUMBOS = ("el norte", "el noreste", "el este", "el sureste", "el sur", "el suroeste", "el oeste", "el noroeste")
_horizontes: dict[tuple[float, float, int], tuple[float, float]] = {}


def rumbo(azimut: float) -> str:
    return _RUMBOS[round(azimut / 45) % 8]


# ---------- edificios ----------

def vecinos(lat: float, lon: float) -> tuple[list[dict[str, Any]], int]:
    """(edificios con altura, cuántos quedaron fuera por no tenerla). Cada uno: planta en metros desde el punto (x al
    este, y al norte), altura, pisos, nombre, distancia y si la altura es estimada. El edificio que contiene el punto
    (la propia casa) no cuenta. Sin servicio de OpenStreetMap devuelve ([], -1)."""
    from hif.zona import alturas, edificios
    try:
        datos = edificios.edificios(lat, lon, RADIO_EDIFICIOS)
    except Exception as exc:  # noqa: BLE001  (sin edificios se responde igual, diciendo que no se revisaron)
        log.warning("No se pudieron leer los edificios vecinos: %s", exc)
        return [], -1
    estimadas: dict[str, Any] = {}
    if alturas.disponible():
        try:
            estimadas = alturas.estimar(lat, lon, RADIO_EDIFICIOS).get("estimadas") or {}
        except Exception as exc:  # noqa: BLE001
            log.warning("No se pudieron leer las alturas estimadas: %s", exc)
    plano = geo.Plano(lat, lon)
    salida, sin_altura = [], 0
    for f in (datos.get("geojson") or {}).get("features") or []:
        p = f["properties"]
        planta = [plano.a_metros(x, y) for x, y in f["geometry"]["coordinates"][0]]
        if geo.en_poligono(0.0, 0.0, [planta]):
            continue  # la casa de la persona
        # de dónde sale la altura: anotada en OpenStreetMap (""), calculada por sus pisos o estimada por satélite
        altura, estimada = p.get("altura_m"), ("pisos" if p.get("origen_altura") == "pisos" else "")
        if not altura:
            altura = (estimadas.get(p["id"]) or {}).get("altura_m")
            estimada = "satelite"
        if not altura:
            sin_altura += 1
            continue
        cx, cy = geo.centro(planta)
        salida.append({"planta": planta, "altura_m": float(altura), "pisos": p.get("pisos"), "nombre": p.get("nombre") or "",
                       "distancia_m": math.hypot(cx, cy), "azimut": math.degrees(math.atan2(cx, cy)) % 360,
                       "estimada": estimada})
    return salida, sin_altura


def edificio_que_tapa(lista: list[dict[str, Any]], elevacion: float, azimut: float) -> dict[str, Any] | None:
    """El edificio cuya sombra cubre el punto con el sol ahí; si son varios, el que más sobresale. None si ninguno."""
    tapan = []
    for e in lista:
        alto = e["altura_m"] - ALTURA_OJO
        if alto <= 0 or e["distancia_m"] > alto / math.tan(math.radians(elevacion)) + 80:
            continue  # ni estirada llega
        if geo.en_convexo(0.0, 0.0, sol.sombra(e["planta"], alto, elevacion, azimut)):
            tapan.append(e)
    return max(tapan, key=lambda e: e["altura_m"] / max(e["distancia_m"], 1.0), default=None)


# ---------- relieve ----------

def _alturas_terreno(puntos: list[tuple[float, float]]) -> list[float]:
    """La altura (m) de cada (lat, lon). Los tests reemplazan esta función."""
    salida: list[float] = []
    for i in range(0, len(puntos), 100):  # la API recibe hasta 100 puntos por consulta
        tanda = puntos[i:i + 100]
        r = httpx.get(URL_RELIEVE, timeout=15, params={"latitude": ",".join(f"{la:.5f}" for la, _ in tanda),
                                                       "longitude": ",".join(f"{lo:.5f}" for _, lo in tanda)})
        r.raise_for_status()
        salida += r.json()["elevation"]
    return salida


def horizonte(lat: float, lon: float, azimuts: list[int]) -> dict[int, tuple[float, float]]:
    """Para cada azimut (múltiplo de 10°): (cuántos grados se levanta el terreno sobre el horizonte, a qué distancia)."""
    la, lo = round(lat, 4), round(lon, 4)
    faltan = [a for a in dict.fromkeys(azimuts) if (la, lo, a) not in _horizontes]
    if faltan:
        plano = geo.Plano(lat, lon)
        puntos = [(lat, lon)]
        for a in faltan:
            for d in DISTANCIAS_M:
                x, y = plano.a_grados(d * math.sin(math.radians(a)), d * math.cos(math.radians(a)))
                puntos.append((y, x))
        cotas = _alturas_terreno(puntos)
        base = cotas[0] + ALTURA_OJO
        for i, a in enumerate(faltan):
            mejor = (0.0, 0.0)
            for j, d in enumerate(DISTANCIAS_M):
                caida = d * d / (2 * geo.RADIO_TIERRA_M)  # la Tierra se curva: a 30 km son 70 m
                angulo = math.degrees(math.atan2(cotas[1 + i * len(DISTANCIAS_M) + j] - base - caida, d))
                if angulo > mejor[0]:
                    mejor = (angulo, float(d))
            _horizontes[(la, lo, a)] = mejor
    return {a: _horizontes[(la, lo, a)] for a in azimuts}


def _casilla(azimut: float) -> int:
    return round(azimut / PASO_AZIMUT) * PASO_AZIMUT % 360


# ---------- lo que responde ----------

def revisar(lat: float, lon: float, cuando: datetime, lista: tuple[list[dict[str, Any]], int] | None = None) -> dict[str, Any]:
    """A esa hora: {tapa: "" | "edificio" | "relieve" | "bajo", edificio?, horizonte?, revisados, sin_altura, …}."""
    elevacion, azimut = sol.posicion(lat, lon, cuando)
    con_altura, sin_altura = lista if lista is not None else vecinos(lat, lon)
    r: dict[str, Any] = {"elevacion": round(elevacion, 1), "azimut": round(azimut), "revisados": len(con_altura),
                         "sin_altura": sin_altura, "tapa": ""}
    if elevacion < ELEVACION_MINIMA:
        return {**r, "tapa": "bajo"}
    try:
        angulo, distancia = horizonte(lat, lon, [_casilla(azimut)])[_casilla(azimut)]
        r["horizonte"] = {"angulo": round(angulo, 1), "distancia_m": distancia}
        if elevacion < angulo:
            return {**r, "tapa": "relieve"}
    except Exception as exc:  # noqa: BLE001  (sin relieve se revisan igual los edificios)
        log.warning("No se pudo leer el relieve: %s", exc)
        r["sin_relieve"] = True
    e = edificio_que_tapa(con_altura, elevacion, azimut)
    if e:
        return {**r, "tapa": "edificio", "edificio": {k: e[k] for k in ("nombre", "altura_m", "pisos", "distancia_m", "azimut", "estimada")}}
    return r


def frase(r: dict[str, Any]) -> str:
    """Lo que `revisar` encontró, en una frase."""
    if r["tapa"] == "edificio":
        e = r["edificio"]
        quien = f"«{e['nombre']}»" if e["nombre"] else "un edificio"
        pisos = f", {e['pisos']} {'piso' if e['pisos'] == 1 else 'pisos'}" if e.get("pisos") else ""
        estimada = {"pisos": " (altura calculada por sus pisos)", "satelite": " (altura estimada por satélite)"}.get(e["estimada"] or "", "")
        return (f"Pero a esa hora no llega directo a ese punto: lo tapa {quien} de {e['altura_m']:.0f} m{pisos}{estimada}, a "
                f"{e['distancia_m']:.0f} m hacia {rumbo(e['azimut'])}.")
    if r["tapa"] == "relieve":
        h = r["horizonte"]
        return (f"Pero a esa hora no llega directo a ese punto: hacia {rumbo(r['azimut'])} el terreno se levanta "
                f"{h['angulo']:.0f}° y el sol va más abajo, a {r['elevacion']:.0f}°.")
    if r["tapa"] == "bajo":
        return "El sol va muy bajo a esa hora: casi cualquier cosa le da sombra."
    if r["sin_altura"] < 0:
        return "No pudimos revisar los edificios vecinos (OpenStreetMap no respondió)."
    fuera = f"; {r['sin_altura']} más no tienen altura conocida y no se contaron" if r["sin_altura"] else ""
    if not r["revisados"]:
        return f"El relieve no le tapa el sol a esa hora; no hay edificios vecinos con altura conocida a menos de {RADIO_EDIFICIOS} m{fuera}."
    return (f"Ni el relieve ni los {r['revisados']} edificios vecinos con altura conocida (a menos de {RADIO_EDIFICIOS} m) "
            f"le tapan el sol a esa hora{fuera}.")


def del_dia(lat: float, lon: float, dia: date, sale: str, se_pone: str,
            lista: tuple[list[dict[str, Any]], int] | None = None) -> dict[str, Any] | None:
    """El día entero, cada media hora entre la salida y la puesta: horas de sol directo en el punto, desde y hasta
    cuándo, y cuántas le quitan los edificios y el relieve. None si no se pudo leer el relieve."""
    con_altura, sin_altura = lista if lista is not None else vecinos(lat, lon)
    inicio = datetime.fromisoformat(f"{dia.isoformat()}T{sale}").replace(tzinfo=sol.ZONA_CHILE)
    fin = datetime.fromisoformat(f"{dia.isoformat()}T{se_pone}").replace(tzinfo=sol.ZONA_CHILE)
    momentos = []
    t = inicio + timedelta(minutes=PASO_MIN - inicio.minute % PASO_MIN)
    while t < fin:
        momentos.append((t, *sol.posicion(lat, lon, t)))
        t += timedelta(minutes=PASO_MIN)
    try:
        perfil = horizonte(lat, lon, sorted({_casilla(az) for _, el, az in momentos if el >= ELEVACION_MINIMA}))
    except Exception as exc:  # noqa: BLE001
        log.warning("No se pudo leer el relieve del día: %s", exc)
        return None
    directo, por_edificios, por_relieve = [], 0, 0
    for t, elevacion, azimut in momentos:
        if elevacion < ELEVACION_MINIMA or elevacion < perfil[_casilla(azimut)][0]:
            por_relieve += 1
        elif edificio_que_tapa(con_altura, elevacion, azimut):
            por_edificios += 1
        else:
            directo.append(t)
    horas = PASO_MIN / 60
    return {"horas_directo": len(directo) * horas, "desde": f"{directo[0]:%H:%M}" if directo else "",
            "hasta": f"{directo[-1] + timedelta(minutes=PASO_MIN):%H:%M}" if directo else "",
            "horas_edificios": por_edificios * horas, "horas_relieve": por_relieve * horas,
            "revisados": len(con_altura), "sin_altura": sin_altura}
