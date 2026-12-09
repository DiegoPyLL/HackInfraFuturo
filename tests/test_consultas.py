"""La bitácora de consultas (hif/consultas.py) y sus rutas (hif/zona/api_consultas.py). Sin red: un motor falso."""
import json
from datetime import UTC, datetime, timedelta

import pytest
from starlette.testclient import TestClient

from hif import consultas
from hif.zona import api, investigar

PREGUNTA = "¿Va a haber sol en mi casa a las 12? Soy el vecino Juan Pérez, mi RUT es 12.345.678-5 y mi correo juan@x.cl"


def _eventos(respuesta=True, fuera=False, aclarar=False, prensa=False):
    yield {"evento": "etapa", "etapa": 1, "titulo": "Identificar la consulta"}
    yield {"evento": "clasificacion", "pregunta": PREGUNTA, "tipo": "impacto_entorno", "perfil": "vivo_aqui",
           "lugar": "Manuel Barrios 4479", "horizonte": "hoy", "motivo": "habla del sol", "lente": ""}
    if fuera:
        yield {"evento": "fuera_de_alcance", "mensaje": "no damos precios"}
        yield {"evento": "fin", "segundos": 0.1, "uso": {}}
        return
    if aclarar:
        yield {"evento": "aclaracion", "campo": "lugar", "bloquea": True, "pregunta": "¿Dónde?"}
        yield {"evento": "fin", "segundos": 0.1, "uso": {}}
        return
    yield {"evento": "lugar", "texto": "Manuel Barrios 4479, Las Condes", "nombre": "Manuel Barrios 4479",
           "lat": -33.428930412, "lon": -70.573909611, "comuna": "Las Condes", "region_nombre": "Metropolitana",
           "alcance": "punto"}
    yield {"evento": "lente", "lente": "ciudad", "precarga": "las-condes"}
    yield {"evento": "fuente", "id": "sol", "nombre": "Sol", "estado": "en_curso"}
    yield {"evento": "fuente", "id": "sol", "nombre": "Sol", "estado": "ok", "ms": 900, "detalle": "4 datos"}
    yield {"evento": "fuente", "id": "riesgo", "nombre": "Riesgo", "estado": "error", "ms": 30, "detalle": "caído"}
    yield {"evento": "fuente", "id": "plan", "nombre": "Plan", "estado": "sin_dato", "ms": 50}
    yield {"evento": "ficha", "datos": [{}, {}, {}], "hechos": [{}], "descartados": []}
    yield {"evento": "proyectos", "total": 7, "geojson": {"features": ["x" * 200_000]}}
    yield {"evento": "respuesta", "disponible": respuesta, "respuesta": "Sí: se espera sol a las 12:00." if respuesta else "",
           "puntos": [{"texto": "a"}] if respuesta else [], "no_sabemos": ["si un árbol le da sombra"], "modelo": "sin IA",
           **({"motivo": "sin explicación", "prensa": {"frase": "un sitio eriazo en Visviri con Alonso de Camargo",
                                                      "medio": "latercera.com", "fecha": "2026-08-13",
                                                      "url": "https://www.latercera.com/x"}} if prensa else {})}
    yield {"evento": "fin", "segundos": 2.5, "uso": {"entrada": 100, "salida": 20, "busquedas": 1, "llamadas": ["explicar"]}}


@consultas.registrada
def motor(pregunta, lugar="", perfil="", *, lente="", **opciones):
    yield from _eventos(**opciones)


def _correr(**opciones):
    eventos = list(motor(PREGUNTA, "Manuel Barrios 4479, Las Condes", "vivo_aqui", lente="", **opciones))
    consultas.vaciar()
    return eventos


def test_cada_consulta_queda_con_su_trazabilidad():
    eventos = _correr()
    assert len(eventos) == 12                                   # los eventos pasan igual que antes
    [fila] = consultas.buscar()["consultas"]
    d = consultas.detalle(fila["id"], traza=True)
    assert d["estado"] == "respondida" and d["canal"] == "codigo" and d["con_respuesta"] == 1
    assert (d["tipo"], d["perfil"], d["comuna"], d["lente"], d["precarga"]) == (
        "impacto_entorno", "vivo_aqui", "Las Condes", "ciudad", "las-condes")
    assert (d["lat"], d["lon"]) == (-33.4289, -70.5739)            # ~10 m, no el punto exacto
    assert (d["fuentes_ok"], d["fuentes_error"], d["fuentes_sin_dato"]) == (1, 1, 1)
    assert {f["fuente"]: f["estado"] for f in d["fuentes"]} == {"sol": "ok", "riesgo": "error", "plan": "sin_dato"}
    assert (d["datos"], d["hechos"], d["proyectos"], d["tokens_entrada"], d["llamadas"]) == (3, 1, 7, 100, ["explicar"])
    assert d["no_sabemos"] == ["si un árbol le da sombra"] and d["version"] is not None
    assert len(d["traza"]) == 12 and d["traza"][0]["evento"] == "etapa"
    assert d["traza"][9]["omitido"] == "muy grande"              # el mapa entero no se guarda, su resumen sí


def test_sin_datos_personales():
    _correr()
    d = consultas.detalle(consultas.buscar()["consultas"][0]["id"], traza=True)
    for texto in (d["pregunta"], json.dumps(d["traza"], ensure_ascii=False)):
        assert "12.345.678-5" not in texto and "juan@x.cl" not in texto and "Juan Pérez" not in texto
    assert "[RUT]" in d["pregunta"] and "[CORREO]" in d["pregunta"] and "el vecino [NOMBRE]" in d["pregunta"]


@pytest.mark.parametrize("opciones, estado", [({"respuesta": False}, "sin_respuesta"), ({"fuera": True}, "fuera_de_alcance"),
                                              ({"aclarar": True}, "aclaracion"),
                                              ({"respuesta": False, "prensa": True}, "prensa")])
def test_el_estado_final(opciones, estado):
    _correr(**opciones)
    assert consultas.buscar()["consultas"][0]["estado"] == estado


def test_si_se_corta_o_falla_tambien_queda():
    g = motor(PREGUNTA, "Las Condes")
    next(g), next(g)
    g.close()                                                     # quien preguntó cerró la pestaña
    consultas.vaciar()
    assert consultas.buscar()["consultas"][0]["estado"] == "cortada"

    @consultas.registrada
    def roto(pregunta, lugar="", perfil="", **_):
        yield {"evento": "etapa", "etapa": 1}
        raise RuntimeError("se cayó")
    with pytest.raises(RuntimeError):
        list(roto("otra pregunta"))
    consultas.vaciar()
    f = consultas.buscar(estado="error")["consultas"][0]
    assert consultas.detalle(f["id"])["error"] == "RuntimeError: se cayó"


def test_buscar_por_palabras_sin_tildes_y_filtros():
    _correr()
    _correr(fuera=True)
    assert len(consultas.buscar("SOL")["consultas"]) == 2
    assert len(consultas.buscar("condes")["consultas"]) == 2      # las dos pidieron ese lugar
    assert len(consultas.buscar("se espera sol")["consultas"]) == 1  # y busca también en la respuesta
    assert len(consultas.buscar(estado="respondida", comuna="las condes")["consultas"]) == 1
    assert consultas.buscar("nada parecido")["consultas"] == []
    p = consultas.buscar(limite=1)
    assert len(p["consultas"]) == 1 and p["siguiente"]
    assert len(consultas.buscar(limite=1, antes=p["siguiente"])["consultas"]) == 1


def test_la_huella_agrupa_la_misma_pregunta():
    assert consultas.huella("¿Qué van a construir cerca de mi casa?") == consultas.huella("que van a construir cerca de mi casa")
    assert consultas.huella("Manuel Barrios 4479") == consultas.huella("Manuel Barrios 1200")
    assert consultas.huella("¿Hay sol?") != consultas.huella("¿Hay ruido?")


def test_resumen_frecuentes_sin_respuesta_y_fuentes():
    for _ in range(3):
        _correr()
    _correr(respuesta=False)
    r = consultas.resumen(dias=7)
    assert r["totales"]["consultas"] == 4 and r["totales"]["preguntas_distintas"] == 1
    assert r["frecuentes"][0]["veces"] == 4 and r["frecuentes"][0]["respondidas"] == 3
    assert r["sin_respuesta"] == []                               # esa pregunta sí se respondió alguna vez
    riesgo = next(f for f in r["fuentes"] if f["fuente"] == "riesgo")
    assert riesgo["veces"] == 4 and riesgo["tasa_error"] == 1.0
    assert r["totales"]["segundos_mediana"] == 2.5


def test_purgar_lo_vencido():
    _correr()
    consultas.vaciar()
    fila = consultas.buscar()["consultas"][0]
    vieja = (datetime.now(UTC) - timedelta(days=400)).isoformat()
    con = consultas._conectar()
    con.execute("UPDATE consultas SET inicio = ? WHERE id = ?", (vieja, fila["id"]))
    con.commit()
    assert consultas.purgar(con)["consultas"] == 1
    con.commit()
    con.close()
    assert consultas.buscar()["consultas"] == [] and consultas.detalle(fila["id"]) is None


def test_apagada_no_guarda(monkeypatch):
    monkeypatch.setenv("CONSULTAS", "0")
    assert len(list(motor(PREGUNTA))) == 12
    assert not consultas.ruta().exists()


# ---------- por la API ----------

@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setattr(investigar, "investigar", motor)        # la ruta usa el motor falso, ya registrado
    with TestClient(api.app) as c:
        yield c


def test_cada_request_queda_y_trae_su_id(cliente):
    r = cliente.get("/api/salud", headers={"user-agent": "Mozilla/5.0 (Linux; Android 14) Chrome/131 Mobile",
                                           "x-forwarded-for": "200.1.2.3"})
    consultas.vaciar()
    [s] = consultas.solicitudes(ruta_http="/api/salud")
    assert r.headers["x-solicitud-id"] == s["id"] and s["estado"] == 200 and s["canal"] == "web"
    assert s["agente"] == "chrome · móvil" and len(s["visitante"]) == 16 and "200.1.2.3" not in json.dumps(s)
    assert s["visitante"] == consultas.seudonimo("200.1.2.3")


def test_lo_que_atiende_rust_queda_igual_que_lo_propio(cliente, monkeypatch):
    """api-rust/ avisa por POST /interno/solicitud cada solicitud que responde: se anota con el mismo seudónimo y la
    misma limpieza que las de Python. Sin la llave compartida la ruta no existe."""
    aviso = {"id": "20261209-195738.604-e6e23f", "cuando": "2026-12-09T19:57:38.604+00:00", "metodo": "GET",
             "ruta": "/api/salud-datos", "parametros": "correo=juan@x.cl", "estado": 200, "ms": 6, "bytes": 516874,
             "ip": "200.1.2.3", "agente": "Mozilla/5.0 (Linux; Android 14) Chrome/131 Mobile", "origen": "pantalla",
             "sesion": "ses-1234567890", "version": "rust-92f2f17"}
    assert cliente.post("/interno/solicitud", json=aviso).status_code == 404               # sin llave configurada
    monkeypatch.setenv("INTERNO_LLAVE", "compartida")
    assert cliente.post("/interno/solicitud", json=aviso, headers={"x-interno-llave": "otra"}).status_code == 404
    assert cliente.post("/interno/solicitud", json=aviso, headers={"x-interno-llave": "compartida"}).status_code == 204
    consultas.vaciar()
    [s] = consultas.solicitudes(ruta_http="/api/salud-datos")
    assert s["id"] == aviso["id"] and s["estado"] == 200 and s["bytes"] == 516874 and s["version"] == "rust-92f2f17"
    assert s["visitante"] == consultas.seudonimo("200.1.2.3") and s["agente"] == "chrome · móvil"
    assert s["origen"] == "pantalla" and s["sesion"] == "ses-1234567890" and "juan@x.cl" not in s["parametros"]
    assert not consultas.solicitudes(ruta_http="/interno/solicitud")                  # el aviso mismo no se anota


def test_la_consulta_de_la_pantalla_lleva_el_id_del_request(cliente):
    r = cliente.post("/api/investigar", json={"pregunta": PREGUNTA, "lugar": "Las Condes"},
                     headers={"x-origen": "agente", "x-sesion": "ses-1234567890"})
    assert r.status_code == 200 and len(r.text.splitlines()) == 12
    consultas.vaciar()
    d = consultas.detalle(r.headers["x-solicitud-id"])
    assert d["canal"] == "web" and d["origen"] == "agente" and d["sesion"] == "ses-1234567890"
    assert d["request"]["ruta"] == "/api/investigar" and d["solicitud"] == d["id"]


def test_leer_pide_estar_en_el_servidor_o_la_llave(cliente, monkeypatch):
    cliente.post("/api/investigar", json={"pregunta": PREGUNTA})
    assert cliente.get("/api/consultas").json()["consultas"]
    assert cliente.get("/api/consultas", headers={"x-forwarded-for": "1.2.3.4"}).status_code == 403   # por el túnel
    monkeypatch.setenv("CONSULTAS_TOKEN", "secreto")
    assert cliente.get("/api/consultas").status_code == 403
    assert cliente.get("/api/consultas", headers={"authorization": "Bearer secreto"}).status_code == 200
    monkeypatch.delenv("CONSULTAS_TOKEN")
    monkeypatch.setenv("ZONA_PUBLICO", "1")
    assert cliente.get("/api/consultas/resumen").status_code == 403


def test_resumen_detalle_exportar_y_solicitudes(cliente):
    r = cliente.post("/api/investigar", json={"pregunta": PREGUNTA})
    id_ = r.headers["x-solicitud-id"]
    assert cliente.get("/api/consultas/resumen?dias=3").json()["totales"]["consultas"] == 1
    assert len(cliente.get(f"/api/consultas/{id_}?traza=1").json()["traza"]) == 12
    assert cliente.get("/api/consultas/no-existe").status_code == 404
    csv_ = cliente.get("/api/consultas/exportar?formato=csv").text.splitlines()
    assert csv_[0].startswith("id,inicio") and len(csv_) == 2
    jsonl = cliente.get("/api/consultas/exportar").text.splitlines()
    assert json.loads(jsonl[0])["id"] == id_
    assert any(s["ruta"] == "/api/investigar" for s in cliente.get("/api/solicitudes").json()["solicitudes"])


def test_te_sirvio(cliente, monkeypatch):
    id_ = cliente.post("/api/investigar", json={"pregunta": PREGUNTA}).headers["x-solicitud-id"]
    r = cliente.post(f"/api/consultas/{id_}/valoracion", json={"util": False, "comentario": "faltó la hora, llamar al 9 8765 4321"})
    assert r.json() == {"ok": True, "comentario_guardado": True}
    assert cliente.post("/api/consultas/no-existe/valoracion", json={"util": True}).status_code == 404
    assert cliente.post(f"/api/consultas/{id_}/valoracion", json={"util": "sí"}).status_code == 400
    consultas.vaciar()
    [v] = consultas.detalle(id_)["valoraciones"]
    assert v["util"] == 0 and "[TELÉFONO]" in v["comentario"]
    assert consultas.resumen()["valoraciones"]["no_utiles"] == 1
    assert len(consultas.buscar(valorada="no_util")["consultas"]) == 1
    monkeypatch.setenv("ZONA_PUBLICO", "1")                       # en el sitio público, solo el sí o el no
    assert cliente.post(f"/api/consultas/{id_}/valoracion", json={"util": True, "comentario": "bien"}).json() == {
        "ok": True, "comentario_guardado": False}


def test_la_respuesta_desde_la_prensa_queda_con_su_frase_medio_y_enlace():
    _correr(respuesta=False, prensa=True)
    d = consultas.detalle(consultas.buscar()["consultas"][0]["id"])
    assert d["estado"] == "prensa" and d["con_respuesta"] == 0
    assert d["respuesta"].startswith("Según latercera.com (2026-08-13, prensa): «un sitio eriazo en Visviri")
    assert d["respuesta"].endswith("https://www.latercera.com/x")
