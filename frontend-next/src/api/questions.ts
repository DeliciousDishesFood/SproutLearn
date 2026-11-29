import { http, unwrap } from './client'
import type {
  BankQuestion,
  Paged,
  QuestionBank,
  QuestionQuery,
  QuestionUpdatePayload,
} from './types'

/** 题库与题目：教师组卷用。学生无权限（40301）。 */
export const questionsApi = {
  banks: (classId: number) =>
    unwrap<QuestionBank[]>(http.get(`/classes/${classId}/banks`)),

  createBank: (classId: number, payload: { name: string; description?: string | null }) =>
    unwrap<QuestionBank>(http.post(`/classes/${classId}/banks`, payload)),

  updateBank: (
    bankId: number,
    payload: { name?: string; description?: string | null },
  ) => unwrap<QuestionBank>(http.patch(`/banks/${bankId}`, payload)),

  /** 库内有题时后端 40912，不物理删除。 */
  deleteBank: (bankId: number) => unwrap<unknown>(http.delete(`/banks/${bankId}`)),

  list: (classId: number, params: QuestionQuery = {}) =>
    unwrap<Paged<BankQuestion>>(http.get(`/classes/${classId}/questions`, { params })),

  update: (questionId: number, payload: QuestionUpdatePayload) =>
    unwrap<BankQuestion>(http.patch(`/questions/${questionId}`, payload)),

  /** 被已发布试卷引用时 40909。 */
  remove: (questionId: number) => unwrap<unknown>(http.delete(`/questions/${questionId}`)),
}
