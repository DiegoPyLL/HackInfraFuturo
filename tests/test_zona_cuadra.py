"""«Tu cuadra» (hif/zona/cuadra.py), la simulación de un edificio (simular.py, sol.py), los edificios de
OpenStreetMap (edificios.py), la altura que permite el plan (norma.py), la estimada desde satélite (alturas.py), los
colegios y el consultorio (capacidad.py) y sus rutas. Nada sale a la red: el INE, Overpass, GeoIDE, la BCN, el MINSAL
y Google se reemplazan por respuestas fijas."""

from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient

from hif.zona import alturas, api, capacidad, cuadra, edificios, geo, interpretar, llm, norma, simular, sol

# Un punto de Estación Central (la precarga tiene proyectos, salud, Carabineros y plazas).
LAT, LON = -33.4520, -70.6830


def _manzana(mid: int, dx: float, dy: float, lado: float = 80, **attrs) -> dict:
    """Una manzana cuadrada de `lado` metros con centro a (dx, dy) metros del punto, en el formato del servicio."""
    plano = geo.Plano(LAT, LON)
    m = lado / 2
    esquinas = [(dx - m, dy - m), (dx - m, dy + m), (dx + m, dy + m), (dx + m, dy - m), (dx - m, dy - m)]  # sentido del reloj
    base = {"MANZENT": mid, "NOM_COMUNA": "Estación Central", "n_per": 100, "n_hog": 40, "n_vp": 50, "n_edad_0_5": 10,
            "n_edad_6_13": 10, "n_edad_14_17": 5, "n_edad_60_mas": 20, "n_ocupado": 50, "n_transporte_auto": 10,
            "n_transporte_publico": 30, "n_transporte_camina": 10, "n_transporte_bicicleta": 0,
            "n_transporte_motocicleta": 0, "n_tipo_viv_depto": 25, "n_tipo_viv_casa": 25}
    return {"attributes": {**base, **attrs}, "geometry": {"rings": [[list(plano.a_grados(x, y)) for x, y in esquinas]]}}


@pytest.fixture
def ine(monkeypatch, tmp_path):
    """El servicio del INE responde con estas manzanas; la caché va a una carpeta temporal."""
    estado = {"features": [], "features_2017": [], "llamadas": 0, "falla": False}

    def falso(url, params):
        estado["llamadas"] += 1
        if estado["falla"]:
            raise RuntimeError("caído")
        assert url.endswith("/query") and params["geometryType"] == "esriGeometryEnvelope"
        if "Censo_2017" in url:
            assert "TOTAL_PERS" in params["outFields"]
            return {"features": estado["features_2017"]}
        return {"features": estado["features"]}

    monkeypatch.setattr(cuadra, "_get", falso)
    monkeypatch.setattr(cuadra, "CACHE", tmp_path / "cuadra")
    # GeoIDE sin zona en el punto, la BCN caída y el MINSAL sin territorio: cada test que los necesita los reemplaza
    estado["geoide"] = {"results": []}
    estado["territorio"] = {"features": []}
    monkeypatch.setattr(norma, "_get", lambda url, params: estado["geoide"] if url.endswith("/identify") else estado.get("zonas", {"features": []}))
    monkeypatch.setattr(norma, "_xml", lambda url, params: (_ for _ in ()).throw(RuntimeError("BCN caída")))
    monkeypatch.setattr(capacidad, "_get", lambda url, params: estado["territorio"])
    monkeypatch.setattr(edificios, "CACHE", tmp_path / "cuadra" / "edificios")
    monkeypatch.setattr(edificios, "PAUSA_S", 0)
    return estado


# ---------- geometría y sol ----------

def test_geometria_basica():
    cuadrado = [(0, 0), (10, 0), (10, 10), (0, 10)]
    assert geo.area([cuadrado]) == 100
    assert geo.area([cuadrado, [(2, 2), (4, 2), (4, 4), (2, 4)]]) == 96
    assert geo.centro(cuadrado) == (5, 5)
    assert geo.en_poligono(5, 5, [cuadrado]) and not geo.en_poligono(11, 5, [cuadrado])
    assert not geo.en_poligono(3, 3, [cuadrado, [(2, 2), (4, 2), (4, 4), (2, 4)]])
    casco = geo.envolvente([*cuadrado, (5, 5), (3, 7)])
    assert sorted(casco) == sorted(cuadrado) and geo.area_anillo(casco) > 0
    assert geo.en_convexo(5, 5, casco) and not geo.en_convexo(-1, 5, casco)


def test_plano_ida_y_vuelta():
    plano = geo.Plano(LAT, LON)
    x, y = plano.a_metros(*plano.a_grados(120, -80))
    assert abs(x - 120) < 1e-6 and abs(y + 80) < 1e-6
    oeste, sur, este, norte = plano.caja(500)
    assert abs(cuadra.distancia_m(LAT, LON, norte, LON) - 500) < 1


def test_el_sol_de_santiago_en_el_solsticio_de_invierno():
    # A mediodía solar el sol queda al norte y a 90° − (33,45° + 23,44°) ≈ 33° de altura.
    pasos = sol.horas(-33.45, -70.66, date(2026, 6, 21))
    alto = max(pasos, key=lambda p: p["elevacion"])
    assert 32.5 <= alto["elevacion"] <= 33.6
    assert alto["azimut"] < 8 or alto["azimut"] > 352
    assert all(p["elevacion"] >= sol.ELEVACION_MINIMA for p in pasos) and pasos[0]["hora"] < "10:00"
    # en la mañana el sol está al noreste; en la tarde, al noroeste
    assert 20 < pasos[0]["azimut"] < 90 and 270 < pasos[-1]["azimut"] < 340
    verano, _ = sol.posicion(-33.45, -70.66, datetime(2026, 12, 21, 13, 40, tzinfo=sol.ZONA_CHILE))
    assert 79 <= verano <= 80.5


def test_la_sombra_cae_al_lado_contrario_del_sol():
    planta = geo.rectangulo(30, 30)
    s = sol.sombra(planta, 54, 33.0, 0.0)  # sol al norte ▶ sombra al sur
    assert min(y for _, y in s) == pytest.approx(-15 - 54 / 0.6494, abs=0.5)
    assert max(y for _, y in s) == 15 and geo.area_anillo(s) > 0
    assert sol.largo_sombra(54, 45) == pytest.approx(54)


# ---------- tu cuadra ----------

def test_validar_solo_chile():
    assert cuadra.validar("-33.45", "-70.66", "800") == (-33.45, -70.66, 800)
    assert cuadra.validar(-33.45, -70.66, 99999)[2] == cuadra.RADIO_MAXIMO
    assert cuadra.validar(-33.45, -70.66)[2] == cuadra.RADIO_POR_DEFECTO
    for lat, lon in ((40.4, -3.7), ("x", 1), (None, None), (float("nan"), -70)):
        with pytest.raises(ValueError):
            cuadra.validar(lat, lon)


def test_comuna_del_punto():
    assert cuadra.comuna_de(LAT, LON)["comuna"] == "Estación Central"
    assert cuadra.comuna_de(-33.0, -80.0) is None  # el Pacífico
    cerca = cuadra.comunas_cerca(LAT, LON, 2500)
    assert cerca[0] == "Estación Central" and "Santiago" in cerca


def test_resumen_suma_las_manzanas_con_centro_dentro_del_radio(ine):
    ine["features"] = [_manzana(1, 0, 0), _manzana(2, 200, 0, n_per=50, n_hog=25, n_vp=30),
                       _manzana(3, 900, 0, n_per=999)]  # la tercera queda fuera de los 500 m
    r = cuadra.resumen(LAT, LON, 500)
    assert r["comuna"]["comuna"] == "Estación Central"
    assert r["poblacion"]["certeza"] == "oficial" and r["poblacion"]["totales"]["personas"] == 150
    assert r["poblacion"]["totales"]["personas_por_hogar"] == pytest.approx(150 / 65)
    por = {d["clave"]: d for d in r["datos"]}
    assert por["poblacion"]["valor"] == "150" and "2 manzanas" in por["poblacion"]["detalle"]
    assert por["traslados"]["valor"].startswith("60 % transporte público")
    assert por["proyectos"]["fuente"] and "salud.aps" in por and por["areas_verdes"]["certeza"] == "aproximado"
    assert len(r["manzanas"]["features"]) == 2
    assert r["manzanas"]["features"][0]["geometry"]["type"] == "MultiPolygon"
    assert all(p["distancia_m"] <= 500 for p in r["proyectos"]["lista"])
    assert all(d["fuente"] for d in r["datos"] if d["certeza"] != "sin_dato")


def test_las_manzanas_quedan_en_cache(ine):
    ine["features"] = [_manzana(1, 0, 0)]
    cuadra.manzanas(LAT, LON, 500)
    ine["falla"] = True  # el INE se cae: la segunda vez sale de la caché
    assert len(cuadra.manzanas(LAT, LON, 500)) == 1
    assert ine["llamadas"] == 1


def test_si_el_ine_no_responde_la_poblacion_va_sin_dato(ine):
    ine["falla"] = True
    r = cuadra.resumen(LAT, LON, 500)
    assert r["poblacion"]["certeza"] == "sin_dato" and r["poblacion"]["totales"] is None
    assert r["datos"][0]["valor"] == "Sin dato ahora"
    assert any(d["clave"] == "proyectos" for d in r["datos"])  # lo precargado se entrega igual


def test_una_manzana_con_valores_ocultos_no_suma(ine):
    ine["features"] = [_manzana(1, 0, 0), _manzana(2, 100, 0, n_per=None, n_hog=None)]
    t = cuadra.poblacion(LAT, LON, 500)["totales"]
    assert t["personas"] == 100 and t["hogares"] == 40


# ---------- simulación ----------

def test_simular_cuenta_la_sombra_solo_hacia_el_sur(ine):
    # En el hemisferio sur la sombra cae al sur: la manzana del sur pierde sol; la del norte, no.
    ine["features"] = [_manzana(1, 0, -90, n_per=200), _manzana(2, 0, 140, n_per=300)]
    r = simular.simular({"lat": LAT, "lon": LON, "pisos": 20, "viviendas": 100}, anio=2026)
    s = r["sombra"]
    assert s["fecha"] == "2026-06-21" and s["pasos"] and s["certeza"] == "aproximado"
    assert 0 < s["personas"] <= 200
    ids = {f["properties"]["id"] for f in r["manzanas"]["features"]}
    assert ids == {"1"}
    assert r["entrada"]["altura_m"] == 54 and r["entrada"]["altura_supuesta"]
    assert s["largo_mayor_m"] > s["largo_menor_m"] > 50
    # cada paso trae su polígono en grados (lon, lat)
    lon, lat = s["pasos"][0]["poligono"][0]
    assert -70.7 < lon < -70.67 and -33.46 < lat < -33.44


def test_simular_explica_cada_cifra(ine):
    ine["features"] = [_manzana(1, 0, -90), _manzana(2, 150, 0)]
    r = simular.simular({"lat": LAT, "lon": LON, "pisos": 10, "viviendas": 80}, anio=2026)
    frases = {f["clave"]: f for f in r["frases"]}
    assert "80 viviendas traerían unas 200 personas" in frases["gente"]["texto"]  # 80 × (200 / 80)
    assert "100 % más" in frases["gente"]["texto"]
    assert all(f["como"] for f in r["frases"]) and all(f["certeza"] in ("aproximado", "oficial") for f in r["frases"])
    assert {"edades", "traslados", "sombra.largo", "sombra.personas"} <= set(frases)
    assert any("plan regulador" in x for x in r["no_sabemos"])
    assert "No es un dato del proyecto" in r["aviso"]


def test_simular_sin_censo_no_inventa_vecinos(ine):
    ine["falla"] = True
    r = simular.simular({"lat": LAT, "lon": LON, "pisos": 10, "viviendas": 100}, anio=2026)
    frases = {f["clave"]: f for f in r["frases"]}
    assert frases["sombra.personas"]["certeza"] == "sin_dato" and r["sombra"]["personas"] is None
    assert "promedio del país" in frases["gente"]["como"] and r["gente"]["hoy"] is None
    assert "edades" not in frases and any("no respondió" in x for x in r["no_sabemos"])


def test_simular_rechaza_entradas_fuera_de_rango(ine):
    for cuerpo in ({"lat": LAT, "lon": LON, "pisos": 500}, {"lat": LAT, "lon": LON, "viviendas": "muchas"},
                   {"lat": 40, "lon": -3}, "hola", {"lat": LAT, "lon": LON, "frente_m": 1}):
        with pytest.raises(simular.EntradaInvalida):
            simular.normalizar(cuerpo)
    e = simular.normalizar({"lat": LAT, "lon": LON, "pisos": 12, "altura_m": 40})
    assert e["altura_m"] == 40 and not e["altura_supuesta"]
    # `simular` acepta la entrada ya normalizada sin volver a normalizarla (no pierde el radio ni la altura escrita)
    assert simular.simular({**e, "radio_m": 300})["entrada"]["radio_m"] == 300


# ---------- edificios ----------

def _via(id_, tags):
    return {"type": "way", "id": id_, "tags": {"building": "yes", **tags},
            "geometry": [{"lat": LAT, "lon": LON}, {"lat": LAT, "lon": LON + 0.0002}, {"lat": LAT + 0.0002, "lon": LON + 0.0002},
                         {"lat": LAT, "lon": LON}]}


def test_edificios_altura_solo_cuando_esta_anotada(ine, monkeypatch):
    llamadas = []

    def falso(url, consulta):
        llamadas.append(url)
        if len(llamadas) == 1:
            raise RuntimeError("504")  # el primer servidor está caído: se prueba el siguiente
        assert "around:300" in consulta
        return {"elements": [_via(1, {"building:levels": "10", "name": "Torre"}), _via(2, {"height": "12 m"}), _via(3, {}),
                             _via(4, {"height": "99999"}), {"type": "way", "id": 5, "geometry": []}]}

    monkeypatch.setattr(edificios, "_post", falso)
    r = edificios.edificios(LAT, LON, 300)
    assert len(llamadas) == 2 and r["total"] == 4 and r["con_altura"] == 2
    por = {f["properties"]["id"]: f["properties"] for f in r["geojson"]["features"]}
    assert por["osm:way/1"]["altura_m"] == 27 and por["osm:way/1"]["origen_altura"] == "pisos"
    assert por["osm:way/2"]["altura_m"] == 12 and por["osm:way/2"]["pisos"] == 4
    assert por["osm:way/3"]["altura_m"] is None and por["osm:way/4"]["altura_m"] is None
    assert r["mas_alto"]["nombre"] == "Torre" and "2 de 4" in r["nota"] and "ODbL" in r["licencia"]
    assert "no está publicada" not in r["nota"]  # esa frase era falsa: el MINVU sí publica la altura en algunas comunas
    edificios.edificios(LAT, LON, 300)  # la segunda vez sale de la caché
    assert len(llamadas) == 2


def test_edificios_sin_servicio(ine, monkeypatch):
    llamadas = []

    def caido(url, consulta):
        llamadas.append(url)
        raise RuntimeError("caído")

    monkeypatch.setattr(edificios, "_post", caido)
    with pytest.raises(edificios.SinServicio):
        edificios.edificios(LAT, LON, 300)
    assert len(llamadas) == edificios.VUELTAS * len(edificios.SERVIDORES)  # insiste antes de rendirse


def test_edificios_usa_la_copia_vencida_si_no_hay_servicio(ine, monkeypatch):
    import os
    monkeypatch.setattr(edificios, "_post", lambda url, consulta: {"elements": [_via(1, {"building:levels": "4"})]})
    edificios.edificios(LAT, LON, 300)
    archivo = next((edificios.CACHE).glob("*.json"))
    viejo = archivo.stat().st_mtime - edificios.VIGENCIA_S - 10
    os.utime(archivo, (viejo, viejo))

    def caido(url, consulta):
        raise RuntimeError("caído")

    monkeypatch.setattr(edificios, "_post", caido)
    assert edificios.edificios(LAT, LON, 300)["total"] == 1


# ---------- rutas ----------

def test_rutas_de_cuadra(ine, monkeypatch):
    ine["features"] = [_manzana(1, 0, -90)]
    monkeypatch.setattr(edificios, "_post", lambda url, consulta: {"elements": [_via(1, {"building:levels": "3"})]})
    cliente = TestClient(api.app)
    r = cliente.get("/api/cuadra", params={"lat": LAT, "lon": LON, "radio": 300})
    assert r.status_code == 200 and r.json()["poblacion"]["totales"]["personas"] == 100
    assert cliente.get("/api/cuadra", params={"lat": 40, "lon": -3}).status_code == 400
    assert cliente.get("/api/cuadra").status_code == 400
    e = cliente.get("/api/cuadra/edificios", params={"lat": LAT, "lon": LON})
    assert e.status_code == 200 and e.json()["total"] == 1
    s = cliente.post("/api/cuadra/simular", json={"lat": LAT, "lon": LON, "pisos": 15, "viviendas": 120, "radio": 300})
    assert s.status_code == 200 and s.json()["entrada"]["radio_m"] == 300 and s.json()["entrada"]["altura_supuesta"]
    assert cliente.post("/api/cuadra/simular", json={"lat": LAT, "lon": LON, "pisos": 0}).status_code == 400
    assert cliente.post("/api/cuadra/simular", content="{").status_code == 400


def test_herramientas_del_mcp(ine):
    from hif import servidor_mcp
    ine["features"] = [_manzana(1, 0, -90)]
    r = servidor_mcp.tu_cuadra(LAT, LON, 300)
    assert r["poblacion"]["totales"]["personas"] == 100 and r["manzanas_contadas"] == 1 and "manzanas" not in r
    assert servidor_mcp.tu_cuadra(40.4, -3.7)["error"]["code"] == "invalid_input"
    s = servidor_mcp.simular_edificio(LAT, LON, pisos=20, viviendas=100)
    assert s["sombra"]["horas"] and "pasos" not in s["sombra"] and "manzanas" not in s
    assert s["frases"] and "No es un dato del proyecto" in s["aviso"]
    assert servidor_mcp.simular_edificio(LAT, LON, pisos=900)["error"]["code"] == "invalid_input"


def test_edificios_caido_responde_502(ine, monkeypatch):
    def caido(url, consulta):
        raise RuntimeError("caído")

    monkeypatch.setattr(edificios, "_post", caido)
    r = TestClient(api.app).get("/api/cuadra/edificios", params={"lat": LAT, "lon": LON})
    assert r.status_code == 502 and "OpenStreetMap" in r.json()["error"]


def test_en_el_sitio_publico_cuadra_tiene_su_propio_tope(ine, monkeypatch):
    from hif.zona import publico
    monkeypatch.setenv("ZONA_PUBLICO", "1")
    monkeypatch.setenv("ZONA_TOPE_IP", "1")
    publico.reiniciar()
    cliente = TestClient(api.app)
    codigos = [cliente.get("/api/cuadra", params={"lat": LAT, "lon": LON}).status_code for _ in range(api.VECES_CUADRA + 1)]
    assert codigos == [200] * api.VECES_CUADRA + [429]
    assert publico.permitir("testclient")  # el cupo de preguntas de esa misma IP sigue intacto
    publico.reiniciar()


# ---------- la altura que permite el plan regulador ----------

EL_QUISCO = (-33.3980, -71.6930)
BCN = """<?xml version='1.0' encoding='UTF-8'?><Normas total='2'>
<Norma><IdNorma>111</IdNorma><TiposNumeros><TipoNumero><Numero>1688</Numero></TipoNumero></TiposNumeros>
<FechaPublicacion>02-ENE-2001</FechaPublicacion><TituloNorma>OTRO DECRETO 1688</TituloNorma></Norma>
<Norma><IdNorma>1213572</IdNorma><TiposNumeros><TipoNumero><Numero>1688</Numero></TipoNumero></TiposNumeros>
<FechaPublicacion>22-MAY-2025</FechaPublicacion><TituloNorma>APRUEBA PLAN REGULADOR</TituloNorma></Norma></Normas>"""


def _identify(**extra):
    return {"results": [
        {"layerId": 9, "layerName": "Limite_urbano", "attributes": {"Comuna": "El Quisco", "Nombre": "Límite urbano"}},
        {"layerId": 56, "layerName": "PRC El Quisco", "attributes": {
            "Comuna": "El Quisco", "Zona": "ZE1", "Nombre de zona": "Zona ZE1 Centralidad Tradicional",
            "Tipo de documento": "Decreto", "Número de documento": "1688", "Fecha publicación en DO": "22/05/2025", **extra}}]}


def test_norma_con_altura_publicada(ine, monkeypatch):
    plano = geo.Plano(*EL_QUISCO)
    cuadrado = [list(plano.a_grados(x, y)) for x, y in ((-50, -50), (-50, 50), (50, 50), (50, -50), (-50, -50))]
    ine["geoide"] = _identify(**{"Altura máxima de edificación (m)": "14.0", "Coeficiente de Constructibilidad": "3.0",
                                 "Densidad (hab/ha)": "100.0", "Altura máxima observación": "None"})
    ine["zonas"] = {"features": [{"attributes": {"ZONA": "ZE1", "NOM": "Centralidad", "AMAXED": "14.0"}, "geometry": {"rings": [cuadrado]}},
                                 {"attributes": {"ZONA": "ZAV", "NOM": "Área verde", "AMAXED": " "}, "geometry": {"rings": [cuadrado]}}]}
    monkeypatch.setattr(norma, "_xml", lambda url, params: BCN)
    r = norma.norma(*EL_QUISCO, 300)
    d = r["datos"][0]
    assert r["certeza"] == "oficial" and d["valor"] == "14 m" and d["certeza"] == "oficial"
    assert "Zona ZE1 Centralidad Tradicional" in d["detalle"] and "Zona Zona" not in d["detalle"]
    assert "Decreto 1688, Diario Oficial del 22/05/2025" in d["detalle"] and "densidad máxima 100 hab/ha" in d["detalle"]
    assert d["fecha"] == "2025-05-22" and "Certificado de Informaciones Previas" in d["nota"]
    assert r["decreto"]["url"].endswith("idNorma=1213572")  # el de la misma fecha, no el otro decreto 1688
    assert [f["properties"]["altura_max_m"] for f in r["zonas"]["features"]] == [14.0]  # la zona sin altura no entra
    ine["geoide"] = {"results": []}
    assert norma.norma(*EL_QUISCO, 300)["certeza"] == "oficial"  # la segunda vez sale de la caché


def test_norma_sin_altura_entrega_la_zona_y_el_decreto(ine, monkeypatch):
    ine["geoide"] = _identify()
    monkeypatch.setattr(norma, "_xml", lambda url, params: BCN)
    r = norma.norma(*EL_QUISCO, 300)
    d = r["datos"][0]
    assert r["certeza"] == "sin_dato" and d["valor"] == "No está publicada aquí" and r["zonas"] is None
    assert "zona ZE1 Centralidad Tradicional" in d["detalle"] and d["url"].endswith("idNorma=1213572")
    assert "Certificado de Informaciones Previas" in d["nota"]


def test_norma_no_enlaza_un_decreto_parecido_ni_guarda_si_la_bcn_falla(ine):
    assert norma.decreto_en_ley_chile("El Quisco", "1688", "22/05/2025") is None  # BCN caída (así parte la fixture)
    ine["geoide"] = _identify()
    assert norma.norma(*EL_QUISCO, 300)["decreto"]["url"] == ""
    assert not list((cuadra.CACHE / "norma").glob("*.json")) if (cuadra.CACHE / "norma").is_dir() else True


def test_norma_fechas_y_numeros():
    assert norma._fecha("24/10/2019") == norma._fecha("24-OCT-2019") == norma._fecha("24-10-2019")
    assert norma._fecha("1995") is None and norma._fecha("") is None
    assert norma._numero_doc("0970") == "970" and norma._numero_doc("08/95") == "895"
    assert norma._metros("14.0") == 14 and norma._metros(" ") is None and norma._metros("0") is None


def test_norma_fuera_de_las_zonas(ine):
    d = norma.norma(LAT, LON, 300)["datos"][0]
    assert d["certeza"] == "sin_dato" and "Estación Central" in d["detalle"]


# ---------- colegios y consultorio ----------

def test_colegios_cercanos_suma_vacantes(monkeypatch):
    plano = geo.Plano(LAT, LON)
    def fila(rbd, dx, **v):
        lon, lat = plano.a_grados(dx, 0)
        return {"rbd": str(rbd), "nombre": f"Colegio {rbd}", "dependencia": "municipal", "lat": lat, "lon": lon, "cupos": 500,
                "vacantes": 100, "vac_parvularia": 20, "vac_basica": 50, "vac_media": 30, **v}
    monkeypatch.setattr(capacidad, "_sae", lambda: ((fila(1, 300), fila(2, 800, vacantes=40, vac_parvularia=0, vac_basica=40, vac_media=0),
                                                     fila(3, 1500)), {"admision": "2026", "fuente": "MINEDUC · SAE", "nota": "Solo colegios con aporte."}))
    c = capacidad.colegios(LAT, LON)
    assert c["total"] == 2 and c["vacantes"] == 140 and c["vac_basica"] == 90 and c["lista"][0]["rbd"] == "1"
    d, _ = capacidad.dato_colegios(LAT, LON)
    assert d["valor"] == "140" and "admisión 2026 por 2 colegios" in d["detalle"] and "a menos de 1 km" in d["detalle"]
    assert d["fuente"] == "MINEDUC · SAE" and d["nota"]
    lejos, _ = capacidad.dato_colegios(LAT - 1, LON)
    assert lejos["valor"] == "0" and "No hay colegios" in lejos["detalle"]


def test_la_precarga_de_colegios_esta_versionada():
    filas, meta = capacidad._sae.__wrapped__()
    assert len(filas) > 5000 and meta["admision"] and all(f["vacantes"] <= f["cupos"] for f in filas[:200])


def test_lo_mas_cercano_no_cruza_el_mar(monkeypatch):
    """En Isla de Pascua no hay consultorio en el registro: no se ofrece el de Juan Fernández, a 3.000 km."""
    from hif.zona import herramientas
    salud = {"features": [
        {"geometry": {"type": "Point", "coordinates": [-109.421036, -27.150381]},
         "properties": {"nombre": "Hospital Hanga Roa", "tipo": "Hospital", "categoria": "hospital", "urgencia": True}},
        {"geometry": {"type": "Point", "coordinates": [-78.831448, -33.640915]},
         "properties": {"nombre": "Centro de Salud Familiar Juan Fernández", "tipo": "CESFAM", "categoria": "aps"}}]}
    monkeypatch.setattr(herramientas, "_leer", lambda slug, nombre: salud if nombre == "salud.geojson" else None)
    r = cuadra.servicios(-27.12, -109.36, 500, ["isla-de-pascua"], 0)
    por = {d["clave"]: d for d in r["datos"]}
    assert por["salud.aps"]["valor"] == "Ninguno cerca" and por["salud.aps"]["certeza"] == "sin_dato"
    assert "Juan Fernández" not in por["salud.aps"]["detalle"] and "Hospital Hanga Roa" in por["salud.aps"]["detalle"]
    assert por["salud.hospital"]["detalle"].startswith("Hospital Hanga Roa")
    assert all("Juan Fernández" not in p["nombre"] for p in r["puntos"])


def test_consultorio_del_territorio(ine):
    ine["territorio"] = {"features": [{"attributes": {"Código_Vi": 111301, "Nombre_Ofi": "Centro de Salud Familiar Nº 5",
                                                       "Tipo_Estab": "CESFAM", "Nombre_Com": "Santiago", "Inscritos": 27741}}]}
    d, c = capacidad.dato_consultorio(LAT, LON)
    assert c["inscritos"] == 27741 and d["valor"] == "27.741" and "no las que caben" in d["nota"]
    ine["territorio"] = {"features": []}
    assert capacidad.consultorio(LAT, LON)["inscritos"] == 27741  # caché
    assert capacidad.dato_consultorio(LAT + 0.01, LON) == (None, None)  # un punto sin territorio publicado


def test_resumen_y_simulacion_usan_colegios_consultorio_y_norma(ine, monkeypatch):
    ine["features"] = [_manzana(1, 0, -90), _manzana(2, 150, 0)]
    ine["territorio"] = {"features": [{"attributes": {"Código_Vi": 1, "Nombre_Ofi": "CESFAM Prueba", "Inscritos": 20000}}]}
    ine["geoide"] = {"results": [{"layerId": 3, "layerName": "PRC_Estacion_Central", "attributes": {
        "Comuna": "Estación Central", "ZONA": "Z1", "NOM": "Residencial", "AMAXED": "14", "T_DO": "Decreto", "N_DOC": "10",
        "P_DO": "01/02/2025"}}]}
    claves = [d["clave"] for d in cuadra.resumen(LAT, LON, 500)["datos"]]
    assert claves.index("consultorio") == claves.index("salud.aps") + 1 and claves[-1] == "colegios"
    r = simular.simular({"lat": LAT, "lon": LON, "pisos": 10, "viviendas": 80}, anio=2026)
    frases = {f["clave"]: f["texto"] for f in r["frases"]}
    assert "CESFAM Prueba, que tiene 20.000 personas inscritas" in frases["salud"] and "serían 1 % más" in frases["salud"]
    assert "en edad escolar" in frases["colegios"] and "admisión" in frases["colegios"]
    assert "permite hasta 14 m en esta zona (Z1)" in frases["norma"] and "la supera por 13 m" in frases["norma"]
    assert r["norma"] == {"altura_max_m": 14.0, "zona": "Z1"}
    assert any("capacidad" in x for x in r["no_sabemos"]) and not any("no está publicada como dato abierto" in x for x in r["no_sabemos"])
    bajo = simular.simular({"lat": LAT, "lon": LON, "pisos": 4, "viviendas": 10}, anio=2026)
    assert "queda dentro de esa altura" in next(f["texto"] for f in bajo["frases"] if f["clave"] == "norma")


# ---------- altura estimada desde satélite ----------

def test_serie_de_un_edificio():
    quieto = alturas._resumen_edificio([12] * 8, [0.9] * 8)
    assert quieto == {"altura_m": 12.0, "desde": None, "cambio": ""}
    nuevo = alturas._resumen_edificio([0, 0, 0, 30, 31, 30, 32, 31], [0.1, 0.1, 0.2, 0.8, 0.9, 0.9, 0.9, 0.9])
    assert nuevo["cambio"] == "nuevo" and nuevo["desde"] == 2019 and nuevo["altura_m"] == 31
    crecio = alturas._resumen_edificio([6, 6, 7, 6, 40, 42, 41, 42], [0.8] * 8)
    assert crecio["cambio"] == "crecio" and crecio["desde"] == 2020
    assert alturas._resumen_edificio([20] * 8, [0.9] * 7 + [0.2])["altura_m"] is None  # hoy el modelo no ve un edificio
    assert alturas._resumen_edificio([5, 5, 5, 5, 5, 5, 9, 9], [0.9] * 8)["cambio"] == ""  # menos de 3 pisos no es «creció»
    assert alturas.epsg_utm(-70.68) == 32719 and alturas.epsg_utm(-73.2) == 32718


def test_alturas_sin_el_lector_de_imagenes(ine, monkeypatch):
    monkeypatch.setattr(alturas, "disponible", lambda: False)
    r = alturas.estimar(LAT, LON, 300)
    assert r["disponible"] is False and r["estimadas"] == {} and "rasterio" in r["nota"]


def test_alturas_estima_y_fecha_cada_edificio(ine, monkeypatch):
    np = pytest.importorskip("numpy")
    rasterio = pytest.importorskip("rasterio")
    monkeypatch.setattr(edificios, "_post", lambda url, consulta: {"elements": [_via(1, {}), {**_via(2, {}), "geometry": [
        {"lat": LAT + 0.001, "lon": LON}, {"lat": LAT + 0.001, "lon": LON + 0.0002}, {"lat": LAT + 0.0012, "lon": LON + 0.0002},
        {"lat": LAT + 0.001, "lon": LON}]}]})
    (este,), (norte,) = alturas._proyectar(32719, [LON], [LAT])
    monkeypatch.setattr(alturas, "_indice", lambda epsg: [[este - 6000, norte + 6000, 12500, 12500, "https://x/t_2023_06_30/a.tif"]])
    vistos = []

    def leer(url, caja):
        vistos.append(url)
        anio = int(url.split("_")[1])
        oeste, sur, este_, norte_ = caja
        forma = (int((norte_ - sur) // 2), int((este_ - oeste) // 2))
        y = np.arange(forma[0])[:, None] * np.ones(forma[1])
        arriba = y < forma[0] / 2 - 20  # la mitad norte (el edificio 2): aparece en 2020 con 30 m; la sur, siempre 9 m
        alto = np.where(arriba, 30.0 if anio >= 2020 else 0.0, 9.0).astype("float32")
        pres = np.where(arriba, 0.9 if anio >= 2020 else 0.05, 0.9).astype("float32")
        return alto, pres, rasterio.Affine(2, 0, oeste, 0, -2, norte_)

    monkeypatch.setattr(alturas, "_leer", leer)
    r = alturas.estimar(LAT, LON, 300)
    assert len(vistos) == 8 and any("_2016_06_30" in u for u in vistos)
    assert r["disponible"] and r["total"] == 2 and r["con_estimacion"] == 2 and r["nuevos"] == 1
    assert r["estimadas"]["osm:way/1"] == {"altura_m": 9.0, "desde": None, "cambio": "", "pisos": 3}
    assert r["estimadas"]["osm:way/2"]["cambio"] == "nuevo" and r["estimadas"]["osm:way/2"]["desde"] == 2020
    assert "estimación" in r["nota"] and r["licencia"] == "CC BY 4.0"
    alturas.estimar(LAT, LON, 300)
    assert len(vistos) == 8  # la segunda vez sale de la caché


def test_rutas_de_norma_y_alturas(ine, monkeypatch):
    monkeypatch.setattr(alturas, "estimar", lambda lat, lon, radio: {"disponible": True, "estimadas": {}, "radio": radio})
    cliente = TestClient(api.app)
    n = cliente.get("/api/cuadra/norma", params={"lat": LAT, "lon": LON})
    assert n.status_code == 200 and n.json()["datos"][0]["clave"] == "norma.altura"
    a = cliente.get("/api/cuadra/alturas", params={"lat": LAT, "lon": LON, "radio": 250})
    assert a.status_code == 200 and a.json()["radio"] == 250
    assert cliente.get("/api/cuadra/norma", params={"lat": 40, "lon": -3}).status_code == 400

    def caido(lat, lon, radio):
        raise cuadra.SinServicio("caído")

    monkeypatch.setattr(alturas, "estimar", caido)
    monkeypatch.setattr(norma, "norma", caido)
    assert cliente.get("/api/cuadra/alturas", params={"lat": LAT, "lon": LON}).status_code == 502
    assert cliente.get("/api/cuadra/norma", params={"lat": LAT, "lon": LON}).status_code == 502


# ---------- de los datos a la acción: señales, pasos e interpretación ----------

def _zona_con_altura(ine, tope="14"):
    ine["geoide"] = {"results": [{"layerId": 3, "layerName": "PRC_Estacion_Central", "attributes": {
        "Comuna": "Estación Central", "ZONA": "Z1", "NOM": "Residencial", "AMAXED": tope, "T_DO": "Decreto", "N_DOC": "10",
        "P_DO": "01/02/2025"}}]}


def test_interpretar_sin_ia_arma_senales_y_pasos(ine, monkeypatch):
    monkeypatch.setattr(llm, "disponible", lambda: False)
    ine["features"] = [_manzana(1, 0, -90, n_per=4000), _manzana(2, 150, 0, n_per=4000)]
    r = interpretar.interpretar({"lat": LAT, "lon": LON, "radio": 500})
    claves = {s["clave"]: s for s in r["senales"]}
    assert r["interpretacion"]["con_ia"] is False and r["interpretacion"]["motivo"]
    assert "sancionados" in claves and "Superintendencia del Medio Ambiente" in claves["sancionados"]["texto"]
    assert claves["plazas"]["gravedad"] == "media" and "10 m² por habitante" in claves["plazas"]["texto"]
    assert claves["norma"]["certeza"] == "sin_dato"
    assert [s["gravedad"] for s in r["senales"]] == sorted((s["gravedad"] for s in r["senales"]), key=interpretar.GRAVEDAD.get)
    pasos = r["plan"]["pasos"]
    denuncia = next(p for p in pasos if p["tipo"] == "denuncia")
    assert denuncia["canal"]["id"] == "sma" and "Denuncio que la unidad fiscalizable" in denuncia["borrador"]
    assert denuncia["canal"]["plazo"]["texto"] and denuncia["por_que"][0]["verificado"]
    assert any(p["id"] == "plazas" and p["canal"]["id"] == "transparencia" for p in pasos)
    assert pasos[-1]["id"] == "oirs" and r["con_accion"] == len(pasos) - 2  # los dos últimos son generales
    assert "Por dónde partir" in r["interpretacion"]["texto"] and "lo envías tú" in r["interpretacion"]["texto"]
    assert "No reemplaza una asesoría legal" in r["aviso"] and "datos" not in r


def test_interpretar_un_permiso_que_supera_la_altura_lleva_a_la_direccion_de_obras(ine, monkeypatch):
    monkeypatch.setattr(llm, "disponible", lambda: False)
    ine["features"] = [_manzana(1, 0, -90)]
    _zona_con_altura(ine)
    r = interpretar.interpretar({"lat": LAT, "lon": LON, "radio": 300, "simulacion": {"pisos": 8, "viviendas": 60},
                                 "permiso": "2023 · Edificio · 60 unidades · 8 pisos"})
    altura = next(s for s in r["senales"] if s["clave"] == "altura")
    assert altura["gravedad"] == "alta" and "no lo hace ilegal" in altura["texto"] and "21,6 m" in altura["texto"]
    paso = r["plan"]["pasos"][0]
    assert paso["id"] == "altura" and paso["canal"]["id"] == "dom" and paso["urgencia"] == "alta"
    assert "altura máxima de edificación de 14 m" in paso["borrador"] and "artículo 20" in paso["borrador"]
    assert "[dirección]" in paso["borrador"]  # la persona completa sus datos: aquí no pasan
    assert any(p["id"] == "expediente" for p in r["plan"]["pasos"]) and r["simulado"]
    # la misma simulación sin permiso es un ejercicio: informa, pero no manda a denunciar a nadie
    r = interpretar.interpretar({"lat": LAT, "lon": LON, "radio": 300, "simulacion": {"pisos": 8, "viviendas": 60}})
    altura = next(s for s in r["senales"] if s["clave"] == "altura")
    assert altura["gravedad"] == "media" and "simulación tuya" in altura["texto"]
    assert not any(p["id"] in ("altura", "expediente") for p in r["plan"]["pasos"])
    bajo = interpretar.interpretar({"lat": LAT, "lon": LON, "radio": 300, "simulacion": {"pisos": 3, "viviendas": 6}})
    assert next(s for s in bajo["senales"] if s["clave"] == "altura")["gravedad"] == "info"


def test_interpretar_con_ia_revisa_cada_cifra(ine, monkeypatch):
    ine["features"] = [_manzana(1, 0, -90)]
    _zona_con_altura(ine)
    monkeypatch.setattr(llm, "disponible", lambda: True)
    entradas = []

    def buena(system, user, **k):
        entradas.append(user)
        return {"interpretacion": "El plan permite hasta 14 m y el edificio mediría 21,6 m. Conviene pedir el permiso."}

    monkeypatch.setattr(llm, "json_chat", buena)
    cuerpo = {"lat": LAT, "lon": LON, "radio": 300, "simulacion": {"pisos": 8, "viviendas": 60}, "permiso": "8 pisos"}
    r = interpretar.interpretar(cuerpo)
    assert r["interpretacion"] == {"texto": "El plan permite hasta 14 m y el edificio mediría 21,6 m. Conviene pedir el permiso.",
                                   "con_ia": True, "motivo": ""}
    assert "<senales>" in entradas[0] and "<pasos>" in entradas[0] and "simulación" in entradas[0]
    # una cifra que no está en los datos: se descarta el texto de la IA y queda la plantilla
    monkeypatch.setattr(llm, "json_chat", lambda *a, **k: {"interpretacion": "El plan permite 99 pisos."})
    r = interpretar.interpretar(cuerpo)
    assert r["interpretacion"]["con_ia"] is False and "cifras que no están" in r["interpretacion"]["motivo"]
    assert "99" not in r["interpretacion"]["texto"]

    def sin_saldo(*a, **k):
        from hif.http import ServiceError
        raise ServiceError("mistral", "HTTP 402: Out of credits", 402)

    monkeypatch.setattr(llm, "json_chat", sin_saldo)
    r = interpretar.interpretar(cuerpo)
    assert r["interpretacion"]["con_ia"] is False and "no tiene saldo" in r["interpretacion"]["motivo"] and r["plan"]["pasos"]


def test_interpretar_ruta_y_mcp(ine, monkeypatch):
    from hif import servidor_mcp
    monkeypatch.setattr(llm, "disponible", lambda: False)
    ine["features"] = [_manzana(1, 0, -90)]
    cliente = TestClient(api.app)
    r = cliente.post("/api/cuadra/interpretar", json={"lat": LAT, "lon": LON, "radio": 300})
    assert r.status_code == 200 and r.json()["senales"] and r.json()["plan"]["aviso"]
    assert cliente.post("/api/cuadra/interpretar", json={"lat": 40, "lon": -3}).status_code == 400
    assert cliente.post("/api/cuadra/interpretar", json={"lat": LAT, "lon": LON, "simulacion": {"pisos": 900}}).status_code == 400
    assert cliente.post("/api/cuadra/interpretar", content="{").status_code == 400
    m = servidor_mcp.interpretar_cuadra(LAT, LON, 300, pisos=8, viviendas=60)
    assert m["simulado"] and m["interpretacion"]["texto"]
    assert servidor_mcp.interpretar_cuadra(40.4, -3.7)["error"]["code"] == "invalid_input"


def _manzana_2017(mid: int, dx: float, dy: float, **attrs) -> dict:
    """Una manzana del Censo 2017, con los nombres de columna de ese servicio."""
    m = _manzana(mid, dx, dy)
    base = {"MANZENT": mid, "COMUNA": "ESTACIÓN CENTRAL", "TOTAL_PERS": 80, "CANTIDAD_H": 30, "TOTAL_VIV_": 35,
            "VIV_TIPO_D": 5, "VIV_TIPO_C": 30}
    return {"attributes": {**base, **attrs}, "geometry": m["geometry"]}


def test_cambio_desde_el_censo_2017(ine):
    ine["features"] = [_manzana(1, 0, 0), _manzana(2, 200, 0, n_per=50, n_vp=30, n_tipo_viv_depto=10)]
    ine["features_2017"] = [_manzana_2017(7, 0, 0), _manzana_2017(8, 150, 0, TOTAL_PERS=40, TOTAL_VIV_=20),
                            _manzana_2017(9, 900, 0, TOTAL_PERS=999)]  # fuera del radio
    r = cuadra.resumen(LAT, LON, 500)
    claves = [d["clave"] for d in r["datos"]]
    assert claves.index("censos") == claves.index("poblacion") + 1
    c = next(d for d in r["datos"] if d["clave"] == "censos")
    assert c["valor"] == "+25 % personas"  # 120 en 2017, 150 en 2024
    assert "Personas: 120 en 2017 y 150 en 2024 (+25 %)" in c["detalle"] and "Viviendas: 55 y 80 (+45 %)" in c["detalle"]
    assert c["certeza"] == "oficial" and "2017" in c["fuente"] and "no manzana por manzana" in c["nota"]


def test_un_barrio_que_no_existia_en_2017(ine):
    ine["features"] = [_manzana(1, 0, 0)]
    c = cuadra.cambio_censos(LAT, LON, 500, cuadra.sumar(cuadra.manzanas(LAT, LON, 500)))
    assert c["valor"] == "Barrio nuevo" and "En 2017 no había manzanas con gente" in c["detalle"]
    assert cuadra.cambio_censos(LAT, LON, 500, None) is None  # sin el Censo 2024 no hay con qué comparar


def test_si_el_censo_2017_no_responde_queda_sin_dato(ine, monkeypatch):
    ine["features"] = [_manzana(1, 0, 0)]
    ahora = cuadra.sumar(cuadra.manzanas(LAT, LON, 500))
    ine["falla"] = True
    c = cuadra.cambio_censos(LAT + 0.001, LON, 500, ahora)
    assert c["certeza"] == "sin_dato" and "2017 no respondió" in c["detalle"]


def test_proyectos_por_anio():
    hoy = date.today().year
    obras = {"por_anio": {"2001": 2, str(hoy - 1): 3, str(hoy): 1}, "sin_fecha": 4, "fecha": "2026-12-06"}
    d = cuadra.dato_por_anio(obras, 500)
    assert d["valor"] == "4 en los últimos 5 años"
    assert d["detalle"] == f"antes de {hoy - 9}: 2 · {hoy - 1}: 3 · {hoy}: 1 · 4 sin fecha"
    assert cuadra.dato_por_anio({"por_anio": {"2001": 1}}, 500)["valor"] == "Ninguno en los últimos 5 años"
    assert cuadra.dato_por_anio({"por_anio": {}}, 500) is None
