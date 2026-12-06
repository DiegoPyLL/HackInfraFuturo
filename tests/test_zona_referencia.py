"""Lugares relativos («Quilicura cerca del aeropuerto»), sin red: respuestas reales de Nominatim guardadas el
6-dic-2026 (tests/fixtures/zona/nominatim_*quilicura*.json)."""

import json
from pathlib import Path

import pytest

from hif.zona import clasificar, recolectar
from hif.zona import referencia as ref
from hif.zona.tipos import Lugar

FIX = Path(__file__).parent / "fixtures" / "zona"
AEROPUERTO = (-33.3892733, -70.7900043)  # Arturo Merino Benítez, en Pudahuel


def fx(nombre: str):
    return json.loads((FIX / nombre).read_text(encoding="utf-8"))


def osm_quilicura(ruta, params):
    if ruta == "/reverse":
        return fx("nominatim_reverse_quilicura.json")
    return {("Quilicura", False): fx("nominatim_quilicura.json"),
            ("aeropuerto", True): fx("nominatim_aeropuerto_caja_quilicura.json"),
            ("aeropuerto, Quilicura", False): fx("nominatim_aeropuerto_quilicura.json")}.get(
        (params["q"], bool(params.get("bounded"))), [])


@pytest.fixture
def quilicura(monkeypatch):
    monkeypatch.setattr(recolectar, "_osm", osm_quilicura)


# ---------- separar el texto ----------

@pytest.mark.parametrize("texto, esperado", [
    ("Quilicura cerca del aeropuerto", ("Quilicura", "cerca del", "aeropuerto")),
    ("Quilicura, en la parte cerca del aeropuerto", ("Quilicura", "cerca del", "aeropuerto")),
    ("cerca del aeropuerto en Quilicura", ("Quilicura", "cerca del", "aeropuerto")),
    ("cerca del aeropuerto, Quilicura", ("Quilicura", "cerca del", "aeropuerto")),
    ("Buin frente a la plaza", ("Buin", "frente a la", "plaza")),
    ("Maipú a dos cuadras del Templo Votivo", ("Maipú", "a dos cuadras del", "Templo Votivo")),
    ("Puente Alto junto al hospital Sótero del Río", ("Puente Alto", "junto al", "hospital Sótero del Río")),
    ("cerca del Estadio Nacional", ("", "cerca del", "Estadio Nacional")),
    ("Quilicura cerca de mi casa", ("Quilicura", "", "")),  # no es un lugar del mapa
    ("Alto Jahuel, Buin", ("Alto Jahuel, Buin", "", "")),
    ("Avenida Libertador Bernardo O'Higgins 3500, Estación Central",
     ("Avenida Libertador Bernardo O'Higgins 3500, Estación Central", "", "")),
])
def test_separar(texto, esperado):
    assert ref.separar(texto) == esperado


@pytest.mark.parametrize("pregunta, lugar, esperado", [
    ("Vivo en Quilicura cerca del aeropuerto, ¿hay mucho ruido de aviones?", "Quilicura",
     "Quilicura, cerca del aeropuerto"),
    ("¿Hay ruido cerca del aeropuerto?", "Quilicura", "Quilicura, cerca del aeropuerto"),  # lugar elegido en pantalla
    ("¿Qué van a construir cerca de mi casa en Quilicura?", "Quilicura", "Quilicura"),
    ("Vivo cerca de Buin, ¿hay riesgo de inundación?", "Buin", "Buin"),  # la referencia es la base misma
    ("Arriendo en Maipú cerca del Templo Votivo", "Maipú, Templo Votivo", "Maipú, Templo Votivo"),  # ya la trae
    ("Quilicura cerca del aeropuerto", "Quilicura, cerca del aeropuerto", "Quilicura, cerca del aeropuerto"),
    ("cerca del aeropuerto", "", ""),
])
def test_con_referencia(pregunta, lugar, esperado):
    assert ref.con_referencia(lugar, pregunta) == esperado


def test_las_reglas_no_pierden_la_referencia():
    c = clasificar.por_reglas("Vivo en Quilicura cerca del aeropuerto, ¿hay mucho ruido de aviones?")
    assert c.lugar == "Quilicura, cerca del aeropuerto"
    assert clasificar.por_reglas("¿Qué van a construir en Buin frente a la plaza?").lugar == "Buin, frente a la plaza"


# ---------- geometría ----------

CUADRADO = [[[(-33.40, -70.80), (-33.40, -70.70), (-33.30, -70.70), (-33.30, -70.80), (-33.40, -70.80)]]]
CENTRO = (-33.35, -70.75)


def test_dentro_y_borde():
    assert ref.dentro(CENTRO, CUADRADO) and not ref.dentro((-33.35, -70.85), CUADRADO)
    borde = ref.borde_mas_cercano((-33.35, -70.85), CUADRADO)
    assert borde == pytest.approx((-33.35, -70.80), abs=1e-6)


def test_punto_de_busqueda():
    adentro = (-33.32, -70.72)
    assert ref.punto_de_busqueda(CENTRO, adentro, CUADRADO) == (adentro, "referencia")
    punto, como = ref.punto_de_busqueda(CENTRO, (-33.35, -70.85), CUADRADO)  # fuera, al poniente
    assert como == "borde" and ref.dentro(punto, CUADRADO)
    assert ref.distancia_m(punto, (-33.35, -70.80)) == pytest.approx(ref.ADENTRO_M, abs=5)  # justo adentro del borde
    # Sin polígono: cerca, la referencia; lejos, el punto medio.
    assert ref.punto_de_busqueda(CENTRO, (-33.36, -70.75), []) == ((-33.36, -70.75), "referencia")
    punto, como = ref.punto_de_busqueda(CENTRO, (-33.35, -70.65), [])
    assert como == "medio" and punto == pytest.approx((-33.35, -70.70))


def test_radio_alcanza_la_referencia_con_tope():
    assert ref.radio(CENTRO, CENTRO) == ref.RADIO_CERCA_M
    assert ref.radio(CENTRO, (-33.37, -70.75)) == 2300  # 2,2 km, redondeado hacia arriba
    assert ref.radio(CENTRO, (-33.10, -70.75)) == ref.RADIO_MAX_M
    assert Lugar("x", 0, 0, alcance="sector", radio=2300).radio_m == 2300
    assert Lugar("x", 0, 0, alcance="sector").radio_m == 1500


def test_elegir_por_importancia_sin_calles():
    base = fx("nominatim_quilicura.json")[0]
    candidatos = fx("nominatim_aeropuerto_quilicura.json") + fx("nominatim_aeropuerto_caja_quilicura.json")
    assert candidatos[0]["name"] == "Parque Industrial Aeropuerto"  # Nominatim pone primero un barrio
    assert ref.elegir(candidatos, "aeropuerto", base)["name"] == "Aeropuerto Internacional Comodoro Arturo Merino Benítez"
    calles = [c for c in candidatos if c["category"] == "highway"]
    assert ref.elegir(calles, "aeropuerto", base) is None  # «Avenida Aeropuerto» no es el aeropuerto
    assert ref.elegir(calles, "Avenida Aeropuerto", base)["category"] == "highway"
    paradero = {"name": "Templo Votivo", "category": "highway", "type": "bus_stop", "lat": "-33.36", "lon": "-70.73"}
    assert ref.elegir([paradero], "Templo Votivo", base) == paradero
    lejos = {**paradero, "type": "station", "lat": "-41.47", "lon": "-72.94"}  # Puerto Montt
    assert ref.elegir([lejos], "Templo Votivo", base) is None


# ---------- geocodificar ----------

def test_quilicura_cerca_del_aeropuerto(quilicura):
    lugar = recolectar.geocodificar("Quilicura cerca del aeropuerto")
    poligono = ref.poligonos(fx("nominatim_quilicura.json")[0]["geojson"])
    centro_comuna = (-33.3600426, -70.7118564)
    punto = (lugar.lat, lugar.lon)
    assert not ref.dentro(AEROPUERTO, poligono)  # el aeropuerto está en Pudahuel…
    assert ref.dentro(punto, poligono)  # …y se busca en Quilicura, en el lado que lo mira
    assert ref.distancia_m(punto, AEROPUERTO) < ref.distancia_m(centro_comuna, AEROPUERTO) - 4000
    assert ref.distancia_m(punto, AEROPUERTO) <= lugar.radio_m <= ref.RADIO_MAX_M  # el radio lo alcanza
    assert (lugar.comuna, lugar.region, lugar.alcance) == ("Quilicura", "CL-RM", "sector")
    assert lugar.nombre == "Quilicura, cerca del Aeropuerto Internacional Comodoro Arturo Merino Benítez"
    assert lugar.referencia == "Aeropuerto Internacional Comodoro Arturo Merino Benítez"
    assert "queda fuera de Quilicura" in lugar.nota and lugar.texto == "Quilicura cerca del aeropuerto"


def test_referencia_que_no_aparece_busca_en_la_base(quilicura):
    lugar = recolectar.geocodificar("Quilicura cerca del observatorio")
    assert (lugar.lat, lugar.lon) == (-33.3600426, -70.7118564) and lugar.radio == 0
    assert "No encontramos «observatorio» en Quilicura" in lugar.nota


def test_sin_comuna_una_referencia_comun_no_se_adivina(monkeypatch):
    monkeypatch.setattr(recolectar, "_osm", lambda *_: pytest.fail("no debía buscar"))
    with pytest.raises(recolectar.SinLugar, match="Dinos la comuna"):
        recolectar.geocodificar("cerca del aeropuerto")
