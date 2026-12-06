// Replays a saved TAS replay with the official engine and prints a timeline:
// serve, paddle contacts, brick hits, capsules, ball count.
// usage: node tas-analyze.mjs replays/tas-<seed>.json
import { readFileSync } from 'node:fs'
import { createBreakout } from './kit/extracted/breakout-engine.ts'

const j = JSON.parse(readFileSync(process.argv[2], 'utf8'))
const rec = Buffer.from(j.replayB64url, 'base64url')
const log = []
let tick = 0
const g = createBreakout(j.seed, {
  maxTicks: 18000,
  event: (e) => {
    if (e.kind === 'brick') log.push(`${tick}:hit(${g.bricks[e.index].ch}${g.bricks[e.index].row}${g.bricks[e.index].hits === 2 ? 'x' : ''})`)
    else if (e.kind === 'paddle') log.push(`${tick}:PADDLE`)
    else if (e.kind === 'power') log.push(`${tick}:CATCH-${e.capsule.kind}`)
    else if (e.kind === 'block') log.push(`${tick}:block`)
    else if (e.kind === 'lost') log.push(`${tick}:LOST`)
  },
})
for (let o = 0; o < rec.length; o += 2) {
  const w = rec[o] | rec[o + 1] << 8
  tick = o / 2 + 1
  g.advance(w & 0x7fff, Boolean(w & 0x8000))
  if (o === 0) log.push(`serve x=${w & 0x7fff}`)
}
console.log(`seed ${j.seed}: ${g.phase} at tick ${g.ticks} (${g.ms} ms), extras at end ${g.extras.length}`)
console.log(log.join('  '))
