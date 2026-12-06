// Worker thread for tas-breakout.mjs: expands packed nodes, returns packed children.
import { parentPort, workerData } from 'node:worker_threads'
import { pack, unpack } from './tas-engine.mjs'
import { expand } from './tas-core.mjs'

const { seed } = workerData
parentPort.on('message', ({ jobs, ctx }) => {
  const results = []
  for (const job of jobs) {
    const { children, wins, probe } = expand(unpack(job.packed, seed), ctx)
    results.push({
      id: job.id,
      wins,
      probe,
      children: children.map((c) => ({ packed: pack(c.S), inputs: c.inputs, key: c.key, score: c.score, balls: c.balls, rank: c.rank })),
    })
  }
  parentPort.postMessage(results)
})
