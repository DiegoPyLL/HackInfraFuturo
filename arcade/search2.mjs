// Exhaustive few-contact search: tune the serve and the first 2 return offsets
// (later contacts return vertically). Fast wins come from few paddle trips.
import { playSeq } from './breakout-fast.mjs'
import { replayRankedBreakout } from './kit/extracted/breakout-ranked.ts'

const W = 1440
const seed = Number(process.argv[2] ?? 2106907977)
const grid = []
for (let o = -1; o <= 1.0001; o += 0.1) grid.push(Math.round(o * 100) / 100)

// coarse serve ranking with vertical returns
const scored = []
for (let sx = 24; sx <= W - 24; sx += 2) {
  const r = playSeq(seed, sx, [], 0)
  scored.push({ sx, s: r.won ? 1e9 - r.ticks : r.broken * 1e6 - r.ticks })
}
scored.sort((a, b) => b.s - a.s)
const serves = scored.slice(0, 40).map((x) => x.sx)

let best = null, n = 0
const t0 = Date.now()
for (const sx of serves) {
  for (const a of grid) {
    for (const b of grid) {
      const r = playSeq(seed, sx, [a, b], 0); n++
      if (r.won && (!best || r.ticks < best.ticks)) {
        const v = replayRankedBreakout(seed, r.recording)
        if (v != null) { best = { ...r, verified: v, sx, offs: [a, b] }; console.log(`  new best ticks=${r.ticks} ms=${v} sx=${sx} offs=[${a},${b}]`) }
      }
    }
  }
}
console.log(`evals ${n} in ${((Date.now() - t0) / 1000).toFixed(1)}s`)
console.log('BEST', best ? { ticks: best.ticks, ms: best.verified, sx: best.sx, offs: best.offs } : 'NO WIN')
