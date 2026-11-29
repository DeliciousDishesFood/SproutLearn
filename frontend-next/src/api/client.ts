import axios from 'axios'

// 只读代理到本机后端：/api/v1/* → http://127.0.0.1:8000/api/v1/*。
export const http = axios.create({
  baseURL: '/api/v1',
  timeout: 15000,
  headers: { Accept: 'application/json' },
})

export const TOKEN_KEY = 'sproutlearn.next.token'
export const USER_KEY = 'sproutlearn.next.user'
export const DEMO_KEY = 'sproutlearn.next.demo'

/** clearSession() 由 client 触发，session store 监听该事件同步内存状态（避免循环依赖）。 */
export const SESSION_CLEARED_EVENT = 'sproutlearn:next-session-cleared'

export interface ApiEnvelope<T> {
  code: number
  message: string
  data: T
  request_id?: string
  timestamp?: string
}

export class ApiError extends Error {
  code: number
  data: unknown
  retryable: boolean
  status: number | undefined

  constructor(
    code: number,
    message: string,
    options: { data?: unknown; retryable?: boolean; status?: number } = {},
  ) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.data = options.data
    this.retryable = options.retryable ?? false
    this.status = options.status
  }
}

type RedirectHandler = (path: string) => void
let redirectHandler: RedirectHandler | null = null

/** main.ts 在挂载前注入 router.replace；拦截器不直接依赖 router（避免循环 import）。 */
export function setAuthRedirect(handler: RedirectHandler | null): void {
  redirectHandler = handler
}

function currentLocation(): string {
  if (typeof window === 'undefined') return ''
  return `${window.location.pathname}${window.location.search}${window.location.hash}`
}

function navigate(path: string): void {
  if (typeof window === 'undefined') return
  if (currentLocation() === path) return
  if (redirectHandler) {
    redirectHandler(path)
    return
  }
  window.location.assign(path)
}

function alreadyOn(path: string): boolean {
  const base = path.split('?')[0]
  return currentLocation().startsWith(base)
}

function withRedirect(path: string, target = currentLocation()): string {
  if (!target || target.startsWith('/login')) return path
  if (alreadyOn(path)) return path
  const sep = path.includes('?') ? '&' : '?'
  return `${path}${sep}redirect=${encodeURIComponent(target)}`
}

function teacherContext(): boolean {
  return currentLocation().startsWith('/teacher')
}

/**
 * 全局闸门：40101/40102 清 token 去登录；40306 去绑邮箱；40305/40916 去空态。
 * 业务调用方仍会收到 ApiError，可自行决定是否额外提示。
 */
export function handleBusinessCode(code: number): void {
  switch (code) {
    case 40101:
    case 40102:
      clearSession()
      navigate(withRedirect('/login'))
      break
    case 40303:
      clearSession()
      navigate('/login?reason=disabled')
      break
    case 40306:
      navigate(withRedirect('/account/bind-email'))
      break
    case 40305:
      navigate(teacherContext() ? '/teacher/classes' : withRedirect('/student/no-class?reason=archived'))
      break
    case 40916:
      navigate(teacherContext() ? '/teacher/classes' : withRedirect('/student/no-class'))
      break
    default:
      break
  }
}

http.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

/** responseType=blob 时，错误体同样是 Blob；读回 JSON 才能拿到业务码与中文提示。 */
async function blobApiError(data: Blob, status?: number): Promise<never> {
  let body: ApiEnvelope<unknown> | null = null
  try {
    body = JSON.parse(await data.text()) as ApiEnvelope<unknown>
  } catch {
    body = null
  }
  if (body && typeof body.code === 'number') {
    const code = Number(body.code)
    handleBusinessCode(code)
    throw new ApiError(code, body.message || '请求失败', { data: body.data, status })
  }
  throw new ApiError(-1, '文件生成失败，请稍后重试', { retryable: true, status })
}

http.interceptors.response.use(
  (response) => {
    const body = response.data as ApiEnvelope<unknown>
    if (body && typeof body === 'object' && 'code' in body && body.code !== 0) {
      const code = Number(body.code)
      handleBusinessCode(code)
      throw new ApiError(code, body.message || '请求失败', { data: body.data })
    }
    return response
  },
  (error) => {
    const status = error?.response?.status as number | undefined
    const raw = error?.response?.data as unknown
    if (raw instanceof Blob) return blobApiError(raw, status)
    const body = raw as ApiEnvelope<unknown> | undefined
    if (body && typeof body.code === 'number') {
      const code = Number(body.code)
      handleBusinessCode(code)
      throw new ApiError(code, body.message || '请求失败', {
        data: body.data,
        status,
      })
    }
    throw new ApiError(-1, '暂时连不上服务器，请稍后重试', {
      retryable: true,
      status,
    })
  },
)

export function unwrap<T>(promise: Promise<{ data: ApiEnvelope<T> }>): Promise<T> {
  return promise.then((response) => response.data.data)
}

export function clearSession(): void {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
  localStorage.removeItem(DEMO_KEY)
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new Event(SESSION_CLEARED_EVENT))
  }
}
