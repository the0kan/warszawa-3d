import http from 'node:http'
import fs from 'node:fs'
import { fileURLToPath } from 'node:url'
import { resolve, extname } from 'node:path'
import { execFile } from 'node:child_process'
const base = fileURLToPath(new URL('./dist/', import.meta.url))
const types = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css',
  '.json': 'application/json',
  '.geojson': 'application/geo+json',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.jpg': 'image/jpeg',
  '.svg': 'image/svg+xml',
  '.png': 'image/png'
}
const data = fileURLToPath(new URL('./public/data/', import.meta.url))
const port = Number(process.env.PORT ?? 5190)
const server = http.createServer((req, res) => {
  let path
  try {
    path = decodeURIComponent(new URL(req.url, 'http://127.0.0.1').pathname)
  } catch {
    return res.writeHead(400).end()
  }
  const isData = path.startsWith('/data/') && fs.existsSync(data)
  const from = isData ? data : base
  const file = resolve(from, '.' + (isData ? path.slice(5) : path === '/' ? '/index.html' : path))
  if (!file.startsWith(from) || !['GET', 'HEAD'].includes(req.method)) return res.writeHead(403).end()
  fs.stat(file, (error, s) => {
    if (error || !s.isFile()) return res.writeHead(404).end()
    let start = 0,
      end = s.size - 1,
      code = 200
    const head = {
      'Accept-Ranges': 'bytes',
      'Content-Type': types[extname(file)] || 'application/octet-stream',
      'Cache-Control': 'no-cache',
      'X-Content-Type-Options': 'nosniff'
    }
    if (req.headers.range) {
      const m = /^bytes=(\d+)-(\d*)$/.exec(req.headers.range)
      if (!m || +m[1] > end || (m[2] && +m[2] < +m[1]))
        return res.writeHead(416, { 'Content-Range': 'bytes */' + s.size }).end()
      start = +m[1]
      end = Math.min(end, m[2] ? +m[2] : end)
      code = 206
      head['Content-Range'] = 'bytes ' + start + '-' + end + '/' + s.size
    }
    res.writeHead(code, { ...head, 'Content-Length': end - start + 1 })
    if (req.method === 'HEAD') return res.end()
    const stream = fs.createReadStream(file, { start, end })
    stream.on('error', () => res.destroy())
    res.on('close', () => stream.destroy())
    stream.pipe(res)
  })
})
server.on('listening', () => {
  const url = 'http://127.0.0.1:' + server.address().port + '/'
  console.log('Warszawa   ' + url)
  if (process.argv.includes('--open')) {
    const opener =
      process.platform === 'darwin' ? 'open' : process.platform === 'win32' ? 'explorer' : 'xdg-open'
    execFile(opener, [url], (e) => {
      if (e) console.log('Open in a browser', url)
    })
  }
})
server.on('error', (e) => {
  if (e.code === 'EADDRINUSE') server.listen(0, '127.0.0.1')
  else throw e
})
server.listen(port, '127.0.0.1')
