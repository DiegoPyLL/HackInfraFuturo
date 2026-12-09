"""Modo público (hif/zona/publico.py): solo lo precargado, sin servicios pagados y con tope por IP."""

from __future__ import annotations

import pytest
from starlette.testclient import TestClient

from hif.zona import api, investigar, llm, paginas, publico, recolectar, voz
from hif.zona.tipos import Lugar


@pytest.fixture
def con_llaves(monkeypatch):
    """Como si el servidor tuviera todas las llaves pagadas en el entorno."""
    for nombre in ("MISTRAL_API_KEY", "FIRECRAWL_API_KEY", "ELEVENLABS_API_KEY", "ELEVENLABS_AGENT_ID"):
        monkeypatch.setenv(nombre, "llave-de-prueba")
    monkeypatch.delenv("ZONA_FIRECRAWL", raising=False)


@pytest.fixture
def modo_publico(monkeypatch):
    monkeypatch.setenv("ZONA_PUBLICO", "1")
    publico.reiniciar()
    yield
    publico.reiniciar()


def test_sin_la_variable_el_modo_esta_apagado(monkeypatch):
    monkeypatch.delenv("ZONA_PUBLICO", raising=False)
    assert publico.activo() is False


def test_en_modo_publico_no_hay_servicios_pagados_aunque_esten_las_llaves(con_llaves, modo_publico):
    assert not llm.disponible()
    assert not paginas.disponible()
    assert not voz.disponible() and not voz.puede_narrar()


def test_sin_modo_publico_las_llaves_encienden_los_servicios(con_llaves, monkeypatch):
    monkeypatch.delenv("ZONA_PUBLICO", raising=False)
    assert llm.disponible() and paginas.disponible() and voz.disponible() and voz.puede_narrar()


def test_un_lugar_sin_precarga_pide_otro_y_no_investiga(modo_publico, solo_precargas_base, monkeypatch):
    # Punta Arenas queda lejos de las precargas de la demo (fixture solo_precargas_base)
    monkeypatch.setattr(recolectar, "geocodificar",
                        lambda *_: Lugar("Punta Arenas", -53.16, -70.91, "Punta Arenas", alcance="comuna"))
    monkeypatch.setattr(recolectar, "RECOLECTORES", ())
    eventos = list(investigar.investigar("¿Qué van a construir?", "Punta Arenas", "vivo_aqui"))
    assert [e["evento"] for e in eventos][-2:] == ["aclaracion", "fin"]
    aclaracion = eventos[-2]
    assert aclaracion["campo"] == "lugar" and aclaracion["bloquea"] is True
    assert aclaracion["pregunta"] == publico.FUERA_DE_PRECARGAS and aclaracion["opciones"]
    assert not any(e["evento"] in ("lugar", "ficha") for e in eventos)


def test_un_lugar_precargado_si_se_investiga(modo_publico, monkeypatch):
    monkeypatch.setattr(recolectar, "geocodificar",
                        lambda *_: Lugar("Calbuco", -41.77, -73.13, "Calbuco", alcance="comuna"))
    monkeypatch.setattr(recolectar, "RECOLECTORES", ())
    eventos = list(investigar.investigar("¿Qué proyectos vienen al mar?", "Calbuco", "trabajo_aqui"))
    tipos = [e["evento"] for e in eventos]
    assert "ficha" in tipos and tipos[-1] == "fin"
    respuesta = next(e for e in eventos if e["evento"] == "respuesta")
    assert respuesta["disponible"] is False  # sin IA en el sitio público: ficha sí, explicación no


def test_tope_por_ip(modo_publico, monkeypatch):
    monkeypatch.setenv("ZONA_TOPE_IP", "2")
    assert publico.permitir("1.1.1.1", 0) and publico.permitir("1.1.1.1", 1)
    assert not publico.permitir("1.1.1.1", 2)
    assert publico.permitir("2.2.2.2", 2)  # otra IP tiene su propio cupo
    assert publico.permitir("1.1.1.1", 2 + publico.VENTANA_S)  # pasada la ventana, vuelve el cupo


def test_api_responde_429_al_pasar_el_tope(modo_publico, monkeypatch):
    monkeypatch.setenv("ZONA_TOPE_IP", "1")
    monkeypatch.setattr(api.investigar, "investigar", lambda *a, **k: iter([{"evento": "fin", "segundos": 0}]))
    cliente = TestClient(api.app)
    cabecera = {"x-forwarded-for": "9.9.9.9, 10.0.0.1"}
    assert cliente.post("/api/investigar", json={"pregunta": "¿Qué viene?", "lugar": "Calbuco"},
                        headers=cabecera).status_code == 200
    r = cliente.post("/api/investigar", json={"pregunta": "¿Qué viene?", "lugar": "Calbuco"}, headers=cabecera)
    assert r.status_code == 429 and r.json()["error"] == publico.DEMASIADAS


def test_api_no_guarda_mensajes_ni_hallazgos(modo_publico, monkeypatch):
    from hif import calle
    monkeypatch.setattr(calle, "procesar_reporte", lambda **_: pytest.fail("no debía guardar"))
    cliente = TestClient(api.app)
    assert cliente.post("/api/mensaje", json={"texto": "hola vecinos"}).status_code == 403
    h = cliente.post("/api/hallazgo", json={"tipo": "basural", "descripcion": "microbasural en la esquina",
                                            "guardar": True}).json()
    assert h["error_guardar"] == publico.SIN_GUARDAR and "guardado" not in h


def test_salud_dice_si_es_publico(modo_publico):
    assert TestClient(api.app).get("/api/salud").json()["publico"] is True


def test_titulares_personas_naturales_salen_sin_nombre():
    datos = {"proyectos": [{"titular": "SOTO GALLARDO, VICTOR ANSELMO", "nombre": "Centro de cultivo"},
                           {"titular": "GRANJA MARINA CHAUQUEAR LTDA."},
                           {"properties": {"TITULAR": "Sindicato Río La Máquina"}}]}
    limpio = publico.anonimizar(datos)
    assert limpio["proyectos"][0] == {"titular": "titular persona natural", "nombre": "Centro de cultivo"}
    assert limpio["proyectos"][1]["titular"] == "GRANJA MARINA CHAUQUEAR LTDA."
    assert limpio["proyectos"][2]["properties"]["TITULAR"] == "Sindicato Río La Máquina"
    assert datos["proyectos"][0]["titular"] == "SOTO GALLARDO, VICTOR ANSELMO"  # no toca el original


def test_api_publica_no_entrega_nombres_de_personas(modo_publico, monkeypatch):
    monkeypatch.setattr(api.investigar, "investigar", lambda *a, **k: iter([
        {"evento": "proyectos", "items": [{"titular": "HUANEL VARGAS, MARIA HORTENSIA"}]}]))
    r = TestClient(api.app).post("/api/investigar", json={"pregunta": "¿Qué viene?", "lugar": "Calbuco"})
    assert "HUANEL" not in r.text and "titular persona natural" in r.text


# ---------- la voz en el sitio público: solo si se enciende, y con topes diarios ----------

@pytest.fixture
def voz_publica(con_llaves, modo_publico, monkeypatch):
    monkeypatch.setenv("ZONA_PUBLICO_VOZ", "1")
    voz._gasto.update(dia="", sesiones=0, caracteres=0)
    monkeypatch.setattr(voz, "sesion", lambda: "wss://api.elevenlabs.io/v1/convai/conversation?firmada")
    monkeypatch.setattr(voz, "narrar", lambda frases: b"mp3")
    yield
    voz._gasto.update(dia="", sesiones=0, caracteres=0)


def test_la_voz_del_sitio_publico_se_enciende_con_su_variable(voz_publica):
    assert voz.disponible() and voz.puede_narrar()
    assert not llm.disponible() and not paginas.disponible()  # lo demás pagado sigue apagado
    salud = TestClient(api.app).get("/api/salud").json()
    assert salud["voz"] is True and salud["narrar"] is True
    assert salud["narrar_solo"] is False  # en el sitio público el reporte no se lee solo: gastaría el cupo


def test_las_conversaciones_con_ania_tienen_tope_diario(voz_publica, monkeypatch):
    monkeypatch.setenv("ZONA_VOZ_SESIONES_DIA", "2")
    c = TestClient(api.app)
    assert [c.get("/api/voz/sesion").status_code for _ in range(3)] == [200, 200, 503]
    assert not voz.disponible()  # se acabó el cupo: la pantalla ya no ofrece a AnIA
    assert "apagada hasta mañana" in c.get("/api/voz/sesion").json()["error"]
    voz._gasto["dia"] = "2020-01-01"  # al otro día vuelve
    assert voz.disponible()


def test_escuchar_tiene_tope_diario_de_caracteres(voz_publica, monkeypatch):
    monkeypatch.setenv("ZONA_VOZ_CARACTERES_DIA", "100")
    c = TestClient(api.app)
    frase = {"frases": [{"texto": "En Calbuco hay 27 proyectos en trámite y 6 sancionados.", "tono": "calma"}]}
    primera, segunda = c.post("/api/voz/leer", json=frase), c.post("/api/voz/leer", json=frase)
    assert primera.status_code == 200 and primera.content == b"mp3"
    assert segunda.status_code == 503  # dos lecturas pasan de los 100 caracteres del día


def test_fuera_del_sitio_publico_la_voz_no_tiene_tope(con_llaves, monkeypatch):
    monkeypatch.delenv("ZONA_PUBLICO", raising=False)
    monkeypatch.setenv("ZONA_VOZ_SESIONES_DIA", "0")
    assert voz.disponible() and voz.cobrar_sesion() and voz.cobrar_caracteres(10_000)
    assert TestClient(api.app).get("/api/salud").json()["narrar_solo"] is True


# ---------- sin créditos en ElevenLabs, la voz se apaga sola ----------

def test_sin_creditos_la_voz_se_apaga_y_con_creditos_vuelve(con_llaves, monkeypatch):
    from hif.services import elevenlabs
    monkeypatch.undo()  # quita el reemplazo de conftest (voz.con_saldo): aquí se prueba la función real
    for nombre in ("ELEVENLABS_API_KEY", "ELEVENLABS_AGENT_ID"):
        monkeypatch.setenv(nombre, "llave-de-prueba")
    monkeypatch.delenv("ZONA_PUBLICO", raising=False)
    cuenta = {"character_count": 10_000, "character_limit": 10_000}
    monkeypatch.setattr(elevenlabs, "subscription", lambda: cuenta)
    voz._saldo.update(cuando=0.0, queda=True)
    assert not voz.con_saldo() and not voz.disponible() and not voz.puede_narrar()  # 10.000 de 10.000: agotado
    cuenta["character_count"] = 2_000
    assert not voz.con_saldo()  # la respuesta se recuerda 10 minutos: no se pregunta en cada consulta
    voz._saldo.update(cuando=0.0)
    assert voz.con_saldo() and voz.disponible() and voz.puede_narrar()
    voz._saldo.update(cuando=0.0, queda=True)


def test_si_elevenlabs_no_dice_el_saldo_la_voz_no_se_apaga(con_llaves, monkeypatch):
    from hif.services import elevenlabs
    monkeypatch.undo()
    for nombre in ("ELEVENLABS_API_KEY", "ELEVENLABS_AGENT_ID"):
        monkeypatch.setenv(nombre, "llave-de-prueba")
    monkeypatch.delenv("ZONA_PUBLICO", raising=False)

    def caida():
        raise RuntimeError("sin red")

    monkeypatch.setattr(elevenlabs, "subscription", caida)
    voz._saldo.update(cuando=0.0, queda=True)
    assert voz.con_saldo() and voz.disponible()
    voz._saldo.update(cuando=0.0, queda=True)


def test_el_enlace_para_donar_sale_de_su_variable_y_solo_si_es_https(monkeypatch):
    c = TestClient(api.app)
    monkeypatch.delenv("BARRIOSCOPIO_DONAR_URL", raising=False)
    assert c.get("/api/salud").json()["donar"] == ""
    monkeypatch.setenv("BARRIOSCOPIO_DONAR_URL", "javascript:alert(1)")
    assert c.get("/api/salud").json()["donar"] == ""
    monkeypatch.setenv("BARRIOSCOPIO_DONAR_URL", "https://ejemplo.cl/donar")
    assert c.get("/api/salud").json()["donar"] == "https://ejemplo.cl/donar"
