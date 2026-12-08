import { create, advance } from './engine-fork.mjs';
import { readFileSync } from 'fs';

const data = JSON.parse(readFileSync('./replays/breakout-gap.json', 'utf8'));
const recording = Buffer.from(data.replayB64url, 'base64url');

const s = create(data.seed, 18000);
for (let offset = 0; offset < recording.length; offset += 2) {
  const word = recording[offset] | recording[offset + 1] << 8;
  const target = word & 0x7fff;
  const serve = Boolean(word & 0x8000);
  advance(s, target, serve)
  if (s.phase === 'play') {
    const angle = Math.atan2(Math.abs(s.ball.vx), -s.ball.vy) * 180 / Math.PI
    console.log(`t=${s.ticks} ball=(${s.ball.x.toFixed(0)},${s.ball.y.toFixed(0)}) v=(${s.ball.vx.toFixed(1)},${s.ball.vy.toFixed(1)}) angle=${angle.toFixed(0)}° extras=${s.extras.length} broken=${s.broken}`)
  }
  if (s.phase !== 'play') break;
}
console.log('Final:', s.phase, s.ticks, s.broken)