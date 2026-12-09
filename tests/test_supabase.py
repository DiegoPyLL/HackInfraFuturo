"""La copia en Supabase de la bitácora, de «¿Te sirvió?» y de los pedidos (hif/services/supabase.py). Sin red."""
import pytest

from hif import consultas
from hif.services import supabase
from hif.zona import mejoras


@pytest.fixture
def nube(monkeypatch, tmp_path):
    monkeypatch.setenv("SUPABASE_URL", "https://proyecto.supabase.co/")
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_secret_prueba")
    monkeypatch.setenv("MEJORAS_ARCHIVO", str(tmp_path / "mejoras.jsonl"))
    filas = []
    monkeypatch.setattr(supabase, "insertar", lambda tabla, fila, timeout=15: filas.append((tabla, fila)))
    return filas


def test_sin_configurar_no_se_manda_nada(monkeypatch, tmp_path):
    monkeypatch.setenv("MEJORAS_ARCHIVO", str(tmp_path / "mejoras.jsonl"))
    monkeypatch.setattr(supabase, "insertar", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no debía mandar")))
    mejoras.guardar("una idea para el equipo")
    assert supabase.vaciar(2)


def test_el_pedido_aprender_a_responder_llega_a_supabase(nube):
    f = mejoras.guardar("Aprender a responder: «¿en qué calle hubo conejos?»", pregunta="¿en qué calle hubo conejos?",
                        lugar="Las Condes", motivo="sin_respuesta", consulta="20261209-000338.930-14d562")
    assert supabase.vaciar(5)
    [(tabla, fila)] = nube
    assert tabla == "mejoras" and fila == f and fila["motivo"] == "sin_respuesta"


def test_la_consulta_llega_sin_visitante_ni_sesion_y_con_su_traza(nube):
    from tests.test_consultas import _correr
    _correr(respuesta=False, prensa=True)
    assert supabase.vaciar(5)
    [(tabla, fila)] = [x for x in nube if x[0] == "consultas"]
    assert fila["estado"] == "prensa" and fila["publico"] is False and fila["con_respuesta"] is False
    assert fila["respuesta"].startswith("Según latercera.com")
    assert "visitante" not in fila and "sesion" not in fila
    assert "12.345.678-5" not in str(fila) and "juan@x.cl" not in str(fila)  # ya sin datos personales
    assert {f["id"] for f in fila["fuentes"]} == {"sol", "riesgo", "plan"}
    assert fila["traza"][0]["evento"] == "etapa" and fila["no_sabemos"] == ["si un árbol le da sombra"]


def test_te_sirvio_llega_a_supabase(nube):
    from tests.test_consultas import _correr
    _correr()
    id_ = consultas.buscar()["consultas"][0]["id"]
    assert consultas.valorar(id_, False, "no dijo la calle")
    assert supabase.vaciar(5)
    [(tabla, fila)] = [x for x in nube if x[0] == "valoraciones"]
    assert fila["consulta"] == id_ and fila["util"] is False and fila["comentario"] == "no dijo la calle"


def test_si_supabase_rechaza_una_fila_la_app_sigue(monkeypatch, nube):
    import httpx
    respuesta = httpx.Response(400, text="columna desconocida", request=httpx.Request("POST", "https://x"))

    def falla(tabla, fila, timeout=15):
        raise httpx.HTTPStatusError("400", request=respuesta.request, response=respuesta)

    monkeypatch.setattr(supabase, "insertar", falla)
    mejoras.guardar("otra idea")  # no levanta: el error queda en el log
    assert supabase.vaciar(5)
