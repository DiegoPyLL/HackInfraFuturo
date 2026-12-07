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
    assert cliente.post("/v1/comunas/ñuñoa/comparar", json={"con": []}).status_code == 422


def test_reclamar_da_organismo_y_borrador():
    r = cliente.post("/v1/comunas/ñuñoa/reclamar", json={"tipo": "ruido", "descripcion": "Obra con maquinaria de "
                                                                                          "noche"}).json()
    assert r["accion"]["destinatario"] and r["accion"]["borrador"]
    assert cliente.post("/v1/comunas/ñuñoa/reclamar", json={}).status_code == 422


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


def test_parametro_desconocido_es_un_error_y_no_se_ignora():
    r = cliente.get("/v1/comunas/nunoa/proyectos?estdo=aprobado")
    assert r.status_code == 422 and r.json()["detalle"][0]["campo"] == "estdo"


def test_los_errores_no_repiten_lo_que_mando_el_cliente():
    r = cliente.get("/v1/comunas/nunoa/proyectos?limite=<script>")
    assert r.status_code == 422 and "<script>" not in r.text


def test_comuna_con_caracteres_raros_se_rechaza():
    assert cliente.get("/v1/comunas/x%3Cscript%3E/salud").status_code == 422


def test_textos_libres_pierden_datos_personales_y_caracteres_de_control():
    r = cliente.post("/v1/comunas/nunoa/reclamar",
                     json={"tipo": "ruido", "descripcion": "Ruido de noche\x00, llamar al +56 9 1234 5678"}).json()
    assert "[TELÉFONO]" in r["descripcion"] and "\x00" not in r["descripcion"] and "1234" not in r["accion"]["borrador"]


def test_campos_de_mas_en_el_cuerpo_se_rechazan():
    r = cliente.post("/v1/comunas/nunoa/reclamar", json={"descripcion": "ruido", "admin": True})
    assert r.status_code == 422


def test_lat_sin_lon_se_ignora_y_se_avisa():
    r = cliente.get("/v1/comunas/nunoa/salud?lat=-33.45").json()
    assert any("lat o lon" in a for a in r["avisos"])


def test_csv_para_descargar():
    r = cliente.get("/v1/comunas/nunoa/hospitales?formato=csv")
    assert r.headers["content-type"].startswith("text/csv") and "nunoa-hospitales.csv" in r.headers["content-disposition"]
    assert r.text.splitlines()[0].startswith("codigo,nombre")


def test_cors_abierto_solo_para_leer_v1():
    origen = {"Origin": "https://otra-app.cl"}
    assert cliente.get("/v1/comunas/nunoa/salud", headers=origen).headers.get("access-control-allow-origin") == "*"
    assert "access-control-allow-origin" not in cliente.get("/api/salud", headers=origen).headers
    previa = cliente.options("/v1/comunas/nunoa/preguntar",
                             headers={**origen, "Access-Control-Request-Method": "POST"})
    assert previa.headers.get("access-control-allow-origin") is None or previa.status_code >= 400


def test_vivienda_en_todas_las_comunas_con_precio():
    r = cliente.get("/v1/comunas/nunoa/vivienda").json()
    assert {d["indicador"] for d in r["datos"]} >= {"venta_m2", "exentos"}


def test_catalogo():
    c = cliente.get("/v1/recursos").json()
    assert {r["id"] for r in c["recursos"]} == set(recursos.CATALOGO)


def test_en_el_sitio_publico_preguntar_tiene_tope_por_ip(monkeypatch):
    from hif.zona import contrato, publico

    monkeypatch.setenv("ZONA_PUBLICO", "1")
    monkeypatch.setenv("ZONA_TOPE_IP", "2")
    monkeypatch.setattr(contrato, "preguntar", lambda *a, **k: {"respuesta": "ok", "titular": "Juan Pérez Soto"})
    publico.reiniciar()
    cuerpo = {"pregunta": "¿Qué viene?"}
    primeras = [cliente.post("/v1/comunas/nunoa/preguntar", json=cuerpo) for _ in range(2)]
    assert [r.status_code for r in primeras] == [200, 200]
    assert primeras[0].json()["titular"] == PERSONA_NATURAL  # y los titulares salen sin nombre
    tercera = cliente.post("/v1/comunas/nunoa/preguntar", json=cuerpo)
    assert tercera.status_code == 429 and tercera.json()["error"]
    publico.reiniciar()


def test_el_indice_de_proyectos_no_guarda_las_filas():
    """El servidor público tiene 512 MB: el índice guarda solo id ▶ comuna y la caché de archivos está acotada."""
    recursos.proyecto("seia:308")
    archivos = list(recursos.LENTES_DIR.glob("*/proyectos.geojson"))
    firma = (len(archivos), max(a.stat().st_mtime for a in archivos))
    assert all(isinstance(v, str) for v in list(recursos._donde(firma).values())[:50])
    assert recursos._json_cache.cache_info().maxsize <= 64
