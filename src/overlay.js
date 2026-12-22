import { elev } from './terrain.js'
import { xy, ll, clamp, compressed } from './geo.js'
import { DISTRICTS, POIS } from './presets.js'
import { Matrix4 } from 'three'
const colors = { bus: '#ffbb7a', tram: '#ff818d', metro: '#6affdd', rail: '#88caff' }
const zones = ['', '#6efcda', '#ffbd85']
function inside(x, y, poly) {
  let ok = false
  for (let ring of poly)
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      let a = ring[i],
        b = ring[j]
      if (a[1] > y !== b[1] > y && x < ((b[0] - a[0]) * (y - a[1])) / (b[1] - a[1]) + a[0]) ok = !ok
    }
  return ok
}
function line(arr) {
  let l = Infinity,
    b = Infinity,
    r = -Infinity,
    t = -Infinity
  let pts = arr.map((p) => {
    const [x, y] = xy(...p)
    l = Math.min(x, l)
    r = Math.max(x, r)
    t = Math.max(t, y)
    b = Math.min(y, b)
    return [x, y]
  })
  return { pts, l, b, r, t }
}
export const fit = (a, padding = 1.28) => {
  let l = Math.min(...a.map((o) => o.l)),
    b = Math.min(...a.map((o) => o.b)),
    r = Math.max(...a.map((o) => o.r)),
    t = Math.max(...a.map((o) => o.t))
  return {
    x: (l + r) * 0.5,
    y: (b + t) * 0.5,
    z: 0,
    r: clamp(Math.max(((r - l) * innerHeight) / innerWidth, t - b) * 1.31 * padding, 690, 215000),
    yaw: 0,
    tilt: 0
  }
}
export class Overlay {
  constructor(w, icon, pick) {
    this.w = w
    this.canvas = document.getElementById('routes')
    this.ctx = this.canvas.getContext('2d')
    this.stops = []
    this.zones = []
    this.routeList = []
    this.hits = []
    this.districts = [...DISTRICTS]
    this.modes = new Set(['metro', 'rail', 'tram', 'bus'])
    this.labels = POIS.map((d) => {
      const el = document.createElement('button')
      el.className = 'tag'
      el.innerHTML = icon(d.icon) + '<span>' + d.name + '</span><b></b>'
      el.onclick = () => pick(d)
      document.querySelector('#markers').append(el)
      return el
    })
    this.ready = this.load().then(() => {
      w.dirty = true
    })
  }
  async load() {
    const [z, s, l, t] = await Promise.all(
      ['zones.geojson', 'transit-stops.geojson', 'transit-routes.geojson', 'transit.json'].map((p) =>
        fetch('./data/' + p).then((r) => r.json())
      )
    )
    this.zones = z.features.map((f) => ({
      zone: f.properties.zone,
      raw: f.geometry.coordinates,
      paths: f.geometry.coordinates.flatMap((poly) => poly.map(line))
    }))
    this.stops = s.features.map((f) => {
      const [lon, lat] = f.geometry.coordinates,
        [x, y] = xy(lon, lat)
      return { ...f.properties, lon, lat, x, y, routes: f.properties.lines.split(',') }
    })
    this.routeList = l.features.map((f) => ({ ...f.properties, paths: f.geometry.coordinates.map(line) }))
    this.districts.push(
      ...t.municipalities.filter((m) => m.name !== 'Warszawa').map((m) => [m.name, ...m.point])
    )
    this.towns = t.municipalities
    this.areas = await compressed('./data/districts.json.gz')
  }
  zoneAt(lon, lat) {
    for (let z of this.zones) if (z.raw.some((p) => inside(lon, lat, p))) return z.zone
    return ''
  }
  closest(x, y) {
    const [lon, lat] = ll(x, y)
    for (const area of this.areas || []) {
      const [w, s, e, n] = area.bounds
      if (lon >= w && lon <= e && lat >= s && lat <= n && area.coords.some((poly) => inside(lon, lat, poly)))
        return area.name
    }
    let dist = Infinity,
      result = ''
    for (let [name, l, b] of this.districts) {
      let [u, v] = xy(l, b),
        d = (u - x) ** 2 + (v - y) ** 2
      if (d < dist) {
        dist = d
        result = name
      }
    }
    return result
  }
  streetAt(x, y) {
    for (const [x0, y0, theta, half, road] of this.streetHits || []) {
      const dx = x - x0,
        dy = y - y0
      if (
        Math.abs(Math.cos(theta) * dx + Math.sin(theta) * dy) < half + 5 &&
        Math.abs(Math.cos(theta) * dy - Math.sin(theta) * dx) < 11
      )
        return road
    }
  }
  streetLabels(ctx, project, busy, w, h) {
    const candidates = [],
      used = new Set()
    ctx.save()
    ctx.font = '650 11.5px "Manrope Variable", sans-serif'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.strokeStyle = 'rgba(6,15,23,.82)'
    ctx.lineWidth = 3.5
    ctx.lineJoin = 'round'
    ctx.fillStyle = '#f0f7fa'
    for (const chunk of this.w.city.ready.values()) {
      if (!chunk.visible) continue
      for (const road of chunk.streets) {
        let [name, x, y, X, Y, power] = road
        const a = project(x, y, elev(x, y) + 1),
          b = project(X, Y, elev(X, Y) + 1)
        if (!a || !b) continue
        let u = (a[0] + b[0]) / 2,
          v = (a[1] + b[1]) / 2
        if (u < 80 || u > w - 104 || v < 130 || v > h - 148) continue
        let dist = Math.hypot(u - w / 2, v - h / 2)
        if (Math.hypot(a[0] - b[0], a[1] - b[1]) < 5.4 * name.length + 14) continue
        let theta = Math.atan2(b[1] - a[1], b[0] - a[0])
        if (Math.abs(theta) > Math.PI / 2) theta += Math.PI
        candidates.push([u, v, theta, road, dist - 150 * power])
      }
    }
    for (const [u, v, theta, road] of candidates.sort((a, b) => a[4] - b[4])) {
      if (this.streetHits.length >= (w < 680 ? 4 : 10)) break
      const name = road[0]
      if (used.has(name) || busy.some(([x, y]) => Math.abs(u - x) < 160 && Math.abs(v - y) < 95)) continue
      const radius = ctx.measureText(name).width * 0.5
      if (u - radius < 10 || u + radius > w - 55) continue
      ctx.save()
      ctx.translate(u, v)
      ctx.rotate(theta)
      ctx.strokeText(name, 0, 0)
      ctx.fillText(name, 0, 0)
      ctx.restore()
      used.add(name)
      busy.push([u, v])
      this.streetHits.push([u, v, theta, radius, road])
    }
    ctx.restore()
  }
  hit(x, y) {
    let best = 15,
      d
    for (let [u, v, p] of this.hits) {
      let l = Math.hypot(u - x, v - y)
      if (l < best) {
        best = l
        d = p
      }
    }
    return d
  }
  draw() {
    const w = this.w,
      { x, y, r, tilt } = w.view,
      screenW = innerWidth,
      screenH = innerHeight
    const { network, zones: zoneOn } = w.flags
    const labels = w.flags.labels && !w.ride
    const el = this.canvas,
      c = this.ctx,
      dpr = Math.min(devicePixelRatio, 2)
    if (el.width !== Math.round(screenW * dpr) || el.height !== Math.round(screenH * dpr)) {
      el.width = Math.round(screenW * dpr)
      el.height = Math.round(screenH * dpr)
      c.setTransform(dpr, 0, 0, dpr, 0, 0)
    }
    c.clearRect(0, 0, screenW, screenH)
    this.hits = []
    const mat = new Matrix4().multiplyMatrices(w.cam.projectionMatrix, w.cam.matrixWorldInverse).elements
    const project = (a, b, h = 1) => {
      const d = a * mat[3] + b * mat[7] + mat[15] + h * mat[11]
      if (d <= 5) return
      return [
        (1 + (a * mat[0] + b * mat[4] + mat[12] + h * mat[8]) / d) * screenW * 0.5,
        (1 - (a * mat[1] + b * mat[5] + mat[13] + h * mat[9]) / d) * screenH * 0.5
      ]
    }
    const inRange = ({ l, b, r: R, t }) => l < x + 4 * r && R > x - 4 * r && t > y - 4 * r && b < y + 4 * r
    function path({ pts }) {
      let start = true
      for (let p of pts) {
        let u = project(p[0], p[1], elev(p[0], p[1]))
        if (!u) {
          start = true
          continue
        }
        if (start) {
          c.moveTo(...u)
          start = false
        } else c.lineTo(...u)
      }
    }
    if (zoneOn) {
      for (let z of [...this.zones].reverse()) {
        c.beginPath()
        for (let p of z.paths) if (inRange(p)) path(p)
        c.strokeStyle = zones[z.zone]
        c.lineWidth = 2
        c.stroke()
        if (tilt < 54) {
          c.fillStyle =
            zones[z.zone] +
            (z.zone === this.selected ? '55' : this.selected && this.selected !== '0' ? '0b' : '25')
          c.fill('evenodd')
        }
      }
    }
    if (network || this.route) {
      c.lineJoin = 'round'
      c.lineCap = 'round'
      for (let mode of ['bus', 'rail', 'tram', 'metro']) {
        if (this.route ? this.route.mode !== mode : !this.modes.has(mode)) continue
        c.beginPath()
        for (let l of this.route ? [this.route] : this.routeList) {
          if (l.mode !== mode) continue
          for (let p of this.route ? l.paths : l.paths.slice(0, 1)) if (inRange(p)) path(p)
        }
        const lw = this.route ? 3.7 : mode === 'metro' ? 3 : mode === 'bus' ? 1.1 : 1.75
        c.lineWidth = lw + 2.6
        c.strokeStyle = '#02132386'
        c.stroke()
        c.lineWidth = lw
        c.strokeStyle = colors[mode] + (this.route ? 'ff' : mode === 'bus' ? '9b' : 'd7')
        c.stroke()
      }
      for (let s of this.stops) {
        if (
          this.route
            ? !s.routes.includes(this.route.id)
            : !this.modes.has(s.mode) || (r > 4900 && s.mode !== 'metro' && s.mode !== 'rail')
        )
          continue
        let pt = project(s.x, s.y, elev(s.x, s.y) + 4)
        if (!pt || pt[0] < 0 || pt[0] > screenW || pt[1] < 0 || pt[1] > screenH) continue
        const radius = this.route ? 3.6 : r < 1900 ? 4 : s.mode === 'metro' ? 3.6 : 2.5
        c.beginPath()
        c.arc(...pt, radius, 0, Math.PI * 2)
        c.fillStyle = colors[s.mode]
        c.fill()
        c.strokeStyle = '#0a1525'
        c.lineWidth = 1.5
        c.stroke()
        this.hits.push([...pt, s])
      }
    }
    const busy = [],
      small = screenW < 680
    if (r > 5000 && labels) {
      c.font = '600 12px "Manrope Variable"'
      c.textAlign = 'center'
      c.shadowColor = '#03070e'
      c.shadowBlur = 4
      c.fillStyle = '#f0f9ff'
      c.strokeStyle = '#09131f99'
      c.lineWidth = 3
      for (let [n, a, b] of [['Warszawa', 21.006, 52.231], ...this.districts]) {
        if (r > 40000 && DISTRICTS.some((u) => u[0] === n)) continue
        let pt = project(...xy(a, b))
        if (!pt || pt[1] < 80 || pt[1] > screenH - 120 || pt[0] < 20 || pt[0] > screenW - 32) continue
        if (busy.some((p) => Math.abs(p[0] - pt[0]) < 92 && Math.abs(p[1] - pt[1]) < 24)) continue
        c.strokeText(n, ...pt)
        c.fillText(n, ...pt)
        busy.push(pt)
      }
      c.shadowBlur = 0
    }
    let shown = 0
    this.labels.forEach((node, k) => {
      const p = POIS[k],
        d = Math.hypot(p.x - x, p.y - y)
      let pt = project(p.x, p.y, elev(p.x, p.y) + (w.flags.buildings ? p.h : 1))
      let ok = labels && !network && !this.route && pt && r < 7400 && d < r * 1.58 && shown < (small ? 2 : 4)
      if (ok) {
        const [a, b] = pt
        ok =
          a > (small ? 75 : 98) &&
          a < screenW - (small ? 76 : 114) &&
          b > (small ? 185 : 135) &&
          b < screenH - 140 &&
          !busy.some((v) => Math.abs(v[0] - a) < 195 && Math.abs(v[1] - b) < 94)
        if (ok) {
          busy.push(pt)
          shown++
          node.style.left = a + 'px'
          node.style.top = b + 'px'
        }
      }
      node.hidden = !ok
    })
    this.streetHits = []
    if (labels && !network && !this.route && r < (tilt < 34 ? 2100 : 660) && tilt < 40 && screenH > 440)
      this.streetLabels(c, project, busy, screenW, screenH)
    if (this.pin) {
      const { x: a, y: b, h } = this.pin
      let pt = project(a, b, h || 1)
      if (pt) {
        c.strokeStyle = '#66ffdb'
        c.lineWidth = 1.6
        c.beginPath()
        c.arc(...pt, 9, 0, Math.PI * 2)
        c.stroke()
        c.fillStyle = '#8fffea'
        c.beginPath()
        c.arc(...pt, 3, 0, Math.PI * 2)
        c.fill()
      }
    }
  }
}
