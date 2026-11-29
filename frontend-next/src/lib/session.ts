import { computed, reactive } from 'vue'
import { authApi } from '@/api'
import { clearSession, TOKEN_KEY, USER_KEY } from '@/api/client'
import type { AuthUser, LoginPayload } from '@/api/types'
import { DEMO_USER } from './demo'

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

const state = reactive({
  token: localStorage.getItem(TOKEN_KEY) ?? '',
  user: readUser(),
  /** 未登录直接看设计稿时置 true；真实登录后为 false。 */
  demo: localStorage.getItem(USER_KEY) === null ? false : !localStorage.getItem(TOKEN_KEY),
})

export const session = {
  state,
  isLoggedIn: computed(() => Boolean(state.token) || state.demo),
  user: computed<AuthUser | null>(() => state.user),

  async login(payload: LoginPayload): Promise<AuthUser> {
    const result = await authApi.login(payload)
    state.token = result.token
    state.demo = false
    localStorage.setItem(TOKEN_KEY, result.token)
    const me = (await authApi.me()) as AuthUser
    state.user = me
    localStorage.setItem(USER_KEY, JSON.stringify(me))
    return me
  },

  enterDemo(): void {
    state.token = ''
    state.demo = true
    state.user = DEMO_USER
    localStorage.removeItem(TOKEN_KEY)
    localStorage.setItem(USER_KEY, JSON.stringify(DEMO_USER))
  },

  setUser(user: AuthUser): void {
    state.user = user
    localStorage.setItem(USER_KEY, JSON.stringify(user))
  },

  logout(): void {
    state.token = ''
    state.user = null
    state.demo = false
    clearSession()
  },
}
