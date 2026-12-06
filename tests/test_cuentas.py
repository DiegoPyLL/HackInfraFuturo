"""Cuentas opcionales: registro, sesión, historial, eliminar cuenta y acceso con Google simulado (sin red)."""

import json
import time
from urllib.parse import parse_qs, urlparse

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from starlette.testclient import TestClient

from chatbot.servidor import crear_app
from hif import cuentas

CONTRASENA = "una clave larga"
PREGUNTA = "Vivo en Mejillones. ¿Qué proyectos vienen?"


@pytest.fixture
def ruta_db(tmp_path):
    return tmp_path / "cuentas.sqlite"


@pytest.fixture
def cliente(ruta_db, monkeypatch):
    for v in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "URL_BASE_PUBLICA"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("SESION_SECRETO", "secreto-de-prueba")
    return TestClient(crear_app(modo_demo=True, ruta_cuentas=ruta_db))


def registrar(c, correo="ana@ejemplo.cl", contrasena=CONTRASENA):
    return c.post("/api/cuenta/registro", json={"correo": correo, "contrasena": contrasena, "nombre": "Ana"})


def consultas_en_db(ruta_db):
    return cuentas.Cuentas(ruta_db).consultas(1) if ruta_db.exists() else []


# ---------- registro, entrada y salida ----------

def test_la_base_se_crea_sola(ruta_db, cliente):
    assert ruta_db.exists()
    assert cliente.get("/api/cuenta").json() == {"sesion": False, "usuario": None, "google": False,
                                                 "largo_minimo": cuentas.LARGO_MINIMO}


def test_registro_deja_la_sesion_iniciada(cliente, ruta_db):
    r = registrar(cliente)
    assert r.status_code == 201
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "secure" not in cookie  # http: sin Secure
    assert cliente.get("/api/cuenta").json()["usuario"]["correo"] == "ana@ejemplo.cl"
    # La contraseña no queda en texto: solo el hash scrypt con su sal.
    fila = cuentas.Cuentas(ruta_db)._con().execute("SELECT hash_contrasena FROM usuarios").fetchone()[0]
    assert fila.startswith("scrypt$") and CONTRASENA not in fila


def test_cookie_secure_por_https(ruta_db, monkeypatch):
    monkeypatch.setenv("SESION_SECRETO", "x")
    c = TestClient(crear_app(modo_demo=True, ruta_cuentas=ruta_db), base_url="https://testserver")
    assert "secure" in registrar(c).headers["set-cookie"].lower()


def test_sal_distinta_por_usuario():
    assert cuentas.hash_contrasena(CONTRASENA) != cuentas.hash_contrasena(CONTRASENA)
    assert cuentas.verificar_contrasena(CONTRASENA, cuentas.hash_contrasena(CONTRASENA))
    assert not cuentas.verificar_contrasena("otra clave larga", cuentas.hash_contrasena(CONTRASENA))


def test_registro_valida_correo_y_largo(cliente):
    assert registrar(cliente, correo="no-es-correo").status_code == 400
    r = registrar(cliente, contrasena="corta")
    assert r.status_code == 400 and str(cuentas.LARGO_MINIMO) in r.json()["error"]
    assert cliente.post("/api/cuenta/registro", content=b"correo=a").status_code == 400  # pide JSON


def test_registro_repetido_no_revela_nada(cliente):
    registrar(cliente)
    r = registrar(cliente, correo="ANA@ejemplo.cl ")
    assert r.status_code == 400 and r.json()["error"] == cuentas.MENSAJE_REGISTRO


def test_entrar_y_salir(cliente):
    registrar(cliente)
    cliente.post("/api/cuenta/salir")
    assert cliente.get("/api/cuenta").json()["sesion"] is False
    r = cliente.post("/api/cuenta/entrar", json={"correo": "Ana@Ejemplo.cl", "contrasena": CONTRASENA})
    assert r.status_code == 200 and cliente.get("/api/cuenta").json()["sesion"] is True
    r = cliente.post("/api/cuenta/salir")
    assert "max-age=0" in r.headers["set-cookie"].lower()
    assert cliente.get("/api/cuenta").json()["sesion"] is False


def test_error_generico_al_entrar(cliente):
    registrar(cliente)
    cliente.post("/api/cuenta/salir")
    clave_mala = cliente.post("/api/cuenta/entrar", json={"correo": "ana@ejemplo.cl", "contrasena": "x" * 12})
    sin_cuenta = cliente.post("/api/cuenta/entrar", json={"correo": "nadie@ejemplo.cl", "contrasena": CONTRASENA})
    assert clave_mala.status_code == sin_cuenta.status_code == 401
    assert clave_mala.json() == sin_cuenta.json() == {"error": cuentas.MENSAJE_ENTRAR}


def test_cookie_alterada_no_vale(cliente):
    registrar(cliente)
    valor = cliente.cookies[cuentas.COOKIE_SESION]
    cliente.cookies.clear()
    cuerpo, firma = valor.split(".")
    otro = cuentas._b64(json.dumps({"u": 2, "exp": int(time.time()) + 999}).encode())
    cliente.cookies.set(cuentas.COOKIE_SESION, f"{otro}.{firma}")
    assert cliente.get("/api/cuenta").json()["sesion"] is False


# ---------- historial ----------

def test_sin_sesion_no_se_guarda_nada(cliente, ruta_db):
    assert cliente.post("/api/preguntar", json={"pregunta": PREGUNTA}).status_code == 200
    assert cliente.get("/api/cuenta/consultas").status_code == 401
    con = cuentas.Cuentas(ruta_db)._con()
    assert con.execute("SELECT COUNT(*) FROM consultas").fetchone()[0] == 0


def test_historial_guardar_listar_borrar(cliente):
    registrar(cliente)
    for p in (PREGUNTA, "¿Pueden construir 30 pisos en Estación Central?", "¿Qué hay cerca en Calbuco?"):
        assert cliente.post("/api/preguntar", json={"pregunta": p, "perfil": "municipio"}).status_code == 200
    lista = cliente.get("/api/cuenta/consultas").json()["consultas"]
    assert [x["pregunta"] for x in lista][-1] == PREGUNTA  # la más nueva primero
    primera = lista[-1]
    assert primera["origen"] == "chat" and primera["perfil"] == "municipio" and primera["lente"] == "mejillones"
    assert primera["fecha"] and 0 < len(primera["resumen"]) <= cuentas.LARGO_RESUMEN

    assert cliente.delete(f"/api/cuenta/consultas/{primera['id']}").status_code == 200
    assert cliente.delete(f"/api/cuenta/consultas/{primera['id']}").status_code == 404
    assert len(cliente.get("/api/cuenta/consultas").json()["consultas"]) == 2

    assert cliente.delete("/api/cuenta/consultas").json() == {"borradas": 2}
    assert cliente.get("/api/cuenta/consultas").json()["consultas"] == []


def test_no_se_borran_consultas_ajenas(cliente, ruta_db):
    registrar(cliente)
    cliente.post("/api/preguntar", json={"pregunta": PREGUNTA})
    id_ana = cliente.get("/api/cuenta/consultas").json()["consultas"][0]["id"]
    cliente.post("/api/cuenta/salir")
    registrar(cliente, correo="beto@ejemplo.cl")
    assert cliente.delete(f"/api/cuenta/consultas/{id_ana}").status_code == 404
    cliente.delete("/api/cuenta/consultas")
    assert len(cuentas.Cuentas(ruta_db).consultas(1)) == 1


def test_consultas_del_globo(cliente, monkeypatch):
    from hif.zona import contrato

    monkeypatch.setattr(contrato, "preguntar", lambda *a: {"respuesta": "ok"})
    cuerpo = {"pregunta": "¿Cómo está el aire?", "lugar": "Mejillones", "perfil": "vivo_aqui"}
    assert cliente.post("/globo/api/preguntar", json=cuerpo).status_code == 200  # sin sesión: nada
    registrar(cliente)
    assert cliente.post("/globo/api/preguntar", json=cuerpo).json() == {"respuesta": "ok"}
    lista = cliente.get("/api/cuenta/consultas").json()["consultas"]
    assert len(lista) == 1 and lista[0]["origen"] == "globo" and lista[0]["lente"] == "Mejillones"


def test_tope_de_consultas(ruta_db, monkeypatch):
    monkeypatch.setattr(cuentas, "MAX_CONSULTAS", 3)
    db = cuentas.Cuentas(ruta_db)
    db.iniciar()
    u = db.registrar("ana@ejemplo.cl", CONTRASENA)
    for i in range(5):
        db.guardar_consulta(u.id, f"pregunta {i}", origen="chat")
    assert [x["pregunta"] for x in db.consultas(u.id)] == ["pregunta 4", "pregunta 3", "pregunta 2"]


# ---------- eliminar la cuenta ----------

def test_eliminar_cuenta(cliente, ruta_db):
    registrar(cliente)
    cliente.post("/api/preguntar", json={"pregunta": PREGUNTA})
    cookie = cliente.cookies[cuentas.COOKIE_SESION]
    assert cliente.request("DELETE", "/api/cuenta", json={}).status_code == 400  # pide confirmar
    assert cliente.request("DELETE", "/api/cuenta", json={"confirmar": True}).status_code == 200
    con = cuentas.Cuentas(ruta_db)._con()
    assert con.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM consultas").fetchone()[0] == 0
    cliente.cookies.set(cuentas.COOKIE_SESION, cookie)  # la cookie vieja ya no abre nada
    assert cliente.get("/api/cuenta/consultas").status_code == 401


# ---------- Google, con sus respuestas simuladas ----------

LLAVE = rsa.generate_private_key(public_exponent=65537, key_size=2048)
JWK = {**json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(LLAVE.public_key())), "kid": "k1", "alg": "RS256", "use": "sig"}
CLIENTE_ID = "cliente-de-prueba.apps.googleusercontent.com"


def id_token(nonce, **cambios):
    ahora = int(time.time())
    datos = {"iss": "https://accounts.google.com", "aud": CLIENTE_ID, "sub": "google-123", "email": "ana@ejemplo.cl",
             "email_verified": True, "name": "Ana G", "iat": ahora, "exp": ahora + 600, "nonce": nonce, **cambios}
    return jwt.encode(datos, LLAVE, algorithm="RS256", headers={"kid": "k1"})


@pytest.fixture
def google(cliente, monkeypatch):
    """Google configurado; `pedidos` anota lo que se habría enviado al endpoint de token."""
    monkeypatch.setenv("GOOGLE_CLIENT_ID", CLIENTE_ID)
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "no-es-real")
    monkeypatch.setenv("URL_BASE_PUBLICA", "https://tunel.ejemplo.dev/")
    monkeypatch.setattr(cuentas, "_llaves_google", lambda: {"keys": [JWK]})
    estado = {"pedidos": [], "token": lambda nonce: id_token(nonce)}

    def pedir_token(codigo, uri):
        estado["pedidos"].append((codigo, uri))
        return {"id_token": estado["token"](estado["nonce"])}

    monkeypatch.setattr(cuentas, "_pedir_token", pedir_token)
    return estado


def ir_a_google(cliente, google):
    r = cliente.get("/auth/google", follow_redirects=False)
    assert r.status_code == 302
    q = parse_qs(urlparse(r.headers["location"]).query)
    assert q["redirect_uri"] == ["https://tunel.ejemplo.dev/auth/google/callback"]
    assert q["client_id"] == [CLIENTE_ID] and q["response_type"] == ["code"] and "openid" in q["scope"][0]
    google["nonce"] = q["nonce"][0]
    return q["state"][0]


def test_sin_google_no_hay_boton(cliente):
    assert cliente.get("/api/cuenta").json()["google"] is False
    assert cliente.get("/auth/google", follow_redirects=False).status_code == 404


def test_google_crea_la_cuenta(cliente, google):
    assert cliente.get("/api/cuenta").json()["google"] is True
    state = ir_a_google(cliente, google)
    r = cliente.get(f"/auth/google/callback?code=abc&state={state}", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/?cuenta=google"
    assert google["pedidos"] == [("abc", "https://tunel.ejemplo.dev/auth/google/callback")]
    u = cliente.get("/api/cuenta").json()["usuario"]
    assert u["correo"] == "ana@ejemplo.cl" and u["con_google"] and not u["con_contrasena"]
    # Una cuenta solo de Google no entra con contraseña (y el error es el genérico).
    cliente.post("/api/cuenta/salir")
    r = cliente.post("/api/cuenta/entrar", json={"correo": "ana@ejemplo.cl", "contrasena": CONTRASENA})
    assert r.status_code == 401


def test_google_vincula_correo_existente(cliente, google, ruta_db):
    registrar(cliente)
    cliente.post("/api/cuenta/salir")
    state = ir_a_google(cliente, google)
    cliente.get(f"/auth/google/callback?code=abc&state={state}", follow_redirects=False)
    u = cliente.get("/api/cuenta").json()["usuario"]
    assert u["con_google"] and not u["con_contrasena"]  # la contraseña sin verificar se borra al vincular
    assert cuentas.Cuentas(ruta_db)._con().execute("SELECT COUNT(*) FROM usuarios").fetchone()[0] == 1


@pytest.mark.parametrize("cambio", [
    {"aud": "otro-cliente"}, {"iss": "https://evil.example"}, {"exp": int(time.time()) - 3600},
    {"nonce": "otro"}, {"email_verified": False},
])
def test_google_rechaza_tokens_malos(cliente, google, cambio):
    google["token"] = lambda nonce: id_token(nonce, **{"nonce": nonce, **cambio})
    state = ir_a_google(cliente, google)
    r = cliente.get(f"/auth/google/callback?code=abc&state={state}", follow_redirects=False)
    assert r.headers["location"] == "/?cuenta=error"
    assert cliente.get("/api/cuenta").json()["sesion"] is False


def test_google_rechaza_firma_ajena(cliente, google):
    otra = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    google["token"] = lambda nonce: jwt.encode(
        {"iss": "https://accounts.google.com", "aud": CLIENTE_ID, "sub": "x", "email": "x@y.cl", "email_verified": True,
         "iat": int(time.time()), "exp": int(time.time()) + 600, "nonce": nonce}, otra, algorithm="RS256",
        headers={"kid": "k1"})
    state = ir_a_google(cliente, google)
    r = cliente.get(f"/auth/google/callback?code=abc&state={state}", follow_redirects=False)
    assert r.headers["location"] == "/?cuenta=error"


def test_google_state_distinto_no_llama_a_google(cliente, google):
    ir_a_google(cliente, google)
    r = cliente.get("/auth/google/callback?code=abc&state=otro", follow_redirects=False)
    assert r.headers["location"] == "/?cuenta=error" and google["pedidos"] == []
    cliente.cookies.clear()  # sin la cookie del viaje, tampoco
    r = cliente.get("/auth/google/callback?code=abc&state=x", follow_redirects=False)
    assert r.headers["location"] == "/?cuenta=error" and google["pedidos"] == []


def test_google_cancelado(cliente, google):
    ir_a_google(cliente, google)
    r = cliente.get("/auth/google/callback?error=access_denied", follow_redirects=False)
    assert r.headers["location"] == "/?cuenta=cancelado"


def test_portada_con_boton_discreto(cliente):
    html = cliente.get("/").text
    assert 'id="cuenta-boton"' in html and "/static/cuenta.js" in html
    assert cliente.get("/static/cuenta.js").status_code == 200


# ---------- toma de cuenta anticipada: registrar el correo de otra persona antes que ella entre con Google ----------

def test_vincular_google_borra_la_contrasena_del_atacante(cliente, google):
    atacante = cliente
    assert registrar(atacante, correo="ana@ejemplo.cl", contrasena="clave del atacante").status_code == 201
    victima = TestClient(cliente.app)
    state = ir_a_google(victima, google)  # Google dice que ana@ejemplo.cl es de verdad de Ana
    assert victima.get(f"/auth/google/callback?code=abc&state={state}",
                       follow_redirects=False).headers["location"] == "/?cuenta=google"
    r = TestClient(cliente.app).post("/api/cuenta/entrar",
                                     json={"correo": "ana@ejemplo.cl", "contrasena": "clave del atacante"})
    assert r.status_code == 401 and r.json() == {"error": cuentas.MENSAJE_ENTRAR}


def test_cookie_anterior_a_la_vinculacion_no_lee_ni_escribe(cliente, google, ruta_db, monkeypatch):
    from hif.zona import contrato

    monkeypatch.setattr(contrato, "preguntar", lambda *a: {"respuesta": "ok"})
    atacante = cliente
    registrar(atacante, correo="ana@ejemplo.cl", contrasena="clave del atacante")
    victima = TestClient(cliente.app)
    state = ir_a_google(victima, google)
    victima.get(f"/auth/google/callback?code=abc&state={state}", follow_redirects=False)
    victima.post("/api/preguntar", json={"pregunta": PREGUNTA})

    # La cookie del atacante es de antes de la vinculación: no ve la cuenta ni el historial de Ana.
    assert atacante.get("/api/cuenta").json()["sesion"] is False
    assert atacante.get("/api/cuenta/consultas").status_code == 401
    assert atacante.delete("/api/cuenta/consultas").status_code == 401
    assert atacante.request("DELETE", "/api/cuenta", json={"confirmar": True}).status_code == 401
    # Y tampoco escribe en ella, ni desde el chat ni desde el globo (las respuestas siguen saliendo).
    assert atacante.post("/api/preguntar", json={"pregunta": "¿Qué hay cerca en Calbuco?"}).status_code == 200
    assert atacante.post("/globo/api/preguntar", json={"pregunta": "¿Cómo está el aire?"}).status_code == 200
    preguntas = [x["pregunta"] for x in victima.get("/api/cuenta/consultas").json()["consultas"]]
    assert preguntas == [PREGUNTA]


def test_flujos_normales_no_cambian_con_la_generacion(cliente, google):
    # Entrar con contraseña varias veces: cada cookie sigue valiendo (no cambian las credenciales).
    registrar(cliente)
    primera = cliente.cookies[cuentas.COOKIE_SESION]
    otro = TestClient(cliente.app)
    assert otro.post("/api/cuenta/entrar", json={"correo": "ana@ejemplo.cl", "contrasena": CONTRASENA}).status_code == 200
    cliente.post("/api/preguntar", json={"pregunta": PREGUNTA})
    assert len(otro.get("/api/cuenta/consultas").json()["consultas"]) == 1
    assert cliente.cookies[cuentas.COOKIE_SESION] == primera

    # Volver a entrar con la misma cuenta de Google no invalida la sesión de Google anterior.
    g1 = TestClient(cliente.app)
    state = ir_a_google(g1, google)
    g1.get(f"/auth/google/callback?code=abc&state={state}", follow_redirects=False)
    google["token"] = lambda nonce: id_token(nonce, sub="google-456", email="beto@ejemplo.cl")
    beto1 = TestClient(cliente.app)
    state = ir_a_google(beto1, google)
    beto1.get(f"/auth/google/callback?code=abc&state={state}", follow_redirects=False)
    beto2 = TestClient(cliente.app)
    state = ir_a_google(beto2, google)
    beto2.get(f"/auth/google/callback?code=abc&state={state}", follow_redirects=False)
    assert beto1.get("/api/cuenta").json()["usuario"]["correo"] == "beto@ejemplo.cl"
    assert beto2.get("/api/cuenta/consultas").status_code == 200


def test_iniciar_agrega_la_columna_a_una_base_antigua(ruta_db):
    import sqlite3

    con = sqlite3.connect(ruta_db)
    con.executescript(cuentas.ESQUEMA.replace("    sesion_gen INTEGER NOT NULL DEFAULT 0,\n", ""))
    con.execute("INSERT INTO usuarios (correo, hash_contrasena) VALUES (?, ?)",
                ("ana@ejemplo.cl", cuentas.hash_contrasena(CONTRASENA)))
    con.commit()
    con.close()
    db = cuentas.Cuentas(ruta_db)
    db.iniciar()
    db.iniciar()  # dos veces no falla
    u = db.entrar("ana@ejemplo.cl", CONTRASENA)
    assert u and u.gen == 0 and db.sesion(u.id, 0)
