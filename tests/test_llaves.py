"""Las llaves de la API (hif/llaves.py): quién entra a /v1 y /mcp, cuánto lleva y cuándo se le corta; y los tres
servidores MCP (/mcp, /mcp/ley, /mcp/lugares) con sus anotaciones de costo."""

import json

import pytest
from fastapi.testclient import TestClient

from hif import consultas, llaves, servidor_mcp
from hif.zona import api

CABECERAS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


def _jsonrpc(cliente: TestClient, metodo: str, params: dict | None = None, ruta: str = "/mcp", **extra):
    return cliente.post(ruta, headers={**CABECERAS, **extra.pop("headers", {})},
                        json={"jsonrpc": "2.0", "id": 1, "method": metodo, "params": params or {}}, **extra)


def _resultado(r) -> dict:
    assert r.status_code == 200, r.text
    if r.headers["content-type"].startswith("text/event-stream"):
        return json.loads([linea[5:].strip() for linea in r.text.splitlines() if linea.startswith("data:")][-1])
    return r.json()


# ---------- crear, validar, revocar ----------

def test_una_llave_se_crea_se_valida_y_se_revoca():
    fila = llaves.crear("  Agente   de prueba ", tope_dia=10, tope_ia=1)
    assert fila["llave"].startswith(f"lqv_{fila['id']}_") and fila["nombre"] == "Agente de prueba"
    assert "hash" not in fila
    assert llaves.validar(fila["llave"])["id"] == fila["id"]
    assert llaves.validar(fila["llave"][:-1] + ("a" if fila["llave"][-1] != "a" else "b")) is None
    assert llaves.validar("lqv_00000000_" + "x" * 32) is None and llaves.validar("cualquier cosa") is None
    assert fila["llave"] not in llaves.archivo().read_bytes().decode("latin-1")  # solo queda la huella
    assert llaves.revocar(fila["id"]) and llaves.validar(fila["llave"]) is None
    assert [f["activa"] for f in llaves.listar()] == [0]


def test_el_tope_diario_y_el_de_ia_se_cuentan_aparte():
    fila = llaves.validar(llaves.crear("x", tope_dia=3, tope_ia=1)["llave"])
    assert llaves.gastar(fila, ia=True) == {"ok": True, "motivo": "", "restante": 2, "restante_ia": 0}
    sin_ia = llaves.gastar(fila, ia=True)
    assert not sin_ia["ok"] and sin_ia["motivo"] == "ia" and sin_ia["restante"] == 2  # no se contó
    assert llaves.gastar(fila)["restante"] == 1 and llaves.gastar(fila)["restante"] == 0
    assert llaves.gastar(fila)["motivo"] == "dia"
    assert llaves.uso(fila["id"]) == {"pedidos": 3, "ia": 1}


def test_las_llaves_fijas_van_en_una_variable_y_cuentan_en_memoria(monkeypatch, tmp_path):
    creada = llaves.crear("del servidor", tope_dia=2, tope_ia=0)
    monkeypatch.setenv("API_LLAVES_FIJAS", llaves.fijas_json())
    monkeypatch.setenv("LLAVES_DB", str(tmp_path / "no-hay" / "llaves.sqlite"))  # un servidor sin el archivo
    fila = llaves.validar(creada["llave"])
    assert fila and fila["fija"] and creada["llave"] not in llaves.fijas_json.__doc__
    assert llaves.gastar(fila)["ok"] and llaves.gastar(fila)["ok"] and not llaves.gastar(fila)["ok"]
    assert not (tmp_path / "no-hay").exists() and llaves.uso(fila["id"]) == {"pedidos": 2, "ia": 0}


# ---------- en la API ----------

def test_sin_exigir_se_entra_sin_llave_y_una_llave_mala_es_401():
    with TestClient(api.app) as cliente:
        assert cliente.get("/v1/comunas/nunoa").status_code == 200
        r = cliente.get("/v1/comunas/nunoa", headers={"X-API-Key": "lqv_00000000_" + "x" * 32})
        assert r.status_code == 401 and r.json()["codigo"] == "llave_invalida"
        assert _jsonrpc(cliente, "tools/list").status_code == 200


def test_con_exigir_v1_y_mcp_piden_llave_y_lo_demas_no(monkeypatch):
    monkeypatch.setenv("API_LLAVES", "exigir")
    llave = llaves.crear("agente", tope_dia=50)["llave"]
    with TestClient(api.app) as cliente:
        r = cliente.get("/v1/comunas/nunoa")
        assert r.status_code == 401 and r.json()["codigo"] == "sin_llave" and r.headers["www-authenticate"] == "Bearer"
        assert _jsonrpc(cliente, "tools/list").status_code == 401
        assert _jsonrpc(cliente, "tools/list", ruta="/mcp/lugares").status_code == 401
        assert cliente.get("/api/salud").status_code == 200  # la pantalla no usa llave
        # las tres formas de mandarla
        ok = cliente.get("/v1/comunas/nunoa", headers={"Authorization": f"Bearer {llave}"})
        assert ok.status_code == 200 and ok.headers["x-cupo-restante"] == "49" and "x-cupo-ia-restante" in ok.headers
        assert cliente.get("/v1/comunas/nunoa", headers={"X-API-Key": llave}).status_code == 200
        assert cliente.get(f"/v1/comunas/nunoa?llave={llave}").status_code == 200  # y /v1 no la ve como parámetro raro
        nombres = _resultado(_jsonrpc(cliente, "tools/list", ruta=f"/mcp/lugares?llave={llave}"))
        assert "consultar" in {t["name"] for t in nombres["result"]["tools"]}


def test_pasado_el_tope_responde_429_hasta_la_medianoche():
    llave = llaves.crear("poquito", tope_dia=2)["llave"]
    with TestClient(api.app) as cliente:
        for _ in range(2):
            assert cliente.get("/v1/comunas/nunoa", headers={"X-API-Key": llave}).status_code == 200
        r = cliente.get("/v1/comunas/nunoa", headers={"X-API-Key": llave})
        assert r.status_code == 429 and r.json()["codigo"] == "tope_dia" and int(r.headers["retry-after"]) >= 60
        assert r.headers["x-cupo-restante"] == "0"


def test_una_llave_sin_ia_no_llama_a_las_herramientas_que_gastan(monkeypatch):
    llave = llaves.crear("sin ia", tope_dia=50, tope_ia=0)["llave"]
    llamadas = []
    from hif.zona import agente
    monkeypatch.setattr(agente, "encargar", lambda *a, **k: llamadas.append(a) or {"hallazgos": []})
    with TestClient(api.app) as cliente:
        cabeceras = {"headers": {"Authorization": f"Bearer {llave}"}}
        r = _jsonrpc(cliente, "tools/call", {"name": "encargo", "arguments": {"comuna": "ñuñoa", "encargo": "x"}},
                     **cabeceras)
        assert r.status_code == 429 and r.json()["codigo"] == "tope_ia" and not llamadas
        r = cliente.post("/v1/comunas/nunoa/encargo", json={"encargo": "qué proyectos hay"}, **cabeceras)
        assert r.status_code == 429 and r.json()["codigo"] == "tope_ia" and not llamadas
        # lo que no gasta sigue funcionando, y el rechazo no le quitó cupo
        ok = _jsonrpc(cliente, "tools/call", {"name": "comuna", "arguments": {"comuna": "ñuñoa"}}, **cabeceras)
        assert ok.status_code == 200 and ok.headers["x-cupo-restante"] == "49"


def test_quien_trae_llave_no_pasa_por_el_tope_por_ip(monkeypatch):
    """Un agente en la nube cambia de IP o comparte una: su tope es el de su llave."""
    import asyncio

    from starlette.requests import Request

    from hif.normativa import presupuesto
    from hif.zona import publico
    monkeypatch.setenv("ZONA_PUBLICO", "1")
    monkeypatch.setenv("ZONA_TOPE_IP", "1")
    publico.reiniciar()

    def pedido(**extra):
        return {"type": "http", "method": "GET", "path": "/v1/x", "headers": [], "client": ("9.9.9.9", 1), **extra}

    assert not publico.limitado(Request(pedido())) and publico.limitado(Request(pedido()))
    assert not publico.limitado(Request(pedido(**{"hif.llave": "ab12cd34"})))
    publico.reiniciar()

    estados = []

    async def app(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})

    async def enviar(m):
        if m["type"] == "http.response.start":
            estados.append(m["status"])

    tope = presupuesto.TopePorIP(app, por_hora=1)
    for scope in (pedido(), pedido(), pedido(**{"hif.llave": "ab12cd34"})):
        asyncio.run(tope(scope, None, enviar))
    assert estados == [200, 429, 200]


def test_la_bitacora_anota_la_llave_por_su_id_y_nunca_la_llave():
    creada = llaves.crear("con rastro")
    with TestClient(api.app) as cliente:
        assert cliente.get(f"/v1/comunas/nunoa/hospitales?limite=1&llave={creada['llave']}").status_code == 200
        assert cliente.get("/v1/comunas/nunoa", headers={"X-API-Key": "lqv_00000000_" + "x" * 32}).status_code == 401
    consultas.vaciar()
    filas = consultas.solicitudes(ruta_http="/v1")
    con_llave = next(f for f in filas if f["estado"] == 200)
    assert con_llave["visitante"] == f"llave:{creada['id']}"
    assert "limite=1" in con_llave["parametros"] and creada["llave"] not in json.dumps(filas)
    assert any(f["estado"] == 401 for f in filas)  # el rechazo también queda


def test_el_registro_de_accesos_no_escribe_la_llave_de_la_url():
    import logging
    llaves.proteger_registro()
    registro = logging.getLogger("uvicorn.access")
    r = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d',
                          ("1.2.3.4:5", "POST", "/mcp/lugares?llave=lqv_ab12cd34_secreto&x=1", "1.1", 200), None)
    assert all(f.filter(r) for f in registro.filters)
    assert r.getMessage() == '1.2.3.4:5 - "POST /mcp/lugares?llave=…&x=1 HTTP/1.1" 200'


# ---------- los tres servidores y sus anotaciones ----------

def test_cada_herramienta_dice_si_solo_lee_y_cuanto_cuesta():
    herramientas = servidor_mcp.servidor._tool_manager._tools
    assert set(herramientas) == set(servidor_mcp.COSTOS)  # una herramienta nueva tiene que declarar su costo
    for nombre, h in herramientas.items():
        costo = servidor_mcp.COSTOS[nombre][0]
        assert h.annotations.readOnlyHint is True and h.annotations.destructiveHint is False, nombre
        assert h.annotations.openWorldHint is (costo != "gratis") and h.meta["costo"] == costo, nombre
        assert h.title and servidor_mcp.NOTAS_COSTO[costo] in h.description, nombre
    assert {n for n, (c, _) in servidor_mcp.COSTOS.items() if c == "ia"} == set(llaves.IA_MCP)


def test_ley_y_lugares_tienen_cada_uno_su_servidor():
    with TestClient(api.app) as cliente:
        inicio = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "p", "version": "0"}}
        ley = _resultado(_jsonrpc(cliente, "initialize", inicio, ruta="/mcp/ley"))["result"]
        lugares = _resultado(_jsonrpc(cliente, "initialize", inicio, ruta="/mcp/lugares"))["result"]
        assert ley["serverInfo"]["name"] == "chile-law" and "verify_citation" in ley["instructions"]
        assert "consultar" not in ley["instructions"]
        assert lugares["serverInfo"]["name"] == "lugares-de-chile" and "tu_cuadra" in lugares["instructions"]
        assert "chile_law_search" not in lugares["instructions"]
        de_ley = {t["name"] for t in _resultado(_jsonrpc(cliente, "tools/list", ruta="/mcp/ley"))["result"]["tools"]}
        lista = _resultado(_jsonrpc(cliente, "tools/list", ruta="/mcp/lugares"))["result"]["tools"]
        de_lugares = {t["name"] for t in lista}
        todas = {t["name"] for t in _resultado(_jsonrpc(cliente, "tools/list"))["result"]["tools"]}
    assert de_ley == servidor_mcp.LEY and len(de_ley) == 8
    assert not de_ley & de_lugares and not de_lugares & set(servidor_mcp.LUGARES_ANTIGUAS)
    assert {"comuna", "consultar", "cerca", "tu_cuadra", "proyecto", "fiscalizacion", "encargo"} <= de_lugares
    assert todas == set(servidor_mcp.COSTOS) and len(de_lugares) == 19
    encargo = next(t for t in lista if t["name"] == "encargo")
    assert encargo["annotations"]["readOnlyHint"] is True and encargo["annotations"]["idempotentHint"] is False
    assert encargo["_meta"]["costo"] == "ia" and "outputSchema" in encargo


@pytest.mark.parametrize("ruta", ["/mcp", "/mcp/lugares"])
def test_una_herramienta_responde_igual_en_cada_servidor(ruta):
    with TestClient(api.app) as cliente:
        r = _resultado(_jsonrpc(cliente, "tools/call", {"name": "consultar", "arguments": {
            "comuna": "ñuñoa", "recurso": "hospitales"}}, ruta=ruta))
        assert json.loads(r["result"]["content"][0]["text"])["comuna"]["slug"] == "nunoa"
