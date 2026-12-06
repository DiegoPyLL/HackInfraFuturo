// Submit a saved breakout replay: re-fetch today's challenge, make sure the seed
// matches the replay's seed, verify locally with the official replay function,
// then POST it once.  usage: node submit-file.mjs <replay.json> <displayName>
import { readFileSync } from 'node:fs'
import { getChallenge, submit } from './client.mjs'
import { replayRankedBreakout } from './kit/extracted/breakout-ranked.ts'

const [file, name] = process.argv.slice(2)
const j = JSON.parse(readFileSync(file, 'utf8'))
const recording = Buffer.from(j.replayB64url, 'base64url')
const ch = await getChallenge('breakout')
if (ch.seed !== j.seed) throw new Error(`seed changed: challenge ${ch.seed} vs replay ${j.seed} — re-run the search`)
const ms = replayRankedBreakout(ch.seed, new Uint8Array(recording))
if (ms == null) throw new Error('replay does not verify locally')
console.log(`verified locally: ${ms} ms (${(ms / 1000).toFixed(3)} s). Submitting as "${name}"...`)
const r = await submit('breakout', ch.challenge, new Uint8Array(recording), name)
console.log('HTTP', r.status, JSON.stringify(r.body))
