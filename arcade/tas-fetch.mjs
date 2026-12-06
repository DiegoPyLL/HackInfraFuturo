// Fetch today's Breakout challenge (GET only: seed + rules version) and save it,
// so tas-breakout.mjs can search offline against the real seed. Submits nothing.
// Needs ARCADE_URL and ARCADE_BOT_TOKEN in the environment.
//   node tas-fetch.mjs            -> prints the seed and the command to run
import { writeFileSync, mkdirSync } from 'node:fs'
import { getChallenge } from './client.mjs'
import { RANKED_BREAKOUT_VERSION } from './kit/extracted/breakout-ranked.ts'

const ch = await getChallenge('breakout')
mkdirSync(new URL('./replays/', import.meta.url), { recursive: true })
writeFileSync(new URL('./replays/challenge-breakout.json', import.meta.url),
  JSON.stringify({ seed: ch.seed, version: ch.version, fetchedAt: new Date().toISOString() }, null, 2))
console.log(`seed=${ch.seed} version=${ch.version} (kit version ${RANKED_BREAKOUT_VERSION})`)
if (ch.version !== RANKED_BREAKOUT_VERSION) console.log('WARNING: the server rules version differs from the kit; re-download the kit before trusting local results.')
console.log(`next: node tas-breakout.mjs seed=${ch.seed} beam=600 window=2 tstep=0.25 per=250 brk=2 slack=16 time=600`)
