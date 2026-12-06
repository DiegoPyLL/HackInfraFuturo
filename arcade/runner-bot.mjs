// Runner bot: survives as long as possible to maximize score.
// Reactive controller (full jump aligned to obstacle center; duck under air letters),
// with a small parameter search per seed, verified against the kit replay function.
import {
  createRankedRunner,
  replayRankedRunner,
  appendRankedRunnerFrame,
  RANKED_RUNNER_MAX_TICKS,
} from './kit/extracted/runner-ranked.ts'

const STAR_X = 0.16 * 1440
const STAR_HEIGHT = 0.11 * 900
const SCALE = STAR_HEIGHT / 50
const LETTER_SIZE = 0.92 * STAR_HEIGHT / 0.722
const HALF_WIDTH = (50 / (1 + Math.cos(Math.PI / 5))) * SCALE * 0.55
const STEP = 1 / 60
const TIME_TO_APEX = 0.33 // seconds, JUMP/GRAVITY

// One play-through with the reactive controller. Returns inputs + outcome.
export function playRunner(seed, p = {}) {
  const jumpLead = p.jumpLead ?? 0.33 // s before center to start the jump
  const duckLead = p.duckLead ?? 0.33 // s before center to start ducking
  const duckTail = p.duckTail ?? 0.05 // s after passing to keep ducking

  const g = createRankedRunner(seed)
  const rec = []
  let lastDistance = 0
  let speed = 900
  const inputs = []

  for (let t = 0; t < RANKED_RUNNER_MAX_TICKS; t++) {
    const star = g.star
    const obstacles = g.obstacles

    let jump = false
    let duck = false

    // nearest obstacle still ahead of / overlapping the star
    let bestGround = null
    let bestGroundCenter = Infinity
    let needDuck = false
    for (const o of obstacles) {
      const [left, right] = o.glyph
      const margin = (left + right) * LETTER_SIZE * 0.14
      const Lx = o.x - left * LETTER_SIZE + margin
      const Rx = o.x + right * LETTER_SIZE - margin
      if (Rx <= STAR_X - HALF_WIDTH - 2) continue // already passed
      const center = (Lx + Rx) / 2
      if (o.air) {
        // duck window around the air letter
        const dt = (center - STAR_X) / speed
        if (dt <= duckLead && Rx > STAR_X - HALF_WIDTH - 2) needDuck = true
      } else {
        if (center < bestGroundCenter) {
          bestGroundCenter = center
          bestGround = { Lx, Rx, center }
        }
      }
    }

    // decide jump for nearest ground obstacle, aligning apex with its center
    if (bestGround && !star.inAir) {
      const dtCenter = (bestGround.center - STAR_X) / speed
      const dtStart = (bestGround.Lx - (STAR_X + HALF_WIDTH)) / speed
      if (dtCenter <= jumpLead && dtCenter > -TIME_TO_APEX) jump = true
      else if (dtStart <= 0.05 && dtStart > -0.2) jump = true // late safety jump
    }

    if (needDuck && !star.inAir) duck = true
    if (t === 0) jump = true // the recording must start with a jump
    const held = jump || star.inAir // full jump height: hold from the launch frame on

    const input = { jump, held, duck }
    inputs.push(input)
    appendRankedRunnerFrame(rec, input)
    g.advance(input)

    const d = g.distance
    const traveled = d - lastDistance
    if (traveled > 0) speed = traveled / STEP
    lastDistance = d

    if (g.finished) break
  }

  return {
    recording: Uint8Array.from(rec),
    score: g.score,
    ticks: g.ticks,
    crashed: Boolean(g.hit),
    reachedMax: g.ticks >= RANKED_RUNNER_MAX_TICKS,
  }
}

// Try several parameter sets against the fixed seed; keep the best verified replay.
export function optimizeRunner(seed, { quiet = true } = {}) {
  const leads = [0.33, 0.30, 0.36, 0.28, 0.38, 0.26, 0.40, 0.24, 0.42, 0.22]
  const ducks = [0.33, 0.28, 0.40, 0.22]
  let best = null
  for (const jumpLead of leads) {
    for (const duckLead of ducks) {
      const r = playRunner(seed, { jumpLead, duckLead })
      const verified = replayRankedRunner(seed, r.recording)
      if (verified == null) continue // invalid replay, skip
      r.verified = verified
      if (!best || r.ticks > best.ticks || (r.ticks === best.ticks && verified > best.verified)) {
        best = { ...r, jumpLead, duckLead }
      }
      if (!quiet) console.log(`  jl=${jumpLead} dl=${duckLead} -> ticks=${r.ticks} score=${r.score} verified=${verified} reachedMax=${r.reachedMax}`)
      if (r.reachedMax) return best // perfect run, stop early
    }
  }
  return best
}

// CLI: node runner-bot.mjs [seed|test]
if (import.meta.url === `file://${process.argv[1].replace(/\\/g, '/')}` || process.argv[1].endsWith('runner-bot.mjs')) {
  const arg = process.argv[2]
  if (arg === 'test') {
    const seeds = Array.from({ length: 30 }, (_, i) => 1000 + i * 7919)
    let full = 0, sum = 0
    for (const s of seeds) {
      const b = optimizeRunner(s)
      if (b.reachedMax) full++
      sum += b.ticks
      console.log(`seed ${s}: ticks=${b.ticks} score=${b.verified} reachedMax=${b.reachedMax} (jl=${b.jumpLead} dl=${b.duckLead})`)
    }
    console.log(`\nreached max ${full}/${seeds.length}, avg ticks ${(sum / seeds.length).toFixed(0)} / ${RANKED_RUNNER_MAX_TICKS}`)
  } else {
    const seed = Number(arg ?? 12345)
    const b = optimizeRunner(seed, { quiet: false })
    console.log('BEST', { ticks: b.ticks, score: b.verified, reachedMax: b.reachedMax, bytes: b.recording.length })
  }
}
