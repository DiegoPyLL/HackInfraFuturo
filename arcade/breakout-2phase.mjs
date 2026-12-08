// Multi-phase breakout search. At each descent we either catch the ball with a
// chosen return offset, or DROP it on purpose and re-serve from a chosen x
// (a re-serve draws a fresh launch angle from the RNG). After the decision
// list runs out, an aim-at-bricks catch policy finishes the game.
import { createBreakout } from './kit/extracted/breakout-engine.ts'
import { replayRankedBreakout, appendRankedBreakoutFrame, RANKED_BREAKOUT_MAX_TICKS } from './kit/extracted/breakout-ranked.ts'

const W = 1440, H = 900
const STAR_RADIUS = 27.639320225002102
const BALL_SCALE = (0.034 * W) / (2 * STAR_RADIUS)
const BALL_RADIUS = STAR_RADIUS * BALL_SCALE * 0.78
const PAD_K = (0.105 * W) / 70
const PAD_Y = (H - 0.06 * H - 9.95625 * PAD_K) + 3.48125 * PAD_K
const CONTACT_Y = PAD_Y - BALL_RADIUS
const LO = BALL_RADIUS, HI = W - BALL_RADIUS
const fold = (x) => { const w = HI - LO; let m = (x - LO) % (2 * w); if (m < 0) m += 2 * w; return m < w ? LO + m : HI - (m - w) }
const predictX = (b) => { if (b.vy <= 1e-6) return null; const t = (CONTACT_Y - b.y) / b.vy; return t < 0 ? null : fold(b.x + b.vx * t) }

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

// decisions: [{ k: 'off', v } | { k: 'drop', x }]
export function play2(seed, s1, decisions, aim = 0.8) {
  let d = 0 // decision index, advances on every paddle contact or lost ball
  const g = createBreakout(seed, {
    maxTicks: RANKED_BREAKOUT_MAX_TICKS,
    event: (e) => { if (e.kind === 'paddle' || e.kind === 'lost') d++ },
  })
  const rec = []
  const clampT = (x) => Math.max(0, Math.min(W, Math.round(x)))
  let target = clampT(s1)
  appendRankedBreakoutFrame(rec, target, true)
  g.advance(target, true)
  let pendingServe = null

  for (let t = 1; t < RANKED_BREAKOUT_MAX_TICKS; t++) {
    if (g.phase === 'won' || g.phase === 'over') break
    let serve = false
    const half = g.paddleHalf * PAD_K
    const dec = decisions[d]
    if (g.phase === 'ready') {
      const x = pendingServe ?? s1
      target = clampT(x)
      if (g.canServe && Math.abs(g.paddleX - x) < 1.5) { serve = true; pendingServe = null }
    } else {
      const balls = [g.ball, ...g.extras]
      let urgent = null, soonest = Infinity
      for (const b of balls) if (b.vy > 1e-6) { const tt = (CONTACT_Y - b.y) / b.vy; if (tt >= 0 && tt < soonest) { soonest = tt; urgent = b } }
      if (!urgent) {
        let low = null; for (const b of balls) if (!low || b.y > low.y) low = b
        target = clampT(low ? low.x : W / 2)
      } else {
        const px = predictX(urgent) ?? urgent.x
        if (dec && dec.k === 'drop' && g.extras.length === 0) {
          target = px < W / 2 ? W : 0 // get out of the way so the ball is lost
          pendingServe = dec.x
        } else if (dec && dec.k === 'off') {
          target = clampT(px - dec.v * half)
        } else {
          const brick = nearestBrickX(g, px)
          const off = brick == null ? 0 : Math.max(-1, Math.min(1, (brick - px) / (W * 0.5))) * aim
          target = clampT(px - off * half)
        }
      }
    }
    appendRankedBreakoutFrame(rec, target, serve)
    if (!g.advance(target, serve)) break
  }
  return { recording: Uint8Array.from(rec), won: g.phase === 'won', ticks: g.ticks, ms: g.ms, broken: g.bricks.filter((b) => b.hits >= 2).length }
}

const fmt = (ms) => `0:${(ms / 1000).toFixed(3).padStart(6, '0')}`

if (process.argv[1] && process.argv[1].endsWith('breakout-2phase.mjs')) {
  const seed = Number(process.argv[2] ?? 2106907977)
  const t0 = Date.now()
  let best = null
  const consider = (r, info) => {
    if (!r.won || (best && r.ticks >= best.ticks)) return
    const v = replayRankedBreakout(seed, r.recording)
    if (v == null) return
    best = { ...r, verified: v, ...info }
    console.log(`  new best ${r.ticks} ticks = ${fmt(v)}  ${JSON.stringify(info)}`)
  }
  // first-serve candidates: every 3px
  const s1s = []
  for (let x = 24; x <= W - 24; x += 3) s1s.push(x)
  const offs = []; for (let v = -1; v <= 1.0001; v += 0.2) offs.push(Math.round(v * 10) / 10)
  const drops = []; for (let x = 24; x <= W - 24; x += 6) drops.push(x)

  // stage 1: s1 x first decision (drop@x or off)
  const stage1 = []
  for (const s1 of s1s) {
    for (const v of offs) { const dec = [{ k: 'off', v }]; const r = play2(seed, s1, dec); consider(r, { s1, dec }); stage1.push({ s1, dec, r }) }
    for (const x of drops) { const dec = [{ k: 'drop', x }]; const r = play2(seed, s1, dec); consider(r, { s1, dec }); stage1.push({ s1, dec, r }) }
  }
  console.log(`stage1 done (${stage1.length} sims) in ${((Date.now() - t0) / 1000).toFixed(0)}s`)
  // stage 2: extend the 25 most promising with a second decision
  const score = (r) => r.won ? 1e9 - r.ticks : r.broken * 1e6 - r.ticks
  stage1.sort((a, b) => score(b.r) - score(a.r))
  for (const c of stage1.slice(0, 25)) {
    for (const v of offs) { const dec = [...c.dec, { k: 'off', v }]; consider(play2(seed, c.s1, dec), { s1: c.s1, dec }) }
    for (const x of drops) { const dec = [...c.dec, { k: 'drop', x }]; consider(play2(seed, c.s1, dec), { s1: c.s1, dec }) }
  }
  console.log(`elapsed ${((Date.now() - t0) / 1000).toFixed(0)}s`)
  console.log('BEST', best ? { ticks: best.ticks, time: fmt(best.verified), s1: best.s1, dec: best.dec } : 'NO WIN')
}
