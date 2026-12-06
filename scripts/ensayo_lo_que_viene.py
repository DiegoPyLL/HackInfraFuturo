"""Ensayo de la demo de «Lo que viene» (issue #40): las preguntas precalculadas de cada lente, sin red.

    uv run python scripts/ensayo_lo_que_viene.py            # levanta el chatbot --demo en un puerto libre
    uv run python scripts/ensayo_lo_que_viene.py --con-red  # sin bloquear la red (para comparar)

Levanta `python -m chatbot.servidor --demo` en un puerto libre (nunca el 8080, que es el de la mesa) con la red
bloqueada: cualquier conexión que no sea a 127.0.0.1 falla y queda anotada. Por cada lente envía a
POST /api/preguntar las preguntas de data/lentes/<slug>/demo.json (Calbuco, además, las de demo_mar.json) y revisa:

  llega    responde 200 con JSON y sin error
  texto    la respuesta trae el texto precalculado de esa pregunta (no el de otra)
  fuentes  trae al menos una fuente con URL
  mapa     mueve el mapa a la lente y GET /api/mapa/lente/<slug> entrega sus proyectos (GeoJSON con puntos)

Cada pregunta va con `lente`, como la manda la interfaz: el chat no guarda historial y «¿Y el agua?» se responde
con el lugar que muestra el mapa. Termina con «Todo listo para la mesa» solo si todo pasa y nadie salió a la red.
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
LENTES = RAIZ / "data" / "lentes"
# Orden del guion (#40): ciudad, industria, mar.
ORDEN = (("estacion-central", ("demo.json",)), ("mejillones", ("demo.json",)), ("calbuco", ("demo.json", "demo_mar.json")))
PUERTO_MESA = 8080
OK, NO = "✔", "✘"

# Se ejecuta dentro del servidor antes de importar nada: toda conexión fuera de la máquina falla y se anota.
GUARDIA = r"""
import os, socket, sys
_REG = os.environ["ENSAYO_REGISTRO_RED"]
_LOCAL = {"127.0.0.1", "::1", "localhost", "0.0.0.0", None, ""}

def _anotar(destino):
    with open(_REG, "a", encoding="utf-8") as f:
        f.write(f"{destino}\n")
    return OSError(f"ensayo sin red: conexión bloqueada a {destino}")

def _host(direccion):
    return direccion[0] if isinstance(direccion, tuple) else direccion

_getaddrinfo = socket.getaddrinfo
def getaddrinfo(host, *a, **k):
    h = host.decode() if isinstance(host, bytes) else host
    if h not in _LOCAL:
        raise socket.gaierror(-2, str(_anotar(h)))
    return _getaddrinfo(host, *a, **k)

_connect, _connect_ex = socket.socket.connect, socket.socket.connect_ex
def connect(self, direccion):
    if self.family in (socket.AF_INET, socket.AF_INET6) and _host(direccion) not in _LOCAL:
        raise _anotar(_host(direccion))
    return _connect(self, direccion)
def connect_ex(self, direccion):
    if self.family in (socket.AF_INET, socket.AF_INET6) and _host(direccion) not in _LOCAL:
        _anotar(_host(direccion))
        return 111
    return _connect_ex(self, direccion)

socket.getaddrinfo, socket.socket.connect, socket.socket.connect_ex = getaddrinfo, connect, connect_ex
sys.argv = ["chatbot.servidor", *sys.argv[1:]]
from chatbot.servidor import main
main()
"""


def puerto_libre() -> int:
    while True:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            puerto = s.getsockname()[1]
        if puerto != PUERTO_MESA:
            return puerto


def preguntas() -> list[tuple[str, str, dict]]:
    """(slug, archivo, entrada) de cada pregunta precalculada, en el orden del guion."""
    salida = []
    for slug, archivos in ORDEN:
        for archivo in archivos:
            ruta = LENTES / slug / archivo
            if not ruta.is_file():
                print(f"Falta {ruta.relative_to(RAIZ)}: esa lente queda sin ensayar.", file=sys.stderr)
                continue
            salida += [(slug, archivo, e) for e in json.loads(ruta.read_text(encoding="utf-8"))]
    return salida


def capas_sin_dibujar(slug: str, entrada: dict) -> list[str]:
    """Archivos .geojson que nombra la entrada y que el mapa del chat no dibuja (solo muestra proyectos.geojson)."""
    nombres = [p.split()[0] for p in str(entrada.get("mapa") or "").split("+") if p.split()]
    return [n for n in nombres if n.endswith(".geojson") and n != "proyectos.geojson" and (LENTES / slug / n).is_file()]


def revisar(respuesta: dict | None, entrada: dict, slug: str, geojson_ok: bool) -> dict[str, bool]:
    r = respuesta or {}
    texto = str(r.get("respuesta") or "")
    fuentes = r.get("fuentes") or []
    return {
        "llega": respuesta is not None and "error" not in r,
        "texto": bool(entrada.get("texto")) and entrada["texto"].strip() in texto,
        "fuentes": bool(fuentes) and all(str(f.get("url", "")).startswith("https://") for f in fuentes),
        "mapa": (r.get("mapa") or {}).get("lente") == slug and geojson_ok,
    }


class Cliente:
    """Peticiones al chatbot por HTTP, sin proxies (el ensayo no debe salir de la máquina)."""

    def __init__(self, base: str):
        self.base = base
        self.abridor = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def get(self, ruta: str, tiempo: float = 10) -> tuple[int, bytes]:
        try:
            with self.abridor.open(self.base + ruta, timeout=tiempo) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def preguntar(self, pregunta: str, lente: str) -> tuple[dict | None, float]:
        cuerpo = json.dumps({"pregunta": pregunta, "perfil": "vecino", "lente": lente}).encode()
        pedido = urllib.request.Request(self.base + "/api/preguntar", data=cuerpo,
                                        headers={"Content-Type": "application/json"}, method="POST")
        t0 = time.perf_counter()
        try:
            with self.abridor.open(pedido, timeout=30) as r:
                datos = json.loads(r.read()) if r.status == 200 else None
        except (urllib.error.URLError, TimeoutError, ValueError):
            datos = None
        return datos, (time.perf_counter() - t0) * 1000


def geojson_lente(cliente: Cliente, slug: str) -> bool:
    estado, cuerpo = cliente.get(f"/api/mapa/lente/{slug}")
    try:
        return estado == 200 and len(json.loads(cuerpo).get("features", [])) > 0
    except ValueError:
        return False


def esperar(cliente: Cliente, proceso: subprocess.Popen, segundos: float = 60) -> bool:
    fin = time.monotonic() + segundos
    while time.monotonic() < fin:
        if proceso.poll() is not None:
            return False
        try:
            estado, cuerpo = cliente.get("/api/estado", tiempo=2)
            if estado == 200 and json.loads(cuerpo).get("demo"):
                return True
        except (OSError, ValueError):
            pass
        time.sleep(0.3)
    return False


def corto(texto: str, n: int) -> str:
    return texto if len(texto) <= n else texto[: n - 1] + "…"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--con-red", action="store_true", help="no bloquea la red del servidor")
    p.add_argument("--puerto", type=int, help="puerto fijo (por defecto, uno libre; nunca el 8080)")
    a = p.parse_args()
    if a.puerto == PUERTO_MESA:
        p.error("el 8080 es el de la mesa: usa otro puerto o deja que el ensayo elija uno")

    lista = preguntas()
    if not lista:
        print("No hay preguntas precalculadas en data/lentes/.")
        return 1
    puerto = a.puerto or puerto_libre()
    fd, ruta = tempfile.mkstemp(prefix="ensayo-red-", suffix=".txt")
    os.close(fd)  # en Windows, un archivo abierto no se puede borrar al final
    registro = Path(ruta)
    env = {**os.environ, "ENSAYO_REGISTRO_RED": str(registro), "PYTHONUNBUFFERED": "1"}
    for v in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
        env.pop(v, None)
    argumentos = ["--demo", "--puerto", str(puerto)]
    orden = ([sys.executable, "-m", "chatbot.servidor", *argumentos] if a.con_red
             else [sys.executable, "-c", GUARDIA, *argumentos])
    print(f"Levantando el chatbot --demo en http://127.0.0.1:{puerto} "
          f"({'con red' if a.con_red else 'red bloqueada'})…")
    proceso = subprocess.Popen(orden, cwd=RAIZ, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    cliente = Cliente(f"http://127.0.0.1:{puerto}")
    filas, notas = [], []
    try:
        if not esperar(cliente, proceso):
            proceso.terminate()
            print("El chatbot no arrancó:\n" + (proceso.communicate(timeout=5)[1] or "")[-2000:])
            return 1
        mapas = {slug: geojson_lente(cliente, slug) for slug, _ in ORDEN}
        for slug, archivo, entrada in lista:
            datos, ms = cliente.preguntar(entrada["pregunta"], slug)
            filas.append((slug, archivo, entrada["pregunta"], revisar(datos, entrada, slug, mapas[slug]), ms))
            if capas := capas_sin_dibujar(slug, entrada):
                notas.append(f"{slug} · «{corto(entrada['pregunta'], 50)}»: {', '.join(capas)} están precargadas "
                             "pero el mapa del chat no las dibuja (solo proyectos.geojson).")
    finally:
        proceso.terminate()
        try:
            proceso.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proceso.kill()

    salidas = sorted(set(registro.read_text(encoding="utf-8").split())) if registro.exists() else []
    registro.unlink(missing_ok=True)

    columnas = ("llega", "texto", "fuentes", "mapa")
    ancho = 54
    print(f"\n{'lente':<17}{'pregunta':<{ancho}} " + " ".join(f"{c:^7}" for c in columnas) + f" {'ms':>6}")
    print("─" * (17 + ancho + 8 * len(columnas) + 8))
    for slug, archivo, pregunta, checks, ms in filas:
        etiqueta = slug + (" (mar)" if archivo != "demo.json" else "")
        print(f"{etiqueta:<17}{corto(pregunta, ancho - 1):<{ancho}} "
              + " ".join(f"{(OK if checks[c] else NO):^7}" for c in columnas) + f" {ms:6.0f}")

    pasan = sum(all(c.values()) for *_, c, _ in filas)
    print(f"\n{pasan} de {len(filas)} preguntas pasan las cuatro revisiones.")
    for n in notas:
        print(f"  nota: {n}")
    if a.con_red:
        print("Red sin bloquear: este ensayo no prueba el modo sin red.")
    elif salidas:
        print(f"{NO} El servidor intentó salir a la red: {', '.join(salidas)}")
    else:
        print(f"{OK} Ninguna conexión fuera de la máquina.")

    if pasan == len(filas) and not salidas and not a.con_red:
        print("\nTodo listo para la mesa")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
