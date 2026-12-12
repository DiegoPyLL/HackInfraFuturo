# Rust delante de Python: velocidad comparada

Medido el 12-dic-2026, con la versión `0a6427e`: la primera en que Rust atiende en producción las rutas ya migradas.
El resto de las rutas, Rust se las pasa a Python.

## Cómo se mide

`api-rust/bench/bench.py` le hace los mismos pedidos a Python solo y a Rust con Python detrás, y anota:

- **p50 y p95:** la latencia de pedidos de a uno. Antes, una vuelta por los 12 puntos para que los archivos y las
  cachés ya estén leídos.
- **req/s:** 200 pedidos con 10 a la vez.

Las dos API corren en contenedores aparte, con los límites de memoria de producción (Python 1500 MB, Rust 512 MB), el
tope por IP muy alto y sin Supabase. Así no se gasta el tope de la API real ni se escribe en su bitácora.
`api-rust/bench/iguales.py` revisa que Rust y Python respondan lo mismo en 36 pedidos (rutas y 8 puntos).

```bash
python api-rust/bench/bench.py http://PYTHON:10000 http://RUST:10000 resultados.json   # SOLO=cuadra para filtrar
python api-rust/bench/iguales.py                                                      # contra la prueba local 8798/8797
```

## En la máquina de producción (AWS t3.small, 2 vCPU, 2 GB)

| Ruta | Python p50 | Rust p50 | Rust es | Python req/s | Rust req/s |
|---|---:|---:|---:|---:|---:|
| `/api/cuadra/simular` | 135,3 ms | 18,1 ms | **×7,5** | 4 | **69** |
| `/api/comunas` (RM) | 18,6 ms | 6,7 ms | **×2,8** | 49 | **177** |
| `/api/indice/metodo` | 15,3 ms | 5,9 ms | **×2,6** | 72 | **199** |
| `/api/cuadra` (12 puntos) | 30,6 ms | 27,2 ms | ×1,1 | 35 | 45 |
| `/api/cuadra` (mismo punto) | 31,1 ms | 37,3 ms | ×0,8 | 31 | 34 |
| `/api/cuadra/alturas` | 2,2 ms | 1,7 ms | ×1,3 | 395 | 405 |
| `/api/cuadra/norma` | 2,4 ms | 1,9 ms | ×1,3 | 416 | 55 ⚠ |
| `/api/mapa/config` | 1,7 ms | 1,6 ms | ×1,1 | 474 | 438 |
| `/api/salud` (Rust la pasa a Python) | 5,8 ms | 6,3 ms | ×0,9 | 202 | 194 |

Memoria al terminar: Python 239 MB, Rust 258 MB.

## En el PC de desarrollo (más CPU)

| Ruta | Python p50 | Rust p50 | Rust es | Python req/s | Rust req/s |
|---|---:|---:|---:|---:|---:|
| `/api/cuadra/simular` | 57,5 ms | 7,6 ms | **×7,6** | 9 | **168** |
| `/api/comunas` (RM) | 14,1 ms | 4,5 ms | **×3,1** | 120 | 155 |
| `/api/indice/metodo` | 8,8 ms | 3,9 ms | ×2,3 | 166 | 160 |
| `/api/cuadra` (12 puntos) | 14,6 ms | 13,7 ms | ×1,1 | 76 | **136** |
| `/api/cuadra` (mismo punto) | 15,8 ms | 18,3 ms | ×0,9 | 68 | **136** |
| `/api/cuadra/alturas` | 2,4 ms | 1,7 ms | ×1,4 | 164 | 183 |
| `/api/mapa/config` | 4,8 ms | 2,2 ms | ×2,2 | 142 | 167 |

## Lo que se arregló para llegar aquí

En la primera medición, Rust era **4 veces más lento** en «Tu cuadra» (67 ms contra 17 ms):

1. Leía y procesaba en cada consulta unos 40 JSON de `data/lentes/` (varios MB de las 8 comunas cercanas). Python los
   guarda en memoria con `lru_cache`. Ahora Rust tiene una caché parecida, con tope en MB (`LENTES_CACHE_MB`, 40).
2. Copiaba cada establecimiento de salud, comisaría y plaza, y después las propiedades de cada uno por cada tipo
   buscado. Ahora los recorre por referencia y copia solo el más cercano.
3. Con la caché, 256 MB lo dejaban al borde de la memoria (254 de 256 MB) y bajaba a 24 req/s. Ahora tiene 512 MB.

## Pendiente

- **«Tu cuadra» en el mismo punto:** un pedido suelto sigue un poco más lento en Rust (37 contra 31 ms en AWS). Con
  carga ya rinde igual o mejor.
- ⚠ **`/api/cuadra/norma` con 10 pedidos a la vez:** en AWS Rust da 55 req/s contra 416 de Python, aunque de a uno
  es más rápido. Hay que revisarlo. La sospecha es el decreto en Ley Chile: cuando la BCN no responde, Rust no guarda
  el resultado y lo vuelve a buscar en cada pedido. En el PC, Ley Chile respondía 401 a ratos durante la medición.
- Las respuestas fueron iguales en los 36 pedidos de `iguales.py`. Cuando no lo son, es `decreto.buscado` o el enlace
  al decreto, por la misma intermitencia de Ley Chile.
