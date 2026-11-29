import type { Router } from 'vue-router'
import type { AuthUser, Role } from '@/api/types'
import { session } from '@/lib/session'

export function landingFor(user: AuthUser | null): string {
  if (!user) return '/login'
  if (user.must_change_password) return '/account/change-password?forced=1'
  if (user.must_bind_email) return '/account/bind-email'
  return session.roleHome(user.role)
}

function safeRedirect(fullPath: string): Record<string, string> {
  if (!fullPath || fullPath === '/' || fullPath.startsWith('/login')) return {}
  return { redirect: fullPath }
}

/**
 * 路由闸门（补充包 §3.3）：
 * 公共页 → 登录态 / 强改密 / 强绑邮箱 → 角色 → 学生班级。
 * 401 的全局清会话在 client 拦截器，这里只做导航前置判断。
 */
export function installGuards(router: Router): void {
  router.beforeEach(async (to) => {
    if (to.meta.title) document.title = `${to.meta.title} · 青芽 SproutLearn`

    if (!session.isLoggedIn.value) {
      if (to.meta.public === true) return true
      return { path: '/login', query: safeRedirect(to.fullPath) }
    }

    if (!session.user.value && session.state.token) {
      await session.restore()
    }

    const user = session.user.value
    if (!user) {
      session.logout()
      return { path: '/login', query: safeRedirect(to.fullPath) }
    }

    if (to.meta.guestOnly === true) return { path: landingFor(user) }

    // 两个强制标记同时存在时，先改密；否则会在两页之间来回弹。
    if (user.must_change_password) {
      if (to.path !== '/account/change-password') {
        return { path: '/account/change-password', query: { forced: '1' } }
      }
    } else if (user.must_bind_email) {
      if (to.path !== '/account/bind-email') return { path: '/account/bind-email' }
    }

    const required = to.meta.role as Role | undefined
    if (required && user.role !== required) {
      return { path: session.roleHome(user.role) }
    }

    if (to.meta.requiresClass === true && user.role === 'student' && !session.hasClass.value) {
      return { path: '/student/no-class' }
    }

    return true
  })
}
