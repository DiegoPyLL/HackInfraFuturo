"""Data centers en Colina (#79): detección, decretos de escasez, respuesta precalculada y chat --demo, sin red."""
from __future__ import annotations

from datetime import date

import pytest

from chatbot import demo
from hif.lentes import datacenters
from hif.zona import clasificar, lentes

PREGUNTA = datacenters.PREGUNTA


@pytest.mark.parametrize("q", [PREGUNTA, "¿Hay centros de datos en mi comuna?", "Van a poner una granja de servidores",
                               "Un datacenter al lado de mi casa"])
def test_preguntas_de_data_centers_van_a_industria(q):
    assert lentes.por_reglas(q) == "industria"
    assert lentes.es_data_center(q)


def test_servidores_publicos_no_es_data_center():
    assert not lentes.es_data_center("¿Los servidores públicos pueden negarse a atenderme?")


def test_sin_lugar_cae_en_el_territorio_con_data_centers():
    c = clasificar.clasificar(PREGUNTA)
    assert c.lente == "industria"
    assert c.lugar == "Colina"


def test_lo_que_dice_la_persona_manda():
    c = clasificar.clasificar(PREGUNTA, lugar="Quilicura", lente="ciudad")
    assert (c.lugar, c.lente) == ("Quilicura", "ciudad")


def test_es_data_center_por_nombre_o_titular():
    assert datacenters.es_data_center("Data Center SCL04")
    assert datacenters.es_data_center("Centro de Almacenamiento de Datos Huechuraba")
    assert datacenters.es_data_center("Subestación Eléctrica SCL99", "EdgeConnex Chile V SpA")
    assert not datacenters.es_data_center("Planta de áridos", "Áridos SpA")


FILAS = [
    {"anio": "2016", "region": "Metropolitana", "decreto": "Nº 243 de 11 de noviembre de 2016",
     "caducidad": "2017-05-11", "territorio": "Provincia de Chacabuco/ Comunas: Colina, Lampa y Tiltil"},
    {"anio": "2022", "region": "Metropolitana", "decreto": "N° 139 de 25 de agosto de 2022",
     "caducidad": "2023-08-25", "territorio": "Comunas de Colina y Til Til"},
    {"anio": "2023", "region": "Metropolitana", "decreto": "N°251 de 20 de diciembre de 2023",
     "caducidad": "2024-12-20", "territorio": "Provincia de Chacabuco/Comuna de Til Til"},
]


def test_escasez_solo_los_decretos_que_nombran_la_comuna():
    e = datacenters.escasez(FILAS, "Colina", date(2026, 12, 6))
    assert [d["decreto"][:6] for d in e["decretos"]] == ["Nº 243", "N° 139"]
    assert not e["vigente"] and e["periodo"] == "2016–2022"
    assert datacenters.escasez(FILAS, "Til Til", date(2024, 1, 1))["vigente"]


def test_fecha_de_caducidad_texto_o_serie_excel():
    assert datacenters._fecha("25 de agosto de 2023") == date(2023, 8, 25)
    assert datacenters._fecha(46462.0) == date(2027, 3, 16)


def _dc(escasez=None, en_calificacion=None):
    p = {"id": "1", "nombre": "Data Center X", "titular": "X SpA", "estado": "Aprobado", "unidad_sma": [],
         "rca_sma": [], "rca_seia": "RCA 1/2024 del 01-01-2024", "fiscalizaciones_sma": 0, "sancionatorios_sma": [],
         "inversion_mmusd": 10}
    dc = datacenters.resumen("Colina", [p], {"derechos": 3, "caudal_total_l_s": 9.6,
                                             "por_naturaleza_l_s": {"Subterranea": 9.6}}, escasez)
    if en_calificacion:
        dc["en_calificacion"] = en_calificacion
    return dc


def test_texto_distingue_oficial_y_no_dice_construido():
    t = datacenters.texto(_dc(datacenters.escasez(FILAS, "Colina", date(2026, 12, 6))))
    assert "dato oficial" in t and "Aprobado no quiere decir construido" in t
    assert "≈ sin unidad en la SMA" in t
    assert "2 decretos MOP" in t and "no hay decreto vigente" in t and "caducó el 25-08-2023" in t
    assert "DS 38/2011" in t and "subterránea" in t
    assert "RCA 127/2020" in t and "Google" not in t and "Tribunal" not in t


def test_sin_planilla_el_decreto_va_a_no_sabemos():
    dc = _dc(None)
    assert dc["no_sabemos"][0]["dato"].startswith("Decreto de escasez")
    assert "No pudimos leer" in datacenters.texto(dc)


@pytest.mark.skipif(not (lentes.DATOS / "colina" / "data_centers.json").is_file(), reason="sin precarga de Colina")
def test_chat_demo_responde_la_pregunta_de_data_centers():
    r = demo.responder(PREGUNTA, "vecino")
    assert r["mapa"]["lente"] == "colina"
    assert r["respuesta"].startswith("**Proyectos (SEIA, dato oficial):**")
    assert "Agua" in r["respuesta"] and "Ruido" in r["respuesta"]
    assert r["accion"]["destinatario"].startswith("Servicio de Evaluación Ambiental")
    assert r["no_sabemos"] and all(n["solicitud"] for n in r["no_sabemos"])
    titulos = [c["titulo"] for c in r["ficha"]["capas"]]
    assert "Data centers" in titulos and "No sabemos (y a quién pedirlo)" in titulos
    assert any("escasez" in f["titulo"] for f in r["fuentes"])
    # La pregunta por el agua sola sigue respondiendo la entrada del agua
    assert demo.responder("¿Y el agua en Colina?", "vecino")["respuesta"].startswith("La DGA registra")
