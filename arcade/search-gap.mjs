// Targeted search for gap-trapping strategy
// Aim to get balls into INFRA/FUTURO gap at shallow angles
import { create, advance, clone, CONST } from './engine-fork.mjs'
import { replayRankedBreakout, appendRankedBreakoutFrame } from './kit/extracted/breakout-ranked.ts'
import { writeFileSync } from 'node:fs'

const { W, BALL_RADIUS, PAD_Y, PADDLE_K } = CONST
const CONTACT_Y = PAD_Y - BALL_RADIUS
const LO = BALL_RADIUS, HI = W - BALL_RADIUS
const fold = (x) => { const w = HI - LO; let m = (x - LO) % (2 * w); if (m < 0) m += 2 * w; return m < w ? LO + m : HI - (m - w) }
const predictX = (b) => { if (b.vy <= 1e-6) return null; const t = (CONTACT_Y - b.y) / b.vy * 60; return t < 0 ? null : fold(b.x + b.vx * t) }
const clampT = (x) => Math.max(0, Math.min(W, Math.round(x)))

const seed = 79191 // best seed so far
const BEAM = 5000
const TIME = 300 * 1000

// Gap regions (y centers from gap-test)
const GAP_INFRA_FUTURO = 359.6
const GAP_HACK_INFRA = 221.1
const GAP_CEILING_HACK = 54.0

const remainingHits = (s) => { let n = 0; for (const b of s.bricks) n += 2 - Math.min(2, b.hits); return n }

// Bonus for balls in gap with shallow angle
function gapBonus(s) {
  let bonus = 0
  const balls = [s.ball, ...s.extras]
  for (const b of balls) {
    if (b.vy >= 0) continue // only ascending balls can enter gaps from below
    const angle = Math.atan2(Math.abs(b.vx), -b.vy) * 180 / Math.PI // degrees from vertical
    // Reward balls in INFRA/FUTURO gap moving upward at shallow angle (high angle from vertical = shallow)
    if (b.y > 300 && b.y < 450 && angle > 45 && angle < 80) bonus += 100
    // Reward balls in HACK/INFRA gap
    if (b.y > 180 && b.y < 280 && angle > 45 && angle < 80) bonus += 50
  }
  return bonus
}

const rank = (s) => s.ticks + 7 * remainingHits(s) + (s.slow > 0 ? 400 : 0) - 50 * s.extras.length - gapBonus(s)

function segment(state, v, pick = 0) {
  const s = clone(state)
  const startContacts = s.contacts
  const inputs = []
  for (let n = 0; n < 700; n++) {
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
    target = clampT(target)
    inputs.push(target)
    advance(s, target, false)
    if (s.lost > state.lost) return null
    if (s.phase === 'won') return { s, inputs, won: true }
    if (s.phase !== 'play') return null
    if (s.contacts > startContacts) return { s, inputs, won: false }
  }
  return null
}

function rebuild(node) {
  const parts = []
  for (let n = node; n; n = n.parent) parts.push(n)
  parts.reverse()
  const rec = []
  for (const p of parts) for (const w of p.inputs) appendRankedBreakoutFrame(rec, w, false)
  return Uint8Array.from(rec)
}

const t0 = Date.now()
let best = null

function tryWin(node) {
  if (best && node.s.ticks >= best.ticks) return
  const recording = rebuild(node)
  const v = replayRankedBreakout(seed, recording)
  if (v == null) return
  best = { ticks: node.s.ticks, ms: v, recording }
  console.log(`  NEW BEST ${best.ticks} ticks = ${(v / 1000).toFixed(3)}s  (t=${((Date.now() - t0) / 1000).toFixed(0)}s)`)
  writeFileSync('./replays/breakout-gap.json', JSON.stringify({ seed, ticks: best.ticks, ms: v, replayB64url: Buffer.from(recording).toString('base64url') }, null, 2))
}

// Roots: every serve position
let frontier = []
for (let sx = 24; sx <= W - 24; sx += 4) {
  const s = create(seed, 18000)
  advance(s, sx, true)
  frontier.push({ s, parent: null, inputs: [sx | 0x8000] })
}

const OFFS = [-1, -0.95, -0.9, -0.85, -0.8, -0.7, -0.6, -0.5, -0.4, -0.3, -0.2, -0.1, 0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 1]
const PICKS = [0]

let depth = 0
while (frontier.length && Date.now() - t0 < TIME) {
  const children = []
  const seen = new Set()
  for (const node of frontier) {
    if (Date.now() - t0 > TIME) break
    if (best && node.s.ticks >= best.ticks) continue
    for (const pick of PICKS) {
      for (const v of OFFS) {
        const r = segment(node.s, v, pick)
        if (!r) continue
        const child = { s: r.s, parent: node, inputs: r.inputs }
        if (r.won) { tryWin(child); continue }
        if (best && r.s.ticks + 2 * remainingHits(r.s) >= best.ticks) continue
        const key = `${r.s.ticks}|${remainingHits(r.s)}|${r.s.extras.length}|${Math.round(r.s.ball.x)}|${Math.round(r.s.ball.y)}|${Math.round(r.s.ball.vx)}`
        if (seen.has(key)) continue
        seen.add(key)
        child.score = rank(r.s)
        children.push(child)
      }
    }
    if (Date.now() - t0 > TIME) break
  }
  children.sort((a, b) => a.score - b.score)
  frontier = children.slice(0, BEAM)
  depth++
  const top = frontier[0]
  console.log(`depth ${depth}: ${children.length} children, beam ${frontier.length}` + (top ? `, top ticks=${top.s.ticks} remainingHits=${remainingHits(top.s)} gapBonus=${gapBonus(top.s)}` : '') + `, ${((Date.now() - t0) / 1000).toFixed(0)}s`)
}
console.log('DONE', best ? { ticks: best.ticks, seconds: best.ms / 1000 } : 'NO WIN', `in ${((Date.now() - t0) / 1000).toFixed(0)}s`)