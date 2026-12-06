// Which capsule kinds will the first block hits produce on this seed?
// After the first launch (angle + 2 block placements), each block hit draws
// two numbers: respawn delay and the kind. Ignores block respawns in between.
import { create, advance } from './engine-fork.mjs'
for (const seed of [Number(process.argv[2] ?? 2106907977)]) {
  const s = create(seed, 18000)
  advance(s, 720, true)
  const rnd = () => { let st = s.rng; st ^= st << 13; st ^= st >>> 17; st ^= st << 5; s.rng = st; return (st >>> 0) / 0x1_0000_0000 }
  const kinds = []
  for (let i = 0; i < 6; i++) {
    rnd() // back
    const pick = rnd()
    kinds.push(pick < 0.32 ? 'wide' : pick < 0.62 ? 'multi' : pick < 0.86 ? 'slow' : 'life')
  }
  console.log('seed', seed, 'launch vx', s.ball.vx.toFixed(1), 'vy', s.ball.vy.toFixed(1))
  console.log('blocks', s.blocks.map((b) => ({ x: Math.round(b.x), y: Math.round(b.y), vx: Math.round(b.vx), vy: Math.round(b.vy) })))
  console.log('first capsule kinds in order:', kinds.join(', '))
}
