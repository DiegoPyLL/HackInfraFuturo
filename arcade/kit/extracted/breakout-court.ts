export const COURT_WIDTH = 1440
export const COURT_HEIGHT = 900

export function fitBreakoutCourt(width: number, height: number) {
  const side = Math.min(16, width * 0.025)
  const hud = Math.min(92, height * 0.3)
  const controls = Math.min(58, height * 0.22)
  const usableHeight = height - hud - controls
  const scale = Math.min((width - 2 * side) / COURT_WIDTH, usableHeight / COURT_HEIGHT)
  return {
    scale,
    x: (width - COURT_WIDTH * scale) / 2,
    y: hud + (usableHeight - COURT_HEIGHT * scale) / 2,
  }
}

/** A separate stream keeps gameplay reproducible across different rendering cadences. */
export function breakoutRandom(seed: number) {
  let state = seed >>> 0 || 1
  return () => {
    state ^= state << 13
    state ^= state >>> 17
    state ^= state << 5
    return (state >>> 0) / 0x1_0000_0000
  }
}
