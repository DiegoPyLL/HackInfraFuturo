// Best achievable win ticks across several seeds, to show how much the finish
// time depends on the (per-account) seed.
import { playPro } from './breakout-pro.mjs'
const W = 1440
const seeds = [2106907977, 1, 2, 7, 42, 1000, 123456, 999999, 2147480000, 55555, 314159, 271828]
for (const seed of seeds) {
  let best = Infinity, bsx = -1
  for (let sx = 40; sx <= W - 40; sx += 4) {
    for (const aim of [0.8, 1.0]) {
      const r = playPro(seed, { serveX: sx, aim, chase: false })
      if (r.won && r.ticks < best) { best = r.ticks; bsx = sx }
    }
  }
  const ms = Math.floor(best * 1000 / 60)
  console.log(`seed ${seed}: best ${best} ticks = ${(ms/1000).toFixed(3)}s (serveX ${bsx})`)
}
