"""Capa Cielo (#39): índice de cambio en un polígono, imagen_satelital con caché y cliente STAC sin red."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from hif.lentes import cielo

# Malla de 10 × 10 píxeles de 0,0001° (≈ 10 m), con la esquina noroeste en (-73, -41.7).
T = {"oeste": -73.0, "norte": -41.7, "paso_x": 0.0001, "paso_y": 0.0001}
# Cuadrado que cubre las columnas 2–5 y las filas 2–5 (16 píxeles).
CUADRADO = {"type": "Polygon", "coordinates": [[[-72.9998, -41.7002], [-72.9994, -41.7002], [-72.9994, -41.7006],
                                                [-72.9998, -41.7006], [-72.9998, -41.7002]]]}


def rejilla(valor=0.1, n=10):
    return [[valor] * n for _ in range(n)]


def pintar(g, filas, cols, valor):
    for f in filas:
        for c in cols:
            g[f][c] = valor
    return g


def test_pixeles_dentro_del_cuadrado():
    px = cielo.pixeles_dentro(CUADRADO, 10, 10, T)
    assert len(px) == 16
    assert {f for f, _ in px} == {2, 3, 4, 5} and {c for _, c in px} == {2, 3, 4, 5}


def test_poligono_con_agujero_y_multipoligono():
    agujero = [[-72.9997, -41.7003], [-72.9995, -41.7003], [-72.9995, -41.7005], [-72.9997, -41.7005],
               [-72.9997, -41.7003]]
    con_agujero = {"type": "Polygon", "coordinates": CUADRADO["coordinates"] + [agujero]}
    assert len(cielo.pixeles_dentro(con_agujero, 10, 10, T)) == 12
    multi = {"type": "MultiPolygon", "coordinates": [CUADRADO["coordinates"], con_agujero["coordinates"]]}
    assert len(cielo.pixeles_dentro(multi, 10, 10, T)) == 16
    with pytest.raises(ValueError):
        cielo.en_poligono(0, 0, {"type": "Point", "coordinates": [0, 0]})



def test_brillo_cambia_solo_dentro_del_poligono_cuenta():
    antes = {b: rejilla(0.1) for b in ("blue", "green", "red")}
    # Después: la mitad del cuadrado (filas 2–3) se aclara y fuera del polígono también cambia todo (no debe contar).
    despues = {b: pintar(rejilla(0.5), range(2, 6), range(2, 6), 0.1) for b in ("blue", "green", "red")}
    for b in despues:
        pintar(despues[b], range(2, 4), range(2, 6), 0.3)
    r = cielo.indice_cambio(antes, despues, CUADRADO, T)
    assert r["bandas"] == ["blue", "green", "red"]
    assert r["pixeles_poligono"] == 16 and r["pixeles_validos"] == 16
    assert r["pct_cambio"] == 50.0 and r["pct_sube"] == 50.0 and r["pct_baja"] == 0.0
    assert r["media_antes"] == pytest.approx(0.1) and r["diferencia"] == pytest.approx(0.1)
    assert r["area_ha"] == pytest.approx(0.15, abs=0.005)  # 16 píxeles de ~8,3 × 11,1 m a 41,7° S


def test_malla_en_metros_utm():
    t = {"oeste": 600_000, "norte": 5_380_000, "paso_x": 10, "paso_y": 10, "unidades": "m"}
    cuadro = {"type": "Polygon", "coordinates": [[[600_020, 5_379_980], [600_060, 5_379_980], [600_060, 5_379_940],
                                                  [600_020, 5_379_940], [600_020, 5_379_980]]]}
    r = cielo.indice_cambio({"nir": rejilla(0.0)}, {"nir": rejilla(0.2)}, cuadro, t, bandas=["nir"])
    assert r["pixeles_validos"] == 16 and r["area_ha"] == 0.16 and r["pct_sube"] == 100.0


def test_ndvi_detecta_perdida_de_vegetacion():
    antes = {"nir": rejilla(0.5), "red": rejilla(0.1)}            # NDVI ≈ 0,67
    despues = {"nir": pintar(rejilla(0.5), range(2, 6), range(2, 6), 0.2), "red": rejilla(0.1)}  # NDVI ≈ 0,33
    r = cielo.indice_cambio(antes, despues, CUADRADO, T, indice="ndvi")
    assert r["bandas"] == ["nir", "red"] and r["umbral"] == 0.15
    assert r["pct_baja"] == 100.0 and r["diferencia"] == pytest.approx(-1 / 3, abs=1e-3)
    assert "bajó en el 100% del polígono" in cielo.lectura(r)


def test_sin_dato_se_descarta_y_sin_pixeles_no_inventa():
    antes = {"nir": pintar(rejilla(0.1), range(2, 4), range(2, 6), None)}
    despues = {"nir": rejilla(0.1)}
    r = cielo.indice_cambio(antes, despues, CUADRADO, T, bandas=["nir"])
    assert r["pixeles_validos"] == 8 and r["pct_cambio"] == 0.0
    vacio = cielo.indice_cambio({"nir": rejilla(None)}, despues, CUADRADO, T, bandas=["nir"])
    assert vacio["pixeles_validos"] == 0 and vacio["diferencia"] is None
    assert "sin lectura satelital" in cielo.lectura(vacio)


def test_mallas_distintas_se_rechazan():
    with pytest.raises(ValueError, match="no calza"):
        cielo.indice_cambio({"nir": rejilla()}, {"nir": rejilla(n=9)}, CUADRADO, T, bandas=["nir"])
    with pytest.raises(ValueError, match="dos bandas"):
        cielo.indice_cambio({"nir": rejilla()}, {"nir": rejilla()}, CUADRADO, T, indice="ndvi", bandas=["nir"])
    with pytest.raises(ValueError, match="desconocido"):
        cielo.indice_cambio({"nir": rejilla()}, {"nir": rejilla()}, CUADRADO, T, indice="ndwi")


def test_lectura_dice_siempre_que_es_indicativa():
    r = {"indice": "brillo", "pixeles_validos": 100, "pct_cambio": 4.0, "pct_sube": 2.0, "pct_baja": 2.0,
         "area_ha": 1.0}
    assert cielo.lectura(r, "2025-01-10", "2026-11-20") == (
        "Entre 2025-01-10 y 2026-11-20, no se ve un cambio apreciable. Es una inferencia satelital, indicativa.")
    assert "cambio extenso" in cielo.lectura(r | {"pct_cambio": 45.0, "pct_sube": 40.0, "pct_baja": 5.0})
    # Pocas balsas en una concesión grande: bajo el 10% pero más de 1 ha → se informa como localizado.
    mar = r | {"pct_cambio": 6.4, "pct_sube": 6.3, "pct_baja": 0.1, "area_ha": 36.0}
    assert cielo.lectura(mar) == ("Entre las dos fechas, el brillo subió en el 6% del polígono, unas 2,3 ha "
                                  "(cambio localizado). Es una inferencia satelital, indicativa.")


# ---------- imagen_satelital ----------

RESULTADO = {
    "tipo_dato": cielo.TIPO_DATO,
    "escenas": {
        "antes": {"id": "S2A_X_20190330", "fecha": "2019-03-30", "nubes_escena_pct": 3.1, "nubes_poligono_pct": 0.0,
                  "stac": "https://earth-search.aws.element84.com/v1/collections/sentinel-2-c1-l2a/items/S2A_X"},
        "despues": {"id": "S2B_X_20260102", "fecha": "2026-01-02", "nubes_escena_pct": 12.0,
                    "nubes_poligono_pct": 4.5, "stac": "https://earth-search…/S2B_X"},
    },
    "limites_imagen": [[-41.71, -73.0], [-41.70, -72.99]],
    "calculado": "2026-12-05T12:00:00+00:00",
}


def _sitio(base: Path, lugar: str, **extra) -> Path:
    carpeta = base / lugar / "cielo"
    carpeta.mkdir(parents=True)
    sitio = {"lugar": lugar, "lente": "mar", "indice": "brillo", "bandas": ["nir"],
             "proyecto": {"id": "123", "nombre": "Centro de cultivo Ejemplo"}, "certeza_poligono": "✔",
             "origen_poligono": "Concesión SUBPESCA (sintética)", "poligono": CUADRADO,
             "antes": {"ventana": ["2018-12-01", "2019-03-31"]},
             "despues": {"ventana": ["2025-12-01", "2026-03-31"]}} | extra
    (carpeta / "sitio.json").write_text(json.dumps(sitio), encoding="utf-8")
    return carpeta


def _cache(carpeta: Path):
    r = cielo.indice_cambio({"nir": rejilla(0.02)}, {"nir": pintar(rejilla(0.02), range(2, 6), range(2, 6), 0.2)},
                            CUADRADO, T, bandas=["nir"])
    sitio = json.loads((carpeta / "sitio.json").read_text(encoding="utf-8"))
    (carpeta / "resultado.json").write_text(json.dumps(RESULTADO | {"indice": r, "sitio_clave": cielo.sitio_clave(sitio)}),
                                            encoding="utf-8")
    (carpeta / "antes.png").write_bytes(b"png")
    (carpeta / "despues.png").write_bytes(b"png")


def test_imagen_satelital_lee_la_cache_sin_red(tmp_path, monkeypatch):
    _cache(_sitio(tmp_path, "calbuco"))
    monkeypatch.setattr(cielo, "_calcular_en_vivo", lambda *a: pytest.fail("no debía consultar en vivo"))

    for consulta in ("123", "centro de cultivo ejemplo", "Calbuco", "mar"):
        out = cielo.imagen_satelital(consulta, base=tmp_path)
        assert out["estado"] == "listo", consulta
    assert out["tipo_dato"] == "inferencia satelital, indicativa" and out["certeza"] == "≈"
    assert out["antes"] == {"fecha": "2019-03-30", "imagen": "data/lentes/calbuco/cielo/antes.png",
                            "url": "/api/cielo/calbuco/antes.png",
                            "escena": "S2A_X_20190330", "nubes_escena_pct": 3.1, "nubes_poligono_pct": 0.0,
                            "stac": RESULTADO["escenas"]["antes"]["stac"]}
    assert out["despues"]["imagen"] == "data/lentes/calbuco/cielo/despues.png"
    assert out["indice"]["pct_sube"] == 100.0 and out["limites_imagen"] == RESULTADO["limites_imagen"]
    assert out["lectura"].startswith("Entre 2019-03-30 y 2026-01-02, el brillo subió en el 100%")
    assert out["advertencias"][0].startswith("Inferencia satelital, indicativa")
    assert any("16 píxeles" in a for a in out["advertencias"])  # menos de 25 → lectura débil
    assert any("4.5% del polígono con nube" in a for a in out["advertencias"])
    assert out["fuente"]["producto"].startswith("Sentinel-2")


def test_poligono_aproximado_se_advierte(tmp_path):
    _cache(_sitio(tmp_path, "mejillones", certeza_poligono="≈", lente="industria"))
    out = cielo.imagen_satelital("mejillones", base=tmp_path)
    assert out["certeza_poligono"] == "≈" and any("aproximada" in a for a in out["advertencias"])


def test_sin_cache_consulta_en_vivo_y_si_falla_queda_pendiente(tmp_path, monkeypatch):
    carpeta = _sitio(tmp_path, "calbuco")
    llamadas = []

    def falso(c, sitio):
        llamadas.append(c)
        _cache(c)
        return json.loads((c / "resultado.json").read_text(encoding="utf-8"))

    monkeypatch.setattr(cielo, "_calcular_en_vivo", falso)
    assert cielo.imagen_satelital("calbuco", base=tmp_path)["estado"] == "listo" and llamadas == [carpeta]

    (carpeta / "resultado.json").unlink()
    monkeypatch.setattr(cielo, "_calcular_en_vivo", lambda *a: None)  # sin extra o sin red
    out = cielo.imagen_satelital("calbuco", base=tmp_path)
    assert out["estado"] == "pendiente" and "sin dato" in out["mensaje"] and out["tipo_dato"] == cielo.TIPO_DATO
    assert cielo.imagen_satelital("calbuco", base=tmp_path, en_vivo=False)["estado"] == "pendiente"


def test_pendiente_y_sin_sitio(tmp_path):
    _sitio(tmp_path, "estacion-central", lente="ciudad", poligono=None, proyecto={"id": None, "nombre": None},
           pendiente=["Elegir el proyecto"])
    out = cielo.imagen_satelital("estacion-central", base=tmp_path)
    assert out["estado"] == "pendiente" and out["pendiente"] == ["Elegir el proyecto"]

    nada = cielo.imagen_satelital("Proyecto que no existe", base=tmp_path)
    assert nada["estado"] == "sin_sitio" and nada["tipo_dato"] == cielo.TIPO_DATO
    assert nada["sitios_disponibles"] == ["estacion-central: pendiente"]
    assert cielo.imagen_satelital("", base=tmp_path)["estado"] == "sin_sitio"
    assert cielo.imagen_satelital("x", base=tmp_path / "no-existe")["estado"] == "sin_sitio"


def test_sitios_del_repo():
    """Los tres sitios con caché: la demo no depende de la red."""
    for lugar, certeza in (("mejillones", "≈"), ("calbuco", "✔"), ("estacion-central", "≈")):
        out = cielo.imagen_satelital(lugar, en_vivo=False)
        assert out["estado"] == "listo", lugar
        assert out["certeza_poligono"] == certeza and out["tipo_dato"] == cielo.TIPO_DATO
        assert out["antes"]["fecha"] < out["despues"]["fecha"]
        assert out["antes"]["stac"].startswith("https://earth-search.aws.element84.com/v1/collections/sentinel-2-c1-l2a")
        assert out["indice"]["pixeles_validos"] >= cielo.PIXELES_MINIMOS
        sitio = json.loads((cielo.BASE / lugar / "cielo" / "sitio.json").read_text(encoding="utf-8"))
        assert sitio["proyecto"]["nombre"] and sitio["origen_poligono"] and sitio["fuentes"]


def test_herramienta_para_claude():
    assert cielo.HERRAMIENTA["name"] == "imagen_satelital"
    assert cielo.HERRAMIENTA["input_schema"]["required"] == ["proyecto"]
    assert "indicativa" in cielo.HERRAMIENTA["description"]


# ---------- cielo_stac, sin red: COG locales en UTM y un cliente STAC falso ----------

class _Asset:
    def __init__(self, href, escala=None):
        self.href = href
        self.extra_fields = {"raster:bands": [{"scale": 0.0001, "offset": -0.1}]} if escala else {}


class _Item:
    def __init__(self, ident, fecha, nubes, assets):
        from datetime import datetime, timezone
        self.id, self.assets = ident, assets
        self.datetime = datetime.fromisoformat(fecha).replace(tzinfo=timezone.utc)
        self.properties = {"eo:cloud_cover": nubes, "proj:code": "EPSG:32718"}

    def get_self_href(self):
        return f"https://stac.falso/items/{self.id}"


class _Cliente:
    def __init__(self, por_ventana):
        self.por_ventana = por_ventana

    def search(self, datetime, **_):
        cliente = self

        class _B:
            def items(self):
                return iter(cliente.por_ventana[datetime])
        return _B()


def test_preparar_elige_la_escena_despejada_y_enmascara_nubes(tmp_path):
    rasterio = pytest.importorskip("rasterio")
    pytest.importorskip("pystac_client")
    import numpy as np
    from rasterio.transform import from_origin
    from rasterio.warp import transform_geom

    from hif.lentes import cielo_stac

    # Malla UTM 18S de 40 × 40 píxeles de 10 m; SCL a 20 m (20 × 20).
    oeste, norte = 640_000, 5_380_000
    poli_utm = {"type": "Polygon", "coordinates": [[[oeste + 100, norte - 100], [oeste + 300, norte - 100],
                                                    [oeste + 300, norte - 300], [oeste + 100, norte - 300],
                                                    [oeste + 100, norte - 100]]]}
    poli = transform_geom("EPSG:32718", "EPSG:4326", poli_utm)

    def tif(nombre, datos, paso=10, dtype="uint16"):
        ruta = tmp_path / f"{nombre}.tif"
        with rasterio.open(ruta, "w", driver="GTiff", width=datos.shape[-1], height=datos.shape[-2],
                           count=1 if datos.ndim == 2 else datos.shape[0], dtype=dtype, crs="EPSG:32718",
                           transform=from_origin(oeste, norte, paso, paso)) as dst:
            dst.write(datos if datos.ndim == 3 else datos[None])
        return str(ruta)

    def escena(ident, fecha, nubes, nir_dn, scl_valor):
        scl = np.full((20, 20), 6, dtype="uint8")  # 6 = agua
        scl[5:10, 5:10] = scl_valor               # un cuarto del polígono (20 m × 5 = 100 m)
        return _Item(ident, fecha, nubes, {
            "nir": _Asset(tif(f"{ident}_nir", np.full((40, 40), nir_dn, dtype="uint16")), escala=True),
            "scl": _Asset(tif(f"{ident}_scl", scl, paso=20, dtype="uint8")),
            "visual": _Asset(tif(f"{ident}_vis", np.full((3, 40, 40), 90, dtype="uint8"), dtype="uint8")),
        })

    nublada = escena("A_nublada", "2019-01-10", 1.0, 1000, 9)     # poca nube en la escena, pero sobre el polígono
    despejada = escena("A_despejada", "2019-02-10", 20.0, 1000, 6)
    despues = escena("B", "2026-01-02", 5.0, 3000, 8)             # nube en un cuarto del polígono
    cliente = _Cliente({"2018-12-01/2019-03-31": [nublada, despejada], "2025-12-01/2026-03-31": [despues]})
    sitio = {"poligono": poli, "indice": "brillo", "bandas": ["nir"], "margen_m": 0,
             "antes": {"ventana": ["2018-12-01", "2019-03-31"]}, "despues": {"ventana": ["2025-12-01", "2026-03-31"]}}

    r = cielo_stac.preparar(tmp_path, sitio, cliente=cliente)
    assert r["escenas"]["antes"]["id"] == "A_despejada" and r["escenas"]["antes"]["nubes_poligono_pct"] == 0.0
    assert r["escenas"]["despues"]["nubes_poligono_pct"] == 25.0
    i = r["indice"]
    assert i["pixeles_poligono"] == 400 and i["pixeles_validos"] == 300          # el cuarto nublado no cuenta
    assert i["media_antes"] == pytest.approx(0.0) and i["media_despues"] == pytest.approx(0.2)  # DN×1e-4 − 0,1
    assert i["pct_sube"] == 100.0
    assert (tmp_path / "antes.png").exists() and (tmp_path / "despues.png").exists()
    assert json.loads((tmp_path / "resultado.json").read_text(encoding="utf-8"))["tipo_dato"] == cielo.TIPO_DATO
    assert r["escenas"]["antes"]["stac"] == "https://stac.falso/items/A_despejada"


# ---------- integración: agente de zonas, contrato, API y MCP ----------

@pytest.fixture
def zona_sin_red(monkeypatch):
    from hif.zona import llm, recolectar
    from hif.zona.tipos import Lugar
    lugar = Lugar("Calbuco", -41.77, -73.13, comuna="Calbuco", region="CL-LL", region_nombre="Región de Los Lagos",
                  nombre="Calbuco", alcance="comuna")
    monkeypatch.setattr(llm, "disponible", lambda: False)
    monkeypatch.setattr(recolectar, "geocodificar", lambda texto: lugar)
    monkeypatch.setattr(recolectar, "RECOLECTORES", ())
    monkeypatch.setattr(cielo, "_calcular_en_vivo", lambda *a: pytest.fail("el flujo del chat no consulta en vivo"))


def test_herramienta_de_zona_por_id_seia_o_comuna():
    from hif.zona import herramientas
    m = herramientas.imagen_satelital("seia:2131976603", en_vivo=False)
    assert m["estado"] == "listo" and m["lugar"] == "mejillones"
    assert herramientas.imagen_satelital(zona="Calbuco", en_vivo=False)["lugar"] == "calbuco"
    ec = herramientas.imagen_satelital(zona="Estación Central", en_vivo=False)
    assert ec["estado"] == "listo" and ec["proyecto"]["id"] == "2140899836"
    assert herramientas.imagen_satelital("seia:1", en_vivo=False)["estado"] == "sin_sitio"


def test_flujo_de_zona_emite_cielo_y_el_contrato_lo_trae_aparte(zona_sin_red):
    from hif.zona import contrato, investigar
    eventos = list(investigar.investigar("¿Qué le pasa al mar?", "Calbuco", "vivo_aqui"))
    ev = next(e for e in eventos if e["evento"] == "cielo")
    assert ev["estado"] == "listo" and ev["tipo_dato"] == cielo.TIPO_DATO
    r = contrato.preguntar("¿Qué le pasa al mar?", "vecino", "Calbuco")
    assert r["cielo"]["lugar"] == "calbuco" and r["cielo"]["antes"]["url"] == "/api/cielo/calbuco/antes.png"
    assert "evento" not in r["cielo"]
    assert not any("satelital" in (f.get("titulo") or "").lower() for f in r["fuentes"])  # no se cita como dato
    assert contrato.preguntar("¿Qué van a construir cerca de mi casa?", "vecino")["cielo"] is None


def test_api_de_zonas_sirve_la_herramienta_y_las_miniaturas():
    from starlette.testclient import TestClient
    from hif.zona import api
    cliente = TestClient(api.app)
    r = cliente.get("/api/herramientas/imagen_satelital", params={"zona": "Mejillones"}).json()
    assert r["estado"] == "listo" and r["certeza_poligono"] == "≈"
    assert cliente.get("/api/herramientas/imagen_satelital").status_code == 400
    png = cliente.get(r["antes"]["url"])
    assert png.status_code == 200 and png.headers["content-type"] == "image/png" and png.content[:4] == b"\x89PNG"
    assert cliente.get("/api/cielo/mejillones/sitio.json").status_code == 404
    assert cliente.get("/api/cielo/..%2F..%2Fpyproject.toml/antes.png").status_code == 404


def test_mcp_imagen_satelital():
    from hif import servidor_mcp
    r = servidor_mcp.imagen_satelital(zona="Calbuco")
    assert r["estado"] == "listo" and r["tipo_dato"] == cielo.TIPO_DATO
    assert r["antes"]["stac"].startswith("https://earth-search.aws.element84.com/")
    assert servidor_mcp.imagen_satelital()["error"]["code"] == "missing_argument"
    assert "INDICATIVE" in servidor_mcp.imagen_satelital.__doc__


# ---------- lo que salió de la revisión ----------

def test_lectura_separa_lo_que_sube_de_lo_que_baja():
    r = {"indice": "brillo", "pixeles_validos": 3597, "pct_cambio": 24.4, "pct_sube": 19.2, "pct_baja": 5.2,
         "area_ha": 36.0}
    assert cielo.lectura(r) == ("Entre las dos fechas, el brillo subió en el 19% del polígono, unas 6,9 ha, y bajó "
                                "en otro 5% (cambio parcial). Es una inferencia satelital, indicativa.")


def test_atribucion_de_copernicus():
    assert cielo.atribucion("2018-09-16", "2025-09-19") == "Contiene datos modificados de Copernicus Sentinel 2018–2025."
    assert cielo.atribucion("2025-01-01", "2025-03-01") == "Contiene datos modificados de Copernicus Sentinel 2025."
    assert cielo.atribucion(None, None) == "Contiene datos modificados de Copernicus Sentinel."


def test_cache_vieja_se_advierte_o_se_recalcula(tmp_path, monkeypatch):
    carpeta = _sitio(tmp_path, "calbuco")
    _cache(carpeta)
    s = json.loads((carpeta / "sitio.json").read_text(encoding="utf-8"))
    s["despues"]["ventana"] = ["2024-12-01", "2025-03-31"]  # alguien cambió las fechas y no recalculó
    (carpeta / "sitio.json").write_text(json.dumps(s), encoding="utf-8")

    out = cielo.imagen_satelital("calbuco", base=tmp_path, en_vivo=False)
    assert out["estado"] == "listo" and any("otra versión de sitio.json" in a for a in out["advertencias"])
    assert out["atribucion"].startswith("Contiene datos modificados de Copernicus Sentinel")

    llamadas = []
    monkeypatch.setattr(cielo, "_calcular_en_vivo", lambda c, sitio: llamadas.append(c) or None)
    cielo.imagen_satelital("calbuco", base=tmp_path)  # en vivo: intenta recalcular; si falla, queda la vieja
    assert llamadas == [carpeta]


def test_cache_corrupta_no_rompe(tmp_path, monkeypatch):
    carpeta = _sitio(tmp_path, "calbuco")
    (carpeta / "resultado.json").write_text("{", encoding="utf-8")
    assert cielo.imagen_satelital("calbuco", base=tmp_path, en_vivo=False)["estado"] == "pendiente"


def test_centro_del_sitio():
    assert cielo.centro({"punto": {"lat": -23.0, "lon": -70.4, "radio_m": 250}}) == (-23.0, -70.4)
    lat, lon = cielo.centro({"poligono": CUADRADO})
    assert lat == pytest.approx(-41.7004) and lon == pytest.approx(-72.9996)
    assert cielo.centro({}) is None


def test_el_agente_no_muestra_un_sitio_lejano(monkeypatch):
    from hif.zona import investigar
    from hif.zona.tipos import Lugar
    ec = cielo.imagen_satelital("estacion-central", en_vivo=False)["centro"]
    cerca = Lugar("x", ec["lat"] + 0.003, ec["lon"], comuna="Estación Central", alcance="punto")
    lejos = Lugar("x", ec["lat"] + 0.05, ec["lon"], comuna="Estación Central", alcance="punto")  # ~5,5 km
    assert investigar._cielo("estacion-central", cerca, 500)["lugar"] == "estacion-central"
    assert investigar._cielo("estacion-central", lejos, 500) is None
    assert investigar._cielo("estacion-central", lejos, 0)["lugar"] == "estacion-central"  # la comuna entera
    assert investigar._cielo("", cerca, 500) is None
    monkeypatch.setattr(investigar.herramientas, "imagen_satelital", lambda **k: 1 / 0)
    assert investigar._cielo("estacion-central", cerca, 500) is None  # un error no bota las otras herramientas


def test_despues_se_elige_cerca_en_el_anio(monkeypatch):
    pytest.importorskip("rasterio")
    pytest.importorskip("pystac_client")
    import numpy as np
    from datetime import datetime, timezone

    from hif.lentes import cielo_stac

    def item(fecha):
        i = _Item(fecha, fecha, 10.0, {})
        return i

    nubes = {"2025-12-20": 0.0, "2025-10-01": 3.0, "2025-09-25": 40.0}
    monkeypatch.setattr(cielo_stac, "nubes_en_poligono", lambda it, m, d: (nubes[it.id], np.zeros((1, 1), bool)))
    candidatos = [item(f) for f in nubes]
    ref = datetime(2018, 9, 29, tzinfo=timezone.utc)
    elegido = cielo_stac.elegir(candidatos, None, None, "EPSG:32718", fecha_ref=ref)
    assert elegido[0].id == "2025-10-01"   # 3% de nube es tolerable y está a 2 días en el año; la de 40% no
    assert cielo_stac.elegir(candidatos, None, None, "EPSG:32718")[0].id == "2025-12-20"  # sin referencia: la más limpia
    assert cielo_stac._dias_del_anio(datetime(2025, 12, 20), datetime(2026, 1, 5)) == 16


def test_capa_cielo_en_el_mapa_del_contrato(zona_sin_red):
    from hif.zona import contrato
    r = contrato.preguntar("¿Qué le pasa al mar?", "vecino", "Calbuco")
    capa = next(c for c in r["mapa"]["capas"] if c["id"] == "cielo")
    assert capa["tipo"] == "imagen_satelital" and capa["certeza"] == "indicativo" and capa["visible"] is False
    assert "cielo" not in r["mapa"]["encender"]                      # apagada: no tapa los proyectos
    assert capa["geojson"]["type"] == "FeatureCollection"             # misma forma que las otras capas
    assert capa["geojson"]["features"][0]["geometry"]["type"] == "MultiPolygon"
    assert capa["imagenes"]["antes"]["url"] == "/api/cielo/calbuco/antes.png" and capa["limites"]
    assert capa["tipo_dato"] == cielo.TIPO_DATO and capa["atribucion"].startswith("Contiene datos modificados")
    assert "inferencia satelital, indicativa" in capa["titulo"]
    # sin sitio cerca, el mapa queda igual que antes
    from hif.zona import herramientas
    assert herramientas.capa_cielo(None) is None
    assert herramientas.capa_cielo({"estado": "pendiente"}) is None


# ---------- chat «Chile Claro» en modo --demo: sin red ni llaves, desde la caché ----------

def test_demo_del_chat_trae_cielo_en_el_mapa():
    from chatbot import demo
    for pregunta, lugar in (("¿Qué pasa con las salmoneras de Calbuco?", "calbuco"),
                            ("¿Qué proyectos vienen a Mejillones?", "mejillones"),
                            ("¿Pueden construir 30 pisos al lado?", "estacion-central")):
        c = demo.responder(pregunta, "vecino")["mapa"]["cielo"]
        assert c["antes"]["url"] == f"/api/cielo/{lugar}/antes.png", lugar
        assert c["tipo_dato"] == cielo.TIPO_DATO and c["lectura"].endswith("indicativa.") and c["limites"]
        assert c["atribucion"].startswith("Contiene datos modificados de Copernicus Sentinel")
    assert "mapa" not in demo.responder("hola", "vecino")


def test_demo_no_muestra_un_sitio_lejano_del_punto():
    from chatbot import demo
    assert demo._cielo({"lente": "estacion-central", "lat": -33.4535, "lon": -70.6905}) is not None  # ~300 m
    assert demo._cielo({"lente": "estacion-central", "lat": -33.50, "lon": -70.6905}) is None       # ~5 km
    assert demo._cielo({"lente": "no-existe"}) is None and demo._cielo({}) is None


def test_servidor_del_chat_sirve_las_miniaturas():
    from starlette.testclient import TestClient
    from chatbot import servidor
    cliente = TestClient(servidor.crear_app(modo_demo=True))
    r = cliente.get("/api/cielo/calbuco/despues.png")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.content[:4] == b"\x89PNG"
    assert cliente.get("/api/cielo/calbuco/sitio.json").status_code == 404
    assert cliente.get("/api/cielo/x/antes.png").status_code == 404
    p = cliente.post("/api/preguntar", json={"pregunta": "¿Qué pasa en Calbuco?", "perfil": "vecino"}).json()
    assert cliente.get(p["mapa"]["cielo"]["antes"]["url"]).status_code == 200
