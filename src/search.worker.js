import { compressed } from './geo.js'
const norm = (s) =>
  s
    .toLowerCase()
    .replaceAll('ł', 'l')

    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .trim()
let items = [],
  ready = false
onmessage = async (e) => {
  const { base, q, lon, lat } = e.data
  if (base) {
    const places = await compressed(base + 'places.json.gz')
    for (let [n, a, b, t] of places) items.push([norm(n), n, a, b, t])
    const dict = await compressed(base + 'addresses.json.gz')
    for (let [n, x, y, town] of dict) items.push([norm(n), n, x, y, 'address', town, town ? norm(town) : ''])
    ready = true
    postMessage({ ready: true })
    return
  }
  if (!ready) return
  const matches = []
  for (let p of items) {
    let at = p[0].indexOf(q)
    if (at < 0 && p[6] && q.startsWith(p[0] + ' ') && p[6].includes(q.slice(p[0].length + 1))) at = 0
    if (at < 0) continue
    let rank =
      (at === 0 ? (p[0] === q ? 0 : 2) : 4) + Math.min((p[2] - lon) ** 2 * 0.38 + (p[3] - lat) ** 2, 1.8)
    matches.push({ p, rank })
  }
  matches.sort((a, b) => a.rank - b.rank)
  postMessage({ q, result: matches.slice(0, 12).map((m) => m.p) })
}
