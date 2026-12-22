import fs from 'node:fs'
import { PMTiles } from 'pmtiles'
import { VectorTile } from '@mapbox/vector-tile'
import { PbfReader } from 'pbf'
import { tile, NW, C, xy } from '../../src/geo.js'

const data = fs.readFileSync(new URL('../../public/data/buildings.pmtiles', import.meta.url))
const source = {
  getKey: () => 'buildings',
  getBytes: async (start, length) => ({
    data: data.buffer.slice(data.byteOffset + start, data.byteOffset + start + length)
  })
}
const archive = new PMTiles(source)
const result = {}
for (const [id, lon, lat] of [
  [61223374, 21.00244, 52.22998],
  [734983584, 21.00314, 52.2288]
]) {
  const [x0, y0] = xy(lon, lat),
    [i0, j0] = tile(x0, y0, 15)
  const parts = []
  const c = Math.cos(0.335),
    s = Math.sin(0.335)
  for (let i = i0 - 1; i <= i0 + 1; i++)
    for (let j = j0 - 1; j <= j0 + 1; j++) {
      const block = await archive.getZxy(15, i, j)
      if (!block) continue
      const layer = new VectorTile(new PbfReader(new Uint8Array(block.data))).layers.building
      const [u, v] = NW(i, j, 15)
      for (let n = 0; n < (layer?.length || 0); n++) {
        const ft = layer.feature(n),
          p = ft.properties
        if ((p.group || ft.id) !== id || (!p.group && id === 734983584)) continue
        const D = C / 32768 / ft.extent
        const loop = ft
          .loadGeometry()[0]
          .slice(0, -1)
          .map((pt) => {
            const x = u + pt.x * D - x0,
              y = v - pt.y * D - y0
            return [+(x * c + y * s).toFixed(2), +(y * c - x * s).toFixed(2)]
          })
        parts.push([ft.id, +p.render_min_height.toFixed(2), +p.render_height.toFixed(2), loop, p.roof_shape])
      }
    }
  result[id] = parts
}
process.stdout.write(JSON.stringify(result))
