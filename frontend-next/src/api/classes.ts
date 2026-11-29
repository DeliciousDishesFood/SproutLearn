import { http, unwrap } from './client'
import type {
  ActivateClassResult,
  ClassDetail,
  ClassListItem,
  ClassScores,
  ClassStudentRow,
  EnrollPayload,
  EnrollResult,
  EnrollTokenResult,
  InviteCodeResult,
  MyClassItem,
  Paged,
  PaperListItem,
  QrEnrollPayload,
} from './types'

export const classesApi = {
  /* ---------- 教师 ---------- */

  list: (params: { page?: number; page_size?: number } = {}) =>
    unwrap<Paged<ClassListItem>>(http.get('/classes', { params })),

  create: (payload: { class_name: string; course_name: string }) =>
    unwrap<ClassDetail>(http.post('/classes', payload)),

  /** 仅教师；学生调用会 40301。 */
  detail: (classId: number) => unwrap<ClassDetail>(http.get(`/classes/${classId}`)),

  archive: (classId: number) => unwrap<unknown>(http.post(`/classes/${classId}/archive`)),

  restore: (classId: number) => unwrap<unknown>(http.post(`/classes/${classId}/restore`)),

  students: (classId: number, params: { page?: number; page_size?: number } = {}) =>
    unwrap<Paged<ClassStudentRow>>(http.get(`/classes/${classId}/students`, { params })),

  setStudentStatus: (classId: number, studentId: number, status: 0 | 1) =>
    unwrap<unknown>(http.put(`/classes/${classId}/students/${studentId}/status`, { status })),

  removeStudent: (classId: number, studentId: number) =>
    unwrap<unknown>(http.delete(`/classes/${classId}/students/${studentId}`)),

  resetStudentPassword: (classId: number, studentId: number) =>
    unwrap<unknown>(http.post(`/classes/${classId}/students/${studentId}/password-reset`)),

  inviteCode: (classId: number) =>
    unwrap<InviteCodeResult>(http.get(`/classes/${classId}/invite-code`)),

  resetInviteCode: (classId: number) =>
    unwrap<InviteCodeResult>(http.post(`/classes/${classId}/invite-code/reset`)),

  enrollToken: (classId: number) =>
    unwrap<EnrollTokenResult>(http.get(`/classes/${classId}/enroll-token`)),

  scores: (classId: number) => unwrap<ClassScores>(http.get(`/classes/${classId}/scores`)),

  /* ---------- 学生 ---------- */

  mine: () => unwrap<{ list: MyClassItem[] }>(http.get('/me/classes')),

  /** 学生端作业列表；只返回当前激活班，非当前班 40302。 */
  papers: (classId: number, pageSize = 100) =>
    unwrap<Paged<PaperListItem>>(
      http.get(`/classes/${classId}/papers`, { params: { page: 1, page_size: pageSize } }),
    ),

  /** 实测 body 是 invite_code（6 位），不是总览写的 class_code。 */
  enroll: (payload: EnrollPayload) =>
    unwrap<EnrollResult>(http.post('/me/enrollments', payload)),

  enrollQr: (payload: QrEnrollPayload) =>
    unwrap<EnrollResult>(http.post('/me/enrollments/qr', payload)),

  activate: (classId: number) =>
    unwrap<ActivateClassResult>(http.post(`/me/classes/${classId}/activate`)),

  leave: (enrollmentId: number) =>
    unwrap<unknown>(http.delete(`/me/enrollments/${enrollmentId}`)),
}
