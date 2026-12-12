"""Agente investigador de zonas, sin red ni llaves: respuestas reales de los servicios guardadas el 5-dic-2026
(tests/fixtures/zona) y Mistral simulado."""

import json
from datetime import date
from pathlib import Path

import pytest

from hif.fuentes import Registro
from hif.http import ServiceError
from hif.verify import verificar
from hif.zona import clasificar, investigar, llm, plan, radar, recolectar
from hif.zona.tipos import Dato, Ficha, Hecho, Lugar

FIX = Path(__file__).parent / "fixtures" / "zona"
HOY = date(2026, 12, 5)


def fx(nombre: str):
    return json.loads((FIX / nombre).read_text(encoding="utf-8"))


def falso_osm(ruta, params):
    if ruta == "/search":
        q = params["q"]
        for clave, archivo in (("Jahuel", "nominatim_alto_jahuel.json"), ("Central", "nominatim_estacion_central.json"),
                               ("Buin", "nominatim_buin.json")):
            if clave in q:
                return fx(archivo)
        return []
    return fx("nominatim_reverse_estacion_central.json" if params["lat"] > -33.6 else "nominatim_reverse_alto_jahuel.json")


def falso_get(servicio, url, params):
    if url.endswith("/PRMS/MapServer/identify"):
        return fx("geoide_identify_PRMS_buin.json")
    if url.endswith("/PRC_RM_Norte/MapServer/identify"):
        lat = float(params["geometry"].split(",")[1])
        return fx("geoide_identify_PRC_RM_Norte_estacion_central.json" if lat > -33.6 else "geoide_identify_PRC_RM_Norte_buin.json")
    if url.endswith("/identify"):
        return {"results": []}
    if url.endswith("/PRC_RM_Norte/MapServer"):
        return fx("geoide_prc_rm_norte.json")
    if url.endswith("/PRC_RM_Sur/MapServer"):
        return fx("geoide_prc_rm_sur.json")
    if "IPT_AREA_RIESGO" in url:
        if not params.get("distance"):
            return {"features": []}
        return fx("geoide_riesgo2_buin.json" if url.endswith("/2/query") else "geoide_riesgo0_buin.json")
    if "Patrimonio" in url:
        return {"features": []}
    if "permisos_2022_2023" in url:
        return fx("ine_stats_buin.json" if "outStatistics" in params else "ine_radio_buin.json")
    if "Catastro_Relaves" in url:
        return fx("relaves_buin.json")
    if any(s in url for s in ("Amenaza_por_Tsunami", "AMENAZA_VOLC", "SIIT/Tsunamis", "Monitoreo_ambiental",
                              "rest-sit.mop.gob.cl", "Territorios_Operacionales")):
        return {"features": []}  # el peritaje se prueba con sus propios datos en test_peritaje.py
    if "overpass" in url:
        return {"elements": []}
    raise AssertionError(f"URL no simulada: {url}")


@pytest.fixture(autouse=True)
def sin_firecrawl(monkeypatch):
    """Con FIRECRAWL_API_KEY en .env, estas pruebas igual no salen a la red (Firecrawl se prueba en test_zona_paginas)."""
    from hif.zona import paginas
    monkeypatch.setattr(paginas, "disponible", lambda: False)


@pytest.fixture
def sin_red(monkeypatch):
    monkeypatch.setattr(recolectar, "_osm", falso_osm)
    monkeypatch.setattr(recolectar, "_get", falso_get)


@pytest.fixture
def buin(sin_red):
    return recolectar.geocodificar("Buin")


# ---------- etapa 2a: recolectores ----------

def test_geocodificar_comuna_y_sector(sin_red):
    buin = recolectar.geocodificar("Buin")
    assert (buin.comuna, buin.region, buin.alcance) == ("Buin", "CL-RM", "comuna")
    jahuel = recolectar.geocodificar("Alto Jahuel, Buin")
    assert (jahuel.nombre, jahuel.comuna, jahuel.alcance) == ("Alto Jahuel", "Buin", "sector")  # la comuna, no el pueblo
    calle = recolectar.geocodificar("Avenida Libertador Bernardo O'Higgins 3500, Estación Central")
    assert (calle.comuna, calle.alcance, calle.radio_m) == ("Estación Central", "punto", 500)


def test_lugar_que_no_existe(sin_red):
    with pytest.raises(recolectar.SinLugar):
        recolectar.geocodificar("Narnia")


def test_plan_intercomunal_buin(buin):
    datos = recolectar.plan_intercomunal(buin)
    uso = next(d for d in datos if d.clave == "plan_intercomunal.uso_suelo")
    assert "«Zona Habitacional Mixto»" in uso.valor and "Mod 73/2006" in uso.valor and uso.certeza == "oficial"
    assert any("«Buin Maipo»" in d.valor for d in datos if d.clave == "plan_intercomunal.limite")


def test_buin_no_tiene_plan_comunal_en_geoide_pero_lo_esta_elaborando(buin):
    zona, nuevo = recolectar.plan_comunal(buin)
    assert zona.certeza == "sin_dato" and "no tiene un plan regulador comunal publicado para Buin" in zona.valor
    assert nuevo.clave == "plan_comunal.en_elaboracion" and nuevo.certeza == "aproximado" and "buin.cl" in nuevo.url


def test_estacion_central_tiene_plan_comunal_de_1993(sin_red):
    lugar = recolectar.geocodificar("Avenida Libertador Bernardo O'Higgins 3500, Estación Central")
    zonas = [d for d in recolectar.plan_comunal(lugar) if d.clave == "plan_comunal.zona"]
    assert zonas and "Decreto 301" in zonas[0].valor and "29/09/1993" in zonas[0].valor
    # GeoIDE muestra el decreto de 1993, pero el vigente es el 709 de 2025 (planes.csv): la zona baja a ≈
    assert all(z.certeza == "aproximado" and "Decreto Alcaldicio 709" in z.advertencia for z in zonas)
    vigente = next(d for d in recolectar.plan_comunal(lugar) if d.clave == "plan_comunal.vigente")
    assert vigente.certeza == "oficial" and "18 de julio de 2025" in vigente.valor and "diariooficial" in vigente.url


def test_permisos_ine_buin(buin):
    datos = recolectar.permisos(buin)
    por_ano = {d.extra["ano"]: d for d in datos if d.clave.startswith("permisos_comuna.")}
    assert "807 unidades" in por_ano[2022].valor and "483 unidades" in por_ano[2023].valor
    radio = next(d for d in datos if d.clave == "permisos_radio.total")
    assert "18 permisos" in radio.valor and len(radio.puntos) == 18 and radio.certeza == "aproximado"


def test_riesgo_y_relaves_son_hallazgos_del_radar(buin):
    riesgos = recolectar.riesgo(buin)
    assert len(riesgos) == 2 and all(d.tema == "inundacion" and d.extra.get("hallazgo") for d in riesgos)
    [relave] = recolectar.relaves(buin)
    assert "LOS MAQUIS DE RANGUE" in relave.valor and "Paine" in relave.valor and relave.puntos


# ---------- la ficha se cita y se verifica como una ley ----------

def test_cita_a_la_ficha_se_verifica_con_numeros_exactos(buin):
    ficha = Ficha(buin, recolectar.permisos(buin))
    registro = Registro()
    for f in ficha.fuentes():
        registro.agregar(f)
    bien = {"fuente_id": "ficha:permisos_comuna", "articulo": "",
            "texto_citado": "39 permisos de edificación en Buin, con 807 unidades"}
    mal = {**bien, "texto_citado": "39 permisos de edificación en Buin, con 870 unidades"}
    ok, falla = verificar([bien, mal], registro)
    assert ok.ok and ok.articulo_real == "Permisos 2022 en la comuna"
    assert not falla.ok


def test_prensa_nunca_es_fuente_oficial(buin):
    ficha = Ficha(buin, [], [Hecho("29/05/2026: incendio en Buin — T13.", "2026-05-29", "industrial", "radar")])
    [fuente] = ficha.fuentes()
    assert fuente.fuente_id == "web:1" and not fuente.oficial


# ---------- radar ----------

def test_radar_lee_la_busqueda_web_de_mistral():
    bloques = fx("mistral_web_buin.json")["outputs"][0]["content"]
    hechos = radar.hechos(bloques, "radar")
    assert len(hechos) >= 4 and all(h.referencias for h in hechos)
    friofort = next(h for h in hechos if "Friofort" in h.texto)
    assert friofort.tema == "industrial" and friofort.fecha == "2026-05-29"
    assert friofort.referencias[0].medio == "biobiochile.cl"


def test_radar_activo_solo_con_hallazgo_oficial_o_prensa_reciente(buin):
    datos = recolectar.riesgo(buin)
    hechos = [Hecho("Incendio forestal en Buin.", "2025-01-10", "incendios", "radar"),  # más de 12 meses
              Hecho("Quema ilegal en Buin.", "2026-04-25", "residuos", "radar")]
    temas = {t.id: t for t in radar.evaluar(datos, hechos, HOY)}
    assert temas["inundacion"].activo and temas["residuos"].activo
    assert not temas["incendios"].activo and not temas["relaves"].activo


def test_tema_de_no_confunde_palabras():
    assert radar.tema_de("Ampliación del Proyecto Inmobiliario Los Almendros de Buin") == ""
    assert radar.tema_de("Desborde del río Maipo en Buin") == "inundacion"


# ---------- etapa 1: clasificar ----------

@pytest.mark.parametrize("pregunta,tipo", [
    ("¿Qué van a construir cerca de mi casa?", "que_viene"),
    ("¿Cuánto va a subir el precio de mi casa?", "fuera_de_alcance"),
    ("¿Mi sector se inunda?", "riesgos_y_alertas"),
    ("¿Cuántos pisos pueden hacer al lado?", "que_se_puede_construir"),
])
def test_clasificar_por_reglas(pregunta, tipo):
    assert clasificar.por_reglas(pregunta).tipo == tipo


def test_clasificar_con_ia_valida_el_json(monkeypatch):
    monkeypatch.setattr(llm, "disponible", lambda: True)
    monkeypatch.setattr(llm, "json_chat", lambda *a, **k: {"tipo": "inventado", "perfil": "vivo_aqui",
                                                           "lugar": "Buin", "motivo": "x"})
    c = clasificar.clasificar("¿Qué pasa en Buin?", "", "")
    assert (c.tipo, c.perfil, c.lugar) == ("general", "vivo_aqui", "Buin")
    assert clasificar.clasificar("¿Qué pasa?", "Buin", "construyo").perfil == "construyo"  # el perfil elegido manda


def test_clasificar_sin_ia_usa_reglas(monkeypatch):
    monkeypatch.setattr(llm, "disponible", lambda: True)

    def falla(*a, **k):
        raise ServiceError("mistral", "caído")
    monkeypatch.setattr(llm, "json_chat", falla)
    c = clasificar.clasificar("¿Qué van a construir cerca de mi casa?", "Buin")
    assert c.tipo == "que_viene" and "sin IA" in c.motivo


def test_plan_por_tipo():
    assert plan.pista("riesgos_y_alertas", lugar="x", comuna="Buin", region="RM", ano="2026", ano_anterior="2025") is None
    assert "SEIA" in plan.pista("que_viene", lugar="x", comuna="Buin", region="RM", ano="2026", ano_anterior="2025")
    assert plan.foco("riesgos_y_alertas")[0] == "alertas"


# ---------- de punta a punta ----------

def _mistral_simulado(monkeypatch, explicacion):
    monkeypatch.setattr(llm, "disponible", lambda: True)
    respuestas = iter([{"tipo": "que_viene", "perfil": "vivo_aqui", "lugar": "Buin", "horizonte": "futuro",
                        "motivo": "Quiere saber qué se construirá cerca de su casa."},
                       explicacion, explicacion])  # la segunda es el reintento por citas que no calzan
    monkeypatch.setattr(llm, "json_chat", lambda *a, **k: next(respuestas))
    bloques = fx("mistral_web_buin.json")["outputs"][0]["content"]
    monkeypatch.setattr(llm, "buscar_web", lambda *a, **k: bloques)


def test_investigar_buin_de_punta_a_punta(sin_red, monkeypatch):
    _mistral_simulado(monkeypatch, {
        "respuesta": "Rige el plan metropolitano y en 2022 se aprobaron 870 viviendas.",  # cifra sin cita
        "puntos": [
            {"texto": "Rige el Plan Regulador Metropolitano: zona habitacional mixta.",
             "citas": [{"fuente_id": "ficha:plan_intercomunal", "articulo": "Uso de suelo",
                        "texto_citado": "el lugar está en «Zona Habitacional Mixto». Uso preferente: Habitacional - Mixto"}]},
            {"texto": "En 2022 se aprobaron 870 viviendas.",  # cifra inventada: la cita no calza y el punto se cae
             "citas": [{"fuente_id": "ficha:permisos_comuna", "articulo": "",
                        "texto_citado": "39 permisos de edificación en Buin, con 870 unidades"}]},
        ],
        "no_sabemos": ["Permisos posteriores a 2023."],
        "siguiente_paso": {"accion": "Pedir los permisos", "destinatario": "DOM de Buin", "borrador": "Solicito…"},
        "advertencias": []})
    eventos = list(investigar.investigar("¿Qué van a construir cerca de mi casa?", "Buin", "vivo_aqui", hoy=HOY))
    tipos = [e["evento"] for e in eventos]
    assert tipos[:3] == ["etapa", "clasificacion", "etapa"] and tipos[-2:] == ["respuesta", "fin"]
    assert [e["etapa"] for e in eventos if e["evento"] == "etapa"] == [1, 2, 3, 4]
    fuentes = {e["id"]: e["estado"] for e in eventos if e["evento"] == "fuente" and e["estado"] != "en_curso"}
    assert fuentes["plan_comunal"] == "ok" and fuentes["permisos"] == "ok" and fuentes["radar"] == "ok"
    ficha = next(e for e in eventos if e["evento"] == "ficha")
    assert ficha["foco"][0] == "construccion"
    activos = {t["id"] for t in ficha["radar"] if t["activo"]}
    assert {"inundacion", "relaves", "industrial"} <= activos
    r = next(e for e in eventos if e["evento"] == "respuesta")
    assert len(r["puntos"]) == 1 and r["citas_descartadas"] == 1 and r["reintento"] is True
    assert r["puntos"][0]["citas"][0]["oficial"] is True
    assert r["respuesta"] == r["puntos"][0]["texto"]  # la frase principal con cifras se reemplaza por un punto verificado


def test_fuera_de_alcance_no_investiga(monkeypatch):
    monkeypatch.setattr(llm, "disponible", lambda: False)
    monkeypatch.setattr(recolectar, "geocodificar", lambda *_: pytest.fail("no debía ubicar"))
    eventos = list(investigar.investigar("¿Cuánto va a subir el precio de mi casa?", "Buin"))
    assert [e["evento"] for e in eventos] == ["etapa", "clasificacion", "fuera_de_alcance", "fin"]


def test_la_pregunta_por_el_sol_no_queda_fuera_de_alcance(monkeypatch):
    """La tarjeta «Plaza Ñuñoa» de la portada: la IA la marcaba como pronóstico del tiempo y la cortaba."""
    from hif.zona import clasificar as clasificador
    from hif.zona.tipos import Clasificacion

    class Ubicando(Exception):
        pass
    monkeypatch.setattr(clasificador, "clasificar", lambda pregunta, lugar, *_a, **_k: Clasificacion(
        pregunta, tipo="fuera_de_alcance", lugar=lugar, motivo="Pronóstico del tiempo."))
    monkeypatch.setattr(recolectar, "geocodificar", lambda *_: (_ for _ in ()).throw(Ubicando()))
    eventos = []
    with pytest.raises(Ubicando):  # siguió hasta ubicar el lugar: no se cortó
        for e in investigar.investigar("¿Va a haber sol mañana a las 17:00?", "Plaza Ñuñoa, Ñuñoa"):
            eventos.append(e)
    c = next(e for e in eventos if e["evento"] == "clasificacion")
    assert c["tipo"] == "general" and "fuera_de_alcance" not in [e["evento"] for e in eventos]


def test_una_fuente_caida_no_bota_la_investigacion(sin_red, monkeypatch):
    monkeypatch.setattr(llm, "disponible", lambda: False)

    def relaves_caido(lugar):
        raise ServiceError("sernageomin", "HTTP 503")
    monkeypatch.setattr(recolectar, "RECOLECTORES", tuple(
        recolectar.Recolector(r.id, r.nombre, relaves_caido if r.id == "relaves" else r.funcion)
        for r in recolectar.RECOLECTORES))
    salida = investigar.investigar_todo("¿Qué van a construir?", "Buin")
    assert salida["fuentes"]["relaves"]["estado"] == "error"
    assert salida["ficha"]["errores"][0]["id"] == "relaves" and salida["ficha"]["datos"]
    assert salida["respuesta"]["disponible"] is False  # sin IA: ficha sí, explicación no


def test_sin_llave_la_persona_ve_un_texto_simple_y_el_equipo_el_log(sin_red, monkeypatch, caplog):
    """R7: «Falta MISTRAL_API_KEY en .env» es para el equipo; la persona ve que la ficha trae los datos."""
    monkeypatch.setattr(llm, "disponible", lambda: False)
    with caplog.at_level("WARNING", logger="hif.zona.investigar"):
        salida = investigar.investigar_todo("¿Qué van a construir?", "Buin")
    motivo = salida["respuesta"]["motivo"]
    assert motivo == investigar.SIN_EXPLICACION and "ficha" in motivo
    assert "MISTRAL" not in motivo and ".env" not in motivo
    assert "MISTRAL_API_KEY" in caplog.text


def test_si_falla_el_modelo_la_persona_no_ve_el_error(sin_red, monkeypatch, caplog):
    monkeypatch.setattr(llm, "disponible", lambda: False)

    def caido(*_):
        raise ServiceError("mistral", "HTTP 429")
    monkeypatch.setattr(investigar, "explicar", caido)
    with caplog.at_level("WARNING", logger="hif.zona.investigar"):
        salida = investigar.investigar_todo("¿Qué van a construir?", "Buin")
    assert salida["respuesta"]["motivo"] == investigar.SIN_EXPLICACION
    assert "429" in caplog.text


def test_api_entrega_ndjson(monkeypatch):
    from starlette.testclient import TestClient
    from hif.zona import api
    monkeypatch.setattr(api.investigar, "investigar", lambda p, l, pf, **_: iter([{"evento": "etapa", "etapa": 1},
                                                                             {"evento": "fin", "segundos": 0.1}]))
    cliente = TestClient(api.app)
    r = cliente.post("/api/investigar", json={"lugar": "Buin", "pregunta": "¿Qué viene?"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/x-ndjson")
    assert [json.loads(x)["evento"] for x in r.text.splitlines()] == ["etapa", "fin"]
    assert cliente.post("/api/investigar", json={"lugar": "Buin"}).status_code == 400


def test_noticias_repetidas_se_agrupan():
    from hif.zona.tipos import Referencia
    hechos = [Hecho(f"incendio en Friofort, Buin — medio {i}.", "2026-05-30", "industrial", "radar",
                    [Referencia(f"t{i}", f"https://medio{i}.cl/x", f"medio{i}.cl")]) for i in range(5)]
    hechos.append(Hecho("Quema en Puente Los Morros.", "2026-04-25", "residuos", "radar"))
    agrupados = investigar._agrupar(hechos)
    assert len(agrupados) == 2 and len(agrupados[0].referencias) == 4 and agrupados[0].texto.startswith("Incendio")
