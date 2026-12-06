// Para cada posición de saque inicial, simula hasta el primer toque de paleta
// (la paleta sigue a la bola) y mide golpes y ticks. Sirve para ver si algún
// saque mete la bola en un canal entre filas.
import { create, advance, clone, CONST } from './engine-fork.mjs'
const seed = Number(process.argv[2])
const hitsOf = (s) => s.bricks.reduce((a, b) => a + Math.min(2, b.hits), 0)
const res = []
for (let sx = 0; sx <= CONST.W; sx++) {
  const s = create(seed, 18000)
  advance(s, sx, true)
  let t = 0
  while (s.phase === 'play' && s.contacts === 0 && t < 2000) { advance(s, Math.round(s.ball.x), false); t++ }
  res.push({ sx, ticks: s.ticks, hits: hitsOf(s), phase: s.phase, rate: hitsOf(s) / s.ticks })
}
res.sort((a, b) => b.hits - a.hits || a.ticks - b.ticks)
console.log('top por golpes antes del 1er toque:'); for (const r of res.slice(0, 12)) console.log(r)
const uniq = new Map(); for (const r of res) uniq.set(`${r.hits}`, (uniq.get(`${r.hits}`) ?? 0) + 1)
console.log('distribución golpes→cantidad de saques:', Object.fromEntries([...uniq].sort((a,b)=>b[0]-a[0])))
