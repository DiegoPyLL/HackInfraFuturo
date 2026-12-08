"""«¿Va a haber sol en mi casa a las 12?» (hif/zona/asoleo.py). Sin red: Open-Meteo simulado."""
from datetime import datetime

import pytest

from hif.zona import asoleo, obstaculos, sol
from hif.zona.tipos import Lugar

# lunes 7 de diciembre de 2026, 23:40 en Chile: la hora en que llegó la pregunta original
AHORA = datetime(2026, 12, 7, 23, 40, tzinfo=sol.ZONA_CHILE)
CASA = Lugar("Manuel Barrios 4479, Las Condes", -33.4289, -70.5739, "Las Condes")


def _pronostico(nubes_mediodia: float = 5, minutos_de_sol: float | None = None):
    """Tres días por hora; el 8 de diciembre a las 12:00 tiene las nubes y los minutos de sol que se pidan."""
    horas = [f"2026-12-{d:02d}T{h:02d}:00" for d in (7, 8, 9) for h in range(24)]
    nubes = [nubes_mediodia if t == "2026-12-08T12:00" else 40 for t in horas]
    minutos = 60 * (1 - nubes_mediodia / 100) if minutos_de_sol is None else minutos_de_sol
    return {"hourly": {"time": horas, "cloud_cover": nubes, "is_day": [1] * 72, "uv_index": [11.2] * 72,
                       "sunshine_duration": [minutos * 60 if t == "2026-12-08T12:00" else 1800.0 for t in horas],
                       "temperature_2m": [27.4] * 72, "precipitation_probability": [0] * 72},
            "daily": {"time": ["2026-12-07", "2026-12-08", "2026-12-09"],
                      "sunrise": [f"2026-12-{d:02d}T06:26" for d in (7, 8, 9)],
                      "sunset": [f"2026-12-{d:02d}T20:46" for d in (7, 8, 9)],
                      "sunshine_duration": [45000.0, 46800.0, 30000.0]}}


@pytest.fixture
def sin_red(monkeypatch):
    estado = {"nubes": 5.0, "minutos": None, "llamadas": 0}

    def falso(lat, lon):
        estado["llamadas"] += 1
        return _pronostico(estado["nubes"], estado["minutos"])
    monkeypatch.setattr(asoleo, "pronostico", falso)
    # sin vecinos y con relieve plano: aquí se prueba el cielo (los obstáculos, en test_zona_obstaculos.py)
    obstaculos._horizontes.clear()
    monkeypatch.setattr(obstaculos, "vecinos", lambda lat, lon: ([], 0))
    monkeypatch.setattr(obstaculos, "_alturas_terreno", lambda puntos: [650.0] * len(puntos))
    return estado


@pytest.mark.parametrize("pregunta, horas", [
    ("¿Va a haber sol en mi casa a las 12 am?", (0, 12)),      # «12 am»: la medianoche y, por si acaso, el mediodía
    ("¿Va a haber sol en mi casa a las 12?", (12,)),
    ("¿Habrá sol mañana a las 3 de la tarde?", (15,)),
    ("¿Va a estar soleado a las 3?", (15,)),                    # hablando del sol, «las 3» es de la tarde
    ("¿Hay sol a las 7 pm?", (19,)),
    ("¿Va a estar despejado a las 8 de la mañana?", (8,)),
    ("¿Va a haber sol al mediodía en Manuel Barrios 4479?", (12,)),
    ("¿Va a haber sol mañana?", ()),                            # sin hora: se responde por el día
])
def test_detecta_la_hora(pregunta, horas):
    assert asoleo.detectar(pregunta, AHORA).horas == horas


@pytest.mark.parametrize("pregunta", [
    "¿Qué van a construir cerca de mi casa?",
    "¿Cuántos pisos pueden construir en Manuel Barrios 4479?",   # el número de la calle no es una hora
    "¿Cuánto sol le quita a mi casa el edificio nuevo?",          # eso es la sombra de «Tu cuadra»
    "¿Puedo instalar paneles solares?",
])
def test_no_se_mete_en_otras_preguntas(pregunta):
    assert asoleo.detectar(pregunta, AHORA) is None


def test_el_dia():
    assert asoleo.detectar("¿Habrá sol mañana a las 12?", AHORA).dia == 1
    assert asoleo.detectar("¿Habrá sol a las 8 de la mañana?", AHORA).dia is None   # «de la mañana» no es «mañana»
    assert asoleo.detectar("¿Habrá sol el sábado a las 12?", AHORA).dia == 5         # el 7 es lunes


def test_12_am_responde_la_medianoche_y_el_mediodia(sin_red):
    pedido = asoleo.detectar("¿Va a haber sol en mi casa a las 12 am?", AHORA)
    datos = asoleo.datos(CASA, pedido, AHORA)
    r = asoleo.respuesta(datos, pedido)
    assert r["disponible"]
    assert r["respuesta"].startswith("No: a las 00:00 de mañana martes 8 de diciembre es de noche en Manuel Barrios 4479")
    assert "Si quisiste decir el mediodía: Sí: se espera sol a las 12:00 de mañana martes 8 de diciembre" in r["respuesta"]
    assert "57 de los 60 minutos de esa hora con sol directo y 5 % de nubes" in r["respuesta"]
    assert len(r["advertencias"]) == 1                    # solo la de «12 am»
    assert "medianoche" in r["advertencias"][0]
    assert sin_red["llamadas"] == 1                       # una sola consulta al pronóstico
    # cada punto cita su dato, con la fuente, y se dice lo que no se sabe (la sombra de los vecinos)
    assert all(p["citas"][0]["texto_citado"] == p["texto"] and p["citas"][0]["url"] for p in r["puntos"])
    assert "árbol" in r["no_sabemos"][0]
    # con sol en el cielo se revisa además si algo lo tapa en ese punto, y el día entero
    assert any(d.clave == "sol.obstaculos_12" for d in datos) and any(d.clave == "sol.directo_dia" for d in datos)


def test_la_altura_del_sol_es_la_de_verdad(sin_red):
    pedido = asoleo.detectar("¿Va a haber sol a las 12?", AHORA)
    hora = next(d for d in asoleo.datos(CASA, pedido, AHORA) if d.clave == "sol.hora_12")
    # 8 de diciembre a las 12:00 en Las Condes: el sol va subiendo por el este, a unos 68° (pasa por el norte a las 13:35)
    assert 60 < hora.extra["sol"]["elevacion"] < 75
    assert hora.extra["sol"]["sol"] == "si" and hora.certeza == "aproximado" and hora.fuente
    assert "árboles" in hora.advertencia


@pytest.mark.parametrize("nubes, minutos, empieza", [
    (5, 58, "Sí: se espera sol"), (45, 30, "Sol entre nubes"), (75, 10, "Poco sol"), (95, 0, "Probablemente no"),
    (98, 55, "Sí: se espera sol"),   # nubes altas y delgadas: el cielo está «cubierto», pero el sol pasa
])
def test_segun_los_minutos_de_sol(sin_red, nubes, minutos, empieza):
    sin_red["nubes"], sin_red["minutos"] = nubes, minutos
    pedido = asoleo.detectar("¿Va a haber sol a las 12?", AHORA)
    frase = asoleo.respuesta(asoleo.datos(CASA, pedido, AHORA), pedido)["respuesta"]
    assert frase.startswith(empieza)
    assert ("nubes que lo dejan pasar (98 % del cielo)" in frase) == (nubes == 98)


def test_la_franja_del_dia_no_deja_dudas():
    pedido = asoleo.detectar("¿Va a haber sol mañana a las 4 de la tarde?", AHORA)
    assert pedido.horas == (16,) and pedido.dia == 1 and not pedido.supuesto
    assert asoleo.detectar("¿Hay sol a las 12 de la noche?", AHORA).horas == (0,)


def test_sin_hora_responde_por_el_dia(sin_red):
    pedido = asoleo.detectar("¿Va a haber sol mañana en mi casa?", AHORA)
    datos = asoleo.datos(CASA, pedido, AHORA)
    dia = next(d for d in datos if d.clave == "sol.dia")
    assert "sale a las 06:26 y se pone a las 20:46" in dia.valor and "13,0 horas de sol" in dia.valor


def test_sin_coordenadas_no_inventa(sin_red):
    assert asoleo.datos(Lugar("un lugar sin ubicar"), asoleo.Pedido((12,)), AHORA) == []
    assert asoleo.respuesta([], asoleo.Pedido((12,))) is None
