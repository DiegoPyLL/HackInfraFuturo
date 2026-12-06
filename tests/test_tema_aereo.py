"""Aeródromos, helipuertos, rutas aéreas y zonas sin drones de la DGAC en la búsqueda (hif/zona/aereo.py,
hif/lentes/aip.py, hif/lentes/pistas.py, hif/zona/temas/aereo.py). Sin red: tablas sintéticas y, si están
precargados, los archivos de data/nacional/."""
import json
import math

import pytest

from hif.fuentes import Registro
from hif.lentes import aip
from hif.lentes import pistas as osm_pistas
from hif.verify import verificar
from hif.zona import aereo, cercanos, clasificar, recolectar
from hif.zona import temas
from hif.zona.temas import aereo as tema
from hif.zona.tipos import Ficha, Lugar

LAT, LON = -33.45, -70.70
FUENTES = {
    "aerodromos": {"fuente": "DGAC · AIP Chile, aeródromos y helipuertos", "url": "https://aipchile.dgac.gob.cl/",
                   "responsable": "Dirección General de Aeronáutica Civil (DGAC)", "fecha": "2026-12-06", "nota": ""},
    "aerovias": {"fuente": "DGAC · AIP Chile, rutas aéreas (aerovías)", "url": "https://aipchile.dgac.gob.cl/",
                 "responsable": "Dirección General de Aeronáutica Civil (DGAC)", "fecha": "2026-12-06", "nota": ""},
    "pistas": {"fuente": "OpenStreetMap · pistas de aeródromos (aeroway=runway)",
               "url": "https://www.openstreetmap.org/copyright", "responsable": "Colaboradores de OpenStreetMap",
               "fecha": "2026-12-05", "nota": ""},
}


def _fila(oaci, nombre, tipo, uso, dlat, dlon=0.0, iata="", horas="HJ"):
    return {"oaci": oaci, "iata": iata, "nombre": nombre, "tipo": tipo, "uso": uso, "elevacion_m": "500",
            "horas": horas, "aip": f"https://aipchile.dgac.gob.cl/{oaci}.pdf", "actualizado": "2026-11-30",
            "lat": str(LAT + dlat), "lon": str(LON + dlon)}


AERODROMOS = (
    _fila("SHXX", "Hospital de Prueba", "helipuerto", "público con fines asistenciales", 0.002, horas="H24"),
    _fila("SHYY", "Edificio de Prueba", "helipuerto", "privado", 0.02),
    _fila("SCUN", "Aeródromo Uno", "aerodromo", "público", 0.05, iata="UNO"),
    _fila("SCLE", "Aeródromo Lejano", "aerodromo", "privado", 0.3),
)


def _punto(aerovia, orden, lat, lon):
    return {"aerovia": aerovia, "orden": str(orden), "punto": f"P{orden}", "lat": str(lat), "lon": str(lon),
            "espacio": "superior" if aerovia.startswith("U") else "inferior"}


AEROVIAS = (
    _punto("X1", 1, -34.0, -70.65), _punto("X1", 2, -33.0, -70.65),  # de norte a sur, a 0,05° al este del lugar
    _punto("UX2", 1, -34.0, -72.0), _punto("UX2", 2, -33.0, -72.0),  # a más de 100 km
    _punto("Z9", 1, -33.45, -70.69),  # un solo punto: no es línea
)
PISTAS = (  # la de «Aeródromo Uno»: 1 km de sur a norte, centrada en su punto de referencia
    {"oaci": "SCUN", "pista": "18/36", "lat1": str(LAT + 0.0455), "lon1": str(LON), "lat2": str(LAT + 0.0545),
     "lon2": str(LON), "largo_m": "1001", "superficie": "asphalt", "osm": "1"},
)


@pytest.fixture
def tablas(monkeypatch):
    datos = {"aerodromos": AERODROMOS, "aerovias": AEROVIAS, "pistas": PISTAS}
    monkeypatch.setattr(cercanos, "tabla", lambda nombre: datos.get(nombre, ()))
    monkeypatch.setattr(cercanos, "fuente", lambda nombre: FUENTES[nombre])
    return datos


def _dist(fila) -> str:
    return recolectar._distancia_txt(recolectar.distancia_m(LAT, LON, float(fila["lat"]), float(fila["lon"])))


# ---------- precarga (hif/lentes/aip.py) ----------

def test_la_precarga_no_guarda_contactos_y_normaliza_el_uso():
    registros = [
        {"DesignadorOaci": "SHZZ", "DesignadorIata": "", "Aerodromo": "Clínica de Prueba", "Latitud": -33.4,
         "Longitud": -70.6, "Elevacion": "600 m / 1969", "AerodromoTipoId": 7, "Publico": True, "HorasOperacion": "H24",
         "Cerrado": False, "AipLink": "https://aipchile.dgac.gob.cl/x.pdf", "UpdatedAt": "2026-11-30 10:00:00",
         "Observaciones": "Adm : Juan Pérez\r\nUso  : PUB con fines asistenciales\r\nTEL  : 221234567\r\n"},
        {"DesignadorOaci": "SCFE", "Aerodromo": "Fundo Ejemplo (PVT)", "Latitud": -34.0, "Longitud": -71.0,
         "AerodromoTipoId": 1, "Publico": False, "Observaciones": "Adm : Pedro Soto\r\nTEL : 99887766"},
        {"DesignadorOaci": "SCBA", "Aerodromo": "Base (MIL)", "Latitud": -35.0, "Longitud": -71.5,
         "AerodromoTipoId": 3, "Publico": False, "Observaciones": "Uso : Mil"},
        {"DesignadorOaci": "SHCE", "Aerodromo": "Cerrado", "Latitud": -33.0, "Longitud": -70.0, "AerodromoTipoId": 7,
         "Cerrado": True},
        {"DesignadorOaci": "SHPL", "Aerodromo": "Heliplataforma", "Latitud": None, "Longitud": None,
         "AerodromoTipoId": 7},
    ]
    filas = aip.filas_aerodromos(registros)
    texto = json.dumps(filas, ensure_ascii=False)
    for privado in ("Juan", "Pérez", "221234567", "Pedro", "99887766", "Adm"):
        assert privado not in texto
    assert [(f["oaci"], f["nombre"], f["tipo"], f["uso"]) for f in filas] == [
        ("SCBA", "Base", "aerodromo", "militar"),
        ("SCFE", "Fundo Ejemplo", "aerodromo", "privado"),
        ("SHZZ", "Clínica de Prueba", "helipuerto", "público con fines asistenciales"),
    ]
    assert set(filas[0]) == {"oaci", "iata", "nombre", "tipo", "uso", "elevacion_m", "horas", "aip", "actualizado",
                             "lat", "lon"}
    assert (filas[2]["elevacion_m"], filas[2]["horas"], filas[2]["actualizado"]) == ("600", "H24", "2026-11-30")


@pytest.mark.parametrize("linea,publico,uso", [
    ("PVT CLR uso vía TEL", False, "privado"),
    ("Asistencial", True, "público con fines asistenciales"),
    ("PVT, con fines asistenciales.", True, "privado con fines asistenciales"),
    ("Publico", False, "público"),
])
def test_uso_sale_de_la_linea_uso(linea, publico, uso):
    assert aip.uso({"Aerodromo": "X", "Publico": publico, "Observaciones": f"Adm : X\r\nUso : {linea}\r\n"}) == uso


def test_la_precarga_de_aerovias_marca_el_espacio_superior():
    filas = aip.filas_aerovias([
        {"airway": "UL531", "points": [{"point": "B", "latitude": -33.5, "longitude": -70.5, "number": 2},
                                       {"point": "A", "latitude": -33.4, "longitude": -70.6, "number": 1}]},
        {"airway": "V551", "points": [{"point": "C", "latitude": None, "longitude": -70.1, "number": 1}]},
    ])
    assert [(f["aerovia"], f["orden"], f["punto"], f["espacio"]) for f in filas] == [
        ("UL531", 1, "A", "superior"), ("UL531", 2, "B", "superior")]


# ---------- geometría ----------

def test_distancia_a_una_aerovia_y_recorte_alrededor_del_lugar():
    linea = aereo.densificar([(-34.0, -70.65), (-33.0, -70.65)])
    assert all(recolectar.distancia_m(*a, *b) <= aereo.PASO_M + 1 for a, b in zip(linea, linea[1:]))
    esperado = math.radians(0.05) * math.cos(math.radians(LAT)) * aereo.R_TIERRA
    assert aereo.distancia_linea_m(LAT, LON, linea) == pytest.approx(esperado, rel=0.01)

    caja = aereo.caja(LAT, LON, 10000)
    [parte] = aereo.recortar(linea, caja)
    s, o, n, e = caja
    assert all(s - 1e-9 <= la <= n + 1e-9 and o - 1e-9 <= lo <= e + 1e-9 for la, lo in parte)
    assert parte[0][0] == pytest.approx(s) and parte[-1][0] == pytest.approx(n)  # cortada en el borde de la caja
    assert aereo.recortar(aereo.densificar([(-34.0, -72.0), (-33.0, -72.0)]), caja) == []


# ---------- recolector: frases citables ----------

def test_las_frases_dicen_distancias_exactas(tablas):
    datos = {d.clave: d for d in aereo.datos(Lugar("prueba", LAT, LON, comuna="Prueba"))}
    assert list(datos) == ["aerodromos.cercano", "aerodromos.helipuertos", "aerovias.cercanas"]
    heli = datos["aerodromos.helipuertos"].valor
    assert heli.startswith("A menos de 3 km del lugar hay 2 helipuertos registrados en el AIP de la DGAC: ")
    assert (f"«Hospital de Prueba» (OACI SHXX, uso público con fines asistenciales, a {_dist(AERODROMOS[0])})"
            in heli)
    assert f"«Edificio de Prueba» (OACI SHYY, uso privado, a {_dist(AERODROMOS[1])})" in heli
    aero = datos["aerodromos.cercano"].valor
    assert aero == (f"A menos de 15 km del lugar hay 1 aeródromo registrado en el AIP de la DGAC. El más cercano es "
                    f"«Aeródromo Uno» (OACI SCUN, IATA UNO, uso público), a {_dist(AERODROMOS[2])}.")
    vias = datos["aerovias.cercanas"].valor
    assert vias.startswith("A menos de 10 km del lugar pasa 1 ruta aérea (aerovía) publicada en el AIP de la DGAC: "
                           "X1 (a ")
    assert "UX2" not in vias and "Z9" not in vias and "superior" not in vias
    for d in datos.values():
        assert d.capa == "entorno" and d.certeza == "oficial" and d.fuente and d.fecha == "2026-12-06" and d.url
    assert "certificado de altura" in datos["aerodromos.cercano"].advertencia
    assert "LGUC, art. 60" in datos["aerodromos.cercano"].advertencia
    assert "no se revisaron" in datos["aerovias.cercanas"].advertencia


def test_lejos_de_todo_lo_dice_y_nombra_el_mas_cercano(tablas):
    lugar = Lugar("lejos", LAT + 1.0, LON - 0.5, comuna="Lejos", alcance="comuna")
    datos = {d.clave: d.valor for d in aereo.datos(lugar)}
    assert datos["aerodromos.cercano"].startswith(
        "No hay aeródromos registrados en el AIP de la DGAC a menos de 15 km del centro de Lejos. El más cercano es ")
    assert datos["aerodromos.helipuertos"].startswith("No hay helipuertos registrados")
    assert datos["aerovias.cercanas"] == ("Ninguna ruta aérea (aerovía) publicada en el AIP de la DGAC pasa a menos "
                                          "de 10 km del centro de Lejos.")


def test_sin_archivos_no_suma_nada(monkeypatch):
    monkeypatch.setattr(cercanos, "tabla", lambda nombre: ())
    z = temas.Zona(slug="", comuna="Prueba", lente="ciudad", lat=LAT, lon=LON)
    assert aereo.datos(Lugar("x", LAT, LON)) == [] and tema.capas(z) == [] and tema.celdas(z) == []


def test_la_cita_a_la_ficha_se_verifica_con_la_distancia_exacta(tablas):
    lugar = Lugar("prueba", LAT, LON, comuna="Prueba")
    registro = Registro()
    for f in Ficha(lugar, aereo.datos(lugar)).fuentes():
        registro.agregar(f)
    texto = f"«Aeródromo Uno» (OACI SCUN, IATA UNO, uso público), a {_dist(AERODROMOS[2])}"
    bien = {"fuente_id": "ficha:aerodromos", "articulo": "", "texto_citado": texto}
    mal = {**bien, "texto_citado": texto.replace(_dist(AERODROMOS[2]), "9,9 km")}
    ok, falla = verificar([bien, mal], registro)
    assert ok.ok and ok.articulo_real == "Aeródromos y aeropuertos" and registro.get("ficha:aerodromos").oficial
    assert not falla.ok


def test_el_recolector_esta_en_la_busqueda():
    r = next(r for r in recolectar.RECOLECTORES if r.id == "aereo")
    assert r.nombre == "Aeródromos, helipuertos y rutas aéreas (DGAC)"


@pytest.mark.parametrize("pregunta", ["¿Pasan helicópteros por mi casa?", "¿Hay un aeródromo cerca?",
                                      "¿Me afecta el ruido de los aviones del aeropuerto?",
                                      "¿Puedo volar un dron en mi barrio?"])
def test_las_preguntas_de_aviacion_son_de_impacto_en_el_entorno(pregunta):
    assert clasificar.por_reglas(pregunta).tipo == "impacto_entorno"


# ---------- tema: capas del globo y celda del tablero ----------

def test_capas_del_globo(tablas):
    capas = {c["id"]: c for c in tema.capas(temas.Zona(slug="", comuna="Prueba", lente="ciudad", lat=LAT, lon=LON))}
    assert list(capas) == ["aerodromos", "drones", "aerovias"]
    for c in capas.values():
        zona = c["id"] == "drones"  # la zona sin drones sale de una pista de OpenStreetMap: aproximada
        assert not c["visible"] and c["certeza"] == ("aproximado" if zona else "oficial") and c["color"]
        assert c["fecha"] == ("2026-12-05" if zona else "2026-12-06")
        for f in c["geojson"]["features"]:
            p = f["properties"]
            assert p["fuente"] and p["fecha"] and p["url"] and p["color"] and p["detalle"]
            assert p["certeza"] == ("≈" if zona else "✔")
    puntos = {f["properties"]["nombre"]: f["properties"] for f in capas["aerodromos"]["geojson"]["features"]}
    # el lejano no entra: hay otro aeródromo más cerca
    assert set(puntos) == {"Hospital de Prueba", "Edificio de Prueba", "Aeródromo Uno"}
    assert puntos["Hospital de Prueba"]["color"] == aereo.CATEGORIAS["helipuerto_asistencial"][1]
    assert "opera las 24 horas" in puntos["Hospital de Prueba"]["detalle"]
    assert puntos["Aeródromo Uno"]["url"] == "https://aipchile.dgac.gob.cl/SCUN.pdf"
    [zona] = capas["drones"]["geojson"]["features"]  # solo los aeródromos: los helipuertos no tienen pista
    assert zona["geometry"]["type"] == "Polygon" and len(zona["geometry"]["coordinates"][0]) == 5
    assert zona["properties"]["url"] == aereo.DAN151 and "18/36" in zona["properties"]["detalle"]
    [via] = capas["aerovias"]["geojson"]["features"]
    assert via["geometry"]["type"] == "LineString" and via["properties"]["tipo"] == "aerovia"
    s, o, n, e = aereo.caja(LAT, LON, aereo.RADIO_MAPA_M)
    assert all(s - 1e-4 <= la <= n + 1e-4 and o - 1e-4 <= lo <= e + 1e-4 for lo, la in via["geometry"]["coordinates"])


def test_el_mas_cercano_entra_al_mapa_aunque_este_fuera_del_radio(monkeypatch):
    monkeypatch.setattr(cercanos, "tabla", lambda nombre: (AERODROMOS[3],) if nombre == "aerodromos" else ())
    monkeypatch.setattr(cercanos, "fuente", lambda nombre: FUENTES[nombre])
    capas = {c["id"]: c for c in aereo.capas(LAT, LON)}
    assert [f["properties"]["nombre"] for f in capas["aerodromos"]["geojson"]["features"]] == ["Aeródromo Lejano"]
    [zona] = capas["drones"]["geojson"]["features"]  # sin pista: un círculo de 2 km
    assert zona["geometry"]["type"] == "Polygon" and len(zona["geometry"]["coordinates"][0]) == 49
    assert zona["properties"]["detalle"].startswith("Sin pista en OpenStreetMap")


def test_celda_de_ruido_y_luz_con_las_frases_de_la_ficha(tablas):
    [celda] = tema.celdas(temas.Zona(slug="", comuna="Prueba", lente="ciudad", lat=LAT, lon=LON))
    datos = {d.clave: d.valor for d in aereo.datos(Lugar("Prueba", LAT, LON, comuna="Prueba"))}
    assert celda["dimension"] == "ruido_luz" and celda["indicador"] == tema.INDICADOR
    assert celda["valor"] == f"{datos['aerodromos.helipuertos']} {datos['aerodromos.cercano']}"
    assert celda["fuente"] == FUENTES["aerodromos"]["fuente"] and celda["fecha"] == "2026-12-06"
    assert "no miden ruido" in celda["nota"]
    assert tema.celdas(temas.Zona(slug="", comuna="Prueba", lente="ciudad")) == []  # sin punto, no hay distancia


# ---------- zonas sin drones (DAN 151, 151.103 g 5) ----------

def _tramo(i, ref, a, b):
    return {"type": "way", "id": i, "tags": {"aeroway": "runway", **({"ref": ref} if ref else {})},
            "geometry": [{"lat": a[0], "lon": a[1]}, {"lat": b[0], "lon": b[1]}]}


def test_las_pistas_de_osm_se_juntan_por_designacion_y_van_al_aerodromo_mas_cercano():
    aerodromos = [{"oaci": "SCUN", "tipo": "aerodromo", "lat": str(LAT), "lon": str(LON)},
                  {"oaci": "SHXX", "tipo": "helipuerto", "lat": str(LAT + 0.001), "lon": str(LON)}]
    elementos = [_tramo(1, "18/36", (LAT - 0.005, LON), (LAT, LON)), _tramo(2, "18/36", (LAT, LON), (LAT + 0.004, LON)),
                 _tramo(3, "", (LAT, LON + 0.001), (LAT, LON + 0.006)),
                 _tramo(4, "09/27", (LAT + 1, LON), (LAT + 1, LON + 0.01))]  # a 111 km: no es de ningún aeródromo
    filas = osm_pistas.filas_pistas(elementos, aerodromos)
    assert [(f["oaci"], f["pista"], f["osm"]) for f in filas] == [("SCUN", "18/36", "1;2"), ("SCUN", "", "3")]
    assert {filas[0]["lat1"], filas[0]["lat2"]} == {round(LAT - 0.005, 6), round(LAT + 0.004, 6)}  # de punta a punta
    assert filas[0]["largo_m"] == pytest.approx(1001, abs=2)


def test_rectangulo_de_la_zona_sin_drones():
    a, b = (LAT, LON), (LAT + 0.009, LON)  # pista de 1 km, de sur a norte
    anillo = aereo.rectangulo_pista(a, b)
    assert len(anillo) == 5 and anillo[0] == anillo[-1]
    for esquina in anillo[:4]:  # 2 km por la prolongación del eje y 1 km al lado
        cerca = min(recolectar.distancia_m(*esquina, *a), recolectar.distancia_m(*esquina, *b))
        assert cerca == pytest.approx(math.hypot(2000, 1000), rel=0.01)
    assert recolectar.distancia_m(*anillo[0], *anillo[1]) == pytest.approx(2000, rel=0.01)
    assert recolectar.distancia_m(*anillo[1], *anillo[2]) == pytest.approx(recolectar.distancia_m(*a, *b) + 4000,
                                                                          rel=0.01)


@pytest.mark.parametrize("dlat,dlon,dentro", [
    (0.0045, 0.009, True),  # a 835 m del eje, frente al centro de la pista
    (0.0045, 0.013, False),  # a 1,2 km del eje
    (0.009 + 0.0162, 0.0, True),  # sobre la prolongación del eje, a 1,8 km del umbral norte
    (0.009 + 0.0198, 0.0, False),  # a 2,2 km del umbral
])
def test_dentro_o_fuera_de_la_zona_sin_drones(dlat, dlon, dentro):
    a, b = (LAT, LON), (LAT + 0.009, LON)
    assert (aereo.en_zona_de_pista((LAT + dlat, LON + dlon), a, b) is not None) == dentro


def test_la_ficha_avisa_cuando_el_lugar_esta_en_una_zona_sin_drones(tablas):
    junto = Lugar("junto a la pista", LAT + 0.05, LON + 0.005, comuna="Prueba")  # a 464 m del eje de la pista
    [zona] = [d for d in aereo.datos(junto) if d.clave == "drones.zona"]
    assert zona.valor == ("El lugar está dentro de la zona sin drones del aeródromo «Aeródromo Uno» (OACI SCUN, IATA "
                          "UNO): a 464 m de su pista 18/36, donde la DGAC prohíbe volar drones (DAN 151).")
    assert zona.certeza == "aproximado" and zona.url == aereo.DAN151 and "151.103 g 5" in zona.advertencia
    assert zona.fecha == FUENTES["pistas"]["fecha"]
    # a 3 km de la zona, o para una comuna entera, la ficha no dice nada de drones
    assert not [d for d in aereo.datos(Lugar("x", LAT, LON)) if d.clave == "drones.zona"]
    assert not [d for d in aereo.datos(Lugar("x", LAT + 0.05, LON + 0.005, alcance="comuna"))
                if d.clave == "drones.zona"]


def test_sin_pista_la_zona_es_un_circulo_de_2_km(monkeypatch):
    monkeypatch.setattr(cercanos, "tabla", lambda nombre: (AERODROMOS[3],) if nombre == "aerodromos" else ())
    monkeypatch.setattr(cercanos, "fuente", lambda nombre: FUENTES[nombre])
    [zona] = [d for d in aereo.datos(Lugar("x", LAT + 0.31, LON)) if d.clave == "drones.zona"]
    assert zona.valor.startswith("El lugar está a 1,1 km del aeródromo «Aeródromo Lejano» (OACI SCLE): probablemente")
    assert not [d for d in aereo.datos(Lugar("x", LAT + 0.32, LON)) if d.clave == "drones.zona"]  # a 2,2 km


# ---------- con los archivos precargados (data/nacional/) ----------

hay_aip = pytest.mark.skipif(not (cercanos.tabla("aerodromos") and cercanos.tabla("aerovias")),
                             reason="faltan data/nacional/aerodromos.csv y aerovias.csv "
                                    "(scripts/precargar_nacional.py aerodromos aerovias)")


@hay_aip
def test_estacion_central_tiene_un_helipuerto_a_menos_de_1_km_y_aerovias_cerca():
    lugar = Lugar("Estación Central", -33.45865, -70.6980, comuna="Estación Central")
    datos = {d.clave: d for d in aereo.datos(lugar)}
    cercano = min(d for d, f in cercanos.cerca("aerodromos", lugar.lat, lugar.lon) if f["tipo"] == "helipuerto")
    assert cercano < 1000 and datos["aerodromos.helipuertos"].valor.startswith("A menos de 3 km del lugar hay ")
    assert "A307" in datos["aerovias.cercanas"].valor


@hay_aip
def test_colina_tiene_el_aerodromo_de_chicureo_y_las_capas_traen_su_fuente():
    datos = {d.clave: d for d in aereo.datos(Lugar("Colina", -33.2784, -70.6970, comuna="Colina"))}
    assert "OACI SCHC" in datos["aerodromos.cercano"].valor
    for c in aereo.capas(-33.2784, -70.6970):
        assert c["total"] and all(f["properties"]["fuente"] and f["properties"]["fecha"] and f["properties"]["url"]
                                  for f in c["geojson"]["features"])


@hay_aip
def test_arturo_merino_benitez_tiene_sus_dos_pistas_y_su_zona_sin_drones():
    if not cercanos.tabla("pistas"):
        pytest.skip("falta data/nacional/pistas.csv (scripts/precargar_nacional.py pistas)")
    largos = sorted(recolectar.distancia_m(*a, *b) for a, b, _ in aereo.pistas()["SCEL"])
    assert len(largos) == 2 and all(3500 < x < 4000 for x in largos)
    z = aereo.zona_drones(-33.3800, -70.8050)  # Pudahuel, junto a la pista 17R/35L
    assert z and z["fila"]["oaci"] == "SCEL" and z["por_pista"]
