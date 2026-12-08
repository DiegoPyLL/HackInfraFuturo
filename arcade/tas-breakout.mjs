// Breakout TAS: time-bucketed beam search over paddle contacts, on worker threads.
//
// A node is the game right after a paddle contact (or the serve). Its key is the
// tick at which the next ball reaches the paddle line, and its score the brick
// hits by then: at equal time, more hits is better. Each bucket (tick) keeps the
// best `beam` nodes and expands them: every next-contact choice x every return
// angle (see tas-core.mjs). Wins are verified with the official replay function
// before they are saved. Offline only: it never contacts the server.
//
// usage: node tas-breakout.mjs seed=<seed> [beam=60] [tstep=0.5] [time=300]
//          [workers=<cpus-1>] [out=replays/tas-<seed>.json]
//          [from=<replay.json>]   local search: start from the states right after each
//                                 paddle contact of a known replay (same prefix), so the
//                                 later contacts are re-decided. Combine with target=.
import { Worker } from 'node:worker_threads'
import { cpus } from 'node:os'
import { writeFileSync, readFileSync } from 'node:fs'
import { create, advance, clone, pack, unpack, CONST } from './tas-engine.mjs'
import { expand, scoreState, rankOf, takeProbe } from './tas-core.mjs'
import { replayRankedBreakout, appendRankedBreakoutFrame } from './kit/extracted/breakout-ranked.ts'

const args = Object.fromEntries(process.argv.slice(2).map((a) => a.split('=')))
const seed = Number(args.seed ?? 2106907977)
const BEAM = Number(args.beam ?? 60)           // nodes expanded per tick bucket
const TSTEP = Number(args.tstep ?? 0.5)        // return-angle grid, degrees
const TIME = Number(args.time ?? 300) * 1000
const SERVE_STEP = Number(args.ss ?? 1)
const WINDOW = Number(args.window ?? 12)       // buckets dispatched together (flights are longer than this)
const WORKERS = Number(args.workers ?? Math.max(1, cpus().length - 1))
const OUT = args.out ?? `replays/tas-${seed}.json`
const MAXT = 18000
const { W } = CONST

const thetas = []
for (let th = -62; th <= 62 + 1e-9; th += TSTEP) thetas.push(Math.round(th * 1000) / 1000)
const ctx = {
  thetas, tstep: TSTEP, jitter: args.jitter !== '0',
  cap: Number(args.cap ?? 500),               // max ticks of a passive flight
  maxCross: Number(args.cross ?? 3),          // next ball, or skip up to cross-1 balls (multi-ball)
  slack: Number(args.slack ?? 10),            // drop nodes this many hits behind the best at an earlier tick
  perParent: Number(args.per ?? 120),         // children kept per expanded node
  rate: Number(args.rate ?? 0.25),            // hits per tick, to rank siblings that land at different ticks
  ballBonus: Number(args.bb ?? 2),            // ranking bonus (in hits) per extra ball in play
  brokenBonus: Number(args.brk ?? 0),         // ranking bonus per fully broken letter (fewer half-hit letters left)
  catchMulti: args.multi !== '0',             // steer under 'multi' capsules
  catchStep: Number(args.cstep ?? 3),         // try catching a 'multi' every N ticks of its pass through the paddle band
  target: Number(args.target ?? 0),           // target mode: only wins at or before this tick count
  need: Number(args.need ?? 0.45),            // target mode: max hits per tick assumed when pruning
  bestWin: MAXT + 1,
  runMax: 0,
}

if (ctx.target) ctx.bestWin = ctx.target + 1
let probeBest = -1
const t0 = Date.now()
const elapsed = () => ((Date.now() - t0) / 1000).toFixed(0) + 's'
let bestRec = null, wins = 0, verifyFail = 0

function chainWords(node) {
  const parts = []
  for (let n = node; n; n = n.parent) parts.push(n.inputs)
  parts.reverse()
  return parts.flat()
}

function tryWin(node, extraWords, tick) {
  if (tick >= ctx.bestWin) return
  const words = chainWords(node).concat(extraWords)
  const rec = []
  for (const w of words) appendRankedBreakoutFrame(rec, w & 0x7fff, Boolean(w & 0x8000))
  const recording = Uint8Array.from(rec)
  const ms = replayRankedBreakout(seed, recording)
  wins++
  if (ms == null) { verifyFail++; return }
  if (words.length >= ctx.bestWin) return
  ctx.bestWin = words.length
  bestRec = recording
  console.log(`  NEW BEST ${words.length} ticks = ${(ms / 1000).toFixed(3)} s  (${elapsed()})`)
  writeFileSync(OUT, JSON.stringify({ seed, ticks: words.length, ms, replayB64url: Buffer.from(recording).toString('base64url') }, null, 2))
}

// ---- buckets
const buckets = new Array(MAXT + 2)
const cmp = (a, b) => b.rank - a.rank || b.balls - a.balls || a.jit - b.jit
function insert(node) {
  const b = buckets[node.key] ?? (buckets[node.key] = [])
  b.push(node)
  if (b.length > BEAM * 8) { b.sort(cmp); b.length = BEAM * 4 }
}

// ---- workers
const pool = []
for (let i = 0; i < WORKERS; i++) pool.push(new Worker(new URL('./tas-worker.mjs', import.meta.url), { workerData: { seed } }))
function runJobs(nodes) {
  const jobs = nodes.map((n, id) => ({ id, packed: n.packed }))
  const cctx = { ...ctx }
  if (!pool.length) {
    return Promise.resolve(jobs.map((j) => {
      const r = expand(unpack(j.packed, seed), cctx)
      return { id: j.id, wins: r.wins, probe: r.probe, children: r.children.map((c) => ({ packed: pack(c.S), inputs: c.inputs, key: c.key, score: c.score, balls: c.balls, rank: c.rank })) }
    }))
  }
  const chunks = pool.map(() => [])
  jobs.forEach((j, i) => chunks[i % pool.length].push(j))
  return Promise.all(pool.map((w, i) => chunks[i].length === 0 ? [] : new Promise((resolve) => {
    w.once('message', resolve)
    w.postMessage({ jobs: chunks[i], ctx: cctx })
  }))).then((parts) => parts.flat())
}

// ---- roots, local search: the states right after the serve and each paddle contact of a known replay
if (args.from) {
  const j = JSON.parse(readFileSync(args.from, 'utf8'))
  if (j.seed !== seed) throw new Error(`${args.from} is for seed ${j.seed}, not ${seed}`)
  const rec = Buffer.from(j.replayB64url, 'base64url')
  const words = []
  for (let o = 0; o < rec.length; o += 2) words.push(rec[o] | rec[o + 1] << 8)
  const s = create(seed, MAXT)
  const at = []
  for (let i = 0; i < words.length; i++) {
    const before = s.contacts
    advance(s, words[i] & 0x7fff, Boolean(words[i] & 0x8000))
    if (i === 0 || s.contacts > before) {
      const node = { packed: pack(s), parent: null, inputs: words.slice(0, i + 1) }
      const sc = scoreState(clone(s), ctx)
      at.push(s.ticks)
      if (!sc) continue
      if (sc.win !== undefined) { tryWin(node, sc.words, sc.win); continue }
      Object.assign(node, sc, { rank: rankOf(sc.score, sc.balls, sc.broken, ctx), jit: Math.random() })
      insert(node)
    }
  }
  probeBest = Math.max(probeBest, takeProbe())
  console.log(`seed ${seed}: local search from ${args.from} (${words.length} ticks), roots after the serve and contacts at ticks ${at.join(', ')}; ${thetas.length} angles, beam ${BEAM}, ${WORKERS} workers`)
} else {
// ---- roots: every distinct serve position
  const seenX = new Set()
  // delay=N: also serve after 1..N ticks of easing toward sx (fractional serve positions, N ticks slower)
  for (let dly = 0; dly <= Number(args.delay ?? 0); dly++) for (let sx = 0; sx <= W; sx += SERVE_STEP) {
    const s = create(seed, MAXT)
    for (let k = 0; k < dly; k++) advance(s, sx, false)
    advance(s, sx, true)
    const key = dly + ':' + s.paddleX.toFixed(6)
    if (seenX.has(key)) continue
    seenX.add(key)
    const node = { packed: pack(s), parent: null, inputs: [...new Array(dly).fill(sx), sx | 0x8000] }
    const sc = scoreState(s, ctx)
    if (!sc) continue
    if (sc.win !== undefined) { tryWin(node, sc.words, sc.win); continue }
    Object.assign(node, sc, { rank: rankOf(sc.score, sc.balls, sc.broken, ctx), jit: Math.random() })
    insert(node)
  }
  probeBest = Math.max(probeBest, takeProbe())
  console.log(`seed ${seed}: ${seenX.size} serve roots, ${thetas.length} angles, beam ${BEAM}, ${WORKERS} workers`)
}

// ---- main loop
let t = 0, expanded = 0, born = 0, late = 0, lastLog = 0
while (t < Math.min(ctx.bestWin, MAXT)) {
  if (Date.now() - t0 > TIME) { console.log('time limit'); break }
  const batch = []
  const tEnd = t + WINDOW
  for (; t < tEnd && t < ctx.bestWin; t++) {
    const B = buckets[t]
    if (!B) continue
    buckets[t] = null
    B.sort(cmp)
    const keys = new Set()
    let kept = 0
    for (const n of B) {
      if (kept >= BEAM || n.rank < ctx.runMax - ctx.slack) break
      const s = n.packed // dedupe on hits + main ball state (packed offsets 39..42 = ball x,y,vx,vy)
      const key = `${n.score}|${Math.round(s[39] * 4)}|${Math.round(s[40] * 4)}|${Math.round(s[41])}|${Math.round(s[42])}`
      if (keys.has(key)) continue
      keys.add(key)
      batch.push(n)
      kept++
    }
    if (kept) ctx.runMax = Math.max(ctx.runMax, B[0].rank)
  }
  if (!batch.length) continue
  const results = await runJobs(batch)
  expanded += batch.length
  for (const r of results) {
    const parent = batch[r.id]
    if (r.probe > probeBest) probeBest = r.probe
    for (const w of r.wins) tryWin(parent, w.words, w.tick)
    for (const c of r.children) {
      if (c.key >= ctx.bestWin) continue
      born++
      const node = { packed: c.packed, parent, inputs: c.inputs, key: c.key, score: c.score, balls: c.balls, rank: c.rank, jit: Math.random() }
      if (node.key < t) { late++; node.key = t }
      insert(node)
    }
  }
  if (Date.now() - lastLog > 4000) {
    lastLog = Date.now()
    console.log(`t=${t} rank@best=${ctx.runMax.toFixed(0)}${ctx.target ? ` hits@${ctx.target}=${probeBest}/30` : ""} expanded=${expanded} children=${born} late=${late} wins=${wins} best=${ctx.bestWin <= MAXT ? ctx.bestWin : '-'} (${elapsed()})`)
  }
}
for (const w of pool) w.terminate()
if (ctx.target) console.log(`most hits reached by tick ${ctx.target}: ${probeBest}/30`)
console.log('DONE', bestRec ? { ticks: ctx.bestWin, seconds: Math.floor(ctx.bestWin * 1000 / 60) / 1000 } : 'NO WIN', `verifyFail=${verifyFail}`, elapsed())
