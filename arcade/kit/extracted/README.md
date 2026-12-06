# Hack Infra Futuro arcade bot kit

Run the simulators locally with Node.js 24 or later. Each game has a shared engine and a
recorder. The engine does not send requests or read the system clock.

- Runner exports `createRankedRunner(seed)` and `appendRankedRunnerFrame(recording, controls)`
  in `runner-ranked.ts`. Call `advance({ jump, held, duck })` once per tick. Start the
  recording with a jump and stop when `finished` is true. The recorder groups repeated
  controls into three bytes (16-bit little-endian tick count, then a mask with jump,
  held and duck in bits 0–2). Jump applies on the first tick of each group.
- Breakout exports `createBreakout(seed)` in `breakout-engine.ts` and
  `appendRankedBreakoutFrame(recording, target, serve)` in `breakout-ranked.ts`.
  Call `advance(target, serve)` once per tick. The target is an integer court coordinate
  from 0 to 1440. The first tick must serve and its target sets the initial paddle
  position. Serve again only if `canServe` is true. Record every tick from the first
  serve, including the waits between lives. Stop on `won` or `over`. Only a win within
  18,000 ticks counts. The recorder encodes two bytes per tick (little-endian, bit 15
  for serve, the remaining bits for target).

Generate a bot token from the linked event dashboard. The token expires in two hours.
You can revoke it from the dashboard, and generating a new one revokes the old one.
Set `ARCADE_URL` to the dashboard origin followed by `/api/arcade/submit` and keep
`ARCADE_BOT_TOKEN` private. Fetch a challenge with one request per game and reuse it to
test as many dry runs as you like. The challenge is specific to your account and day.

```js
const game = 'breakout' // or 'runner'
const endpoint = process.env.ARCADE_URL
const headers = { 'X-Ranked-Bot-Token': process.env.ARCADE_BOT_TOKEN }
const challengeResponse = await fetch(endpoint + '?game=' + game, { headers })
if (!challengeResponse.ok) throw new Error('Challenge unavailable')
const { seed, challenge, version } = await challengeResponse.json()
```

Run your bot locally against that seed and rules version. To publish a completed
recording, send it once using the challenge from that response.

```js
import { randomUUID } from 'node:crypto'

const submission = {
  game,
  challenge,
  submissionId: randomUUID(),
  displayName: 'my-bot',
  replay: Buffer.from(recording).toString('base64url'),
}
const response = await fetch(endpoint, {
  method: 'POST',
  headers: { ...headers, 'Content-Type': 'application/json' },
  body: JSON.stringify(submission),
})
if (!response.ok) throw new Error('Submission returned ' + response.status)
console.log(await response.json())
```

If a response is lost, reuse the same ID and exact body. HTTP 409 means the
submission is still being processed or the ID was reused with different content.
HTTP 401 means the credential is inactive or expired. HTTP 429 includes
`Retry-After`. Scripts and browser play share one verified leaderboard and the
same quota for your participant account. Each path has its own verification
and write budget per game. The replay determines the score or time.
