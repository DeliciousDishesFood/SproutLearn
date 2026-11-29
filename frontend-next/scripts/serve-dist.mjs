/**
 * 本地验收用轻量服务器：静态托管 dist + 把 /api/v1 代理到本机后端。
 * 仅用于阶段验收截图；不使用 Vite dev server（低内存环境下更稳）。
 * 运行：node scripts/serve-dist.mjs
 */
import { createReadStream, existsSync, statSync } from 'node:fs'
import { createServer, request as httpRequest } from 'node:http'
import { dirname, extname, join, normalize } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)))
const DIST = join(ROOT, 'dist')
const PORT = Number(process.env.PORT || 5275)
const TARGET_HOST = '127.0.0.1'
const TARGET_PORT = 8000

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.webp': 'image/webp',
  '.ico': 'image/x-icon',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.map': 'application/json; charset=utf-8',
}

function proxy(req, res) {
  const upstream = httpRequest(
    {
      host: TARGET_HOST,
      port: TARGET_PORT,
      method: req.method,
      path: req.url,
      headers: { ...req.headers, host: `${TARGET_HOST}:${TARGET_PORT}` },
    },
    (upstreamRes) => {
      res.writeHead(upstreamRes.statusCode || 502, upstreamRes.headers)
      upstreamRes.pipe(res)
    },
  )
  upstream.on('error', (error) => {
    res.writeHead(502, { 'Content-Type': 'application/json; charset=utf-8' })
    res.end(JSON.stringify({ code: -1, message: `proxy error: ${error.message}`, data: null }))
  })
  req.pipe(upstream)
}

const server = createServer((req, res) => {
  if (!req.url || !req.method) {
    res.writeHead(400)
    res.end()
    return
  }
  if (req.url.startsWith('/api/')) {
    proxy(req, res)
    return
  }

  const pathname = decodeURIComponent(new URL(req.url, `http://127.0.0.1:${PORT}`).pathname)
  const safePath = normalize(pathname).replace(/^([/\\])+/, '')
  let file = join(DIST, safePath)
  if (!file.startsWith(DIST) || !existsSync(file) || statSync(file).isDirectory()) {
    file = join(DIST, 'index.html')
  }
  if (!existsSync(file)) {
    res.writeHead(404)
    res.end('dist not found, run npm run build first')
    return
  }
  const type = MIME[extname(file).toLowerCase()] || 'application/octet-stream'
  const headers = { 'Content-Type': type, 'Cache-Control': 'no-store' }
  res.writeHead(200, headers)
  createReadStream(file).pipe(res)
})

server.listen(PORT, '127.0.0.1', () => {
  console.log(`serve-dist ready: http://127.0.0.1:${PORT} -> dist (api -> 8000)`)
})

for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => {
    server.close(() => process.exit(0))
  })
}
