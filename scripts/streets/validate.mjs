import assert from 'node:assert/strict'
import { readFileSync as read } from 'node:fs'
import { gunzipSync } from 'node:zlib'
import { elev } from './test-terrain.mjs'
import { decode, lampCells } from '../../src/streets.decode.js'
const packed = (s) => gunzipSync(read('public/data/' + s + '.gz'))
const buffer = (s) => new Uint8Array(packed(s)).buffer
const info = JSON.parse(read('public/data/streets/index.json'))
const lamps = lampCells(buffer('streets/lamps.bin'), info.cell)
const marks = JSON.parse(packed('streets/markings.json'))
const city = { triangles: 0, lamps: 0, signals: 0, paths: 0, length: 0, bus: 0, tram: 0 }
const keys = process.argv.includes('--full')
  ? info.files
  : ['0_0', '-1_0', '1_0', '0_-1', '0_1', '2_1', '0_-11', '-9_-4']
for (const key of keys) {
  const [x, y] = key.split('_').map(Number)
  const data = decode(buffer('streets/' + key + '.bin'), x, y, info.cell, elev, lamps.get(key), marks[key])
  let bytes = 0
  for (const g of [data.primary, data.fine]) {
    assert.equal(g.vertices.length % 11, 0)
    assert.equal(g.indices.length % 3, 0)
    assert(g.vertices.every(Number.isFinite))
    assert(g.indices.every((i) => i < g.vertices.length / 11))
    bytes += g.vertices.byteLength + g.indices.byteLength
    city.triangles += g.indices.length / 3
  }
  city.lamps += data.posts.length / 3
  city.signals += data.signals.length / 5
  city.paths += data.flow.length
  for (const f of data.flow) {
    assert(f.camber.every(Number.isFinite) && f.camber.length * 8 === f.sample.length)
    city.length += f.len
    city.tram += +f.rail
    city.bus += +f.bus
    for (let i = 8; i < f.sample.length; i += 8) {
      assert(f.sample[i + 3] > f.sample[i - 5])
      assert(Math.abs(f.sample[i] - f.sample[i - 8]) < 14)
    }
  }
  if (!process.argv.includes('--full'))
    console.log(
      key,
      bytes / 1e6,
      data.flow.length,
      data.flow.filter((o) => o.rail).map((o) => Math.round(o.len))
    )
}
console.log(city)
