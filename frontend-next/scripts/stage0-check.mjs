import { chromium } from 'playwright'

const BASE = process.env.BASE_URL || 'http://127.0.0.1:5274'
const PASSWORD = 'Dev@12345'
const results = []
const failures = []
const browser = await chromium.launch({ channel: 'msedge' })

function check(name, condition, detail = '') {
  const ok = Boolean(condition)
  results.push({ name, ok, detail })
  if (!ok) failures.push(`${name} — ${detail}`)
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? `  (${detail})` : ''}`)
}

async function newPage() {
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, locale: 'zh-CN' })
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', (error) => errors.push(error.message))
  return { context, page, errors }
}

async function uiLogin(email) {
  const { context, page, errors } = await newPage()
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  await page.waitForSelector('.captcha-box svg text', { timeout: 10000 })
  const code = (await page.locator('.captcha-box svg text').allTextContents()).join('').trim()
  await page.locator('input[type="email"]').fill(email)
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('.captcha-input input').fill(code)
  await page.locator('button.submit').click()
  await page.waitForFunction(() => !location.pathname.startsWith('/login'), null, { timeout: 25000 })
  await page.waitForTimeout(1200)
  return { context, page, errors }
}

async function visit(page, path) {
  const response = await page.goto(`${BASE}${path}`, { waitUntil: 'domcontentloaded' })
  await page.waitForTimeout(500)
  const h1 = (await page.locator('h1').first().textContent().catch(() => ''))?.trim() ?? ''
  return { status: response?.status() ?? 0, path: new URL(page.url()).pathname, search: new URL(page.url()).search, h1 }
}

/* 1. 未登录访问受保护页 → 登录页并带 redirect */
{
  const { context, page } = await newPage()
  const result = await visit(page, '/student')
  check('未登录 /student → /login', result.path === '/login', result.path)
  check('未登录 redirect 参数保留', /redirect=(%2F|\/)student/.test(result.search), result.search)
  await context.close()
}

/* 2. 学生登录 */
const student = await uiLogin('dev.student@example.com')
{
  const url = new URL(student.page.url())
  check('dev.student 登录落在 /student', url.pathname === '/student', url.pathname + url.search)
  check('dev.student 工作台有 h1', Boolean((await student.page.locator('h1').first().textContent())?.trim()))
  check('dev.student 无页面异常', student.errors.length === 0, student.errors.join(' | '))

  const homework = await visit(student.page, '/student/courses/104/homework?paper=164')
  check('学生课程作业路径可达', homework.path === '/student/courses/104/homework', homework.path)
  check('作业页保留 paper=164', homework.search.includes('paper=164'), homework.search)
  check('作业页显示 paper 提示', (await student.page.locator('body').innerText()).includes('paper=164'))
  check('作业页 h1 = 课程作业', homework.h1 === '课程作业', homework.h1)

  const studentRoutes = [
    '/student/courses',
    '/student/courses/104',
    '/student/papers',
    '/student/growth',
    '/student/profile',
    '/student/notifications',
    '/student/docs',
    '/student/join',
    '/account/change-password',
    '/account/bind-email',
  ]
  for (const path of studentRoutes) {
    const item = await visit(student.page, path)
    check(`学生路由 ${path}`, item.status === 200 && item.path === path && Boolean(item.h1), `${item.status} ${item.path} ${item.h1}`)
  }

  const attempt = await visit(student.page, '/student/attempts/1')
  check('作答页路由可达', attempt.path === '/student/attempts/1' && Boolean(attempt.h1), `${attempt.path} ${attempt.h1}`)
  check('作答页不套壳', (await student.page.locator('.shell').count()) === 0)

  const workbench = await visit(student.page, '/workbench?assistant=1')
  check('/workbench 兼容跳 /student', workbench.path === '/student', workbench.path)
  check('/workbench 保留查询', workbench.search.includes('assistant=1'), workbench.search)

  const blocked = await visit(student.page, '/teacher/classes/104/review?attempt=1')
  check('学生访问教师页 → /student', blocked.path === '/student', blocked.path)

  const resultPage = await visit(student.page, '/student/attempts/1/result')
  check('学生作答结果可达', resultPage.path === '/student/attempts/1/result', resultPage.path)
  check('作答结果在壳内', (await student.page.locator('.shell').count()) === 1)
  check('作答结果 h1 = 作答结果', resultPage.h1 === '作答结果', resultPage.h1)
  check('dev.student 全程无页面异常', student.errors.length === 0, student.errors.join(' | '))
}

/* 3. 教师登录 + 6 类 target_path */
const teacher = await uiLogin('dev.teacher@example.com')
{
  const url = new URL(teacher.page.url())
  check('dev.teacher 登录落在 /teacher', url.pathname === '/teacher', url.pathname + url.search)
  check('教师页 h1 = 教师工作台', (await teacher.page.locator('h1').first().textContent())?.trim() === '教师工作台')
  check('dev.teacher 无页面异常', teacher.errors.length === 0, teacher.errors.join(' | '))

  const targets = [
    ['/teacher/classes/104/review?attempt=99', '/teacher/classes/104/review', '批改中心'],
    ['/teacher/classes/104/knowledge/12', '/teacher/classes/104/knowledge/12', '文档详情'],
    ['/teacher/papers/161/attempts', '/teacher/papers/161/attempts', '作答列表'],
    ['/teacher/attempts/123/result', '/teacher/attempts/123/result', '批改复核'],
    ['/teacher/classes/104/questions?paper=164', '/teacher/classes/104/questions', '题目'],
    ['/teacher/classes/104/papers/new', '/teacher/classes/104/papers/new', '组卷'],
  ]
  for (const [path, expectedPath, expectedTitle] of targets) {
    const item = await visit(teacher.page, path)
    check(`教师 target_path ${path}`, item.path === expectedPath, item.path)
    check(`target_path 标题 ${expectedTitle}`, item.h1 === expectedTitle, item.h1)
    check(`target_path 状态 200 ${path}`, item.status === 200, String(item.status))
  }

  const teacherRoutes = [
    '/teacher/classes',
    '/teacher/classes/104',
    '/teacher/classes/104/knowledge',
    '/teacher/classes/104/banks',
    '/teacher/classes/104/papers',
    '/teacher/classes/104/settings',
    '/teacher/papers/161',
    '/teacher/notifications',
    '/teacher/ai-drafts',
    '/teacher/ai-workbench',
    '/teacher/docs',
    '/teacher/settings',
  ]
  for (const path of teacherRoutes) {
    const item = await visit(teacher.page, path)
    check(`教师路由 ${path}`, item.status === 200 && item.path === path && Boolean(item.h1), `${item.status} ${item.path} ${item.h1}`)
  }

  // 刷新后 token 恢复、守卫仍放行
  await teacher.page.goto(`${BASE}/teacher`, { waitUntil: 'networkidle' })
  await teacher.page.reload({ waitUntil: 'networkidle' })
  await teacher.page.waitForTimeout(500)
  check('教师刷新后仍在 /teacher', new URL(teacher.page.url()).pathname === '/teacher', teacher.page.url())
  check('dev.teacher 全程无页面异常', teacher.errors.length === 0, teacher.errors.join(' | '))

  // 清空本地会话后受保护页 → 登录
  await teacher.page.evaluate(() => localStorage.clear())
  const cleared = await visit(teacher.page, '/teacher/classes')
  check('本地会话清空 → /login', cleared.path === '/login', cleared.path)
}

/* 4. G2 强绑邮箱 */
const noverify = await uiLogin('dev.noverify@example.com')
{
  const url = new URL(noverify.page.url())
  check('dev.noverify 登录 → /account/bind-email', url.pathname === '/account/bind-email', url.pathname)
  check('绑定邮箱 h1', (await noverify.page.locator('h1').first().textContent())?.trim() === '绑定邮箱')
  const forced = await visit(noverify.page, '/student')
  check('强绑未完成时 /student 仍回绑定页', forced.path === '/account/bind-email', forced.path)
}

/* 5. G3 无班级 */
const noclass = await uiLogin('dev.noclass@example.com')
{
  const url = new URL(noclass.page.url())
  check('dev.noclass 登录 → /student/no-class', url.pathname === '/student/no-class', url.pathname)
  check('无班级 h1', (await noclass.page.locator('h1').first().textContent())?.trim() === '未入班')
  const forced = await visit(noclass.page, '/student/courses')
  check('无班级访问课程页 → no-class', forced.path === '/student/no-class', forced.path)
}

/* 6. 公共路由 + 404 */
const anon = await newPage()
{
  const publicRoutes = ['/register/teacher', '/register/student', '/join', '/join/scan']
  for (const path of publicRoutes) {
    const item = await visit(anon.page, path)
    check(`公共路由 ${path}`, item.status === 200 && item.path === path && Boolean(item.h1), `${item.status} ${item.path} ${item.h1}`)
  }

  const missing = await visit(anon.page, '/this-page-does-not-exist')
  check('404 页面可达', missing.path === '/this-page-does-not-exist', missing.path)
  check('404 h1', missing.h1 === '这株芽还没长出来。', missing.h1)
}

await student.context.close()
await teacher.context.close()
await noverify.context.close()
await noclass.context.close()
await anon.context.close()
await browser.close()

console.log(`\n${results.length - failures.length}/${results.length} passed`)
if (failures.length) {
  console.log(failures.join('\n'))
  process.exit(1)
}
