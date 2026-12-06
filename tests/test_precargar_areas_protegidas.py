"""Pruebas sin red de scripts/precargar_areas_protegidas.py: lector de shapefile propio y geometría local."""
import importlib.util
import io
import struct
import sys
import zipfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))  # el script importa precargar_acuicultura desde su carpeta
spec = importlib.util.spec_from_file_location("precargar_areas_protegidas", SCRIPTS / "precargar_areas_protegidas.py")
ap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ap)

# Cuadrado de ~1,1 km de lado cerca de Calbuco, en sentido horario (exterior Esri)
CUADRADO = [[-73.14, -41.78], [-73.14, -41.77], [-73.13, -41.77], [-73.13, -41.78], [-73.14, -41.78]]


def _shp(anillos: list[list]) -> bytes:
    puntos = [p for a in anillos for p in a]
    partes, i = [], 0
    for a in anillos:
        partes.append(i)
        i += len(a)
    xs, ys = [p[0] for p in puntos], [p[1] for p in puntos]
    contenido = struct.pack("<i4d2i", 5, min(xs), min(ys), max(xs), max(ys), len(anillos), len(puntos))
    contenido += struct.pack(f"<{len(partes)}i", *partes) + b"".join(struct.pack("<2d", *p) for p in puntos)
    punto = struct.pack("<i2d", 1, -73.0, -41.0)
    return (b"\0" * 100 + struct.pack(">2i", 1, len(contenido) // 2) + contenido
            + struct.pack(">2i", 2, len(punto) // 2) + punto)


def _dbf(nombres: list[str]) -> bytes:
    ancho = 20
    cab = struct.pack("<B3BIHH20x", 3, 126, 12, 5, len(nombres), 32 + 32 + 1, 1 + ancho)
    campo = b"NOMBRE_AP".ljust(11, b"\0") + b"C" + b"\0" * 4 + bytes([ancho, 0]) + b"\0" * 14
    filas = b"".join(b" " + n.encode("utf-8").ljust(ancho) for n in nombres)
    return cab + campo + b"\x0d" + filas


def _zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("capa.shp", _shp([CUADRADO]))
        z.writestr("capa.dbf", _dbf(["Humedal Ñuble", "Punto"]))
        z.writestr("capa.cpg", "UTF-8")
        z.writestr("capa.prj", 'GEOGCS["WGS 84"]')
    return buf.getvalue()


def test_leer_zip_poligono_y_punto():
    (a1, g1), (a2, g2) = ap.leer_zip(_zip())
    assert a1 == {"NOMBRE_AP": "Humedal Ñuble"} and a2 == {"NOMBRE_AP": "Punto"}
    assert g1 == {"rings": [CUADRADO]}
    assert g2 == {"x": -73.0, "y": -41.0}


def test_rechaza_capas_proyectadas():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("c.shp", _shp([CUADRADO])); z.writestr("c.dbf", _dbf(["x"])); z.writestr("c.prj", 'PROJCS["UTM 19S"]')
    try:
        ap.leer_zip(buf.getvalue())
    except ValueError:
        return
    raise AssertionError("debió rechazar una capa en UTM")


def test_dentro_y_distancia():
    geo, _, _ = ap.geometria({"rings": [CUADRADO]})
    assert ap.dentro(-73.135, -41.775, geo)
    assert ap.distancia_km(-73.135, -41.775, geo) == 0.0
    # 0,01° de longitud al este del borde, a 41,8° S, son ~0,83 km
    assert 0.75 < ap.distancia_km(-73.12, -41.775, geo) < 0.9
    assert not ap.dentro(-73.12, -41.775, geo)


def test_nombres():
    assert ap.nombre_de({"NOMBRE_AP": "Río Maullín"}) == "Río Maullín"
    assert ap.nombre_de({"NOMBRE": "", "ECOTIPO": "Infiltración B"}) == "Humedal sin nombre en el inventario (Infiltración B)"
    assert ap.nombre_de({"NOMBRE": "", "ECOTIPO": "", "ID_ORIG": "3222"}) == "Humedal sin nombre en el inventario"
