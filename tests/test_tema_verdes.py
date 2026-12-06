"""Capa «Plazas y parques» del globo (#113): hif/zona/temas/areas_verdes.py y scripts/precargar_areas_verdes.py. Sin red."""
import importlib.util
import json
import struct
import sys
from pathlib import Path

import pytest

from hif.zona import herramientas, lentes
from hif.zona.temas import Zona
from hif.zona.temas import areas_verdes

RAIZ = Path(__file__).resolve().parents[1]
SCRIPTS = RAIZ / "scripts"
sys.path.insert(0, str(SCRIPTS))  # el script importa los lectores de shapefile de su carpeta
spec = importlib.util.spec_from_file_location("precargar_areas_verdes", SCRIPTS / "precargar_areas_verdes.py")
pav = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pav)

LENTES = ("estacion-central", "mejillones", "calbuco", "colina")
COLOR_PROTEGIDA = {"#00b894", "#00a888"}


@pytest.fixture(autouse=True)
def sin_firecrawl(monkeypatch):
    from hif.zona import paginas
    monkeypatch.setattr(paginas, "disponible", lambda: False)


def _zona(slug: str, radio_m: int = 0) -> Zona:
    p = lentes.precargas()[slug]
    return Zona(slug=slug, comuna=p["comuna"], lente=p["lente"], fecha=p["generado"], lat=p["centroide"][0],
                lon=p["centroide"][1], radio_m=radio_m)


# ---------- la capa, con lo precargado ----------

@pytest.mark.parametrize("slug", LENTES)
def test_cada_lente_tiene_su_capa_de_plazas_y_parques(slug):
    [capa] = areas_verdes.capas(_zona(slug))
    assert capa["id"] == "areas_verdes" and capa["titulo"] == "Plazas y parques" and capa["tipo"] == "area_verde"
    assert capa["certeza"] == "aproximado" and capa["visible"] is False
    assert capa["color"] not in COLOR_PROTEGIDA and capa["color"].startswith("#")
    assert "OpenStreetMap" in capa["fuente"] and capa["url"].startswith("https://") and capa["fecha"]
    assert capa["total"] == len(capa["geojson"]["features"]) > 0
    for f in capa["geojson"]["features"]:
        p = f["properties"]
        assert f["geometry"]["type"] in ("Polygon", "MultiPolygon")
        assert p["tipo"] == "area_verde" and p["estado"] is None and p["certeza"] == "≈"
        assert p["nombre"] and p["fuente"] and p["fecha"] and p["url"].startswith("https://www.openstreetmap.org/")
        assert p["detalle"].endswith("m²") and p["superficie_m2"] > 0


def test_el_radio_no_corta_las_plazas_y_en_santiago_se_ve_toda_la_ciudad():
    toda = areas_verdes.capas(_zona("estacion-central"))[0]
    cerca = areas_verdes.capas(_zona("estacion-central", radio_m=800))[0]
    assert cerca["total"] == toda["total"]  # el radio es para contar, no para esconder
    propias = len(herramientas._leer("estacion-central", areas_verdes.ARCHIVO)["features"])
    assert toda["total"] > 10 * propias  # las de las 34 comunas, no solo las de Estación Central
    ids = [f["properties"]["id"] for f in toda["geojson"]["features"]]
    assert len(ids) == len(set(ids))
    assert len(areas_verdes.capas(_zona("colina"))[0]["geojson"]["features"]) == propias_colina()


def propias_colina() -> int:
    return len(herramientas._leer("colina", areas_verdes.ARCHIVO)["features"])


def test_sin_precarga_no_hay_capa(monkeypatch):
    assert areas_verdes.capas(Zona(slug="", comuna="Ñuñoa", lente="ciudad")) == []
    monkeypatch.setattr(herramientas, "_leer", lambda slug, archivo: None)
    assert areas_verdes.capas(_zona("colina")) == []


def test_la_capa_llega_al_mapa_de_buscar_proyectos():
    lat, lon = lentes.precargas()["estacion-central"]["centroide"]
    m = herramientas.buscar_proyectos("ciudad", lat, lon, comuna="Estación Central", permisos=[])
    capa = next(c for c in m["capas"] if c["id"] == "areas_verdes")
    assert capa["total"] > 0
    assert not any(p.get("tipo") == "area_verde" for p in m["proyectos"])  # una plaza no es un proyecto


@pytest.mark.parametrize("slug", LENTES)
def test_la_precarga_trae_fuente_fecha_y_certeza_y_es_chica(slug):
    ruta = RAIZ / "data" / "lentes" / slug / "areas_verdes.geojson"
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    m = datos["metadata"]
    for clave in ("fuente", "url", "licencia", "fecha_corte", "fecha_consulta", "certeza", "comuna", "nota"):
        assert m[clave], clave
    assert m["certeza"] == "aproximado" and "ODbL" in m["licencia"]
    assert m["total"] == len(datos["features"]) == sum(m["por_clase"].values())
    assert m["superficie_m2"] == sum(f["properties"]["superficie_m2"] for f in datos["features"])
    assert ruta.stat().st_size < 200_000


# ---------- el script de precarga, con un shapefile armado aquí ----------

def _anillo(x0: float, y0: float, lado: float) -> list[list[float]]:
    """Cuadrado en sentido horario (exterior en shapefile y en Esri)."""
    return [[x0, y0], [x0, y0 + lado], [x0 + lado, y0 + lado], [x0 + lado, y0], [x0, y0]]


def _shp_shx(geometrias: list[list[list]]) -> tuple[bytes, bytes]:
    shp, shx, pos = b"", b"", 100
    for n, anillos in enumerate(geometrias, 1):
        puntos = [p for a in anillos for p in a]
        partes, i = [], 0
        for a in anillos:
            partes.append(i)
            i += len(a)
        xs, ys = [p[0] for p in puntos], [p[1] for p in puntos]
        contenido = (struct.pack("<i4d2i", 5, min(xs), min(ys), max(xs), max(ys), len(anillos), len(puntos))
                     + struct.pack(f"<{len(partes)}i", *partes) + b"".join(struct.pack("<2d", *p) for p in puntos))
        reg = struct.pack(">2i", n, len(contenido) // 2) + contenido
        shx += struct.pack(">2i", pos // 2, len(contenido) // 2)
        shp += reg
        pos += len(reg)
    return b"\0" * 100 + shp, b"\0" * 100 + shx


def _dbf(filas: list[tuple[str, str, str]]) -> bytes:
    campos = [("osm_id", 12), ("fclass", 28), ("name", 40)]
    cab = struct.pack("<B3BIHH20x", 3, 126, 12, 6, len(filas), 32 + 32 * len(campos) + 1,
                      1 + sum(w for _, w in campos))
    desc = b"".join(n.encode().ljust(11, b"\0") + b"C" + b"\0" * 4 + bytes([w, 0]) + b"\0" * 14 for n, w in campos)
    cuerpo = b"".join(b" " + b"".join(str(v).encode("utf-8").ljust(w)[:w] for v, (_, w) in zip(f, campos))
                      for f in filas)
    return cab + desc + b"\x0d" + cuerpo


def _capa(carpeta: Path, nombre: str, filas: list[tuple[str, str, str]], geometrias: list[list[list]]) -> None:
    shp, shx = _shp_shx(geometrias)
    (carpeta / f"{nombre}.shp").write_bytes(shp)
    (carpeta / f"{nombre}.shx").write_bytes(shx)
    (carpeta / f"{nombre}.dbf").write_bytes(_dbf(filas))
    (carpeta / f"{nombre}.cpg").write_text("UTF-8")


@pytest.fixture
def extracto(tmp_path):
    """Una comuna de ~1,1 km de lado cerca de Calbuco con dos plazas, unos juegos, una cancha y un parque afuera."""
    carpeta = tmp_path / "geofabrik"
    carpeta.mkdir()
    _capa(carpeta, "gis_osm_adminareas_a_free_1",
          [("1", "admin_level6", "Llanquihue"), ("2", "admin_level8", "Villa Prueba")],
          [[_anillo(-73.20, -41.80, 0.10)], [_anillo(-73.14, -41.78, 0.01)]])
    _capa(carpeta, "gis_osm_pois_a_free_1",
          [("10", "park", "Plaza Uno"), ("11", "playground", ""), ("12", "pitch", "Cancha"),
           ("13", "park", "Parque Afuera"), ("14", "park", "Plaza Dos")],
          [[_anillo(-73.138, -41.778, 0.001)], [_anillo(-73.135, -41.775, 0.0002)], [_anillo(-73.137, -41.772, 0.001)],
           [_anillo(-73.10, -41.75, 0.002)], [_anillo(-73.133, -41.773, 0.0005)]])
    (carpeta / "extracto.json").write_text(json.dumps({"url": "https://ejemplo/chile-261130-free.shp.zip",
                                                       "fecha": "2026-11-30"}), encoding="utf-8")
    return carpeta


def test_el_script_toma_las_plazas_y_juegos_de_la_comuna(extracto):
    limite, osm_id = pav.limite_comuna(extracto, "villa prueba")
    assert osm_id == "2"
    feats = pav.plazas_y_parques(extracto, limite)
    assert [f["properties"]["nombre"] for f in feats] == ["Plaza Uno", "Plaza Dos", ""]  # de mayor a menor superficie
    assert [f["properties"]["clase"] for f in feats] == ["park", "park", "playground"]
    # 0,001° × 0,001° a 41,8° S ≈ 83 m × 111 m
    assert 8_500 < feats[0]["properties"]["superficie_m2"] < 10_000
    with pytest.raises(SystemExit):
        pav.limite_comuna(extracto, "Comuna que no está")


def test_el_script_reutiliza_las_capas_bajadas_sin_salir_a_la_red(extracto, monkeypatch):
    monkeypatch.setattr(pav, "_RangoHTTP", lambda *a, **k: pytest.fail("no debía salir a la red"))
    assert pav.bajar_capas(extracto) == "2026-11-30"


def test_armar_y_anotar_la_fuente(extracto, tmp_path, monkeypatch):
    lente = tmp_path / "data" / "lentes" / "villa-prueba"
    lente.mkdir(parents=True)
    (lente / "resumen.json").write_text(json.dumps({"comuna": "Villa Prueba"}), encoding="utf-8")
    (lente / "fuentes.json").write_text(json.dumps([{"id": "seia", "nombre": "SEIA (https://seia.cl)"}]) + "\n",
                                        encoding="utf-8")
    monkeypatch.setattr(pav, "RAIZ", tmp_path)
    datos = pav.armar("villa-prueba", extracto, "2026-11-30", hoy="2026-12-06")
    m = datos["metadata"]
    assert m["total"] == 3 and m["por_clase"] == {"park": 2, "playground": 1}
    assert m["fecha_corte"] == "2026-11-30" and m["fecha_consulta"] == "2026-12-06" and m["certeza"] == "aproximado"
    pav.anotar_fuente("villa-prueba", datos)
    pav.anotar_fuente("villa-prueba", datos)  # reemplaza, no duplica
    texto = (lente / "fuentes.json").read_text(encoding="utf-8")
    fuentes = json.loads(texto)
    assert texto.endswith("\n")  # el final del archivo queda como estaba
    assert [f["id"] for f in fuentes] == ["seia", "areas_verdes"]
    assert fuentes[1]["registros"] == 3 and fuentes[1]["leido"] == "2026-12-06"
    assert fuentes[1]["nombre"].endswith("(https://download.geofabrik.de/south-america/chile/)")


def test_simplificar_superficie_y_fecha():
    # un cuadrado de ~100 m con puntos de más en un lado: quedan las 4 esquinas y el cierre
    lado = 0.0009
    anillo = [[-73.0, -41.0], [-73.0, -41.0 + lado / 2], [-73.0, -41.0 + lado], [-73.0 + lado, -41.0 + lado],
              [-73.0 + lado, -41.0], [-73.0, -41.0]]
    geo = {"type": "Polygon", "coordinates": [anillo]}
    assert len(pav.simplificar(geo)["coordinates"][0]) == 5
    assert 7_000 < pav.superficie_m2(geo) < 8_000  # ~75 m × ~99 m
    adentro = [[-72.9997, -40.9997], [-72.9997, -40.9994], [-72.9994, -40.9994], [-72.9994, -40.9997],
               [-72.9997, -40.9997]]
    con_hoyo = {"type": "Polygon", "coordinates": [anillo, adentro]}
    hoyo = pav.superficie_m2({"type": "Polygon", "coordinates": [adentro]})
    assert pav.superficie_m2(con_hoyo) == pytest.approx(pav.superficie_m2(geo) - hoyo)
    assert pav.fecha_extracto("https://x/chile-261130-free.shp.zip") == "2026-11-30"
    assert pav.fecha_extracto("chile-latest-free.shp.zip") == ""
