import { readFile } from 'node:fs/promises'
import { elev, terrain } from '../../src/terrain.js'

// Load the same optional high-resolution ground as the production worker.
const original = globalThis.fetch
try {
  globalThis.fetch = async (path) => {
    try {
      return new Response(await readFile(path))
    } catch (e) {
      if (e.code === 'ENOENT') return new Response(null, { status: 404 })
      throw e
    }
  }
  await terrain('public/data/')
} finally {
  globalThis.fetch = original
}
export { elev }
