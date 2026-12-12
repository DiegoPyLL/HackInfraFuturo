"""Benchmark Python solo vs Rust delante. Uso: python bench.py URL_PY URL_RS [salida.json]"""
import asyncio, json, statistics, sys, time
import httpx

PY, RS = (sys.argv[1:3] + ["", ""])[:2]
SALIDA = sys.argv[3] if len(sys.argv) > 3 else "resultados.json"
PUNTOS = [(-33.4560, -70.5975), (-33.4370, -70.6500), (-33.4250, -70.6110), (-33.4930, -70.6170), (-33.3990, -70.5720),
          (-33.5110, -70.7570), (-33.4560, -70.6930), (-33.3640, -70.6790), (-33.5720, -70.5830), (-33.4180, -70.5440),
          (-33.0470, -71.6130), (-36.8270, -73.0500)]
SIM = {"pisos": 20, "viviendas": 200, "frente_m": 30, "fondo_m": 30, "radio": 300}

def rutas():
    p = lambda i: {"lat": PUNTOS[i % len(PUNTOS)][0], "lon": PUNTOS[i % len(PUNTOS)][1], "radio": 300}
    return [
        ("/api/mapa/config", lambda i: ("GET", "/api/mapa/config", None, None)),
        ("/api/comunas (RM)", lambda i: ("GET", "/api/comunas", {"region": "13"}, None)),
        ("/api/indice/metodo", lambda i: ("GET", "/api/indice/metodo", {"comuna": "13120"}, None)),
        ("/api/cuadra (mismo punto)", lambda i: ("GET", "/api/cuadra", p(0), None)),
        ("/api/cuadra (12 puntos)", lambda i: ("GET", "/api/cuadra", p(i), None)),
        ("/api/cuadra/alturas", lambda i: ("GET", "/api/cuadra/alturas", p(i), None)),
        ("/api/cuadra/norma", lambda i: ("GET", "/api/cuadra/norma", p(i), None)),
        ("/api/cuadra/simular", lambda i: ("POST", "/api/cuadra/simular", None, {**SIM, "lat": p(i)["lat"], "lon": p(i)["lon"]})),
        ("/api/salud (Rust la pasa a Python)", lambda i: ("GET", "/api/salud", None, None)),
    ]

async def una(c, base, pedido):
    m, ruta, params, cuerpo = pedido
    t = time.perf_counter()
    r = await c.request(m, base + ruta, params=params, json=cuerpo)
    await r.aread()
    return (time.perf_counter() - t) * 1000, r.status_code, len(r.content)

async def medir(base, hacer, n_seq=60, n_par=200, conc=10):
    async with httpx.AsyncClient(timeout=120) as c:
        for i in range(len(PUNTOS)):  # calentar: la primera vez de cada punto lee archivos o va a buscar datos
            await una(c, base, hacer(i))
        seq, estados = [], {}
        for i in range(n_seq):
            ms, st, _ = await una(c, base, hacer(i)); seq.append(ms); estados[st] = estados.get(st, 0) + 1
        sem = asyncio.Semaphore(conc)
        async def tarea(i):
            async with sem:
                return await una(c, base, hacer(i))
        t = time.perf_counter()
        res = await asyncio.gather(*(tarea(i) for i in range(n_par)))
        total = time.perf_counter() - t
        for _, st, _ in res: estados[st] = estados.get(st, 0) + 1
        par = [ms for ms, _, _ in res]
    q = statistics.quantiles
    return {"p50": statistics.median(seq), "p95": q(seq, n=20)[18], "conc_p50": statistics.median(par),
            "conc_p95": q(par, n=20)[18], "rps": n_par / total, "estados": estados}

async def main():
    out = []
    import os
    solo = os.environ.get("SOLO", "")
    for nombre, hacer in rutas():
        if solo and solo not in nombre: continue
        fila = {"ruta": nombre}
        for lado, base in (("python", PY), ("rust", RS)):
            fila[lado] = await medir(base, hacer)
        a, b = fila["python"], fila["rust"]
        print(f"{nombre:38} py p50 {a['p50']:7.1f} ms  rs p50 {b['p50']:7.1f} ms  ×{a['p50']/b['p50']:5.1f} | "
              f"req/s py {a['rps']:6.0f} rs {b['rps']:6.0f} | {a['estados']} {b['estados']}", flush=True)
        out.append(fila)
    json.dump(out, open(SALIDA, "w"), indent=1)

if __name__ == "__main__":
    asyncio.run(main())
