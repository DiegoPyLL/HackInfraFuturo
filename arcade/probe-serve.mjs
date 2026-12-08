// Probe serve angles and first block hits for a seed
import { create, advance } from './engine-fork.mjs'

const seed = 79191

for (let sx = 24; sx <= 1416; sx += 24) {
  const s = create(seed, 18000)
  advance(s, sx, true)
  
  // Track first trip until ball returns to paddle or is lost
  let firstTripTicks = 0
  let hitBlock = false
  let blockKind = null
  let maxHeight = 0
  
  for (let t = 1; t < 500; t++) {
    if (s.phase !== 'play') break
    advance(s, 0, false) // park paddle at left
    if (s.ball.y < maxHeight) maxHeight = s.ball.y
    if (s.blocks.some(b => !b.alive && b.back > 0)) {
      hitBlock = true
      // Find which block was hit
      for (const b of s.blocks) {
        if (!b.alive && b.back > 0) {
          // The capsule kind is determined when block breaks
          // We can't easily know without event callback, but we can check capsules
        }
      }
    }
    if (s.capsules.length > 0) {
      for (const c of s.capsules) {
        if (c.t > 0) { // capsule has been spawned
          blockKind = c.kind
        }
      }
    }
    if (s.ball.vy > 0 && s.ball.y > 800) { // ball returning to paddle area
      firstTripTicks = t
      break
    }
    if (s.lost > 0) break
  }
  
  console.log(`sx=${sx.toString().padStart(4)} trip=${firstTripTicks.toString().padStart(3)} maxH=${maxHeight.toFixed(0)} block=${hitBlock} kind=${blockKind}`)
}