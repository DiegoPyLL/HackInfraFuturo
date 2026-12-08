import { create, advance } from './engine-fork.mjs'

const seed = 79191
const sx = 192

const s = create(seed, 18000)
advance(s, sx, true)

console.log('Serve:', sx)
console.log('Initial ball:', s.ball.x, s.ball.y, s.ball.vx, s.ball.vy)

for (let t = 1; t < 500; t++) {
  if (s.phase !== 'play') break
  
  // Simple AI: follow the ball
  const target = Math.max(0, Math.min(1440, Math.round(s.ball.x)))
  advance(s, target, false)
  
  if (s.ticks % 10 === 0 || s.extras.length > 0) {
    console.log(`t=${s.ticks} ball=(${s.ball.x.toFixed(0)},${s.ball.y.toFixed(0)}) v=(${s.ball.vx.toFixed(1)},${s.ball.vy.toFixed(1)}) extras=${s.extras.length} broken=${s.broken} capsules=${s.capsules.length}`)
  }
  
  if (s.extras.length > 0) {
    console.log('  MULTI ACTIVATED!')
    // Print extra balls
    for (let i = 0; i < s.extras.length; i++) {
      const e = s.extras[i]
      console.log(`  extra[${i}]=(${e.x.toFixed(0)},${e.y.toFixed(0)}) v=(${e.vx.toFixed(1)},${e.vy.toFixed(1)})`)
    }
  }
}
console.log('Final:', s.phase, s.ticks, s.broken, s.lives)