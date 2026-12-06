# Hack Infra Futuro — Arcade bots

> **Breakout, para el equipo:** cómo correr el TAS en tu cuenta (semilla propia, cambia a
> las 21:00) está en [TAS-BREAKOUT.md](TAS-BREAKOUT.md). Mejor marca: 5,233 s.

Bots for the Hack Infra Futuro arcade (Runner and Breakout). Each game ships a
deterministic engine in `kit/extracted/`; a bot drives that engine, builds the
byte **replay** the server expects, verifies it with the kit's own replay
function, and submits it. The server re-runs the replay to score it.

- **Runner** — score grows with survival time, so the bot survives to the tick
  cap (72 000). A reactive controller does a full jump aligned to each ground
  obstacle's centre and ducks under the floating letters. Verified result: the
  maximum score of **37 862** on every seed tried.
- **Breakout** — you must *win* (clear all 15 letters, 2 hits each) within
  18 000 ticks; score is the finish time, so faster is better. The controller
  predicts where the ball crosses the paddle line (with wall reflections),
  intercepts it, and nudges the contact offset to aim the rebound at the
  nearest remaining brick. Verified: wins on every seed tried, ~1 500 ticks avg.

Both games are deterministic from the daily `seed`, and dry runs are unlimited,
so `optimize*` searches a few parameter sets against the real seed and keeps the
best replay — the exact bytes the server will re-run.

## Requirements

- Node.js 24+ (runs the kit's `.ts` files directly via type stripping).

## Credentials (never commit these)

Generate a token on the event dashboard (valid 2 h), then set:

```
ARCADE_URL=https://platform.hackinfrafuturo.cl/api/arcade/submit
ARCADE_BOT_TOKEN=<token from the dashboard>
```

The display name on the leaderboard may only contain plain characters — a dot
(e.g. `Volutus.cl`) is rejected with HTTP 400; use e.g. `Volutus`.

## Use

```bash
# optimise + verify against today's challenge, WITHOUT submitting
node run.mjs dry both

# submit one game for real
node run.mjs submit runner "Volutus"
node run.mjs submit breakout "Volutus"

# test the controllers across many seeds
node runner-bot.mjs test
node breakout-bot.mjs test
```

## Layout

| File | What |
|---|---|
| `runner-bot.mjs` | Runner controller + per-seed optimiser |
| `breakout-bot.mjs` | Breakout controller + per-seed optimiser |
| `client.mjs` | Fetch the daily challenge, POST a submission |
| `run.mjs` | Orchestrator: dry run / submit |
| `kit/extracted/` | The event's game engines (unpacked from the kit) |
| `debug-submit.mjs` | Prints the raw challenge/submit exchange |

## Fast Breakout: beam search over paddle contacts

`engine-fork.mjs` is a cloneable port of the kit's breakout engine (all state in
one object). `node verify-fork.mjs` checks it is identical to the official engine
tick by tick (189 871 ticks across 7 seeds). With cloneable state, `search-beam.mjs`
does an Arkanoid-TAS-style search: each node is the state right after a paddle
contact; children try every return offset (and which ball to save, and whether to
chase `multi`/`wide` capsules); branches that lose a ball are dropped; `slow`
capsules are dodged. Wins are verified with the official replay before saving.

```bash
node search-beam.mjs seed=<seed> ostep=0.01 beam=2000 w=25 time=200 out=replays/best.json
node search-beam.mjs seed=<seed> modes=0,1 picks=0,1 eb=150 ostep=0.02 beam=1500 w=25   # multiball seeds
node analyze-replay.mjs replays/best.json          # timeline: contacts, multiball, slow
node capsule-seq.mjs <seed>                        # which capsules the first block hits give
node submit-file.mjs replays/best.json volutus-cl  # verify + submit
```

Findings: a single ball tops out around 11 hits per 100 ticks, so a ~3 s clear
(the leaders, 184–205 ticks) needs multiball. Whether that is reachable depends on
the seed's capsule sequence (`capsule-seq.mjs`). 2026-12-05 seed `2106907977`
(`life, wide, wide, wide, slow, wide`, no multi): best 510 ticks = 8.500 s (submitted).
