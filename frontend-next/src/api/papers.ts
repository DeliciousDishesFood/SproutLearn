import { http, unwrap } from './client'
import type {
  Paged,
  PaperCreatePayload,
  PaperDetail,
  PaperListItem,
  PaperUpdatePayload,
  StartAttemptResult,
  TeacherAttemptRow,
} from './types'

export const papersApi = {
  /** 学生/教师均可；学生只能查当前激活班，否则 40302。 */
  list: (classId: number, params: { page?: number; page_size?: number } = {}) =>
    unwrap<Paged<PaperListItem>>(http.get(`/classes/${classId}/papers`, { params })),

  /** 仅教师；学生调用会 40301。学生取题走 attemptsApi.detail()。 */
  detail: (paperId: number) => unwrap<PaperDetail>(http.get(`/papers/${paperId}`)),

  create: (classId: number, payload: PaperCreatePayload) =>
    unwrap<PaperDetail>(http.post(`/classes/${classId}/papers`, payload)),

  update: (paperId: number, payload: PaperUpdatePayload) =>
    unwrap<PaperDetail>(http.patch(`/papers/${paperId}`, payload)),

  withdraw: (paperId: number) => unwrap<PaperDetail>(http.patch(`/papers/${paperId}/withdraw`)),

  publish: (paperId: number) => unwrap<PaperDetail>(http.post(`/papers/${paperId}/publish`)),

  /** 教师作答列表。 */
  attempts: (paperId: number, params: { page?: number; page_size?: number } = {}) =>
    unwrap<Paged<TeacherAttemptRow>>(http.get(`/papers/${paperId}/attempts`, { params })),

  /** 学生开始作答 → attempt_id；随后用 attemptsApi.detail() 取题。 */
  startAttempt: (paperId: number) =>
    unwrap<StartAttemptResult>(http.post(`/papers/${paperId}/attempts`)),

  notify: (paperId: number) => unwrap<unknown>(http.post(`/papers/${paperId}/notify`)),
}
