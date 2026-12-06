// Oráculo: tras el saque, coloca la bola entrando a un canal por el costado con
// un ángulo dado y mide cuántos ticks tarda en ganar (paleta sigue a la bola).
import { create, advance, clone, CONST } from './engine-fork.mjs'
const seed = Number(process.argv[2])
const R = CONST.BALL_RADIUS
const base = create(seed, 18000); advance(base, 720, true)
const speed = Math.hypot(base.ball.vx, base.ball.vy)
const hitsOf = (s) => s.bricks.reduce((a, b) => a + Math.min(2, b.hits), 0)
const canales = { techo: [R + 1, 108 - R - 1], 'HACK/INFRA': [195.7 + R + 0.5, 246.5 - R - 0.5], 'INFRA/FUTURO': [334.2 + R + 0.5, 385 - R - 0.5] }
const out = []
for (const [nombre, [y0, y1]] of Object.entries(canales)) {
  for (let y = y0; y <= y1; y += Math.max(1, (y1 - y0) / 6)) for (const lado of [-1, 1]) for (let deg = -80; deg <= 80; deg += 4) {
    if (Math.abs(deg) < 2) continue
    const s = clone(base)
    const a = deg * Math.PI / 180
    s.ball.x = lado < 0 ? 440 : 1000; s.ball.y = y
    s.ball.vx = -lado * Math.cos(a) * speed; s.ball.vy = Math.sin(a) * speed
    let t = 0
    while (s.phase === 'play' && t < 400) { advance(s, Math.round(s.ball.x), false); t++ }
    out.push({ nombre, y: +y.toFixed(1), lado: lado < 0 ? 'izq' : 'der', deg, ticks: t, hits: hitsOf(s), won: s.phase === 'won' })
  }
}
out.sort((a, b) => (b.won - a.won) || a.ticks - b.ticks || b.hits - a.hits)
console.log('mejores entradas (ticks desde la entrada hasta ganar):'); for (const r of out.slice(0, 10)) console.log(r)
for (const n of Object.keys(canales)) { const r = out.filter((o) => o.nombre === n); const w = r.filter((o) => o.won); console.log(n, 'ganan en <400 ticks:', w.length, '/', r.length, ' mejor:', w[0]?.ticks, ' mediana golpes en 400 ticks:', r.map((o) => o.hits).sort((a, b) => a - b)[r.length >> 1]) }
