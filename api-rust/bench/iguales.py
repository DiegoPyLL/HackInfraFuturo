import json, sys, httpx
PY, RS = "http://127.0.0.1:8798", "http://127.0.0.1:8797"
from bench import PUNTOS, SIM
def norm(x):
    if isinstance(x, float): return round(x, 5)
    if isinstance(x, dict): return {k: norm(v) for k, v in x.items()}
    if isinstance(x, list): return [norm(v) for v in x]
    return x
def dif(a, b, ruta="", out=None):
    out = [] if out is None else out
    if type(a) != type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float))): out.append(f"{ruta}: {str(a)[:60]} != {str(b)[:60]}")
    elif isinstance(a, dict):
        for k in set(a) | set(b):
            if k not in a or k not in b: out.append(f"{ruta}.{k}: falta en {'python' if k not in a else 'rust'}")
            else: dif(a[k], b[k], f"{ruta}.{k}", out)
    elif isinstance(a, list):
        if len(a) != len(b): out.append(f"{ruta}: largo {len(a)} != {len(b)}")
        else:
            for i, (x, y) in enumerate(zip(a, b)): dif(x, y, f"{ruta}[{i}]", out)
    elif a != b and not (isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= 1e-4 * max(1, abs(a))): out.append(f"{ruta}: {str(a)[:60]} != {str(b)[:60]}")
    return out
pedidos = [("GET", "/api/mapa/config", None, None), ("GET", "/api/comunas", {"region": "13"}, None), ("GET", "/api/comunas", {"region": "todas"}, None),
           ("GET", "/api/indice/metodo", {"comuna": "13120"}, None)]
for la, lo in PUNTOS[:8]:
    p = {"lat": la, "lon": lo, "radio": 300}
    pedidos += [("GET", "/api/cuadra", p, None), ("GET", "/api/cuadra/alturas", p, None), ("GET", "/api/cuadra/norma", p, None),
                ("POST", "/api/cuadra/simular", None, {**SIM, "lat": la, "lon": lo})]
ok = mal = 0
with httpx.Client(timeout=180) as c:
    for m, ruta, params, cuerpo in pedidos:
        ra, rb = (c.request(m, b + ruta, params=params, json=cuerpo) for b in (PY, RS))
        d = [f"estado {ra.status_code} != {rb.status_code}"] if ra.status_code != rb.status_code else dif(norm(ra.json()), norm(rb.json()))
        etiqueta = f"{m} {ruta} {params or ''}"[:90]
        if d: mal += 1; print("DISTINTO", etiqueta, ra.status_code, "|", "; ".join(d[:4]), f"(+{len(d)-4})" if len(d) > 4 else "")
        else: ok += 1
print(f"iguales {ok} · distintos {mal}")
