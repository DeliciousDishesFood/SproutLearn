import { chromium } from 'playwright'
import { mkdir } from 'node:fs/promises'
import path from 'node:path'

/**
 * 真实登录证明：读取图形验证码 SVG 文本 → 填写 → 提交 → 截图登录成功后的工作台。
 * 账号来自后端本地种子脚本 backend/scripts/seed_demo_data.py，仅用于 dev。
 */
const BASE = process.env.BASE_URL || 'http://127.0.0.1:5274'
const EMAIL = process.env.DEMO_EMAIL || 'demo.stu2007@example.com'
const PASSWORD = process.env.DEMO_PASSWORD || 'Demo@12345'
const OUT = path.resolve('shots')
await mkdir(OUT, { recursive: true })

const browser = await chromium.launch({ channel: 'msedge' })
const context = await browser.newContext({
  viewport: { width: 1440, height: 960 },
  deviceScaleFactor: 1,
  locale: 'zh-CN',
})
const page = await context.newPage()
await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
await page.waitForSelector('.captcha-box svg text', { timeout: 10000 })

const chars = await page.locator('.captcha-box svg text').allTextContents()
const code = chars.join('').trim()
await page.locator('input[type="email"]').fill(EMAIL)
await page.locator('input[type="password"]').fill(PASSWORD)
await page.locator('.captcha-input input').fill(code)
await page.waitForTimeout(250)
await page.screenshot({ path: path.join(OUT, 'login-real-filled-1440.png') })

await page.locator('button.submit').click()
await page.waitForURL('**/workbench', { timeout: 20000 })
await page.waitForTimeout(2600)
await page.addStyleTag({
  content: `*, *::before, *::after { animation-duration: 0.001ms !important; animation-delay: 0ms !important; transition-duration: 0.001ms !important; }`,
})
await page.waitForTimeout(240)
console.log('after login:', page.url(), await page.locator('h1').allTextContents())
await page.screenshot({ path: path.join(OUT, 'workbench-real-1440.png') })

await browser.close()
console.log('real login screenshots written')
