// Fast breakout: win in as few ticks as possible.
// The only control is the paddle contact angle (offset) each time a ball comes
// down. We search that offset greedily per contact, re-simulating from the seed
// each time (deterministic), to maximise bricks broken per descent — which
// favours trapping the ball inside the letters and clearing in a few seconds.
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
const LO = BALL_RADIUS, HI = W - BALL_RADIUS

function fold(x) {
  const width = HI - LO
  let m = (x - LO) % (2 * width)
  if (m < 0) m += 2 * width
  return m < width ? LO + m : HI - (m - width)
}
function predictX(b) {
  if (b.vy <= 1e-6) return null
  const t = (CONTACT_Y - b.y) / b.vy
  return t < 0 ? null : fold(b.x + b.vx * t)
}

// Run one game. `offs[i]` is the commanded contact offset (-1..1) for the i-th
// paddle contact; after the list is exhausted, `tail` is used.
export function playSeq(seed, serveX, offs, tail = 0) {
  let contact = 0
  const g = createBreakout(seed, {
    maxTicks: RANKED_BREAKOUT_MAX_TICKS,
    event: (e) => { if (e.kind === 'paddle') contact++ },
  })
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
    for (const b of balls) {
      if (b.vy > 1e-6) {
        const tt = (CONTACT_Y - b.y) / b.vy
        if (tt >= 0 && tt < soonest) { soonest = tt; urgent = b }
      }
    }
    const half = g.paddleHalf * PAD_K
    if (g.canServe) {
      target = clampT(serveX)
      serve = true
    } else if (urgent) {
      const px = predictX(urgent) ?? g.ball.x
      const off = contact < offs.length ? offs[contact] : tail
      target = clampT(px - off * half)
    } else {
      let low = null
      for (const b of balls) if (!low || b.y > low.y) low = b
      target = clampT(low ? low.x : W / 2)
    }
    appendRankedBreakoutFrame(rec, target, serve)
    g.advance(target, serve)
  }
  return { recording: Uint8Array.from(rec), won: g.phase === 'won', phase: g.phase, ticks: g.ticks, ms: g.ms, broken: brokenCount(g) }
}

function brokenCount(g) {
  let n = 0
  for (const b of g.bricks) if (b.hits >= 2) n++
  return n
}

// Greedy per-contact offset search for one serve position; MINIMISES win ticks.
// At each contact we commit the offset that breaks the most bricks (fewest
// descents -> fewest ticks), while separately tracking the fastest full win
// seen along the way.
function greedyForServe(seed, serveX, { slots = 20, step = 0.1 } = {}) {
  const grid = []
  for (let o = -1; o <= 1.0001; o += step) grid.push(Math.round(o * 1000) / 1000)
  let offs = []
  let bestWin = null
  const consider = (r, usedOffs) => {
    if (r.won) {
      const v = replayRankedBreakout(seed, r.recording)
      if (v != null && (!bestWin || r.ticks < bestWin.ticks)) bestWin = { ...r, verified: v, serveX, offs: usedOffs }
    }
  }
  let base = playSeq(seed, serveX, offs)
  consider(base, [])
  for (let s = 0; s < slots && !(base.won); s++) {
    let best = null, bestOff = 0
    for (const o of grid) {
      const used = [...offs, o]
      const r = playSeq(seed, serveX, used)
      consider(r, used)
      const score = r.won ? 1e12 - r.ticks : r.broken * 1e6 - r.ticks
      if (!best || score > best.score) { best = { ...r, score }; bestOff = o }
    }
    offs = [...offs, bestOff]
    base = best
    if (best.broken >= 15 || best.won) break
  }
  return bestWin
}

export function optimizeBreakoutFast(seed, { topServes = 24 } = {}) {
  const candidates = coarseServeSweep(seed, topServes)
  let best = null
  for (const sx of candidates) {
    const r = greedyForServe(seed, sx)
    if (r && (!best || r.ticks < best.ticks)) best = r
  }
  return best
}

function coarseServeSweep(seed, top) {
  const scored = []
  for (let sx = 30; sx <= W - 30; sx += 2) {
    const r = playSeq(seed, sx, [], 0) // vertical returns baseline
    scored.push({ sx, score: r.won ? 1e9 - r.ticks : r.broken * 1e6 - r.ticks })
  }
  scored.sort((a, b) => b.score - a.score)
  return scored.slice(0, top).map((s) => s.sx)
}

if (process.argv[1] && process.argv[1].endsWith('breakout-fast.mjs')) {
  const seed = Number(process.argv[2] ?? 2106907977)
  const t0 = Date.now()
  const b = optimizeBreakoutFast(seed)
  console.log('elapsed', ((Date.now() - t0) / 1000).toFixed(1), 's')
  if (b) console.log('BEST', { ticks: b.ticks, ms: b.verified, serveX: b.serveX, slots: b.offs.length, bytes: b.recording.length })
  else console.log('NO WIN')
}
