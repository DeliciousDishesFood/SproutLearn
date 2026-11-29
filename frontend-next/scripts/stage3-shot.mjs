/**
 * 阶段 3 验收截图：注入真实 token（.dev-token / .dev-teacher-token），访问 5275 的 dist。
 * 用法：node scripts/stage3-shot.mjs name path width height [student|teacher] [full]
 */
import { chromium } from 'playwright'
import { mkdir, readFile } from 'node:fs/promises'
import path from 'node:path'

const [name, route, widthArg, heightArg, role = 'student', fullArg] = process.argv.slice(2)
if (!name || !route) {
  console.error(
    'usage: node scripts/stage3-shot.mjs name path width height [student|teacher|guest] [full]',
  )
  process.exit(1)
}

const BASE = process.env.BASE_URL || 'http://127.0.0.1:5275'
const OUT = path.resolve('docs-next/证据')
/** guest：不注入 token，用于登录/注册等 guestOnly 页面。 */
const guest = role === 'guest'
const tokenFile = role === 'teacher' ? '.dev-teacher-token' : '.dev-token'
const token = guest ? '' : (await readFile(tokenFile, 'utf8')).trim()
const width = Number(widthArg || 1440)
const height = Number(heightArg || 1000)
const full = fullArg === 'full'

await mkdir(OUT, { recursive: true })
const browser = await chromium.launch({ channel: 'msedge' })
const context = await browser.newContext({
  viewport: { width, height },
  deviceScaleFactor: 1,
  locale: 'zh-CN',
})
await context.addInitScript((value) => {
  if (!value) return
  if (!localStorage.getItem('sproutlearn.next.token')) {
    localStorage.setItem('sproutlearn.next.token', value)
  }
}, token)
const page = await context.newPage()
await page.goto(`${BASE}${route}`, { waitUntil: 'networkidle' })
await page.waitForTimeout(1800)
await page.addStyleTag({
  content: `
    *, *::before, *::after {
      animation-duration: 0.001ms !important;
      animation-delay: 0ms !important;
      animation-iteration-count: 1 !important;
      transition-duration: 0.001ms !important;
    }
  `,
})
if (full && width <= 900) {
  await page.addStyleTag({
    content: `
      .shell { position: relative; }
      .mobile-nav { position: absolute !important; bottom: 12px !important; }
      .assistant-fab { display: none !important; }
      body { padding-bottom: 80px; }
    `,
  })
}
await page.waitForTimeout(300)
await page.screenshot({ path: path.join(OUT, `${name}.png`), fullPage: full })
console.log(name, await page.locator('h1').allTextContents())
await browser.close()
