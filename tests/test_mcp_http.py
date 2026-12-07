"""El servidor MCP montado en /mcp de la API (hif/zona/api.py): responde JSON-RPC sin sesiones y lista las herramientas
por comuna. Se prueba con TestClient dentro de `with`, que corre el ciclo de vida (el session manager del MCP)."""

import json

from fastapi.testclient import TestClient

from hif.zona import api

CABECERAS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


def _jsonrpc(cliente: TestClient, metodo: str, params: dict | None = None, id_: int = 1) -> dict:
    r = cliente.post("/mcp", headers=CABECERAS,
                     json={"jsonrpc": "2.0", "id": id_, "method": metodo, "params": params or {}})
    assert r.status_code == 200, r.text
    if r.headers["content-type"].startswith("text/event-stream"):
        datos = [linea[5:].strip() for linea in r.text.splitlines() if linea.startswith("data:")]
        return json.loads(datos[-1])
    return r.json()


def test_mcp_en_la_api_lista_las_herramientas_por_comuna():
    with TestClient(api.app) as cliente:
        inicio = _jsonrpc(cliente, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                                  "clientInfo": {"name": "prueba", "version": "0"}})
        assert inicio["result"]["serverInfo"]["name"]
        nombres = {t["name"] for t in _jsonrpc(cliente, "tools/list", id_=2)["result"]["tools"]}
        assert inicio["result"]["serverInfo"]["name"] == "lo-que-viene"
        assert {"comuna", "consultar", "proyecto", "comparar_con", "reclamar", "plan_de_accion", "afectacion",
                "inventario", "chile_law_search"} <= nombres


def test_mcp_consulta_una_comuna():
    with TestClient(api.app) as cliente:
        r = _jsonrpc(cliente, "tools/call", {"name": "comuna", "arguments": {"comuna": "ñuñuoa"}})
        texto = r["result"]["content"][0]["text"]
        assert "Ñuñoa" in texto  # la sugerencia para el nombre mal escrito


def test_la_api_arranca_dos_veces():
    """uvicorn --reload y cada TestClient arrancan la app de nuevo: el session manager no se puede reutilizar."""
    for _ in range(2):
        with TestClient(api.app) as cliente:
            assert cliente.get("/api/salud").status_code == 200


def _llamar(nombre: str, argumentos: dict) -> dict:
    import asyncio

    from hif.servidor_mcp import servidor
    return json.loads(asyncio.run(servidor.call_tool(nombre, argumentos))[0][0].text)


def test_inventario_del_pais_y_de_una_comuna():
    pais = _llamar("inventario", {})
    assert pais["comunas_con_datos"] >= 52 and pais["totales"]["seia_proyectos"] > 0 and pais["canales"]
    assert _llamar("inventario", {"comuna": "ñuñoa"})["comuna"]["slug"] == "nunoa"


def test_plan_de_accion_da_pasos_con_organismo():
    plan = _llamar("plan_de_accion", {"comuna": "ñuñoa", "hallazgos": [{"tipo": "ruido",
                                                                         "descripcion": "Obra con maquinaria de noche"}]})
    assert plan["pasos"] and plan["pasos"][0]["destinatario"]
    assert "error" in _llamar("plan_de_accion", {"comuna": "zzzz"})


def test_en_el_sitio_publico_el_mcp_no_muestra_personas_naturales(monkeypatch):
    from hif.lentes.snifa import EMPRESA, PERSONA

    monkeypatch.setenv("ZONA_PUBLICO", "1")
    r = _llamar("buscar_proyectos", {"lente": "mar", "lat": -41.77, "lon": -73.13, "radio": 0})
    titulares = {p.get("titular") for p in r["proyectos"] if p.get("titular")}
    assert titulares and all(t == PERSONA or EMPRESA.search(t) for t in titulares)
