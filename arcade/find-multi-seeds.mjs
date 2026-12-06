// Find seeds whose first capsule (first block hit after the serve) is 'multi'.
import { create, advance } from './engine-fork.mjs'
export function capsuleKinds(seed, n = 4) {
  const s = create(seed, 18000)
  advance(s, 720, true)
  let st = s.rng
  const rnd = () => { st ^= st << 13; st ^= st >>> 17; st ^= st << 5; return (st >>> 0) / 0x1_0000_0000 }
  const out = []
  for (let i = 0; i < n; i++) { rnd(); const p = rnd(); out.push(p < 0.32 ? 'wide' : p < 0.62 ? 'multi' : p < 0.86 ? 'slow' : 'life') }
  return out
}
if (process.argv[1] && process.argv[1].endsWith('find-multi-seeds.mjs')) {
  const found = []
  for (let seed = 1; found.length < 8 && seed < 100000; seed += 7919) {
    const k = capsuleKinds(seed)
    if (k[0] === 'multi') found.push({ seed, kinds: k.join(',') })
  }
  console.log(JSON.stringify(found, null, 1))
}
