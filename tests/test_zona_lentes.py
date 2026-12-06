"""«Lo que viene» (#33): lentes, herramientas del agente, verificador, aclaración y contrato del chatbot.

Sin red ni llaves: leen las precargas de data/lentes/ (Mejillones y Calbuco, 5-dic-2026) y simulan el resto.
"""

from datetime import date

import pytest

from hif.zona import clasificar, contrato, herramientas, investigar, lentes, llm, plan, recolectar
from hif.zona.tipos import Dato, Lugar

HOY = date(2026, 12, 5)
MEJILLONES = (-23.0910, -70.4114)
CALBUCO = (-41.7730, -73.1300)
DIMENSIONES = ["aire", "agua", "verde", "servicios", "trabajo", "fiscalizacion", "riesgos"]


@pytest.fixture(autouse=True)
def sin_firecrawl(monkeypatch):
    """Con FIRECRAWL_API_KEY en .env, estas pruebas igual no salen a la red (Firecrawl se prueba en test_zona_paginas)."""
    from hif.zona import paginas
    monkeypatch.setattr(paginas, "disponible", lambda: False)


# ---------- lentes ----------

@pytest.mark.parametrize("pregunta, lente", [
    ("Soy pescador, ¿cuántas salmoneras nuevas vienen?", "mar"),
    ("¿Qué pasa con las concesiones de acuicultura en la bahía?", "mar"),
    ("¿Qué proyectos mineros y termoeléctricas vienen?", "industria"),
    ("¿La planta industrial ha sido sancionada por la SMA?", "industria"),
    ("¿Puedo reclamar por el edificio de al lado?", ""),  # «reclamar» no es «mar»
    ("¿Qué van a construir cerca de mi casa?", ""),
])
def test_lente_por_reglas(pregunta, lente):
    assert lentes.por_reglas(pregunta) == lente


def test_elegir_lente_por_pregunta_precarga_o_defecto():
    assert lentes.elegir("mar", "Mejillones")[0] == "mar"  # lo que dice la pregunta manda
    assert lentes.elegir("", "Mejillones") == ("industria", "los datos precargados de Mejillones")
    assert lentes.elegir("", "", *CALBUCO)[0] == "mar"  # por cercanía a la precarga
    assert lentes.elegir("", "Buin") == ("ciudad", "por defecto")


def test_precargas_se_descubren_desde_disco():
    p = lentes.precargas()
    assert {"mejillones", "calbuco"} <= set(p)
    assert p["calbuco"]["lente"] == "mar" and p["mejillones"]["generado"] == "2026-12-05"
    assert lentes.precarga_para("", -33.45, -70.69)["slug"] == "estacion-central"  # #34: Santiago ya tiene precarga
    assert lentes.precarga_para("", -53.16, -70.91) is None  # Punta Arenas está lejos de todas


def test_clasificar_valida_la_lente_del_modelo(monkeypatch):
    monkeypatch.setattr(llm, "disponible", lambda: True)
    monkeypatch.setattr(llm, "json_chat", lambda *a, **k: {"tipo": "que_viene", "perfil": "trabajo_aqui",
                                                           "lente": "espacio", "lugar": "Calbuco"})
    c = clasificar.clasificar("¿Cuántas salmoneras vienen?", "")
    assert (c.lente, c.perfil, c.lugar) == ("mar", "trabajo_aqui", "Calbuco")  # lente inválida ▶ reglas
    assert clasificar.clasificar("¿Qué viene?", "Calbuco", lente="industria").lente == "industria"


def test_reglas_sacan_el_lugar_de_la_pregunta(monkeypatch):
    monkeypatch.setattr(llm, "disponible", lambda: False)
    c = clasificar.clasificar("Soy pescador en Calbuco, ¿qué salmoneras vienen?")
    assert (c.lugar, c.lente, c.perfil) == ("Calbuco", "mar", "trabajo_aqui")
    assert clasificar.clasificar("¿Qué van a construir en Puente Alto?").lugar == "Puente Alto"


def test_perfiles_cambian_orden_y_prompt():
    assert plan.foco("que_viene", "construyo") == ("construccion", "norma", "alertas", "entorno")
    assert plan.foco("que_viene", "busco_vivir")[:2] == ("construccion", "alertas")
    assert plan.foco("que_viene") == plan.FOCO["que_viene"]
    for perfil in ("busco_vivir", "vivo_aqui", "trabajo_aqui", "construyo", "municipio"):
        assert "## Perfil" in investigar._perfil_prompt(perfil)
    assert investigar._perfil_prompt("no_dice") == ""


def test_acciones_por_lente_son_borradores():
    ciudad = lentes.acciones("ciudad", "Buin")
    assert any("Dirección de Obras" in a["destinatario"] for a in ciudad)
    mar = lentes.acciones("mar", "Calbuco")
    canales = {a["canal"] for a in mar}
    assert {"Observación ciudadana en el SEIA", "Denuncia a la Superintendencia del Medio Ambiente"} <= canales
    assert any("SERNAPESCA" in a["destinatario"] for a in mar)
    assert all(a["borrador"] and "Calbuco" in a["borrador"] or "[" in a["borrador"] for a in mar)


# ---------- buscar_proyectos ----------

def test_buscar_proyectos_mejillones_toda_la_comuna():
    r = herramientas.buscar_proyectos("industria", *MEJILLONES, 0)
    assert r["precarga"] == "mejillones"
    assert (r["resumen"]["aprobado"], r["resumen"]["en_tramite"]) == (388, 7)
    assert r["resumen"]["sin_ubicacion_precisa"] > 0
    assert r["proyectos"][0]["estado"] == "en_tramite"  # lo que viene, primero
    capas = {c["id"]: c for c in r["capas"]}
    assert {"seia", "sma"} <= set(capas)
    for f in capas["seia"]["geojson"]["features"]:  # lo ≈ (centro de la comuna) no se dibuja
        assert f["properties"]["certeza"] == "✔"
        assert f["properties"]["estado"] in herramientas.ESTADOS


def test_buscar_proyectos_con_radio_filtra_y_no_cuenta_lo_de_afuera():
    toda = herramientas.buscar_proyectos("industria", *MEJILLONES, 0)
    cerca = herramientas.buscar_proyectos("industria", *MEJILLONES, 3000)
    assert 0 < cerca["total"] < toda["total"]
    assert all(p["distancia_m"] <= 3000 for p in cerca["proyectos"])
    assert cerca["resumen"]["sin_ubicacion_precisa"] == 0


def test_buscar_proyectos_calbuco_concesiones_y_solicitudes():
    r = herramientas.buscar_proyectos("mar", *CALBUCO, 0)
    capas = {c["id"]: c for c in r["capas"]}
    assert capas["acuicultura_aprobado"]["total"] == 223
    assert capas["acuicultura_en_tramite"]["total"] == 27
    assert capas["areas_protegidas"]["visible"] and capas["caletas"]["visible"]
    for c in r["capas"]:  # cada capa trae fuente y fecha, y cada elemento su tipo y estado
        assert c["fuente"] and c["fecha"]
        for f in c["geojson"]["features"]:
            assert {"tipo", "estado", "fuente", "fecha"} <= set(f["properties"])
    assert any(p["tipo"] == "solicitud" and p["estado"] == "en_tramite" for p in r["proyectos"])
    assert r["no_sabemos"][0]["dato"] == "Qué obras están en construcción hoy"


def test_buscar_proyectos_ciudad_usa_los_permisos_que_ya_trajo_la_ficha(monkeypatch):
    monkeypatch.setattr(herramientas, "_permisos_en_vivo", lambda *a: pytest.fail("no debía consultar el INE"))
    puntos = [{"lat": -33.73, "lon": -70.74, "tipo": "permiso", "peso": 40, "etiqueta": "2023 · vivienda · 40 unidades"}]
    r = herramientas.buscar_proyectos("ciudad", -33.73, -70.74, 1500, permisos=puntos)
    assert [c["id"] for c in r["capas"]] == ["permisos_ine"]
    assert r["capas"][0]["certeza"] == "aproximado" and r["resumen"]["aprobado"] == 1


# ---------- indicadores y escenarios ----------

def test_tablero_tiene_las_siete_filas_y_sin_dato_trae_solicitud():
    t = herramientas.indicadores("mar", "Calbuco")
    assert [c["dimension"] for c in t["tablero"]] == DIMENSIONES
    for c in t["tablero"]:
        if c["certeza"] == "sin_dato":
            assert c["valor"] == "Sin dato" and c["solicitud"]["borrador"].startswith("Solicito")
        else:
            assert c["fuente"] and c["fecha"] and c["solicitud"] is None
    filas = {c["dimension"]: c for c in t["tablero"]}
    assert "242 instalaciones" in filas["fiscalizacion"]["valor"]
    assert filas["trabajo"]["certeza"] == "aproximado"  # catastro de caletas de 2019


def test_escenarios_calbuco_y_mejillones():
    calbuco = {e["indicador"]: e for e in herramientas.indicadores("mar", "Calbuco")["escenarios"]}
    c = calbuco["Concesiones de acuicultura"]
    assert (c["hoy"], c["con_aprobados"], c["con_en_tramite"]) == (223, 223, 250)
    assert c["fuente"] and c["fecha"] and c["estandar"]
    mejillones = {e["indicador"]: e for e in herramientas.indicadores("industria", "Mejillones")["escenarios"]}
    p = mejillones["Proyectos con evaluación ambiental"]
    assert (p["hoy"], p["con_en_tramite"]) == (388, 395)


def test_escenario_de_ciudad_no_inventa_la_linea_base():
    datos = [Dato("permisos_comuna.2022", "construccion", "Permisos 2022", "…", "INE", fecha="2022",
                  extra={"ano": 2022, "viviendas": 807}),
             Dato("permisos_comuna.2023", "construccion", "Permisos 2023", "…", "INE", fecha="2023",
                  extra={"ano": 2023, "viviendas": 483})]
    e = herramientas.escenarios("ciudad", "", datos)[0]
    assert (e["hoy"], e["con_aprobados"], e["con_en_tramite"]) == (None, 1290, None)
    assert "sin dato" in e["nota"]


def test_riesgo_sin_area_no_es_sin_riesgo():
    datos = [Dato("riesgo.cercano", "alertas", "Riesgo", "El plan no tiene áreas de riesgo cerca.", "GeoIDE",
                  fecha="2026-12-05")]
    celda = herramientas._riesgos(datos)
    assert "no quiere decir que no haya riesgo" in celda["valor"] and celda["certeza"] == "aproximado"


def test_celda_sin_fuente_o_fecha_no_muestra_el_numero():
    c = herramientas._celda("aire", "MP2,5", "15 µg/m³", fuente="SINCA")  # sin fecha
    assert c["valor"] == "Sin dato" and c["certeza"] == "sin_dato"


# ---------- fiscalización: promesa vs. historial ----------

def test_fiscalizacion_por_id_seia():
    f = herramientas.fiscalizacion("seia:891")
    assert f["encontrado"] and f["proyecto"] == "Central Termoeléctrica Mejillones"
    assert any(r["descripcion"] == "RCA 164-1995-II" for r in f["compromiso_rca"])
    assert f["fiscalizaciones"]["total"] == 56
    assert {s["expediente"] for s in f["sanciones"]} == {"F-003-2014", "F-018-2015"}
    assert not any(s["sancion"] for s in f["sanciones"])  # PDC y absolución no son sanción
    assert f["no_sabemos"][0]["dato"].startswith("Las condiciones")


def test_fiscalizacion_por_id_sma_y_por_nombre():
    f = herramientas.fiscalizacion("sma:3245")
    assert f["multa_total_uta"] == 8914.0 and f["sanciones"][0]["sancion"]
    assert f["sanciones"][0]["inicio"] == "2018-10-31"
    assert "Punta Redonda" in herramientas.fiscalizacion("punta redonda", "calbuco")["proyecto"]
    assert herramientas.fiscalizacion("proyecto que no existe")["encontrado"] is False


def test_promesa_vs_historial_pone_primero_lo_sancionado():
    items = herramientas.promesa_vs_historial("calbuco", *CALBUCO)
    assert items[0]["unidad"] == "CES PUNTA REDONDA (RNA 102833)"
    assert items[0]["compromiso_rca"] and items[0]["sanciones"][0]["sancion"]
    assert herramientas.promesa_vs_historial("") == []


def test_datos_precarga_entran_a_la_ficha_con_fuente_y_fecha():
    datos = herramientas.datos_precarga(Lugar("Calbuco", *CALBUCO, comuna="Calbuco"))
    claves = {d.clave for d in datos}
    assert {"seia.resumen", "sma.resumen", "acuicultura.resumen", "areas_protegidas.resumen"} <= claves
    assert all(d.fuente and d.fecha == "2026-12-05" for d in datos)
    acu = next(d for d in datos if d.clave == "acuicultura.resumen")
    assert "223 concesiones de acuicultura otorgadas" in acu.valor and "27 solicitudes" in acu.valor
    sancion = next(d for d in datos if d.clave == "sma.sancion_3245")  # quien fue sancionado, citable
    assert "CES PUNTA REDONDA" in sancion.valor and "8.914 UTA" in sancion.valor and sancion.puntos
    assert herramientas.datos_precarga(Lugar("Buin", -33.73, -70.74, comuna="Buin")) == []


# ---------- verificador ----------

def test_verificador_descarta_sin_fuente_y_fecha_de_consulta_al_dato_en_vivo():
    datos = [Dato("a.x", "norma", "A", "Dato con todo.", "GeoIDE", fecha="1993-09-29"),
             Dato("b.x", "norma", "B", "Dato en vivo sin fecha.", "GeoIDE"),
             Dato("c.x", "norma", "C", "Dato sin fuente.", ""),
             Dato("d.x", "norma", "D", "No hay plan publicado.", "", certeza="sin_dato")]
    buenos, descartados = investigar.verificar_datos(datos, HOY)
    assert [d.clave for d in buenos] == ["a.x", "b.x", "d.x"]
    assert buenos[1].fecha == "2026-12-05" and buenos[1].extra["fecha_es_consulta"]
    assert descartados == [{"clave": "c.x", "etiqueta": "C", "motivo": "sin fuente"}]


# ---------- de punta a punta: aclaración, eventos y contrato ----------

CALBUCO_LUGAR = Lugar("Calbuco", *CALBUCO, comuna="Calbuco", region="CL-LL", region_nombre="Región de Los Lagos",
                      nombre="Calbuco", alcance="comuna")


def _riesgo_falso(lugar):
    return [Dato("riesgo.cercano", "alertas", "Riesgo", "El plan regulador no tiene áreas de riesgo cerca.",
                 "GeoIDE MINVU · IPT_AREA_RIESGO", url="https://geoide.minvu.cl")]


@pytest.fixture
def calbuco_sin_red(monkeypatch):
    monkeypatch.setattr(llm, "disponible", lambda: False)
    monkeypatch.setattr(recolectar, "geocodificar", lambda texto: CALBUCO_LUGAR)
    monkeypatch.setattr(recolectar, "RECOLECTORES", (recolectar.Recolector("riesgo", "Riesgo", _riesgo_falso),))


def test_sin_lugar_pregunta_donde(monkeypatch):
    monkeypatch.setattr(llm, "disponible", lambda: False)
    monkeypatch.setattr(recolectar, "geocodificar", lambda *_: pytest.fail("no debía ubicar"))
    eventos = list(investigar.investigar("¿Qué van a construir cerca de mi casa?"))
    a = next(e for e in eventos if e["evento"] == "aclaracion")
    assert a["campo"] == "lugar" and a["bloquea"] and {"Calbuco", "Mejillones"} <= {o["valor"] for o in a["opciones"]}
    assert eventos[-1]["evento"] == "fin"


def test_calbuco_de_punta_a_punta(calbuco_sin_red):
    eventos = list(investigar.investigar("¿Cuántas salmoneras nuevas vienen?", "Calbuco", hoy=HOY))
    tipos = [e["evento"] for e in eventos]
    for esperado in ("clasificacion", "aclaracion", "lugar", "lente", "ficha", "proyectos", "tablero", "promesa",
                     "acciones", "respuesta", "fin"):
        assert esperado in tipos, esperado
    assert next(e for e in eventos if e["evento"] == "aclaracion")["bloquea"] is False  # el perfil no detiene
    lente = next(e for e in eventos if e["evento"] == "lente")
    assert (lente["lente"], lente["precarga"]) == ("mar", "calbuco")
    fuentes = {e["id"]: e for e in eventos if e["evento"] == "fuente" and e["estado"] != "en_curso"}
    assert fuentes["precarga"]["estado"] == "ok"
    ficha = next(e for e in eventos if e["evento"] == "ficha")
    assert any(d["clave"] == "acuicultura.resumen" for d in ficha["datos"])
    assert all(d["fecha"] for d in ficha["datos"])  # el riesgo en vivo recibió la fecha de la consulta


def test_contrato_del_chatbot(calbuco_sin_red):
    r = contrato.preguntar("¿Cuántas salmoneras nuevas vienen?", "vecino", "Calbuco")
    for campo in ("respuesta", "citas", "advertencias", "fuentes", "mapa", "ficha", "accion", "lente", "tablero",
                  "escenarios", "promesa_vs_historial", "no_sabemos", "acciones", "aclaracion"):
        assert campo in r, campo
    assert r["lente"] == "mar" and r["clasificacion"]["perfil"] == "vivo_aqui"  # vecino ▶ vivo_aqui
    m = r["mapa"]
    assert m["lente"] == "calbuco" and m["zoom"] == 12 and m["radio_m"] == 0  # comuna completa, sin radio
    assert {"acuicultura_aprobado", "acuicultura_en_tramite"} <= set(m["encender"])
    assert m["marcar"] and all(c["geojson"]["type"] == "FeatureCollection" for c in m["capas"])
    assert any(p.get("type") == "Feature" for p in m["puntos"])  # lo que se marca va como Feature del chatbot
    assert [c["dimension"] for c in r["tablero"]] == DIMENSIONES
    assert r["promesa_vs_historial"][0]["compromiso_rca"]
    assert all({"dato", "solicitud"} <= set(x) for x in r["no_sabemos"])
    assert r["accion"]["borrador"]  # sin IA, el primer borrador de la lente
    assert r["ficha"]["capas"] and all({"dato", "valor", "fuente", "fecha", "certeza"} <= set(i)
                                       for c in r["ficha"]["capas"] for i in c["items"])
    assert r["fuentes"] and all(f["titulo"] for f in r["fuentes"])


def test_contrato_sin_lugar_es_una_aclaracion(monkeypatch):
    monkeypatch.setattr(llm, "disponible", lambda: False)
    r = contrato.preguntar("¿Qué van a construir cerca de mi casa?", "vecino")
    assert r["aclaracion"]["campo"] == "lugar" and r["respuesta"].startswith("¿Dónde?") and r["mapa"] is None


def test_api_preguntar_y_herramientas(calbuco_sin_red):
    from starlette.testclient import TestClient
    from hif.zona import api
    cliente = TestClient(api.app)
    r = cliente.post("/api/preguntar", json={"pregunta": "¿Qué salmoneras vienen?", "perfil": "vecino",
                                             "lugar": "Calbuco"})
    assert r.status_code == 200 and r.json()["lente"] == "mar"
    assert cliente.post("/api/preguntar", json={}).status_code == 400
    p = cliente.get("/api/herramientas/proyectos", params={"lente": "industria", "zona": "Mejillones"}).json()
    assert p["resumen"]["aprobado"] == 388
    i = cliente.get("/api/herramientas/indicadores", params={"lente": "mar", "zona": "Calbuco"}).json()
    assert len(i["tablero"]) == 7
    f = cliente.get("/api/herramientas/fiscalizacion", params={"proyecto": "seia:891"}).json()
    assert f["encontrado"]
    assert cliente.get("/api/herramientas/fiscalizacion").status_code == 400
    s = cliente.get("/api/salud").json()
    assert set(s["lentes"]) == {"ciudad", "industria", "mar"} and "trabajo_aqui" in s["perfiles"]


def test_texto_del_contrato_no_repite_el_titular():
    punto = {"texto": "SUBPESCA registra 223 concesiones.", "citas": []}
    r = {"disponible": True, "respuesta": "SUBPESCA registra 223 concesiones.",
         "puntos": [punto, {"texto": "Hay 27 solicitudes en trámite.", "citas": []}]}
    assert contrato._texto(r) == "**SUBPESCA registra 223 concesiones.**\n\n• Hay 27 solicitudes en trámite."
