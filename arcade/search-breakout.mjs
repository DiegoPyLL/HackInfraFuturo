// Explore how fast breakout can be won on a fixed seed by sweeping the serve
// position and a couple of catch/aim policies. Pure local, no network.
import { playBreakout } from './breakout-bot.mjs'
import { replayRankedBreakout } from './kit/extracted/breakout-ranked.ts'

const seed = Number(process.argv[2] ?? 2106907977)
const W = 1440
const results = []

for (let serveX = 30; serveX <= W - 30; serveX += 2) {
  for (const aim of [0, 0.3, 0.6, 0.9]) {
    const r = playBreakout(seed, { serveX, aim })
    if (r.won) results.push({ serveX, aim, ticks: r.ticks, ms: r.ms })
  }
}

results.sort((a, b) => a.ticks - b.ticks)
console.log(`seed ${seed}: ${results.length} winning (serveX,aim) combos`)
console.log('TOP 15 fastest:')
for (const r of results.slice(0, 15)) console.log(`  ticks=${r.ticks} ms=${r.ms} serveX=${r.serveX} aim=${r.aim}`)
if (results[0]) {
  // verify the fastest
  const best = results[0]
  const rr = playBreakout(seed, { serveX: best.serveX, aim: best.aim })
  const v = replayRankedBreakout(seed, rr.recording)
  console.log('fastest verified ms =', v, '(ticks', rr.ticks, ')')
}
