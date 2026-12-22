import assert from 'node:assert/strict'
import { readFileSync as read } from 'node:fs'
import { gunzipSync } from 'node:zlib'
import { elev } from './test-terrain.mjs'
import { decode, lampCells } from '../../src/streets.decode.js'
import { prepareFlows, Traffic } from '../../src/streets.traffic.js'
import { models } from '../../src/streets.models.js'
import { createMaterials } from '../../src/streets.materials.js'
import * as T from 'three'

const buffer = (s) => new Uint8Array(gunzipSync(read('public/data/' + s + '.gz'))).buffer
const info = JSON.parse(read('public/data/streets/index.json'))
const lamps = lampCells(buffer('streets/lamps.bin'), info.cell)
const chunks = []
for (let x = -2; x <= 2; x++)
  for (let y = -2; y <= 2; y++) {
    const key = x + '_' + y
    const data = decode(buffer('streets/' + key + '.bin'), x, y, info.cell, elev, lamps.get(key))
    chunks.push({ paths: prepareFlows(data.flow) })
  }
const scene = new T.Scene(),
  camera = new T.PerspectiveCamera(42, 1.58, 0.85, 55000)
camera.up.set(0, 0, 1)
const near = process.argv.includes('--near')
if (near) {
  camera.position.set(-360, -460, 93)
  camera.lookAt(-215, -335, 0)
} else {
  camera.position.set(782, -571, 328)
  camera.lookAt(-98, -93, 58)
}
camera.updateMatrixWorld()
const frustum = new T.Frustum().setFromProjectionMatrix(
  new T.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse)
)
const traffic = new Traffic(scene, models(), createMaterials({}))
traffic.setVisible(chunks, camera, frustum, true)
const peak = {}
let stops = 0,
  previous = 0,
  distance = 0,
  wraps = 0
const begin = performance.now()
for (let i = 0; i < 720; i++) {
  traffic.render(i / 10)
  for (let [type, g] of Object.entries(traffic.batches)) {
    peak[type] = Math.max(peak[type] || 0, g.count)
    if (i % 100 === 0) assert(g.instanceMatrix.array.every(Number.isFinite))
  }
  for (const route of traffic.active)
    for (const track of route.tracks)
      for (const actor of track.actors) {
        assert(Number.isFinite(actor.v) && actor.v >= 0)
        assert(actor.d >= 0 && actor.d <= route.len)
        if (i > 0) {
          const delta = actor.d - actor.prev
          if (delta < -0.01) wraps++
          else {
            assert(delta < 4.2)
            distance += delta
          }
        }
        actor.prev = actor.d
        if (actor.v < 0.12 && i > 10) stops++
      }
}
console.log({
  peak,
  stops,
  wraps,
  distance,
  paths: traffic.active.length,
  msPerTickWithAssertions: (performance.now() - begin) / 720
})
assert(stops > 0 && distance > 1000 && wraps > 0)
assert(peak.distant > 0 && peak.tram > 0 && peak.bus > 0 && peak.collector > 0)
if (near) assert(peak.sedan > 0 && peak.estate > 0)
traffic.setVisible([], camera, frustum, false)
traffic.render(74)
for (const m of Object.values(traffic.batches)) {
  assert.equal(m.visible, false)
  assert.equal(m.count, 0)
}
