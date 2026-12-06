"""Luz nocturna (#105): lectura de la paleta de GIBS, PNG sin Pillow, máscara, promedio y el tema del globo. Sin red."""
import base64
import json
import struct
import zlib

import pytest

from hif.lentes import luz
from hif.zona import herramientas, lentes
from hif.zona.temas import Zona
from hif.zona.temas import luz as tema

PALETA_XML = """<ColorMaps><ColorMap title="No Data"><Entries>
<ColorMapEntry rgb="0,0,160" transparent="true" sourceValue="[-999.9,-999.9]" value="[-999.9,-999.9]" nodata="true"/>
</Entries></ColorMap><ColorMap title="Radiance" units="nW/(cm² sr)"><Entries>
<ColorMapEntry rgb="7,7,7" transparent="false" sourceValue="[0,0.1)" value="[0,0.1)" ref="1"/>
<ColorMapEntry rgb="166,166,166" transparent="false" sourceValue="[9.8,100)" value="[9.8,10)" ref="91"/>
<ColorMapEntry rgb="255,255,255" transparent="false" sourceValue="[38.2,999999.0)" value="[38.2,999999.0)" ref="180"/>
</Entries></ColorMap></ColorMaps>"""
NEGRO, GRIS, BLANCO, NADA = (7, 7, 7, 255), (166, 166, 166, 255), (255, 255, 255, 255), (0, 0, 0, 0)


def _trozo(clase: bytes, cuerpo: bytes) -> bytes:
    return struct.pack(">I", len(cuerpo)) + clase + cuerpo + struct.pack(">I", zlib.crc32(clase + cuerpo))


def _png_paleta(filas: list[list[int]], paleta: list[tuple[int, int, int]]) -> bytes:
    """PNG de paleta con la segunda fila filtrada «Sub» (como los que puede servir un WMS)."""
    crudo = b""
    for i, fila in enumerate(filas):
        if i == 1:
            crudo += b"\x01" + bytes((v - (fila[j - 1] if j else 0)) & 255 for j, v in enumerate(fila))
        else:
            crudo += b"\x00" + bytes(fila)
    return (b"\x89PNG\r\n\x1a\n" + _trozo(b"IHDR", struct.pack(">IIBBBBB", len(filas[0]), len(filas), 8, 3, 0, 0, 0))
            + _trozo(b"PLTE", bytes(v for c in paleta for v in c)) + _trozo(b"IDAT", zlib.compress(crudo))
            + _trozo(b"IEND", b""))


# ---------- hif/lentes/luz.py ----------

def test_png_ida_y_vuelta_y_paleta_con_filtro():
    filas = [[(1, 2, 3, 4), (250, 0, 9, 255)], [(0, 0, 0, 0), (7, 7, 7, 255)]]
    assert luz.leer_png(luz.escribir_png(filas)) == (2, 2, filas)
    ancho, alto, px = luz.leer_png(_png_paleta([[0, 1, 2], [2, 1, 0]], [(7, 7, 7), (166, 166, 166), (255, 255, 255)]))
    assert (ancho, alto) == (3, 2)
    assert px == [[NEGRO, GRIS, BLANCO], [BLANCO, GRIS, NEGRO]]


def test_la_paleta_se_lee_por_value_y_no_por_la_errata_de_sourcevalue():
    paleta = luz.leer_paleta(PALETA_XML)
    assert paleta[(166, 166, 166)] == (9.8, 10.0)  # sourceValue dice [9.8,100)
    assert (0, 0, 160) not in paleta
    assert luz.radiancia(NEGRO, paleta) == 0.05
    assert luz.radiancia(GRIS, paleta) == 9.9
    assert luz.radiancia(BLANCO, paleta) == luz.TOPE  # tramo abierto: vale su piso
    assert luz.radiancia(NADA, paleta) is None
    with pytest.raises(ValueError, match="fuera de la paleta"):
        luz.radiancia((100, 50, 3, 255), paleta)


def test_la_grilla_calza_con_la_de_gibs():
    g = luz.grilla(-70.6, -23.4, -69.9, -22.4)
    for borde, origen in (("oeste", -180), ("este", -180), ("norte", 90), ("sur", 90)):
        assert abs(round((g[borde] - origen) / luz.PASO) - (g[borde] - origen) / luz.PASO) < 1e-3
    assert g["oeste"] <= -70.6 and g["este"] >= -69.9 and g["sur"] <= -23.4 and g["norte"] >= -22.4
    assert g["ancho"] == round((g["este"] - g["oeste"]) / luz.PASO)
    chica = luz.rectangulo_lente((-70.70, -33.47, -70.67, -33.44))  # una comuna chica se ve con su entorno
    assert chica["este"] - chica["oeste"] >= luz.LADO_MINIMO and chica["norte"] - chica["sur"] >= luz.LADO_MINIMO
    region = luz.rectangulo_region((-71.0, -26.1, -67.0, -20.9))
    assert max(region["ancho"], region["alto"]) <= luz.LADO_REGION and region["paso"] > luz.PASO


def test_mascara_por_filas_deja_fuera_los_agujeros():
    g = {"oeste": 0.0, "norte": 4.0, "paso": 1.0, "ancho": 4, "alto": 4}
    cuadrado = [[0.0, 0.0], [4.0, 0.0], [4.0, 4.0], [0.0, 4.0], [0.0, 0.0]]
    agujero = [[1.0, 1.0], [3.0, 1.0], [3.0, 3.0], [1.0, 3.0], [1.0, 1.0]]
    m = luz.mascara({"type": "Polygon", "coordinates": [cuadrado, agujero]}, g)
    assert sum(map(sum, m)) == 12 and not m[1][1] and not m[2][2] and m[0][0]
    multi = luz.mascara({"type": "MultiPolygon", "coordinates": [[agujero]]}, g)
    assert [[int(v) for v in f] for f in multi] == [[0, 0, 0, 0], [0, 1, 1, 0], [0, 1, 1, 0], [0, 0, 0, 0]]


def test_promedio_y_resumen_marcan_el_tope():
    paleta = luz.leer_paleta(PALETA_XML)
    noches = [[[NEGRO, BLANCO], [GRIS, NADA]], [[NEGRO, GRIS], [GRIS, NADA]]]
    media, tope, validas = luz.promediar(noches, paleta)
    assert validas == 2
    assert media == [[0.05, round((luz.TOPE + 9.9) / 2, 3)], [9.9, None]]
    assert tope == [[False, True], [False, False]]
    r = luz.resumir(media, tope)
    assert r["pixeles"] == 3 and r["maxima"] == 24.05 and r["sobre_tope_pct"] == 33.3
    assert luz.resumir(media, tope, [[True, False], [False, False]])["media"] == 0.05
    assert luz.resumir(media, tope, [[False] * 2] * 2)["media"] is None


def test_la_rampa_deja_transparente_lo_oscuro():
    assert luz.color(None) == luz.color(0.2) == (0, 0, 0, 0)
    assert luz.color(luz.TOPE) == (252, 253, 191, round(255 * 0.95)) == luz.color(500)
    assert 0 < luz.color(5.0)[3] < 255
    assert [p["valor"] for p in luz.leyenda()] == [v for v, _, _ in luz.RAMPA[1:]]


# ---------- hif/zona/temas/luz.py ----------

def _precarga(tmp_path, monkeypatch, comuna: dict, region: dict | None = None) -> bytes:
    png = luz.pintar([[0.2, 5.0], [12.0, luz.TOPE]])
    d = luz.armar(comuna="Mejillones", region="Región de Antofagasta", anio=2025,
                  fechas=luz.fechas_del_anio(2025), g=luz.grilla(-70.5, -23.1, -70.49, -23.09),
                  media=[[0.2]], tope=[[False]], dentro_comuna=[[True]],
                  resumen_region=region or {"media": 0.3, "pixeles": 10}, paso_region=0.0088, osm={},
                  consultado="2026-12-06")
    d["comuna"].update(comuna)
    carpeta = tmp_path / "mejillones"
    carpeta.mkdir()
    (carpeta / "luz.json").write_text(json.dumps(d), encoding="utf-8")
    (carpeta / "luz.png").write_bytes(png)
    monkeypatch.setattr(lentes, "DATOS", tmp_path)
    herramientas._leer.cache_clear()
    return png


@pytest.fixture(autouse=True)
def _cache_limpia():
    herramientas._leer.cache_clear()
    yield
    herramientas._leer.cache_clear()


def test_capa_de_imagen_y_celda_con_la_media_frente_a_la_region(tmp_path, monkeypatch):
    png = _precarga(tmp_path, monkeypatch, {"media": 0.6, "maxima": 37.48, "sobre_tope_pct": 0.8})
    z = Zona(slug="mejillones", comuna="Mejillones", lente="industria")
    [capa] = tema.capas(z)
    assert capa["id"] == "luz" and capa["visible"] is False and capa["total"] == 0 and capa["certeza"] == "aproximado"
    assert base64.b64decode(capa["imagen"]["url"].removeprefix("data:image/png;base64,")) == png
    assert capa["imagen"]["oeste"] < capa["imagen"]["este"] and capa["imagen"]["sur"] < capa["imagen"]["norte"]
    assert capa["imagen"]["leyenda"] == luz.leyenda() and "Google 3D" in capa["nota"]

    [celda] = tema.celdas(z)
    assert celda["dimension"] == "ruido_luz" and celda["indicador"] == "Radiancia nocturna (VIIRS)"
    assert celda["certeza"] == "aproximado" and celda["fuente"] and celda["fecha"] == "2025" and celda["url"]
    assert "0,6 nW/cm²/sr" in celda["valor"] and "2 veces la de la Región de Antofagasta (0,3)" in celda["valor"]
    assert "37,5" in celda["valor"] and "0,8 %" in celda["nota"] and "no el brillo del cielo" in celda["nota"]


def test_comuna_saturada_dice_que_su_media_es_un_piso(tmp_path, monkeypatch):
    _precarga(tmp_path, monkeypatch, {"media": 38.17, "maxima": 38.2, "sobre_tope_pct": 100.0})
    [celda] = tema.celdas(Zona(slug="mejillones", comuna="Mejillones", lente="industria"))
    assert "38,2 nW/cm²/sr o más" in celda["valor"] and "veces" not in celda["valor"]
    assert "El 100 % de la comuna" in celda["nota"]


def test_sin_precarga_no_suma_nada():
    z = Zona(slug="", comuna="Pucón", lente="ciudad")
    assert tema.capas(z) == [] and tema.celdas(z) == []


@pytest.mark.parametrize("slug", ["estacion-central", "mejillones", "calbuco", "colina"])
def test_las_precargas_de_la_demo(slug):
    d = json.loads((lentes.DATOS / slug / "luz.json").read_text(encoding="utf-8"))
    png = (lentes.DATOS / slug / "luz.png").read_bytes()
    assert len(png) < 50_000  # decenas de KB como mucho: viaja como data URL
    ancho, alto, _ = luz.leer_png(png)
    assert (ancho, alto) == (d["pixeles"]["ancho"], d["pixeles"]["alto"])
    r = d["rectangulo"]
    assert abs((r["este"] - r["oeste"]) / d["paso_grados"] - ancho) < 0.01
    assert d["fuente"] and d["url"] and d["fecha_corte"] and d["fecha_consulta"] and d["licencia"]
    assert d["certeza"] == "≈" and len(d["fechas"]) == 12 and d["comuna"]["media"] is not None


def test_mejillones_en_el_mapa_el_tablero_y_el_mcp(monkeypatch):
    from hif import servidor_mcp
    from hif.zona import paginas
    monkeypatch.setattr(paginas, "disponible", lambda: False)
    m = herramientas.buscar_proyectos("industria", -23.0910, -70.4114, comuna="Mejillones", permisos=[])
    capa = next(c for c in m["capas"] if c["id"] == "luz")
    assert capa["imagen"]["url"].startswith("data:image/png;base64,")
    sin = next(c for c in servidor_mcp._sin_geometria(m["capas"]) if c["id"] == "luz")
    assert "url" not in sin["imagen"] and "geojson" not in sin and sin["imagen"]["oeste"] == capa["imagen"]["oeste"]

    t = herramientas.indicadores("industria", "Mejillones")
    luces = [c for c in t["tablero"] if c["indicador"] == "Radiancia nocturna (VIIRS)"]
    assert len(luces) == 1 and luces[0]["dimension"] == "ruido_luz" and "Mejillones" in luces[0]["valor"]
