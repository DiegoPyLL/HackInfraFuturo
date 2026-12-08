"""El almacén (hif/almacen.py): guardar lecturas con versiones, buscar por palabras y ver qué cambió."""

import pytest

from hif import almacen

FICHA = "https://snifa.sma.gob.cl/Sancionatorio/Ficha/2491"
TEXTO = """# Expediente D-053-2021
Unidad fiscalizable: CONSTRUCCIÓN EDIFICIO BUSTAMANTE
Hecho: superación de la norma de emisión de ruidos en horario nocturno.
Estado: En curso"""


def test_guardar_dos_veces_lo_mismo_no_duplica():
    assert almacen.guardar(FICHA, TEXTO)["estado"] == "nueva"
    r = almacen.guardar(FICHA, TEXTO + "\n\n")  # un salto de línea de más no es un cambio
    assert r["estado"] == "igual" and r["versiones"] == 1
    p = almacen.pagina(FICHA)
    assert p["lecturas"] == 2 and len(p["historial"]) == 1 and "ruidos" in p["texto"]


def test_fuente_y_entidad_salen_de_la_url():
    almacen.guardar(FICHA, TEXTO)
    p = almacen.pagina(FICHA)
    assert (p["fuente"], p["entidad"]) == ("snifa", "snifa:2491")
    assert almacen.entidad_de("https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=308&modo=ficha") == "seia:308"
    assert almacen.entidad_de("https://snifa.sma.gob.cl/UnidadFiscalizable/Ficha/17971") == "sma:17971"
    assert almacen.fuente_de("https://www.municipalidadbuin.cl/plan-regulador") == "municipio:municipalidadbuin.cl"
    assert almacen.fuente_de("https://www.minvu.gob.cl/x") == "gob:minvu.gob.cl"
    assert almacen.de_entidad("snifa:2491")[0]["url"] == FICHA


def test_un_cambio_crea_una_version_y_se_puede_ver_que_cambio():
    almacen.guardar(FICHA, TEXTO, leido="2026-12-01T10:00:00Z")
    r = almacen.guardar(FICHA, TEXTO.replace("En curso", "Terminado - Sanción") + "\nMulta: 203 UTA",
                        leido="2026-12-06T10:00:00Z")
    assert r["estado"] == "cambio" and r["versiones"] == 2
    d = almacen.diferencia(FICHA)
    assert "-Estado: En curso" in d["cambios"] and "+Multa: 203 UTA" in d["cambios"]
    assert (d["quitadas"], d["agregadas"]) == (1, 2)
    assert [c["url"] for c in almacen.cambios(desde="2026-12-05")["cambios"]] == [FICHA]
    assert almacen.cambios(desde="2026-12-07")["cambios"] == []
    # volver a la versión anterior no inventa una tercera
    assert almacen.guardar(FICHA, TEXTO, leido="2026-12-07T10:00:00Z")["versiones"] == 2


def test_buscar_sin_tildes_ni_mayusculas_y_con_filtros():
    almacen.guardar(FICHA, TEXTO, comuna="Ñuñoa")
    almacen.guardar("https://www.municipalidadbuin.cl/prc", "El plan regulador comunal entra en consulta pública.",
                    comuna="Buin", titulo="Plan Regulador")
    r = almacen.buscar("EMISION ruidos")
    assert r["total"] == 1 and r["resultados"][0]["url"] == FICHA and "«" in r["resultados"][0]["extracto"]
    assert almacen.buscar("ruidos", comuna="buin")["total"] == 0
    assert almacen.buscar("ruidos", comuna="ñuñoa", fuente="snifa")["total"] == 1
    assert almacen.buscar("regulador", fuente="municipio")["total"] == 1  # el prefijo de la fuente también filtra
    assert almacen.buscar("palabra_que_no_esta")["total"] == 0


@pytest.mark.parametrize("consulta", ['" OR 1=1 --', "ruidos AND NOT *", "NEAR(a b)", "col:valor", "", "  ", "a"])
def test_la_consulta_no_se_interpreta_como_operadores(consulta):
    almacen.guardar(FICHA, TEXTO)
    assert isinstance(almacen.buscar(consulta)["total"], int)  # nunca un error de sintaxis de FTS


def test_al_guardar_se_quitan_rut_correos_y_telefonos():
    almacen.guardar(FICHA, TEXTO + "\nContacto: 12.345.678-9, persona@correo.cl, +56 9 1234 5678")
    texto = almacen.pagina(FICHA)["texto"]
    assert "[RUT]" in texto and "[CORREO]" in texto and "[TELÉFONO]" in texto and "12.345.678" not in texto


def test_capturar_lo_que_devuelve_firecrawl_y_nunca_lanza(monkeypatch):
    almacen.capturar({"markdown": TEXTO, "metadata": {"sourceURL": FICHA, "title": "Ficha D-053-2021"}})
    almacen.capturar([{"url": "https://ejemplo.cl/a", "markdown": "Uno"}, {"url": "https://ejemplo.cl/b"}, "ruido", None])
    assert almacen.estado()["paginas"] == 2 and almacen.pagina(FICHA)["titulo"] == "Ficha D-053-2021"
    monkeypatch.setattr(almacen, "guardar", lambda *a, **k: 1 / 0)
    almacen.capturar({"markdown": "x", "metadata": {"sourceURL": "https://ejemplo.cl/c"}})  # no lanza


def test_el_contexto_pone_la_comuna():
    with almacen.contexto(comuna="Estación Central"):
        almacen.capturar({"markdown": "Plan regulador", "metadata": {"sourceURL": "https://ejemplo.cl/prc"}})
    assert almacen.pagina("https://ejemplo.cl/prc")["comuna"] == "estacion-central"


def test_apagado_no_guarda(monkeypatch):
    monkeypatch.setenv("ALMACEN", "0")
    almacen.capturar({"markdown": TEXTO, "metadata": {"sourceURL": FICHA}})
    assert almacen.estado()["paginas"] == 0


def test_firecrawl_guarda_lo_que_lee(monkeypatch):
    from hif.services import firecrawl

    class Respuesta:
        status_code = 200

        def __init__(self, datos):
            self._datos = datos

        def json(self):
            return {"success": True, "data": self._datos}

    class Cliente:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, ruta, json):
            if ruta == "/scrape":
                return Respuesta({"markdown": TEXTO, "metadata": {"sourceURL": json["url"], "title": "Ficha"}})
            return Respuesta({"web": [{"url": "https://ejemplo.cl/n", "markdown": "Noticia del plan regulador"}]})

    monkeypatch.setattr(firecrawl, "_http", lambda *_: Cliente())
    monkeypatch.setattr(firecrawl, "json_or_raise", lambda _servicio, r: r.json())
    firecrawl.scrape(FICHA)
    firecrawl.search("plan regulador")
    assert {f["fuente"] for f in almacen.estado()["fuentes"]} == {"snifa", "web:ejemplo.cl"}


def test_en_el_sitio_publico_no_se_consulta(monkeypatch):
    assert almacen.consultable()
    monkeypatch.setenv("ZONA_PUBLICO", "1")
    assert not almacen.consultable()


def test_si_ninguna_tiene_todas_las_palabras_busca_las_que_tienen_alguna():
    almacen.guardar(FICHA, TEXTO)
    assert almacen.buscar("ruidos nocturno")["palabras"] == "todas"
    r = almacen.buscar("ruidos relaves")
    assert (r["total"], r["palabras"]) == (1, "alguna")


def test_una_palabra_encuentra_su_plural():
    almacen.guardar(FICHA, TEXTO)  # dice «ruidos»
    assert almacen.buscar("ruido")["total"] == 1


def test_sin_palabras_lista_lo_guardado_de_una_entidad():
    almacen.guardar(FICHA, TEXTO)
    r = almacen.buscar("", entidad="snifa:2491")
    assert r["total"] == 1 and r["resultados"][0]["extracto"] == ""
    assert almacen.buscar("")["total"] == 0  # sin palabras ni filtros no se lista todo


def test_un_lote_guarda_todo_en_una_transaccion():
    with almacen.lote():
        for i in range(20):
            almacen.guardar(f"https://ejemplo.cl/{i}", f"Página número {i} del plan regulador")
    assert almacen.estado()["paginas"] == 20 and almacen.buscar("regulador")["total"] == 20


# ---------- en la API y en el MCP ----------

def _cliente():
    from fastapi.testclient import TestClient

    from hif.zona import api
    return TestClient(api.app)


def test_api_buscar_leer_y_ver_cambios():
    almacen.guardar(FICHA, TEXTO, comuna="Ñuñoa", leido="2026-12-01T10:00:00Z")
    almacen.guardar(FICHA, TEXTO.replace("En curso", "Terminado"), leido="2026-12-06T10:00:00Z")
    c = _cliente()
    assert c.get("/v1/almacen").json()["paginas"] == 1
    r = c.get("/v1/almacen/buscar", params={"q": "ruido nocturno", "comuna": "ñuñoa"}).json()
    assert r["total"] == 1 and r["resultados"][0]["entidad"] == "snifa:2491"
    p = c.get("/v1/almacen/pagina", params={"url": FICHA}).json()
    assert "Terminado" in p["texto"] and len(p["historial"]) == 2
    assert c.get("/v1/almacen/cambios", params={"desde": "2026-12-05"}).json()["total"] == 1
    d = c.get("/v1/almacen/diferencia", params={"url": FICHA}).json()
    assert d["cambios"] == ["-Estado: En curso", "+Estado: Terminado"]
    assert c.get("/v1/almacen/pagina", params={"url": "https://no.esta/x"}).status_code == 404
    assert c.get("/v1/almacen/buscar", params={"entidad": "persona:juan"}).status_code == 422
    assert c.get("/v1/almacen/cambios", params={"desde": "0"}).status_code == 422


def test_api_no_se_consulta_en_el_sitio_publico(monkeypatch):
    almacen.guardar(FICHA, TEXTO)
    monkeypatch.setenv("ZONA_PUBLICO", "1")
    c = _cliente()
    for ruta in ("/v1/almacen", "/v1/almacen/buscar?q=ruido", "/v1/almacen/cambios", f"/v1/almacen/pagina?url={FICHA}"):
        assert c.get(ruta).status_code == 403, ruta


def test_mcp_buscar_cambios_y_leer(monkeypatch):
    import asyncio
    import json

    from hif.servidor_mcp import servidor

    def llamar(nombre, argumentos):
        return json.loads(asyncio.run(servidor.call_tool(nombre, argumentos))[0][0].text)

    almacen.guardar(FICHA, TEXTO, leido="2026-12-01T10:00:00Z")
    almacen.guardar(FICHA, TEXTO + "\nMulta: 203 UTA", leido="2026-12-06T10:00:00Z")
    assert llamar("buscar_paginas", {"q": "ruido"})["resultados"][0]["url"] == FICHA
    assert llamar("cambios_paginas", {"desde": "2026-12-02"})["total"] == 1
    assert "Multa" in llamar("leer_pagina", {"url": FICHA})["texto"]
    assert llamar("leer_pagina", {"url": FICHA, "diferencia": True})["cambios"] == ["+Multa: 203 UTA"]
    assert "error" in llamar("leer_pagina", {"url": "https://no.esta/x"})
    monkeypatch.setenv("ZONA_PUBLICO", "1")
    assert llamar("buscar_paginas", {"q": "ruido"})["error"]["code"] == "not_in_public_site"
