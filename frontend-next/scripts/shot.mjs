import { chromium } from 'playwright'
import { mkdir } from 'node:fs/promises'
import path from 'node:path'

const BASE = process.env.BASE_URL || 'http://127.0.0.1:5274'
const OUT = path.resolve('shots')
await mkdir(OUT, { recursive: true })

const DEMO_USER = {
  id: 20260107,
  role: 'student',
  name: '郑建翔',
  email: 'demo.stu2007@example.com',
  class_id: 96,
  class_code: 'C26A79',
  student_no: '20260107',
  class_name: '计算机网络演示班',
  xp_total: 1280,
  level: 4,
}

const browser = await chromium.launch({ channel: 'msedge' })

async function makePage(width, height, demo = false) {
  const context = await browser.newContext({
    viewport: { width, height },
    deviceScaleFactor: 1,
    locale: 'zh-CN',
  })
  if (demo) {
    await context.addInitScript((user) => {
      localStorage.setItem('sproutlearn.next.user', JSON.stringify(user))
      localStorage.setItem('sproutlearn.next.demo', '1')
      localStorage.removeItem('sproutlearn.next.token')
    }, DEMO_USER)
  }
  const page = await context.newPage()
  return { context, page }
}

async function settle(page, delay = 2500) {
  await page.waitForTimeout(delay)
}

/** fullPage 截图会触发重排；把 CSS 动画冻在终态，避免截到半透明中间帧。 */
async function freeze(page) {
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
  await page.waitForTimeout(240)
}

/** fullPage 截图时把固定导航改到文档底部，避免遮住内容。 */
async function pinMobileChrome(page) {
  await page.addStyleTag({
    content: `
      .shell { position: relative; }
      .mobile-nav { position: absolute !important; bottom: 12px !important; }
      .assistant-fab { display: none !important; }
      body { padding-bottom: 80px; }
    `,
  })
  await page.waitForTimeout(120)
}

async function shot(name, width, height, opts = {}) {
  const { context, page } = await makePage(width, height, opts.demo)
  await page.goto(`${BASE}${opts.path}`, { waitUntil: 'networkidle' })
  if (opts.before) await opts.before(page)
  await settle(page)
  if (opts.full && width <= 900) await pinMobileChrome(page)
  await freeze(page)
  if (opts.full) await page.waitForTimeout(200)
  await page.screenshot({ path: path.join(OUT, `${name}.png`), fullPage: !!opts.full })
  console.log(name, await page.locator('h1').allTextContents())
  await context.close()
}

await shot('login-1440', 1440, 900, { path: '/login' })
await shot('login-390', 390, 844, { path: '/login' })
await shot('workbench-1440', 1440, 1400, { path: '/workbench', demo: true })
await shot('workbench-390', 390, 844, { path: '/workbench', demo: true, full: true })
await shot('menu-390', 390, 844, {
  path: '/workbench',
  demo: true,
  before: async (page) => {
    await page.locator('.mobile-nav').click()
  },
})
await shot('course-1440', 1440, 1660, { path: '/course/96', demo: true })
await shot('course-390', 390, 844, { path: '/course/96', demo: true, full: true })
await shot('assistant-390', 390, 844, {
  path: '/workbench',
  demo: true,
  before: async (page) => {
    await page.locator('.assistant-fab').click()
  },
})
await shot('assistant-1440', 1440, 960, {
  path: '/workbench',
  demo: true,
  before: async (page) => {
    await page.getByRole('link', { name: 'AI 助手' }).click()
  },
})

await browser.close()
console.log('screenshots written to', OUT)
