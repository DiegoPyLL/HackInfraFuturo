"""Capa Calle (#38): lentes, clasificación, proyecto más cercano, privacidad y reportes_vecinos (sin llaves ni red)."""

import json

import pytest

from hif import calle

PROYECTOS = [
    {"id": "c1", "nombre": "Edificio", "lente": "ciudad", "lat": -33.4535, "lon": -70.6905},
    {"id": "i1", "nombre": "Puerto", "lente": "industria", "lat": -23.0960, "lon": -70.4420},
    {"id": "m1", "nombre": "Salmonera", "lente": "mar", "lat": -41.7900, "lon": -73.1000},
]


def cercanos(lat, lon, radio_m=None, lente=None):
    ps = [p for p in PROYECTOS if lente is None or p["lente"] == lente]
    ps = sorted(ps, key=lambda p: calle.distancia_m(lat, lon, p["lat"], p["lon"]))
    return [p for p in ps if radio_m is None or calle.distancia_m(lat, lon, p["lat"], p["lon"]) <= radio_m]


def por_id(id_proyecto):
    return next((p for p in PROYECTOS if p["id"] == id_proyecto), None)


FALSOS = {"cercanos": cercanos, "por_id": por_id}  # proyectos de prueba en vez del motor


@pytest.fixture(autouse=True)
def datos_temporales(tmp_path, monkeypatch):
    monkeypatch.setattr(calle, "REPORTES", tmp_path / "reportes.jsonl")
    monkeypatch.setattr(calle, "_geo_cache", {})
    return tmp_path


@pytest.mark.parametrize("texto, lente, tema, gravedad", [
    ("La obra lleva tres semanas sin trabajadores, la faena está paralizada", "ciudad", "faena", "media"),
    ("Cerraron la vereda y no se puede pasar", "ciudad", "vereda_cerrada", "media"),
    ("Hay ruido de martillos a las 7 de la mañana", "ciudad", "ruido", "baja"),
    ("Llevamos dos días sin agua en el pasaje", "ciudad", "falta_agua", "media"),
    ("Cae polvo negro de carbón en los techos", "industria", "polvo", "baja"),
    ("Un olor a azufre que no se aguanta", "industria", "olor", "baja"),
    ("Pasan camiones toda la noche por la calle", "industria", "camiones", "baja"),
    ("Aparecieron miles de peces muertos en la playa", "mar", "mortandad", "alta"),
    ("La playa está llena de plumavit y boyas de las salmoneras", "mar", "basura_cultivo", "baja"),
    ("Huele a podrido cerca del muelle", "mar", "olor", "baja"),
    ("Hay marea roja y declararon veda de mariscos", "mar", "marea_roja", "media"),
    ("Hola, quería saludar", "ciudad", "otro", "baja"),
])
def test_clasificar_por_lente(texto, lente, tema, gravedad):
    c = calle.clasificar(texto, lente)
    assert (c["lente"], c["tema"], c["gravedad"]) == (lente, tema, gravedad)
    if tema != "otro":
        assert c["motivo"]


def test_temas_graves_ganan_si_quedan_cerca():
    # caso real de la prueba en el navegador: 2 claves de olor contra 1 de mortandad
    c = calle.clasificar("Aparecieron muchos salmones muertos en la playa y huele a podrido", "mar")
    assert (c["tema"], c["gravedad"], c["otros_temas"]) == ("mortandad", "alta", ["olor"])
    assert "muchos" in c["motivo"]
    # si el otro tema le saca 2 o más claves, gana ese
    assert calle.clasificar("huele a podrido, hediondo, pestilente, y un pez muerto", "mar")["tema"] == "olor"
    # «muchos» solo sube la gravedad en una mortandad
    assert calle.clasificar("pasan muchos camiones", "industria")["gravedad"] == "baja"


def test_temas_por_lente():
    assert set(calle.TEMAS) == {"ciudad", "industria", "mar"}
    assert set(calle.TEMAS["ciudad"]) == {"ruido", "faena", "vereda_cerrada", "falta_agua"}
    assert set(calle.TEMAS["industria"]) == {"polvo", "olor", "camiones"}
    assert set(calle.TEMAS["mar"]) == {"mortandad", "basura_cultivo", "olor", "marea_roja"}


def test_detectar_lente():
    assert calle.detectar_lente("salmones muertos y basura de las jaulas") == "mar"
    assert calle.detectar_lente("los camiones levantan polvo") == "industria"
    assert calle.detectar_lente("nada que ver") == "ciudad"


def test_prefijo_de_palabra():
    # las claves calzan al inicio de palabra: «mes » no calza con «mesa»; «herid» sí con «herido»
    assert calle.clasificar("Dejaron una mesa en la esquina", "ciudad")["gravedad"] == "baja"
    assert calle.clasificar("Un vecino salió herido", "ciudad")["gravedad"] == "alta"


MEJILLONES = (-23.091, -70.411)
CALBUCO = (-41.780, -73.158)


def test_proyectos_cercanos_usa_el_motor_del_33():
    # industria y mar salen de las precargas de data/lentes/ vía hif.zona.herramientas.buscar_proyectos
    ind = calle.proyectos_cercanos(*MEJILLONES, 5000)
    assert ind and all(p["lente"] == "industria" for p in ind)
    assert all(p["id"].split(":")[0] in {"seia", "sma", "subpesca"} for p in ind)
    d = [p["distancia_m"] for p in ind]
    assert d == sorted(d) and d[-1] <= 5000  # del más cercano al más lejano, dentro del radio
    mar = calle.proyectos_cercanos(*CALBUCO, 3000, lente="mar")
    assert mar and all(p["lente"] == "mar" for p in mar)
    assert calle.proyectos_cercanos(*CALBUCO, 3000, lente="industria") == []
    assert calle.proyectos_cercanos(-30.0, -71.0) == []  # lejos de toda precarga


def test_proyectos_cercanos_solo_ubicacion_precisa():
    from hif.zona import herramientas, lentes
    pc = lentes.precargas()["mejillones"]
    motor = herramientas.buscar_proyectos("industria", *pc["centroide"], 0, comuna=pc["comuna"], permisos=[],
                                          max_lista=10**6)["proyectos"]
    aproximados = {p["id"] for p in motor if p.get("certeza") != "✔"}
    assert aproximados  # en Mejillones hay proyectos ubicados solo en el centro de la comuna…
    assert not aproximados & {p["id"] for p in calle.proyectos_cercanos(*pc["centroide"], None)}  # …y no se usan


def test_proyecto_por_id_y_reporte_real_en_ciudad():
    cerca = calle.proyectos_cercanos(-33.4536, -70.6904, 1000)
    if not cerca:
        pytest.skip("este checkout no trae data/lentes/estacion-central/")
    assert calle.proyecto_por_id(cerca[0]["id"])["nombre"] == cerca[0]["nombre"]
    r = calle.procesar_reporte(texto="ruido de noche", lat=-33.4536, lon=-70.6904, guardar=False)
    assert r["lente"] == "ciudad" and r["proyecto"]["id"] == cerca[0]["id"]


def test_capa_reportes_con_el_formato_del_motor(datos_temporales):
    calle.procesar_reporte(texto="cientos de peces muertos", lat=-41.79, lon=-73.10, **FALSOS)
    capa = calle.capa_reportes(calle.reportes_vecinos())
    assert {"id", "titulo", "tipo", "fuente", "url", "responsable", "fecha", "certeza", "visible", "nota", "total",
            "geojson"} <= capa.keys()
    assert capa["certeza"] in {"oficial", "aproximado", "sin_dato"} and capa["total"] == 1
    f = capa["geojson"]["features"][0]
    assert f["geometry"] == {"type": "Point", "coordinates": [-73.1, -41.79]}
    props = f["properties"]
    assert props["tipo"] == "reporte_vecino" and props["estado"] is None  # estado: solo los de proyectos
    assert props["verificacion"] == "Reporte ciudadano, no verificado" and props["detalle"].startswith(props["verificacion"])
    assert props["fuente"] and props["fecha"] and props["nombre"] == "Mortandad"


def test_reporte_gps_toma_lente_del_proyecto(datos_temporales):
    r = calle.procesar_reporte(texto="Hay salmones muertos flotando cerca del centro", lat=-41.7905, lon=-73.1003,
                               **FALSOS)
    assert r["lente"] == "mar" and r["tema"] == "mortandad" and r["proyecto"]["id"] == "m1"
    assert r["verificado"] is False
    assert calle.reportes_vecinos(id_proyecto="m1")["total"] == 1


def test_lente_explicita_filtra_proyectos():
    r = calle.procesar_reporte(texto="mucho polvo", lat=-33.4536, lon=-70.6904, lente="industria",
                               **FALSOS, guardar=False)
    assert r["lente"] == "industria" and r["proyecto"] is None  # el proyecto cercano es de ciudad


def test_sin_proyecto_cerca_detecta_lente_por_texto():
    r = calle.procesar_reporte(texto="pasan camiones con tolva", lat=-30.0, lon=-71.0, **FALSOS, guardar=False)
    assert r["proyecto"] is None and r["lente"] == "industria" and r["tema"] == "camiones"


def test_privacidad(datos_temporales):
    audios = []
    r = calle.procesar_reporte(
        audio=b"RIFF-audio", nombre_archivo="x.wav", direccion="Pasaje Los Aromos 1234, Estación Central",
        **FALSOS, geocodificador=lambda d: {"lat": -33.453712, "lon": -70.690488},
        transcribir=lambda a, n: audios.append(a) or
        "Soy Rosa, RUT 12.345.678-9, mi fono es +56 9 8765 4321 y mi correo rosa@mail.cl. La faena está detenida")
    assert audios == [b"RIFF-audio"]  # se transcribió…
    guardado = (datos_temporales / "reportes.jsonl").read_text(encoding="utf-8")
    assert list(datos_temporales.iterdir()) == [datos_temporales / "reportes.jsonl"]  # …y no se guardó
    for dato in ("12.345.678-9", "8765", "rosa@mail.cl", "Aromos", "1234", "-33.453712", "audio", "\"direccion\":"):
        assert dato not in guardado
    assert "[RUT]" in r["texto"] and "[TELÉFONO]" in r["texto"] and "[CORREO]" in r["texto"]
    assert (r["lat"], r["lon"]) == (-33.454, -70.69)
    assert r["proyecto"]["distancia_m"] % 100 == 0
    assert r["tema"] == "faena"  # se clasifica con el texto original
    assert json.loads(guardado)["ubicacion"] == "direccion"


def test_ubicacion_por_proyecto_elegido():
    r = calle.procesar_reporte(texto="polvo", id_proyecto="i1", **FALSOS, guardar=False)
    assert r["ubicacion"] == "proyecto" and r["lente"] == "industria" and r["proyecto"]["distancia_m"] == 0


def test_reporte_invalido():
    for kwargs in (
        {"texto": "algo"},                                                 # sin ubicación
        {"lat": -33.4, "lon": -70.6},                                      # sin audio ni texto
        {"texto": "x", "direccion": "zzz", "geocodificador": lambda d: None},
        {"texto": "x", "lat": 200, "lon": 0},
        {"texto": "x", "lat": -33.4, "lon": -70.6, "lente": "espacio"},
        {"texto": "x", "id_proyecto": "no-existe"},
    ):
        with pytest.raises(calle.ReporteInvalido):
            calle.procesar_reporte(**FALSOS, guardar=False, **kwargs)


def test_reportes_vecinos_filtros():
    calle.procesar_reporte(texto="ruido", lat=-33.4535, lon=-70.6905, **FALSOS)
    calle.procesar_reporte(texto="peces muertos", lat=-41.79, lon=-73.10, **FALSOS)
    assert calle.reportes_vecinos()["total"] == 2
    assert calle.reportes_vecinos(lente="mar")["por_tema"] == {"Mortandad": 1}
    cerca = calle.reportes_vecinos(lat=-33.4535, lon=-70.6905, radio_m=500)
    assert cerca["total"] == 1 and "no están verificados" in cerca["aviso"]


def test_geocodificar_cache_solo_en_memoria(monkeypatch, datos_temporales):
    from hif.services import nominatim
    from hif.services.google_maps import Lugar

    llamadas = []
    monkeypatch.setattr(nominatim, "geocodificar", lambda d, limite=5: llamadas.append(d) or [
        Lugar(lat=-33.45, lon=-70.66, direccion="Alameda 100", place_id="osm:x", precision="house",
              comuna="Santiago", region="RM")])
    assert calle.geocodificar("Alameda 100, Santiago") == {"lat": -33.45, "lon": -70.66}
    assert calle.geocodificar("alameda 100 santiago")["lon"] == -70.66  # misma clave normalizada
    assert len(llamadas) == 1
    assert not list(datos_temporales.iterdir())  # nada en disco
