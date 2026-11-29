import axios from 'axios'

// 只读代理到本机后端：/api/v1/* → http://127.0.0.1:8000/api/v1/*。
export const http = axios.create({
  baseURL: '/api/v1',
  timeout: 15000,
  headers: { Accept: 'application/json' },
})

export const TOKEN_KEY = 'sproutlearn.next.token'
export const USER_KEY = 'sproutlearn.next.user'

http.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

export interface ApiEnvelope<T> {
  code: number
  message: string
  data: T
}

export class ApiError extends Error {
  code: number
  constructor(code: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.code = code
  }
}

http.interceptors.response.use(
  (response) => {
    const body = response.data as ApiEnvelope<unknown>
    if (body && typeof body === 'object' && 'code' in body && body.code !== 0) {
      throw new ApiError(Number(body.code), body.message || '请求失败')
    }
    return response
  },
  (error) => {
    const body = error?.response?.data as ApiEnvelope<unknown> | undefined
    if (body && typeof body.code === 'number') {
      if (body.code === 40101 || body.code === 40102) clearSession()
      throw new ApiError(body.code, body.message || '请求失败')
    }
    throw new ApiError(-1, '暂时连不上服务器，请稍后重试')
  },
)

export function unwrap<T>(promise: Promise<{ data: ApiEnvelope<T> }>): Promise<T> {
  return promise.then((response) => response.data.data)
}

export function clearSession(): void {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
}
