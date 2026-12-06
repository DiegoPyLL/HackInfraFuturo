import { COURT_WIDTH } from './breakout-court.ts'
import { BREAKOUT_HZ, createBreakout } from './breakout-engine.ts'

export const RANKED_BREAKOUT_VERSION = 1
export const RANKED_BREAKOUT_MAX_TICKS = 5 * 60 * BREAKOUT_HZ
export const RANKED_BREAKOUT_MAX_REPLAY_BYTES = 2 * RANKED_BREAKOUT_MAX_TICKS
const SERVE = 0x8000

// Each little-endian word holds the integer court X and a high-bit serve event.
export function appendRankedBreakoutFrame(recording: number[], target: number, serve: boolean) {
  const word = target | (serve ? SERVE : 0)
  recording.push(word & 255, word >>> 8)
}

export function replayRankedBreakout(seed: number, recording: Uint8Array) {
  if (recording.length === 0 || recording.length % 2 || recording.length > RANKED_BREAKOUT_MAX_REPLAY_BYTES) return null
  const game = createBreakout(seed, { maxTicks: RANKED_BREAKOUT_MAX_TICKS })
  for (let offset = 0; offset < recording.length; offset += 2) {
    const word = recording[offset] | recording[offset + 1] << 8
    const target = word & (SERVE - 1)
    const serve = Boolean(word & SERVE)
    if (target > COURT_WIDTH || (offset === 0 && !serve) || !game.advance(target, serve)) return null
  }
  return game.phase === 'won' ? game.ms : null
}
