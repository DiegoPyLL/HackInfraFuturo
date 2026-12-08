// Upper bound on what a single shot from the paddle can do: for every paddle x
// and return angle, launch the ball (no blocks, paddle out of the way) and
// count brick hits after 100/150/200 ticks.
import { create, advance, CONST } from './engine-fork.mjs'
const { PAD_Y, BALL_RADIUS } = CONST
const results = []
for (let x = 100; x <= 1340; x += 2) {
  for (let i = 0; i <= 200; i++) {
    const off = -1 + i * 0.01
    const s = create(2106907977, 18000)
    advance(s, 720, true)
    s.blocks.length = 0
    const a = off * 62 * Math.PI / 180
    s.ball.x = x; s.ball.y = PAD_Y - BALL_RADIUS
    s.ball.vx = Math.sin(a) * s.speed; s.ball.vy = -Math.cos(a) * s.speed
    const park = x < 720 ? 1440 : 0
    const h = {}
    for (let t = 1; t <= 200; t++) {
      advance(s, park, false)
      if (s.phase !== 'play') break
      if (t === 100 || t === 150 || t === 200) h[t] = s.bricks.reduce((n, b) => n + Math.min(2, b.hits), 0)
    }
    results.push({ x, off: Math.round(off * 100) / 100, h100: h[100] ?? -1, h150: h[150] ?? -1, h200: h[200] ?? -1, won: s.phase === 'won', ticks: s.ticks })
  }
}
for (const k of ['h100', 'h150', 'h200']) {
  results.sort((a, b) => b[k] - a[k])
  console.log(`best ${k}:`, JSON.stringify(results.slice(0, 3)))
}
const wins = results.filter((r) => r.won).sort((a, b) => a.ticks - b.ticks)
console.log('single-shot full clears:', wins.length, wins.slice(0, 5))
