import { createRankedRunner, RANKED_RUNNER_MAX_TICKS } from './kit/extracted/runner-ranked.ts'

const STAR_X = 0.16 * 1440
const STAR_HEIGHT = 0.11 * 900
const LETTER_SIZE = 0.92 * STAR_HEIGHT / 0.722
const HALF_WIDTH = (50 / (1 + Math.cos(Math.PI / 5))) * (STAR_HEIGHT / 50) * 0.55
const STEP = 1 / 60

const g = createRankedRunner(1000)
let last = 0, speed = 900
for (let t = 0; t < 200; t++) {
  // simple controller: jump when nearest ground center within 0.33s
  const star = g.star
  let best = null
  for (const o of g.obstacles) {
    const [left, right] = o.glyph
    const margin = (left + right) * LETTER_SIZE * 0.14
    const Lx = o.x - left * LETTER_SIZE + margin
    const Rx = o.x + right * LETTER_SIZE - margin
    if (Rx <= STAR_X - HALF_WIDTH - 2) continue
    const center = (Lx + Rx) / 2
    if (!o.air && (!best || center < best.center)) best = { center, Lx, Rx }
  }
  let jump = t === 0
  if (best && !star.inAir) {
    const dtC = (best.center - STAR_X) / speed
    if (dtC <= 0.33 && dtC > -0.33) jump = true
  }
  const held = star.inAir
  if (t >= 115 && t <= 145) {
    console.log(`t=${t} y=${star.y.toFixed(0)} air=${star.inAir} speed=${speed.toFixed(0)} obs=${g.obstacles.length} best=${best ? best.center.toFixed(0) : '-'} jump=${jump}`)
  }
  g.advance({ jump, held, duck: false })
  const d = g.distance; const tr = d - last; if (tr > 0) speed = tr / STEP; last = d
  if (g.finished) { console.log('FINISHED at tick', g.ticks, 'hit?', Boolean(g.hit)); break }
}
