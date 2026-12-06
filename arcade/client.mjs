// Talks to the arcade server: fetch the daily challenge and submit a replay.
// Credentials come from the environment (never hard-code the token):
//   ARCADE_URL        = https://platform.hackinfrafuturo.cl/api/arcade/submit
//   ARCADE_BOT_TOKEN  = <token generated from the dashboard, valid 2h>
import { randomUUID } from 'node:crypto'

export function endpoint() {
  const e = process.env.ARCADE_URL
  if (!e) throw new Error('Set ARCADE_URL to <origin>/api/arcade/submit')
  return e
}

function headers() {
  const token = process.env.ARCADE_BOT_TOKEN
  if (!token) throw new Error('Set ARCADE_BOT_TOKEN (generate it on the dashboard)')
  return { 'X-Ranked-Bot-Token': token }
}

export async function getChallenge(game) {
  const res = await fetch(endpoint() + '?game=' + game, { headers: headers() })
  if (!res.ok) throw new Error(`Challenge unavailable for ${game}: HTTP ${res.status} ${await res.text().catch(() => '')}`)
  return res.json() // { seed, challenge, version }
}

export async function submit(game, challenge, recording, displayName, submissionId = randomUUID()) {
  const body = {
    game,
    challenge,
    submissionId,
    displayName,
    replay: Buffer.from(recording).toString('base64url'),
  }
  const res = await fetch(endpoint(), {
    method: 'POST',
    headers: { ...headers(), 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  const text = await res.text()
  let json
  try { json = JSON.parse(text) } catch { json = text }
  return { ok: res.ok, status: res.status, retryAfter: res.headers.get('retry-after'), body: json, submissionId }
}
