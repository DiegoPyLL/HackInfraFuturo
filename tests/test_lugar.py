"""Consultas por lugar (hif/zona/lugar.py, /v1/lugar): un punto o un rectángulo en vez de una comuna."""

import pytest
from starlette.testclient import TestClient

from hif import servidor_mcp
from hif.privacidad import PERSONA_NATURAL
from hif.zona import api, lugar, recursos

ÑUÑOA = (-33.4569, -70.5979)
cliente = TestClient(api.app)
con_datos = pytest.mark.skipif(not (recursos.LENTES_DIR / "nunoa" / "salud.geojson").is_file()
                               or not lugar._limites(), reason="sin la precarga de Ñuñoa o los límites comunales")


# ---------- geometría, sin datos ----------

CUADRADO = [[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]
HOYO = [[4, 4], [6, 4], [6, 6], [4, 6], [4, 4]]


@pytest.mark.parametrize("lon, lat, dentro", [(5, 1, True), (5, 5, False), (11, 5, False), (-1, -1, False)])
def test_poligono_con_hoyo(lon, lat, dentro):
    assert lugar.contiene({"type": "Polygon", "coordinates": [CUADRADO, HOYO]}, lat, lon) is dentro


def test_multipoligono():
    lejos = [[[20, 20], [30, 20], [30, 30], [20, 30], [20, 20]]]
    g = {"type": "MultiPolygon", "coordinates": [[CUADRADO], lejos]}
    assert lugar.contiene(g, 25, 25) and lugar.contiene(g, 1, 1) and not lugar.contiene(g, 15, 15)


def test_caja_de_circulo_es_mas_ancha_al_sur():
    oeste, sur, este, norte = lugar.caja_de_circulo(-50, -70, 1000)
    assert norte - sur == pytest.approx(2 * 1000 / lugar.METROS_POR_GRADO)
    assert este - oeste > norte - sur  # un grado de longitud mide menos lejos del ecuador


# ---------- con los datos del repo ----------

@con_datos
def test_el_punto_cae_en_su_comuna():
    r = cliente.get(f"/v1/lugar?lat={ÑUÑOA[0]}&lon={ÑUÑOA[1]}").json()
    assert r["comuna"]["slug"] == "nunoa" and r["cobertura"] == "completa" and r["ficha"] == "/v1/comunas/nunoa"
    assert {c["id"] for c in r["cerca"]} == set(recursos.PUNTUALES)
    assert r["cerca"][0]["url"].startswith("/v1/lugar/")


@con_datos
def test_punto_en_el_mar_no_es_una_comuna():
    r = cliente.get("/v1/lugar?lat=-33&lon=-75")
    assert r.status_code == 404 and "mar" in r.json()["error"]


@con_datos
def test_lat_fuera_de_chile_se_rechaza():
    assert cliente.get("/v1/lugar?lat=40&lon=-70").status_code == 422


@con_datos
def test_cruza_comunas_ordena_y_respeta_el_radio():
    r = cliente.get(f"/v1/lugar/hospitales?lat={ÑUÑOA[0]}&lon={ÑUÑOA[1]}&radio=4000&limite=1000").json()
    distancias = [d["distancia_m"] for d in r["datos"]]
    assert distancias == sorted(distancias) and max(distancias) <= 4000
    assert len({d["comuna"] for d in r["datos"]}) > 1  # a 4 km de Ñuñoa hay hospitales de otras comunas
    assert r["fuentes"] and r["certeza"] == "oficial" and r["zona"]["tipo"] == "circulo"
    assert all("en_comuna" not in d for d in r["datos"])
    assert sum(r["resumen"]["por_comuna"].values()) == r["total"]


@con_datos
def test_no_repite_lo_que_traen_dos_comunas_vecinas():
    r = lugar.consultar("salud", lat=ÑUÑOA[0], lon=ÑUÑOA[1], radio_m=6000, limite=1000)
    codigos = [d["codigo"] for d in r["datos"]]
    assert len(codigos) == len(set(codigos)) and len(r["comunas"]) > 3


@con_datos
def test_rectangulo():
    caja = (-70.65, -33.47, -70.58, -33.42)
    r = cliente.get("/v1/lugar/proyectos?bbox=" + ",".join(map(str, caja)) + "&limite=1000").json()
    assert r["zona"] == {"tipo": "rectangulo", "bbox": list(caja)} and r["total"] > 0
    assert all(caja[0] <= d["lon"] <= caja[2] and caja[1] <= d["lat"] <= caja[3] for d in r["datos"])


@con_datos
def test_filtro_y_paginacion_sin_huecos():
    base = f"/v1/lugar/salud?lat={ÑUÑOA[0]}&lon={ÑUÑOA[1]}&radio=5000"
    todo = cliente.get(base + "&limite=1000&categoria=aps").json()
    assert todo["total"] > 5 and all(d["categoria"] == "aps" for d in todo["datos"])
    primera = cliente.get(base + "&limite=5&categoria=aps").json()
    assert primera["siguiente"] and "desde=5" in primera["siguiente"] and "categoria=aps" in primera["siguiente"]
    segunda = cliente.get(primera["siguiente"]).json()
    assert [d["codigo"] for d in primera["datos"] + segunda["datos"]] == [d["codigo"] for d in todo["datos"][:10]]


@con_datos
def test_geojson_y_csv():
    base = f"/v1/lugar/hospitales?lat={ÑUÑOA[0]}&lon={ÑUÑOA[1]}&radio=4000"
    g = cliente.get(base + "&formato=geojson")
    assert g.headers["content-type"].startswith("application/geo+json")
    assert g.json()["features"][0]["geometry"]["type"] == "Point"
    c = cliente.get(base + "&formato=csv")
    assert c.headers["content-type"].startswith("text/csv") and "distancia_m" in c.text.splitlines()[0]


@con_datos
@pytest.mark.parametrize("url, texto", [
    ("/v1/lugar/censo?lat=-33.45&lon=-70.6", "toda la comuna"),
    ("/v1/lugar/hospitales", "Falta la zona"),
    ("/v1/lugar/hospitales?lat=-33.45", "Falta la zona"),
    ("/v1/lugar/hospitales?bbox=-72,-35,-70,-33", "muy grande"),
    ("/v1/lugar/hospitales?bbox=-70,-33,-71,-34", "oeste,sur,este,norte"),
])
def test_zonas_y_recursos_invalidos_dicen_por_que(url, texto):
    r = cliente.get(url)
    assert r.status_code == 400 and texto in r.json()["error"]


@con_datos
def test_radio_sobre_el_tope_y_bbox_mal_escrito_se_rechazan():
    assert cliente.get("/v1/lugar/hospitales?lat=-33.45&lon=-70.6&radio=50000").status_code == 422
    assert cliente.get("/v1/lugar/hospitales?bbox=uno,dos,tres,cuatro").status_code == 422


@con_datos
def test_recurso_mal_escrito_sugiere():
    r = cliente.get("/v1/lugar/hospitalez?lat=-33.45&lon=-70.6")
    assert r.status_code == 404 and "hospitales" in r.json()["sugerencias"]


@con_datos
def test_los_titulares_personas_naturales_siguen_ocultos():
    r = lugar.consultar("proyectos", lat=-33.45, lon=-70.65, radio_m=8000, limite=1000)
    por_comuna = recursos.consultar("santiago", "proyectos", cercanos_=True, limite=1000)
    ocultos = {d["id"] for d in por_comuna["datos"] if d.get("titular") == PERSONA_NATURAL}
    assert all(d.get("titular") == PERSONA_NATURAL for d in r["datos"] if d["id"] in ocultos)


@con_datos
def test_los_puntuales_traen_coordenadas_y_el_resto_no():
    for rec in recursos.CATALOGO:
        datos = recursos.consultar("ñuñoa", rec, cercanos_=True, limite=1000)["datos"]
        con_punto = [d for d in datos if isinstance(d.get("lat"), (int, float))]
        if rec in recursos.PUNTUALES:
            assert con_punto or not datos, rec  # derechos de agua: varios sin coordenadas (lo dice `avisos`)
        else:
            assert not con_punto, rec


@con_datos
def test_cors_abierto_para_leer():
    r = cliente.get(f"/v1/lugar?lat={ÑUÑOA[0]}&lon={ÑUÑOA[1]}", headers={"Origin": "https://otro.ejemplo"})
    assert r.headers.get("access-control-allow-origin") == "*"


@con_datos
def test_herramienta_mcp_cerca():
    assert servidor_mcp.cerca(*ÑUÑOA)["comuna"]["slug"] == "nunoa"
    r = servidor_mcp.cerca(*ÑUÑOA, recurso="hospitales", radio=4000)
    assert r["total"] > 0 and r["datos"][0]["distancia_m"] <= 4000
    assert servidor_mcp.cerca(*ÑUÑOA, recurso="censo")["error"]["code"] == "not_a_point_resource"
    assert servidor_mcp.cerca(-33, -75)["error"]["code"] == "outside_chile"
    assert servidor_mcp.cerca(*ÑUÑOA, recurso="salud", bbox=[1, 2, 3])["error"]["code"] == "bad_bbox"
    assert servidor_mcp.cerca(*ÑUÑOA, recurso="salud", radio=90_000)["error"]["code"] == "bad_zone"
