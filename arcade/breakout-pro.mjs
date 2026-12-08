// Stronger breakout optimizer: aim at remaining bricks AND farm power-ups
// (chase 'multi'/'wide'/'life' capsules) to flood the cluster with balls and
// clear faster. Pure local search on a fixed seed; keeps the fastest verified win.
import { createBreakout } from './kit/extracted/breakout-engine.ts'
import { replayRankedBreakout, appendRankedBreakoutFrame, RANKED_BREAKOUT_MAX_TICKS } from './kit/extracted/breakout-ranked.ts'

const W = 1440, H = 900
const STAR_RADIUS = 27.639320225002102
const BALL_SCALE = (0.034 * W) / (2 * STAR_RADIUS)
const BALL_RADIUS = STAR_RADIUS * BALL_SCALE * 0.78
const PAD_K = (0.105 * W) / 70
const PADDLE_Y = H - 0.06 * H - 9.95625 * PAD_K
const PAD_Y = PADDLE_Y + 3.48125 * PAD_K
const CONTACT_Y = PAD_Y - BALL_RADIUS
const CAP_R = 18
const LO = BALL_RADIUS, HI = W - BALL_RADIUS

function fold(x) { const w = HI - LO; let m = (x - LO) % (2 * w); if (m < 0) m += 2 * w; return m < w ? LO + m : HI - (m - w) }
function predictX(b) { if (b.vy <= 1e-6) return null; const t = (CONTACT_Y - b.y) / b.vy; return t < 0 ? null : fold(b.x + b.vx * t) }

function nearestBrickX(g, from) {
  let best = null, bd = Infinity
  for (const b of g.bricks) {
    if (b.hits >= 2) continue
    const cx = (b.left + b.right) / 2 + (g.rowShift[b.row] || 0)
    const d = Math.abs(cx - from)
    if (d < bd) { bd = d; best = cx }
  }
  return best
}

export function playPro(seed, p = {}) {
  const { serveX = W / 2, aim = 0.6, chase = true, chaseKinds = { multi: 1, wide: 1, life: 1, slow: 0 } } = p
  const g = createBreakout(seed, { maxTicks: RANKED_BREAKOUT_MAX_TICKS })
  const rec = []
  const clampT = (x) => Math.max(0, Math.min(W, Math.round(x)))
  let target = clampT(serveX)
  appendRankedBreakoutFrame(rec, target, true)
  g.advance(target, true)

  for (let t = 1; t < RANKED_BREAKOUT_MAX_TICKS; t++) {
    if (g.phase === 'won' || g.phase === 'over') break
    let serve = false
    const balls = [g.ball, ...g.extras]
    let urgent = null, soonest = Infinity
    for (const b of balls) if (b.vy > 1e-6) { const tt = (CONTACT_Y - b.y) / b.vy; if (tt >= 0 && tt < soonest) { soonest = tt; urgent = b } }
    const half = g.paddleHalf * PAD_K

    // candidate capsule to chase
    let cap = null, capTime = Infinity
    if (chase) {
      for (const c of g.capsules) {
        if (!chaseKinds[c.kind]) continue
        const vy = Math.max(1, c.vy)
        const tt = (PAD_Y - c.y) / vy
        if (c.y < PAD_Y && tt >= 0 && tt < capTime) { capTime = tt; cap = c }
      }
    }

    if (g.canServe) {
      target = clampT(serveX); serve = true
    } else if (cap && (balls.length >= 2 || soonest > capTime + 6) && Math.abs(cap.x - g.paddleX) < W) {
      // safe to grab the capsule (we have a spare ball, or the ball isn't about to arrive)
      target = clampT(cap.x)
    } else if (urgent) {
      const px = predictX(urgent) ?? g.ball.x
      const brick = nearestBrickX(g, px)
      let off = brick == null ? 0 : Math.max(-1, Math.min(1, (brick - px) / (W * 0.5))) * aim
      target = clampT(px - off * half)
    } else {
      let low = null; for (const b of balls) if (!low || b.y > low.y) low = b
      target = clampT(low ? low.x : W / 2)
    }
    appendRankedBreakoutFrame(rec, target, serve)
    g.advance(target, serve)
  }
  return { recording: Uint8Array.from(rec), won: g.phase === 'won', phase: g.phase, ticks: g.ticks, ms: g.ms }
}

export function optimizePro(seed, { log = false } = {}) {
  let best = null
  const consider = (r, p) => {
    if (!r.won) return
    const v = replayRankedBreakout(seed, r.recording)
    if (v == null) return
    if (!best || r.ticks < best.ticks) { best = { ...r, verified: v, ...p }; if (log) console.log(`  win ticks=${r.ticks} ms=${v} serveX=${p.serveX} aim=${p.aim} chase=${p.chase}`) }
  }
  // coarse serve ranking
  const scored = []
  for (let sx = 30; sx <= W - 30; sx += 2) {
    const r = playPro(seed, { serveX: sx, aim: 0.6, chase: false })
    scored.push({ sx, score: r.won ? 1e9 - r.ticks : 0 })
  }
  scored.sort((a, b) => b.score - a.score)
  const tops = [...new Set(scored.slice(0, 40).map((s) => s.sx))]

  for (const serveX of tops) {
    for (const aim of [0, 0.2, 0.4, 0.6, 0.8, 1.0]) {
      for (const chase of [false, true]) {
        consider(playPro(seed, { serveX, aim, chase }), { serveX, aim, chase })
      }
    }
  }
  // fine refine around best serveX
  if (best) {
    const c = best.serveX
    for (let sx = c - 10; sx <= c + 10; sx++) {
      for (const aim of [best.aim, best.aim + 0.1, best.aim - 0.1, 0.5, 0.7, 0.9]) {
        for (const chase of [true, false]) consider(playPro(seed, { serveX: sx, aim, chase }), { serveX: sx, aim, chase })
      }
    }
  }
  return best
}

if (process.argv[1] && process.argv[1].endsWith('breakout-pro.mjs')) {
  const seed = Number(process.argv[2] ?? 2106907977)
  const t0 = Date.now()
  const b = optimizePro(seed, { log: true })
  console.log('elapsed', ((Date.now() - t0) / 1000).toFixed(1), 's')
  console.log('BEST', b ? { ticks: b.ticks, ms: b.verified, time: fmt(b.verified), serveX: b.serveX, aim: b.aim, chase: b.chase, bytes: b.recording.length } : 'NO WIN')
}
function fmt(ms) { const s = ms / 1000; const m = Math.floor(s / 60); return `${m}:${(s - m * 60).toFixed(3).padStart(6, '0')}` }
