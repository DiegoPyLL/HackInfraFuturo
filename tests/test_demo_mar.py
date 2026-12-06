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


def test_sanciones_con_los_hechos_de_las_fichas_snifa():
    rca = lambda n: {"sigla": "RCA", "numero": n, "link": ""}  # noqa: E731
    fichas = {
        "1809": {"titular": "MOWI CHILE S.A.", "estado_pago": "Pagada", "leido": "2026-12-05", "hechos": [
            {"hecho": "Mantener instalaciones de apoyo en tierra.", "clasificacion": "leve",
             "instrumentos": [rca("2040/2001")]},
            {"hecho": "No se mantuvo en el Centro de cultivo Punta Redonda las condiciones de seguridad, cuya "
                      "consecuencia fue el escape masivo ejemplares desde el Centro. Lo anterior se expresa en:\n1. X",
             "clasificacion": "gravísima", "instrumentos": [rca("2040/2001"), rca("539/2011")]}]},
        "1247": {"titular": "MOWI CHILE S.A.", "estado_pago": "", "leido": "2026-12-05", "hechos": [
            {"hecho": "Plataforma de acopio.", "clasificacion": "grave", "instrumentos": [rca("495/2012")]}]},
    }
    conc = [
        _f(TITULAR="MOWI CHILE S.A.", N_CODIGOCENTRO=1, sma_sancionatorios=[
            {"expediente": "F-022-2015", "estado": "Terminado - PDC Satisfactorio", "multa_uta": None,
             "url": "https://snifa.sma.gob.cl/Sancionatorio/Ficha/1247"}]),
        _f(TITULAR="DELIFISH FARMING SPA", N_CODIGOCENTRO=102833, sma_sancionatorios=[
            {"expediente": "D-103-2018", "estado": "Terminado - Sanción", "multa_uta": 8914.0,
             "url": "https://snifa.sma.gob.cl/Sancionatorio/Ficha/1809"}]),
    ]
    q = dm.pregunta_sanciones(conc, fichas)
    t = q["texto"]
    assert "8.914 UTA (unidades tributarias anuales), ya pagada." in t
    assert ("\n\n**Qué incumplió, según la ficha de SNIFA:** «No se mantuvo en el Centro de cultivo Punta Redonda las "
            "condiciones de seguridad, cuya consecuencia fue el escape masivo ejemplares desde el Centro» "
            "(gravísimo, incumple las RCA 2040/2001 y 539/2011).") in t
    assert "La SMA lo sancionó a nombre de MOWI CHILE S.A.; la concesión figura a nombre de DELIFISH FARMING SPA." in t
    assert "\n\nOtros:\n• MOWI CHILE S.A. (F-022-2015, grave, incumple la RCA 495/2012 · terminado:" in t
    assert "la SMA consideró 3 hechos (1 gravísimo, 1 grave y 1 leve); 3 incumplen una RCA" in t
    assert t.endswith("Fuente: SMA, SNIFA datos abiertos y fichas de cada procedimiento.")
    assert q["fuentes"] == ["sma", "subpesca", "snifa_fichas"]
    assert q["casos"][0]["gravedad_max"] == "gravísima" and q["casos"][1]["titular_sma"] == "MOWI CHILE S.A."


def test_sanciones_sin_fichas_queda_como_antes():
    conc = [_f(TITULAR="DELIFISH FARMING SPA", N_CODIGOCENTRO=102833, sma_sancionatorios=[
        {"expediente": "D-103-2018", "estado": "Terminado - Sanción", "multa_uta": 8914.0, "url": "u2"}])]
    q = dm.pregunta_sanciones(conc)
    assert "SNIFA:" not in q["texto"] and q["fuentes"] == ["sma", "subpesca"]
    assert q["texto"].endswith("Fuente: SMA, SNIFA datos abiertos.")


def test_sin_sanciones():
    assert dm.pregunta_sanciones([_f(TITULAR="MOWI CHILE S.A.")])["texto"].startswith("La SMA no registra")


def test_fondo_sin_dato_y_con_accion():
    areas = [{"properties": {"nombre": "Caicaén", "tipo": "Humedal urbano declarado (Ley 21.202)",
                             "salmonidos_a_menos_de_2km": 8, "url": "u"}}]
    acciones = [{"id": rs.ID_ACCION, "titulo": "Pedir a Sernapesca el estado ambiental de las salmoneras"}]
    q = dm.pregunta_fondo(areas, acciones)
    assert q["certeza"] == "?" and q["accion"] == rs.ID_ACCION
    assert "humedal urbano Caicaén tiene 8 concesiones" in q["texto"]
