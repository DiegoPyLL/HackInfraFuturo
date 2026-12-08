// For each serve position, measure bricks broken and ticks BEFORE the ball
// first returns to the paddle line (one up-trip), and whether any multiball
// capsule appears. Tells us if a sub-184-tick clear is physically reachable.
import { createBreakout } from './kit/extracted/breakout-engine.ts'

const W = 1440, H = 900
const STAR_RADIUS = 27.639320225002102
const BALL_SCALE = (0.034 * W) / (2 * STAR_RADIUS)
const BALL_RADIUS = STAR_RADIUS * BALL_SCALE * 0.78
const PAD_K = (0.105 * W) / 70
const PAD_Y = (H - 0.06 * H - 9.95625 * PAD_K) + 3.48125 * PAD_K

const seed = Number(process.argv[2] ?? 2106907977)
let bestBroken = { broken: -1 }
let bestWin = null
const hist = {}

for (let sx = 30; sx <= W - 30; sx += 1) {
  let paddleHits = 0, multi = 0
  const g = createBreakout(seed, { maxTicks: 18000, event: (e) => {
    if (e.kind === 'paddle') paddleHits++
    if (e.kind === 'power' && e.capsule.kind === 'multi') multi++
  } })
  // serve, then DO NOTHING useful (park paddle far away so ball is lost on return)
  g.advance(sx, true)
  let firstTripTicks = 0, brokenAtReturn = 0, captured = false
  for (let t = 1; t < 18000; t++) {
    if (g.phase === 'won' || g.phase === 'over') break
    g.advance(0, false) // paddle parked at left; most balls fall on the right
    if (!captured && paddleHits === 0 && g.ball.vy < 0) { /* still ascending */ }
    if (paddleHits > 0 && !captured) { firstTripTicks = g.ticks; brokenAtReturn = broken(g); captured = true; break }
    if (g.phase === 'won') { firstTripTicks = g.ticks; brokenAtReturn = broken(g); captured = true; break }
  }
  if (!captured) { firstTripTicks = g.ticks; brokenAtReturn = broken(g) }
  const won = g.phase === 'won'
  if (brokenAtReturn > bestBroken.broken) bestBroken = { sx, broken: brokenAtReturn, ticks: firstTripTicks, won }
  if (won && (!bestWin || g.ticks < bestWin.ticks)) bestWin = { sx, ticks: g.ticks }
  const key = Math.min(15, brokenAtReturn)
  hist[key] = (hist[key] || 0) + 1
}

function broken(g) { let n = 0; for (const b of g.bricks) if (b.hits >= 2) n++; return n }

console.log('seed', seed)
console.log('best bricks broken before first paddle return:', bestBroken)
console.log('fastest outright win with paddle-parked:', bestWin)
console.log('histogram broken-at-first-return (bricks -> #serveX):', JSON.stringify(hist))
