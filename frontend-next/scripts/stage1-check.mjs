/**
 * 阶段 1 UI 检查：/kitchen-sink、角色导航、切班入口、移动端抽屉。
 * 运行：node scripts/stage1-check.mjs
 * 注意：登录限流 5 次/300s（按 IP，每次 POST 都计数），连续复跑需间隔 5 分钟。
 * 产出：docs-next/证据/stage1-kitchen-*.png、stage1-shell-*.png
 */
import { mkdirSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright'

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)))
const BASE = process.env.BASE_URL || 'http://127.0.0.1:5274'
const SHOTS = join(ROOT, 'docs-next', '证据')
const PASSWORD = 'Dev@12345'
mkdirSync(SHOTS, { recursive: true })

const results = []
const failures = []
const browser = await chromium.launch({ channel: 'msedge' })

function check(name, condition, detail = '') {
  const ok = Boolean(condition)
  results.push({ name, ok, detail })
  if (!ok) failures.push(`${name} — ${detail}`)
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? `  (${detail})` : ''}`)
}

async function openPage(width, height = 900) {
  const context = await browser.newContext({ viewport: { width, height }, locale: 'zh-CN' })
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', (error) => errors.push(error.message))
  return { context, page, errors }
}

async function uiLogin(email, width = 1440, height = 960) {
  const { context, page, errors } = await openPage(width, height)
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  await page.waitForSelector('.captcha-box svg text', { timeout: 10000 })
  const code = (await page.locator('.captcha-box svg text').allTextContents()).join('').trim()
  await page.locator('input[type="email"]').fill(email)
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('.captcha-input input').fill(code)
  await page.locator('button.submit').click()
  await page
    .waitForFunction(() => !location.pathname.startsWith('/login'), null, { timeout: 25000 })
    .catch(async () => {
      const message = (await page.locator('.form-error, [role="alert"]').first().textContent().catch(() => ''))?.trim()
      throw new Error(`登录未跳转：${message || page.url()}`)
    })
  await page.waitForTimeout(900)
  return { context, page, errors }
}

/* ---------- 1. kitchen-sink 桌面 ---------- */
const kitchen = await openPage(1440, 1000)
{
  await kitchen.page.goto(`${BASE}/kitchen-sink`, { waitUntil: 'networkidle' })
  const h1 = (await kitchen.page.locator('h1').first().textContent())?.trim() ?? ''
  check('kitchen-sink 标题', h1.includes('青芽界面语言'), h1)
  check('kitchen-sink 无壳', (await kitchen.page.locator('.shell').count()) === 0)

  const sections = await kitchen.page.locator('.ks__card').count()
  check('kitchen-sink 分区 ≥ 7', sections >= 7, `sections=${sections}`)

  const colors = await kitchen.page.locator('.ks__swatch').count()
  const types = await kitchen.page.locator('.ks__type li').count()
  check('token 色板 9 项', colors === 9, `colors=${colors}`)
  check('字号 8 级', types === 8, `types=${types}`)

  const buttons = await kitchen.page.locator('.ui-btn').count()
  check('按钮示例 ≥ 12', buttons >= 12, `buttons=${buttons}`)

  await kitchen.page.getByRole('button', { name: '打开弹窗' }).click()
  const dialog = kitchen.page.getByRole('dialog')
  check('弹窗打开', await dialog.isVisible())
  check('弹窗标题', (await dialog.locator('h2').textContent())?.includes('确认切换课程'))
  await kitchen.page.keyboard.press('Escape')
  await kitchen.page
    .waitForFunction(() => !document.querySelector('[role="dialog"]'), null, { timeout: 2000 })
    .catch(() => {})
  check('Esc 关闭弹窗', (await kitchen.page.getByRole('dialog').count()) === 0)

  await kitchen.page.getByRole('button', { name: '成功提示' }).click()
  check('Toast 成功态', (await kitchen.page.locator('.ui-toast--success').count()) === 1)

  const overflow = await kitchen.page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  )
  check('桌面无横向滚动', overflow <= 1, `overflow=${overflow}px`)

  await kitchen.page.screenshot({
    path: join(SHOTS, 'stage1-kitchen-1440.png'),
    fullPage: true,
  })
  check('kitchen-sink 无页面异常', kitchen.errors.length === 0, kitchen.errors.join(' | '))
}
await kitchen.context.close()

/* ---------- 2. kitchen-sink 手机 ---------- */
const kitchenMobile = await openPage(390, 844)
{
  await kitchenMobile.page.goto(`${BASE}/kitchen-sink`, { waitUntil: 'networkidle' })
  const overflow = await kitchenMobile.page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  )
  check('手机 390 无横向滚动', overflow <= 1, `overflow=${overflow}px`)
  check(
    '手机字号样本仍可读',
    (await kitchenMobile.page.locator('.ks__type-sample').count()) === 8,
  )
  await kitchenMobile.page.screenshot({
    path: join(SHOTS, 'stage1-kitchen-390.png'),
    fullPage: true,
  })
  check('手机无页面异常', kitchenMobile.errors.length === 0, kitchenMobile.errors.join(' | '))
}
await kitchenMobile.context.close()

/* ---------- 3. 学生壳：导航 + 切班入口 ---------- */
const student = await uiLogin('dev.student@example.com')
{
  const { page } = student
  const url = new URL(page.url())
  check('学生落在 /student', url.pathname === '/student', url.pathname)

  const labels = await page.locator('.rail__nav .rail__label').allTextContents()
  check(
    '学生导航 5 项',
    labels.join('|') === '工作台|今日待办|学习节奏|课程|AI 助手',
    labels.join('|'),
  )
  const hrefs = await page.locator('.rail__nav a').evaluateAll((nodes) =>
    nodes.map((node) => node.getAttribute('href')),
  )
  check(
    '学生导航全部指向 /student',
    hrefs.every((href) => href?.startsWith('/student')),
    hrefs.join(','),
  )
  check('不再出现旧 /workbench', hrefs.every((href) => !href?.startsWith('/workbench')))

  await page.locator('.rail__context').click()
  const dialog = page.getByRole('dialog')
  check('学生切班弹窗', await dialog.isVisible())
  check('弹窗标题为切换班级', (await dialog.locator('h2').textContent())?.trim() === '切换班级')
  await dialog.locator('.class-picker__item').first().waitFor({ timeout: 8000 })
  const classCount = await dialog.locator('.class-picker__item').count()
  check('学生班级列表 ≥ 1', classCount >= 1, `classes=${classCount}`)
  check('当前班标签', (await dialog.locator('.class-picker__tag.is-current').count()) === 1)
  await page.keyboard.press('Escape')
  await page
    .waitForFunction(() => !document.querySelector('[role="dialog"]'), null, { timeout: 2000 })
    .catch(() => {})

  await page.screenshot({ path: join(SHOTS, 'stage1-shell-student-1440.png') })
  check('学生壳无页面异常', student.errors.length === 0, student.errors.join(' | '))

  /* ---- 4. 同一登录态缩到 390，检查手机抽屉 ---- */
  await page.setViewportSize({ width: 390, height: 844 })
  await page.waitForTimeout(400)
  await page.locator('.mobile-nav').click()
  await page.waitForTimeout(320)
  const menuLabels = await page.locator('.menu-link__label').allTextContents()
  check('手机抽屉导航 5 项', menuLabels.length === 5, menuLabels.join('|'))
  check('手机抽屉有切班入口', (await page.locator('.menu-context--button').count()) === 1)
  await page.screenshot({ path: join(SHOTS, 'stage1-shell-student-390.png') })
  await page.locator('.menu-close').click()
  check('手机无页面异常', student.errors.length === 0, student.errors.join(' | '))
}
await student.context.close()

/* ---------- 5. 教师壳：导航 + 选择班级 ---------- */
const teacher = await uiLogin('dev.teacher@example.com')
{
  const { page } = teacher
  const url = new URL(page.url())
  check('教师落在 /teacher', url.pathname === '/teacher', url.pathname)

  const labels = await page.locator('.rail__nav .rail__label').allTextContents()
  check(
    '教师导航 5 项',
    labels.join('|') === '工作台|我的班级|通知|AI 工作台|账号设置',
    labels.join('|'),
  )
  const hrefs = await page.locator('.rail__nav a').evaluateAll((nodes) =>
    nodes.map((node) => node.getAttribute('href')),
  )
  check(
    '教师导航全部指向 /teacher',
    hrefs.every((href) => href?.startsWith('/teacher')),
    hrefs.join(','),
  )
  await page.screenshot({ path: join(SHOTS, 'stage1-shell-teacher-1440.png') })

  await page.locator('.rail__context').click()
  const dialog = page.getByRole('dialog')
  check('教师选择班级弹窗', (await dialog.locator('h2').textContent())?.trim() === '选择班级')
  const items = dialog.locator('.class-picker__item')
  await items.first().waitFor({ timeout: 8000 })
  check('教师能看到沙盒班', (await items.count()) >= 1)
  await page.waitForTimeout(280)
  await page.screenshot({ path: join(SHOTS, 'stage1-teacher-picker-1440.png') })
  await items.first().click()
  await page.waitForURL('**/teacher/classes/104', { timeout: 8000 }).catch(() => {})
  check('选择班级后进入班级页', new URL(page.url()).pathname === '/teacher/classes/104', page.url())
  await page
    .waitForFunction(() => !document.querySelector('[role="dialog"]'), null, { timeout: 2000 })
    .catch(() => {})
  check('弹窗已关闭', (await page.getByRole('dialog').count()) === 0)

  await page.waitForTimeout(300)
  await page.screenshot({ path: join(SHOTS, 'stage1-teacher-class-1440.png') })
  check('教师壳无页面异常', teacher.errors.length === 0, teacher.errors.join(' | '))
}
await teacher.context.close()

await browser.close()

console.log(`\n${results.length - failures.length}/${results.length} PASS`)
writeFileSync(
  join(SHOTS, 'stage1-ui-results.json'),
  JSON.stringify(
    {
      checkedAt: new Date().toISOString(),
      base: BASE,
      pass: failures.length === 0,
      results,
    },
    null,
    2,
  ),
)
if (failures.length) {
  console.log('\nFAILURES:')
  for (const failure of failures) console.log(`- ${failure}`)
  process.exitCode = 1
}
