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


@pytest.fixture
def isla(monkeypatch, tmp_path):
    """Una luz nocturna de 4 × 3 píxeles de 0,01°: oscura salvo dos píxeles; el más brillante cae en otra comuna."""
    from hif.lentes import luz
    from hif.zona import lentes
    from hif.zona import lugar as limites
    o, n, paso = -109.45, -27.10, 0.01
    filas = [[(0, 0, 0, 0)] * 4 for _ in range(3)]
    filas[2][1] = (200, 60, 110, 180)  # Hanga Roa: (-27.125, -109.435)
    filas[0][3] = (250, 250, 190, 240)  # más brillante, pero de otra comuna
    (tmp_path / "isla-de-pascua").mkdir()
    (tmp_path / "isla-de-pascua" / "luz.png").write_bytes(luz.escribir_png(filas))
    (tmp_path / "isla-de-pascua" / "luz.json").write_text(json.dumps(
        {"imagen": "luz.png", "paso_grados": paso, "rectangulo": {"oeste": o, "sur": n - 3 * paso, "este": o + 4 * paso,
                                                                  "norte": n}}), encoding="utf-8")
    monkeypatch.setattr(lentes, "DATOS", tmp_path)
    monkeypatch.setattr(recolectar, "_cabeceras", lambda: {})  # sin cabecera: se prueba la luz
    recolectar._luz.cache_clear()
    monkeypatch.setattr(limites, "comuna_en", lambda lat, lon: {"slug": "isla-de-pascua" if lon < -109.42 else "otra"})
    yield
    recolectar._luz.cache_clear()


def _osm_isla(lat="-27.105", lon="-109.445", tipo="island", categoria="place"):
    def osm(ruta, params):
        if ruta == "/reverse":
            return {"name": "Isla de Pascua"}
        return [{"lat": lat, "lon": lon, "name": params["q"], "category": categoria, "addresstype": tipo, "address": {}}]
    return osm


def test_una_comuna_a_oscuras_se_ubica_donde_hay_luz(isla, monkeypatch):
    """Nominatim da el medio de Isla de Pascua (como isla, no como comuna), a oscuras: se va al píxel con luz de la
    comuna, aunque haya uno más brillante en otra."""
    monkeypatch.setattr(recolectar, "_osm", _osm_isla())
    lugar = recolectar.geocodificar("Isla de Pascua")
    assert lugar.alcance == "sector" and (lugar.lat, lugar.lon) == (-27.125, -109.435)


def test_con_luz_o_con_otro_nombre_no_se_mueve(isla, monkeypatch):
    monkeypatch.setattr(recolectar, "_osm", _osm_isla(lat="-27.125", lon="-109.435"))  # ya cae en la luz
    iluminado = recolectar.geocodificar("Isla de Pascua")
    assert (iluminado.lat, iluminado.lon) == (-27.125, -109.435)
    monkeypatch.setattr(recolectar, "_osm", _osm_isla())
    volcan = recolectar.geocodificar("Rano Kau")  # un sector con otro nombre: es ese lugar, no la comuna
    assert (volcan.lat, volcan.lon) == (-27.105, -109.445)
    monkeypatch.setattr(recolectar, "_osm", _osm_isla(tipo="municipality", categoria="boundary"))
    assert recolectar.geocodificar("Ollagüe").lat == -27.105  # sin luz precargada


def test_una_comuna_abre_en_su_cabecera(monkeypatch):
    """Lo primero es la cabecera que marca OpenStreetMap, también si el nombre viene con otro apóstrofo."""
    monkeypatch.setattr(recolectar, "_cabeceras", lambda: {
        "isla-de-pascua": {"comuna": "Isla de Pascua", "cabecera": "Hanga Roa", "lat": -27.148117, "lon": -109.427344},
        "ohiggins": {"comuna": "O’Higgins", "cabecera": "Villa O'Higgins", "lat": -48.46848, "lon": -72.559249}})
    monkeypatch.setattr(recolectar, "_osm", _osm_isla())
    isla = recolectar.geocodificar("Isla de Pascua")
    assert (isla.lat, isla.lon) == (-27.148117, -109.427344)
    monkeypatch.setattr(recolectar, "_osm", _osm_isla(lat="-48.472", lon="-72.824", tipo="city", categoria="boundary"))
    villa = recolectar.geocodificar("O'Higgins")
    assert (villa.lat, villa.lon) == (-48.46848, -72.559249)
    monkeypatch.setattr(recolectar, "_osm", _osm_isla())
    assert recolectar.geocodificar("Rano Kau").lat == -27.105  # un sector con otro nombre no se mueve


def test_las_cabeceras_versionadas():
    cabeceras = recolectar._cabeceras()
    assert len(cabeceras) > 340
    assert cabeceras["isla-de-pascua"]["cabecera"] == "Hanga Roa"
    assert cabeceras["aysen"]["cabecera"] == "Puerto Aysén" and cabeceras["ohiggins"]["cabecera"] == "Villa O'Higgins"


@pytest.fixture
def santiago(monkeypatch):
    """Nominatim como respondió el 8-dic-2026 (resumido): «Santiago» lo lee como todo el Gran Santiago."""
    from hif.zona import lugar as limites
    vistas = []

    def r(nombre, cat, tipo, lat, lon, **direccion):
        return {"name": nombre, "category": cat, "addresstype": tipo, "lat": lat, "lon": lon, "address": direccion}
    respuestas = {
        "Providencia, Santiago": [r("Providencia", "highway", "road", "-33.4828", "-70.7440", road="Providencia")],
        "Providencia": [r("Providencia", "boundary", "city", "-33.4322", "-70.6095")],
        "Avenida Matta 500, Santiago": [
            r("Parroquia Nuestra Señora del Carmen", "amenity", "amenity", "-33.3655", "-70.7295",
              road="Avenida Manuel Antonio Matta"),
            r("Avenida Manuel Antonio Matta", "highway", "road", "-33.4599", "-70.6523", road="Avenida Manuel Antonio Matta")],
    }

    def osm(ruta, params):
        if ruta == "/reverse":
            return {"name": "Quilicura" if float(params["lat"]) > -33.4 else "Maipú"}
        vistas.append((params["q"], params["limit"]))
        return respuestas.get(params["q"], [])
    monkeypatch.setattr(recolectar, "_osm", osm)
    monkeypatch.setattr(recolectar, "_nombres_comunas", lambda: {"providencia": "Providencia", "santiago": "Santiago",
                                                                 "maipu": "Maipú", "quilicura": "Quilicura"})
    monkeypatch.setattr(recolectar, "_cabeceras", lambda: {})
    monkeypatch.setattr(limites, "comuna_en", lambda lat, lon: {"nombre": "Quilicura" if lat > -33.4 else
                                                                 "Maipú" if lon < -70.7 else "Santiago"})
    return vistas


def test_una_comuna_antes_de_la_coma_es_esa_comuna(santiago):
    """«Providencia, Santiago» caía en una calle Providencia de Maipú."""
    for texto in ("Providencia, Santiago", "comuna de Providencia"):
        lugar = recolectar.geocodificar(texto)
        assert (lugar.alcance, lugar.comuna, lugar.lat) == ("comuna", "Providencia", -33.4322) and lugar.texto == texto


def test_la_comuna_despues_de_la_coma_elige_el_resultado(santiago):
    """«Avenida Matta 500, Santiago» caía en una parroquia de una avenida Matta de Quilicura."""
    lugar = recolectar.geocodificar("Avenida Matta 500, Santiago")
    assert (lugar.comuna, lugar.lat, lugar.alcance) == ("Santiago", -33.4599, "punto")
    assert ("Avenida Matta 500, Santiago", recolectar.CANDIDATOS_COMUNA) in santiago
