"""Lo que la gente pidió con «Pedir que aprendamos a responderlo» el 8 y 9 de diciembre de 2026. Sin red."""

import pytest

from hif.http import ServiceError
from hif.services import mistral
from hif.zona import clasificar, comunas, llm, publico, ranking_seguridad, referencias
from hif.zona.tipos import Lugar


def respuesta(texto):
    return {"choices": [{"message": {"content": texto}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 3}}


# ---------- la IA en el sitio público, con tope diario ----------

@pytest.fixture
def publico_con_ia(monkeypatch):
    monkeypatch.setenv("ZONA_PUBLICO", "1")
    monkeypatch.setenv("ZONA_PUBLICO_IA", "1")
    monkeypatch.setenv("ZONA_IA_LLAMADAS_DIA", "2")
    monkeypatch.setenv("MISTRAL_API_KEY", "")
    monkeypatch.setenv("GOOGLE_API_KEY", "g-llave")
    monkeypatch.setattr(llm, "_gasto", {"dia": "", "llamadas": 0})
    monkeypatch.setattr(llm, "_esperar", lambda s: None)


def test_sin_la_variable_el_sitio_publico_sigue_sin_ia(publico_con_ia, monkeypatch):
    monkeypatch.delenv("ZONA_PUBLICO_IA")
    assert not llm.disponible()
    with pytest.raises(ServiceError):
        llm.json_chat("s", "u")


def test_con_la_variable_redacta_hasta_el_tope_del_dia(publico_con_ia, monkeypatch):
    monkeypatch.setattr(llm, "_gemini", lambda mensajes, max_tokens: respuesta('{"ok": 1}'))
    assert llm.disponible()
    assert llm.json_chat("s", "u") == {"ok": 1}
    assert llm.json_chat("s", "u") == {"ok": 1}
    assert not llm.disponible()  # se acabaron las 2 del día
    with pytest.raises(ServiceError, match="llamadas a la IA de hoy"):
        llm.json_chat("s", "u")
    assert not llm.busqueda_web_disponible()  # la búsqueda web de Mistral sigue apagada en el sitio público


def test_si_gemini_esta_saturado_redacta_el_segundo_modelo(monkeypatch):
    monkeypatch.delenv("ZONA_PUBLICO", raising=False)
    monkeypatch.setenv("MISTRAL_API_KEY", "")
    monkeypatch.setenv("GOOGLE_API_KEY", "g-llave")
    monkeypatch.setattr(llm, "_esperar", lambda s: None)
    modelos = []

    def gemini(mensajes, max_tokens, modelo=""):
        modelos.append(modelo or llm.MODELO_RESPALDO)
        if not modelo:
            raise ServiceError("gemini", "HTTP 503: overloaded", 503)
        return respuesta('{"ok": 2}')

    monkeypatch.setattr(llm, "_gemini", gemini)
    assert llm.json_chat("s", "u") == {"ok": 2}
    assert modelos[-1] == llm.MODELO_RESPALDO_2 and modelos.count(llm.MODELO_RESPALDO) == llm.REINTENTOS + 1


def test_un_error_de_la_pregunta_no_pasa_al_segundo_modelo(monkeypatch):
    monkeypatch.delenv("ZONA_PUBLICO", raising=False)
    monkeypatch.setenv("MISTRAL_API_KEY", "")
    monkeypatch.setenv("GOOGLE_API_KEY", "g-llave")
    monkeypatch.setattr(mistral, "chat", lambda *a, **k: pytest.fail("sin llave de Mistral"))

    def gemini(mensajes, max_tokens, modelo=""):
        if modelo:
            pytest.fail("un 400 no se arregla con otro modelo")
        raise ServiceError("gemini", "HTTP 400", 400)

    monkeypatch.setattr(llm, "_gemini", gemini)
    with pytest.raises(ServiceError):
        llm.json_chat("s", "u")


# ---------- una calle que se llama como una comuna ----------

@pytest.mark.parametrize("pregunta, lugar", [
    ("dame información del terreno de conejos que está ubicado en alonso de camargo con av padre hurtado en la "
     "comuna de las condes", "Las Condes"),
    ("terreno en Alonso de Camargo y Padre Hurtado, Las Condes", "Las Condes"),
    ("¿Qué se construye en Padre Hurtado?", "Padre Hurtado"),
    ("qué pasa en av padre hurtado", "Padre Hurtado"),  # sin otra comuna, la única que nombra
])
def test_la_comuna_no_es_el_nombre_de_la_calle(pregunta, lugar):
    assert clasificar._lugar_en(pregunta) == lugar


def test_esquina_sin_overpass_con_los_tramos_de_nominatim(monkeypatch):
    # Dos calles en cruz: A de oeste a este, B de sur a norte; se cruzan en (-33.42, -70.54).
    tramos = {"Alonso de Camargo": [[(-33.42, -70.545), (-33.42, -70.535)]],
              "Av. Padre Hurtado": [[(-33.425, -70.54), (-33.415, -70.54)]],
              "Avenida Apoquindo": [[(-33.43, -70.545), (-33.43, -70.535)]]}  # paralela, 1 km al sur
    monkeypatch.setattr(referencias, "_tramos", lambda nombre, comuna, **extra: tramos[nombre])
    lat, lon = referencias._esquina_nominatim("Alonso de Camargo", "Av. Padre Hurtado", "Las Condes")[0]
    assert lat == pytest.approx(-33.42, abs=1e-5) and lon == pytest.approx(-70.54, abs=1e-5)
    assert referencias._esquina_nominatim("Alonso de Camargo", "Avenida Apoquindo", "Las Condes") == []


# ---------- la comuna más segura de una región ----------

@pytest.mark.parametrize("pregunta, region, peor", [
    ("¿Cuál es la comuna más segura de la quinta región?", "05", False),
    ("la comuna más tranquila de la V región", "05", False),
    ("comuna mas peligrosa de la region metropolitana", "13", True),
    ("¿Qué comunas tienen menos delitos en la región del Biobío?", "08", False),
    ("comunas más seguras de la región de O'Higgins", "06", False),
    ("¿Dónde hay menos robos en la RM?", "13", False),
    ("¿Cuáles son las comunas más seguras?", "", False),
])
def test_detecta_la_pregunta_y_la_region(pregunta, region, peor):
    assert ranking_seguridad.detectar(pregunta) == ranking_seguridad.Pedido(region, peor)


@pytest.mark.parametrize("pregunta", ["¿Es segura Concón?", "¿Qué se construye cerca y alcanzan los servicios?",
                                      "¿Hay más edificios en Ñuñoa?"])
def test_lo_demas_no_es_un_ranking(pregunta):
    assert ranking_seguridad.detectar(pregunta) is None


@pytest.mark.skipif(not comunas.disponible(), reason="falta data/comunas/indice.json")
def test_el_ranking_ordena_las_comunas_de_la_region_y_cita_el_cead():
    r = ranking_seguridad.respuesta(ranking_seguridad.Pedido("05", False), Lugar("Concón", comuna="Concón"))
    valpo = [c for c in comunas._indice()["comunas"].values() if c["cut_reg"] == "05"]
    mejor = min(valpo, key=lambda c: c["valores"]["delitos"])
    assert r["disponible"] and r["respuesta"].startswith(f"De las {len(valpo)} comunas de la Región de Valparaíso")
    assert mejor["comuna"] in r["respuesta"]
    assert any(p["texto"].startswith("Concón queda en el lugar") for p in r["puntos"])
    assert all(c["url"].startswith("https://cead.") for p in r["puntos"] for c in p["citas"])
    peor = ranking_seguridad.respuesta(ranking_seguridad.Pedido("05", True))
    assert max(valpo, key=lambda c: c["valores"]["delitos"])["comuna"] in peor["respuesta"]


@pytest.mark.skipif(not comunas.disponible(), reason="falta data/comunas/indice.json")
def test_sin_region_en_la_pregunta_usa_la_del_lugar():
    r = ranking_seguridad.respuesta(ranking_seguridad.Pedido("", False), Lugar("Ñuñoa", comuna="Ñuñoa"))
    assert "Región Metropolitana" in r["respuesta"]
    assert ranking_seguridad.respuesta(ranking_seguridad.Pedido("", False)) is None  # sin lugar ni región


def test_el_tope_de_ia_por_defecto(monkeypatch):
    monkeypatch.delenv("ZONA_IA_LLAMADAS_DIA", raising=False)
    assert publico.tope_ia_dia() == 300
