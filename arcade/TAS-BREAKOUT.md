# TAS de Breakout: cómo correrlo en tu cuenta

Búsqueda automática (offline) del Breakout más rápido para **tu** recorrido del día.
Calcula un replay que ya viene verificado con el motor oficial del kit. Enviarlo es un
paso aparte y cuenta como intento real.

Mejor resultado del equipo hasta ahora: **5,233 s** (314 ticks), como `volutus-cl`.

## Lo que hay que saber antes

- **Cada cuenta tiene su propio recorrido (semilla)** y cambia todos los días a las
  **21:00 hora de Chile**. La tabla guarda tu mejor resultado, así que probar con tu
  cuenta no tiene riesgo para la marca del equipo.
- **Las cápsulas salen en un orden fijo por semilla.** Si la tuya trae *multi* en la
  1.ª o 2.ª cápsula, se puede apuntar a ~3 s (el top 10 está en 3,1–4,5 s). Sin *multi*
  temprano, lo esperable es ~5 s.
- **Un replay solo sirve para la semilla con que se calculó.** Lo que calcules hoy hay
  que enviarlo antes de las 21:00.
- El juego corre a 60 ticks por segundo: tiempo = ticks / 60 (314 ticks = 5,233 s).

## Requisitos

- Node.js 24 o superior (`node --version`).
- Este repo clonado; todos los comandos van dentro de `arcade/`.
- Un token de bot de tu dashboard (<https://platform.hackinfrafuturo.cl/dashboard#arcade>).
  Dura 2 horas y generar uno nuevo revoca el anterior. **No lo compartas ni lo subas
  al repo:** se usa solo como variable de entorno.

## Paso a paso (PowerShell)

```powershell
cd arcade
$env:ARCADE_URL = "https://platform.hackinfrafuturo.cl/api/arcade/submit"
$env:ARCADE_BOT_TOKEN = "<tu token>"

# 1. Tu semilla de hoy (solo consulta, no envía nada)
node tas-fetch.mjs

# 2. ¿Trae multi temprano? (lista las cápsulas en orden)
node capsule-seq.mjs <semilla>

# 3. Búsqueda general: usa todos los núcleos. Unos 7 min en un i9 de 32 hilos;
#    en un PC de 8 núcleos sube time a 1800.
node tas-breakout.mjs seed=<semilla> beam=600 window=2 tstep=0.25 per=250 brk=2 slack=16 time=900

# 4. Búsqueda local alrededor de esa línea, solo acepta algo más rápido.
#    <meta> = ticks del paso 3 menos 1 (salen en la última línea: DONE { ticks: ... }).
node tas-breakout.mjs seed=<semilla> from=replays/tas-<semilla>.json target=<meta> tstep=0.02 beam=100 per=1500 brk=2 slack=16 window=1 time=1200 out=replays/tas-<semilla>-local.json

# 5. Enviar (intento real, una sola vez). Vuelve a pedir el desafío, comprueba que la
#    semilla coincida y verifica el replay antes del POST.
node submit-file.mjs replays/tas-<semilla>-local.json <tu-nombre>
```

En bash, los dos primeros pasos son `export ARCADE_URL=...` y `export ARCADE_BOT_TOKEN=...`.

Para ver cómo juega un replay (saque, toques de paleta, golpes por tick):
`node tas-analyze.mjs replays/tas-<semilla>.json`

## Dejarlo corriendo solo: el loop

Después del paso 1, `tas-loop.mjs` hace los pasos 3, 4 y 5 solo, una y otra vez. Node puro,
sin IA; se detiene con Ctrl+C.

- **Alterna dos tipos de búsqueda:** una **local** alrededor de la mejor línea encontrada
  (lo mismo que el paso 4, que fue lo que nos bajó de 5,666 a 5,233 s) y una **desde cero**
  con otra configuración. Cada una solo acepta algo más rápido que lo mejor ya encontrado.
- La primera vez no hay línea previa, así que parte con una desde cero.

```powershell
node tas-loop.mjs submit=volutus-cl beam=400 runtime=1800   # PC normal: busca y envía cada mejora
node tas-loop.mjs submit=volutus-cl                          # PC potente (16+ hilos)
node tas-loop.mjs                                            # solo busca y guarda, sin enviar
```

`beam` y `runtime` ajustan las búsquedas desde cero (más chico = más rápido); las locales
se ajustan con `lbeam`, `ltstep` y `lper`, y `local=0` las apaga.

- `replays/tas-results.csv`: una fila por búsqueda (configuración, resultado, si mejoró,
  si se envió y si fue local o desde cero).
- `replays/tas-best-<semilla>.json`: el mejor replay; `submit-file.mjs` lo acepta.
- Si el token vence (HTTP 401) o cambia la semilla (nuevo día), deja de enviar y sigue
  buscando.

## Si tu PC es lento

Manda **solo tu semilla** (el número del paso 1, nunca el token) a quien tenga un PC
potente. Esa persona corre los pasos 3 y 4 con tu semilla y te devuelve el archivo
`replays/tas-<semilla>-local.json`. Tú lo copias a tu `arcade/replays/` y haces el paso 5
con tu token, antes de las 21:00.

## Problemas comunes

- `Set ARCADE_BOT_TOKEN`: faltan las variables de entorno en esa terminal.
- `HTTP 401`: el token venció o lo reemplazaste por uno nuevo; genera otro.
- `seed changed`: el replay es de otra semilla (pasaron las 21:00); recalcula.
- `heap out of memory`: baja `beam` (por ejemplo `beam=300`) o agrega
  `--max-old-space-size=4096` después de `node`.

## Cómo funciona (resumen)

- `tas-engine.mjs`: copia del motor oficial con un modo "pasivo" (sin paleta) que
  registra cuándo cada pelota llega a la línea de la paleta. Con ese modo apagado es
  idéntico al oficial.
- `tas-core.mjs`: cada vuelo se simula una vez; cada ángulo de rebote cuesta 1 tick de
  simulación. Ubica la paleta con 0,01 px de precisión (ángulo prácticamente continuo),
  atrapa *multi* y nunca toca *slow*.
- `tas-breakout.mjs` + `tas-worker.mjs`: búsqueda por haz sobre toques de paleta,
  comparando a igual tick cuántos golpes lleva cada línea (más un bonus por letra rota),
  repartida en hilos. `from=` hace la búsqueda local y `target=` el modo objetivo.
- Toda victoria se vuelve a comprobar con `replayRankedBreakout` del kit antes de guardarse.

Idea pendiente (de `NOTAS-BREAKOUT.md`): retrasar el toque 0–4 ticks dentro de la franja
de la paleta cambia el punto de contacto; el TAS todavía no la usa.
