import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { gunzipSync } from 'node:zlib'
import { createHash } from 'node:crypto'
import { xy, ll, tile, NW, C } from '../src/geo.js'
import { POIS } from '../src/presets.js'
const data = (name) => readFileSync(new URL('../public/data/' + name, import.meta.url))
const json = (name) => JSON.parse(name.endsWith('.gz') ? gunzipSync(data(name)) : data(name))
const sha = (bytes) => createHash('sha256').update(bytes).digest('hex')

test('All landmark and stop coordinates round-trip', () => {
  const points = POIS.map((p) => [p.lon, p.lat]).concat(
    json('transit-stops.geojson').features.map((f) => f.geometry.coordinates)
  )
  for (let [lon, lat] of points) {
    const [x, y] = xy(lon, lat),
      [a, b] = ll(x, y)
    assert.ok(Math.abs(a - lon) < 1e-8 && Math.abs(b - lat) < 1e-8)
    const [i, j] = tile(x, y, 15),
      [west, north] = NW(i, j, 15)
    assert.ok(west <= x && x < west + C / 32768 && north >= y && y > north - C / 32768)
  }
})

test('GTFS lines, zone codes and shared stops agree', () => {
  const info = json('transit.json')
  const stops = json('transit-stops.geojson').features,
    lines = json('transit-routes.geojson').features
  assert.equal(stops.length, info.stops)
  assert.equal(lines.length, info.routes)
  const ids = new Set(lines.map((f) => f.properties.id))
  assert.equal(ids.size, 324)
  assert.ok(ids.has('M1') && ids.has('M2'))
  for (const {
    properties: { lines }
  } of stops)
    for (const key of lines.split(',')) assert.ok(ids.has(key))
  for (let [z, n] of Object.entries(info.zones))
    assert.equal(stops.filter((s) => s.properties.zone === z).length, n)
  const [west, south, east, north] = info.zoneBounds
  assert.ok(west > 20.43 && south > 51.8 && east < 21.53 && north < 52.55)
})

test('Terrain sizes and archive hashes match the manifest', () => {
  const h = json('elevation.json'),
    raw = gunzipSync(data('elevation.bin.gz'))
  assert.equal(raw.length, h.width * h.height * 2)
  assert.equal(sha(raw), h.sha256Uncompressed)
  const expected = readFileSync(new URL('../scripts/buildings/output.sha256', import.meta.url), 'utf8').split(
    ' '
  )[0]
  assert.equal(sha(data('buildings.pmtiles')), expected)
})

test('The 64 central orthophotos form a gapless 8 by 8 grid', () => {
  const keys = new Set(json('ortho.json').available)
  assert.equal(keys.size, 64)
  const [i, j] = tile(0, 0, 15)
  assert.ok(keys.has('15/' + i + '/' + j))
  for (const k of keys) {
    const b = data('ortho/' + k + '.jpg')
    assert.equal(b.readUInt16BE(), 0xffd8)
    assert.equal(b.readUInt16BE(b.length - 2), 0xffd9)
  }
  const pts = [...keys].map((k) => k.split('/').slice(1).map(Number))
  const spans = [0, 1].map((n) => Math.max(...pts.map((p) => p[n])) - Math.min(...pts.map((p) => p[n])) + 1)
  assert.deepEqual(spans, [8, 8])
})

test('Address index retains identical street numbers across towns', () => {
  const addresses = json('addresses.json.gz')
  assert.equal(addresses.length, 526611)
  const towns = new Set(addresses.filter((a) => a[0] === 'Pańska 3').map((a) => a[3]))
  assert.ok(towns.has('Warszawa') && towns.has('Pruszków'))
})

test('Local HTTP server handles assets and PMTiles ranges', { timeout: 15000 }, async (t) => {
  const child = spawn(process.execPath, ['serve.mjs'], {
    cwd: new URL('../', import.meta.url),
    env: { ...process.env, PORT: '0' }
  })
  t.after(() => child.kill())
  const [buf] = await once(child.stdout, 'data')
  const address = buf.toString().match(/http:\/\/127\.0\.0\.1:\d+\//)[0]
  const html = await (await fetch(address)).text()
  assert.match(html, /Warszawa/)
  const refs = [...html.matchAll(/(?:src|href)="(\.\/[^"]+)"/g)]
  assert.ok(refs.length >= 3)
  for (let [, path] of refs)
    assert.equal((await fetch(new URL(path, address), { method: 'HEAD' })).status, 200)
  const url = new URL('data/buildings.pmtiles', address)
  const head = await fetch(url, { headers: { Range: 'bytes=0-126' } })
  assert.equal(head.status, 206)
  const bytes = Buffer.from(await head.arrayBuffer())
  assert.equal(bytes.length, 127)
  assert.equal(bytes.toString('ascii', 0, 7), 'PMTiles')
  assert.equal(bytes[7], 3)
  assert.equal(bytes.readBigUInt64LE(72), 10003n)
  assert.equal((await fetch(url, { headers: { Range: 'bytes=100000000-' } })).status, 416)
  assert.equal((await fetch(address + 'data/no-such-tile')).status, 404)
  const r = await fetch(address + 'data/elevation.bin.gz', { method: 'HEAD' })
  assert.equal(r.status, 200)
  assert.equal(r.headers.get('Content-Encoding'), null)
})
test('Stadium, palace and two suburban examples have the expected district', async () => {
  const { Overlay } = await import('../src/overlay.js')
  const overlay = Object.create(Overlay.prototype)
  overlay.areas = json('districts.json.gz')
  assert.equal(overlay.areas.length, 52)
  assert.equal(overlay.areas.filter((a) => a.level === 9).length, 18)
  for (const i of [0, 3, 13, 14]) {
    const p = POIS[i]
    assert.equal(overlay.closest(p.x, p.y), p.area)
  }
})

test('2025 roof triangles and canopy points are complete', () => {
  const info = json('survey/index.json')
  assert.equal(gunzipSync(data('survey/terrain.gz')).length, 1792 * 2304 * 2)
  let roofs = 0,
    ridges = 0,
    triangles = 0,
    plants = 0
  for (const key of info.tiles) {
    const cell = json('survey/' + key + '.json.gz')
    assert.equal(cell.plants.length % 3, 0)
    plants += cell.plants.length / 3
    for (const [h, depth, points, index, edge] of Object.values(cell.roofs)) {
      roofs++
      assert(h > 0)
      if (!points) continue
      ridges++
      assert(depth > 0 && points.length % 3 === 0 && edge.length % 2 === 0 && index.length % 3 === 0)
      assert(index.every((i) => i >= 0 && i < points.length / 3))
      assert(edge.every((i) => i >= 0 && i < points.length / 3))
      triangles += index.length / 3 + edge.length
    }
  }
  assert.deepEqual(
    [roofs, ridges, triangles, plants],
    [info.roofs, info.ridges, info.triangles, info.canopies]
  )
})
test('Station, towers, museum and worksite meshes have finite coordinates and unique picks', async () => {
  const { towers } = await import('../src/towers.js'),
    { projects } = await import('../src/projects.js')
  const all = [...towers({}).children, ...projects({}).children]
  const ids = new Set()
  for (const m of all) {
    assert(m.geometry.attributes.position.array.every(Number.isFinite))
    const id = m.userData.poiId
    assert(POIS[id] && !ids.has(id))
    ids.add(id)
    assert(Math.hypot(m.position.x - POIS[id].x, m.position.y - POIS[id].y) < 65)
  }
  assert.deepEqual(
    [...ids].sort((a, b) => a - b),
    [1, 2, 6, 10, 17, 18, 19, 20, 24]
  )
})
test('Transit square, tram camera and street furniture conform to their data', async () => {
  const stop = json('transit-stops.geojson').features.find(
    (f) => f.properties.name === 'Rondo ONZ' && f.properties.code === 'C10'
  )
  const [x, y] = xy(...stop.geometry.coordinates)
  assert(Math.hypot(x - POIS[22].x, y - POIS[22].y) < 20)
  const count = [0, 0, 0, 0, 0, 0]
  for (const cell of Object.values(json('streets/public.json.gz'))) {
    assert.equal(cell.length % 5, 0)
    for (let i = 2; i < cell.length; i += 5) count[cell[i]]++
  }
  assert.deepEqual(count, [0, 27369, 12724, 9667, 4770, 152569])
  const { tramCamera } = await import('../src/streets.traffic.js')
  const a = { d: 200, v: 8 },
    path = {
      rail: true,
      tracks: [{ actors: [a], dir: 1 }],
      len: 1000,
      camber: [0, 0],
      s: [0, 0, 0, 0, 3, 1, 25, 0, 1000, 0, 0, 1000, 3, 1, 25, 0]
    }
  const pose = tramCamera([path], { x: 0, y: 0 })
  assert.equal(pose().x, 200)
  a.d += 20
  assert.equal(pose().x, 220)
  a.d = 989
  assert.equal(pose(), undefined)
})
test('PL and EN interface with independent data dates', async () => {
  const { L, choose, simple } = await import('../src/locale.js')
  globalThis.document = { documentElement: {} }
  globalThis.localStorage = { setItem() {} }
  try {
    choose('en')
    assert.equal(POIS[0].desc, 'Palace of Culture and Science')
    choose('pl')
    assert.equal(POIS[0].desc, 'Pałac Kultury i Nauki')
    assert.equal(L('PL', 'EN'), 'PL')
    assert.equal(simple('Łódź'), 'lodz')
    assert.equal(json('transit.json').date, '2026-12-22')
    assert.equal(json('roofmesh/index.json').survey, 2012)
    assert.equal(json('survey/index.json').year, 2025)
  } finally {
    delete globalThis.document
    delete globalThis.localStorage
  }
})
