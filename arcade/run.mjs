// Orchestrator: fetch the daily challenge, optimize a replay, verify it locally,
// and (only when asked) submit it.
//
//   node run.mjs dry [runner|breakout|both]     fetch + optimize + save, NO submit
//   node run.mjs submit <runner|breakout> [name] optimize + submit for real
//
// Needs ARCADE_URL and ARCADE_BOT_TOKEN in the environment.
import { writeFileSync, mkdirSync } from 'node:fs'
import { optimizeRunner } from './runner-bot.mjs'
import { optimizeBreakout } from './breakout-bot.mjs'
import { getChallenge, submit } from './client.mjs'

const OUTDIR = new URL('./replays/', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1')
mkdirSync(OUTDIR, { recursive: true })

function optimize(game, seed) {
  const best = game === 'runner' ? optimizeRunner(seed) : optimizeBreakout(seed)
  if (!best) throw new Error(`No valid replay found for ${game}`)
  return best
}

function describe(game, best) {
  if (game === 'runner') return `score ${best.verified} (ticks ${best.ticks}/${72000}, reachedMax=${best.reachedMax})`
  return `WIN in ${best.ms} ms (ticks ${best.ticks}/${18000})`
}

async function prepare(game) {
  const ch = await getChallenge(game)
  console.log(`[${game}] challenge fetched: seed=${ch.seed} version=${ch.version}`)
  const best = optimize(game, ch.seed)
  console.log(`[${game}] best replay: ${describe(game, best)} — ${best.recording.length} bytes`)
  // persist so a submit can reuse the exact bytes if needed
  writeFileSync(OUTDIR + `${game}.json`, JSON.stringify({
    game, challenge: ch.challenge, seed: ch.seed, version: ch.version,
    replayB64url: Buffer.from(best.recording).toString('base64url'),
    summary: describe(game, best),
  }, null, 2))
  return { ch, best }
}

const mode = process.argv[2]
const gameArg = process.argv[3]
const name = process.argv[4] || 'bot'

if (mode === 'dry') {
  const games = gameArg === 'both' || !gameArg ? ['runner', 'breakout'] : [gameArg]
  for (const game of games) await prepare(game)
  console.log('\nDRY RUN complete. Nothing was submitted. Replays saved in', OUTDIR)
} else if (mode === 'submit') {
  if (gameArg !== 'runner' && gameArg !== 'breakout') throw new Error('usage: node run.mjs submit <runner|breakout> [displayName]')
  const { ch, best } = await prepare(gameArg)
  console.log(`[${gameArg}] SUBMITTING as "${name}" ...`)
  const r = await submit(gameArg, ch.challenge, best.recording, name)
  console.log(`[${gameArg}] HTTP ${r.status}`, r.retryAfter ? `(Retry-After ${r.retryAfter})` : '', '\n', JSON.stringify(r.body, null, 2))
} else {
  console.log('usage:\n  node run.mjs dry [runner|breakout|both]\n  node run.mjs submit <runner|breakout> [displayName]')
}
