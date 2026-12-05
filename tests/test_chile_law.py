"""Servidor MCP chile-law y la capa hif/normativa: resolver normas, transitorios relacionados, verificación con pasaje
cercano, historial desde notas, presupuesto y tope por IP. Sin red: Croma se simula."""
import asyncio
import json

import pytest

from hif import mcp, servidor_mcp
from hif.normativa import fuentes, presupuesto, verificacion

LEY_21561 = {  # forma real de leychile_norm (Ley 21.561, 5-dic-2026), recortada
    "norm_id": "1191554", "name": "Ley 21561", "title": "MODIFICA EL CÓDIGO DEL TRABAJO CON EL OBJETO DE REDUCIR LA JORNADA LABORAL",
    "current_version_date": "2025-07-11", "has_more": False, "next_offset": None, "repealed": False,
    "official_url": "https://www.bcn.cl/leychile/navegar?idNorma=1191554",
    "articles": [
        {"kind": "Artículo", "name": "1", "text": "Introdúcense las siguientes modificaciones en el Código del Trabajo.",
         "transitory": False},
        {"kind": "Artículo", "name": "PRIMERO", "transitory": True, "version_date": "2025-07-11",
         "text": "Artículo primero.- Las normas relativas a la reducción de jornada de trabajo se implementarán de forma "
                 "gradual: la regulación referida al inciso primero del artículo 22 se reducirá a cuarenta y cuatro "
                 "horas al primer año; cuarenta y dos horas al tercer año y cuarenta horas al quinto año."},
        {"kind": "Artículo", "name": "QUINTO", "transitory": True,
         "text": "Artículo quinto.- El reglamento al que se refiere el artículo 38 del Código del Trabajo deberá dictarse."},
    ],
}


@pytest.fixture(autouse=True)
def aislado(monkeypatch, tmp_path):
    fuentes.limpiar_cache()
    monkeypatch.setenv("MCP_PRESUPUESTO_ARCHIVO", str(tmp_path / "presupuesto.json"))
    monkeypatch.setattr(mcp, "disponible", lambda s: s == "croma")
    leyes = {"Ley 21561": LEY_21561, "1191554": LEY_21561}
    monkeypatch.setattr(mcp, "croma_law", lambda ley, offset=0, limit=500: {"norm": leyes.get(ley)})
    yield
    fuentes.limpiar_cache()


def test_clave_de_ley():
    assert fuentes.clave_ley("Ley 21.561") == "Ley 21561" == fuentes.clave_ley("21561") == fuentes.clave_ley("ley n° 21561")
    assert fuentes.clave_ley("1191554") == "1191554"
    assert fuentes.clave_ley("Código del Trabajo") == "Código del Trabajo"


def test_resolver_precargada_y_croma():
    codigo = fuentes.resolver("codigo del trabajo")
    assert codigo.origen == "precargada" and codigo.norm_id == "207436" and codigo.version_fecha is None
    assert "no trae fecha de versión" in codigo.advertencias[0].lower()
    ley = fuentes.resolver("Ley 21.561")
    assert ley.origen == "croma" and ley.version_fecha == "2025-07-11"
    assert [a.articulo for a in ley.articulos] == ["Artículo 1", "Artículo primero transitorio", "Artículo quinto transitorio"]
    assert fuentes.resolver("Ley 99999") is None


def test_transitorios_que_graduan_el_articulo_22():
    codigo = fuentes.resolver("Código del Trabajo")
    art22 = fuentes.articulo(codigo, "22")
    # precalculados en el índice (scripts/precargar_transitorios.py): sin llamadas a Croma
    guardados = fuentes.transitorios_relacionados(codigo, art22)
    assert ("Ley 21.561", "Artículo primero transitorio") in [(r["ley"], r["articulo"]) for r in guardados]
    assert "cuarenta y dos horas al tercer año" in next(r for r in guardados if "primero" in r["articulo"])["texto"]
    # calculados en vivo (Croma simulado) cuando el índice no los trae
    from dataclasses import replace
    vivo = fuentes.transitorios_relacionados(codigo, replace(art22, transitorios=None))
    assert [(r["ley"], r["articulo"]) for r in vivo] == [("Ley 21.561", "Artículo primero transitorio")]
    assert fuentes.transitorios_relacionados(codigo, replace(fuentes.articulo(codigo, "1"), transitorios=None)) == []


def test_verify_citation_ok_con_transitorios_y_falla_con_pasaje_cercano():
    ok = servidor_mcp.verify_citation("Código del Trabajo", "Artículo 22",
                                      "La duración de la jornada ordinaria de trabajo no excederá de cuarenta horas semanales")
    assert ok["ok"] and ok["source"] == "precargada" and ok["related_transitory_provisions"]
    assert any("21.561" in w for w in ok["warnings"])
    malo = servidor_mcp.verify_citation("Código del Trabajo", "22", "no excederá de cuarenta y cinco horas semanales")
    assert not malo["ok"]
    assert malo["closest_official_passage"]["articulo"] == "Artículo 22"
    assert "cuarenta horas semanales" in malo["closest_official_passage"]["pasaje"]
    otro = servidor_mcp.verify_citation("Código del Trabajo", "30", "Los trabajadores con más de un año de servicio tendrán derecho a un feriado anual")
    assert not otro["ok"] and "Artículo 67" in otro["reason"]


def test_pasaje_cercano_no_sugiere_basura():
    codigo = fuentes.resolver("Código del Trabajo")
    assert verificacion.pasaje_cercano(codigo, "zzz qqq texto absolutamente inventado sin relación alguna xyz") is None


def test_read_articulo_y_errores():
    r = servidor_mcp.chile_law_read("Código del Trabajo", article="22")
    a = r["articles"][0]
    assert a["article"] == "Artículo 22" and a["amended_by"] and a["related_transitory_provisions"]
    assert any("puede no regir todavía" in w for w in r["warnings"])
    assert servidor_mcp.chile_law_read("Código del Trabajo", article="999")["error"]["code"] == "article_not_found"
    assert servidor_mcp.chile_law_read("Ley 99999")["error"]["code"] == "law_not_found"
    pagina = servidor_mcp.chile_law_read("Ley 21561", limit=2)
    assert len(pagina["articles"]) == 2 and pagina["next_offset"] == 2 and pagina["version_date"] == "2025-07-11"


def test_historial_del_codigo_desde_notas_al_margen():
    h = servidor_mcp.chile_law_history("Código del Trabajo")
    leyes = {c["law"]: c for c in h["changes"]}
    assert "Artículo 22" in leyes["Ley 21.561"]["articles"] and leyes["Ley 21.561"]["published"] == "2023-04-26"
    fechas = [c["published"] for c in h["changes"] if c["published"]]
    assert fechas == sorted(fechas, reverse=True)
    v = servidor_mcp.chile_law_current_version("Código del Trabajo", since="2023-01-01")
    assert v["changed_since"] and v["latest_amendment_published"] >= "2023-04-26"


def test_presupuesto_corta_con_error_estructurado(monkeypatch):
    monkeypatch.setenv("MCP_TOPE_CREDITOS", "2")
    mcp.llamadas["croma:leychile_norm"] += 0
    antes = dict(mcp.llamadas)
    with presupuesto.Gasto():
        mcp.llamadas["croma:leychile_norm"] += 2  # dos lecturas de Croma
    assert presupuesto.estado()["creditos"] == 2
    r = servidor_mcp.chile_law_read("Código del Trabajo", article="1")
    assert r["error"]["code"] == "budget_exceeded" and "resets_at" in r["error"] and r["error"]["mensaje"]
    mcp.llamadas.clear()
    mcp.llamadas.update(antes)


def test_extractor_cuesta_diez_creditos():
    antes = dict(mcp.llamadas)
    with presupuesto.Gasto():
        mcp.llamadas["croma:extract_markdown"] += 1
    assert presupuesto.estado()["creditos"] == 10
    mcp.llamadas.clear()
    mcp.llamadas.update(antes)


def test_fuente_caida_no_bota_el_servidor(monkeypatch):
    def caida(*a, **k):
        raise mcp.ServiceError("croma", "timeout")
    monkeypatch.setattr(mcp, "croma_laws_search", caida)
    assert servidor_mcp.chile_law_search(number="21561")["error"]["code"] == "source_unavailable"


def test_tope_por_ip_responde_429():
    llamadas = []

    async def app(scope, receive, send):
        llamadas.append(scope["path"])
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    tope = presupuesto.TopePorIP(app, por_hora=2)
    respuestas = []

    async def send(m):
        if m["type"] == "http.response.start":
            respuestas.append(m["status"])

    async def pedir(ip):
        scope = {"type": "http", "path": "/mcp", "headers": [(b"x-forwarded-for", ip.encode())], "client": ("1.1.1.1", 1)}
        await tope(scope, None, send)

    async def todo():
        for _ in range(3):
            await pedir("200.1.1.1")
        await pedir("200.2.2.2")  # otra IP no se ve afectada

    asyncio.run(todo())
    assert respuestas == [200, 200, 429, 200] and len(llamadas) == 3


def test_ask_registra_el_gasto_en_usd(monkeypatch):
    class R:
        def a_dict(self):
            return {"respuesta": "42 horas", "citas": [], "costo_usd": 0.12, "pasos": []}
    monkeypatch.setattr(servidor_mcp.agente, "consultar", lambda q, modos: R())
    r = servidor_mcp.ask_chile_law("¿Cuántas horas es mi jornada?")
    assert r["respuesta"] == "42 horas" and "_costo_usd" not in r
    assert presupuesto.estado()["usd"] == 0.12
    json.dumps(r)  # serializable
