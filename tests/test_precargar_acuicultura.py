"""Pruebas sin red de scripts/precargar_acuicultura.py: geometrías ArcGIS ▶ GeoJSON y cruce con la SMA por código de centro."""
import importlib.util
from pathlib import Path

RUTA = Path(__file__).resolve().parents[1] / "scripts" / "precargar_acuicultura.py"
spec = importlib.util.spec_from_file_location("precargar_acuicultura", RUTA)
pa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pa)

HORARIO = [[0, 0], [0, 1], [1, 1], [1, 0], [0, 0]]            # exterior (convención Esri)
HOYO = [[0.2, 0.2], [0.4, 0.2], [0.4, 0.4], [0.2, 0.4], [0.2, 0.2]]  # antihorario: hoyo
OTRO = [[5, 5], [5, 6], [6, 6], [6, 5], [5, 5]]


def test_punto():
    geo, lat, lon = pa.geometria({"x": -73.1, "y": -41.7})
    assert geo == {"type": "Point", "coordinates": [-73.1, -41.7]}
    assert (lat, lon) == (-41.7, -73.1)


def test_poligono_con_hoyo_y_orientacion_rfc7946():
    geo, lat, lon = pa.geometria({"rings": [HORARIO, HOYO]})
    assert geo["type"] == "Polygon"
    assert len(geo["coordinates"]) == 2
    assert pa._area(geo["coordinates"][0]) > 0  # exterior antihorario en GeoJSON
    assert 0 <= lat <= 1 and 0 <= lon <= 1


def test_multipoligono():
    geo, _, _ = pa.geometria({"rings": [HORARIO, OTRO]})
    assert geo["type"] == "MultiPolygon"
    assert len(geo["coordinates"]) == 2


def test_sin_geometria():
    assert pa.geometria({}) == (None, None, None)


def test_codigo_de_centro_en_nombre_sma():
    assert pa.RNA.findall("CES PUNTA REDONDA (RNA 102833)") == ["102833"]
    assert pa.RNA.findall("CES SAN PEDRO C (RNA N° 104100)") == ["104100"]
    assert pa.RNA.findall("PLANTA DE ALIMENTOS - LOS FIORDOS") == []


def test_limpiar_quita_prefijos_y_convierte_fechas():
    p = pa.limpiar({"REP.ADM.T_ACUICULTURA.TITULAR": " MOWI ", "REP.ADM.T.F_RESOLSSP": 1_500_000_000_000,
                    "Shape": "x", "OBJECTID": 3})
    assert p == {"TITULAR": "MOWI", "F_RESOLSSP": "2017-07-14"}


def test_salmonidos():
    assert pa.es_salmonido({"ESPECIES": "SALMON DEL ATLANTICO, CHORITO"})
    assert pa.es_salmonido({"T_GRUPOESPECIE": "SALMONIDOS"})
    assert not pa.es_salmonido({"ESPECIES": "CHORITO, CHOLGA", "T_GRUPOESPECIE": "MITILIDOS"})
