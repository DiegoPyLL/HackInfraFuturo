"""Minería de Sernageomin en la búsqueda: instalaciones mineras, pasivos ambientales mineros y exploración (SIGEX)
(hif/lentes/sernageomin.py, hif/zona/mineria.py, hif/zona/temas/mineria.py). Sin red: tablas sintéticas y, si están
precargados, los archivos de data/nacional/."""
import json

import pytest

from hif.lentes import sernageomin
from hif.zona import cercanos, mineria, radar, recolectar, temas
from hif.zona.temas import mineria as tema
from hif.zona.tipos import Lugar

LAT, LON = -30.23, -71.08
FECHAS = {"mineria_instalaciones": "2025-11-26", "mineria_pasivos": "2026-10-26", "sigex_proyectos": "2026-10-27"}
FUENTES = {n: {"fuente": f"Sernageomin · {n}", "url": "https://www.sernageomin.cl/visores-mineros/",
               "responsable": sernageomin.RESPONSABLE, "fecha": fecha, "nota": ""} for n, fecha in FECHAS.items()}


def _instalacion(i, nombre, tipo, estado, dlat, faena="Faena Prueba", empresa="Minera Prueba S.A."):
    return {"id": str(i), "instalacion": nombre, "tipo": tipo, "faena": faena, "categoria": "A", "recurso": "cobre",
            "estado": estado, "empresa": empresa, "comuna": "Andacollo", "lat": str(LAT + dlat), "lon": str(LON)}


def _pasivo(i, nombre, riesgo, dlat):
    return {"id": str(i), "instalacion": nombre, "tipo": "mina subterranea", "faena": "Faena Vieja", "recurso": "oro",
            "estado": "abandonada", "riesgo": riesgo, "empresa": "", "comuna": "Andacollo",
            "lat": str(LAT + dlat), "lon": str(LON)}


def _proyecto(i, nombre, dlat, dudosa=False):
    return {"id": f"R{i}", "proyecto": nombre, "titular": "Exploradora Prueba SpA", "estado": "finalizado",
            "tramite": "", "fecha": "2021-04-07", "tipo_recurso": "metálicos", "recursos": "Cu, Au",
            "enlace": f"https://srvappint.sernageomin.cl/SIGEX/{i}", "region": "Coquimbo", "lat": str(LAT + dlat),
            "lon": str(LON), "ubicacion_dudosa": str(dudosa)}


INSTALACIONES = (
    _instalacion(1, "Tranque Uno", "depósito - tranque de relaves", "activa", 0.001),
    _instalacion(2, "Mina Dos", "mina subterranea", "abandonada", 0.02),
    _instalacion(3, "Planta Tres", "planta concentradora", "en revisión de proyecto", 0.03),
    _instalacion(4, "Mina Lejana", "mina rajo abierto", "activa", 0.5),
)
PASIVOS = (_pasivo(1, "Planta Vieja", "muy alto", 0.005), _pasivo(2, "Botadero", "bajo", 0.04))
PROYECTOS = (_proyecto(1, "Distrito Prueba", 0.01), _proyecto(2, "Mal Ubicado", 0.002, dudosa=True))


@pytest.fixture
def tablas(monkeypatch):
    datos = {"mineria_instalaciones": INSTALACIONES, "mineria_pasivos": PASIVOS, "sigex_proyectos": PROYECTOS}
    monkeypatch.setattr(cercanos, "tabla", lambda nombre: datos.get(nombre, ()))
    monkeypatch.setattr(cercanos, "fuente", lambda nombre: FUENTES[nombre])
    return datos


def _d(dlat) -> str:
    return recolectar._distancia_txt(recolectar.distancia_m(LAT, LON, LAT + dlat, LON))


# ---------- precarga y datos personales (hif/lentes/sernageomin.py) ----------

@pytest.mark.parametrize("nombre,queda", [
    ("GARY NELSON MERCADO MALBRAN", ""),  # persona natural
    ("SERVICIOS GENERALES M&G GUILLERMO RODRIGO NUÑEZ GUERRA E.I.R.L.", ""),  # empresa individual: lleva su nombre
    ("MINERA LAS CENIZAS S.A.", "MINERA LAS CENIZAS S.A."),
    ("NORTE ABIERTO SPA", "NORTE ABIERTO SPA"),
    ("CODELCO", "CODELCO"),
    ("SLM CASUALIDAD PRIMERA DE EL MANZANO", "SLM CASUALIDAD PRIMERA DE EL MANZANO"),
])
def test_el_titular_solo_si_es_persona_juridica(nombre, queda):
    assert sernageomin.titular(nombre) == queda


def test_los_nombres_de_lugares_no_traen_datos_personales():
    assert sernageomin.nombre_lugar("Leonel Zapata Invers. Mras. EIRL Mina Porvenir") == ""
    assert sernageomin.nombre_lugar("POLVORIN [compartido de MINA ORLANDO ID 20259511-1]") == "Polvorin"
    assert sernageomin.nombre_lugar("MINA 12.345.678-9 NORTE") == "Mina Norte"
    assert sernageomin.nombre_propio("EMPRESA NACIONAL DE MINERIA (ENAMI)") == "Empresa Nacional de Mineria (ENAMI)"
    assert sernageomin.nombre_propio("PLANTA DE LA FUNDICION LOS ANDES") == "Planta de la Fundicion Los Andes"


def test_la_precarga_de_instalaciones_no_guarda_rut_ni_personas():
    features = [
        {"attributes": {"IdInstalacion": 1, "NombreInstalacion": " MINA LA ESPERANZA",
                        "TipoInstalacion": " MINA SUBTERRANEA",
                        "NombreFaena": " LA ESPERANZA", "CategoriaFaena": " CATEGORIA D", "Estado": " ACTIVA",
                        "RecursoPrimarioInstalacion": " COBRE", "NombreEmpresa": " JUAN PEREZ TIRADO",
                        "RutEmpresa": "12.345.678-9", "ComunaInstalacion": " ANDACOLLO"},
         "geometry": {"x": -71.08, "y": -30.23}},
        {"attributes": {"IdInstalacion": 2, "NombreInstalacion": "PLANTA", "NombreEmpresa": "MINERA TRES VALLES SPA"},
         "geometry": {"x": -71.0, "y": -31.0}},
        {"attributes": {"IdInstalacion": 3, "NombreInstalacion": "SIN COORDENADAS"}, "geometry": None},
    ]
    filas = sernageomin.filas_instalaciones(features)
    texto = json.dumps(filas, ensure_ascii=False)
    assert "PEREZ" not in texto.upper() and "12.345.678" not in texto and "Rut" not in texto
    assert [(f["instalacion"], f["tipo"], f["categoria"], f["estado"], f["empresa"]) for f in filas] == [
        ("Mina La Esperanza", "mina subterranea", "D", "activa", ""), ("Planta", "", "", "", "Minera Tres Valles SPA")]


def test_la_precarga_del_sigex_traduce_codigos_y_marca_ubicaciones_dudosas():
    info = {"fields": [
        {"name": "ESTADO", "domain": {"codedValues": [{"code": "EST_02", "name": "Finalizado"}]}},
        {"name": "REGION", "domain": {"codedValues": [{"code": "REG_04", "name": "Atacama"},
                                                      {"code": "REG_05", "name": "Coquimbo"}]}},
        {"name": "TIPO_RECURSO", "domain": {"codedValues": [{"code": "TR_01", "name": "Metálicos"}]}},
        {"name": "RECURSO_1", "domain": {"codedValues": [{"code": "REC-RMM-12", "name": "Cu"}]}},
        {"name": "CONFIDENCIAL", "domain": {"codedValues": [{"code": "SN_01", "name": "No"},
                                                            {"code": "SN_02", "name": "Sí"}]}},
    ], "editingInfo": {"lastEditDate": 1793059200000}}

    def proyecto(i, region, lat, confidencial="SN_01"):
        return {"attributes": {"ID": f"R{i}", "NOMBRE_PROYECTO": f"Proyecto {i}", "TITULAR": "COMPAÑIA MINERA X LTDA",
                               "RUT_TITULAR": "76.000.000-0", "ESTADO": "EST_02", "FECHA": 1617753600000,
                               "TIPO_RECURSO": "TR_01", "RECURSO_1": "REC-RMM-12", "REGION": region,
                               "CONFIDENCIAL": confidencial}, "geometry": {"x": -70.5, "y": lat}}

    filas = sernageomin.filas_sigex([proyecto(1, "REG_05", -30.2), proyecto(2, "REG_04", -33.4),
                                     proyecto(3, "REG_05", -30.1, confidencial="SN_02")], sernageomin.dominios(info))
    assert [(f["id"], f["estado"], f["tipo_recurso"], f["recursos"], f["region"], f["fecha"], f["ubicacion_dudosa"])
            for f in filas] == [("R1", "finalizado", "metálicos", "Cu", "Coquimbo", "2021-04-07", False),
                                ("R2", "finalizado", "metálicos", "Cu", "Atacama", "2021-04-07", True)]
    assert "76.000.000" not in json.dumps(filas)
    assert sernageomin.ultima_edicion(info) == "2026-10-27"


# ---------- recolector: frases citables ----------

def test_las_frases_cuentan_por_estado_y_nombran_lo_mas_cercano(tablas):
    datos = {d.clave: d for d in mineria.datos(Lugar("Andacollo", LAT, LON, comuna="Andacollo"))}
    assert list(datos) == ["instalaciones_mineras.cercanas", "pasivos_mineros.cercanos", "exploracion_minera.sigex"]
    assert datos["instalaciones_mineras.cercanas"].valor == (
        "A menos de 10 km del lugar hay 3 instalaciones mineras en el catastro de Sernageomin (corte del 26 de "
        "noviembre de 2025): 1 activa, 1 proyectada o en revisión y 1 abandonada, inactiva o cerrada. La más cercana "
        f"es «Tranque Uno» (depósito - tranque de relaves, faena «Faena Prueba»), activa, a {_d(0.001)}.")
    pasivos = datos["pasivos_mineros.cercanos"]
    assert pasivos.valor == ("A menos de 10 km del lugar hay 2 pasivos ambientales mineros en el catastro de "
                             "Sernageomin, 1 con riesgo alto o muy alto. El más cercano es «Planta Vieja» (mina "
                             f"subterranea, faena «Faena Vieja»), con riesgo muy alto, a {_d(0.005)}.")
    assert pasivos.capa == "alertas" and pasivos.tema == "relaves" and pasivos.extra["hallazgo"] is True
    sigex = datos["exploracion_minera.sigex"]
    assert sigex.valor == ("A menos de 10 km del lugar hay 1 proyecto de exploración minera informado a Sernageomin "
                           "en el SIGEX: «Distrito Prueba» (Exploradora Prueba SpA, Cu, Au, finalizado, informado en "
                           f"2021, a {_d(0.01)}).")  # «Mal Ubicado» está más cerca, pero su ubicación es dudosa
    assert sigex.capa == "construccion"
    for d in datos.values():
        assert d.fuente and d.fecha and d.url and d.certeza == "oficial" and d.advertencia


def test_un_pasivo_de_riesgo_alto_enciende_el_radar_de_relaves(tablas):
    datos = mineria.datos(Lugar("Andacollo", LAT, LON, comuna="Andacollo"))
    relaves = next(t for t in radar.evaluar(datos, [], __import__("datetime").date(2026, 12, 6)) if t.id == "relaves")
    assert relaves.activo and "pasivos_mineros.cercanos" in relaves.oficial


def test_lejos_de_la_mineria_lo_dice(tablas):
    lugar = Lugar("lejos", LAT + 1.0, LON, comuna="Lejos", alcance="comuna")
    datos = {d.clave: d.valor for d in mineria.datos(lugar)}
    assert datos["instalaciones_mineras.cercanas"].startswith(
        "El catastro de Sernageomin (corte del 26 de noviembre de 2025) no registra instalaciones mineras a menos de "
        "10 km del centro de Lejos. La más cercana es «Mina Lejana»")
    assert datos["pasivos_mineros.cercanos"].startswith("El catastro de pasivos ambientales mineros de Sernageomin no "
                                                        "registra pasivos a menos de 10 km del centro de Lejos")
    assert datos["exploracion_minera.sigex"] == ("Sernageomin no registra proyectos de exploración minera (SIGEX) a "
                                                 "menos de 10 km del centro de Lejos.")


def test_sin_archivos_no_suma_nada(monkeypatch):
    monkeypatch.setattr(cercanos, "tabla", lambda nombre: ())
    z = temas.Zona(slug="", comuna="X", lente="industria", lat=LAT, lon=LON)
    assert mineria.datos(Lugar("x", LAT, LON)) == [] and tema.capas(z) == [] and tema.celdas(z) == []


def test_el_recolector_esta_en_la_busqueda():
    assert any(r.id == "mineria" for r in recolectar.RECOLECTORES)


# ---------- tema: capas del globo y celda del tablero ----------

def test_capas_del_globo(tablas):
    z = temas.Zona(slug="", comuna="Andacollo", lente="industria", lat=LAT, lon=LON)
    capas = {c["id"]: c for c in tema.capas(z)}
    assert list(capas) == ["instalaciones_mineras", "pasivos_mineros", "exploracion_sigex"]
    for c in capas.values():
        assert not c["visible"] and c["certeza"] == "oficial" and c["color"] and c["fecha"]
        for f in c["geojson"]["features"]:
            p = f["properties"]
            assert f["geometry"]["type"] == "Point" and p["fuente"] and p["fecha"] and p["url"] and p["certeza"] == "✔"
    inst = {f["properties"]["nombre"]: f["properties"] for f in capas["instalaciones_mineras"]["geojson"]["features"]}
    assert set(inst) == {"Tranque Uno", "Mina Dos", "Planta Tres"}  # «Mina Lejana» está a 55 km
    assert inst["Planta Tres"]["color"] == mineria.ESTADOS["proyectada"][2]
    pasivos = {f["properties"]["nombre"]: f["properties"] for f in capas["pasivos_mineros"]["geojson"]["features"]}
    assert pasivos["Planta Vieja"]["color"] == mineria.RIESGOS["muy alto"]
    [p] = [f["properties"] for f in capas["exploracion_sigex"]["geojson"]["features"]]
    assert p["nombre"] == "Distrito Prueba" and p["url"] == "https://srvappint.sernageomin.cl/SIGEX/1"


def test_celda_de_riesgos_con_la_frase_de_la_ficha(tablas):
    [celda] = tema.celdas(temas.Zona(slug="", comuna="Andacollo", lente="industria", lat=LAT, lon=LON))
    assert celda["dimension"] == "riesgos" and celda["indicador"] == tema.INDICADOR
    assert celda["valor"].startswith("A menos de 10 km del lugar hay 2 pasivos ambientales mineros")
    assert celda["fecha"] == "2026-10-26" and "AHP" in celda["nota"]


# ---------- con los archivos precargados (data/nacional/) ----------

hay_mineria = pytest.mark.skipif(
    not all(cercanos.tabla(n) for n in ("mineria_instalaciones", "mineria_pasivos", "sigex_proyectos")),
    reason="faltan los archivos de minería (scripts/precargar_nacional.py mineria pasivos sigex)")


@hay_mineria
def test_andacollo_tiene_instalaciones_pasivos_de_riesgo_y_exploracion():
    datos = {d.clave: d for d in mineria.datos(Lugar("Andacollo", -30.2310, -71.0840, comuna="Andacollo"))}
    assert datos["instalaciones_mineras.cercanas"].valor.startswith("A menos de 10 km del lugar hay ")
    assert datos["pasivos_mineros.cercanos"].extra["hallazgo"] is True
    sigex = datos["exploracion_minera.sigex"].valor
    assert "SIGEX:" in sigex or "más cercanos" in sigex


@hay_mineria
def test_ningun_archivo_trae_rut_ni_empresas_individuales():
    import re
    rut = re.compile(r"\b\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]\b")
    for nombre in ("mineria_instalaciones", "mineria_pasivos", "sigex_proyectos"):
        texto = (cercanos.CARPETA / f"{nombre}.csv").read_text(encoding="utf-8")
        assert not rut.search(texto) and not re.search(r"E\.?I\.?R\.?L", texto, re.I), nombre
