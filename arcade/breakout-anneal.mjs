// Heavy search for a fast breakout win: hill-climb / random-restart over the
// serve position and the per-contact return offsets, minimising win ticks.
// Re-simulates from the seed each eval (deterministic), verifies wins.
import { playSeq } from './breakout-fast.mjs'
import { replayRankedBreakout } from './kit/extracted/breakout-ranked.ts'

const W = 1440

function evalState(seed, s) {
  const r = playSeq(seed, s.serveX, s.offs, s.tail ?? 0)
  const score = r.won ? 1e9 - r.ticks : r.broken * 1e6 - r.ticks
  return { ...r, score }
}

function clampOff(o) { return Math.max(-1, Math.min(1, Math.round(o * 1000) / 1000)) }

export function anneal(seed, { budget = 40000, timeMs = 90000, seeds: starts } = {}) {
  const rnd = mulberry(12345)
  let best = null
  const consider = (r, s) => {
    if (r.won && (!best || r.ticks < best.ticks)) {
      const v = replayRankedBreakout(seed, r.recording)
      if (v != null) best = { ...r, verified: v, serveX: s.serveX, offs: [...s.offs], tail: s.tail ?? 0 }
    }
  }

  // starting points: a coarse serve sweep, tails 0 (vertical) and 1 (aim)
  const seedStarts = starts ?? coarseStarts(seed)
  const t0 = Date.now()
  let evals = 0

  for (const start of seedStarts) {
    if (evals >= budget || Date.now() - t0 > timeMs) break
    let cur = { serveX: start.serveX, offs: start.offs ? [...start.offs] : [], tail: start.tail ?? 0 }
    let curR = evalState(seed, cur); evals++; consider(curR, cur)
    let T = 1 // annealing temperature for non-improving accepts (score space is huge; keep small)
    let stale = 0
    while (evals < budget && Date.now() - t0 < timeMs && stale < 1500) {
      const nxt = neighbor(cur, rnd, curR)
      const nR = evalState(seed, nxt); evals++
      consider(nR, nxt)
      const d = nR.score - curR.score
      if (d >= 0 || rnd() < Math.exp(d / (T * 1e5))) { cur = nxt; curR = nR; stale = d > 0 ? 0 : stale + 1 }
      else stale++
      if (best && curR.won && curR.ticks <= best.ticks) {
        // intensify around a winning line: shrink moves
      }
    }
  }
  return best
}

function neighbor(s, rnd, r) {
  const n = { serveX: s.serveX, offs: [...s.offs], tail: s.tail }
  const pick = rnd()
  if (pick < 0.3) {
    // nudge serve
    n.serveX = Math.max(20, Math.min(W - 20, Math.round(s.serveX + (rnd() * 2 - 1) * (rnd() < 0.5 ? 2 : 12))))
  } else if (pick < 0.75 && n.offs.length > 0) {
    // perturb one existing offset
    const i = Math.floor(rnd() * n.offs.length)
    n.offs[i] = clampOff(n.offs[i] + (rnd() * 2 - 1) * (rnd() < 0.5 ? 0.05 : 0.3))
  } else if (pick < 0.9) {
    // append an offset slot (more paddle contacts shaped)
    n.offs.push(clampOff(rnd() * 2 - 1))
  } else {
    // set tail behavior / reset an offset to 0 (vertical)
    if (n.offs.length && rnd() < 0.5) n.offs[Math.floor(rnd() * n.offs.length)] = 0
    else n.tail = clampOff(rnd() * 2 - 1)
  }
  return n
}

function coarseStarts(seed) {
  const scored = []
  for (let sx = 24; sx <= W - 24; sx += 2) {
    for (const tail of [0, 1, -1]) {
      const r = playSeq(seed, sx, [], tail)
      scored.push({ serveX: sx, tail, offs: [], score: r.won ? 1e9 - r.ticks : r.broken * 1e6 - r.ticks })
    }
  }
  scored.sort((a, b) => b.score - a.score)
  return scored.slice(0, 30)
}

function mulberry(a) { return () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296 } }

function fmt(ms) { const s = ms / 1000; const m = Math.floor(s / 60); return `${m}:${(s - m * 60).toFixed(3).padStart(6, '0')}` }

if (process.argv[1] && process.argv[1].endsWith('breakout-anneal.mjs')) {
  const seed = Number(process.argv[2] ?? 2106907977)
  const timeMs = Number(process.argv[3] ?? 90000)
  const t0 = Date.now()
  const b = anneal(seed, { timeMs, budget: 1e9 })
  console.log('elapsed', ((Date.now() - t0) / 1000).toFixed(1), 's')
  console.log('BEST', b ? { ticks: b.ticks, ms: b.verified, time: fmt(b.verified), serveX: b.serveX, contacts: b.offs.length, bytes: b.recording.length } : 'NO WIN')
}
