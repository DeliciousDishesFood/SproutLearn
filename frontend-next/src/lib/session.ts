import { computed, reactive } from 'vue'
import { authApi } from '@/api/auth'
import { classesApi } from '@/api/classes'
import {
  clearSession,
  DEMO_KEY,
  http,
  SESSION_CLEARED_EVENT,
  TOKEN_KEY,
  USER_KEY,
} from '@/api/client'
import type { AuthResult, AuthUser, LoginPayload, Role } from '@/api/types'
import { DEMO_USER } from '@/lib/demo'

function readUser(): AuthUser | null {
  const raw = localStorage.getItem(USER_KEY)
  if (!raw) return null
  try {
    const parsed = JSON.parse(raw) as AuthUser
    return parsed && typeof parsed === 'object' ? parsed : null
  } catch {
    return null
  }
}

const cachedUser = readUser()
const cachedToken = localStorage.getItem(TOKEN_KEY) ?? ''

const state = reactive({
  token: cachedToken,
  user: cachedUser,
  /** 显式演示标记：缺 token 不再自动当成 demo，避免过期会话被误判为登录。 */
  demo: localStorage.getItem(DEMO_KEY) === '1',
  /** restore() 是否已跑过，供路由守卫判断是否需要补拉 /auth/me。 */
  restored: false,
})

function resetLocal(): void {
  state.token = ''
  state.user = null
  state.demo = false
  state.restored = true
}

function storeUser(user: AuthUser): void {
  state.user = user
  localStorage.setItem(USER_KEY, JSON.stringify(user))
}

function homeOf(role: Role | null | undefined): string {
  if (role === 'teacher') return '/teacher'
  if (role === 'student') return '/student'
  return '/login'
}

/** 全局 401 清会话后，内存状态同步归零（client 不能反向依赖 store）。 */
if (typeof window !== 'undefined') {
  window.addEventListener(SESSION_CLEARED_EVENT, resetLocal)
}

export const session = {
  state,

  isLoggedIn: computed(() => Boolean(state.token) || state.demo),
  user: computed<AuthUser | null>(() => state.user),
  role: computed<Role | null>(() => state.user?.role ?? null),
  activeClassId: computed<number | null>(() => state.user?.class_id ?? null),
  mustBindEmail: computed(() => state.user?.must_bind_email === true),
  mustChangePassword: computed(() => state.user?.must_change_password === true),
  hasClass: computed(() => {
    const user = state.user
    if (!user || user.role !== 'student') return true
    // G3：优先信 classes_count（/me/classes 为空时后端会给 0），再退回 class_id。
    if (typeof user.classes_count === 'number') return user.classes_count > 0
    return Boolean(user.class_id)
  }),

  /** 角色首页；没有角色时回登录。 */
  roleHome(role: Role | null = state.user?.role ?? null): string {
    return homeOf(role)
  },

  /**
   * 启动时用 token 恢复用户；401 由拦截器清会话，网络错误保留缓存用户，
   * 避免后端短暂不可用就把人踢回登录页。
   */
  async restore(): Promise<void> {
    if (!state.token) {
      state.restored = true
      return
    }
    try {
      const me = await authApi.me()
      storeUser(me)
    } catch {
      // 40101/40102 已由 client 清 token；其他错误沿用本地缓存。
    } finally {
      state.restored = true
    }
  },

  async login(payload: LoginPayload): Promise<AuthUser> {
    const result = await authApi.login(payload)
    state.token = result.token
    state.demo = false
    localStorage.setItem(TOKEN_KEY, result.token)
    localStorage.removeItem(DEMO_KEY)
    if (result.user) storeUser(result.user)
    const me = await authApi.me()
    storeUser(me)
    return me
  },

  /** 注册接口直接返回 token + user，统一在这里落盘，避免页面各写 localStorage。 */
  adoptAuth(result: AuthResult): void {
    state.token = result.token
    state.demo = false
    state.restored = true
    localStorage.setItem(TOKEN_KEY, result.token)
    localStorage.removeItem(DEMO_KEY)
    if (result.user) storeUser(result.user)
  },

  enterDemo(): void {
    state.token = ''
    state.demo = true
    state.user = DEMO_USER
    state.restored = true
    localStorage.removeItem(TOKEN_KEY)
    localStorage.setItem(DEMO_KEY, '1')
    localStorage.setItem(USER_KEY, JSON.stringify(DEMO_USER))
  },

  setUser(user: AuthUser): void {
    storeUser(user)
  },

  /**
   * 全站唯一允许调用 activate 的地方（裁决 Q2）。调用方负责给出可见提示。
   * 顺序固定：activate → 更新 user → 调用方再拉数据。
   */
  async ensureActiveClass(classId: number): Promise<AuthUser> {
    if (!state.user) throw new Error('未登录，无法切换班级')
    if (state.user.class_id === classId) return state.user
    const result = await classesApi.activate(classId)
    storeUser(result.user)
    return result.user
  },

  /** 本地立即清空；远端注销用原 token 静默补发，不阻塞跳转。 */
  logout(): void {
    const token = state.token
    resetLocal()
    clearSession()
    if (token) {
      void http
        .post('/auth/logout', null, { headers: { Authorization: `Bearer ${token}` } })
        .catch(() => undefined)
    }
  },
}
