import { randomUUID } from 'node:crypto'
import { optimizeRunner } from './runner-bot.mjs'
import { optimizeBreakout } from './breakout-bot.mjs'

const endpoint = process.env.ARCADE_URL
const token = process.env.ARCADE_BOT_TOKEN
const headers = { 'X-Ranked-Bot-Token': token }

const game = process.argv[2] || 'runner'
const name = process.argv[3] || 'Volutus'
const r = await fetch(endpoint + '?game=' + game, { headers })
console.log('CHALLENGE status', r.status)
const ch = await r.json()
console.log('CHALLENGE json:', JSON.stringify(ch))
console.log('keys:', Object.keys(ch), 'typeof challenge:', typeof ch.challenge)

const best = game === 'breakout' ? optimizeBreakout(ch.seed) : optimizeRunner(ch.seed)
const replay = Buffer.from(best.recording).toString('base64url')

const body = { game, challenge: ch.challenge, submissionId: randomUUID(), displayName: name, replay }
console.log('BODY keys:', Object.keys(body), 'replay len', replay.length)

const res = await fetch(endpoint, {
  method: 'POST',
  headers: { ...headers, 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})
console.log('SUBMIT status', res.status, res.statusText)
console.log('SUBMIT headers:')
for (const [k, v] of res.headers) console.log('  ', k, '=', v)
const text = await res.text()
console.log('SUBMIT body raw:', JSON.stringify(text))
