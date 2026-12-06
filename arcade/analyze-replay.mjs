// Replay a saved breakout replay in the fork and print a timeline: contacts,
// power-ups caught, hits over time, where the ball spends its time.
import { readFileSync } from 'node:fs'
import { create, advance } from './engine-fork.mjs'

const file = process.argv[2] ?? 'replays/breakout-beam.json'
const j = JSON.parse(readFileSync(file, 'utf8'))
const bytes = Buffer.from(j.replayB64url, 'base64url')
const s = create(j.seed, 18000)
let lastHits = 0, lastContacts = 0, slow = 0, extrasMax = 0
const events = []
let ticksSlow = 0, ticksAbove = 0, ticksLow = 0
for (let i = 0; i < bytes.length; i += 2) {
  const w = bytes[i] | bytes[i + 1] << 8
  const capsBefore = s.capsules.map((c) => c.kind)
  advance(s, w & 0x7fff, Boolean(w & 0x8000))
  const hits = s.bricks.reduce((a, b) => a + Math.min(2, b.hits), 0)
  if (s.contacts > lastContacts) { events.push(`t=${s.ticks} CONTACT #${s.contacts} hits=${hits}/30`); lastContacts = s.contacts }
  if (s.slowCaught > slow) { events.push(`t=${s.ticks} *** SLOW caught`); slow = s.slowCaught }
  if (s.extras.length > extrasMax) { events.push(`t=${s.ticks} multiball -> ${s.extras.length + 1} balls`); extrasMax = s.extras.length }
  if (s.slow > 0) ticksSlow++
  if (s.ball.y < 300) ticksAbove++; else if (s.ball.y > 600) ticksLow++
  lastHits = hits
}
console.log(events.join('\n'))
console.log({ phase: s.phase, ticks: s.ticks, contacts: s.contacts, slowCaught: s.slowCaught, ticksSlow, ticksBallHigh: ticksAbove, ticksBallLow: ticksLow })
