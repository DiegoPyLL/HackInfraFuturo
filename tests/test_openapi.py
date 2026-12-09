"""La especificación OpenAPI: FastAPI documenta /v1 desde Pydantic y hif/zona/openapi.py describe a mano las /api del
globo. Ninguna ruta queda sin documentar, cada operación dice su gasto y Swagger se sirve."""

import asyncio

from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from starlette.routing import Route

from hif.zona import api, api_v1, openapi

GASTOS = {"ninguno", "mistral", "firecrawl", "elevenlabs", "croma", "claude"}
DE_FASTAPI = {"/api/openapi.json", "/api/docs", "/api/redoc"}
INTERNAS = {"/interno/solicitud"}  # solo entre la API en Rust y Python (api-rust/): no es parte de la API pública
cliente = TestClient(api.app)


def _especificacion() -> dict:
    return cliente.get("/api/openapi.json").json()


def test_cada_ruta_del_globo_esta_descrita_y_nada_sobra():
    rutas = {r.path: {m.lower() for m in (r.methods or set())} - {"head"}
             for r in api.app.routes if isinstance(r, Route) and not isinstance(r, APIRoute)
             and r.path not in DE_FASTAPI | INTERNAS}
    assert rutas == {ruta: set(ops) for ruta, ops in openapi.PATHS.items()}


def test_las_rutas_v1_salen_en_la_especificacion():
    v1 = {r.path for r in api_v1.router.routes if isinstance(r, APIRoute)}
    assert v1 and v1 <= set(_especificacion()["paths"])


def test_cada_operacion_dice_su_gasto_y_tiene_resumen():
    spec = _especificacion()
    etiquetas = {t["name"] for t in spec["tags"]}
    for ruta, ops in spec["paths"].items():
        for metodo, op in ops.items():
            assert op.get("summary"), (ruta, metodo)
            assert {g.strip() for g in op["x-gasto"].split(",")} <= GASTOS, (ruta, metodo)
            assert op["tags"][0] in etiquetas, (ruta, metodo)


def test_las_referencias_existen():
    spec = _especificacion()

    def refs(x):
        if isinstance(x, dict):
            if "$ref" in x:
                yield x["$ref"].rsplit("/", 1)[-1]
            for v in x.values():
                yield from refs(v)
        elif isinstance(x, list):
            for v in x:
                yield from refs(v)
    for nombre in refs(spec):
        assert nombre in spec["components"]["schemas"], nombre


def test_herramientas_del_mcp_existen():
    from hif.servidor_mcp import servidor
    nombres = {t.name for t in asyncio.run(servidor.list_tools())}
    for ruta, ops in _especificacion()["paths"].items():
        for op in ops.values():
            if op.get("x-mcp"):
                assert op["x-mcp"] in nombres, (ruta, op["x-mcp"])


def test_sirve_swagger_y_redoc():
    spec = _especificacion()
    assert spec["openapi"].startswith("3.1")
    assert cliente.get("/api/docs").status_code == 200
    assert cliente.get("/api/redoc").status_code == 200


def test_es_openapi_valida():
    from openapi_spec_validator import validate
    validate(_especificacion())
