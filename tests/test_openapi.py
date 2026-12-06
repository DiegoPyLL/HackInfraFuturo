"""La especificación OpenAPI (hif/zona/openapi.py) cubre exactamente las rutas de la API, y Swagger se sirve."""

from starlette.routing import Route
from starlette.testclient import TestClient

from hif.zona import api, openapi

GASTOS = {"ninguno", "mistral", "firecrawl", "elevenlabs"}


def _rutas() -> dict[str, set[str]]:
    return {r.path: {m.lower() for m in (r.methods or set())} - {"head"}
            for r in api.app.routes if isinstance(r, Route)}


def test_cada_ruta_esta_documentada_y_nada_sobra():
    rutas = _rutas()
    documentadas = {ruta: set(ops) for ruta, ops in openapi.PATHS.items()}
    assert rutas == documentadas


def test_cada_operacion_dice_su_gasto_y_tiene_resumen():
    for ruta, ops in openapi.PATHS.items():
        for metodo, op in ops.items():
            assert op["summary"] and op["description"], (ruta, metodo)
            assert {g.strip() for g in op["x-gasto"].split(",")} <= GASTOS, (ruta, metodo)
            assert op["tags"][0] in {t["name"] for t in openapi.TAGS}, (ruta, metodo)


def test_las_referencias_existen():
    def refs(x):
        if isinstance(x, dict):
            if "$ref" in x:
                yield x["$ref"].rsplit("/", 1)[-1]
            for v in x.values():
                yield from refs(v)
        elif isinstance(x, list):
            for v in x:
                yield from refs(v)
    for nombre in refs(openapi.especificacion()):
        assert nombre in openapi.ESQUEMAS, nombre


def test_herramientas_del_mcp_existen():
    import asyncio

    from hif.servidor_mcp import servidor
    nombres = {t.name for t in asyncio.run(servidor.list_tools())}
    for ruta, ops in openapi.PATHS.items():
        for op in ops.values():
            if op.get("x-mcp"):
                assert op["x-mcp"] in nombres, (ruta, op["x-mcp"])


def test_sirve_la_especificacion_y_swagger():
    cliente = TestClient(api.app)
    r = cliente.get("/api/openapi.json")
    assert r.status_code == 200
    assert r.json()["openapi"].startswith("3.1")
    html = cliente.get("/api/docs")
    assert html.status_code == 200 and "swagger-ui" in html.text and "/api/openapi.json" in html.text
