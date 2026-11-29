import type { Role } from '@/api/types'

declare module 'vue-router' {
  interface RouteMeta {
    /** 浏览器标题，不含「青芽 SproutLearn」后缀。 */
    title?: string
    /** 未登录可访问；登录后也可访问（如 /join）。 */
    public?: boolean
    /** 仅未登录可访问；登录后跳到角色首页。 */
    guestOnly?: boolean
    /** 不套 AppShell，由页面自己控制整屏布局。 */
    bare?: boolean
    /** 限定角色；不匹配回角色首页。 */
    role?: Role
    /** 学生页要求已有激活班级，否则去 /student/no-class。 */
    requiresClass?: boolean
  }
}

export {}
