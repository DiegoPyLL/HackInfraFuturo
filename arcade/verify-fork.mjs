// Tick-by-tick equality check: official engine vs engine-fork.mjs.
import { createBreakout } from './kit/extracted/breakout-engine.ts'
import { create, advance, clone } from './engine-fork.mjs'

function mulberry(a) { return () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296 } }

let bad = 0, checked = 0
for (const seed of [2106907977, 1, 42, 1000, 314159, 271828, 987654321]) {
  for (let trial = 0; trial < 6; trial++) {
    const rnd = mulberry(seed ^ (trial * 7919))
    const o = createBreakout(seed, { maxTicks: 18000 })
    let f = create(seed, 18000)
    let target = Math.floor(rnd() * 1441)
    for (let t = 0; t < 18000; t++) {
      // mixed policy: follow the ball with random offsets, re-serve when possible
      const serve = t === 0 || (o.canServe && rnd() < 0.3)
      if (t > 0) target = Math.max(0, Math.min(1440, Math.round(o.ball.x + (rnd() - 0.5) * 200)))
      const a = o.advance(target, serve)
      const b = advance(f, target, serve)
      if (t % 50 === 7) f = clone(f) // also exercise clone()
      checked++
      const same = a === b && o.phase === f.phase && o.ticks === f.ticks && o.ball.x === f.ball.x && o.ball.y === f.ball.y &&
        o.ball.vx === f.ball.vx && o.paddleX === f.paddleX && o.extras.length === f.extras.length && o.lives === f.lives &&
        o.bricks.every((br, i) => br.hits === f.bricks[i].hits) && o.capsules.length === f.capsules.length
      if (!same) { bad++; console.log(`MISMATCH seed=${seed} trial=${trial} tick=${t}`, { o: [o.phase, o.ball.x, o.ball.y], f: [f.phase, f.ball.x, f.ball.y] }); break }
      if (o.phase === 'won' || o.phase === 'over') break
    }
  }
}
console.log(bad === 0 ? `FORK OK — identical on ${checked} ticks` : `FORK BROKEN — ${bad} mismatches`)
