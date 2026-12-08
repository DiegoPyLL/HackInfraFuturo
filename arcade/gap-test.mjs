// Hypothesis test: a ball placed in a gap (between rows, or above the top row)
// moving shallowly — how many brick hits per tick does it produce?
import { create, advance, CONST } from './engine-fork.mjs'
const { SIZE, ASCENT, BALL_RADIUS } = CONST
const FIRST_BASE = 0.12 * 900 + ASCENT * SIZE
const base = (r) => FIRST_BASE + r * SIZE * 1.14
const gaps = {
  'ceiling/HACK': (BALL_RADIUS + (base(0) - ASCENT * SIZE - BALL_RADIUS)) / 2,
  'HACK/INFRA': (base(0) + base(1) - ASCENT * SIZE) / 2,
  'INFRA/FUTURO': (base(1) + base(2) - ASCENT * SIZE) / 2,
}
const s0 = create(2106907977, 18000)
const xs = s0.bricks.map((b) => [b.ch, Math.round(b.left), Math.round(b.right), b.row])
console.log('SIZE', SIZE.toFixed(1), 'ball r', BALL_RADIUS.toFixed(1), 'gap centers', Object.fromEntries(Object.entries(gaps).map(([k, v]) => [k, v.toFixed(1)])))
console.log('bricks', JSON.stringify(xs))
for (const [name, y] of Object.entries(gaps)) {
  for (const deg of [75, 62, 50, 35]) {
    for (const side of [1, -1]) for (const up of [1, -1]) {
      const s = create(2106907977, 18000)
      advance(s, 720, true) // start play
      const sp = s.speed, a = deg * Math.PI / 180
      s.ball.x = side > 0 ? 920 : 525; s.ball.y = y
      s.ball.vx = -side * Math.sin(a) * sp; s.ball.vy = Math.cos(a) * sp * up
      s.blocks.length = 0
      const h0 = s.bricks.reduce((t, b) => t + b.hits, 0)
      let n = 0
      for (; n < 150 && s.phase === 'play' && s.ball.y < 700; n++) advance(s, s.ball.x, false)
      const h = s.bricks.reduce((t, b) => t + Math.min(2, b.hits), 0) - h0
      console.log(`${name.padEnd(13)} ${deg}° ${side > 0 ? 'R' : 'L'} ${up > 0 ? 'down' : 'up  '}: ${h} hits in ${n} ticks, broken=${s.broken}`)
    }
  }
}
