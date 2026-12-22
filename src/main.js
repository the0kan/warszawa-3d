import { tramCamera } from './streets.traffic.js'
import './style.css'
import { terrain, altitude, elev } from './terrain.js'
import { World, homeView } from './world.js'
import { Overlay, fit } from './overlay.js'
import { POIS } from './presets.js'
import { ll, xy } from './geo.js'
import {
  L,
  locale,
  choose,
  simple,
  esc,
  number,
  coordinate,
  hhmm,
  inWarsaw,
  iso,
  mode,
  modes,
  category,
  zone
} from './locale.js'
import {
  createElement,
  MapPin,
  Layers,
  Map,
  ChevronRight,
  ChevronLeft,
  TrainFront,
  TramFront,
  TrainFrontTunnel,
  Bus,
  Volleyball,
  Trees,
  Plane,
  Landmark,
  Castle,
  Building2,
  Sun,
  Sunrise,
  Sunset,
  Moon,
  Waves,
  Search,
  X,
  Plus,
  Minus,
  House,
  Orbit,
  Maximize,
  Minimize,
  Camera,
  Info,
  Play,
  Pause,
  LocateFixed,
  Route,
  Eye,
  Car,
  Film,
  Square,
  ArrowUpRight,
  ArrowUp,
  Clock3,
  Focus,
  CalendarDays,
  Signpost,
  Navigation,
  Mouse,
  ArrowLeftRight,
  Mountain,
  Settings2,
  TowerControl
} from 'lucide'
const symbols = {
  MapPin,
  Layers,
  Map,
  ChevronRight,
  ChevronLeft,
  TrainFront,
  TramFront,
  TrainFrontTunnel,
  Bus,
  Volleyball,
  Trees,
  Plane,
  Landmark,
  Castle,
  Building2,
  Sun,
  Sunrise,
  Sunset,
  Moon,
  Waves,
  Search,
  X,
  Plus,
  Minus,
  House,
  Orbit,
  Maximize,
  Minimize,
  Camera,
  Info,
  Play,
  Pause,
  LocateFixed,
  Route,
  Eye,
  Car,
  Film,
  Square,
  ArrowUpRight,
  ArrowUp,
  Clock3,
  Focus,
  CalendarDays,
  Signpost,
  Navigation,
  Mouse,
  ArrowLeftRight,
  Mountain,
  Settings2,
  TowerControl
}
const icon = (k) => createElement(symbols[k] || MapPin).outerHTML
const $ = (id) => document.getElementById(id)
const btn = (id, k, title, text = '', cls = '') =>
  '<button id="' +
  id +
  '" class="' +
  cls +
  '" title="' +
  esc(title) +
  '" aria-label="' +
  esc(title) +
  '">' +
  (k ? icon(k) : '') +
  (text ? '<span>' + esc(text) + '</span>' : '') +
  '</button>'
const on = (id, fn) => ($(id).onclick = fn)
const value = (id, v) => {
  if ($(id) && $(id).textContent !== v) $(id).textContent = v
}
const pressed = (id, b) => $(id)?.setAttribute('aria-pressed', String(!!b))
const city = () => L('Warszawa', 'Warsaw')
const atlas = () => L('Atlas 3D', '3D Atlas')
const pathLink = (url, name) =>
  '<a target="_blank" rel="noopener" href="' + esc(url) + '">' + esc(name) + icon('ArrowUpRight') + '</a>'
const row = (a, b) => '<div class="stat"><span>' + esc(a) + '</span><strong>' + esc(b) + '</strong></div>'
const caption = (s) => '<h3>' + esc(s) + '</h3>'
const warn = (s) => '<p class="note">' + esc(s) + '</p>'
const setLang = (v) => {
  choose(v)
  $('view').ariaLabel = city() + ' 3D'
}
setLang(L('pl', 'en'))
$('splash').querySelector('strong').textContent = city()
$('splash').querySelector('span').textContent = atlas().toUpperCase()
await terrain().catch(console.warn)
let w
try {
  w = new World($('view'))
} catch (err) {
  $('splash').innerHTML =
    '<strong>' +
    L('Nie udało się uruchomić 3D', '3D unavailable') +
    '</strong><p>' +
    L('Włącz WebGL 2 i odśwież stronę.', 'Enable WebGL 2 and reload.') +
    '</p>'
  throw err
}
const o = new Overlay(w, icon, (p) => visit(p, true))
o.selected = '0'
let panel = '',
  selected = -1,
  tour = false,
  phase = 0,
  advance = 0,
  previous = '',
  worker,
  ready = false,
  queryTimer,
  workerItems = [],
  pickList = [],
  toastTimer
const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches
function paint() {
  $('hud').innerHTML = `
 <header>
  <div class="brand"><img alt="" src="./mark.svg"><div><strong>${city()}</strong><small>${atlas()} &nbsp; / &nbsp; 2026</small></div></div>
  <div id="finder" class="glass">${icon('Search')}<input id="query" type="search" autocomplete="off" spellcheck="false" aria-label="${L('Szukaj', 'Search')}" placeholder="${L('Szukaj miejsc, adresów i linii', 'Search places, addresses and lines')}"><kbd>/</kbd></div>
  <nav><div class="glass segmented">${btn('pl', '', 'Polski', 'PL')}${btn('en', '', 'English', 'EN')}</div>
  ${btn('coverage', 'Map', L('Strefy biletowe', 'Fare zones'), L('Strefy', 'Zones'), 'glass')}
  ${btn('layers', 'Layers', L('Warstwy', 'Layers'), L('Warstwy', 'Layers'), 'glass')}</nav>
 </header>
 <aside>
 ${btn('compass', 'Navigation', L('Ustaw północ', 'Face north'), '', 'glass')}
 <div class="glass stack">${btn('near', 'Plus', L('Przybliż', 'Zoom in'))}${btn('far', 'Minus', L('Oddal', 'Zoom out'))}</div>
 <div class="glass stack">${btn('plan', '', L('Zmień perspektywę', 'Change perspective'), '2D')}${btn('spin', 'Orbit', L('Obrót kamery', 'Orbit camera'))}${btn('reset', 'House', L('Widok początkowy', 'Home view'))}</div>
 </aside>
 <footer>
 <div class="location"><small id="district"></small>
 <button id="explore" aria-label="${L('Odkryj miejsca', 'Explore places')}"><strong id="place"></strong>${icon('ChevronRight')}</button>
 <div id="coords"></div>
 <div class="itinerary"><div class="glass">${btn('back', 'ChevronLeft', L('Poprzednie miejsce', 'Previous place'))}${btn('catalog', 'MapPin', L('Miejsca', 'Places'), L('Miejsca', 'Places'))}${btn('next', 'ChevronRight', L('Następne miejsce', 'Next place'))}</div>
 ${btn('tour', 'Film', L('Lot nad miastem', 'City flyover'), L('Przelot', 'Flyover'), 'amber')}
 ${btn('ride', 'TramFront', L('Śledź tramwaj', 'Follow a tram'), '', 'glass')}</div></div>
 <div class="time glass">
 ${btn('play', 'Play', L('Animacja słońca', 'Animate sunlight'))}
 <button id="when"><strong id="clock"></strong><small id="date"></small></button>
 <input type="range" min="0" max="1439" step="1" id="slider" aria-label="${L('Pora dnia', 'Time of day')}">
 ${btn('light', 'Sun', L('Światło i data', 'Sunlight and date'))}</div>
 <div class="utility glass">${btn('shot', 'Camera', L('Zapisz widok PNG', 'Save PNG'))}${btn('full', 'Maximize', L('Pełny ekran', 'Full screen'))}${btn('about', 'Info', L('Sterowanie i źródła', 'Controls and sources'))}</div>
 </footer>
 <div class="credit">© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> · GUGiK · m.st. Warszawa · ZTM</div>
 <section id="panel" class="glass" hidden></section>
 <div id="toast" class="glass" role="status" hidden></div>
 <button id="activeLine" class="glass" hidden></button>`
  for (const id of ['pl', 'en']) {
    pressed(id, L('pl', 'en') === id)
    on(id, () => {
      close()
      setLang(id)
      paint()
    })
  }
  on('reset', home)
  on('near', () => zoom(0.68))
  on('far', () => zoom(1.47))
  on('compass', () => {
    cancel()
    w.fly({ yaw: 0 }, 690)
  })
  on('plan', () => {
    cancel()
    w.fly(w.view.tilt < 9 ? { tilt: 60, z: 12, r: Math.min(w.view.r, 3900) } : { tilt: 0, yaw: 0, z: 0 }, 860)
  })
  on('spin', () => {
    let start = !w.orbit
    cancel()
    w.orbit = start
    sync()
  })
  on('layers', () => toggle('layers', layers))
  on('coverage', () => toggle('coverage', coverage))
  on('catalog', catalog)
  on('explore', catalog)
  on('back', () => visit(POIS[(selected < 0 ? POIS.length - 1 : selected + POIS.length - 1) % POIS.length]))
  on('next', () => visit(POIS[(selected + 1) % POIS.length]))
  on('tour', () => (tour ? cancel() : startTour()))
  on('ride', ride)
  on('play', () => {
    w.play = !w.play
    sync()
  })
  on('light', () => toggle('time', timePanel))
  on('when', () => toggle('time', timePanel))
  $('slider').oninput = (e) => setHour(+e.target.value / 60)
  on('shot', capture)
  on('about', () => toggle('about', info))
  on('full', async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen()
      else await document.documentElement.requestFullscreen()
    } catch {
      notice(L('Pełny ekran jest niedostępny', 'Full screen is unavailable'))
    }
  })
  on('activeLine', () => {
    if (o.route) o.route = null
    else w.flags.zones = false
    sync()
  })
  $('query').onfocus = () => {
    startSearch()
    search()
  }
  $('query').oninput = () => {
    workerItems = []
    search()
  }
  $('query').onkeydown = (e) => {
    if (e.key === 'Enter' || e.key === 'ArrowDown') {
      e.preventDefault()
      const r = $('panel').querySelector('.item')
      if (e.key === 'Enter') r?.click()
      else r?.focus()
    }
  }
  sync()
}
function sync() {
  w.dirty = true
  pressed('ride', w.ride)
  $('ride').innerHTML = icon(w.ride ? 'Square' : 'TramFront')
  $('ride').title = $('ride').ariaLabel = w.ride
    ? L('Zakończ przejazd', 'End ride')
    : L('Śledź tramwaj', 'Follow a tram')
  pressed('spin', w.orbit)
  pressed('tour', tour)
  pressed('play', w.play)
  $('play').innerHTML = icon(w.play ? 'Pause' : 'Play')
  $('full').innerHTML = icon(document.fullscreenElement ? 'Minimize' : 'Maximize')
  $('tour').innerHTML =
    icon(tour ? 'Square' : 'Film') +
    '<span>' +
    (tour ? L('Zatrzymaj', 'Stop') : L('Przelot', 'Flyover')) +
    '</span>'
  $('tour').ariaLabel = tour ? L('Zatrzymaj przelot', 'Stop flyover') : L('Lot nad miastem', 'City flyover')
  $('activeLine').hidden = !o.route && !w.flags.zones
  if (!o.route && w.flags.zones)
    $('activeLine').innerHTML =
      icon('Map') + 'WTP · ' + zone(o.selected === '0' ? '1+2' : o.selected) + icon('X')
  if (o.route)
    $('activeLine').innerHTML =
      icon(modes[o.route.mode]) + esc(mode(o.route.mode) + ' ' + o.route.id) + icon('X')
  previous = ''
  frame()
}
function frame() {
  o.draw()
  const { x, y, yaw, tilt } = w.view,
    [lon, lat] = ll(x, y)
  $('compass').firstChild.style.transform = 'rotate(' + (-yaw - 45) + 'deg)'
  $('plan').firstChild.textContent = tilt < 9 ? '3D' : '2D'
  let key = [Math.round(x), Math.round(y), selected, w.view.r > 18000].join()
  if (previous !== key) {
    previous = key
    const p = POIS[selected],
      loc = o.closest(x, y),
      z = o.zoneAt(lon, lat)
    value('place', p?.name || loc || city())
    const overview = w.flags.zones && w.view.r > 18000
    value(
      'district',
      overview
        ? L('Transport publiczny', 'Public transport')
        : (z ? zone(z) + '   /   ' : '') + (p ? loc : city())
    )
    if (overview) value('place', zone(o.selected === '0' ? '1+2' : o.selected))
    value('coords', coordinate(lon, lat))
  }
  value('clock', hhmm(w.hour))
  const d = iso(w.date) + locale()
  if ($('date').dataset.id !== d) {
    value('date', w.date.toLocaleDateString(locale(), { day: '2-digit', month: 'short', year: 'numeric' }))
    $('date').dataset.id = d
  }
  const min = Math.floor(w.hour * 60 + 0.001)
  $('slider').value = min
  $('slider').style.setProperty('--pos', (min / 1439) * 100 + '%')
  const light =
    w.u.night.value > 0.6 ? 'Moon' : w.u.dusk.value > 0.4 ? (w.hour < 12 ? 'Sunrise' : 'Sunset') : 'Sun'
  if ($('light').dataset.icon !== light) {
    $('light').dataset.icon = light
    $('light').innerHTML = icon(light)
  }
}
function close() {
  if (!panel) return
  if (panel === 'search') {
    $('query').value = ''
    $('query').blur()
    workerItems = []
  }
  $('panel').hidden = true
  $('panel').replaceChildren()
  panel = ''
  o.pin = null
  w.dirty = true
}
function show(id, title, html, anchor = 'right') {
  if (panel !== id) close()
  panel = id
  let el = $('panel')
  el.hidden = false
  el.className = 'glass ' + anchor
  el.innerHTML =
    '<div class="heading"><h2>' +
    esc(title) +
    '</h2>' +
    btn('close', 'X', L('Zamknij', 'Close')) +
    '</div><div class="content">' +
    html +
    '</div>'
  on('close', close)
}
function toggle(id, fn) {
  if (panel === id) close()
  else fn()
}
function notice(s) {
  clearTimeout(toastTimer)
  value('toast', s)
  $('toast').hidden = false
  toastTimer = setTimeout(() => ($('toast').hidden = true), 3000)
}
function ride() {
  if (w.ride) {
    cancel()
    w.fly({ r: 310, tilt: 49, z: 8 })
    return
  }
  cancel()
  close()
  const track = w.flags.traffic && w.flags.roads && tramCamera(w.streets.traffic.active, w.view)
  if (!track) {
    notice(L('Szukam tramwaju w centrum…', 'Finding a tram in the centre…'))
    w.flags.traffic = w.flags.roads = true
    home()
    advance = setTimeout(() => {
      const result = tramCamera(w.streets.traffic.active, w.view)
      if (result) board(result)
      else
        notice(
          L(
            'Poczekaj na załadowanie torów i spróbuj ponownie.',
            'Wait for the tracks to load, then try again.'
          )
        )
    }, 2800)
  } else board(track)
}
function board(track) {
  const pose = track()
  if (!pose) return
  selected = -1
  o.route = null
  w.flags.network = w.flags.zones = false
  w.ride = track
  w.fly(pose, 1800)
  notice(L('Przejazd symulowany · przeciągnij, aby zakończyć', 'Simulated ride · drag to exit'))
  sync()
}
w.onendride = () => {
  w.fly({ r: 270, tilt: 53, z: 8 })
  sync()
}
function cancel() {
  w.ride = null
  clearTimeout(advance)
  w.cancel()
  tour = false
  sync()
}
function home() {
  cancel()
  close()
  o.route = null
  w.flags.zones = false
  w.flags.network = false
  selected = -1
  w.fly(homeView())
  sync()
}
function zoom(f) {
  cancel()
  w.zoom(f)
}
function visit(p, details = false) {
  cancel()
  close()
  selected = p.id
  w.fly(p.view)
  if (details) landmark(p)
}
function startTour() {
  cancel()
  close()
  o.route = null
  w.flags.network = false
  w.flags.zones = false
  tour = true
  phase = 0
  const sequence = [0, 18, 1, 10, 17, 22, 20, 2, 4, 8, 3, 5, 13, 14]
  function step() {
    if (!tour) return
    if (phase === sequence.length) {
      home()
      return
    }
    selected = sequence[phase++]
    w.fly(POIS[selected].view, 3250)
    sync()
    advance = setTimeout(
      () => {
        w.orbit = !reduced
        sync()
        advance = setTimeout(step, 7300)
      },
      reduced ? 30 : 3300
    )
  }
  step()
}
function attach(list) {
  pickList = list
  $('panel')
    .querySelectorAll('[data-i]')
    .forEach((b) => (b.onclick = () => pickList[+b.dataset.i].go()))
}
function items(list) {
  return list
    .map(
      ({ k, name, sub }, i) =>
        '<button data-i="' +
        i +
        '" class="item">' +
        icon(k) +
        '<span><strong>' +
        esc(name) +
        '</strong><small>' +
        esc(sub) +
        '</small></span>' +
        icon('ChevronRight') +
        '</button>'
    )
    .join('')
}
function poiItem(p) {
  return { k: p.icon, name: p.name, sub: p.area + ' · ' + p.desc, go: () => visit(p) }
}
function townItem([name, lon, lat]) {
  return { name, k: 'Map', sub: zone(o.zoneAt(lon, lat) || '—'), go: () => locate(name, lon, lat, '', 2080) }
}
function catalog() {
  toggle('places', () => {
    const list = POIS.map(poiItem).concat(o.districts.map(townItem))
    show('places', L('Odkryj miasto', 'Explore the city'), items(list), 'left')
    attach(list)
  })
}
function focus(v) {
  cancel()
  close()
  selected = -1
  w.fly(v)
}
function locate(name, lon, lat, sub, r = 387) {
  const [x, y] = xy(lon, lat)
  const v = { x, y, z: 9, r, yaw: 0, tilt: 48 }
  focus(v)
  detail(name, (sub ? warn(sub) : '') + locationRows(x, y), v, 15)
}
function startSearch() {
  if (worker) return
  worker = new Worker(new URL('./search.worker.js', import.meta.url), { type: 'module' })
  worker.onmessage = ({ data }) => {
    if (data.ready) ready = true
    if (panel !== 'search') return
    if (data.ready) search()
    else if (data.q === simple($('query').value)) {
      workerItems = data.result
      search(false)
    }
  }
  worker.postMessage({ base: new URL('./data/', location.href).href })
}
function search(update = true) {
  const q = simple($('query').value)
  const list = POIS.filter((p) => !q || simple(p.name + ' ' + p.desc).includes(q)).map(poiItem)
  if (q) {
    for (const a of o.districts) if (simple(a[0]).includes(q)) list.push(townItem(a))
    for (const r of o.routeList)
      if (simple(r.id) === q)
        list.unshift({
          k: modes[r.mode],
          name: mode(r.mode) + ' ' + r.id,
          sub: L('Trasa linii', 'Line route'),
          go: () => line(r)
        })
    const coords = q.match(/^(5[12]\.\d+)[, ]+\s*(2[01]\.\d+)$/)
    if (
      coords &&
      +coords[1] >= 51.816 &&
      +coords[1] <= 52.538 &&
      +coords[2] >= 20.442 &&
      +coords[2] <= 21.508
    )
      list.unshift({
        k: 'LocateFixed',
        name: q,
        sub: 'WGS 84',
        go: () => locate(q, +coords[2], +coords[1], 'WGS 84')
      })
    if (q.length > 1) {
      if (update && ready) {
        clearTimeout(queryTimer)
        queryTimer = setTimeout(() => {
          const [lon, lat] = ll(w.view.x, w.view.y)
          worker.postMessage({ q, lon, lat })
        }, 155)
      }
      for (const [, name, lon, lat, kind, town] of workerItems) {
        const sub = [category(kind), town].filter(Boolean).join(' · ')
        if (list.some((x) => x.name === name && x.sub === sub)) continue
        list.push({
          k: kind === 'address' ? 'House' : 'MapPin',
          name,
          sub,
          go: () => locate(name, lon, lat, sub)
        })
      }
      for (const s of o.stops.filter((s) => simple(s.name + ' ' + s.code).includes(q)).slice(0, 6))
        list.push({
          k: modes[s.mode],
          name: s.name + ' ' + s.code,
          sub: mode(s.mode) + ' · ' + zone(s.zone),
          go: () => stop(s, true)
        })
    }
  }
  show(
    'search',
    q ? L('Wyniki', 'Results') : L('Polecane miejsca', 'Suggested places'),
    list.length
      ? items(list.slice(0, 34))
      : warn(ready ? L('Brak wyników', 'No matches') : L('Wczytywanie…', 'Loading…')),
    'search'
  )
  attach(list)
}
const locationRows = (x, y) =>
  row(L('Okolica', 'Area'), o.closest(x, y)) + row('WGS 84', coordinate(...ll(x, y)))
function detail(name, html, v, h) {
  show(
    'detail',
    name,
    html + btn('focus', 'Focus', L('Wyśrodkuj', 'Centre view'), L('Wyśrodkuj', 'Centre view'), 'wide amber'),
    'left'
  )
  if (h !== undefined) o.pin = { x: v.x, y: v.y, h: elev(v.x, v.y) + h }
  w.dirty = true
  on('focus', () => focus(v))
}
function landmark(p) {
  const bespoke = [0, 1, 2, 3, 6, 8, 10, 17, 18, 19, 20, 24].includes(p.id)
  const info =
    p.id === 20 || p.id === 24
      ? L('Przybliżony stan budowy.', 'Approximate construction stage.')
      : bespoke
        ? L('Indywidualny model architektoniczny.', 'Custom architectural model.')
        : ''
  detail(p.name, warn(p.desc) + locationRows(p.x, p.y) + (info ? warn(info) : ''), p.view)
}
function line(r) {
  focus(fit(r.paths))
  w.flags.zones = false
  o.route = r
  sync()
}
function stop(s, move) {
  const v = { x: s.x, y: s.y, r: 320, yaw: 0, tilt: 37, z: 4 }
  if (move) {
    focus(v)
    w.flags.network = true
    o.modes.add(s.mode)
  }
  const routes = o.routeList.filter((r) => s.routes.includes(r.id))
  detail(
    s.name + ' ' + s.code,
    row('WTP', zone(s.zone)) +
      row(L('Rodzaj', 'Mode'), mode(s.mode)) +
      caption(L('Linie', 'Lines')) +
      '<div class="chips">' +
      routes.map((r, i) => btn('line' + i, '', r.name, r.id)).join('') +
      '</div>' +
      locationRows(s.x, s.y),
    v,
    2
  )
  routes.forEach((r, i) => on('line' + i, () => line(r)))
}
w.onpick = (p, x, y) => {
  if (panel && panel !== 'detail') {
    close()
    return
  }
  const s = o.hit(x, y)
  if (s) return stop(s)
  const road = o.streetAt(x, y)
  if (road) {
    const [name, a, b, c, d, , lanes, bridge] = road,
      x = (a + c) * 0.5,
      y = (b + d) * 0.5
    return detail(
      name,
      row(L('Rodzaj', 'Type'), bridge ? L('Most', 'Bridge') : L('Ulica', 'Street')) +
        row(L('Pasy ruchu', 'Lanes'), lanes || '—') +
        locationRows(x, y) +
        warn(
          L('Liczba pasów według OSM lub klasy drogi.', 'Lane counts come from OSM or a road class estimate.')
        ),
      { x, y, r: 234, z: 4, tilt: 42 },
      1
    )
  }
  const hit = w.flags.buildings ? w.city.find(w.ray) : null
  const special = w.special.visible ? w.ray.intersectObjects(w.special.children, false)[0] : null
  if (special && (!hit || special.distance <= hit.point.distanceTo(w.cam.position))) {
    const p = POIS[special.object.userData.poiId]
    if (p) return landmark(p)
  }
  if (hit?.data) {
    const [id, n, addr, type, h, src, x, y, min, roofYear, surveyYear, levels, inferredRoof] = hit.data
    const source =
      {
        scan: 'GUGiK · 2025',
        als: 'GUGiK · ' + (surveyYear || 'ALS'),
        osm: 'OpenStreetMap',
        levels: L('Szacunek z liczby pięter', 'Floor count estimate'),
        work: L('Szacunek na czas rozbiórki', 'Demolition estimate')
      }[src] || L('Szacunek', 'Estimated')
    return detail(
      n || addr || category(type),
      (n && addr ? warn(addr) : '') +
        row(L('Wysokość', 'Height'), number(h) + ' m') +
        (levels ? row(L('Kondygnacje', 'Storeys'), levels) : '') +
        row(L('Źródło wysokości', 'Height source'), source) +
        (inferredRoof ? row(L('Geometria dachu', 'Roof geometry'), L('Szacunek', 'Estimated')) : '') +
        (roofYear
          ? row(L('Geometria dachu', 'Roof geometry'), roofYear === 2012 ? 'Warszawa · 2012' : 'GUGiK · 2025')
          : '') +
        row(L('Teren n.p.m.', 'Ground elevation'), number(altitude(x, y)) + ' m') +
        locationRows(x, y) +
        row('OSM', (id % 2 ? 'relation/' : 'way/') + Math.floor(id / 2)),
      { x, y, z: h * 0.44, r: Math.max(164, h * 3.4), tilt: 64 },
      h + 1
    )
  }
  if (panel || !p) return close()
  detail(
    o.closest(p.x, p.y),
    row('WGS 84', coordinate(...ll(p.x, p.y))) +
      row(L('Wysokość terenu', 'Ground elevation'), number(altitude(p.x, p.y)) + ' m'),
    { x: p.x, y: p.y, r: 390, z: 4, tilt: 42 },
    1
  )
}
function switcher(key, k, label, isOn) {
  return (
    '<button class="switch" id="' +
    key +
    '" role="switch" aria-checked="' +
    isOn +
    '">' +
    icon(k) +
    esc(label) +
    '<i></i></button>'
  )
}
function layers() {
  const keys = [
    ['photo', 'Mountain', L('Ortofotomapa', 'Aerial imagery')],
    ['buildings', 'Building2', L('Budynki', 'Buildings')],
    ['trees', 'Trees', L('Drzewa', 'Trees')],
    ['roads', 'Signpost', L('Drogi i torowiska', 'Roads and tracks')],
    ['traffic', 'Car', L('Pojazdy i piesi', 'Vehicles and pedestrians')],
    ['labels', 'MapPin', L('Podpisy', 'Labels')],
    ['zones', 'Map', L('Strefy biletowe', 'Fare zones')],
    ['network', 'Route', L('Transport publiczny', 'Public transport')]
  ]
  show(
    'layers',
    L('Warstwy', 'Layers'),
    keys.map(([id, k, t]) => switcher(id, k, t, w.flags[id])).join('') +
      (w.flags.network
        ? '<div class="chips">' +
          Object.keys(modes)
            .map((k) => btn(k, modes[k], mode(k), mode(k)))
            .join('') +
          '</div>'
        : '') +
      caption(L('Zamglenie', 'Haze')) +
      '<input id="haze" aria-label="' +
      L('Zamglenie', 'Haze') +
      '" type="range" min="0" max="1.5" step=".01" value="' +
      w.u.foggy.value +
      '">' +
      warn(
        L(
          'Zbliż widok, aby zobaczyć ruch uliczny. Pojazdy są symulowane.',
          'Zoom in to see simulated vehicles.'
        )
      )
  )
  for (const [id] of keys)
    on(id, () => {
      w.flags[id] = !w.flags[id]
      if (id === 'roads' && !w.flags.roads) w.flags.traffic = false
      if (!w.flags.traffic && w.ride) cancel()
      if (id === 'traffic' && w.flags.traffic) w.flags.roads = true
      if (id === 'network') o.route = null
      w.shadow = true
      sync()
      layers()
    })
  if (w.flags.network)
    for (const k in modes) {
      pressed(k, o.modes.has(k))
      on(k, () => {
        if (o.modes.has(k)) o.modes.delete(k)
        else o.modes.add(k)
        pressed(k, o.modes.has(k))
        w.dirty = true
      })
    }
  $('haze').oninput = (e) => {
    w.u.foggy.value = +e.target.value
    w.dirty = true
  }
}
async function coverage() {
  await o.ready
  let choices = ['0', '1', '2'].map((n) => ({
    name: zone(n === '0' ? '1+2' : n),
    sub:
      n === '0'
        ? L('Wszystkie przystanki', 'All stops')
        : n === '1'
          ? L('Warszawa i okolice', 'Warsaw and surroundings')
          : L('Obszar podmiejski', 'Suburban area'),
    k: 'Map',
    go: () => {
      const paths = o.zones.filter((z) => n === '0' || String(z.zone) === n).flatMap((z) => z.paths)
      if (!paths.length) return
      focus(fit(paths, 1.19))
      o.selected = n
      w.flags.zones = true
      sync()
    }
  }))
  const towns = o.districts.slice(22).map(townItem)
  show(
    'coverage',
    L('Strefy biletowe WTP', 'WTP fare zones'),
    items(choices) +
      switcher('boundary', 'Eye', L('Pokaż granice', 'Show boundaries'), w.flags.zones) +
      warn(
        L(
          'Strefy przystanków pochodzą z GTFS. Granice obszarów są przybliżone.',
          'Stop zones come from GTFS. The shaded boundaries are approximate.'
        )
      ) +
      caption(L('Gminy', 'Municipalities')) +
      items(towns).replace(/data-i="(\d+)"/g, (_, i) => 'data-i="' + (+i + 3) + '"')
  )
  attach([...choices, ...towns])
  on('boundary', () => {
    w.flags.zones = !w.flags.zones
    sync()
    coverage()
  })
}
function setHour(h) {
  w.hour = h
  w.play = false
  w.sun()
  sync()
}
function timePanel() {
  const times = [
    ['Sunrise', L('Rano', 'Morning'), 8.25],
    ['Sun', L('Południe', 'Noon'), 12],
    ['Sunset', L('Zachód', 'Sunset'), 15.35],
    ['Moon', L('Noc', 'Night'), 21.5]
  ]
  show(
    'time',
    L('Pozycja słońca', 'Sun position'),
    '<input type="date" lang="' +
      locale() +
      '" id="day" aria-label="' +
      L('Data', 'Date') +
      '" value="' +
      iso(w.date) +
      '"><div class="lightGrid">' +
      times.map(([k, t], i) => btn('hour' + i, k, t, t)).join('') +
      '</div>' +
      btn('now', 'Clock3', L('Teraz', 'Now'), L('Aktualny czas w Warszawie', 'Current Warsaw time'), 'wide') +
      warn(
        L(
          'Data zmienia światło i cienie. Nie zmienia daty danych.',
          'The date changes sunlight and shadows. Map data stays fixed.'
        )
      ),
    'bottom'
  )
  $('day').onchange = (e) => {
    if (e.target.value) {
      w.date = new Date(e.target.value + 'T12:00:00')
      setHour(w.hour)
    }
  }
  on('now', () => {
    const { date, hour } = inWarsaw()
    w.date = date
    setHour(hour)
    timePanel()
  })
  times.forEach(([, t, h], i) =>
    on('hour' + i, () => {
      if (i === 2) {
        let lo = 12,
          hi = 23
        for (let j = 0; j < 12; j++) {
          w.hour = (lo + hi) / 2
          w.sun()
          if (w.u.sun.value.z > 0) lo = w.hour
          else hi = w.hour
        }
        h = lo
      }
      setHour(h)
    })
  )
}
function info() {
  show(
    'about',
    L('O atlasie', 'About the atlas'),
    caption(L('Sterowanie', 'Controls')) +
      row(L('Przesuwanie', 'Pan'), L('Przeciągnij', 'Drag')) +
      row(
        L('Obrót i pochylenie', 'Orbit and tilt'),
        L('Prawy przycisk / dwa palce', 'Right drag / two fingers')
      ) +
      row(L('Szczegóły', 'Inspect'), L('Kliknij obiekt', 'Select a feature')) +
      row(L('Szukaj / ukryj interfejs', 'Search / hide controls'), '/    ·    H') +
      row(L('Widok początkowy', 'Reset view'), 'Home') +
      caption(L('Pochodzenie danych', 'Data sources')) +
      row('OpenStreetMap · Geofabrik', '21.12.2026') +
      row('ZTM · GTFS', '22.12.2026') +
      row(L('Ortofotomapa centrum', 'Central orthophoto'), 'GUGiK · 2025') +
      row('GUGiK · NMT / NMPT', '2025') +
      row(L('Modele dachów', 'Roof models'), '2012 / 2025') +
      row('GUGiK · LoD1', '2011–2023') +
      warn(
        L(
          'Budynki i elewacje są rekonstrukcjami. Część wysokości oszacowano. Symulacja pojazdów nie pokazuje ruchu na żywo. Część drzew odtworzono z ortofotomapy. Poza centrum szczegółowość zależy od danych i połączenia z Geoportalem.',
          'Buildings and façades are reconstructions. Some heights are estimates. Vehicles are simulated. Some trees are inferred from aerial photographs. Outside the centre, detail depends on local coverage and access to Geoportal.'
        )
      ) +
      pathLink('https://www.openstreetmap.org/copyright', '© OpenStreetMap contributors') +
      pathLink('https://www.geoportal.gov.pl/', 'GUGiK / PZGiK') +
      pathLink('https://mapa.um.warszawa.pl/', 'm.st. Warszawa') +
      pathLink('https://mkuran.pl/gtfs/', 'GTFS · Mikołaj Kuranowski') +
      pathLink('https://www.wtp.waw.pl/', 'WTP / ZTM') +
      pathLink('https://github.com/tilezen/joerd', 'Mapzen / Tilezen')
  )
}
function capture() {
  const canvas = document.createElement('canvas'),
    v = $('view')
  canvas.width = v.width
  canvas.height = v.height
  w.lens.render(w.scene, w.cam)
  const ctx = canvas.getContext('2d')
  ctx.drawImage(v, 0, 0)
  ctx.drawImage($('routes'), 0, 0, v.width, v.height)
  ctx.font = '14px sans-serif'
  ctx.shadowBlur = 4
  ctx.shadowColor = 'black'
  ctx.fillStyle = 'white'
  ctx.fillText('© OpenStreetMap contributors · GUGiK · m.st. Warszawa · ZTM', 16, v.height - 16, v.width - 32)
  canvas.toBlob((b) => {
    if (!b) return
    let a = document.createElement('a')
    a.download = 'Warszawa-' + iso(w.date) + '-' + hhmm(w.hour).replace(':', '') + '.png'
    a.href = URL.createObjectURL(b)
    a.click()
    setTimeout(() => URL.revokeObjectURL(a.href), 30000)
  })
}
document.addEventListener('keydown', (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey) return
  if (e.key === 'Escape') {
    if (panel) close()
    else {
      document.body.classList.remove('clean')
      cancel()
      o.route = null
      sync()
    }
    return
  }
  if (e.target.tagName === 'INPUT') return
  const k = e.key.toLowerCase(),
    arrows = { arrowup: [0, 80], arrowdown: [0, -80], arrowleft: [-80, 0], arrowright: [80, 0] }
  if (k === '/') {
    e.preventDefault()
    $('query').focus()
  }
  if (k === 'h') document.body.classList.toggle('clean')
  if (k === 'home') home()
  if (k === '+' || k === '=') zoom(0.7)
  if (k === '-') zoom(1.43)
  if (arrows[k]) {
    e.preventDefault()
    if (e.target.classList.contains('item')) {
      const a = [...$('panel').querySelectorAll('.item')]
      a[a.indexOf(e.target) + (k === 'arrowdown' ? 1 : -1)]?.focus()
    } else {
      cancel()
      selected = -1
      w.pan(...arrows[k])
    }
  }
})
w.onmotion = () => pressed('spin', w.orbit)
for (const name of ['pointerdown', 'wheel'])
  $('view').addEventListener(
    name,
    () => {
      if (tour || w.ride) cancel()
      selected = -1
      w.dirty = true
    },
    { passive: true }
  )
document.addEventListener('fullscreenchange', () => sync())
paint()
o.ready.then(sync).catch(() => notice(L('Brak danych WTP', 'WTP data unavailable')))
w.onframe = frame
let start = performance.now()
const timer = setInterval(() => {
  if ((w.city.ready.size > 2 && performance.now() - start > 1200) || performance.now() - start > 8000) {
    clearInterval(timer)
    $('splash').classList.add('done')
    setTimeout(() => $('splash')?.remove(), 700)
  }
}, 160)
