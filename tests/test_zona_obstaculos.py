"""Qué le tapa el sol a un punto: edificios vecinos y relieve (hif/zona/obstaculos.py). Sin red."""
import math
from datetime import date, datetime

import pytest

from hif.zona import asoleo, edificios, geo, obstaculos, sol
from hif.zona.tipos import Lugar

LAT, LON = -33.4289, -70.5739                       # Manuel Barrios 4479, Las Condes
MANANA = datetime(2026, 12, 8, 9, 30, tzinfo=sol.ZONA_CHILE)
AHORA = datetime(2026, 12, 7, 23, 40, tzinfo=sol.ZONA_CHILE)


def _planta(azimut: float, distancia: float, lado: float = 20) -> list[tuple[float, float]]:
    """Un cuadrado de `lado` metros, con su centro a esa distancia y en ese rumbo desde el punto."""
    cx, cy = distancia * math.sin(math.radians(azimut)), distancia * math.cos(math.radians(azimut))
    m = lado / 2
    return [(cx - m, cy - m), (cx + m, cy - m), (cx + m, cy + m), (cx - m, cy + m), (cx - m, cy - m)]


def _vecino(azimut, distancia, altura, nombre="", estimada=""):
    return {"planta": _planta(azimut, distancia), "altura_m": altura, "pisos": round(altura / 2.7), "nombre": nombre,
            "distancia_m": distancia, "azimut": azimut, "estimada": estimada}


@pytest.fixture
def plano(monkeypatch):
    """Relieve plano y sin memoria de consultas anteriores."""
    obstaculos._horizontes.clear()
    monkeypatch.setattr(obstaculos, "_alturas_terreno", lambda puntos: [650.0] * len(puntos))


def test_una_torre_hacia_el_sol_tapa_y_una_casa_no(plano):
    elevacion, azimut = sol.posicion(LAT, LON, MANANA)   # a las 9:30 de diciembre el sol va al este, a media altura
    assert 30 < elevacion < 50 and 70 < azimut < 110
    torre, casa, atras = _vecino(azimut, 50, 60, "Torre Oriente"), _vecino(azimut, 50, 6), _vecino(azimut + 180, 50, 60)
    assert obstaculos.edificio_que_tapa([torre], elevacion, azimut) is torre
    assert obstaculos.edificio_que_tapa([casa, atras], elevacion, azimut) is None   # baja, o al lado contrario del sol
    r = obstaculos.revisar(LAT, LON, MANANA, ([casa, atras, torre], 3))
    assert r["tapa"] == "edificio" and r["edificio"]["nombre"] == "Torre Oriente" and r["sin_altura"] == 3
    assert obstaculos.frase(r) == ("Pero a esa hora no llega directo a ese punto: lo tapa «Torre Oriente» de 60 m, 22 pisos, "
                                   "a 50 m hacia el este.")


def test_sin_nada_que_tape_se_dice_cuantos_se_revisaron(plano):
    r = obstaculos.revisar(LAT, LON, MANANA, ([_vecino(200, 80, 9)], 4))
    assert r["tapa"] == "" and r["horizonte"]["angulo"] == 0
    assert obstaculos.frase(r) == ("Ni el relieve ni los 1 edificios vecinos con altura conocida (a menos de 400 m) le tapan el "
                                   "sol a esa hora; 4 más no tienen altura conocida y no se contaron.")


def test_un_cerro_tapa_el_sol_bajo(monkeypatch):
    obstaculos._horizontes.clear()
    # el terreno sube 900 m a 2,5 km y más lejos: unos 20° sobre el horizonte
    def cerro(puntos):
        p = geo.Plano(LAT, LON)
        return [650.0 + (900.0 if math.hypot(*p.a_metros(lo, la)) >= 2400 else 0.0) for la, lo in puntos]
    monkeypatch.setattr(obstaculos, "_alturas_terreno", cerro)
    temprano = datetime(2026, 12, 8, 7, 30, tzinfo=sol.ZONA_CHILE)       # el sol recién a ~11°
    r = obstaculos.revisar(LAT, LON, temprano, ([], 0))
    assert r["tapa"] == "relieve" and 18 < r["horizonte"]["angulo"] < 22
    assert "el terreno se levanta" in obstaculos.frase(r)
    assert obstaculos.revisar(LAT, LON, MANANA, ([], 0))["tapa"] == ""     # a las 9:30 ya pasó por encima


def test_vecinos_saca_la_casa_propia_y_cuenta_los_sin_altura(monkeypatch):
    p = geo.Plano(LAT, LON)

    def feature(id_, planta, altura):
        return {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[list(p.a_grados(x, y)) for x, y in planta]]},
                "properties": {"id": id_, "nombre": "", "pisos": None, "altura_m": altura, "origen_altura": "altura" if altura else ""}}
    monkeypatch.setattr(edificios, "edificios", lambda lat, lon, radio: {"geojson": {"features": [
        feature("propia", _planta(0, 0), 6.0), feature("torre", _planta(90, 60), 40.0), feature("sin", _planta(180, 60), None)]}})
    lista, sin_altura = obstaculos.vecinos(LAT, LON)
    assert [round(e["altura_m"]) for e in lista] == [40] and sin_altura == 1
    assert 55 < lista[0]["distancia_m"] < 65 and 85 < lista[0]["azimut"] < 95


def test_sin_openstreetmap_no_se_cae(monkeypatch, plano):
    def caido(*a):
        raise edificios.SinServicio("Overpass no respondió")
    monkeypatch.setattr(edificios, "edificios", caido)
    assert obstaculos.vecinos(LAT, LON) == ([], -1)
    assert "No pudimos revisar los edificios" in obstaculos.frase(obstaculos.revisar(LAT, LON, MANANA))


def test_el_dia_entero(plano):
    libre = obstaculos.del_dia(LAT, LON, date(2026, 12, 8), "06:25", "20:43", ([], 0))
    assert 13 < libre["horas_directo"] < 14.5 and libre["horas_edificios"] == 0 and libre["desde"] < "07:30"
    _, azimut = sol.posicion(LAT, LON, MANANA)
    con_torre = obstaculos.del_dia(LAT, LON, date(2026, 12, 8), "06:25", "20:43", ([_vecino(azimut, 50, 60)], 0))
    assert con_torre["horas_edificios"] >= 1 and con_torre["horas_directo"] == libre["horas_directo"] - con_torre["horas_edificios"]


def test_la_respuesta_cambia_si_un_vecino_tapa_el_sol(monkeypatch, plano):
    horas = [f"2026-12-{d:02d}T{h:02d}:00" for d in (7, 8, 9) for h in range(24)]
    monkeypatch.setattr(asoleo, "pronostico", lambda lat, lon: {
        "hourly": {"time": horas, "cloud_cover": [5] * 72, "sunshine_duration": [3600.0] * 72, "is_day": [1] * 72,
                   "uv_index": [9.0] * 72, "temperature_2m": [24.0] * 72, "precipitation_probability": [0] * 72},
        "daily": {"time": ["2026-12-07", "2026-12-08", "2026-12-09"], "sunrise": [f"2026-12-{d:02d}T06:25" for d in (7, 8, 9)],
                  "sunset": [f"2026-12-{d:02d}T20:43" for d in (7, 8, 9)], "sunshine_duration": [46800.0] * 3}})
    _, azimut = sol.posicion(LAT, LON, datetime(2026, 12, 8, 9, 0, tzinfo=sol.ZONA_CHILE))
    monkeypatch.setattr(obstaculos, "vecinos", lambda lat, lon: ([_vecino(azimut, 50, 60, "Torre Oriente")], 2))
    casa = Lugar("Manuel Barrios 4479, Las Condes", LAT, LON, "Las Condes")
    pedido = asoleo.detectar("¿Va a haber sol en mi casa a las 9 de la mañana?", AHORA)
    datos = asoleo.datos(casa, pedido, AHORA)
    r = asoleo.respuesta(datos, pedido)
    assert r["respuesta"].startswith("En el cielo habrá sol a las 09:00 de mañana martes 8 de diciembre")
    assert "Pero a esa hora no llega directo a ese punto: lo tapa «Torre Oriente» de 60 m" in r["respuesta"]
    assert next(d for d in datos if d.clave == "sol.hora_09").extra["sol"]["sol"] == "tapado"
    dia = next(d for d in datos if d.clave == "sol.directo_dia")
    assert "los edificios vecinos le quitan unas" in dia.valor and dia.certeza == "aproximado"
    assert "árbol" in r["no_sabemos"][0]
