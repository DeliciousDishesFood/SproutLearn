/**
 * SproutLearn 真实页面补录：无夹具、无截图拼接、无 QQ。
 * 运行示例：
 *   $env:PLAYWRIGHT_BROWSERS_PATH='E:\temporary-work\sproutlearn-recording-tools\browsers'
 *   node record-clips.mjs knowledge
 * 可选片段：knowledge / attempt / jev / growth / teacher
 */
import { createRequire } from 'node:module'
import { rename, mkdir, writeFile } from 'node:fs/promises'
import { existsSync } from 'node:fs'
import { join } from 'node:path'

const require = createRequire(import.meta.url)
const { chromium } = require(
  process.env.PLAYWRIGHT_CORE || 'E:/temporary-work/ui-v3-templates/node_modules/playwright-core',
)

const BASE = 'http://127.0.0.1:5177'
const API = 'http://127.0.0.1:8002/api/v1'
const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe'
const ROOT = 'E:/ai-dev-projects/SproutLearn/docs/比赛'
const MATERIAL = join(ROOT, '录制素材')
const RAW = 'E:/temporary-work/sproutlearn-recording-tools/raw'
const CHECKS = 'E:/temporary-work/sproutlearn-recording-tools/checks'
const VIEWPORT = { width: 1920, height: 1080 }
const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

const accounts = {
  teacher: { role: 'teacher', account: 'demo.teacher@school.edu.cn', password: 'Demo@123' },
  student: { role: 'student', class_code: 'C26A79', student_no: '20260107', password: 'Demo@123' },
}

async function api(path, { token, method = 'GET', body } = {}) {
  const response = await fetch(`${API}${path}`, {
    method,
    headers: {
      Accept: 'application/json',
      ...(body ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    ...(body ? { body: JSON.stringify(body) } : {}),
  })
  const payload = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(`${method} ${path}: ${response.status} ${payload.message || ''}`)
  return payload.data
}

async function login(role) {
  let lastError
  for (let attempt = 0; attempt < 6; attempt += 1) {
    try {
      const data = await api('/auth/login', { method: 'POST', body: accounts[role] })
      if (!data?.token || !data?.user) throw new Error(`登录响应缺少会话字段：${role}`)
      return data
    } catch (error) {
      lastError = error
      if (!String(error.message).includes(' 429 ')) throw error
      // 遵守接口限流，等待当前窗口过去，不并发重试。
      await pause(12000)
    }
  }
  throw lastError
}

function installRecordingChrome() {
  const boot = () => {
    if (document.querySelector('#__sprout_record_style')) return
    const style = document.createElement('style')
    style.id = '__sprout_record_style'
    style.textContent = `
      #__sprout_record_cursor{position:fixed;left:0;top:0;width:24px;height:28px;z-index:2147483647;pointer-events:none;filter:drop-shadow(0 1px 2px rgba(0,0,0,.45));transform:translate(-100px,-100px);will-change:transform}
      .__sprout_record_ripple{position:fixed;z-index:2147483646;pointer-events:none;width:18px;height:18px;margin:-9px 0 0 -9px;border:3px solid #77b900;border-radius:50%;box-sizing:border-box;animation:__sprout_ripple .42s ease-out forwards}
      @keyframes __sprout_ripple{from{opacity:.85;transform:scale(.55)}to{opacity:0;transform:scale(1.65)}}`
    document.head.appendChild(style)
    const cursor = document.createElement('div')
    cursor.id = '__sprout_record_cursor'
    cursor.setAttribute('aria-hidden', 'true')
    cursor.innerHTML = '<svg viewBox="0 0 24 28" width="24" height="28"><path d="M2 1.8 21.5 17 12.4 18.2 8.1 26Z" fill="#101418" stroke="#fff" stroke-width="1.7" stroke-linejoin="round"/></svg>'
    document.body.appendChild(cursor)
    window.__sproutRecordMove = (x, y) => {
      cursor.style.transform = `translate(${x - 2}px, ${y - 2}px)`
    }
    window.__sproutRecordClick = (x, y) => {
      const ripple = document.createElement('span')
      ripple.className = '__sprout_record_ripple'
      ripple.style.left = `${x}px`
      ripple.style.top = `${y}px`
      document.body.appendChild(ripple)
      setTimeout(() => ripple.remove(), 500)
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot, { once: true })
  else boot()
}

async function moveCursor(page, locator) {
  await locator.scrollIntoViewIfNeeded()
  await pause(100)
  const box = await locator.boundingBox()
  if (!box) throw new Error('目标没有可见位置')
  const x = box.x + Math.min(box.width * 0.55, box.width - 5)
  const y = box.y + box.height * 0.5
  await page.evaluate(({ x, y }) => window.__sproutRecordMove?.(x, y), { x, y })
  await page.mouse.move(x, y, { steps: 5 })
  await pause(150)
  return { x, y }
}

async function click(page, locator, wait = 450) {
  await locator.waitFor({ state: 'visible' })
  const { x, y } = await moveCursor(page, locator)
  await page.evaluate(({ x, y }) => window.__sproutRecordClick?.(x, y), { x, y })
  await page.mouse.click(x, y)
  await pause(wait)
}

async function typeText(page, locator, text) {
  await click(page, locator, 160)
  await locator.fill('')
  await locator.pressSequentially(text, { delay: 48 })
  await pause(450)
}

async function chooseFile(page, trigger, filePath) {
  const chooserPromise = page.waitForEvent('filechooser')
  await click(page, trigger, 180)
  const chooser = await chooserPromise
  await chooser.setFiles(filePath)
  await pause(650)
}

async function goto(page, path, ready) {
  await page.goto(`${BASE}${path}`, { waitUntil: 'domcontentloaded' })
  if (ready) await ready.waitFor({ state: 'visible', timeout: 45000 })
  await pause(1000)
}

async function shot(page, name) {
  await page.screenshot({ path: join(CHECKS, `${name}.png`), fullPage: false })
}

async function record(name, role, run) {
  await mkdir(RAW, { recursive: true })
  await mkdir(CHECKS, { recursive: true })
  const auth = await login(role)
  const browser = await chromium.launch({
    executablePath: EDGE,
    headless: true,
    args: ['--disable-blink-features=AutomationControlled'],
  })
  const context = await browser.newContext({
    viewport: VIEWPORT,
    deviceScaleFactor: 1,
    locale: 'zh-CN',
    timezoneId: 'Asia/Shanghai',
    recordVideo: { dir: RAW, size: VIEWPORT },
  })
  await context.addInitScript(
    ({ token, user }) => {
      localStorage.setItem('sproutlearn.v3.auth.token', token)
      localStorage.setItem('sproutlearn.v3.auth.user', JSON.stringify(user))
    },
    { token: auth.token, user: auth.user },
  )
  await context.addInitScript(installRecordingChrome)
  const page = await context.newPage()
  page.setDefaultTimeout(35000)
  const errors = []
  page.on('pageerror', (error) => errors.push(`pageerror: ${error.message}`))
  page.on('console', (message) => {
    if (message.type() === 'error') errors.push(`console: ${message.text()}`)
  })
  const video = page.video()
  let completed = false
  try {
    await run(page, auth)
    await pause(1100)
    completed = true
  } catch (error) {
    errors.push(`runner: ${error.stack || error.message}`)
    await shot(page, `${name}-error`).catch(() => {})
    throw error
  } finally {
    await context.close()
    await browser.close()
    const original = await video.path()
    let destination = join(RAW, `${name}${completed ? '' : '-error'}.webm`)
    if (existsSync(destination)) destination = join(RAW, `${name}-${Date.now()}.webm`)
    await rename(original, destination)
    await writeFile(join(CHECKS, `${name}.json`), JSON.stringify({ completed, errors, video: destination }, null, 2))
    console.log(JSON.stringify({ name, completed, errors, video: destination }))
  }
}

async function knowledgeClip(page) {
  await goto(page, '/teacher/classes/9001/knowledge', page.getByRole('heading', { name: '知识库', exact: true }))
  await page.locator('.loading-line').waitFor({ state: 'detached' }).catch(() => {})
  await pause(650)
  await chooseFile(
    page,
    page.locator('.upload-zone'),
    join(MATERIAL, '01-知识库/网络故障排查讲义.md'),
  )
  await page.getByText('网络故障排查讲义.md', { exact: false }).waitFor()
  await click(page, page.getByRole('button', { name: '上传并解析' }), 500)
  await page.getByText(/成功 1 个，失败 0 个/).waitFor({ timeout: 90000 })
  await pause(1400)
  await shot(page, 'knowledge-01-uploaded')

  await click(page, page.getByRole('link', { name: '去题库' }), 700)
  await page.getByRole('heading', { name: '题库', exact: true }).waitFor()
  await click(page, page.getByRole('link', { name: '查看题目' }).first(), 900)
  await page.getByRole('heading', { name: '题目', exact: true }).waitFor()
  await click(page, page.getByRole('button', { name: '导入题目' }), 650)
  await page.getByRole('heading', { name: '导入题目', exact: true }).waitFor()
  await chooseFile(
    page,
    page.locator('.upload-zone'),
    join(MATERIAL, '02-题库/网络故障排查题库-AI导入.md'),
  )
  await click(page, page.getByRole('button', { name: 'AI 识别并预览' }), 500)
  await page.getByText(/共 6 道，可导入 6 道，异常 0 道/).waitFor({ timeout: 120000 })
  await pause(1600)
  await shot(page, 'knowledge-02-ai-preview')
  await click(page, page.getByRole('button', { name: '确认导入 6 道' }), 600)
  await page.getByText('已导入 6 道题目', { exact: true }).waitFor({ timeout: 45000 })
  await page.getByRole('heading', { name: '导入题目', exact: true }).waitFor({ state: 'detached' })
  await pause(1500)
  await shot(page, 'knowledge-03-imported')
}

async function openPaper(page, title) {
  await goto(page, '/student/papers', page.getByRole('heading', { name: '试卷', exact: true }))
  const target = page.locator('tbody tr').filter({ hasText: title }).first()
  await click(page, target.getByRole('button', { name: /开始作答|继续作答|查看结果/ }), 500)
  await page.waitForURL(/\/student\/attempts\/\d+/, { timeout: 45000 })
  await page.locator('.att-qbody--desktop .q-stem').waitFor({ timeout: 45000 })
  await pause(800)
}

async function attemptClip(page) {
  await openPaper(page, '随堂测试2')
  await click(page, page.locator('.att-qbody--desktop .option').nth(0), 650)
  await page.locator('.save-state__text').filter({ hasText: '已保存' }).waitFor({ timeout: 20000 })
  await pause(500)
  await click(page, page.getByRole('button', { name: '下一题' }), 700)
  await click(page, page.locator('.att-qbody--desktop .option').nth(1), 650)
  await page.locator('.save-state__text').filter({ hasText: '已保存' }).waitFor({ timeout: 20000 })
  await click(page, page.getByRole('button', { name: '第 3 题，未作答' }), 750)
  await click(page, page.locator('.att-qbody--desktop .option').nth(0), 650)
  await page.locator('.save-state__text').filter({ hasText: '已保存' }).waitFor({ timeout: 20000 })
  await pause(900)
  await shot(page, 'attempt-01-answer-sheet')
  await click(page, page.getByRole('button', { name: '上一题' }), 850)
  await shot(page, 'attempt-02-return')
}

async function jevClip(page) {
  await openPaper(page, 'Jev 语义判分演示')
  await typeText(page, page.locator('.att-qbody--desktop textarea'), 'ACK 应答')
  await page.locator('.save-state__text').filter({ hasText: '已保存' }).waitFor({ timeout: 20000 })
  await pause(550)
  await click(page, page.getByRole('button', { name: '提交试卷' }).first(), 650)
  await page.getByRole('heading', { name: '提交试卷', exact: true }).waitFor()
  await click(page, page.getByRole('button', { name: '提交', exact: true }), 650)
  await page.waitForURL(/\/result$/, { timeout: 45000 })
  await page.getByText('待老师复核', { exact: true }).waitFor({ timeout: 45000 })
  await pause(1300)
  await shot(page, 'jev-01-result')
  await click(page, page.getByRole('button', { name: '看讲评' }), 650)
  await page.getByRole('heading', { name: '题目讲评', exact: true }).waitFor()
  await page.getByText('AI 生成', { exact: true }).waitFor({ timeout: 120000 })
  await page.locator('.explain-section__body').last().waitFor()
  await pause(1800)
  await shot(page, 'jev-02-ai-explanation')
}

async function growthClip(page) {
  await goto(page, '/student', page.locator('.stats'))
  await page.locator('.card--heat').waitFor()
  await pause(1600)
  await shot(page, 'growth-01-home')
  await click(page, page.getByRole('link', { name: '我的成长' }), 900)
  await page.getByRole('heading', { name: '成长', exact: true }).waitFor()
  await page.locator('.loading-line').waitFor({ state: 'detached' }).catch(() => {})
  await pause(1100)
  await shot(page, 'growth-02-growth')
  await page.evaluate(() => window.scrollTo({ top: document.body.scrollHeight, behavior: 'smooth' }))
  await pause(1500)
  await shot(page, 'growth-03-history')
}

async function teacherClip(page) {
  await goto(page, '/teacher', page.locator('.stats'))
  await page.locator('.card--heat').waitFor()
  await pause(1800)
  await shot(page, 'teacher-01-dashboard')
  await click(page, page.getByRole('link', { name: /去批改/ }), 900)
  await page.getByRole('heading', { name: '批改', exact: true }).waitFor()
  await page.locator('.table tbody tr').first().waitFor()
  await pause(1000)
  await shot(page, 'teacher-02-review-hub')
  const jevRow = page.locator('tbody tr').filter({ hasText: 'Jev 语义判分演示' }).first()
  await click(page, jevRow.getByRole('link', { name: '进入批改' }), 900)
  await page.waitForURL(/\/teacher\/papers\/9203\/attempts/, { timeout: 45000 })
  await page.locator('tbody tr').first().waitFor()
  await pause(900)
  await shot(page, 'teacher-03-attempts')
  const latest = page.locator('tbody tr').filter({ hasText: '周佳怡' }).first()
  await click(page, latest.getByRole('link', { name: /查看与复核/ }), 1000)
  await page.waitForURL(/\/teacher\/attempts\/\d+\/result/, { timeout: 45000 })
  await page.locator('.result-hero').waitFor()
  await pause(1600)
  await shot(page, 'teacher-04-review-detail')
}

const clips = {
  knowledge: () => record('01-题库与知识库', 'teacher', knowledgeClip),
  attempt: () => record('02-答题界面', 'student', attemptClip),
  jev: () => record('03-Jev与AI讲评', 'student', jevClip),
  growth: () => record('04-学生首页与成长', 'student', growthClip),
  teacher: () => record('05-教师工作台与复核', 'teacher', teacherClip),
}

const selected = process.argv[2]
if (!clips[selected]) {
  console.error('用法：node record-clips.mjs <knowledge|attempt|jev|growth|teacher>')
  process.exit(2)
}
await clips[selected]()
