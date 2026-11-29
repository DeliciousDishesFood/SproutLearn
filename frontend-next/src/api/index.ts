import { http, unwrap } from './client'
import type {
  AuthResult,
  CaptchaResult,
  LoginPayload,
  MyClassItem,
  Paged,
  PaperItem,
  StudentWorkbench,
} from './types'

export const authApi = {
  captcha: () => unwrap<CaptchaResult>(http.get('/auth/captcha')),
  login: (payload: LoginPayload) => unwrap<AuthResult>(http.post('/auth/login', payload)),
  me: () => http.get('/auth/me').then((response) => response.data.data),
}

export const workbenchApi = {
  student: () => unwrap<StudentWorkbench>(http.get('/me/workbench')),
  activity: (weeks = 12) =>
    unwrap<{ items: { date: string; answers: number }[] }>(
      http.get('/me/activity', { params: { weeks } }),
    ),
}

export const classesApi = {
  mine: () => unwrap<{ list: MyClassItem[] }>(http.get('/me/classes')),
  papers: (classId: number, pageSize = 50) =>
    unwrap<Paged<PaperItem>>(
      http.get(`/classes/${classId}/papers`, { params: { page: 1, page_size: pageSize } }),
    ),
  activate: (classId: number) => unwrap<unknown>(http.post(`/me/classes/${classId}/activate`)),
}
