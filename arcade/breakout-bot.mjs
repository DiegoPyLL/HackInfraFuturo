// Breakout bot: must clear all bricks (win) within RANKED_BREAKOUT_MAX_TICKS.
// Controller predicts the ball's landing x (with wall reflections) and intercepts it,
// nudging the contact offset to aim the rebound toward remaining bricks.
import { createBreakout } from './kit/extracted/breakout-engine.ts'
import {
  replayRankedBreakout,
  appendRankedBreakoutFrame,
  RANKED_BREAKOUT_MAX_TICKS,
} from './kit/extracted/breakout-ranked.ts'

const W = 1440, H = 900
const STAR_RADIUS = 27.639320225002102
const BALL_SCALE = (0.034 * W) / (2 * STAR_RADIUS)
const BALL_RADIUS = STAR_RADIUS * BALL_SCALE * 0.78
const PAD_K = (0.105 * W) / 70
const PADDLE_Y = H - 0.06 * H - 9.95625 * PAD_K
const PAD_TOP = 3.48125
const PAD_Y = PADDLE_Y + PAD_TOP * PAD_K
const CONTACT_Y = PAD_Y - BALL_RADIUS
const LO = BALL_RADIUS, HI = W - BALL_RADIUS

// Fold an unbounded x into the playfield band [LO, HI] by wall reflections.
function fold(x) {
  const width = HI - LO
  let m = (x - LO) % (2 * width)
  if (m < 0) m += 2 * width
  return m < width ? LO + m : HI - (m - width)
}

// Predict where a descending ball crosses the paddle contact line.
function predictX(ball) {
  if (ball.vy <= 1e-6) return null
  const time = (CONTACT_Y - ball.y) / ball.vy
  if (time < 0) return null
  return fold(ball.x + ball.vx * time)
}

export function playBreakout(seed, p = {}) {
  const aim = p.aim ?? 0.5          // how hard to steer the rebound (0..1)
  const serveX = p.serveX ?? W / 2  // initial paddle/serve position
  const idleX = p.idleX ?? W / 2    // where to wait when no ball is descending

  const g = createBreakout(seed, { maxTicks: RANKED_BREAKOUT_MAX_TICKS })
  const rec = []
  const clampT = (x) => Math.max(0, Math.min(W, Math.round(x)))

  // first frame: place paddle and serve
  let target = clampT(serveX)
  appendRankedBreakoutFrame(rec, target, true)
  g.advance(target, true)

  for (let t = 1; t < RANKED_BREAKOUT_MAX_TICKS; t++) {
    if (g.phase === 'won' || g.phase === 'over') break

    let serve = false
    // choose the most urgent descending ball
    const balls = [g.ball, ...g.extras]
    let urgent = null, soonest = Infinity
    for (const b of balls) {
      if (b.vy > 1e-6) {
        const time = (CONTACT_Y - b.y) / b.vy
        if (time >= 0 && time < soonest) { soonest = time; urgent = b }
      }
    }

    if (g.canServe) {
      // ball is waiting on the paddle; aim the serve spot under remaining bricks, then serve
      target = clampT(aimTarget(g, g.paddleX, idleX, aim))
      serve = true
    } else if (urgent) {
      const px = predictX(urgent)
      target = clampT(aimTarget(g, px ?? g.ball.x, idleX, aim, urgent))
    } else {
      // nothing descending: sit under the lowest ball to be ready
      let low = null
      for (const b of balls) if (!low || b.y > low.y) low = b
      target = clampT(low ? low.x : idleX)
    }

    appendRankedBreakoutFrame(rec, target, serve)
    g.advance(target, serve)
  }

  return {
    recording: Uint8Array.from(rec),
    won: g.phase === 'won',
    phase: g.phase,
    ticks: g.ticks,
    ms: g.ms,
  }
}

// Decide paddle center so the ball contacts off-centre and heads toward a remaining brick.
function aimTarget(g, predicted, idleX, aim, ball) {
  // nearest unbroken brick by x to steer toward
  let targetBrick = null, bestDx = Infinity
  for (const b of g.bricks) {
    if (b.hits >= 2) continue
    const shift = g.rowShift[b.row] || 0
    const cx = (b.left + b.right) / 2 + shift
    const dx = Math.abs(cx - predicted)
    if (dx < bestDx) { bestDx = dx; targetBrick = cx }
  }
  if (targetBrick == null) return predicted
  const half = g.paddleHalf * PAD_K
  // desired contact offset in [-1,1]; +off sends the ball to the right
  let off = (targetBrick - predicted) / (W * 0.5)
  off = Math.max(-1, Math.min(1, off)) * aim
  // paddleX such that (predicted - paddleX)/half == off  =>  paddleX = predicted - off*half
  return predicted - off * half
}

// Search serve position / aim until a win is found, keep the fastest.
export function optimizeBreakout(seed, { quiet = true } = {}) {
  const serves = [W / 2, W * 0.4, W * 0.6, W * 0.3, W * 0.7, W * 0.5, W * 0.45, W * 0.55]
  const aims = [0.5, 0.35, 0.65, 0.2, 0.8, 0.0]
  let best = null
  for (const serveX of serves) {
    for (const aim of aims) {
      const r = playBreakout(seed, { serveX, aim })
      if (!quiet) console.log(`  serveX=${serveX.toFixed(0)} aim=${aim} -> ${r.phase} ticks=${r.ticks}`)
      if (r.won) {
        const verified = replayRankedBreakout(seed, r.recording)
        if (verified == null) continue
        r.verified = verified
        if (!best || r.ticks < best.ticks) best = { ...r, serveX, aim }
      }
    }
  }
  return best
}

if (process.argv[1] && process.argv[1].endsWith('breakout-bot.mjs')) {
  const arg = process.argv[2]
  if (arg === 'test') {
    const seeds = Array.from({ length: 20 }, (_, i) => 1000 + i * 7919)
    let wins = 0, sum = 0
    for (const s of seeds) {
      const b = optimizeBreakout(s)
      if (b) { wins++; sum += b.ticks; console.log(`seed ${s}: WON ticks=${b.ticks} ms=${b.verified} (serveX=${b.serveX.toFixed(0)} aim=${b.aim})`) }
      else console.log(`seed ${s}: no win found`)
    }
    console.log(`\nwon ${wins}/${seeds.length}` + (wins ? `, avg ticks ${(sum / wins).toFixed(0)} / ${RANKED_BREAKOUT_MAX_TICKS}` : ''))
  } else {
    const seed = Number(arg ?? 12345)
    const b = optimizeBreakout(seed, { quiet: false })
    console.log('BEST', b ? { ticks: b.ticks, ms: b.verified, won: b.won, serveX: b.serveX, aim: b.aim, bytes: b.recording.length } : 'NO WIN')
  }
}
