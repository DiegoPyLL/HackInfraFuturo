import { create, advance } from './engine-fork.mjs';
import { readFileSync } from 'fs';

const data = JSON.parse(readFileSync('./replays/breakout-beam.json', 'utf8'));
const recording = Buffer.from(data.replayB64url, 'base64url');

const s = create(data.seed, 18000);
for (let offset = 0; offset < recording.length; offset += 2) {
  const word = recording[offset] | recording[offset + 1] << 8;
  const target = word & 0x7fff;
  const serve = Boolean(word & 0x8000);
  advance(s, target, serve);
  if (s.phase === 'play' && (s.ticks % 30 === 0 || serve)) {
    console.log(`t=${s.ticks} phase=${s.phase} ball=(${s.ball.x.toFixed(0)},${s.ball.y.toFixed(0)}) v=(${s.ball.vx.toFixed(1)},${s.ball.vy.toFixed(1)}) extras=${s.extras.length} broken=${s.broken}`);
  }
  if (s.phase !== 'play') break;
}
console.log('Final:', s.phase, s.ticks, s.broken);