// Beam search v3 (v2 + delayed catches and one-tick paddle aiming): each node is the state just BEFORE a paddle contact (the ball is
// coming down and will reach the paddle within LEAD ticks). A child picks the
// return offset for that contact, then plays on — paddle simply tracking the
// ball — until the ball is about to come down again. So every child is ranked by
// what its return angle actually achieved (bricks hit before the next landing),
// unlike search-beam.mjs, which ranked children right after the contact, when
// all angles of the same contact still look identical.
// Wins are verified with the official replay before being saved.
import { create, advance, clone, CONST } from './engine-fork.mjs'
import { replayRankedBreakout, appendRankedBreakoutFrame } from './kit/extracted/breakout-ranked.ts'
import { writeFileSync } from 'node:fs'

const { W, BALL_RADIUS, PAD_Y, PADDLE_K } = CONST
const CONTACT_Y = PAD_Y - BALL_RADIUS
const LO = BALL_RADIUS, HI = W - BALL_RADIUS
const fold = (x) => { const w = HI - LO; let m = (x - LO) % (2 * w); if (m < 0) m += 2 * w; return m < w ? LO + m : HI - (m - w) }
const clampT = (x) => Math.max(0, Math.min(W, Math.round(x)))

const args = Object.fromEntries(process.argv.slice(2).map((a) => a.split('=')))
const seed = Number(args.seed)
const BEAM = Number(args.beam ?? 100)
const WEIGHT = Number(args.w ?? 25)        // ticks per remaining hit in the ranking
const SLOW_PEN = Number(args.slow ?? 400)
const SEG_CAP = Number(args.cap ?? 900)
const LEAD = Number(args.lead ?? 6)         // stop a segment when the next landing is this many ticks away
const TIME = Number(args.time ?? 300) * 1000
const SERVE_STEP = Number(args.ss ?? 4)
const SX_MIN = Number(args.sxmin ?? 24), SX_MAX = Number(args.sxmax ?? W - 24)
const OSTEP = Number(args.ostep ?? 0.002)
const OFFS = Array.from({ length: Math.round(2 / OSTEP) + 1 }, (_, i) => Math.round((-1 + i * OSTEP) * 100000) / 100000)
const OUT = args.out ?? 'replays/beam3.json'
const DELAYS = (args.delays ?? '0,1,2,3,4').split(',').map(Number) // ticks to let the ball sink before the catch

const remainingHits = (s) => { let n = 0; for (const b of s.bricks) n += 2 - Math.min(2, b.hits); return n }
const rank = (s) => s.ticks + WEIGHT * remainingHits(s) + (s.slow > 0 ? SLOW_PEN : 0)

// soonest descending ball and its ticks to the contact line
function landing(s) {
  let best = null, tt = Infinity
  for (const b of [s.ball, ...s.extras]) {
    if (b.vy <= 1e-6) continue
    const t = (CONTACT_Y - b.y) / b.vy * 60
    if (t >= 0 && t < tt) { tt = t; best = b }
  }
  return best ? { b: best, tt, x: fold(best.x + best.vx * tt / 60) } : null
}

// Play with the paddle tracking the landing point (offset 0) until a ball is about
// to land (<= LEAD ticks) with nothing in its way, or the game ends.
function playToLanding(s, inputs, cap) {
  for (let n = 0; n < cap; n++) {
    const L = landing(s)
    // the ball is low and descending: only the paddle can touch it now
    if (L && L.tt <= LEAD && L.b.y > 500) return true
    let target = L ? L.x : s.ball.x
    for (const c of s.capsules) { // dodge 'slow'
      if (c.kind !== 'slow' || c.y < PAD_Y - 120) continue
      const reach = s.paddleHalf * PADDLE_K + 30
      if (Math.abs(c.x - target) <= reach && (!L || L.tt > 6)) target = target < c.x ? c.x - reach - 4 : c.x + reach + 4
    }
    target = clampT(target)
    inputs.push(target)
    advance(s, target, false)
    if (s.phase !== 'play') return false
  }
  return false
}

// The paddle moves F of the way to its (clamped) target each tick, before the ball
// moves. Aiming past the goal lands it exactly on the goal in one tick.
const F = 22 / 60
const aim = (s, want) => clampT(s.paddleX + (want - s.paddleX) / F)

// From a pre-landing node: let the ball sink k ticks into the catch band (the
// paddle waits beside it, out of reach), then snap under it so it leaves at
// offset v. A later catch launches from a different x (the ball keeps drifting
// sideways while it sinks, and a catch lifts it back to the contact line).
function segment(state, v, k) {
  const s = clone(state)
  const inputs = []
  const lost0 = s.lost, c0 = s.contacts
  let inBand = 0
  for (let n = 0; n < 80 && s.contacts === c0; n++) {
    const L = landing(s)
    const b = L ? L.b : s.ball
    const half = s.paddleHalf * PADDLE_K
    const reach = half + 0.5 * BALL_RADIUS
    const nx = b.x + b.vx / 60, ny = b.y + b.vy / 60
    const entering = b.vy > 0 && ny + BALL_RADIUS >= PAD_Y
    let want
    if (entering && inBand >= k) want = nx - v * half
    else want = nx + (nx < W / 2 ? 1 : -1) * (reach + 30) // wait beside the ball
    const target = aim(s, want)
    inputs.push(target)
    advance(s, target, false)
    if (s.lost > lost0 || s.phase === 'over') return null
    if (s.phase === 'won') return { s, inputs, won: true }
    if (entering && s.contacts === c0) inBand++
  }
  if (s.contacts === c0) return null
  const ok = playToLanding(s, inputs, SEG_CAP)
  if (s.phase === 'won') return { s, inputs, won: true }
  if (!ok || s.lost > lost0) return null
  return { s, inputs, won: false }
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
  const ms = replayRankedBreakout(seed, recording)
  if (ms == null) { console.log('  (win failed official verification, skipped)'); return }
  best = { ticks: node.s.ticks, ms, recording }
  console.log(`  NEW BEST ${best.ticks} ticks = ${(ms / 1000).toFixed(3)}s  (t=${((Date.now() - t0) / 1000).toFixed(0)}s)`)
  writeFileSync(OUT, JSON.stringify({ seed, ticks: best.ticks, ms, replayB64url: Buffer.from(recording).toString('base64url') }, null, 2))
}

// roots: serve at every position, then play to the first landing
let frontier = []
for (let sx = Math.max(24, SX_MIN); sx <= Math.min(W - 24, SX_MAX); sx += SERVE_STEP) {
  const s = create(seed, 18000)
  const inputs = [sx | 0x8000]
  advance(s, sx, true)
  const node = { s, parent: null, inputs }
  if (playToLanding(s, inputs, SEG_CAP)) { node.score = rank(s); frontier.push(node) }
  else if (s.phase === 'won') tryWin(node)
}
frontier.sort((a, b) => a.score - b.score)
frontier = frontier.slice(0, BEAM)
console.log(`roots: ${frontier.length}, offsets per contact: ${OFFS.length}`)

let depth = 0
while (frontier.length && Date.now() - t0 < TIME) {
  const children = []
  const seen = new Set()
  for (const node of frontier) {
    if (Date.now() - t0 > TIME) break
    if (best && node.s.ticks >= best.ticks) continue
    for (const k of DELAYS) for (const v of OFFS) {
      const r = segment(node.s, v, k)
      if (!r) continue
      const child = { s: r.s, parent: node, inputs: r.inputs }
      if (r.won) { tryWin(child); continue }
      if (best && r.s.ticks + 2 * remainingHits(r.s) >= best.ticks) continue
      const b = r.s.ball
      const key = `${r.s.ticks}|${remainingHits(r.s)}|${Math.round(b.x)}|${Math.round(b.y)}|${Math.round(b.vx)}`
      if (seen.has(key)) continue
      seen.add(key)
      child.score = rank(r.s)
      children.push(child)
    }
    // keep memory bounded: trim to the best 2×BEAM whenever the pool gets large
    if (children.length > 6 * BEAM) {
      children.sort((a, b) => a.score - b.score)
      children.length = 2 * BEAM
    }
  }
  children.sort((a, b) => a.score - b.score)
  frontier = children.slice(0, BEAM)
  depth++
  const top = frontier[0]
  console.log(`depth ${depth}: ${children.length} children, beam ${frontier.length}` + (top ? `, top ticks=${top.s.ticks} remainingHits=${remainingHits(top.s)}` : '') + `, ${((Date.now() - t0) / 1000).toFixed(0)}s`)
}
console.log('DONE', best ? { ticks: best.ticks, seconds: best.ms / 1000 } : 'NO WIN', `in ${((Date.now() - t0) / 1000).toFixed(0)}s`)
