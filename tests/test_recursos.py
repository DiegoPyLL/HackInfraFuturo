"""La API por comuna y recurso (hif/zona/recursos.py, hif/zona/api_v1.py), sobre los datos precargados de data/."""

import pytest
from starlette.testclient import TestClient

from hif.privacidad import PERSONA_NATURAL, titular_publico
from hif.zona import api, recursos

pytestmark = pytest.mark.skipif(not (recursos.LENTES_DIR / "nunoa" / "salud.geojson").is_file(),
                                reason="sin la precarga de Ñuñoa")
cliente = TestClient(api.app)


@pytest.mark.parametrize("nombre", ["ñuñoa", "Ñuñoa", "NUNOA", "nunoa", "13120"])
def test_resuelve_la_comuna_escrita_de_cualquier_forma(nombre):
    assert recursos.resolver(nombre)["slug"] == "nunoa"


def test_comuna_mal_escrita_sugiere():
    r = cliente.get("/v1/comunas/ñuñuoa")
    assert r.status_code == 404
    assert "Ñuñoa" in r.json()["sugerencias"]


def test_recurso_mal_escrito_sugiere():
    r = cliente.get("/v1/comunas/ñuñoa/hospital")
    assert r.status_code == 404
    assert "hospitales" in r.json()["sugerencias"]


def test_hospitales_de_nunoa_solo_en_la_comuna_salvo_cercanos():
    r = cliente.get("/v1/comunas/ñuñoa/hospitales").json()
    assert r["cobertura"] == "completa"
    assert r["total"] >= 1 and all(d["categoria"] == "hospital" and d["en_comuna"] for d in r["datos"])
    assert r["fuentes"][0]["fuente"].startswith("MINSAL") and r["certeza"] == "oficial"
    cerca = cliente.get("/v1/comunas/ñuñoa/hospitales?cercanos=true").json()
    assert cerca["total"] == r["total"] + r["resumen"]["fuera_de_la_comuna"]


def test_cada_recurso_responde_con_la_misma_envoltura():
    claves = {"comuna", "recurso", "cobertura", "total", "datos", "fuentes", "certeza", "no_sabemos", "avisos"}
    for nombre in recursos.CATALOGO:
        r = cliente.get(f"/v1/comunas/nunoa/{nombre}")
        assert r.status_code == 200, nombre
        assert claves <= set(r.json()), nombre


def test_filtro_por_estado_y_paginacion():
    todos = cliente.get("/v1/comunas/nunoa/proyectos").json()
    aprobados = cliente.get("/v1/comunas/nunoa/proyectos?estado=aprobado").json()
    assert 0 < aprobados["total"] < todos["total"]
    assert aprobados["total"] == todos["resumen"]["por_estado"]["aprobado"]
    pagina = cliente.get("/v1/comunas/nunoa/proyectos?limite=10&desde=10").json()
    assert pagina["mostrados"] == 10 and pagina["datos"][0]["id"] == todos["datos"][10]["id"]
    assert pagina["siguiente"].endswith("desde=20")


def test_distancia_ordena_y_filtra():
    r = cliente.get("/v1/comunas/nunoa/salud?lat=-33.4539&lon=-70.6047&radio=1500").json()
    distancias = [d["distancia_m"] for d in r["datos"]]
    assert distancias == sorted(distancias) and all(d <= 1500 for d in distancias)


def test_geojson():
    r = cliente.get("/v1/comunas/nunoa/comisarias?formato=geojson")
    assert r.headers["content-type"].startswith("application/geo+json")
    fc = r.json()
    assert fc["type"] == "FeatureCollection" and fc["features"][0]["geometry"]["type"] == "Point"


def test_ficha_lista_recursos_y_acciones():
    f = cliente.get("/v1/comunas/ñuñoa").json()
    assert f["indice"]["puntaje"] is not None
    assert {r["id"] for r in f["recursos"]} == set(recursos.CATALOGO)
    assert {a["id"] for a in f["acciones"]} == set(recursos.ACCIONES)


def test_lista_de_comunas():
    r = cliente.get("/v1/comunas").json()
    assert r["total"] == 346 and r["completas"] >= 52


def test_proyecto_y_su_comuna():
    r = cliente.get("/v1/proyectos/seia:308").json()
    assert r["comuna"]["slug"] == "nunoa" and r["proyecto"]["titular"]
    assert cliente.get("/v1/proyectos/seia:999999999").status_code == 404


def test_comparar_sin_ia():
    r = cliente.post("/v1/comunas/ñuñoa/comparar", json={"con": ["providencia", "zzz"]}).json()
    assert [c["comuna"]["slug"] for c in r["comunas"]] == ["nunoa", "providencia"]
    assert r["desconocidas"][0]["nombre"] == "zzz"
    assert cliente.post("/v1/comunas/ñuñoa/comparar", json={"con": []}).status_code == 400


def test_reclamar_da_organismo_y_borrador():
    r = cliente.post("/v1/comunas/ñuñoa/reclamar", json={"tipo": "ruido", "descripcion": "Obra con maquinaria de "
                                                                                          "noche"}).json()
    assert r["accion"]["destinatario"] and r["accion"]["borrador"]
    assert cliente.post("/v1/comunas/ñuñoa/reclamar", json={}).status_code == 400


def test_get_de_una_accion_no_es_un_recurso():
    assert cliente.get("/v1/comunas/nunoa/preguntar").status_code == 404
    assert cliente.post("/v1/comunas/nunoa/hospitales", json={}).status_code == 405


@pytest.mark.parametrize("nombre,publico", [("EBCO S.A.", True), ("Esmax Distribución SpA", True),
                                            ("Ilustre Municipalidad de Ñuñoa", True), ("Aguas Andinas", True),
                                            ("Juan Pérez Soto", False), ("María José González", False)])
def test_titulares_personas_naturales_se_ocultan(nombre, publico):
    assert (titular_publico(nombre) == nombre) is publico
    if not publico:
        assert titular_publico(nombre) == PERSONA_NATURAL


def test_ningun_titular_de_persona_natural_sale_en_derechos_de_agua():
    r = recursos.consultar("calbuco", "derechos-agua", limite=1000)
    for d in r["datos"]:
        assert d["titular"] in ("", PERSONA_NATURAL) or titular_publico(d["titular"]) == d["titular"]
