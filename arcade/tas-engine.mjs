// TAS engine: engine-fork.mjs plus a passive mode (no paddle, no capsule catch)
// that records when each ball reaches the paddle line, and stable ball ids for
// multi-ball. With passive off it behaves exactly like the official engine.
// Cloneable port of kit/extracted/breakout-engine.ts. Same arithmetic, same
// order of operations, but all state lives in one plain object so a search can
// snapshot it at a decision point and branch. verify-fork.mjs checks it against
// the official engine tick by tick.
const W = 1440, H = 900
const HZ = 60
const STEP = 1 / HZ
const LIVES = 3
const STAR_RADIUS = 27.639320225002102
const PAD_TOP = 3.48125
const PAD_BOTTOM = 9.95625
const PAD_HALF = 35
const WIDE_HALF = 52
const SLOW = 0.62
const GAP = 0.07
const BASE_SPEED = 0.78 * H
const RESERVE_TICKS = HZ / 2
const PADDLE = { k: (0.105 * W) / 70, y: H - 0.06 * H - PAD_BOTTOM * (0.105 * W) / 70 }
const BALL_SCALE = (0.034 * W) / (2 * STAR_RADIUS)
const CAPSULE_RADIUS = 18
const GLYPHS = {
  H: [0.684, -0.076, 0.608], A: [0.608, -0.038, 0.570], C: [0.684, -0.038, 0.646],
  K: [0.608, -0.076, 0.570], I: [0.228, -0.076, 0.152], N: [0.646, -0.076, 0.570],
  F: [0.570, -0.076, 0.532], R: [0.646, -0.076, 0.570], U: [0.684, -0.076, 0.608],
  T: [0.608, -0.038, 0.570], O: [0.684, -0.038, 0.646],
}
const ASCENT = 0.722
const ROWS = ['HACK', 'INFRA', 'FUTURO']
const clamp = (x, min, max) => Math.min(max, Math.max(min, x))
const timeForTicks = (ticks) => Math.floor(ticks * 1000 / HZ)
const length = (x, y) => Math.sqrt(x * x + y * y)
function sin(angle) {
  const turn = 2 * Math.PI
  let x = angle % turn
  if (x > Math.PI) x -= turn
  else if (x < -Math.PI) x += turn
  if (x > Math.PI / 2) x = Math.PI - x
  else if (x < -Math.PI / 2) x = -Math.PI - x
  const xx = x * x
  let factor = 1 / 6227020800 - xx / 1307674368000
  factor = -1 / 39916800 + xx * factor
  factor = 1 / 362880 + xx * factor
  factor = -1 / 5040 + xx * factor
  factor = 1 / 120 + xx * factor
  factor = -1 / 6 + xx * factor
  return x * (1 + xx * factor)
}
const cos = (angle) => sin(angle + Math.PI / 2)
const WIDTHS = ROWS.map((letters) => [...letters].reduce((sum, ch) => sum + GLYPHS[ch][0], 0) + GAP * (letters.length - 1))
const SIZE = Math.min(0.7 * W / Math.max(...WIDTHS), 0.135 * H, 160)
const FIRST_BASE = 0.12 * H + ASCENT * SIZE
const BLOCK_TOP = FIRST_BASE + 2 * SIZE * 1.14 + 0.05 * H
const BLOCK_BOTTOM = PADDLE.y - 0.2 * H
const BALL_RADIUS = STAR_RADIUS * BALL_SCALE * 0.78
const PAD_Y = PADDLE.y + PAD_TOP * PADDLE.k
const PAD_DEPTH = (PAD_BOTTOM - PAD_TOP) * PADDLE.k
const READY_Y = PAD_Y - (50 - STAR_RADIUS) * BALL_SCALE - 1
const ROOM = WIDTHS.map((_, row) => {
  const last = ROWS[row].at(-1)
  const width = WIDTHS[row] - GLYPHS[last][0] + GLYPHS[last][2] + GLYPHS[ROWS[row][0]][1]
  return Math.max(0, Math.min((W - width * SIZE) / 2 - 12, 0.12 * W))
})
export const CONST = { W, H, BALL_RADIUS, PAD_Y, PAD_DEPTH, PADDLE_K: PADDLE.k, SIZE, ASCENT, STEP, CAPSULE_RADIUS, PAD_HALF, WIDE_HALF }
// Recorder for passive runs: band = flat [tick, id, x, ...] for balls in the paddle band,
// caps = flat [tick, x, kind(0 other,1 multi,2 slow), ...] for capsules in the band,
// capIn = first band entry per capsule, cross = first band entry per ball.
let REC = null
export function setRecorder(r) { REC = r }

export function create(seed, maxTicks = Infinity) {
  const bricks = ROWS.flatMap((letters, row) => {
    let x = (W - WIDTHS[row] * SIZE) / 2
    const base = FIRST_BASE + row * SIZE * 1.14
    return [...letters].map((ch) => {
      const [advance, left, right] = GLYPHS[ch]
      const brick = { ch, row, x, base, size: SIZE, left: x - left * SIZE, right: x + right * SIZE, hits: 0 }
      x += (advance + GAP) * SIZE
      return brick
    })
  })
  return {
    rng: seed >>> 0 || 1, maxTicks,
    rowShift: [0, 0, 0], rowAmp: [0, 0, 0], bricks,
    ball: { x: W / 2, y: READY_Y, vx: 0, vy: 0, spin: 0, rot: 0, id: 0, crossed: false },
    extras: [], blocks: [], capsules: [],
    phase: 'ready', ticks: 0, cooldown: 0, broken: 0, lives: LIVES, speed: BASE_SPEED,
    paddleX: W / 2, paddleHalf: PAD_HALF, sway: 0, wide: 0, slow: 0,
    contacts: 0, lost: 0, slowCaught: 0, caught: 0, nid: 1, passive: false,
  }
}

export function clone(s) {
  return {
    rng: s.rng, maxTicks: s.maxTicks,
    rowShift: s.rowShift.slice(), rowAmp: s.rowAmp.slice(),
    bricks: s.bricks.map((b) => ({ ...b })),
    ball: { ...s.ball }, extras: s.extras.map((b) => ({ ...b })),
    blocks: s.blocks.map((b) => ({ ...b })), capsules: s.capsules.map((c) => ({ ...c })),
    phase: s.phase, ticks: s.ticks, cooldown: s.cooldown, broken: s.broken, lives: s.lives, speed: s.speed,
    paddleX: s.paddleX, paddleHalf: s.paddleHalf, sway: s.sway, wide: s.wide, slow: s.slow,
    contacts: s.contacts, lost: s.lost, slowCaught: s.slowCaught, caught: s.caught, nid: s.nid, passive: s.passive,
  }
}

function random(s) {
  let state = s.rng
  state ^= state << 13
  state ^= state >>> 17
  state ^= state << 5
  s.rng = state
  return (state >>> 0) / 0x1_0000_0000
}

const speedMultiplier = (s) => s.slow > 0 ? SLOW : 1
function scaleBalls(s, factor) {
  for (const star of [s.ball, ...s.extras]) { star.vx *= factor; star.vy *= factor }
}
function clearEffects(s) {
  s.extras.length = 0
  s.capsules.length = 0
  if (s.slow > 0) scaleBalls(s, 1 / SLOW)
  s.wide = s.slow = 0
}
function placeBlock(s, block) {
  block.x = block.size + random(s) * (W - 2 * block.size)
  block.y = BLOCK_TOP + block.size / 2 + random(s) * Math.max(0, BLOCK_BOTTOM - BLOCK_TOP - block.size)
  block.vx = (random(s) < 0.5 ? -1 : 1) * (70 + random(s) * 70)
  block.vy = (random(s) - 0.5) * 40
  block.alive = true
  block.pop = 1
}
function launch(s) {
  const angle = (random(s) < 0.5 ? -1 : 1) * (14 + random(s) * 20) * Math.PI / 180
  s.ball.vx = sin(angle) * s.speed
  s.ball.vy = -cos(angle) * s.speed
  s.ball.spin = s.ball.vx * 0.9
  for (let index = s.blocks.length; index < 2; index++) {
    const block = { x: 0, y: 0, vx: 0, vy: 0, size: 44, alive: true, back: 0, bob: index * 2, pop: 0 }
    placeBlock(s, block)
    s.blocks.push(block)
  }
  s.phase = 'play'
}
function lose(s) {
  s.lost++
  clearEffects(s)
  s.lives--
  s.phase = s.lives > 0 ? 'ready' : 'over'
  s.cooldown = RESERVE_TICKS
  s.ball.vx = s.ball.vy = s.ball.spin = s.ball.rot = 0
  s.ball.x = s.paddleX
  s.ball.y = READY_Y
}
function hit(s, brick, star) {
  brick.hits++
  if (brick.hits < 2) return
  s.broken++
  s.speed = Math.min(BASE_SPEED * 1.6, s.speed * 1.03)
  const factor = s.speed * speedMultiplier(s) / (length(star.vx, star.vy) || 1)
  star.vx *= factor
  star.vy *= factor
  if (s.broken === s.bricks.length) {
    s.phase = 'won'
    clearEffects(s)
    s.blocks.length = 0
  }
}
function bounce(star, left, top, right, bottom) {
  const nearX = clamp(star.x, left, right)
  const nearY = clamp(star.y, top, bottom)
  let nx = star.x - nearX
  let ny = star.y - nearY
  const distance = length(nx, ny)
  if (distance >= BALL_RADIUS) return false
  if (distance < 1e-6) { nx = -star.vx; ny = -star.vy }
  const normal = length(nx, ny) || 1
  nx /= normal
  ny /= normal
  const dot = star.vx * nx + star.vy * ny
  if (dot < 0) { star.vx -= 2 * dot * nx; star.vy -= 2 * dot * ny }
  star.x = nearX + nx * BALL_RADIUS
  star.y = nearY + ny * BALL_RADIUS
  return true
}
function stepBall(s, star) {
  const steps = Math.max(1, Math.ceil(length(star.vx, star.vy) * STEP / (BALL_RADIUS * 0.4)))
  const step = STEP / steps
  for (let substep = 0; substep < steps; substep++) {
    star.x += star.vx * step
    star.y += star.vy * step
    if (star.x < BALL_RADIUS) { star.x = BALL_RADIUS; star.vx = Math.abs(star.vx) }
    else if (star.x > W - BALL_RADIUS) { star.x = W - BALL_RADIUS; star.vx = -Math.abs(star.vx) }
    if (star.y < BALL_RADIUS) { star.y = BALL_RADIUS; star.vy = Math.abs(star.vy) }
    const half = s.paddleHalf * PADDLE.k
    if (s.passive) {
      if (star.vy > 0 && star.y + BALL_RADIUS >= PAD_Y && star.y - BALL_RADIUS < PAD_Y + PAD_DEPTH) {
        if (!star.crossed) { star.crossed = true; REC.cross.push({ tick: s.ticks, id: star.id, x: star.x }) }
        REC.band.push(s.ticks, star.id, star.x)
      }
    } else if (star.vy > 0 && star.y + BALL_RADIUS >= PAD_Y && star.y - BALL_RADIUS < PAD_Y + PAD_DEPTH &&
        Math.abs(star.x - s.paddleX) <= half + BALL_RADIUS * 0.5) {
      const off = clamp((star.x - s.paddleX) / half, -1, 1)
      const angle = off * 62 * Math.PI / 180
      star.vx = sin(angle) * s.speed * speedMultiplier(s)
      star.vy = -cos(angle) * s.speed * speedMultiplier(s)
      star.y = PAD_Y - BALL_RADIUS
      star.spin += off * 500
      s.contacts++
    }
    for (const block of s.blocks) {
      const half = block.size / 2
      if (!block.alive || !bounce(star, block.x - half, block.y - half, block.x + half, block.y + half)) continue
      block.alive = false
      block.back = 4 + random(s) * 4
      const pick = random(s)
      const kind = pick < 0.32 ? 'wide' : pick < 0.62 ? 'multi' : pick < 0.86 ? 'slow' : 'life'
      s.capsules.push({ x: block.x, y: block.y, vy: -60, kind, t: 0 })
      break
    }
    for (let index = 0; index < s.bricks.length; index++) {
      const brick = s.bricks[index]
      const shift = s.rowShift[brick.row]
      if (brick.hits === 2 || !bounce(star, brick.left + shift, brick.base - ASCENT * SIZE, brick.right + shift, brick.base)) continue
      hit(s, brick, star)
      break
    }
    if (s.phase !== 'play') return false
    if (star.y - BALL_RADIUS > H) return true
  }
  return false
}
function applyPower(s, capsule) {
  s.caught++
  switch (capsule.kind) {
    case 'wide': s.wide = 10; break
    case 'slow': if (s.slow <= 0) scaleBalls(s, SLOW); s.slow = 8; s.slowCaught++; break
    case 'life': s.lives = Math.min(s.lives + 1, 5); break
    case 'multi': {
      for (const turn of [-24, 24]) {
        if (s.extras.length >= 6) break
        const angle = turn * Math.PI / 180
        const b = s.ball
        s.extras.push({ ...b, id: s.nid++, crossed: false, vx: b.vx * cos(angle) - b.vy * sin(angle), vy: b.vx * sin(angle) + b.vy * cos(angle) })
      }
      break
    }
  }
}
function rotate(star) {
  star.spin += (star.vx * 0.9 - star.spin) * STEP * 2
  star.rot += star.spin * STEP
}
function moveEffects(s) {
  const dt = STEP
  s.sway += dt
  for (let row = 1; row < ROWS.length; row++) {
    const target = s.broken * 3 > row * s.bricks.length ? ROOM[row] : 0
    s.rowAmp[row] += (target - s.rowAmp[row]) * dt * 0.8
    s.rowShift[row] = s.rowAmp[row] * sin(s.sway * (row === 1 ? 1.1 : 0.85) + (row === 1 ? 0 : Math.PI))
  }
  for (const block of s.blocks) {
    block.bob += dt
    block.pop = Math.max(0, block.pop - dt * 3)
    if (!block.alive) {
      block.back -= dt
      if (block.back <= 0) placeBlock(s, block)
      continue
    }
    block.x += block.vx * dt
    block.y += block.vy * dt
    const half = block.size / 2
    if (block.x < half || block.x > W - half) block.vx = -block.vx
    if (block.y < BLOCK_TOP + half || block.y > BLOCK_BOTTOM - half) block.vy = -block.vy
    block.x = clamp(block.x, half, W - half)
  }
  const radius = CAPSULE_RADIUS
  for (let index = s.capsules.length - 1; index >= 0; index--) {
    const capsule = s.capsules[index]
    capsule.t += dt
    capsule.vy = Math.min(240, capsule.vy + 320 * dt)
    capsule.y += capsule.vy * dt
    const inBand = capsule.y + radius >= PAD_Y && capsule.y - radius <= PAD_Y + PAD_DEPTH
    if (s.passive && inBand) {
      REC.caps.push(s.ticks, capsule.x, capsule.kind === 'slow' ? 2 : capsule.kind === 'multi' ? 1 : 0)
      if (!capsule.seen) { capsule.seen = true; REC.capIn.push({ tick: s.ticks, x: capsule.x, kind: capsule.kind }) }
    }
    if (!s.passive && inBand && Math.abs(capsule.x - s.paddleX) <= s.paddleHalf * PADDLE.k + radius) {
      s.capsules.splice(index, 1)
      applyPower(s, capsule)
    } else if (capsule.y - radius > H) s.capsules.splice(index, 1)
  }
  s.wide = Math.max(0, s.wide - dt)
  if (s.slow > 0) {
    s.slow = Math.max(0, s.slow - dt)
    if (s.slow === 0) scaleBalls(s, 1 / SLOW)
  }
  for (const star of s.extras) rotate(star)
}

export function advance(s, target, serve) {
  if (s.phase === 'won' || s.phase === 'over' || (serve && (s.phase !== 'ready' || s.cooldown > 0))) return false
  s.paddleHalf += ((s.wide > 0 ? WIDE_HALF : PAD_HALF) - s.paddleHalf) * STEP * 10
  const edge = s.paddleHalf * PADDLE.k + 8
  const destination = clamp(target, edge, W - edge)
  if (serve && s.ticks === 0) s.paddleX = destination
  else s.paddleX += (destination - s.paddleX) * STEP * 22
  if (s.phase === 'ready') {
    s.ball.x = s.paddleX
    s.ball.y = READY_Y
    if (serve) launch(s)
    else if (s.cooldown > 0) s.cooldown--
  }
  if (s.phase === 'play' || s.ticks > 0) s.ticks++
  if (s.phase === 'play') {
    for (let index = s.extras.length - 1; index >= 0; index--) {
      if (stepBall(s, s.extras[index])) s.extras.splice(index, 1)
      if (s.phase !== 'play') break
    }
    if (s.phase === 'play' && stepBall(s, s.ball)) {
      const next = s.extras.pop()
      if (next) Object.assign(s.ball, next)
      else if (s.passive) s.phase = 'gone'
      else lose(s)
    }
    if (s.phase === 'play') { moveEffects(s); rotate(s.ball) }
  }
  if (s.ticks >= s.maxTicks && s.broken < s.bricks.length) s.phase = 'over'
  return true
}

export const ms = (s) => timeForTicks(s.ticks)

// Flat Float64Array encoding of a (non-passive) state, to move nodes between
// worker threads cheaply. unpack(pack(s)) simulates identically to s.
const PHASES = ['ready', 'play', 'won', 'over', 'gone']
const KINDS = ['wide', 'multi', 'slow', 'life']
export function pack(s) {
  const nE = s.extras.length, nB = s.blocks.length, nC = s.capsules.length
  const a = new Float64Array(18 + 6 + 15 + 8 + 1 + 8 * nE + 1 + 9 * nB + 1 + 5 * nC)
  let i = 0
  for (const v of [s.rng, s.ticks, s.cooldown, s.broken, s.lives, s.speed, s.paddleX, s.paddleHalf, s.sway,
    s.wide, s.slow, s.contacts, s.lost, s.slowCaught, s.caught, s.nid, PHASES.indexOf(s.phase), s.maxTicks]) a[i++] = v
  for (let r = 0; r < 3; r++) a[i++] = s.rowShift[r]
  for (let r = 0; r < 3; r++) a[i++] = s.rowAmp[r]
  for (const b of s.bricks) a[i++] = b.hits
  const ball = (b) => { a[i++] = b.x; a[i++] = b.y; a[i++] = b.vx; a[i++] = b.vy; a[i++] = b.spin; a[i++] = b.rot; a[i++] = b.id; a[i++] = b.crossed ? 1 : 0 }
  ball(s.ball)
  a[i++] = nE
  for (const b of s.extras) ball(b)
  a[i++] = nB
  for (const k of s.blocks) { a[i++] = k.x; a[i++] = k.y; a[i++] = k.vx; a[i++] = k.vy; a[i++] = k.size; a[i++] = k.alive ? 1 : 0; a[i++] = k.back; a[i++] = k.bob; a[i++] = k.pop }
  a[i++] = nC
  for (const c of s.capsules) { a[i++] = c.x; a[i++] = c.y; a[i++] = c.vy; a[i++] = KINDS.indexOf(c.kind); a[i++] = c.t }
  return a
}
export function unpack(a, seed) {
  const s = create(seed)
  let i = 0
  s.rng = a[i++]; s.ticks = a[i++]; s.cooldown = a[i++]; s.broken = a[i++]; s.lives = a[i++]; s.speed = a[i++]
  s.paddleX = a[i++]; s.paddleHalf = a[i++]; s.sway = a[i++]; s.wide = a[i++]; s.slow = a[i++]; s.contacts = a[i++]
  s.lost = a[i++]; s.slowCaught = a[i++]; s.caught = a[i++]; s.nid = a[i++]; s.phase = PHASES[a[i++]]; s.maxTicks = a[i++]
  for (let r = 0; r < 3; r++) s.rowShift[r] = a[i++]
  for (let r = 0; r < 3; r++) s.rowAmp[r] = a[i++]
  for (const b of s.bricks) b.hits = a[i++]
  const ball = () => ({ x: a[i++], y: a[i++], vx: a[i++], vy: a[i++], spin: a[i++], rot: a[i++], id: a[i++], crossed: a[i++] === 1 })
  s.ball = ball()
  const nE = a[i++]
  for (let n = 0; n < nE; n++) s.extras.push(ball())
  const nB = a[i++]
  for (let n = 0; n < nB; n++) s.blocks.push({ x: a[i++], y: a[i++], vx: a[i++], vy: a[i++], size: a[i++], alive: a[i++] === 1, back: a[i++], bob: a[i++], pop: a[i++] })
  const nC = a[i++]
  for (let n = 0; n < nC; n++) s.capsules.push({ x: a[i++], y: a[i++], vy: a[i++], kind: KINDS[a[i++]], t: a[i++] })
  return s
}
