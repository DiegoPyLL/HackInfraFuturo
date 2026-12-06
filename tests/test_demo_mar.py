"""Pruebas sin red de scripts/demo_mar.py (preguntas de la demo de la lente «Mar»)."""
import importlib.util
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("demo_mar", SCRIPTS / "demo_mar.py")
dm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dm)
import redactar_solicitud_sernapesca as rs  # noqa: E402


def _f(**p):
    base = {"salmonidos": True, "TOPONIMIO": "ISLA PULUQUI, AL NORESTE DEL RIO CHICO", "COMUNA": "CALBUCO",
            "sma_sancionatorios": []}
    return {"properties": {**base, **p}}


def test_titulo_con_conectores():
    assert rs._titulo("SUR DE PUNTA CAICAÉN, ISLA CALBUCO") == "Sur de Punta Caicaén, Isla Calbuco"
    assert rs._titulo("ISLA PULUQUI, AL NORESTE DEL RIO CHICO") == "Isla Puluqui, al noreste del Rio Chico"


def test_cuantas_no_nombra_personas_y_destaca_quien_pide_mas():
    conc = [_f(TITULAR="MOWI CHILE S.A."), _f(TITULAR="PEREZ SOTO, JUANA"), _f(TITULAR="X", salmonidos=False)]
    sol = [_f(TITULAR="CERMAQ CHILE S.A."), _f(TITULAR="CERMAQ CHILE S.A."), _f(TITULAR="PEREZ SOTO, JUANA")]
    q = dm.pregunta_cuantas("Calbuco", conc, sol)
    assert "PEREZ" not in q["texto"] and "JUANA" not in q["texto"]
    assert (q["concesiones"], q["salmonidos"], q["solicitudes_salmonidos"]) == (3, 2, 3)
    assert "CERMAQ CHILE S.A. pide 2 concesiones nuevas de salmón." in q["texto"]


def test_sanciones_ordenadas_por_multa_y_estados_explicados():
    conc = [
        _f(TITULAR="MOWI CHILE S.A.", N_CODIGOCENTRO=1, sma_sancionatorios=[
            {"expediente": "F-022-2015", "estado": "Terminado - PDC Satisfactorio", "multa_uta": None, "url": "u1"}]),
        _f(TITULAR="DELIFISH FARMING SPA", N_CODIGOCENTRO=102833, sma_sancionatorios=[
            {"expediente": "D-103-2018", "estado": "Terminado - Sanción", "multa_uta": 8914.0, "url": "u2"}]),
    ]
    q = dm.pregunta_sanciones(conc)
    assert [c["expediente"] for c in q["casos"]] == ["D-103-2018", "F-022-2015"]
    assert "8.914 UTA" in q["texto"] and "terminado con sanción" in q["texto"]
    assert "programa de cumplimiento, sin multa" in q["texto"]


def test_sin_sanciones():
    assert dm.pregunta_sanciones([_f(TITULAR="MOWI CHILE S.A.")])["texto"].startswith("La SMA no registra")


def test_fondo_sin_dato_y_con_accion():
    areas = [{"properties": {"nombre": "Caicaén", "tipo": "Humedal urbano declarado (Ley 21.202)",
                             "salmonidos_a_menos_de_2km": 8, "url": "u"}}]
    acciones = [{"id": rs.ID_ACCION, "titulo": "Pedir a Sernapesca el estado ambiental de las salmoneras"}]
    q = dm.pregunta_fondo(areas, acciones)
    assert q["certeza"] == "?" and q["accion"] == rs.ID_ACCION
    assert "humedal urbano Caicaén tiene 8 concesiones" in q["texto"]
