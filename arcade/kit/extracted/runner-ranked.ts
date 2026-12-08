import { makeRng, nextChunk, RUNNER_KNOBS } from './runner-course.ts'

export const RANKED_RUNNER_VERSION = 1
export const RANKED_RUNNER_STEP = 1 / 60
export const RANKED_RUNNER_MAX_TICKS = 60 * 60 * 20
export const RANKED_RUNNER_WIDTH = 1440
export const RANKED_RUNNER_HEIGHT = 900

type Glyph = readonly [left: number, right: number, ascent: number]
type Obstacle = { char: string; glyph: Glyph; x: number; base: number; lift: number; air: boolean; bob: number; amp: number; bobSpeed: number }
export type RankedControls = { jump: boolean; held: boolean; duck: boolean }

const NAME = 'HackInfraFuturo'
// Collision metrics for Geist Pixel Circle at weight 500, normalized to 1px.
// The ranked layout uses these same values on every device.
const GLYPHS: Record<string, Glyph> = {
  H: [-0.076, 0.608, 0.722], a: [-0.076, 0.532, 0.532], c: [-0.038, 0.494, 0.532],
  k: [-0.076, 0.494, 0.722], I: [-0.076, 0.152, 0.722], n: [-0.076, 0.494, 0.532],
  f: [-0.038, 0.342, 0.722], r: [-0.076, 0.418, 0.532], F: [-0.076, 0.532, 0.722],
  u: [-0.076, 0.456, 0.532], t: [-0.038, 0.342, 0.646], o: [-0.038, 0.494, 0.532],
}
const BASE_SPEED = 900
const STAR_HEIGHT = 0.11 * RANKED_RUNNER_HEIGHT
const SCALE = STAR_HEIGHT / 50
const FEET = Math.round(0.62 * RANKED_RUNNER_HEIGHT)
const STAR_X = 0.16 * RANKED_RUNNER_WIDTH
const HALF_WIDTH = (50 / (1 + Math.cos(Math.PI / 5))) * SCALE * 0.55
const LETTER_SIZE = 0.92 * STAR_HEIGHT / GLYPHS.H[2]
const APEX = 2.3 * STAR_HEIGHT
const AIR_TIME = 0.66
const JUMP = 4 * APEX / AIR_TIME
const GRAVITY = 8 * APEX / (AIR_TIME * AIR_TIME)
const STEP = RANKED_RUNNER_STEP

export function createRankedRunner(seed: number) {
  const random = makeRng(seed)
  const star = { x: STAR_X, y: FEET, vy: 0, inAir: false, duck: 0 }
  const obstacles: Obstacle[] = []
  let ticks = 0
  let speed = BASE_SPEED
  let score = 0
  let gap = RANKED_RUNNER_WIDTH * RUNNER_KNOBS.firstGap
  let next = 0
  let finished = false
  let distance = 0
  let hit: Obstacle | undefined

  function spawn() {
    const glyph = (i: number) => GLYPHS[NAME[(next + i) % NAME.length]]
    const chunk = nextChunk({
      score, speed, airTime: AIR_TIME, apex: APEX, starW: 2 * HALF_WIDTH,
      letterW: (i) => (glyph(i)[0] + glyph(i)[1] + 0.04) * LETTER_SIZE,
      letterH: (i) => glyph(i)[2] * LETTER_SIZE,
    }, random)
    let ground: Obstacle | undefined
    for (const piece of chunk.pieces) {
      const char = NAME[next++ % NAME.length]
      const metrics = GLYPHS[char]
      const air = piece.level === 'air'
      const lift = piece.level === 'stack' && ground ? ground.lift + ground.glyph[2] * LETTER_SIZE / SCALE + 1 : 0
      const obstacle: Obstacle = {
        char, glyph: metrics, x: RANKED_RUNNER_WIDTH + 20 + piece.at + metrics[0] * LETTER_SIZE,
        base: air ? FEET - 0.68 * STAR_HEIGHT : FEET - lift * SCALE,
        lift, air, bob: random() * 6, amp: piece.bob, bobSpeed: piece.bobSpeed,
      }
      obstacles.push(obstacle)
      if (piece.level === 'ground') ground = obstacle
    }
    gap = chunk.length
  }

  function advance(input: RankedControls) {
    if (finished) return
    ticks++
    if (input.jump && !star.inAir) {
      star.inAir = true
      star.vy = -JUMP
    }
    speed = Math.min(BASE_SPEED * 3.2, speed + BASE_SPEED * 0.045 * STEP)
    score += STEP * 10 * (speed / BASE_SPEED)

    if (star.inAir) {
      const gravity = GRAVITY * (input.duck && star.vy > -JUMP * 0.2 ? 2.6 : 1)
      if (!input.held && star.vy < -JUMP * 0.45) star.vy = -JUMP * 0.45
      star.vy += gravity * STEP
      star.y += star.vy * STEP
      if (star.y >= FEET) {
        star.y = FEET
        star.vy = 0
        star.inAir = false
      }
    }

    const traveled = speed * STEP
    distance += traveled
    for (let i = obstacles.length - 1; i >= 0; i--) {
      const obstacle = obstacles[i]
      obstacle.x -= traveled
      if (obstacle.x + obstacle.glyph[1] * LETTER_SIZE <= -40) obstacles.splice(i, 1)
    }
    gap -= traveled
    if (gap <= 0) spawn()

    const starHeight = STAR_HEIGHT * (1 - 0.4 * star.duck)
    for (const obstacle of obstacles) {
      const [left, right, ascent] = obstacle.glyph
      const margin = (left + right) * LETTER_SIZE * 0.14
      const bob = obstacle.air ? Math.sin(obstacle.bob) * obstacle.amp * SCALE : 0
      if (
        obstacle.x - left * LETTER_SIZE + margin < STAR_X + HALF_WIDTH &&
        obstacle.x + right * LETTER_SIZE - margin > STAR_X - HALF_WIDTH &&
        obstacle.base - ascent * LETTER_SIZE * 0.92 + bob < star.y - starHeight * 0.08 &&
        obstacle.base + bob > star.y - starHeight * 0.85
      ) {
        hit = obstacle
        finished = true
        break
      }
      if (obstacle.air) obstacle.bob += STEP * obstacle.bobSpeed
    }
    star.duck += (Number(input.duck) - star.duck) * STEP * 18
    if (ticks === RANKED_RUNNER_MAX_TICKS) finished = true
  }

  return {
    advance,
    star,
    obstacles,
    letterSize: LETTER_SIZE,
    feet: FEET,
    scale: SCALE,
    get distance() { return distance },
    get hit() { return hit },
    get finished() { return finished },
    get ticks() { return ticks },
    get score() { return Math.floor(score) },
  }
}

// Each group encodes a 16-bit little-endian frame count and a 3-bit input mask.
export function replayRankedRunner(seed: number, recording: Uint8Array): number | null {
  if (recording.length === 0 || recording.length % 3 !== 0) return null
  const game = createRankedRunner(seed)
  for (let offset = 0; offset < recording.length; offset += 3) {
    const count = recording[offset] | recording[offset + 1] << 8
    const mask = recording[offset + 2]
    if (!count || mask > 7 || (offset === 0 && !(mask & 1))) return null
    if (game.ticks + count > RANKED_RUNNER_MAX_TICKS) return null
    for (let tick = 0; tick < count; tick++) {
      if (game.finished) return null
      game.advance({ jump: tick === 0 && Boolean(mask & 1), held: Boolean(mask & 2), duck: Boolean(mask & 4) })
    }
  }
  return game.finished ? game.score : null
}

export function appendRankedRunnerFrame(recording: number[], { jump, held, duck }: RankedControls) {
  const heldMask = Number(held) * 2 + Number(duck) * 4
  const i = recording.length - 3
  if (!jump && i >= 0 && (recording[i + 2] & 6) === heldMask) {
    const frames = (recording[i] | recording[i + 1] << 8) + 1
    if (frames <= 65_535) {
      recording[i] = frames & 255
      recording[i + 1] = frames >> 8
      return
    }
  }
  recording.push(1, 0, heldMask | Number(jump))
}
