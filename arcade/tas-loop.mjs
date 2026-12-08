// Unattended TAS loop (plain Node, no AI): runs tas-breakout.mjs again and again
// with varied settings, keeps a results table and the best replay per seed.
// Every run only looks for wins faster than the current best (target mode).
// Stop it with Ctrl+C.
//
//   node tas-loop.mjs seed=<seed> [parallel=1] [runtime=1200] [runs=0]
//                     [submit=<displayName>]
//
//   seed      default: replays/challenge-breakout.json (written by tas-fetch.mjs)
//   parallel  searches at the same time; the CPU threads are split between them
//   runtime   seconds per search
//   runs      stop after this many searches (0 = never)
//   submit    also submit each improvement once (REAL attempt). Needs ARCADE_URL
//             and ARCADE_BOT_TOKEN; stops submitting on HTTP 401 or a new seed.
//   first     index of the preset to start with (default 0)
//   local     every Nth search is a local search around the best line (default 2:
//             alternate; 0 = never). It keeps the serve and early contacts of the best
//             replay and re-decides the later ones with a fine angle grid.
//   beam/tstep/per/brk/slack/rate/workers override the rotating presets (fresh searches).
//   lbeam/ltstep/lper tune the local searches (default 100 / 0.02 / 1500).
//
// Output (replays/ is git-ignored):
//   replays/tas-results.csv            one row per search
//   replays/tas-best-<seed>.json       best verified replay (submit-file.mjs format)
//   replays/tas-submitted-<seed>.json  last replay submitted by this loop
//   replays/loop/                      per-search logs and replays
import { spawn } from 'node:child_process'
import { cpus } from 'node:os'
import { fileURLToPath } from 'node:url'
import { randomUUID } from 'node:crypto'
import { readFileSync, writeFileSync, existsSync, appendFileSync, mkdirSync, readdirSync, createWriteStream } from 'node:fs'
import { replayRankedBreakout } from './kit/extracted/breakout-ranked.ts'

const here = new URL('./', import.meta.url)
const at = (p) => new URL(p, here)
const args = Object.fromEntries(process.argv.slice(2).map((a) => a.split('=')))

const seed = Number(args.seed ?? JSON.parse(readFileSync(at('replays/challenge-breakout.json'), 'utf8')).seed)
const PARALLEL = Math.max(1, Number(args.parallel ?? 1))
const RUNTIME = Number(args.runtime ?? 1200)
const MAX_RUNS = Number(args.runs ?? 0)
const SUBMIT = args.submit ?? ''
const FIRST = Number(args.first ?? 0)          // preset to start the rotation with
const WORKERS = Number(args.workers ?? Math.max(1, Math.floor((cpus().length - 1) / PARALLEL)))

// Settings that worked on a single-ball seed; the loop rotates through them.
// The angle grid is re-randomised per node, so repeating a preset still explores new lines.
const PRESETS = [
  { beam: 1500, tstep: 0.25, per: 400, brk: 2, slack: 16, rate: 0.25 },
  { beam: 1000, tstep: 0.2, per: 400, brk: 2.5, slack: 16, rate: 0.25 },
  { beam: 1200, tstep: 0.25, per: 300, brk: 1.5, slack: 16, rate: 0.25 },
  { beam: 800, tstep: 0.15, per: 500, brk: 2, slack: 18, rate: 0.25 },
  { beam: 1500, tstep: 0.25, per: 400, brk: 2, slack: 16, rate: 0.3 },
  { beam: 1000, tstep: 0.25, per: 400, brk: 3, slack: 20, rate: 0.2 },
]
const OVERRIDES = Object.fromEntries(['beam', 'tstep', 'per', 'brk', 'slack', 'rate'].filter((k) => k in args).map((k) => [k, Number(args[k])]))
// Local search around the best line: what took seed 3462220754 from 340 to 314 ticks.
const LOCAL_EVERY = Number(args.local ?? 2)
const LOCAL = { tstep: Number(args.ltstep ?? 0.02), beam: Number(args.lbeam ?? 100), per: Number(args.lper ?? 1500), brk: 2, slack: 16, rate: 0.25 }
let freshSinceLocal = Math.max(0, LOCAL_EVERY - 1) // the first search is local when a best already exists
let freshNo = 0

mkdirSync(at('replays/loop/'), { recursive: true })
const CSV = at('replays/tas-results.csv')
const BEST = at(`replays/tas-best-${seed}.json`)
const SUBMITTED = at(`replays/tas-submitted-${seed}.json`)
const CSV_HEADER = 'finished_at,seed,run,beam,tstep,per,brk,slack,rate,target,runtime_s,ticks,ms,improved,submitted,mode'
if (!existsSync(CSV)) appendFileSync(CSV, CSV_HEADER + '\n')
else {
  // older tables had no mode column: add it (their searches were all fresh)
  const lines = readFileSync(CSV, 'utf8').trimEnd().split(/\r?\n/)
  if (!lines[0].endsWith(',mode')) writeFileSync(CSV, [CSV_HEADER, ...lines.slice(1).map((l) => l + ',fresh')].join('\n') + '\n')
}

const stamp = () => new Date().toLocaleTimeString('es-CL', { hour12: false })
const log = (...m) => console.log(`[${stamp()}]`, ...m)

// A saved replay counts only if the official replay function accepts it for this seed.
function verifiedFile(url) {
  try {
    const j = JSON.parse(readFileSync(url, 'utf8'))
    if (j.seed !== seed) return null
    const recording = new Uint8Array(Buffer.from(j.replayB64url, 'base64url'))
    const ms = replayRankedBreakout(seed, recording)
    return ms == null ? null : { ticks: recording.length / 2, ms, recording }
  } catch { return null }
}

// Best so far: any verified replay for this seed already in replays/ (or replays/loop/).
let best = null
for (const dir of ['replays/', 'replays/loop/']) {
  for (const f of readdirSync(at(dir))) {
    if (!f.endsWith('.json') || !f.includes(String(seed))) continue
    const r = verifiedFile(at(dir + f))
    if (r && (!best || r.ticks < best.ticks)) best = { ...r, file: dir + f }
  }
}
let lastSubmitted = existsSync(SUBMITTED) ? JSON.parse(readFileSync(SUBMITTED, 'utf8')) : null
let submitOff = !SUBMIT
// ms -> { id, challenge }: a retry must reuse the same id AND the exact body (kit README)
const pending = new Map()
const RETRIES = 3

log(`seed ${seed}: best so far ${best ? `${best.ticks} ticks = ${(best.ms / 1000).toFixed(3)} s (${best.file})` : 'none'}`)
log(`${PARALLEL} search(es) at a time, ${WORKERS} threads each, ${RUNTIME}s per search` +
  (SUBMIT ? `, submitting improvements as "${SUBMIT}"` : ', no submissions'))

async function submitBest(attempt = 0) {
  if (submitOff || !best) return 'no'
  if (lastSubmitted && best.ms >= lastSubmitted.ms) return 'no'
  const retry = (why, seconds) => {
    if (attempt >= RETRIES) { log(`${why}: giving up after ${RETRIES} retries (submit-file.mjs can send it later)`); return }
    log(`${why}: retrying the same submission in ${seconds}s`)
    setTimeout(() => submitBest(attempt + 1), seconds * 1000)
  }
  try {
    const { getChallenge, submit } = await import('./client.mjs')
    let p = pending.get(best.ms)
    if (!p) {
      const ch = await getChallenge('breakout')
      if (ch.seed !== seed) { log(`the server seed is now ${ch.seed} (new day?): submissions off`); submitOff = true; return 'seed-changed' }
      p = { id: randomUUID(), challenge: ch.challenge }
      pending.set(best.ms, p)
    }
    const r = await submit('breakout', p.challenge, best.recording, SUBMIT, p.id)
    log(`SUBMIT ${(best.ms / 1000).toFixed(3)} s as "${SUBMIT}" -> HTTP ${r.status} ${JSON.stringify(r.body)}`)
    if (r.ok) {
      lastSubmitted = { ms: best.ms, ticks: best.ticks, at: new Date().toISOString(), response: r.body }
      writeFileSync(SUBMITTED, JSON.stringify(lastSubmitted, null, 2))
      return 'yes'
    }
    if (r.status === 401) { log('token expired or revoked: submissions off (the search goes on)'); submitOff = true }
    if (r.status === 429) retry('rate limited (HTTP 429)', Number(r.retryAfter ?? 30) + 1)
    if (r.status === 409) retry('HTTP 409 (still being processed)', 15)
    return `http-${r.status}`
  } catch (e) {
    retry(`submit failed (${e.message})`, 15)
    return 'error'
  }
}

let runNo = 0
const children = new Set()
function runOnce() {
  const n = ++runNo
  const local = Boolean(best) && LOCAL_EVERY > 0 && freshSinceLocal >= LOCAL_EVERY - 1
  if (local) freshSinceLocal = 0
  else freshSinceLocal++
  const preset = local ? { ...LOCAL } : { ...PRESETS[(FIRST + freshNo++) % PRESETS.length], ...OVERRIDES }
  const from = local ? best.file : null
  const target = best ? best.ticks - 1 : 0
  const tag = `${seed}-${new Date().toISOString().replace(/[:.]/g, '-')}-r${n}`
  const out = `replays/loop/${tag}.json`
  const argv = ['tas-breakout.mjs', `seed=${seed}`, `window=1`, `time=${RUNTIME}`, `workers=${WORKERS}`, `out=${out}`,
    ...Object.entries(preset).map(([k, v]) => `${k}=${v}`), ...(target ? [`target=${target}`] : []), ...(from ? [`from=${from}`] : [])]
  log(`run ${n} start (${local ? `local around ${from}` : 'fresh'}): ${Object.entries(preset).map(([k, v]) => `${k}=${v}`).join(' ')}${target ? ` target<=${target}` : ''}`)
  const logFile = createWriteStream(at(`replays/loop/${tag}.log`))
  const child = spawn(process.execPath, argv, { cwd: fileURLToPath(here), stdio: ['ignore', 'pipe', 'pipe'] })
  children.add(child)
  child.stdout.on('data', (d) => {
    logFile.write(d)
    for (const line of String(d).split('\n')) if (line.includes('NEW BEST')) log(`run ${n}:${line.replace('  NEW BEST', ' found')}`)
  })
  child.stderr.on('data', (d) => logFile.write(d))
  return new Promise((resolve) => child.on('exit', async () => {
    children.delete(child)
    logFile.end()
    const r = existsSync(at(out)) ? verifiedFile(at(out)) : null
    const improved = Boolean(r && (!best || r.ticks < best.ticks))
    if (improved) {
      best = { ...r, file: out }
      writeFileSync(BEST, JSON.stringify({ seed, ticks: r.ticks, ms: r.ms, replayB64url: Buffer.from(r.recording).toString('base64url'), from: out }, null, 2))
    }
    const submitted = improved ? await submitBest() : 'no'
    appendFileSync(CSV, [new Date().toISOString(), seed, n, preset.beam, preset.tstep, preset.per, preset.brk, preset.slack,
      preset.rate, target || '', RUNTIME, r ? r.ticks : '', r ? r.ms : '', improved ? 'yes' : 'no', submitted, local ? 'local' : 'fresh'].join(',') + '\n')
    log(`run ${n} end: ${r ? `${r.ticks} ticks = ${(r.ms / 1000).toFixed(3)} s` : 'no faster win'}` +
      `${improved ? '  ** NEW BEST **' : ''} | best ${best ? `${best.ticks} ticks = ${(best.ms / 1000).toFixed(3)} s` : '-'}`)
    resolve()
  }))
}

process.on('SIGINT', () => {
  log('stopping...')
  for (const c of children) c.kill()
  process.exit(0)
})

await Promise.all(Array.from({ length: PARALLEL }, async () => {
  while (MAX_RUNS === 0 || runNo < MAX_RUNS) await runOnce()
}))
log(`done: ${runNo} searches, best ${best ? `${best.ticks} ticks = ${(best.ms / 1000).toFixed(3)} s` : 'none'}`)
