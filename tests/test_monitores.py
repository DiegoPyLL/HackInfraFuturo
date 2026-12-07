"""Los monitores de Firecrawl ▸ el almacén (hif/monitores.py): textos, bitácora de cambios y juicio. Sin red."""
from __future__ import annotations

import asyncio

import pytest

from hif import almacen, monitores

BUSCADOR = "https://seia.sea.gob.cl/busqueda/buscarProyectoResumen.php?selectComuna%5B%5D=1158"
OTRO = "https://seia.sea.gob.cl/busqueda/buscarProyectoResumen.php?selectComuna%5B%5D=1146"
EXPEDIENTE = "https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=2169918270"
FILA = ("| [Tratamiento de Aguas Servidas]({exp}) | DIA | Mejillones | 03/12/2026 | {dias} | {estado} | "
        "[![](https://seia.sea.gob.cl/img/icons/go.svg)]({exp}) |")
TABLA = "## Resultado Búsqueda de Proyectos\n\nProyectos encontrados: 7\n\n{fila}\n"


def fila(dias: int, estado: str = "En Calificación (Activo)") -> str:
    return FILA.format(exp=EXPEDIENTE, dias=dias, estado=estado)


class Firecrawl:
    """Lo que entrega la API de monitores de Firecrawl, armado a mano. Cuenta las lecturas pagadas (`scrape`)."""

    def __init__(self):
        self.lista = [{"id": "m1", "name": "Lo que viene · SEIA: proyectos nuevos", "status": "active",
                       "schedule": {"cron": "0 8 * * *"}, "nextRunAt": "2026-12-08 11:00:00+00",
                       "targets": [{"id": "t1", "type": "scrape", "urls": [BUSCADOR, OTRO],
                                    "scrapeOptions": {"waitFor": 4000}}]},
                      {"id": "m2", "name": "Otro proyecto · precios", "status": "active", "targets": []}]
        self.checks: dict[str, list[dict]] = {"m1": [], "m2": []}
        self.textos: dict[str, str] = {}
        self.pagadas: list[str] = []
        self.pedidas: list[str] = []

    def revisar(self, id_: str, cuando: str, paginas: list[dict], monitor: str = "m1", status: str = "completed"):
        self.checks[monitor].insert(0, {"id": id_, "status": status, "finishedAt": cuando, "pages": paginas})

    def monitores(self):
        return self.lista

    def revisiones(self, monitor_id, limite=30):
        return [{k: v for k, v in c.items() if k != "pages"} for c in self.checks[monitor_id]][:limite]

    def revision(self, monitor_id, revision_id):
        return next(c for c in self.checks[monitor_id] if c["id"] == revision_id)

    def lectura(self, scrape_id):
        self.pedidas.append(scrape_id)
        return {"markdown": self.textos[scrape_id]} if scrape_id in self.textos else None

    def scrape(self, url, formats=("markdown",), **opciones):
        self.pagadas.append(url)
        almacen.capturar({"markdown": "no debería guardarse así"}, url)  # como hace el cliente real
        return {"markdown": TABLA.format(fila=fila(9, "Aprobado"))}


def pagina(id_: str, url: str, estado: str, scrape: str = "", **extra) -> dict:
    return {"id": id_, "targetId": "t1", "url": url, "status": estado, "currentScrapeId": scrape or None,
            "createdAt": extra.pop("cuando", "2026-12-06 01:47:00+00"),
            "metadata": {"title": "Resultado Búsqueda de Proyectos"}, **extra}


@pytest.fixture
def fc():
    f = Firecrawl()
    f.textos = {"s1": TABLA.format(fila=fila(1)), "s1b": TABLA.format(fila="| Otro proyecto | Calbuco |")}
    f.revisar("c1", "2026-12-06 01:47:19+00", [pagina("p1", BUSCADOR, "new", "s1"), pagina("p2", OTRO, "new", "s1b")])
    return f


def cambio_ruidoso(f: Firecrawl) -> None:
    f.textos["s2"] = TABLA.format(fila=fila(2))
    f.revisar("c2", "2026-12-07 11:09:24.99+00", [
        pagina("p3", BUSCADOR, "changed", "s2", cuando="2026-12-07 11:09:22.875428+00",
               judgment={"meaningful": False, "confidence": "high", "reason": "Only the day counter moved.",
                         "meaningfulChanges": []},
               diff={"text": f"--- previous.md\n+++ current.md\n@@ -5 +5 @@\n-{fila(1)}\n+{fila(2)}\n"}),
        pagina("p4", OTRO, "same", "s2b", cuando="2026-12-07 11:09:21+00")])


def test_la_primera_revision_guarda_el_texto_y_no_anota_cambios(fc):
    r = monitores.traer(cliente=fc)
    assert (r["revisiones"], r["paginas"], r["guardadas"], r["cambios"]) == (1, 2, 2, 0)
    assert [m["monitor"] for m in r["monitores"]] == ["Lo que viene · SEIA: proyectos nuevos"]  # el otro no es nuestro
    p = almacen.pagina(BUSCADOR)
    assert p["fuente"] == "seia" and p["comuna"] == "mejillones" and p["primera"] == "2026-12-06T01:47:00Z"
    assert almacen.pagina(OTRO)["comuna"] == "calbuco"
    assert almacen.cambios()["cambios"] == []  # que el monitor vea una página por primera vez no es un cambio
    assert almacen.estado()["monitores"]["revisiones"] == 1


def test_traer_dos_veces_no_repite_ni_vuelve_a_pedir(fc):
    monitores.traer(cliente=fc)
    pedidas = list(fc.pedidas)
    r = monitores.traer(cliente=fc)
    assert r["revisiones"] == 0 and fc.pedidas == pedidas and almacen.pagina(BUSCADOR)["lecturas"] == 1
    assert "sin revisiones nuevas" in monitores.resumen(r)
    fc.lista = []  # la llave de otra cuenta de Firecrawl: no ve nuestros monitores, y se dice
    assert "no tiene monitores «Lo que viene…»" in monitores.resumen(monitores.traer(cliente=fc))


def test_un_cambio_queda_con_su_juicio_sus_lineas_y_el_proyecto_que_nombra(fc):
    monitores.traer(cliente=fc)
    cambio_ruidoso(fc)
    r = monitores.traer(cliente=fc)
    assert (r["revisiones"], r["cambios"], r["importantes"], r["guardadas"]) == (1, 1, 0, 1)
    assert "s2b" not in fc.pedidas  # la página que sigue igual y ya teníamos no se baja de nuevo
    todos = almacen.cambios()
    c = todos["cambios"][0]
    assert (c["url"], c["estado"], c["detectado_por"], c["importa"], c["confianza"]) == \
        (BUSCADOR, "cambio", "monitor", False, "high")
    assert c["cambio"] == "2026-12-07T11:09:22Z" and c["comuna"] == "mejillones" and c["con_texto"]
    assert c["menciona"] == ["seia:2169918270"]
    assert c["lineas"][0].startswith("-| Tratamiento de Aguas Servidas | DIA") and "https://" not in c["lineas"][0]
    assert c["monitor"].startswith("Lo que viene · SEIA")
    # El ruido se puede dejar fuera, y se dice cuánto quedó fuera.
    limpio = almacen.cambios(importantes=True)
    assert limpio["cambios"] == [] and limpio["descartados"] == 1
    # «Qué cambió de este proyecto» encuentra el cambio aunque se vio en el listado.
    assert almacen.cambios(entidad="seia:2169918270")["total"] == 1
    assert almacen.cambios(entidad="seia:216991827")["total"] == 0
    assert almacen.cambios(comuna="Calbuco")["total"] == 0 and almacen.cambios(desde="2026-12-08")["total"] == 0
    # El texto de las dos versiones quedó guardado: se ve la diferencia.
    d = almacen.diferencia(BUSCADOR)
    assert d["quitadas"] == 1 and d["agregadas"] == 1 and "| 2 |" in d["cambios"][1]
    assert almacen.pagina(OTRO)["ultima"] == "2026-12-07T11:09:21Z"  # la que sigue igual quedó vista


def test_un_cambio_de_fondo_se_marca_como_importante(fc):
    monitores.traer(cliente=fc)
    fc.textos["s3"] = TABLA.format(fila=fila(2, "Aprobado"))
    fc.revisar("c3", "2026-12-07 11:09:24+00", [pagina(
        "p5", BUSCADOR, "changed", "s3",
        judgment={"meaningful": True, "confidence": "high", "reason": "A project was approved.",
                  "meaningfulChanges": [{"type": "changed", "before": "En Calificación (Activo)", "after": "Aprobado",
                                         "reason": "Status change; contacto persona@correo.cl"}]},
        diff={"text": f"-{fila(1)}\n+{fila(2, 'Aprobado')}\n"})])
    assert monitores.traer(cliente=fc)["importantes"] == 1
    c = almacen.cambios(importantes=True)["cambios"][0]
    assert c["importa"] is True and c["cambios_de_fondo"][0]["despues"] == "Aprobado"
    assert "persona@correo.cl" not in c["cambios_de_fondo"][0]["razon"]  # sin datos de contacto
    assert almacen.estado()["monitores"]["importantes"] == 1


def test_si_el_texto_ya_no_esta_el_cambio_se_anota_igual(fc):
    monitores.traer(cliente=fc)
    cambio_ruidoso(fc)
    del fc.textos["s2"]  # Firecrawl ya lo borró (lo conserva cerca de un día)
    r = monitores.traer(cliente=fc)
    assert (r["cambios"], r["guardadas"], r["sin_texto"]) == (1, 0, 1) and fc.pagadas == []
    c = almacen.cambios()["cambios"][0]
    assert not c["con_texto"] and len(c["lineas"]) == 2  # las líneas del cambio sí quedaron
    assert almacen.pagina(BUSCADOR)["versiones"] == 1
    assert "nota" in almacen.diferencia(BUSCADOR)


def test_releer_recupera_el_texto_de_la_ultima_revision_y_lo_guarda_una_vez(fc):
    monitores.traer(cliente=fc)
    cambio_ruidoso(fc)
    del fc.textos["s2"]
    r = monitores.traer(cliente=fc, releer=True)
    assert fc.pagadas == [BUSCADOR] and (r["releidas"], r["guardadas"], r["sin_texto"]) == (1, 1, 0)
    p = almacen.pagina(BUSCADOR)
    assert p["versiones"] == 2 and "Aprobado" in p["texto"] and "no debería" not in p["texto"]
    assert almacen.cambios()["cambios"][0]["con_texto"]


def test_el_monitor_y_la_app_leen_distinto_y_eso_no_es_un_cambio(fc):
    # La app ya tenía la página, leída con otras opciones (otro formato del mismo contenido).
    almacen.guardar(BUSCADOR, "Menú del sitio\n\n" + TABLA.format(fila=fila(1)), leido="2026-12-05T10:00:00Z")
    monitores.traer(cliente=fc)
    p = almacen.pagina(BUSCADOR)
    assert p["versiones"] == 2 and p["cambio"] == "2026-12-05T10:00:00Z" and almacen.cambios()["cambios"] == []
    assert "lectores distintos" in almacen.diferencia(BUSCADOR)["nota"]
    # La app la vuelve a leer igual que antes: tampoco es un cambio.
    r = almacen.guardar(BUSCADOR, "Menú del sitio\n\n" + TABLA.format(fila=fila(1)), leido="2026-12-06T12:00:00Z")
    assert r["estado"] == "igual" and almacen.cambios()["cambios"] == []
    # Cuando la fuente cambia de verdad, la app sí lo anota.
    r = almacen.guardar(BUSCADOR, "Menú del sitio\n\n" + TABLA.format(fila=fila(2, "Aprobado")),
                        leido="2026-12-07T12:00:00Z")
    c = almacen.cambios()["cambios"]
    assert r["estado"] == "cambio" and [(x["detectado_por"], x["importa"]) for x in c] == [("lectura", None)]
    assert almacen.diferencia(BUSCADOR)["agregadas"] == 1


def test_paginas_quitadas_con_error_y_revisiones_sin_terminar(fc):
    monitores.traer(cliente=fc)
    fc.revisar("c4", "2026-12-08 11:00:00+00", [pagina("p6", BUSCADOR, "removed"), pagina("p7", OTRO, "error")])
    fc.revisar("c5", "2026-12-09 11:00:00+00", [pagina("p8", BUSCADOR, "changed")], status="running")
    r = monitores.traer(cliente=fc)
    assert (r["revisiones"], r["paginas"], r["cambios"]) == (1, 1, 1)
    assert almacen.cambios()["cambios"][0]["estado"] == "quitada"
    assert not almacen.revisada("c5")  # la que sigue corriendo se trae cuando termine


def test_una_revision_que_falla_se_reintenta_la_proxima_vez(fc):
    cambio_ruidoso(fc)
    original = fc.revision
    fc.revision = lambda m, c: 1 / 0 if c == "c2" else original(m, c)
    assert monitores.traer(cliente=fc)["revisiones"] == 1
    fc.revision = original
    assert monitores.traer(cliente=fc)["revisiones"] == 1 and almacen.cambios()["total"] == 1


def test_con_el_almacen_apagado_no_se_trae_nada(fc, monkeypatch):
    monkeypatch.setenv("ALMACEN", "0")
    assert monitores.traer(cliente=fc)["activo"] is False and fc.pedidas == []


def test_cuando_se_traen_solos(monkeypatch):
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc-de-prueba")
    monkeypatch.delenv("ZONA_PUBLICO", raising=False)
    assert monitores.cada_horas() == 0  # las pruebas lo apagan (tests/conftest.py)
    monkeypatch.setenv("MONITORES_CADA_H", "6")
    assert monitores.cada_horas() == 6
    monkeypatch.setenv("MONITORES_CADA_H", "no es un número")
    assert monitores.cada_horas() == monitores.CADA_H
    monkeypatch.setenv("ZONA_PUBLICO", "1")
    assert monitores.cada_horas() == 0  # el sitio público no tiene llaves ni almacén
    monkeypatch.delenv("ZONA_PUBLICO")
    monkeypatch.setenv("FIRECRAWL_API_KEY", "")
    assert monitores.cada_horas() == 0


def test_vigilar_no_se_cae_si_firecrawl_falla(monkeypatch):
    vueltas = []

    def traer():
        vueltas.append(1)
        raise RuntimeError("sin red")

    monkeypatch.setattr(monitores, "traer", traer)

    async def correr():
        tarea = asyncio.create_task(monitores.vigilar(0.00001, espera_inicial=0))
        while len(vueltas) < 2:
            await asyncio.sleep(0.01)
        tarea.cancel()

    asyncio.run(asyncio.wait_for(correr(), 10))
    assert len(vueltas) >= 2


def test_las_fechas_de_firecrawl_y_las_lineas_de_un_monitor_de_datos():
    assert monitores._fecha("2026-12-07 11:09:24.99+00") == "2026-12-07T11:09:24Z"
    assert monitores._fecha(None) == ""
    assert monitores._lineas({"json": {"plans[0].price": {"previous": 10, "current": 12}}}) == \
        ["-plans[0].price: 10", "+plans[0].price: 12"]
    assert monitores._lineas({"json": {"files": []}}) == [] and monitores._lineas(None) == []
    assert monitores.comuna_de("https://snifa.sma.gob.cl/Sancionatorio/Ficha/3038") == ""


def test_un_almacen_de_antes_de_los_monitores_se_actualiza_solo(tmp_path, monkeypatch):
    import sqlite3
    ruta = tmp_path / "viejo.sqlite"
    con = sqlite3.connect(ruta)
    con.executescript("""
        CREATE TABLE paginas (url TEXT PRIMARY KEY, fuente TEXT NOT NULL, comuna TEXT NOT NULL DEFAULT '',
            entidad TEXT NOT NULL DEFAULT '', titulo TEXT NOT NULL DEFAULT '', hash TEXT NOT NULL,
            primera TEXT NOT NULL, ultima TEXT NOT NULL, cambio TEXT NOT NULL, lecturas INTEGER NOT NULL DEFAULT 1,
            versiones INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE versiones (id INTEGER PRIMARY KEY, url TEXT NOT NULL, hash TEXT NOT NULL, leido TEXT NOT NULL,
            cuerpo BLOB NOT NULL, UNIQUE (url, hash));
        CREATE VIRTUAL TABLE texto USING fts5 (url UNINDEXED, titulo, cuerpo);
        INSERT INTO paginas VALUES ('https://ejemplo.cl/a', 'web:ejemplo.cl', '', '', '', 'h2', '2026-12-01T00:00:00Z',
            '2026-12-03T00:00:00Z', '2026-12-03T00:00:00Z', 2, 2);
    """)
    con.commit()
    con.close()
    monkeypatch.setenv("ALMACEN_DB", str(ruta))
    c = almacen.cambios()["cambios"]
    assert [(x["url"], x["cambio"], x["detectado_por"]) for x in c] == \
        [("https://ejemplo.cl/a", "2026-12-03T00:00:00Z", "lectura")]
    assert almacen.guardar("https://ejemplo.cl/b", "texto nuevo")["estado"] == "nueva"
    assert almacen.cambios()["total"] == 1  # abrirlo de nuevo no duplica la bitácora


def test_la_api_y_el_mcp_muestran_los_cambios_de_los_monitores(fc, monkeypatch):
    from fastapi.testclient import TestClient

    from hif import servidor_mcp
    from hif.zona.api import app
    monitores.traer(cliente=fc)
    cambio_ruidoso(fc)
    monitores.traer(cliente=fc)
    c = TestClient(app)
    todos = c.get("/v1/almacen/cambios", params={"entidad": "seia:2169918270"}).json()
    assert todos["total"] == 1 and todos["cambios"][0]["detectado_por"] == "monitor"
    assert todos["cambios"][0]["importa"] is False and len(todos["cambios"][0]["lineas"]) == 2
    limpio = c.get("/v1/almacen/cambios", params={"importantes": "true"}).json()
    assert (limpio["total"], limpio["descartados"]) == (0, 1)
    assert c.get("/v1/almacen").json()["monitores"]["descartadas"] == 1
    # En el MCP el ruido queda fuera por defecto, y se puede pedir.
    assert servidor_mcp.cambios_paginas()["descartados"] == 1
    assert servidor_mcp.cambios_paginas(importantes=False)["total"] == 1
    monkeypatch.setenv("ZONA_PUBLICO", "1")
    assert c.get("/v1/almacen/cambios").status_code == 403


def test_el_cliente_de_firecrawl_pagina_y_no_guarda_solo(monkeypatch):
    from hif.services import firecrawl
    pedidos = []

    class Respuesta:
        def __init__(self, datos, status=200):
            self.status_code, self._datos = status, datos

        def json(self):
            return self._datos

    class Cliente:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, ruta, params=None):
            pedidos.append((ruta, params))
            if ruta == "/monitor":
                return Respuesta({"data": [{"id": "m1"}]})
            if ruta == "/monitor/m1/checks":
                return Respuesta({"data": [{"id": "c1"}]})
            if ruta == "/monitor/m1/checks/c1":
                tanda = [{"id": f"p{i}"} for i in range(params["skip"], min(params["skip"] + 100, 130))]
                return Respuesta({"data": {"id": "c1", "pages": tanda}})
            if ruta == "/scrape/vigente":
                return Respuesta({"data": {"markdown": "texto", "metadata": {"sourceURL": "https://ejemplo.cl/x"}}})
            return Respuesta({"success": False, "error": "Job not found."}, 404)

    monkeypatch.setattr(firecrawl, "_http", lambda: Cliente())
    monkeypatch.setattr(firecrawl, "json_or_raise", lambda _servicio, r: r.json())
    assert firecrawl.monitores() == [{"id": "m1"}] and firecrawl.revisiones("m1") == [{"id": "c1"}]
    assert len(firecrawl.revision("m1", "c1")["pages"]) == 130  # dos tandas
    assert firecrawl.lectura("vigente")["markdown"] == "texto" and firecrawl.lectura("vencida") is None
    assert almacen.estado()["paginas"] == 0  # leer lo que vio el monitor no lo guarda: lo guarda monitores.traer
