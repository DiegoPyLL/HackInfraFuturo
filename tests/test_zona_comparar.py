"""Reporte conjunto: el resumen comparativo de varios lugares (hif/zona/comparar.py) y su ruta. Sin red."""

import pytest
from starlette.testclient import TestClient

from hif.http import ServiceError
from hif.services import mistral
from hif.zona import api, comparar, llm


def _lugar(nombre, en_tramite=None, sancionados=None, **extra):
    return {"nombre": nombre, "pregunta": "¿Qué proyectos vienen a mi zona?",
            "respuesta": f"En {nombre} hay proyectos en evaluación ambiental.",
            "metricas": {"en_tramite": en_tramite, "sancionados": sancionados, "datos_oficiales": 14},
            "puntos": [f"Un proyecto minero en {nombre}."], "hallazgos": [], "accion": "Escribir a la SEREMI", **extra}


LUGARES = [_lugar("Temuco", 12, 1), _lugar("Copiapó", 1234, None), _lugar("Vallenar")]


@pytest.fixture
def con_ia(monkeypatch):
    monkeypatch.setattr(llm, "disponible", lambda: True)


def test_sin_ia_arma_el_resumen_con_las_cifras_tal_cual(monkeypatch):
    monkeypatch.setattr(llm, "disponible", lambda: False)
    r = comparar.comparar(comparar.normalizar({"lugares": LUGARES}))
    assert r["con_ia"] is False and "MISTRAL_API_KEY" in r["motivo"]
    assert all(n in r["resumen"] for n in ("Temuco", "Copiapó", "Vallenar"))
    assert "Temuco, 12" in r["resumen"] and "Copiapó, 1.234" in r["resumen"]
    assert "sin dato en Vallenar" in r["resumen"]  # sin dato no es cero
    assert comparar.numeros(r["resumen"]) <= comparar.numeros(str(LUGARES)) | {"3"}


def test_un_numero_inventado_por_la_ia_descarta_el_resumen(con_ia, monkeypatch):
    monkeypatch.setattr(llm, "json_chat", lambda *a, **k: {
        "resumen": "Copiapó tiene 1.222 proyectos más que Temuco."})  # una resta: no está en los datos
    r = comparar.comparar(comparar.normalizar({"lugares": LUGARES}))
    assert r["con_ia"] is False and "cifras que no están" in r["motivo"]
    assert "1.222" not in r["resumen"]


def test_un_resumen_con_cifras_de_los_datos_pasa(con_ia, monkeypatch):
    texto = ("Copiapó tiene 1.234 proyectos en trámite y Temuco, 12. En Vallenar no hay cifras del SEIA. "
             "En los 3 lugares conviene escribir a la SEREMI.")
    monkeypatch.setattr(llm, "json_chat", lambda *a, **k: {"resumen": texto})
    r = comparar.comparar(comparar.normalizar({"lugares": LUGARES}))
    assert r == {"resumen": texto, "con_ia": True}


def test_si_la_ia_falla_queda_la_plantilla(con_ia, monkeypatch):
    def falla(*a, **k):
        raise ServiceError("mistral", "caído", 503)
    monkeypatch.setattr(llm, "json_chat", falla)
    r = comparar.comparar(comparar.normalizar({"lugares": LUGARES[:2]}))
    assert r["con_ia"] is False and r["resumen"].startswith("Revisamos 2 lugares: Temuco y Copiapó.")


def test_la_entrada_se_acota():
    largo = _lugar("Temuco" * 50, puntos=["x" * 900] * 9)
    limpios = comparar.normalizar({"lugares": [largo, _lugar("Copiapó"), {"sin": "nombre"}, "texto"]})
    assert len(limpios) == 2  # lo que no trae nombre se descarta
    assert len(limpios[0]["nombre"]) <= 120 and len(limpios[0]["puntos"]) == comparar.MAX_LISTA
    assert all(len(p) <= comparar.MAX_TEXTO for p in limpios[0]["puntos"])
    assert limpios[1]["metricas"]["aprobados"] is None


def test_ruta_comparar(monkeypatch):
    monkeypatch.setattr(llm, "disponible", lambda: False)
    c = TestClient(api.app)
    r = c.post("/api/comparar", json={"lugares": LUGARES})
    assert r.status_code == 200 and r.json()["con_ia"] is False
    assert c.post("/api/comparar", json={"lugares": LUGARES[:1]}).status_code == 400
    assert c.post("/api/comparar", json={"lugares": [_lugar(f"L{i}") for i in range(7)]}).status_code == 400
    assert c.post("/api/comparar", content=b"no es json").status_code == 400


def test_mistral_reintenta_ante_el_limite_de_velocidad(monkeypatch):
    esperas: list[float] = []
    respuestas = iter([ServiceError("mistral", "HTTP 429", 429), ServiceError("mistral", "HTTP 503", 503),
                       {"choices": [{"message": {"content": '{"ok": true}'}, "finish_reason": "stop"}]}])

    def chat(*a, **k):
        r = next(respuestas)
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(mistral, "chat", chat)
    monkeypatch.setattr(llm, "_esperar", esperas.append)
    assert llm.json_chat("sistema", "usuario") == {"ok": True}
    assert len(esperas) == 2 and esperas[0] < esperas[1]  # espera exponencial


def test_mistral_no_reintenta_un_error_que_no_es_pasajero(monkeypatch):
    llamadas = []

    def chat(*a, **k):
        llamadas.append(1)
        raise ServiceError("mistral", "HTTP 401", 401)
    monkeypatch.setattr(mistral, "chat", chat)
    monkeypatch.setattr(llm, "_esperar", lambda s: None)
    with pytest.raises(ServiceError):
        llm.json_chat("sistema", "usuario")
    assert len(llamadas) == 1
