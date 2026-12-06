"""reportes_vecinos (capa Calle, #38) en el motor de zonas (#33), en el contrato del chatbot y en el MCP. Sin red."""

import pytest

from hif import calle, servidor_mcp
from hif.zona import contrato, investigar
from hif.zona.tipos import Clasificacion, Lugar

CALBUCO = (-41.780, -73.158)


@pytest.fixture(autouse=True)
def reportes(tmp_path, monkeypatch):
    monkeypatch.setattr(calle, "REPORTES", tmp_path / "reportes.jsonl")
    calle.procesar_reporte(texto="Aparecieron cientos de salmones muertos", lat=CALBUCO[0], lon=CALBUCO[1], lente="mar")
    calle.procesar_reporte(texto="Hay marea roja otra vez", lat=CALBUCO[0] + 0.001, lon=CALBUCO[1], lente="mar")
    calle.procesar_reporte(texto="Pasan camiones de noche", lat=-23.091, lon=-70.411, lente="industria")


def test_mcp_filtra_y_avisa_que_no_esta_verificado():
    r = servidor_mcp.reportes_vecinos(lat=CALBUCO[0], lon=CALBUCO[1], radio=2000)
    assert r["total"] == 2 and r["mostrados"] == 2 and "no están verificados" in r["aviso"]
    assert r["por_tema"] == {"Mortandad": 1, "Marea roja": 1} and r["por_gravedad"]["alta"] == 1
    assert servidor_mcp.reportes_vecinos(lente="industria")["total"] == 1
    assert servidor_mcp.reportes_vecinos()["total"] == 3


def test_mcp_valida_parametros():
    assert servidor_mcp.reportes_vecinos(lente="luna")["error"]["code"] == "invalid_lens"
    assert servidor_mcp.reportes_vecinos(lat=-41.78)["error"]["code"] == "invalid_point"


def test_mcp_registra_la_herramienta():
    import asyncio
    nombres = {t.name for t in asyncio.run(servidor_mcp.servidor.list_tools())}
    assert {"reportes_vecinos", "buscar_proyectos", "indicadores", "fiscalizacion"} <= nombres


def test_motor_suma_los_reportes_de_la_lente():
    c = Clasificacion(pregunta="¿Qué pasa con las salmoneras?", lente="mar")
    lugar = Lugar(texto="Calbuco", lat=CALBUCO[0], lon=CALBUCO[1], comuna="Calbuco", alcance="punto")
    extra = investigar.herramientas_lente(c, lugar, [])
    rv = extra["reportes_vecinos"]
    assert rv["total"] == 2 and rv["radio_m"] >= calle.RADIO_M  # el de industria (Mejillones) no entra
    assert all(r["verificado"] is False for r in rv["reportes"])


def test_contrato_los_muestra_en_la_ficha_como_no_verificados():
    rv = {**calle.reportes_vecinos(*CALBUCO, 2000, "mar"), "radio_m": 2000}
    salida = {"respuesta": {"respuesta": "Hola", "puntos": []}, "ficha": {"datos": [], "hechos": [], "foco": []},
              "lugar": {"lat": CALBUCO[0], "lon": CALBUCO[1], "nombre": "Calbuco"}, "proyectos": {}, "tablero": {},
              "lente": {"lente": "mar"}, "reportes_vecinos": {"evento": "reportes_vecinos", **rv}}
    r = contrato.construir(salida)
    capa = r["ficha"]["capas"][-1]
    assert capa["titulo"] == "Lo que cuentan los vecinos (no verificado)"
    assert capa["items"][0] == {**capa["items"][0], "dato": "Reportes a menos de 2000 m",
                                "valor": "2 (1 alta, 1 media)", "certeza": "≈"}
    assert all("no están verificados" in i["advertencia"] for i in capa["items"])
    assert r["reportes_vecinos"]["total"] == 2 and "evento" not in r["reportes_vecinos"]


def test_contrato_sin_reportes_no_agrega_capa():
    salida = {"respuesta": {"respuesta": "Hola", "puntos": []}, "ficha": {"datos": [], "hechos": [], "foco": []},
              "lugar": {}, "proyectos": {}, "tablero": {}, "lente": {}}
    r = contrato.construir(salida)
    assert r["reportes_vecinos"] is None
    assert all("vecinos" not in c["titulo"] for c in r["ficha"]["capas"])


def test_la_capa_llega_al_mapa_comun():
    c = Clasificacion(pregunta="¿Qué pasa con las salmoneras?", lente="mar")
    lugar = Lugar(texto="Calbuco", lat=CALBUCO[0], lon=CALBUCO[1], comuna="Calbuco", alcance="punto")
    extra = investigar.herramientas_lente(c, lugar, [])
    capas = {k["id"]: k for k in extra["proyectos"]["capas"]}
    assert "reportes_vecinos" in capas and capas["reportes_vecinos"]["total"] == 2
    assert "seia" in capas  # las capas del motor siguen ahí
    salida = {"respuesta": {"respuesta": "Hola", "puntos": []}, "ficha": {"datos": [], "hechos": [], "foco": []},
              "lugar": {"lat": CALBUCO[0], "lon": CALBUCO[1], "nombre": "Calbuco"}, "proyectos": extra["proyectos"],
              "tablero": {}, "lente": {"lente": "mar"}}
    mapa = contrato.construir(salida)["mapa"]
    assert "reportes_vecinos" in [k["id"] for k in mapa["capas"]] and "reportes_vecinos" in mapa["encender"]
    assert "reporte" not in " ".join(mapa["marcar"])  # «marcar» sigue siendo solo de proyectos


def test_ruta_de_herramientas():
    from starlette.testclient import TestClient
    from hif.zona import api
    r = TestClient(api.app).get("/api/herramientas/reportes?lente=mar&zona=Calbuco&radio=20000")
    assert r.status_code == 200
    d = r.json()
    assert d["total"] == 2 and d["capa"]["id"] == "reportes_vecinos" and len(d["capa"]["geojson"]["features"]) == 2
    assert TestClient(api.app).get("/api/herramientas/reportes?lente=luna").status_code == 400


def test_mcp_entrega_la_capa_sin_geometria():
    r = servidor_mcp.reportes_vecinos(lente="mar")
    assert r["capas"][0]["id"] == "reportes_vecinos" and "geojson" not in r["capas"][0]
