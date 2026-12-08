# Hack Infra Futuro — Arcade bots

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

## Breakout TAS (`tas-*.mjs`)

An offline tool-assisted search for the fastest Breakout win. It never submits;
it only writes a verified replay to `replays/tas-<seed>.json`.

```bash
node tas-fetch.mjs                       # GET today's challenge: prints the seed (needs the token)
node tas-breakout.mjs seed=<seed> beam=600 window=2 tstep=0.25 per=250 brk=2 slack=16 time=600
node tas-analyze.mjs replays/tas-<seed>.json   # timeline: serve, contacts, hits, capsules
node submit-file.mjs replays/tas-<seed>.json <displayName>   # REAL submission, only on purpose
```

How it works:

- **Passive flights.** Between two paddle contacts the balls ignore the paddle
  (only capsule catches depend on it), so each node simulates its flight once
  with the paddle switched off (`tas-engine.mjs`, passive mode) and records when
  each ball reaches the paddle line. Every return angle is then a one-tick
  simulation from the snapshot just before that tick.
- **Exact paddle landing.** The paddle eases toward an integer target
  (`p += (d - p) * 22/60`); choosing the last two targets lands it within
  ~0.01 px of any position, so the return angle is effectively continuous.
- **Beam over time.** A node's key is the tick of its next contact and its rank
  the brick hits by then (+2 per extra ball). Each tick bucket keeps the best
  `beam` nodes. Skipping a ball (multi-ball) and steering under `multi`
  capsules are branches too; `slow` capsules are never touched.
- **Capsule kinds are fixed by the seed.** The RNG is consumed in a fixed order
  (launch, block placement, block hits), so the k-th block hit always yields the
  same kind: `node capsule-seq.mjs <seed>` shows the sequence. An early `multi`
  matters a lot.
- Every win is re-checked with the kit's `replayRankedBreakout` before saving.

Options: `brk` (rank bonus per fully broken letter; 2 worked best on a
single-ball seed: 400 → 356 ticks), `beam` (nodes per tick), `tstep` (angle grid, degrees), `window`
(buckets dispatched together), `workers` (default: CPUs − 1), `bb` (rank bonus
per extra ball), `multi=0` (no capsule steering), `time` (seconds).

### Unattended loop (`tas-loop.mjs`)

Plain Node, no AI: it runs `tas-breakout.mjs` again and again, rotating settings, and
every search only looks for a win faster than the current best (`target=` mode,
which also stops flights at the target tick). Stop it with Ctrl+C.

```powershell
$env:ARCADE_URL = "https://platform.hackinfrafuturo.cl/api/arcade/submit"
$env:ARCADE_BOT_TOKEN = "<token from the dashboard>"
node tas-fetch.mjs                              # today's seed -> replays/challenge-breakout.json
node tas-loop.mjs                               # search only
node tas-loop.mjs submit=<displayName>          # also submit each improvement once (REAL attempts)
node tas-loop.mjs parallel=2 runtime=900        # two searches at a time, 15 min each
```

- It alternates a **local search** around the best line (`from=` the best replay, 0.02-degree
  grid; tune with `lbeam`/`ltstep`/`lper`, or `local=0` to turn it off) with a fresh search.
  The local search is what took seed 3462220754 from 340 to 314 ticks.
- `replays/tas-results.csv`: one row per search (settings, result, improved, submitted, mode).
- `replays/tas-best-<seed>.json`: best verified replay; `submit-file.mjs` accepts it.
- Submissions stop by themselves on HTTP 401 (token expired) or when the server seed
  changes (new day). The search keeps going.
