// Diagnostic: for every serve position, play the serve trip with the paddle
// never touching the ball, and record how fast bricks fall and whether the ball
// gets above the letters (the "rattle" between ceiling and letter tops).
import { createBreakout } from './kit/extracted/breakout-engine.ts'

const W = 1440
const seed = Number(process.argv[2] ?? 2106907977)
const rows = []

for (let sx = 24; sx <= W - 24; sx += 1) {
  let paddle = 0
  const g = createBreakout(seed, { maxTicks: 18000, event: (e) => { if (e.kind === 'paddle') paddle++ } })
  g.advance(sx, true)
  let minY = Infinity, firstAbove = -1
  const tAt = {} // ticks when broken count first reached n
  let broken = 0
  // park the paddle on the side opposite the serve so it never meets the ball
  const park = sx < W / 2 ? W : 0
  for (let t = 1; t < 900; t++) {
    if (g.phase !== 'play') break
    g.advance(park, false)
    if (paddle > 0) break
    minY = Math.min(minY, g.ball.y)
    if (firstAbove < 0 && g.ball.y < 100) firstAbove = g.ticks
    let n = 0; for (const b of g.bricks) if (b.hits >= 2) n++
    if (n > broken) { for (let k = broken + 1; k <= n; k++) tAt[k] = g.ticks; broken = n }
  }
  rows.push({ sx, broken, t10: tAt[10] ?? null, t15: tAt[15] ?? null, firstAbove, minY: Math.round(minY), won: g.phase === 'won', ticks: g.ticks })
}

rows.sort((a, b) => b.broken - a.broken || (a.t15 ?? 1e9) - (b.t15 ?? 1e9) || (a.t10 ?? 1e9) - (b.t10 ?? 1e9))
console.log('seed', seed, '— top serve lines (pure serve, paddle never touches):')
for (const r of rows.slice(0, 15)) console.log(' ', JSON.stringify(r))
const above = rows.filter((r) => r.firstAbove >= 0).length
console.log(`serves that reach above the letters: ${above}/${rows.length}`)
