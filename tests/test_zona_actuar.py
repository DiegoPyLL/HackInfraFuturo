"""«Toma acción» (hif/zona/actuar.py): el plan de pasos después del reporte y sus rutas. Sin red."""

from starlette.testclient import TestClient

from hif import calle
from hif.zona import actuar, api

RIESGO_DENTRO = {"clave": "riesgo.area_1", "etiqueta": "Área de riesgo · tu lugar", "extra": {"hallazgo": True},
                 "valor": "El lugar está DENTRO de un área de riesgo definida en los planes reguladores: «Inundación».",
                 "fuente": "GeoIDE MINVU · Áreas de riesgo", "url": "https://ide.minvu.cl", "fecha": "2026-12-05"}
TSUNAMI = {"clave": "tsunami.zona", "etiqueta": "Tsunami · tu lugar", "extra": {"hallazgo": True},
           "valor": "El lugar está dentro del área que SENAPRED manda evacuar ante una alerta de tsunami.",
           "fuente": "SENAPRED", "url": "https://senapred.cl/visor-preparado/"}
SIN_HALLAZGO = {"clave": "relaves.cercanos", "etiqueta": "Relaves", "extra": {},
                "valor": "No hay relaves a menos de 5 km.", "fuente": "Sernageomin"}
EN_TRAMITE = {"nombre": "Planta Desaladora Norte", "estado": "en_tramite", "tipo": "proyecto_seia",
              "url": "https://seia.sea.gob.cl/expediente/ficha/fichaPrincipal.php?id_expediente=123",
              "titular": "Aguas S.A.", "fuente": "SEIA", "fecha": "2026-11-01"}


def _plan(**cuerpo):
    return actuar.plan(actuar.normalizar({"lugar": {"comuna": "Mejillones", "nombre": "Mejillones"}, **cuerpo}))


def _por_id(r, id_):
    return next(p for p in r["pasos"] if p["id"] == id_)


def test_lo_que_declaro_la_persona_va_primero_y_marcado_como_no_verificado():
    r = _plan(hallazgos=[{"tipo": "contaminacion", "descripcion": "Bota polvo negro todas las noches"}],
              datos=[RIESGO_DENTRO])
    primero = r["pasos"][0]
    assert primero["origen"] == "hallazgo" and primero["canal"]["id"] == "sma"
    assert primero["por_que"][0]["verificado"] is False
    assert "Bota polvo negro" in primero["borrador"] and "Mejillones" in primero["borrador"]
    assert primero["canal"]["plazo"]["dias"] == 60  # LOSMA art. 21
    assert primero["canal"]["web"]["url"] == "https://denuncia.sma.gob.cl"


def test_el_riesgo_de_la_ficha_trae_su_fuente_oficial():
    r = _plan(datos=[RIESGO_DENTRO, SIN_HALLAZGO])
    p = _por_id(r, "riesgo")
    assert p["urgencia"] == "alta" and p["canal"]["id"] == "transparencia"
    assert p["por_que"][0] == {"texto": RIESGO_DENTRO["valor"], "fuente": RIESGO_DENTRO["fuente"],
                               "url": RIESGO_DENTRO["url"], "fecha": "2026-12-05", "verificado": True}
    assert p["canal"]["si_no_responden"]["dias"] == 15  # amparo ante el CPLT
    assert not any(x["id"] == "relaves" for x in r["pasos"])  # sin hallazgo no hay paso


def test_tsunami_lleva_a_prepararse_con_senapred_sin_borrador():
    p = _por_id(_plan(datos=[TSUNAMI]), "evacuacion")
    assert p["tipo"] == "prevencion" and p["borrador"] == "" and "visor-preparado" in p["canal"]["web"]["url"]


def test_un_proyecto_en_tramite_se_observa_en_su_ficha_del_seia_y_se_comparte():
    p = _por_id(_plan(proyectos=[EN_TRAMITE, {"nombre": "Otro", "estado": "aprobado"}]), "seia0")
    assert p["canal"]["web"]["url"] == EN_TRAMITE["url"]
    assert p["colectivo"] and "10 personas" in p["nota"]
    assert "Planta Desaladora Norte" in p["borrador"]


def test_agua_distingue_reclamo_a_la_sanitaria_de_denuncia_a_la_dga():
    sanitaria = _plan(hallazgos=[{"tipo": "agua", "descripcion": "Hay cortes de agua potable cada semana"}])
    pozo = _plan(hallazgos=[{"tipo": "agua", "descripcion": "Un camión extrae agua del estero de noche"}])
    assert sanitaria["pasos"][0]["canal"]["id"] == "siss"
    assert pozo["pasos"][0]["canal"]["id"] == "dga"


def test_los_datos_personales_de_la_descripcion_no_entran_al_borrador():
    r = _plan(hallazgos=[{"tipo": "obra", "descripcion": "Llámenme al +56 9 8765 4321 o a juana@correo.cl"}])
    texto = r["pasos"][0]["borrador"] + str(r["pasos"][0]["por_que"])
    assert "8765" not in texto and "juana@correo.cl" not in texto


def test_siempre_termina_con_la_reunion_y_la_oirs_y_no_pasa_de_ocho():
    muchos = [{"tipo": t, "descripcion": f"problema {i}"} for i, t in enumerate(
        ["contaminacion", "aire", "agua", "obra", "riesgo", "servidumbre", "otro", "agua"])]
    r = _plan(hallazgos=muchos, datos=[RIESGO_DENTRO, TSUNAMI], proyectos=[EN_TRAMITE])
    assert len(r["pasos"]) <= actuar.MAX_PASOS
    assert [p["id"] for p in r["pasos"][-2:]] == ["reunion", "oirs"]
    assert _por_id(r, "reunion")["canal"]["plazo"]["dias"] == 3  # Ley del Lobby
    assert {e["numero"] for e in r["emergencias"]} >= {"133", "131", "132"}


def test_la_comuna_se_pone_en_los_canales_municipales_y_hay_busqueda_marcada():
    p = _por_id(_plan(), "oirs")
    assert p["destinatario"] == "Municipalidad de Mejillones"
    assert "Mejillones" in p["canal"]["presencial"]
    assert p["canal"]["buscar"]["url"].startswith("https://www.google.com/search?q=OIRS+Municipalidad+de+Mejillones")


def test_la_accion_de_la_lente_y_la_sugerida_eligen_su_canal_y_no_se_repiten():
    acciones = [{"titulo": "Pedir los datos de calidad del aire", "canal": "Solicitud de transparencia",
                 "destinatario": "Ministerio del Medio Ambiente", "url": "https://www.portaltransparencia.cl",
                 "borrador": "Solicito…"},
                {"titulo": "Denunciar un incumplimiento ambiental", "canal": "Denuncia a la Superintendencia del Medio "
                 "Ambiente", "destinatario": "SMA", "url": "https://www.sma.gob.cl", "borrador": "Denuncio…"},
                {"titulo": "Pedir los datos de calidad del aire", "canal": "Solicitud de transparencia",
                 "destinatario": "Otro", "url": "", "borrador": "Repetido"}]
    r = _plan(acciones=acciones, sugerido={"accion": "Pedir el permiso de la obra", "destinatario":
                                           "Dirección de Obras Municipales de Mejillones", "borrador": "Solicito…"})
    ids = {p["titulo"]: p["canal"]["id"] for p in r["pasos"]}
    assert ids["Pedir los datos de calidad del aire"] == "transparencia"
    assert ids["Denunciar un incumplimiento ambiental"] == "sma"
    assert ids["Pedir el permiso de la obra"] == "dom"
    assert sum(1 for p in r["pasos"] if p["titulo"] == "Pedir los datos de calidad del aire") == 1


def test_entrada_rara_no_bota_el_plan():
    r = actuar.plan(actuar.normalizar({"datos": "no es lista", "hallazgos": [None, {"tipo": "x"}], "lugar": "Buin"}))
    assert r["lugar"] == "Buin" and [p["id"] for p in r["pasos"]] == ["reunion", "oirs"]
    assert "[comuna]" in r["pasos"][0]["borrador"]


def test_todos_los_canales_tienen_organismo_y_su_web_es_https():
    for id_, c in actuar.CANALES.items():
        assert c["organismo"] and c["modo"], id_
        if web := c.get("web"):
            assert web["url"].startswith("https://"), id_


def test_ruta_actuar():
    cliente = TestClient(api.app)
    r = cliente.post("/api/actuar", json={"lugar": {"comuna": "Calbuco"}, "datos": [TSUNAMI]})
    assert r.status_code == 200 and any(p["id"] == "evacuacion" for p in r.json()["pasos"])
    assert cliente.post("/api/actuar", json=[1, 2]).status_code == 400


def test_ruta_mensaje_guarda_anonimo_en_la_capa_calle(monkeypatch):
    recibido = {}

    def falso(**k):
        recibido.update(k)
        return {"id": "abc123", "texto": "Mañana hay reunión en la sede"}

    monkeypatch.setattr(calle, "procesar_reporte", falso)
    cliente = TestClient(api.app)
    r = cliente.post("/api/mensaje", json={"texto": "Mañana hay reunión en la sede", "lat": -23.1, "lon": -70.4})
    assert r.status_code == 200 and r.json() == {"id": "abc123", "texto": "Mañana hay reunión en la sede",
                                                 "verificado": False}
    assert recibido["lat"] == -23.1 and recibido["direccion"] is None
    assert cliente.post("/api/mensaje", json={"texto": "  "}).status_code == 400


def test_el_checklist_de_documentos_de_la_lente_pasa_al_paso():
    accion = {"titulo": "Revisar el predio antes de comprar", "canal": "Certificado de Informaciones Previas",
              "destinatario": "Dirección de Obras Municipales de Buin", "url": "", "borrador": "Solicito el CIP…",
              "documentos": [{"nombre": "Certificado de Informaciones Previas", "donde": "DOM", "para_que": "qué se "
                              "puede construir", "url": ""}, {"sin": "nombre"}]}
    p = next(x for x in _plan(acciones=[accion])["pasos"] if x["origen"] == "lente")
    assert p["canal"]["id"] == "dom"
    assert p["documentos"] == [{"nombre": "Certificado de Informaciones Previas", "donde": "DOM",
                                "para_que": "qué se puede construir", "url": ""}]


def test_lo_generico_sobra_si_hay_un_paso_concreto_por_el_mismo_canal():
    generica = {"titulo": "Opinar sobre un proyecto en evaluación", "canal": "Observación ciudadana en el SEIA",
                "destinatario": "Servicio de Evaluación Ambiental (SEA)", "url": "https://seia.sea.gob.cl",
                "borrador": "En el marco…"}
    r = _plan(proyectos=[EN_TRAMITE], acciones=[generica],
              sugerido={"accion": "Presentar observaciones en el SEIA", "destinatario": "SEA", "borrador": "Observo…"})
    sea = [p["titulo"] for p in r["pasos"] if p["canal"]["id"] == "sea"]
    assert sea == ["Opinar sobre «Planta Desaladora Norte»"]
    assert any(p["titulo"] == "Opinar sobre un proyecto en evaluación" for p in _plan(acciones=[generica])["pasos"])


def test_entre_los_sancionados_se_elige_el_de_mayor_multa():
    chico = {"nombre": "Alumbrado público", "estado": "sancionado", "multa_uta": 0, "procedimientos": 1}
    grande = {"nombre": "Termoeléctrica", "estado": "sancionado", "multa_uta": 1500, "procedimientos": 2}
    assert "Termoeléctrica" in _por_id(_plan(proyectos=[chico, grande]), "sma_sancionado")["titulo"]


def test_los_tipos_del_peritaje_van_a_su_organismo():
    canal = {t: _plan(hallazgos=[{"tipo": t, "descripcion": "Pasa todas las noches"}])["pasos"][0]["canal"]["id"]
             for t in ("alcantarillado", "ruido", "luz", "seguridad")}
    assert canal == {"alcantarillado": "siss", "ruido": "sma", "luz": "sma", "seguridad": "transparencia"}
    ruido = _plan(hallazgos=[{"tipo": "ruido", "descripcion": "Una faena hace ruido de noche"}])["pasos"][0]
    assert "D.S. 38/2011" in ruido["borrador"] and "133" in ruido["nota"]


def test_dos_areas_de_riesgo_con_la_misma_norma_quedan_en_un_solo_antecedente():
    base = {"etiqueta": "Área de riesgo", "extra": {"hallazgo": True}, "fuente": "GeoIDE MINVU",
            "url": "https://geoide.minvu.cl", "fecha": "2026-12-06"}
    norma = "Norma: Art 8.2.1.2 Derrumbes."
    datos = [{**base, "clave": "riesgo.a1", "valor": f"A menos de 4,0 km hay un área de riesgo: «IPI». {norma}"},
             {**base, "clave": "riesgo.a2", "valor": f"A menos de 4,0 km hay un área de riesgo: «IPX». {norma}"},
             {**base, "clave": "riesgo.a3", "valor": f"A menos de 4,0 km hay un área de riesgo: «IPI». {norma}"}]
    p = _por_id(_plan(datos=datos), "riesgo")
    assert [x["texto"] for x in p["por_que"]] == [f"A menos de 4,0 km hay un área de riesgo: «IPI» e «IPX». {norma}"]


def test_juntar_citas_no_mezcla_fuentes_ni_lo_declarado():
    a = {"texto": "Zona «A».", "fuente": "F1", "url": "", "fecha": "", "verificado": True}
    b = {"texto": "Zona «B».", "fuente": "F2", "url": "", "fecha": "", "verificado": True}
    c = {"texto": "Zona «C».", "fuente": "F1", "url": "", "fecha": "", "verificado": True}
    yo = {"texto": "Zona «D».", "fuente": "Lo declaraste tú", "url": "", "fecha": "", "verificado": False}
    r = actuar.juntar_citas([a, b, c, yo, yo])
    assert [x["texto"] for x in r] == ["Zona «A» y «C».", "Zona «B».", "Zona «D»."]
    assert a["texto"] == "Zona «A»."  # no toca el original
