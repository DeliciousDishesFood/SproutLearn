/**
 * 阶段 1 · usePagination 真接口自测。
 *
 * 直接加载 src/composables/usePagination.ts（esbuild 打包后 import），
 * 用沙盒账号登录后请求四个真实端点，逐个断言形态与双写别名。
 *
 * 运行：node scripts/stage1-pagination-check.mjs
 * 只读，不写任何业务数据。
 */
import { mkdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { build } from 'esbuild'

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)))
const API = process.env.API_BASE || 'http://127.0.0.1:8000/api/v1'
const DEV_PASSWORD = 'Dev@12345'
const DEMO_PASSWORD = 'Demo@12345'
const CLASS_ID = 104

/** 学生三端点用演示学生只读采样（有真实数据），题库用沙盒教师。 */
const STUDENT = { email: 'demo.stu1001@example.com', password: DEMO_PASSWORD, role: 'student' }
const TEACHER = { email: 'dev.teacher@example.com', password: DEV_PASSWORD, role: 'teacher' }

const outfile = join(ROOT, 'node_modules', '.cache', 'stage1-usePagination.mjs')
mkdirSync(dirname(outfile), { recursive: true })

await build({
  entryPoints: [join(ROOT, 'src', 'composables', 'usePagination.ts')],
  outfile,
  bundle: true,
  format: 'esm',
  platform: 'node',
  external: ['vue'],
  logLevel: 'silent',
})

const pagination = await import(`${pathToFileURL(outfile).href}?t=${Date.now()}`)

async function request(path, token) {
  const response = await fetch(`${API}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
  const body = await response.json()
  if (!response.ok || body.code !== 0) {
    throw new Error(`${path} → HTTP ${response.status} code=${body.code} ${body.message ?? ''}`)
  }
  return body.data
}

async function login(account) {
  const captcha = await request('/auth/captcha')
  const code = [...captcha.svg.matchAll(/<text[^>]*>([^<]+)<\/text>/g)]
    .map((match) => match[1])
    .join('')
    .trim()
  if (code.length !== 4) throw new Error(`验证码解析失败：${code}`)

  const response = await fetch(`${API}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      email: account.email,
      password: account.password,
      captcha_id: captcha.captcha_id,
      captcha_code: code,
    }),
  })
  const body = await response.json()
  if (!response.ok || body.code !== 0) {
    throw new Error(
      `登录 ${account.email} 失败：HTTP ${response.status} code=${body.code} ${body.message ?? ''}`,
    )
  }
  const data = body.data
  if (data.user.role !== account.role) {
    throw new Error(`${account.email} 角色应为 ${account.role}，实际 ${data.user.role}`)
  }
  return data
}

const results = []
function check(section, name, condition, detail) {
  const ok = Boolean(condition)
  results.push({ section, name, ok, detail })
  console.log(`${ok ? 'PASS' : 'FAIL'}  [${section}] ${name}  ${JSON.stringify(detail)}`)
}

const student = await login(STUDENT)
const teacher = await login(TEACHER)

/* ---------- 1. /notifications：形态 B，list === items ---------- */
{
  const raw = await request('/notifications?page=1&page_size=20', student.token)
  const pager = pagination.usePagination({ immediate: false, fetcher: async () => ({}) })
  const parsed = pager.apply(raw)

  check('notifications', 'shape = notifications', parsed.shape === 'notifications', parsed.shape)
  check(
    'notifications',
    'list === items',
    Array.isArray(raw.list) &&
      Array.isArray(raw.items) &&
      pagination.sameArray(raw.list, raw.items) &&
      parsed.aliases['list===items'] === true,
    {
      listCount: raw.list?.length ?? null,
      itemsCount: raw.items?.length ?? null,
      total: raw.total ?? null,
      page: raw.page ?? null,
      pageSize: raw.page_size ?? null,
      unreadCount: raw.unread_count ?? null,
      normalizedItems: parsed.items.length,
    },
  )
}

/* ---------- 2. /me/workbench：三组双写别名 ---------- */
{
  const raw = await request('/me/workbench', student.token)
  const inspections = pagination.inspectAliases(raw, pagination.WORKBENCH_ALIASES)
  const count = Object.fromEntries(
    inspections.map((item) => [item.primary, { primary: item.primaryCount, alias: item.aliasCount }]),
  )
  check(
    'workbench',
    'pending === pending_papers',
    inspections[0]?.equal === true && inspections[0]?.primaryCount === inspections[0]?.aliasCount,
    count,
  )
  check(
    'workbench',
    'expired === expired_papers',
    inspections[1]?.equal === true && inspections[1]?.primaryCount === inspections[1]?.aliasCount,
    count,
  )
  check(
    'workbench',
    'recent === recent_scores',
    inspections[2]?.equal === true && inspections[2]?.primaryCount === inspections[2]?.aliasCount,
    count,
  )

  const fallback = { ...raw }
  delete fallback.pending
  const viaAlias = pagination.readArray(fallback, 'pending', 'pending_papers')
  check(
    'workbench',
    '主键缺失时回退别名',
    pagination.sameArray(viaAlias, raw.pending_papers ?? []),
    { viaAlias: viaAlias.length, alias: raw.pending_papers?.length ?? null },
  )
}

/* ---------- 3. /me/classes：形态 C，仅 list ---------- */
{
  const raw = await request('/me/classes', student.token)
  const pager = pagination.usePagination({ immediate: false, fetcher: async () => ({}) })
  const parsed = pager.apply(raw)
  check(
    'me/classes',
    'shape = list-only',
    parsed.shape === 'list-only' && Array.isArray(raw.list) && typeof raw.total !== 'number',
    { shape: parsed.shape, listCount: raw.list?.length ?? null, keys: Object.keys(raw) },
  )
  check(
    'me/classes',
    'items = list',
    parsed.items.length === (raw.list?.length ?? -1),
    { parsedItems: parsed.items.length, listCount: raw.list?.length ?? null },
  )
}

/* ---------- 4. /classes/104/banks：形态 D，裸数组 ---------- */
{
  const raw = await request(`/classes/${CLASS_ID}/banks`, teacher.token)
  const pager = pagination.usePagination({ immediate: false, fetcher: async () => ({}) })
  const parsed = pager.apply(raw)
  check(
    'classes/banks',
    'shape = bare-array',
    parsed.shape === 'bare-array' && Array.isArray(raw),
    { shape: parsed.shape, isArray: Array.isArray(raw), count: Array.isArray(raw) ? raw.length : null },
  )
  check(
    'classes/banks',
    'items = raw',
    parsed.items.length === (Array.isArray(raw) ? raw.length : -1),
    { parsedItems: parsed.items.length, rawCount: Array.isArray(raw) ? raw.length : null },
  )
}

const failed = results.filter((item) => !item.ok)
console.log(`\n${results.length - failed.length}/${results.length} PASS`)
console.log(
  JSON.stringify(
    {
      api: API,
      checkedAt: new Date().toISOString(),
      accounts: {
        student: `${STUDENT.email} (id=${student.user.id})`,
        teacher: `${TEACHER.email} (id=${teacher.user.id})`,
        classId: CLASS_ID,
      },
      pass: failed.length === 0,
      results,
    },
    null,
    2,
  ),
)

if (failed.length) process.exitCode = 1
