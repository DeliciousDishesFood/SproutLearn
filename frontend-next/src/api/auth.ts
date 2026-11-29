import { http, unwrap } from './client'
import type {
  AuthResult,
  AuthUser,
  BindEmailPayload,
  CaptchaResult,
  ChangePasswordPayload,
  EmailCodePayload,
  LoginPayload,
  RebindEmailPayload,
  RegisterStudentPayload,
  RegisterTeacherPayload,
  ResetPasswordPayload,
} from './types'

export const authApi = {
  captcha: () => unwrap<CaptchaResult>(http.get('/auth/captcha')),

  login: (payload: LoginPayload) => unwrap<AuthResult>(http.post('/auth/login', payload)),

  me: () => unwrap<AuthUser>(http.get('/auth/me')),

  logout: () => unwrap<unknown>(http.post('/auth/logout')),

  /** 真实 schema 还要求图形验证码（总览早期写的只有 email+purpose 不完整）。 */
  sendEmailCode: (payload: EmailCodePayload) =>
    unwrap<{ cooldown_seconds?: number; expires_in?: number }>(
      http.post('/auth/email-code', payload),
    ),

  registerStudent: (payload: RegisterStudentPayload) =>
    unwrap<AuthResult>(http.post('/auth/student/register', payload)),

  registerTeacher: (payload: RegisterTeacherPayload) =>
    unwrap<AuthResult>(http.post('/auth/teacher/register', payload)),

  bindEmail: (payload: BindEmailPayload) =>
    unwrap<{ user?: AuthUser }>(http.post('/auth/email/bind', payload)),

  /** rebind 返回新 token，调用方必须替换旧 token。 */
  rebindEmail: (payload: RebindEmailPayload) =>
    unwrap<AuthResult>(http.post('/auth/email/rebind', payload)),

  resetPassword: (payload: ResetPasswordPayload) =>
    unwrap<unknown>(http.post('/auth/password/reset', payload)),

  changePassword: (payload: ChangePasswordPayload) =>
    unwrap<unknown>(http.post('/auth/password/change', payload)),
}
