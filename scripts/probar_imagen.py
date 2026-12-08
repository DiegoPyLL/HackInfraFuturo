"""Construye la imagen de Docker de la API y la prueba como la correría Render (docs/DESPLIEGUE.md).

El contenedor parte con los límites del plan Starter (512 MB y medio CPU), en el puerto que pone Render (PORT=10000),
sin llaves y en modo público. La prueba revisa que:

- responda /api/salud en modo público, sin IA ni Firecrawl, con las comunas precargadas;
- respondan Swagger, /v1 y el servidor MCP;
- lo que no corre en el sitio público (almacén, mensajes, agente) avise en vez de fallar;
- una pregunta completa llegue hasta el final, y ocho a la vez no maten el contenedor por memoria.

Solo usa la biblioteca estándar y la CLI de Docker. Lo corre .github/workflows/imagen.yml; en un equipo con Docker:

    python scripts/probar_imagen.py               # construye y prueba
    python scripts/probar_imagen.py --sin-construir   # prueba la imagen ya construida
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
NOMBRE = "prueba-imagen-lo-que-viene"
MEMORIA, CPU = "512m", "0.5"  # plan Starter de Render
PUERTO_RENDER = "10000"

fallas: list[str] = []


def docker(*args: str, capturar: bool = True) -> str:
    r = subprocess.run(["docker", *args], cwd=RAIZ, text=True, capture_output=capturar, check=False)
    if r.returncode != 0:
        raise RuntimeError(f"docker {' '.join(args)} falló:\n{r.stderr if capturar else ''}")
    return r.stdout.strip() if capturar else ""


def revisar(condicion: bool, que: str, detalle: str = "") -> None:
    print(("  ok    " if condicion else "  FALLA ") + que + (f" · {detalle}" if detalle else ""), flush=True)
    if not condicion:
        fallas.append(que)


def pedir(base: str, ruta: str, cuerpo: dict | None = None, ip: str = "", cabeceras: dict | None = None,
          espera: float = 60) -> tuple[int, bytes, dict]:
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    h = {"content-type": "application/json"} if datos else {}
    if ip:
        h["x-forwarded-for"] = ip  # cada consulta con su IP, para no chocar con el tope por IP del modo público
    h.update(cabeceras or {})
    req = urllib.request.Request(base + ruta, data=datos, headers=h, method="POST" if datos else "GET")
    try:
        with urllib.request.urlopen(req, timeout=espera) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


def memoria_mb(campo: str) -> float | None:
    """memory.current o memory.peak del contenedor (cgroup v2), en MB."""
    try:
        return int(docker("exec", NOMBRE, "cat", f"/sys/fs/cgroup/{campo}")) / 2**20
    except (RuntimeError, ValueError):
        return None


def mostrar_memoria(momento: str) -> None:
    actual, pico = memoria_mb("memory.current"), memoria_mb("memory.peak")
    print(f"  memoria {momento}: " + (f"{actual:.0f} MB" if actual else "?")
          + (f" (pico {pico:.0f} MB de 512)" if pico else ""), flush=True)


def vivo() -> tuple[bool, str]:
    estado = json.loads(docker("inspect", "-f", "{{json .State}}", NOMBRE))
    return estado["Running"] and not estado["OOMKilled"], f"Running={estado['Running']} OOMKilled={estado['OOMKilled']}"


def preguntar(base: str, lugar: str, ip: str) -> tuple[int, float, list[dict]]:
    t = time.time()
    codigo, cuerpo, _ = pedir(base, "/api/investigar", {"pregunta": "¿Qué se va a construir cerca?", "lugar": lugar},
                              ip=ip, espera=900)
    eventos = [json.loads(ln) for ln in cuerpo.decode().splitlines() if ln.strip().startswith("{")]
    return codigo, time.time() - t, eventos


def mcp(base: str) -> None:
    h = {"accept": "application/json, text/event-stream"}

    def leer(cuerpo: bytes) -> dict:
        texto = cuerpo.decode()
        dato = next((ln[5:].strip() for ln in texto.splitlines() if ln.startswith("data:")), texto)
        return json.loads(dato)

    codigo, cuerpo, cab = pedir(base, "/mcp", {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "probar_imagen", "version": "1"}}},
        cabeceras=h)
    revisar(codigo == 200, "MCP: initialize", f"HTTP {codigo}")
    sesion = next((v for k, v in cab.items() if k.lower() == "mcp-session-id"), "")
    if sesion:
        h["mcp-session-id"] = sesion
    pedir(base, "/mcp", {"jsonrpc": "2.0", "method": "notifications/initialized"}, cabeceras=h)
    codigo, cuerpo, _ = pedir(base, "/mcp", {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, cabeceras=h)
    herramientas = leer(cuerpo).get("result", {}).get("tools", []) if codigo == 200 else []
    revisar(len(herramientas) >= 20, "MCP: lista sus herramientas", f"{len(herramientas)} herramientas")
    codigo, cuerpo, _ = pedir(base, "/mcp", {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {
        "name": "encargo", "arguments": {"encargo": "¿Qué viene?", "comuna": "Calbuco"}}}, cabeceras=h)
    revisar(b"not_in_public_site" in cuerpo, "MCP: el agente investigador no corre en el sitio público")


def probar(base: str) -> None:
    print("\n1. La API responde en modo público", flush=True)
    codigo, cuerpo, _ = pedir(base, "/api/salud")
    salud = json.loads(cuerpo) if codigo == 200 else {}
    precargas = len(salud.get("precargas") or {})
    revisar(codigo == 200 and salud.get("ok") is True, "/api/salud responde", f"HTTP {codigo}")
    revisar(salud.get("publico") is True, "modo público encendido")
    revisar(salud.get("ia") is False and salud.get("firecrawl") is False and salud.get("voz") is False,
            "sin servicios pagados (IA, Firecrawl, voz)")
    revisar(precargas >= 300, "comunas precargadas", f"{precargas}")
    mostrar_memoria("al partir")

    print("\n2. Rutas de solo lectura", flush=True)
    for ruta in ("/api/docs", "/api/openapi.json", "/api/comunas", "/api/metricas", "/api/indice/metodo",
                 "/api/salud-datos", "/api/mapa/config", "/v1/comunas", "/v1/comunas/calbuco/proyectos",
                 "/v1/comunas/nunoa/salud"):
        codigo, cuerpo, _ = pedir(base, ruta)
        revisar(codigo == 200, ruta, f"HTTP {codigo}, {len(cuerpo) // 1024} KB")

    print("\n3. Lo que no corre en el sitio público avisa en vez de fallar", flush=True)
    codigo, _, _ = pedir(base, "/v1/almacen/buscar?q=agua")
    revisar(codigo == 403, "almacén cerrado (/v1/almacen/buscar)", f"HTTP {codigo}")
    codigo, cuerpo, _ = pedir(base, "/api/proyecto/expediente?id=2160000000")
    revisar(codigo == 200 and json.loads(cuerpo).get("disponible") is False, "expediente del SEIA cerrado")
    codigo, _, _ = pedir(base, "/api/mensaje", {"texto": "prueba", "lugar": "Calbuco"}, ip="10.0.0.1")
    revisar(codigo == 403, "no guarda mensajes de vecinos", f"HTTP {codigo}")
    codigo, _, _ = pedir(base, "/v1/comunas/calbuco/encargo", {"encargo": "¿Qué viene?"}, ip="10.0.0.2")
    revisar(codigo == 403, "/v1: el agente investigador no corre", f"HTTP {codigo}")
    mcp(base)

    print("\n4. Una pregunta completa", flush=True)
    codigo, segundos, eventos = preguntar(base, "Calbuco", "10.0.1.1")
    tipos = [e.get("evento") for e in eventos]
    revisar(codigo == 200 and "ficha" in tipos and tipos[-1:] == ["fin"], "Calbuco llega hasta el final",
            f"{segundos:.0f} s, {len(eventos)} eventos")
    mostrar_memoria("tras una pregunta")

    print("\n5. Ocho preguntas a la vez, con 512 MB", flush=True)
    lugares = ["Ñuñoa", "Providencia", "Maipú", "Puente Alto", "Concepción", "Temuco", "La Serena", "Punta Arenas"]
    with ThreadPoolExecutor(len(lugares)) as ex:
        resultados = list(ex.map(lambda p: preguntar(base, p[1], f"10.0.2.{p[0]}"), enumerate(lugares)))
    for lugar, (codigo, segundos, eventos) in zip(lugares, resultados):
        fin = [e.get("evento") for e in eventos][-1:] == ["fin"]
        ultimo = json.dumps(eventos[-1], ensure_ascii=False)[:300] if eventos else "sin eventos"
        revisar(codigo == 200 and fin, f"{lugar} llega hasta el final",
                f"{segundos:.0f} s" + ("" if fin else f", HTTP {codigo}, {len(eventos)} eventos, último: {ultimo}"))
    mostrar_memoria("tras las ocho")
    sigue, detalle = vivo()
    revisar(sigue, "el contenedor sigue vivo y no se quedó sin memoria", detalle)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--imagen", default="lo-que-viene-api")
    p.add_argument("--puerto", default="8765", help="puerto del equipo donde se publica el contenedor")
    p.add_argument("--sin-construir", action="store_true", help="usa la imagen ya construida")
    a = p.parse_args()

    if not a.sin_construir:
        print(f"Construyendo {a.imagen}…", flush=True)
        t = time.time()
        docker("build", "-t", a.imagen, ".", capturar=False)
        print(f"Construida en {time.time() - t:.0f} s", flush=True)
    tamano = int(docker("image", "inspect", "-f", "{{.Size}}", a.imagen)) / 2**20
    print(f"Tamaño de la imagen: {tamano:.0f} MB", flush=True)

    subprocess.run(["docker", "rm", "-f", NOMBRE], capture_output=True, check=False)
    docker("run", "-d", "--name", NOMBRE, f"--memory={MEMORIA}", f"--memory-swap={MEMORIA}", f"--cpus={CPU}",
           "-e", f"PORT={PUERTO_RENDER}", "-p", f"127.0.0.1:{a.puerto}:{PUERTO_RENDER}", a.imagen)
    base = f"http://127.0.0.1:{a.puerto}"
    try:
        t = time.time()
        while time.time() - t < 180:
            try:
                if pedir(base, "/api/salud", espera=5)[0] == 200:
                    break
            except OSError:
                pass
            if not vivo()[0]:
                break
            time.sleep(2)
        print(f"La API respondió en {time.time() - t:.0f} s", flush=True)
        probar(base)
    except Exception as exc:  # noqa: BLE001
        revisar(False, "la prueba terminó sin errores", repr(exc))
    finally:
        print("\nÚltimas líneas del contenedor:\n" + subprocess.run(
            ["docker", "logs", "--tail", "25", NOMBRE], capture_output=True, text=True).stderr[-4000:], flush=True)
        subprocess.run(["docker", "rm", "-f", NOMBRE], capture_output=True, check=False)

    if fallas:
        print(f"\n{len(fallas)} fallas: " + "; ".join(fallas))
        return 1
    print("\nLa imagen funciona.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
