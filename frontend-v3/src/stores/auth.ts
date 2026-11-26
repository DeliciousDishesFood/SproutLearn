// 会话状态：token + 当前用户，登录后必须再拉 /auth/me 补全字段。
import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { authApi } from '@/api/auth'
import { STORAGE_KEYS } from '@/utils/constants'
import type {
  AuthResult,
  AuthUser,
  EmailBindPayload,
  EmailRebindPayload,
  LoginPayload,
  StudentJoinPayload,
  StudentRegisterPayload,
  StudentUser,
  TeacherRegisterPayload,
  TeacherUser,
} from '@/api/contract'
import { classesApi } from '@/api/classes'
import { enrollmentsApi } from '@/api/enrollments'

function readStoredUser(): AuthUser | null {
  const raw = localStorage.getItem(STORAGE_KEYS.user)
  if (!raw) return null
  try {
    const parsed = JSON.parse(raw) as AuthUser
    if (parsed && typeof parsed === 'object' && (parsed.role === 'teacher' || parsed.role === 'student')) {
      return parsed
    }
  } catch {
    // 损坏的本地缓存直接丢弃
  }
  return null
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string>(localStorage.getItem(STORAGE_KEYS.token) ?? '')
  const user = ref<AuthUser | null>(readStoredUser())
  /** 本次页面生命周期内是否已用当前后端校验过 /auth/me（不持久化）。 */
  const sessionVerified = ref(false)

  const isLoggedIn = computed(() => Boolean(token.value))
  const role = computed<'teacher' | 'student' | null>(() => user.value?.role ?? null)
  const isTeacher = computed(() => role.value === 'teacher')
  const isStudent = computed(() => role.value === 'student')
  const teacher = computed<TeacherUser | null>(() =>
    user.value?.role === 'teacher' ? user.value : null,
  )
  const student = computed<StudentUser | null>(() =>
    user.value?.role === 'student' ? user.value : null,
  )
  const displayName = computed(() => user.value?.name ?? '青芽用户')

  function persist(): void {
    if (token.value) localStorage.setItem(STORAGE_KEYS.token, token.value)
    else localStorage.removeItem(STORAGE_KEYS.token)
    if (user.value) localStorage.setItem(STORAGE_KEYS.user, JSON.stringify(user.value))
    else localStorage.removeItem(STORAGE_KEYS.user)
  }

  function setSession(result: AuthResult): void {
    token.value = result.token
    user.value = result.user
    sessionVerified.value = false
    persist()
  }

  async function fetchMe(): Promise<AuthUser> {
    const me = await authApi.me()
    user.value = me
    sessionVerified.value = true
    persist()
    return me
  }

  async function login(payload: LoginPayload): Promise<AuthUser> {
    const result = await authApi.login(payload)
    setSession(result)
    return fetchMe()
  }

  async function registerTeacher(payload: TeacherRegisterPayload): Promise<AuthUser> {
    const result = await authApi.registerTeacher(payload)
    setSession(result)
    return fetchMe()
  }

  /** 学生邮箱注册：注册成功即登录，此时尚未入班（class_id 为 null）。 */
  async function registerStudent(payload: StudentRegisterPayload): Promise<AuthUser> {
    const result = await authApi.registerStudent(payload)
    setSession(result)
    return fetchMe()
  }

  /** 存量账号绑定邮箱：成功后刷新 /auth/me，解除 must_bind_email。 */
  async function bindEmail(payload: EmailBindPayload): Promise<AuthUser> {
    const result = await authApi.bindEmail(payload)
    user.value = result.user
    sessionVerified.value = true
    persist()
    return fetchMe()
  }

  /** 换绑邮箱：后端重签 token，旧 token 立即失效；必须用新 token 覆盖。 */
  async function rebindEmail(payload: EmailRebindPayload): Promise<AuthUser> {
    const result = await authApi.rebindEmail(payload)
    token.value = result.token
    user.value = result.user
    sessionVerified.value = false
    persist()
    return fetchMe()
  }

  /**
   * 切换激活班级：后端只更新会话里的 class_id，不重签 JWT。
   * 因此必须重拉 /auth/me，让前端 user.class_id 与权威值一致。
   */
  async function switchClass(classId: number): Promise<AuthUser> {
    await enrollmentsApi.activate(classId)
    sessionVerified.value = false
    return fetchMe()
  }

  /** 退班：返回服务端改选后的激活班级（可能为 null）。 */
  async function leaveClass(enrollmentId: number): Promise<number | null> {
    const result = await enrollmentsApi.leave(enrollmentId)
    sessionVerified.value = false
    await fetchMe()
    return result.active_class_id
  }

  async function joinClass(payload: StudentJoinPayload): Promise<AuthUser> {
    const result = await classesApi.join(payload)
    token.value = result.token
    user.value = result.user
    sessionVerified.value = false
    persist()
    return fetchMe()
  }

  function clear(): void {
    token.value = ''
    user.value = null
    sessionVerified.value = false
    persist()
  }

  async function logout(): Promise<void> {
    if (token.value) {
      try {
        await authApi.logout()
      } catch {
        // 登出失败也要清本地会话
      }
    }
    clear()
  }

  return {
    token,
    user,
    sessionVerified,
    isLoggedIn,
    role,
    isTeacher,
    isStudent,
    teacher,
    student,
    displayName,
    setSession,
    fetchMe,
    login,
    registerTeacher,
    registerStudent,
    bindEmail,
    rebindEmail,
    switchClass,
    leaveClass,
    joinClass,
    clear,
    logout,
  }
})
