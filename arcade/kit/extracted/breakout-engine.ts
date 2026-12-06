import { breakoutRandom, COURT_HEIGHT as H, COURT_WIDTH as W } from './breakout-court.ts'

export const BREAKOUT_HZ = 60
export const BREAKOUT_STEP = 1 / BREAKOUT_HZ
export const BREAKOUT_LIVES = 3

// Collision dimensions in the mark's units, pinned independently of canvas and fonts.
const STAR_RADIUS = 27.639320225002102
const PAD_TOP = 3.48125
const PAD_BOTTOM = 9.95625
const PAD_HALF = 35
const WIDE_HALF = 52
const SLOW = 0.62
const GAP = 0.07
const BASE_SPEED = 0.78 * H
const RESERVE_TICKS = BREAKOUT_HZ / 2

export const BREAKOUT_PADDLE = { k: (0.105 * W) / 70, y: H - 0.06 * H - PAD_BOTTOM * (0.105 * W) / 70 }
export const BREAKOUT_BALL_SCALE = (0.034 * W) / (2 * STAR_RADIUS)
export const BREAKOUT_CAPSULE_RADIUS = 18

// Geist Pixel Circle at weight 500. Each row contains advance, left ink and right ink.
const GLYPHS: Record<string, readonly [number, number, number]> = {
  H: [0.684, -0.076, 0.608], A: [0.608, -0.038, 0.570], C: [0.684, -0.038, 0.646],
  K: [0.608, -0.076, 0.570], I: [0.228, -0.076, 0.152], N: [0.646, -0.076, 0.570],
  F: [0.570, -0.076, 0.532], R: [0.646, -0.076, 0.570], U: [0.684, -0.076, 0.608],
  T: [0.608, -0.038, 0.570], O: [0.684, -0.038, 0.646],
}
const ASCENT = 0.722
const ROWS = ['HACK', 'INFRA', 'FUTURO']

export type BreakoutPower = 'wide' | 'multi' | 'slow' | 'life'
export type BreakoutBall = { x: number; y: number; vx: number; vy: number; spin: number; rot: number }
export type BreakoutBrick = { ch: string; row: number; x: number; base: number; size: number; left: number; right: number; hits: number }
type Block = { x: number; y: number; vx: number; vy: number; size: number; alive: boolean; back: number; bob: number; pop: number }
type Capsule = { x: number; y: number; vy: number; kind: BreakoutPower; t: number }

export type BreakoutEvent =
  | { kind: 'brick'; index: number; ball: BreakoutBall }
  | { kind: 'block' | 'lost'; x: number; y: number }
  | { kind: 'paddle' }
  | { kind: 'power'; capsule: Capsule }

const clamp = (x: number, min: number, max: number) => Math.min(max, Math.max(min, x))
const timeForTicks = (ticks: number) => Math.floor(ticks * 1000 / BREAKOUT_HZ)
// Native trig and hypot can differ across JS engines. Tiny differences compound after paddle bounces.
const length = (x: number, y: number) => Math.sqrt(x * x + y * y)

function sin(angle: number) {
  const turn = 2 * Math.PI
  let x = angle % turn
  if (x > Math.PI) x -= turn
  else if (x < -Math.PI) x += turn
  if (x > Math.PI / 2) x = Math.PI - x
  else if (x < -Math.PI / 2) x = -Math.PI - x
  const xx = x * x
  // Taylor coefficients through x^15 evaluated on [-pi/2, pi/2].
  let factor = 1 / 6227020800 - xx / 1307674368000
  factor = -1 / 39916800 + xx * factor
  factor = 1 / 362880 + xx * factor
  factor = -1 / 5040 + xx * factor
  factor = 1 / 120 + xx * factor
  factor = -1 / 6 + xx * factor
  return x * (1 + xx * factor)
}

const cos = (angle: number) => sin(angle + Math.PI / 2)

const WIDTHS = ROWS.map((letters) => [...letters].reduce((sum, ch) => sum + GLYPHS[ch][0], 0) + GAP * (letters.length - 1))
const SIZE = Math.min(0.7 * W / Math.max(...WIDTHS), 0.135 * H, 160)
const FIRST_BASE = 0.12 * H + ASCENT * SIZE
const BLOCK_TOP = FIRST_BASE + 2 * SIZE * 1.14 + 0.05 * H
const BLOCK_BOTTOM = BREAKOUT_PADDLE.y - 0.2 * H
const BALL_RADIUS = STAR_RADIUS * BREAKOUT_BALL_SCALE * 0.78
const PAD_Y = BREAKOUT_PADDLE.y + PAD_TOP * BREAKOUT_PADDLE.k
const PAD_DEPTH = (PAD_BOTTOM - PAD_TOP) * BREAKOUT_PADDLE.k
const READY_Y = PAD_Y - (50 - STAR_RADIUS) * BREAKOUT_BALL_SCALE - 1

export function createBreakout(seed: number, { maxTicks = Infinity, event }: {
  maxTicks?: number
  event?: (event: BreakoutEvent) => void
} = {}) {
  const random = breakoutRandom(seed)
  const rowShift = [0, 0, 0]
  const rowAmp = [0, 0, 0]
  const room = WIDTHS.map((_, row) => {
    const last = ROWS[row].at(-1)!
    const width = WIDTHS[row] - GLYPHS[last][0] + GLYPHS[last][2] + GLYPHS[ROWS[row][0]][1]
    return Math.max(0, Math.min((W - width * SIZE) / 2 - 12, 0.12 * W))
  })
  const bricks: BreakoutBrick[] = ROWS.flatMap((letters, row) => {
    let x = (W - WIDTHS[row] * SIZE) / 2
    const base = FIRST_BASE + row * SIZE * 1.14
    return [...letters].map((ch) => {
      const [advance, left, right] = GLYPHS[ch]
      const brick = { ch, row, x, base, size: SIZE, left: x - left * SIZE, right: x + right * SIZE, hits: 0 }
      x += (advance + GAP) * SIZE
      return brick
    })
  })

  const ball: BreakoutBall = { x: W / 2, y: READY_Y, vx: 0, vy: 0, spin: 0, rot: 0 }
  const extras: BreakoutBall[] = []
  const blocks: Block[] = []
  const capsules: Capsule[] = []
  let phase: 'ready' | 'play' | 'won' | 'over' = 'ready'
  let ticks = 0
  let cooldown = 0
  let broken = 0
  let lives = BREAKOUT_LIVES
  let speed = BASE_SPEED
  let paddleX = W / 2
  let paddleHalf = PAD_HALF
  let sway = 0
  let wide = 0
  let slow = 0

  const speedMultiplier = () => slow > 0 ? SLOW : 1
  const scaleBalls = (factor: number) => {
    for (const star of [ball, ...extras]) {
      star.vx *= factor
      star.vy *= factor
    }
  }

  function clearEffects() {
    extras.length = 0
    capsules.length = 0
    if (slow > 0) scaleBalls(1 / SLOW)
    wide = slow = 0
  }

  function placeBlock(block: Block) {
    block.x = block.size + random() * (W - 2 * block.size)
    block.y = BLOCK_TOP + block.size / 2 + random() * Math.max(0, BLOCK_BOTTOM - BLOCK_TOP - block.size)
    block.vx = (random() < 0.5 ? -1 : 1) * (70 + random() * 70)
    block.vy = (random() - 0.5) * 40
    block.alive = true
    block.pop = 1
  }

  function launch() {
    const angle = (random() < 0.5 ? -1 : 1) * (14 + random() * 20) * Math.PI / 180
    ball.vx = sin(angle) * speed
    ball.vy = -cos(angle) * speed
    ball.spin = ball.vx * 0.9
    for (let index = blocks.length; index < 2; index++) {
      const block = { x: 0, y: 0, vx: 0, vy: 0, size: 44, alive: true, back: 0, bob: index * 2, pop: 0 }
      placeBlock(block)
      blocks.push(block)
    }
    phase = 'play'
  }

  function lose() {
    event?.({ kind: 'lost', x: ball.x, y: ball.y })
    clearEffects()
    lives--
    phase = lives > 0 ? 'ready' : 'over'
    cooldown = RESERVE_TICKS
    ball.vx = ball.vy = ball.spin = ball.rot = 0
    ball.x = paddleX
    ball.y = READY_Y
  }

  function hit(brick: BreakoutBrick, index: number, star: BreakoutBall) {
    brick.hits++
    event?.({ kind: 'brick', index, ball: star })
    if (brick.hits < 2) return
    broken++
    speed = Math.min(BASE_SPEED * 1.6, speed * 1.03)
    const factor = speed * speedMultiplier() / (length(star.vx, star.vy) || 1)
    star.vx *= factor
    star.vy *= factor
    if (broken === bricks.length) {
      phase = 'won'
      clearEffects()
      blocks.length = 0
    }
  }

  function bounce(star: BreakoutBall, left: number, top: number, right: number, bottom: number) {
    const nearX = clamp(star.x, left, right)
    const nearY = clamp(star.y, top, bottom)
    let nx = star.x - nearX
    let ny = star.y - nearY
    const distance = length(nx, ny)
    if (distance >= BALL_RADIUS) return false
    if (distance < 1e-6) {
      nx = -star.vx
      ny = -star.vy
    }
    const normal = length(nx, ny) || 1
    nx /= normal
    ny /= normal
    const dot = star.vx * nx + star.vy * ny
    if (dot < 0) {
      star.vx -= 2 * dot * nx
      star.vy -= 2 * dot * ny
    }
    star.x = nearX + nx * BALL_RADIUS
    star.y = nearY + ny * BALL_RADIUS
    return true
  }

  function stepBall(star: BreakoutBall): boolean {
    const steps = Math.max(1, Math.ceil(length(star.vx, star.vy) * BREAKOUT_STEP / (BALL_RADIUS * 0.4)))
    const step = BREAKOUT_STEP / steps
    for (let substep = 0; substep < steps; substep++) {
      star.x += star.vx * step
      star.y += star.vy * step
      if (star.x < BALL_RADIUS) {
        star.x = BALL_RADIUS
        star.vx = Math.abs(star.vx)
      } else if (star.x > W - BALL_RADIUS) {
        star.x = W - BALL_RADIUS
        star.vx = -Math.abs(star.vx)
      }
      if (star.y < BALL_RADIUS) {
        star.y = BALL_RADIUS
        star.vy = Math.abs(star.vy)
      }
      const half = paddleHalf * BREAKOUT_PADDLE.k
      if (star.vy > 0 && star.y + BALL_RADIUS >= PAD_Y && star.y - BALL_RADIUS < PAD_Y + PAD_DEPTH &&
          Math.abs(star.x - paddleX) <= half + BALL_RADIUS * 0.5) {
        const off = clamp((star.x - paddleX) / half, -1, 1)
        const angle = off * 62 * Math.PI / 180
        star.vx = sin(angle) * speed * speedMultiplier()
        star.vy = -cos(angle) * speed * speedMultiplier()
        star.y = PAD_Y - BALL_RADIUS
        star.spin += off * 500
        event?.({ kind: 'paddle' })
      }
      for (const block of blocks) {
        const half = block.size / 2
        if (!block.alive || !bounce(star, block.x - half, block.y - half, block.x + half, block.y + half)) continue
        block.alive = false
        block.back = 4 + random() * 4
        const pick = random()
        const kind = pick < 0.32 ? 'wide' : pick < 0.62 ? 'multi' : pick < 0.86 ? 'slow' : 'life'
        capsules.push({ x: block.x, y: block.y, vy: -60, kind, t: 0 })
        event?.({ kind: 'block', x: block.x, y: block.y })
        break
      }
      for (let index = 0; index < bricks.length; index++) {
        const brick = bricks[index]
        const shift = rowShift[brick.row]
        if (brick.hits === 2 || !bounce(star, brick.left + shift, brick.base - ASCENT * SIZE, brick.right + shift, brick.base)) continue
        hit(brick, index, star)
        break
      }
      if (phase !== 'play') return false
      if (star.y - BALL_RADIUS > H) return true
    }
    return false
  }

  function applyPower(capsule: Capsule) {
    event?.({ kind: 'power', capsule })
    switch (capsule.kind) {
      case 'wide':
        wide = 10
        break
      case 'slow':
        if (slow <= 0) scaleBalls(SLOW)
        slow = 8
        break
      case 'life':
        lives = Math.min(lives + 1, 5)
        break
      case 'multi': {
        for (const turn of [-24, 24]) {
          if (extras.length >= 6) break
          const angle = turn * Math.PI / 180
          extras.push({
            ...ball,
            vx: ball.vx * cos(angle) - ball.vy * sin(angle),
            vy: ball.vx * sin(angle) + ball.vy * cos(angle),
          })
        }
        break
      }
    }
  }

  function moveEffects() {
    const dt = BREAKOUT_STEP
    sway += dt
    for (let row = 1; row < ROWS.length; row++) {
      const target = broken * 3 > row * bricks.length ? room[row] : 0
      rowAmp[row] += (target - rowAmp[row]) * dt * 0.8
      rowShift[row] = rowAmp[row] * sin(sway * (row === 1 ? 1.1 : 0.85) + (row === 1 ? 0 : Math.PI))
    }
    for (const block of blocks) {
      block.bob += dt
      block.pop = Math.max(0, block.pop - dt * 3)
      if (!block.alive) {
        block.back -= dt
        if (block.back <= 0) placeBlock(block)
        continue
      }
      block.x += block.vx * dt
      block.y += block.vy * dt
      const half = block.size / 2
      if (block.x < half || block.x > W - half) block.vx = -block.vx
      if (block.y < BLOCK_TOP + half || block.y > BLOCK_BOTTOM - half) block.vy = -block.vy
      block.x = clamp(block.x, half, W - half)
    }
    const radius = BREAKOUT_CAPSULE_RADIUS
    for (let index = capsules.length - 1; index >= 0; index--) {
      const capsule = capsules[index]
      capsule.t += dt
      capsule.vy = Math.min(240, capsule.vy + 320 * dt)
      capsule.y += capsule.vy * dt
      if (capsule.y + radius >= PAD_Y && capsule.y - radius <= PAD_Y + PAD_DEPTH &&
          Math.abs(capsule.x - paddleX) <= paddleHalf * BREAKOUT_PADDLE.k + radius) {
        capsules.splice(index, 1)
        applyPower(capsule)
      } else if (capsule.y - radius > H) capsules.splice(index, 1)
    }
    wide = Math.max(0, wide - dt)
    if (slow > 0) {
      slow = Math.max(0, slow - dt)
      if (slow === 0) scaleBalls(1 / SLOW)
    }
    for (const star of extras) rotate(star)
  }

  function rotate(star: BreakoutBall) {
    star.spin += (star.vx * 0.9 - star.spin) * BREAKOUT_STEP * 2
    star.rot += star.spin * BREAKOUT_STEP
  }

  function advance(target: number, serve: boolean) {
    if (phase === 'won' || phase === 'over' || (serve && (phase !== 'ready' || cooldown > 0))) return false

    paddleHalf += ((wide > 0 ? WIDE_HALF : PAD_HALF) - paddleHalf) * BREAKOUT_STEP * 10
    const edge = paddleHalf * BREAKOUT_PADDLE.k + 8
    const destination = clamp(target, edge, W - edge)
    // A player can set up anywhere before the first serve. Capture that position in the first frame.
    if (serve && ticks === 0) paddleX = destination
    else paddleX += (destination - paddleX) * BREAKOUT_STEP * 22

    if (phase === 'ready') {
      ball.x = paddleX
      ball.y = READY_Y
      if (serve) launch()
      else if (cooldown > 0) cooldown--
    }
    if (phase === 'play' || ticks > 0) ticks++
    if (phase === 'play') {
      for (let index = extras.length - 1; index >= 0; index--) {
        if (stepBall(extras[index])) extras.splice(index, 1)
        if (phase !== 'play') break
      }
      if (phase === 'play' && stepBall(ball)) {
        const next = extras.pop()
        if (next) Object.assign(ball, next)
        else lose()
      }
      if (phase === 'play') {
        moveEffects()
        rotate(ball)
      }
    }
    if (ticks >= maxTicks && broken < bricks.length) phase = 'over'
    return true
  }

  return {
    advance, ball, extras, bricks, blocks, capsules, rowShift,
    get phase() { return phase },
    get ticks() { return ticks },
    get ms() { return timeForTicks(ticks) },
    get lives() { return lives },
    get paddleX() { return paddleX },
    get paddleHalf() { return paddleHalf },
    get canServe() { return phase === 'ready' && cooldown === 0 },
    get wide() { return wide },
    get slow() { return slow },
  }
}
