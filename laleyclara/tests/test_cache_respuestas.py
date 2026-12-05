"""Caché de respuestas por versión de la ley (issue #13) y métricas por fuente (issue #12). Sin red ni modelo."""
import contextlib

import pytest

from core import cache_respuestas, ley_chile, metricas, servicios
from modulos import comun


def _doc(texto="Artículo 1.- Esta ley regula los datos personales.", archivo="ley.pdf", fecha=None):
    from core.citas import normalizar
    doc = {"archivo": archivo, "titulo": "Ley de prueba",
           "fragmentos": [{"articulo": "Artículo 1", "pagina": 1, "texto": texto, "norm": normalizar(texto)}],
           "texto_norm": normalizar(texto)}
    if fecha:
        doc["version_fecha"] = fecha
    return doc


# ---------- clave y versión ----------

def test_la_pregunta_se_normaliza():
    assert cache_respuestas.normalizar_pregunta("¿Qué es un DATO personal?") == "que es un dato personal"
    doc = _doc()
    assert cache_respuestas.clave("explicar", "¿Qué es un dato personal?", doc) == \
        cache_respuestas.clave("explicar", "que es un  dato personal", doc)


def test_si_cambia_el_texto_cambia_la_clave():
    antes, despues = _doc("Artículo 1.- Texto original."), _doc("Artículo 1.- Texto modificado por otra ley.")
    assert cache_respuestas.version(antes) != cache_respuestas.version(despues)
    assert cache_respuestas.clave("explicar", "hola", antes) != cache_respuestas.clave("explicar", "hola", despues)


def test_la_fecha_de_la_fuente_entra_en_la_version():
    assert cache_respuestas.version(_doc(fecha="2026-12-01")).startswith("2026-12-01:")
    assert cache_respuestas.version(_doc(fecha="2026-12-01")) != cache_respuestas.version(_doc(fecha="2022-11-10"))


def test_el_perfil_y_el_modulo_separan_respuestas():
    doc = _doc()
    claves = {cache_respuestas.clave("explicar", "hola", doc, ["Estudiante"]),
              cache_respuestas.clave("explicar", "hola", doc, ["Adulto mayor"]),
              cache_respuestas.clave("comparar", "hola", doc)}
    assert len(claves) == 3


def test_guardar_leer_y_contar_aciertos():
    doc, k = _doc(), cache_respuestas.clave("explicar", "hola", _doc())
    assert cache_respuestas.leer(k) is None
    cache_respuestas.guardar(k, "explicar", "hola", doc, {"respuesta": {"x": 1}, "traza": {}})
    assert cache_respuestas.leer(k) == {"respuesta": {"x": 1}, "traza": {}}
    est = cache_respuestas.estadisticas()
    assert est["guardadas_en_disco"] == 1 and est["aciertos_historicos"] == 1


def test_purgar_borra_solo_las_versiones_viejas():
    vieja, nueva = _doc("Artículo 1.- Texto viejo."), _doc("Artículo 1.- Texto nuevo.")
    for d in (vieja, nueva):
        cache_respuestas.guardar(cache_respuestas.clave("explicar", "hola", d), "explicar", "hola", d, {"respuesta": {}})
    assert cache_respuestas.purgar_versiones_viejas(nueva) == 1
    assert cache_respuestas.leer(cache_respuestas.clave("explicar", "hola", nueva)) is not None


def test_apagado_no_guarda_ni_lee(monkeypatch):
    monkeypatch.setenv("CACHE_RESPUESTAS", "0")
    doc, k = _doc(), cache_respuestas.clave("explicar", "hola", _doc())
    cache_respuestas.guardar(k, "explicar", "hola", doc, {"respuesta": {}})
    assert cache_respuestas.leer(k) is None


# ---------- integrado en ejecutar() ----------

@pytest.fixture
def app(monkeypatch):
    estado = {}
    monkeypatch.setattr(comun.st, "session_state", estado)
    monkeypatch.setattr(comun, "permitir_consulta", lambda: True)
    monkeypatch.setattr(comun, "repetido", lambda firma: False)
    monkeypatch.setattr(comun.st, "spinner", lambda *a, **k: contextlib.nullcontext())
    monkeypatch.setattr(comun.filtro, "revisar_respuesta", lambda r: r)
    monkeypatch.setattr(comun.votos, "traza", lambda: {"modelo": "modelo-original", "version": "v"})
    monkeypatch.setattr(comun.cuenta, "contar_consulta", lambda *a: None)
    return estado


def _explicar_contando(llamadas, frases=True):
    def explicar(pregunta, perfil, doc):
        llamadas.append(pregunta)
        return {"categoria": "dentro_del_documento", "frases": [{"texto": "Sí.", "citas": []}] if frases else []}
    return explicar


def test_la_segunda_vez_no_llama_al_modelo(app):
    llamadas, doc = [], _doc()
    explicar = _explicar_contando(llamadas)
    primera = comun.ejecutar(explicar, "¿Qué es un dato personal?", "Estudiante", doc)
    segunda = comun.ejecutar(explicar, "que es un dato personal", "Estudiante", doc)
    assert llamadas == ["¿Qué es un dato personal?"]
    assert not primera.get("desde_cache") and segunda["desde_cache"] is True
    assert segunda["frases"] == primera["frases"]
    assert segunda["traza"]["modelo"] == "modelo-original"  # el voto apunta al modelo que la generó
    assert segunda["id"] != primera["id"] and segunda["entrada"] == "que es un dato personal"


def test_si_la_ley_cambia_se_vuelve_a_consultar(app):
    llamadas = []
    explicar = _explicar_contando(llamadas)
    comun.ejecutar(explicar, "hola", None, _doc("Artículo 1.- Versión de 2022."))
    comun.ejecutar(explicar, "hola", None, _doc("Artículo 1.- Versión de 2026, modificada."))
    assert llamadas == ["hola", "hola"]


def test_otro_perfil_es_otra_consulta(app):
    llamadas, doc = [], _doc()
    explicar = _explicar_contando(llamadas)
    comun.ejecutar(explicar, "hola", "Estudiante", doc)
    comun.ejecutar(explicar, "hola", "Adulto mayor", doc)
    assert len(llamadas) == 2


def test_no_guarda_respuestas_sin_citas_comprobadas_ni_bloqueadas(app):
    llamadas, doc = [], _doc()
    explicar = _explicar_contando(llamadas, frases=False)
    comun.ejecutar(explicar, "hola", None, doc)
    comun.ejecutar(explicar, "hola", None, doc)
    assert len(llamadas) == 2
    assert not comun.vale_guardar({"categoria": "opinion", "bloqueada": "salida"})
    assert comun.vale_guardar({"categoria": comun.filtro.FUERA})


def test_ejecutar_deja_metricas_del_modelo_y_del_cache(app):
    llamadas, doc = [], _doc()
    explicar = _explicar_contando(llamadas)
    comun.ejecutar(explicar, "hola", None, doc)
    comun.ejecutar(explicar, "hola", None, doc)
    fuentes = [(r["fuente"], r.get("acierto")) for r in metricas.leer()]
    assert fuentes == [("modelo", None), ("cache", True)]
    assert all("hola" not in str(r) for r in metricas.leer())  # nunca guarda el texto de la persona


# ---------- métricas ----------

def test_medir_registra_errores_y_resumen():
    with metricas.medir("croma", "norma", creditos=1):
        pass
    with pytest.raises(ValueError), metricas.medir("croma", "norma", creditos=1):
        raise ValueError
    fila = metricas.resumen(metricas.leer())[0]
    assert fila["llamadas"] == 2 and fila["error_pct"] == 50.0 and fila["creditos"] == 1
    assert fila["p50_ms"] is not None


def test_croma_deja_metricas_y_la_fecha_de_version(monkeypatch):
    monkeypatch.setattr(servicios, "disponible", lambda s: s == "croma")
    norma = {"norm_id": "1", "name": "Ley 1", "title": "PRUEBA", "current_version_date": "2026-12-01",
             "has_more": False, "next_offset": None,
             "articles": [{"kind": "Artículo", "name": "1", "text": "Texto de la ley de prueba."}]}
    monkeypatch.setattr(servicios.mcp, "croma_law", lambda *a, **k: {"norm": norma})
    doc = ley_chile.cargar("croma:1")
    assert doc["version_fecha"] == "2026-12-01"
    assert [(r["fuente"], r["operacion"], r["creditos"]) for r in metricas.leer()] == [("croma", "norma", 1)]
