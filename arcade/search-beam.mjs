// Beam search over paddle-contact decisions (Arkanoid-TAS style) using the
// cloneable engine fork. Each node is the game state right after a contact;
// children try every return offset for the next contact. Branches that lose a
// ball are discarded. Prefers shallow (horizontal) returns and penalises the
// 'slow' capsule. The winning input sequence is verified with the official
// replay function before it is accepted.
import { create, advance, clone, CONST } from './engine-fork.mjs'
import { replayRankedBreakout, appendRankedBreakoutFrame } from './kit/extracted/breakout-ranked.ts'
import { writeFileSync } from 'node:fs'

const { W, BALL_RADIUS, PAD_Y, PADDLE_K } = CONST
const CONTACT_Y = PAD_Y - BALL_RADIUS
const LO = BALL_RADIUS, HI = W - BALL_RADIUS
const fold = (x) => { const w = HI - LO; let m = (x - LO) % (2 * w); if (m < 0) m += 2 * w; return m < w ? LO + m : HI - (m - w) }
const predictX = (b) => { if (b.vy <= 1e-6) return null; const t = (CONTACT_Y - b.y) / b.vy; return t < 0 ? null : fold(b.x + b.vx * t) }
const clampT = (x) => Math.max(0, Math.min(W, Math.round(x)))

const args = Object.fromEntries(process.argv.slice(2).map((a) => a.split('=')))
const seed = Number(args.seed ?? 2106907977)
const BEAM = Number(args.beam ?? 400)
const WEIGHT = Number(args.w ?? 7)          // ticks per remaining hit in the ranking
const SLOW_PEN = Number(args.slow ?? 400)   // ranking penalty while 'slow' is active
const SEG_CAP = Number(args.cap ?? 700)     // max ticks without a contact before a branch is dropped
const TIME = Number(args.time ?? 240) * 1000
const SERVE_STEP = Number(args.ss ?? 4)
const OUT = args.out ?? 'replays/breakout-beam.json'
// return offsets: dense near the edges (shallow, horizontal returns), sparse near centre
const OSTEP = Number(args.ostep ?? 0)
const OFFS = OSTEP > 0
  ? Array.from({ length: Math.round(2 / OSTEP) + 1 }, (_, i) => Math.round((-1 + i * OSTEP) * 1000) / 1000)
  : [-1, -0.95, -0.9, -0.85, -0.8, -0.7, -0.6, -0.45, -0.25, 0, 0.25, 0.45, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 1]
// offsets for the first contact only (depth 0), so the first return angle can be searched finer
const OSTEP0 = Number(args.ostep0 ?? 0)
const OFFS0 = OSTEP0 > 0
  ? Array.from({ length: Math.round(2 / OSTEP0) + 1 }, (_, i) => Math.round((-1 + i * OSTEP0) * 10000) / 10000)
  : OFFS
// serve positions to try as roots (split this range across processes to search in parallel)
const SX_MIN = Number(args.sxmin ?? 24), SX_MAX = Number(args.sxmax ?? W - 24)
const MODES = (args.modes ?? '0').split(',').map(Number)
const DROP_DEPTH = Number(args.drop ?? 0)   // allow drop & re-serve at depths < this
const DSTEP = Number(args.dstep ?? 6)
const PICKS = (args.picks ?? '0').split(',').map(Number) // which descending ball to save (0 = soonest)

const remainingHits = (s) => { let n = 0; for (const b of s.bricks) n += 2 - Math.min(2, b.hits); return n }
const EXTRA_BONUS = Number(args.eb ?? 0)   // ranking bonus per extra ball in play
const rank = (s) => s.ticks + WEIGHT * remainingHits(s) + (s.slow > 0 ? SLOW_PEN : 0) - EXTRA_BONUS * s.extras.length

// ticks until a capsule reaches the paddle line (same fall law as the engine)
function capArrival(c) {
  let y = c.y, vy = c.vy
  for (let n = 1; n < 200; n++) {
    vy = Math.min(240, vy + 320 / 60)
    y += vy / 60
    if (y + 18 >= PAD_Y) return n
  }
  return Infinity
}

// Simulate from a cloned node until the next decision point (a paddle contact
// or a good capsule caught), steering so the ball meets the paddle at offset v.
// mode 1 = go grab 'multi'/'wide' capsules when it is safe. 'slow' is always
// dodged when possible. Returns { s, inputs, won } or null (dead branch).
function segment(state, v, mode, pick = 0) {
  const s = clone(state)
  const startContacts = s.contacts, startCaught = s.caught
  const inputs = []
  for (let n = 0; n < SEG_CAP; n++) {
    const balls = [s.ball, ...s.extras]
    let urgent = null, soonest = Infinity
    const desc = []
    for (const b of balls) if (b.vy > 1e-6) { const tt = (CONTACT_Y - b.y) / b.vy * 60; if (tt >= 0) desc.push([tt, b]) }
    if (desc.length) {
      desc.sort((a, b) => a[0] - b[0])
      const [tt, b] = desc[Math.min(pick, desc.length - 1)]
      soonest = tt; urgent = b
    }
    const half = s.paddleHalf * PADDLE_K
    let target
    if (urgent) {
      const px = predictX(urgent) ?? urgent.x
      target = px - v * half
    } else {
      let low = s.ball; for (const b of balls) if (b.y > low.y) low = b
      target = low.x
    }
    if (mode === 1) {
      let goal = null, ga = Infinity
      for (const c of s.capsules) {
        if (c.kind !== 'multi' && c.kind !== 'wide') continue
        const ta = capArrival(c)
        const travel = Math.abs(c.x - s.paddleX) / 25 // rough ticks to get there
        if (ta < ga && ta + travel + 6 < soonest) { ga = ta; goal = c }
      }
      if (goal) target = goal.x
    }
    // dodge 'slow' capsules
    for (const c of s.capsules) {
      if (c.kind !== 'slow') continue
      const ta = capArrival(c)
      if (ta > 25) continue
      const reach = half + 18 + 10
      if (Math.abs(c.x - target) <= reach) {
        const alt = target < c.x ? c.x - reach - 4 : c.x + reach + 4
        if (!urgent || soonest > ta + 4) target = alt
      }
    }
    target = clampT(target)
    inputs.push(target)
    advance(s, target, false)
    if (s.lost > state.lost) return null
    if (s.phase === 'won') return { s, inputs, won: true }
    if (s.phase !== 'play') return null
    if (s.contacts > startContacts || s.caught > startCaught) return { s, inputs, won: false }
  }
  return null
}

// Lose the ball on purpose, then re-serve from x (a re-serve draws a fresh
// launch angle). Ends right after the serve. Returns { s, inputs } or null.
function segmentDrop(state, x) {
  if (state.lives <= 1 || state.extras.length) return null
  const s = clone(state)
  const inputs = []
  for (let n = 0; n < 400; n++) {
    let target, serve = false
    if (s.phase === 'play') {
      const px = predictX(s.ball) ?? s.ball.x
      target = px < W / 2 ? W : 0
    } else if (s.phase === 'ready') {
      target = x
      if (s.cooldown === 0 && Math.abs(s.paddleX - clampT(x)) < 0.75) serve = true
    } else return null
    target = clampT(target)
    inputs.push(serve ? target | 0x8000 : target)
    if (!advance(s, target, serve)) return null
    if (serve) return { s, inputs }
  }
  return null
}

function rebuild(node) {
  const parts = []
  for (let n = node; n; n = n.parent) parts.push(n)
  parts.reverse()
  const rec = []
  for (const p of parts) for (const w of p.inputs) appendRankedBreakoutFrame(rec, w & 0x7fff, Boolean(w & 0x8000))
  return Uint8Array.from(rec)
}

const t0 = Date.now()
let best = null
function tryWin(node) {
  if (best && node.s.ticks >= best.ticks) return
  const recording = rebuild(node)
  const v = replayRankedBreakout(seed, recording)
  if (v == null) { console.log('  (win failed official verification, skipped)'); return }
  best = { ticks: node.s.ticks, ms: v, recording }
  console.log(`  NEW BEST ${best.ticks} ticks = ${(v / 1000).toFixed(3)}s  (t=${((Date.now() - t0) / 1000).toFixed(0)}s)`)
  writeFileSync(OUT, JSON.stringify({ seed, ticks: best.ticks, ms: v, replayB64url: Buffer.from(recording).toString('base64url') }, null, 2))
}

// roots: every serve position
let frontier = []
for (let sx = Math.max(24, SX_MIN); sx <= Math.min(W - 24, SX_MAX); sx += SERVE_STEP) {
  const s = create(seed, 18000)
  advance(s, sx, true)
  frontier.push({ s, parent: null, inputs: [sx | 0x8000] })
}

if (Number(args.forcedrop ?? 0) > 0) {
  // start from "serve somewhere, lose it, re-serve from x" for many (serve, x)
  const roots = []
  const serves = frontier.filter((_, i) => i % Math.max(1, Math.floor(frontier.length / Number(args.fdserves ?? 12))) === 0)
  for (const r0 of serves) {
    for (let x = 90; x <= W - 90; x += DSTEP) {
      const r = segmentDrop(r0.s, x)
      if (r) roots.push({ s: r.s, parent: r0, inputs: r.inputs })
    }
  }
  frontier = roots
  console.log(`forced-drop roots: ${roots.length}`)
}

let depth = 0
while (frontier.length && Date.now() - t0 < TIME) {
  const children = []
  const seen = new Set()
  for (const node of frontier) {
    if (Date.now() - t0 > TIME) break
    if (best && node.s.ticks >= best.ticks) continue
    const picks = node.s.extras.length > 0 ? PICKS : [0]
    for (const mode of MODES) for (const pick of picks) {
      for (const v of (depth === 0 ? OFFS0 : OFFS)) {
        const r = segment(node.s, v, mode, pick)
        if (!r) continue
        const child = { s: r.s, parent: node, inputs: r.inputs }
        if (r.won) { tryWin(child); continue }
        if (best && r.s.ticks + 2 * remainingHits(r.s) >= best.ticks) continue // optimistic bound
        const key = `${r.s.ticks}|${remainingHits(r.s)}|${r.s.extras.length}|${Math.round(r.s.ball.x)}|${Math.round(r.s.ball.y)}|${Math.round(r.s.ball.vx)}`
        if (seen.has(key)) continue
        seen.add(key)
        child.score = rank(r.s)
        children.push(child)
      }
    }
    if (depth < DROP_DEPTH && node.s.lives > 1) {
      for (let x = 90; x <= W - 90; x += DSTEP) {
        const r = segmentDrop(node.s, x)
        if (!r) continue
        const key = `D${r.s.ticks}|${remainingHits(r.s)}|${Math.round(r.s.ball.x)}|${Math.round(r.s.ball.vx)}`
        if (seen.has(key)) continue
        seen.add(key)
        children.push({ s: r.s, parent: node, inputs: r.inputs, score: rank(r.s) })
      }
    }
    if (Date.now() - t0 > TIME) break
  }
  children.sort((a, b) => a.score - b.score)
  frontier = children.slice(0, BEAM)
  depth++
  const top = frontier[0]
  console.log(`depth ${depth}: ${children.length} children, beam ${frontier.length}` + (top ? `, top ticks=${top.s.ticks} remainingHits=${remainingHits(top.s)}` : '') + `, ${((Date.now() - t0) / 1000).toFixed(0)}s`)
}
console.log('DONE', best ? { ticks: best.ticks, seconds: best.ms / 1000 } : 'NO WIN', `in ${((Date.now() - t0) / 1000).toFixed(0)}s`)
