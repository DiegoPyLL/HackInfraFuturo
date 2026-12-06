# Breakout: estado y cómo seguir (traspaso)

Actualizado: 6-dic-2026, ~00:15. Rama `feat/arcade-bots`, worktree `../HackInfraFuturo-arcade`.

## Actualización 6-dic ~06:05: TAS

- **Nueva marca: 5.233 ms (314 ticks)**, enviada como `volutus-cl` (antes 5.983 → 5.666 → 5.233).
- Herramienta: los `tas-*.mjs` (búsqueda por haz con vuelos pasivos, paleta exacta, modo objetivo,
  búsqueda local `from=` y loop sin IA). Cómo usarla: [TAS-BREAKOUT.md](TAS-BREAKOUT.md).
- **Cada cuenta tiene su propia semilla** y cambia a las 21:00 (lo dice la página del leaderboard).
  Esta semilla (3462220754) da cápsulas life, life, así que se juega con una sola pelota.
  Revisando todo saque + 1 toque (ángulos cada 0,02°), al tick 184 (3,066 s, el 1.º) caben a lo más
  23/30 golpes: empatar al top no se ve posible con esta semilla; la chance es la semilla de las 21:00.
- La historia de abajo es del traspaso anterior (00:15).

## Dónde estamos

- **Ranking:** Volutus tiene **5.983 ms** (359 ticks) en Breakout. El top 10 va de 3.066 a 4.500 ms; para entrar hay que bajar de 4.500 ms (270 ticks).
- **Runner:** máximo posible (37.862), empatado en el primer lugar.
- Semilla de hoy (cuenta del equipo, 5-dic): `3462220754`. **Cambia cada día:** pedirla con `node run.mjs dry breakout`.
- La tabla se lee sin token: `curl -s https://platform.hackinfrafuturo.cl/api/arcade/leaderboard`.

## Búsquedas (de peor a mejor)

| Script | Idea | Mejor resultado en la semilla de hoy |
|---|---|---|
| `breakout-bot.mjs` | Controlador reactivo | 1.366 ticks |
| `search-beam.mjs` | Haz sobre toques de paleta. **Error de diseño:** puntúa justo después del toque, cuando todos los ángulos se ven iguales | 497 ticks |
| `search-beam2.mjs` | Puntúa cada ángulo después de ver adónde va la bola (hasta que está por volver a la paleta) | 413 ticks (`ss=1 ostep=0.002 beam=2000 w=25 lead=20`) |
| `search-beam3.mjs` | v2 + **paleta exacta en un tick** (apuntar más allá del objetivo, factor 22/60) + **toque retrasado** 0–4 ticks dentro de la franja de la paleta | **359 ticks** (`ss=1 ostep=0.002 beam=400 w=25`; varias configuraciones llegan a 359) |

Comandos:

```bash
node --max-old-space-size=1500 search-beam3.mjs seed=<semilla> ss=1 ostep=0.002 beam=400 w=25 time=480 out=replays/best.json
node analyze-replay.mjs replays/best.json          # toques y golpes por tick
node submit-file.mjs replays/best.json Volutus     # verifica con el replay oficial y envía (gasta 1 de 20 envíos diarios)
```

`submit-file.mjs` y `run.mjs` necesitan `ARCADE_URL` y `ARCADE_BOT_TOKEN` en el entorno. El token se genera en el dashboard del evento, dura 2 horas y **no va al repo** (`arcade_vars.txt` está en `.gitignore`). En bash: `set -a; . ./arcade_vars.txt; set +a`.

## Lo que aprendimos de la física (breakout-engine.ts)

- Bola: radio ≈ 19,1 px (38 px de diámetro). Velocidad base 702 px/s (11,7 px/tick), sube 3 % por letra rota hasta 1,6×.
- Filas: HACK y 108–196, INFRA y 246–334, FUTURO y 385–473; x entre 473 y 972. **Canales entre filas de 50,8 px** (la bola cabe con 12,6 px de holgura). Por los costados están abiertos.
- Ángulo de salida = desplazamiento en la paleta × 62°. La paleta llega al 36,7 % del objetivo por tick, antes de que se mueva la bola.
- La bola se puede atrapar durante ~5 ticks mientras cruza la franja de la paleta (y de 812,9 a 865,1), y al tocarla vuelve a y = 812,9.
- Cápsulas: solo hay 2 bloques y reaparecen en 4–8 s, así que en una partida de ~3 s salen como mucho 2 cápsulas. En esta semilla son «vida, vida».
- Tiempo = floor(ticks × 1000 / 60).

## Qué probaría después

1. El cuello de botella es el **segundo tramo** (≈170 ticks para ~21 golpes) y el **saque** (el primer viaje da 2 golpes en ~78 ticks). Los punteros terminan en ~184 ticks en total.
2. Puntuar por golpes por tick en vez de `ticks + w·restantes`, para premiar las entradas rasantes a un canal (zigzag de ~24 px por rebote).
3. Repartir el haz por posición de saque no ayudó (`replays/v3p`, mejor 359).
4. Perder la bola a propósito para relanzar cambia el ángulo y la secuencia de cápsulas, pero cuesta ~40 ticks.

Otros scripts de exploración: `serve-scan.mjs` (golpes antes del primer toque para cada saque) y `oracle-channel.mjs` (meter la bola a mano en un canal; con la paleta pasiva no gana en 400 ticks).
