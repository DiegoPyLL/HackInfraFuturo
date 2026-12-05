"""Pruebas de interfaz con AppTest. No llaman a la IA: solo renderizan la app."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app.py"


def _app():
    return AppTest.from_file(str(APP), default_timeout=60).run()


def test_aviso_de_inteligencia_artificial_visible():
    at = _app()
    assert not at.exception
    textos = [i.value for i in at.info]
    assert any("usa inteligencia artificial" in t and "Puede equivocarse" in t for t in textos)


def test_aviso_de_datos_personales_visible(monkeypatch):
    monkeypatch.setattr("core.llm.soporta_imagenes", lambda: True)
    at = _app()
    assert not at.exception
    textos = [w.value for w in at.warning]
    assert any("datos personales" in t and "proveedor" in t and "IA" in t for t in textos)


def test_sin_modelo_que_lea_imagenes_no_se_ofrecen_capturas(monkeypatch):
    """Menos es más: si no se puede leer una captura, no se muestra el bloque ni su aviso."""
    monkeypatch.setattr("core.llm.soporta_imagenes", lambda: False)
    at = _app()
    assert not at.exception
    assert not at.get("file_uploader")
    assert not any("datos personales" in w.value and "IA" in w.value for w in at.warning)


def test_camara_solo_se_monta_al_activarla(monkeypatch):
    monkeypatch.setattr("core.llm.soporta_imagenes", lambda: True)
    at = _app()
    assert not at.exception
    assert len(at.get("camera_input")) == 0

    at.button(key="ver_activar_camara").click().run()
    assert not at.exception
    assert len(at.get("camera_input")) == 1
    assert at.button(key="ver_cerrar_camara") is not None

    at.button(key="ver_cerrar_camara").click().run()
    assert not at.exception
    assert len(at.get("camera_input")) == 0
    assert at.button(key="ver_activar_camara") is not None


def _botones_faq(at):
    return [b for b in at.button if (b.key or "").startswith("fc-faq-")]


def test_dudas_comunes_se_ven_en_explicame_y_se_abren():
    """El contenido existía y la pantalla no lo llamaba, y ninguna prueba lo notaba: esta sí."""
    at = _app()
    assert not at.exception
    assert any("Las eligió el equipo" in c.value for c in at.caption)
    botones = _botones_faq(at)
    assert botones, "Explícame debe mostrar las dudas comunes de la Ley 21.801"

    botones[0].click().run()
    assert not at.exception
    assert any("revisada por una persona del equipo" in c.value for c in at.caption)


def test_documento_sin_dudas_revisadas_no_muestra_la_seccion(monkeypatch):
    monkeypatch.setattr("modulos.faq.publicables", lambda doc: [])
    at = _app()
    assert not at.exception
    assert not _botones_faq(at)
    assert not any("Las eligió el equipo" in c.value for c in at.caption)
