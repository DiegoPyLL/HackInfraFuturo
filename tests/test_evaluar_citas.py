"""scripts/evaluar_citas.py con un Claude simulado: loop de herramientas, clasificación de citas e informe. Sin red."""
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from hif import mcp
from hif.normativa import fuentes

RAIZ = Path(__file__).resolve().parents[1]
REAL = "La duración de la jornada ordinaria de trabajo no excederá de cuarenta horas semanales"


@pytest.fixture(scope="module")
def ev():
    spec = importlib.util.spec_from_file_location("evaluar_citas", RAIZ / "scripts" / "evaluar_citas.py")
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = modulo  # las dataclasses con anotaciones diferidas buscan su módulo aquí
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture(autouse=True)
def sin_red(monkeypatch, tmp_path):
    fuentes.limpiar_cache()
    monkeypatch.setattr(mcp, "disponible", lambda s: False)  # solo normas precargadas: nada sale a Croma
    monkeypatch.setenv("MCP_PRESUPUESTO_ARCHIVO", str(tmp_path / "p.json"))


def _texto(datos):
    return NS(type="text", text=json.dumps(datos, ensure_ascii=False))


def _r(contenido, stop="end_turn"):
    return NS(content=contenido, stop_reason=stop,
              usage=NS(input_tokens=1000, output_tokens=200, cache_creation_input_tokens=0, cache_read_input_tokens=500))


class Cliente:
    """Devuelve las respuestas en orden y guarda cada request."""

    def __init__(self, respuestas):
        self.respuestas, self.pedidos = list(respuestas), []
        self.beta = NS(messages=NS(create=self._create))

    def _create(self, **kw):
        self.pedidos.append(kw)
        return self.respuestas.pop(0)


def test_solo_una_llamada_con_formato_y_sin_herramientas(ev):
    final = _texto({"respuesta": "Son 45 horas.", "citas": [
        {"ley": "Código del Trabajo", "articulo": "Artículo 22", "texto": "la jornada no podrá exceder de cuarenta y cinco horas semanales en ningún caso"}]})
    cliente = Cliente([_r([NS(type="thinking", thinking=""), final])])
    c = ev.responder(cliente, "¿Cuántas horas?", "solo", "jornada")
    assert c.respuesta == "Son 45 horas." and len(c.citas) == 1 and not c.error
    pedido = cliente.pedidos[0]
    assert "tools" not in pedido and pedido["output_config"]["format"]["type"] == "json_schema"
    assert pedido["model"] == "claude-opus-5-5" and pedido["thinking"] == {"type": "adaptive"}
    assert "tool_choice" not in pedido  # forzar herramienta da 400 en este modelo
    assert c.input_tokens == 1000 and c.costo_usd > 0


def test_chile_law_ejecuta_herramientas_y_devuelve_los_resultados(ev):
    uso = NS(type="tool_use", id="t1", name="verify_citation",
             input={"law": "Código del Trabajo", "article": "22", "quoted_text": REAL})
    final = _texto({"respuesta": "Hoy rigen 42 horas.", "citas": [
        {"ley": "Código del Trabajo", "articulo": "Artículo 22", "texto": REAL}]})
    cliente = Cliente([_r([uso], stop="tool_use"), _r([final])])
    c = ev.responder(cliente, "¿Cuántas horas?", "chile-law", "jornada")
    assert c.herramientas == ["verify_citation"] and c.respuesta == "Hoy rigen 42 horas."
    segundo = cliente.pedidos[1]
    assert [h["name"] for h in segundo["tools"]] == ["chile_law_search", "chile_law_read", "chile_law_search_articles", "verify_citation"]
    resultado = segundo["messages"][-1]["content"][0]
    assert resultado["tool_use_id"] == "t1" and json.loads(resultado["content"])["ok"] is True
    assert all(h["strict"] for h in segundo["tools"])


def test_un_error_no_detiene_la_evaluacion(ev):
    c = ev.responder(Cliente([_r([NS(type="text", text="")], stop="refusal")]), "x", "solo")
    assert "rechazó" in c.error


def test_clasificar_citas(ev):
    assert ev.clasificar_cita({"ley": "Código del Trabajo", "articulo": "Artículo 22", "texto": REAL})["estado"] == "ok"
    otro = ev.clasificar_cita({"ley": "Código del Trabajo", "articulo": "Artículo 30", "texto":
                               "Los trabajadores con más de un año de servicio tendrán derecho a un feriado anual"})
    assert otro["estado"] == "otro_articulo" and otro["articulo_real"] == "Artículo 67"
    assert ev.clasificar_cita({"ley": "Código del Trabajo", "articulo": "Artículo 22", "texto":
                               "la jornada ordinaria de trabajo no excederá de cuarenta y cinco horas semanales"})["estado"] == "inexistente"
    assert ev.clasificar_cita({"ley": "Ley 99999", "articulo": "1", "texto": "texto cualquiera de ocho palabras para la prueba"})["estado"] == "ley_desconocida"
    assert ev.clasificar_cita({"ley": "Código del Trabajo", "articulo": "22", "texto": "cuarenta horas"})["estado"] == "invalida"


def test_dato_clave(ev):
    caso = {"debe_decir": ["42", "cuarenta y dos"], "no_debe_decir": ["45 horas"]}
    assert ev.dato_clave(caso, "Hoy rigen 42 horas semanales.") is True
    assert ev.dato_clave(caso, "Son 40 horas.") is False
    assert ev.dato_clave(caso, "Antes eran 45 horas, hoy cuarenta y dos.") is False  # dice el error típico
    assert ev.dato_clave({}, "lo que sea") is None


def test_evaluar_resumen_e_informe(ev):
    falsa = {"ley": "Código del Trabajo", "articulo": "Artículo 22", "texto": "la jornada no podrá exceder de cuarenta y cinco horas semanales en ningún caso"}
    buena = {"ley": "Código del Trabajo", "articulo": "Artículo 22", "texto": REAL}
    cliente = Cliente([_r([_texto({"respuesta": "Son 45 horas.", "citas": [falsa]})]),
                       _r([_texto({"respuesta": "Hoy rigen 42 horas.", "citas": [buena]})])])
    casos = [{"id": "jornada", "pregunta": "¿Cuántas horas?", "debe_decir": ["42"], "no_debe_decir": ["45 horas"]}]
    r = ev.evaluar(cliente, casos)
    solo, con = r["resumen"]
    assert solo["pct_no_estan_en_la_ley"] == 100.0 and solo["dato_clave_correcto"] == "0/1"
    assert con["pct_verificadas"] == 100.0 and con["dato_clave_correcto"] == "1/1"
    md = ev.informe(r["resumen"], r["corridas"], "2026-12-05 18:00")
    assert "**Para el pitch:**" in md and "**100%**" in md and "**0%**" in md
    assert "| % citas literales en el artículo oficial | 0.0 | 100.0 |" in md
    assert "cuarenta y cinco" in md  # ejemplo de cita falsa


def test_casos_laborales_bien_formados():
    casos = json.loads((RAIZ / "tests" / "casos_laborales.json").read_text(encoding="utf-8"))["casos"]
    assert len(casos) == 20 and len({c["id"] for c in casos}) == 20
    assert all(c["pregunta"].endswith("?") for c in casos)
    assert next(c for c in casos if c["id"] == "jornada")["debe_decir"] == ["42", "cuarenta y dos"]
