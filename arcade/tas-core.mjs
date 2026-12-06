// Core of the Breakout TAS, shared by the main thread and the workers.
//
//  - Between two paddle contacts the balls do not depend on the paddle (only
//    capsule catches do), so a node simulates its flight ONCE in passive mode
//    (no paddle) and records when each ball reaches the paddle line. Every
//    return angle is then a 1-tick simulation from the snapshot taken just
//    before that tick.
//  - The paddle eases toward its integer target (p += (d - p) * 22/60), so two
//    well-chosen targets on the last two ticks land it within ~0.01 px of any
//    position: the return angle is effectively continuous.
import { advance, clone, CONST, setRecorder } from './tas-engine.mjs'

const { W, BALL_RADIUS: R, PADDLE_K: K, STEP, CAPSULE_RADIUS: CR, PAD_HALF, WIDE_HALF, PAD_Y } = CONST

export const totalHits = (s) => { let n = 0; for (const b of s.bricks) n += b.hits; return n }

const paddleStep = (p, d, h) => {
  const edge = h * K + 8
  const dest = Math.min(W - edge, Math.max(edge, d))
  return p + (dest - p) * STEP * 22 // same expression and order as the engine
}

function halves(S, k) {
  const hs = new Float64Array(k + 1)
  let h = S.paddleHalf, w = S.wide
  hs[0] = h
  for (let i = 1; i <= k; i++) {
    h += ((w > 0 ? WIDE_HALF : PAD_HALF) - h) * STEP * 10
    hs[i] = h
    w = Math.max(0, w - STEP)
  }
  return hs
}

// Inputs for k ticks that put the paddle as close as possible to P at tick k.
function plan(S, k, P, hs) {
  const d = new Array(k)
  const ps = new Float64Array(k + 1)
  ps[0] = S.paddleX
  const T = Math.max(0, Math.min(W, Math.round(P)))
  for (let i = 1; i <= k - 2; i++) { d[i - 1] = T; ps[i] = paddleStep(ps[i - 1], T, hs[i]) }
  const a = STEP * 22
  let best = Infinity
  if (k >= 2) {
    const pA = ps[k - 2]
    let b1 = T, b2 = T
    for (let d1 = Math.max(0, T - 60); d1 <= Math.min(W, T + 60); d1++) {
      const p1 = paddleStep(pA, d1, hs[k - 1])
      const ideal = p1 + (P - p1) / a
      for (const d2 of [Math.floor(ideal), Math.ceil(ideal)]) {
        if (d2 < 0 || d2 > W) continue
        const e = Math.abs(paddleStep(p1, d2, hs[k]) - P)
        if (e < best) { best = e; b1 = d1; b2 = d2 }
      }
    }
    d[k - 2] = b1; ps[k - 1] = paddleStep(ps[k - 2], b1, hs[k - 1])
    d[k - 1] = b2; ps[k] = paddleStep(ps[k - 1], b2, hs[k])
  } else {
    const ideal = ps[0] + (P - ps[0]) / a
    let b = T
    for (const d1 of [Math.floor(ideal), Math.ceil(ideal), T]) {
      if (d1 < 0 || d1 > W) continue
      const e = Math.abs(paddleStep(ps[0], d1, hs[1]) - P)
      if (e < best) { best = e; b = d1 }
    }
    d[0] = b; ps[1] = paddleStep(ps[0], b, hs[1])
  }
  return { d, ps, err: best }
}

// Passive flight from S. snaps[j] = state just before the tick of crossing j.
export function passive(S, maxCross, withSnaps, cap, probeTick = -1) {
  const s = clone(S)
  s.passive = true
  const rec = { band: [], caps: [], cross: [], capIn: [] }
  const snaps = [], hitsAt = [], ballsAt = [], brokenAt = []
  let win = -1, probeHits = -1
  setRecorder(rec)
  for (let n = 0; n < cap; n++) {
    let pre = null
    if (withSnaps) {
      if (!s.ball.crossed && s.ball.vy > 0 && s.ball.y + R + s.ball.vy * STEP * 1.5 >= PAD_Y) pre = clone(s)
      else for (const b of s.extras) {
        if (!b.crossed && b.vy > 0 && b.y + R + b.vy * STEP * 1.5 >= PAD_Y) { pre = clone(s); break }
      }
    }
    const nc = rec.cross.length
    advance(s, 0, false)
    for (let j = nc; j < rec.cross.length; j++) {
      snaps.push(pre)
      hitsAt.push(totalHits(s))
      ballsAt.push(1 + s.extras.length)
      brokenAt.push(s.broken)
    }
    if (s.ticks === probeTick) probeHits = totalHits(s)
    if (s.phase === 'won') { win = s.ticks; break }
    if (s.phase !== 'play') break
    if (rec.cross.length >= maxCross) break
  }
  setRecorder(null)
  if (win >= 0 && win <= probeTick) probeHits = totalHits(s)
  return { rec, snaps, hitsAt, ballsAt, brokenAt, win, probeHits }
}

// Does the paddle path ps (ticks 1..upto-1 after S) touch a capsule or a skipped ball?
// cap: some capsule would be caught (needs a full simulation); slow: one of them is 'slow'.
function conflicts(S, rec, ps, hs, upto, skipped) {
  let cap = false, slow = false, ball = false
  const c = rec.caps
  for (let i = 0; i < c.length; i += 3) {
    const r = c[i] - S.ticks
    if (r >= 1 && r < upto && Math.abs(c[i + 1] - ps[r]) <= hs[r] * K + CR + 0.5) {
      cap = true
      if (c[i + 2] === 2) { slow = true; break }
    }
  }
  if (skipped.size) {
    const b = rec.band
    for (let i = 0; i < b.length; i += 3) {
      if (!skipped.has(b[i + 1])) continue
      const r = b[i] - S.ticks
      if (r >= 1 && r < upto && Math.abs(b[i + 2] - ps[r]) <= hs[r] * K + R * 0.5 + 0.5) { ball = true; break }
    }
  }
  return { cap, slow, ball }
}

// A win found in a passive flight from S: a constant paddle target that touches
// neither a capsule nor a skipped ball until the winning tick. Returns the words.
function idleToWin(S, P, skippedIds) {
  const T = P.win - S.ticks
  const hs = halves(S, T)
  const skipped = new Set(skippedIds)
  for (const d of [Math.round(S.paddleX), 0, W, 360, 1080, 720]) {
    const ps = new Float64Array(T + 1)
    ps[0] = S.paddleX
    for (let i = 1; i <= T; i++) ps[i] = paddleStep(ps[i - 1], d, hs[i])
    const c = conflicts(S, P.rec, ps, hs, T, skipped)
    if (!c.cap && !c.ball) return new Array(T).fill(d)
  }
  return null
}

// In target mode nothing after the target tick matters: stop flights there.
const capFor = (S, ctx) => ctx.target ? Math.max(1, Math.min(ctx.cap, ctx.target + 1 - S.ticks)) : ctx.cap

// Most brick hits seen at tick ctx.target in any scored flight (how close a target time is).
let probeMax = -1
export function takeProbe() { const p = probeMax; probeMax = -1; return p }

// Score a freshly made state: tick and hits at its first crossing, or a win.
export function scoreState(S, ctx) {
  const P = passive(S, 1, false, capFor(S, ctx), ctx.target || -1)
  if (P.probeHits > probeMax) probeMax = P.probeHits
  if (P.win >= 0 && P.rec.cross.length === 0) {
    if (P.win >= ctx.bestWin) return null
    const words = idleToWin(S, P, [])
    return words ? { win: P.win, words } : null
  }
  if (!P.rec.cross.length) return null
  const key = P.rec.cross[0].tick
  if (key >= ctx.bestWin) return null
  return { key, score: P.hitsAt[0], balls: P.ballsAt[0], broken: P.brokenAt[0] }
}

// Expand a node: every next-contact choice x every return angle.
// Returns children [{ S, inputs, key, score, balls }] and wins [{ tick, words }]
// (words = inputs after the node's own chain).
export function expand(S, ctx) {
  const P = passive(S, ctx.maxCross, true, capFor(S, ctx))
  const cross = P.rec.cross
  const children = [], wins = []
  if (P.win >= 0 && P.win < ctx.bestWin) {
    const words = idleToWin(S, P, cross.map((e) => e.id))
    if (words) wins.push({ tick: P.win, words })
  }
  for (let j = 0; j < cross.length; j++) {
    const ev = cross[j]
    const snap = P.snaps[j]
    if (!snap) continue
    const k = ev.tick - S.ticks
    if (k < 1 || ev.tick >= ctx.bestWin) continue
    const skipped = new Set(cross.slice(0, j).map((e) => e.id))
    const hs = halves(S, k)
    const half = hs[k] * K
    const edge = half + 8
    const seen = new Set()
    const shift = ctx.jitter ? Math.random() * ctx.tstep : 0 // a fresh angle grid per node
    for (const th0 of ctx.thetas) {
      const th = Math.min(62, th0 + shift)
      const P0 = ev.x - (th / 62) * half
      if (P0 < edge - 0.5 || P0 > W - edge + 0.5) continue
      const pl = plan(S, k, P0, hs)
      if (Math.abs(ev.x - pl.ps[k]) > half + R * 0.5) continue
      const realized = Math.max(-1, Math.min(1, (ev.x - pl.ps[k]) / half))
      const rk = Math.round(realized * 20000)
      if (seen.has(rk)) continue
      seen.add(rk)
      const c = conflicts(S, P.rec, pl.ps, hs, k, skipped)
      if (c.ball || c.slow) continue
      let C
      if (!c.cap) {
        C = clone(snap)
        C.passive = false
        C.paddleX = pl.ps[k - 1]
        advance(C, pl.d[k - 1], false)
      } else {
        C = clone(S)
        C.passive = false
        for (let i = 0; i < k; i++) advance(C, pl.d[i], false)
      }
      if (C.lost !== S.lost) continue
      if (C.phase === 'won') { if (C.ticks < ctx.bestWin) wins.push({ tick: C.ticks, words: pl.d }); continue }
      if (C.phase !== 'play') continue
      const tb = C.ball.id === ev.id ? C.ball : C.extras.find((b) => b.id === ev.id)
      if (!tb || tb.vy >= 0) continue
      addChild(C, pl.d, ctx, children, wins)
    }
  }
  // Catch a 'multi' capsule that reaches the paddle before the next ball does.
  // (Later capsules are handled from the nodes after the next contact.)
  if (ctx.catchMulti) {
    const k0 = cross.length ? cross[0].tick - S.ticks : Infinity
    const caps = P.rec.caps
    for (const ci of P.rec.capIn) {
      if (ci.kind !== 'multi') continue
      // ticks this capsule spends in the paddle band (its x never changes): the new
      // balls copy the main ball where it is at the catch, so try several moments
      const bandTicks = []
      for (let i = 0; i < caps.length; i += 3) if (caps[i + 1] === ci.x && caps[i] >= ci.tick) bandTicks.push(caps[i])
      for (const tc of bandTicks.filter((_, i) => i % ctx.catchStep === 0)) {
        const kc = tc - S.ticks
        if (kc < 1 || kc >= k0 || tc >= ctx.bestWin) continue
        const hs = halves(S, kc)
        const pl = plan(S, kc, ci.x, hs)
        // the paddle must not touch it before tc, nor touch a 'slow' capsule
        let early = false
        for (let i = 0; i < caps.length; i += 3) {
          const r = caps[i] - S.ticks
          if (caps[i + 1] === ci.x && r >= 1 && r < kc && Math.abs(ci.x - pl.ps[r]) <= hs[r] * K + CR + 0.5) { early = true; break }
        }
        if (early || conflicts(S, P.rec, pl.ps, hs, kc, new Set()).slow) continue
        const C = clone(S)
        C.passive = false
        for (let i = 0; i < kc; i++) advance(C, pl.d[i], false)
        if (C.lost !== S.lost || C.caught === S.caught) continue
        if (C.phase === 'won') { if (C.ticks < ctx.bestWin) wins.push({ tick: C.ticks, words: pl.d }); continue }
        if (C.phase !== 'play') continue
        addChild(C, pl.d, ctx, children, wins)
      }
    }
  }
  // keep the most promising children of this parent (hits traded against time)
  if (children.length > ctx.perParent) {
    children.sort((a, b) => (b.rank - ctx.rate * b.key) - (a.rank - ctx.rate * a.key))
    children.length = ctx.perParent
  }
  return { children, wins, probe: takeProbe() }
}

export const rankOf = (score, balls, broken, ctx) => score + ctx.ballBonus * (balls - 1) + ctx.brokenBonus * broken

function addChild(C, inputs, ctx, children, wins) {
  // clear passive-run markers inherited from the parent's snapshot
  C.ball.crossed = false
  for (const b of C.extras) b.crossed = false
  for (const c of C.capsules) c.seen = false
  const sc = scoreState(C, ctx)
  if (!sc) return
  if (sc.win !== undefined) { wins.push({ tick: sc.win, words: inputs.concat(sc.words) }); return }
  // target mode: drop nodes that cannot reach 30 hits by the target tick, assuming at most
  // ctx.need hits per tick once the ball is back among the bricks (~20 ticks after the contact)
  if (ctx.target && sc.score + ctx.need * Math.max(0, ctx.target - sc.key - 20) < 30) return
  const rank = rankOf(sc.score, sc.balls, sc.broken, ctx)
  if (rank < ctx.runMax - ctx.slack) return
  children.push({ S: C, inputs, key: sc.key, score: sc.score, balls: sc.balls, rank })
}
