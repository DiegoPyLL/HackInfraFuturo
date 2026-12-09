# La API en Rust

La API de Barrioscopio se está pasando de Python a Rust **ruta por ruta, sin cortar el sitio**.

Rust va delante. Responde las rutas que ya se migraron y le pasa todo lo demás a la API de Python, tal cual y en vivo (el NDJSON de `/api/investigar` y el MCP no esperan a terminar). Cuando la última ruta pase a Rust, Python se apaga.

```
Cloudflare (Worker) ─► túnel ─► Rust (barrioscopio-api) ─┬─► rutas migradas: responde Rust
                                                         └─► todo lo demás: Python (barrioscopio-python)
```

## Qué responde Rust hoy

| Ruta | Antes en | Qué hace |
|---|---|---|
| `GET /api/salud-datos` | `hif/zona/salud_datos.py` | La última medición guardada (`data/salud/estado.json`), releída si cambió |
| `GET /api/salud-datos/limites` | `hif/zona/salud_datos.py` | Los polígonos de las comunas, solo con su código |
| `GET /api/salud-datos/historial` | `hif/zona/salud_datos.py` | Una línea por medición |
| `GET /api/comunas` | `hif/zona/comunas.py`, `precios.py` | Las comunas comparadas sobre sus límites, para pintarlas en el globo |
| `GET /api/indice/metodo` | `hif/zona/metodo.py` | Cómo se calcula el índice, su validación con el ICVU y el ejemplo (página /indice) |
| `GET /api/mapa/config` | `hif/zona/api.py` | Qué mapa usa el globo y sus llaves de navegador |
| `GET /api/cielo/{lugar}/{archivo}` | `hif/lentes/cielo.py` | Las miniaturas de la capa Cielo |

Todas responden byte a byte lo mismo que Python (se comparó con cada región, comunas con tilde, alias y nombres que no existen), y entre 1,5 y 5 veces más rápido. Rust usa menos de 100 MB de memoria con todo cargado; Python, unos 350 MB.

Para dar exactamente los mismos números, `src/py.rs` hace lo que hace Python: redondeo con empate a par, la suma compensada de Python 3.12 y la clave de cada comuna sin tildes.

`GET /rust/salud` dice si Rust está vivo, aunque Python no responda.

## La bitácora

Cada solicitud que responde Rust queda en la bitácora de Python (`hif/consultas.py`), igual que las propias: con su `X-Solicitud-Id`, el mismo seudónimo del visitante y la misma limpieza de datos personales. Rust se la avisa a Python por `POST /interno/solicitud`, con la llave compartida `INTERNO_LLAVE`. Sin la llave esa ruta no existe, y Rust nunca la reenvía desde afuera.

## Probar en local

Desde la raíz del repo, con Docker abierto:

```bash
bash scripts/publicar.sh prueba        # Rust delante en http://127.0.0.1:8797, Python solo en http://127.0.0.1:8798
bash scripts/publicar.sh globo-local   # el globo contra Rust: http://127.0.0.1:8788
```

No hace falta instalar Rust: se compila dentro de Docker (`api-rust/Dockerfile`). Para compilar a mano, con [rustup](https://rustup.rs): `cargo run` desde `api-rust/`, con `PYTHON_ORIGEN=http://127.0.0.1:8765` y `DATOS_DIR=../data`.

## Variables

| Variable | Por defecto | Para qué |
|---|---|---|
| `PORT` | `10000` | Dónde escucha |
| `PYTHON_ORIGEN` | `http://127.0.0.1:8765` (en la imagen, `http://barrioscopio-python:10000`) | Dónde está Python |
| `DATOS_DIR` | `data` (en la imagen, `/app/data`) | La carpeta `data/` |
| `INTERNO_LLAVE` | — | La llave compartida con Python para la bitácora. Sin ella, lo que responde Rust no se anota |
| `GIT_SHA` | — | El commit, para la bitácora (`rust-<commit>`) |

## Pasar una ruta más

1. Escribir la ruta en `src/` y agregarla en `src/main.rs`, dentro de `migradas`.
2. Si lee archivos de `data/`, copiarlos en `api-rust/Dockerfile`.
3. Comparar con Python en local: la misma pregunta a 8797 y a 8798 tiene que dar el mismo JSON.
4. Lo que dependa de algo que todavía vive en Python espera a que eso también pase a Rust:
   - `/api/salud`: los cupos del día de la IA y la voz.
   - `/api/proyecto/expediente`: el almacén en SQLite, que Python escribe mientras tanto.
   - `/api/metricas`: el catálogo de «Toma acción» y los reportes de vecinos; pasarla antes duplicaría el catálogo.
