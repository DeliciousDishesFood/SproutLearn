// 鉴权接口（契约 §2.1 / §11 认证域）。
import { api } from './client'
import type {
  AuthResult,
  AuthUser,
  CaptchaResult,
  EmailBindPayload,
  EmailBindResult,
  EmailCodePayload,
  EmailCodeResult,
  EmailRebindPayload,
  EmailRebindResult,
  LoginPayload,
  StudentRegisterPayload,
  TeacherRegisterPayload,
} from './contract'

/** 表单页自己接管错误提示，且不广播会话失效（登录/注册/验证码页保持当前页）。 */
const formConfig = { skipGlobalError: true, skipAuthRedirect: true as const }

/** 已登录页的写操作：错误内联展示，但 401 仍走全局登出。 */
const sessionConfig = { skipGlobalError: true }

export const authApi = {
  registerTeacher(payload: TeacherRegisterPayload): Promise<AuthResult> {
    return api.post<AuthResult>('/auth/teacher/register', payload, formConfig)
  },

  /** 学生邮箱注册：成功后返回 token，class_id 为 null。 */
  registerStudent(payload: StudentRegisterPayload): Promise<AuthResult> {
    return api.post<AuthResult>('/auth/student/register', payload, formConfig)
  },

  login(payload: LoginPayload): Promise<AuthResult> {
    return api.post<AuthResult>('/auth/login', payload, formConfig)
  },

  logout(): Promise<null> {
    // 登出失败不再触发全局 401 跳转，本地会话由 store 统一清理。
    return api.post<null>('/auth/logout', undefined, {
      skipGlobalError: true,
      skipAuthRedirect: true,
    })
  },

  me(): Promise<AuthUser> {
    return api.get<AuthUser>('/auth/me')
  },

  /** 图形验证码：一次性，校验失败/过期需重新获取。 */
  captcha(): Promise<CaptchaResult> {
    return api.get<CaptchaResult>('/auth/captcha', formConfig)
  },

  /** 发送邮箱验证码：42902 冷却 / 42903 配额 / 50302 邮件不可用。 */
  sendEmailCode(payload: EmailCodePayload): Promise<EmailCodeResult> {
    return api.post<EmailCodeResult>('/auth/email-code', payload, formConfig)
  },

  /** 存量账号绑定邮箱（G2 拦截页使用）。已绑定返回 40914 reason=already_bound。 */
  bindEmail(payload: EmailBindPayload): Promise<EmailBindResult> {
    return api.post<EmailBindResult>('/auth/email/bind', payload, sessionConfig)
  },

  /** 换绑邮箱：成功返回新 token，旧 token 立即失效。 */
  rebindEmail(payload: EmailRebindPayload): Promise<EmailRebindResult> {
    return api.post<EmailRebindResult>('/auth/email/rebind', payload, sessionConfig)
  },
}
