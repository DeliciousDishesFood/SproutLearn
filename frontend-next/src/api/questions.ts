import { http, unwrap } from './client'
import type { BankQuestion, Paged, QuestionBank, QuestionQuery } from './types'

/** 题库与题目：教师组卷用。学生无权限（40301）。 */
export const questionsApi = {
  banks: (classId: number) =>
    unwrap<QuestionBank[]>(http.get(`/classes/${classId}/banks`)),

  createBank: (classId: number, payload: { name: string; description?: string | null }) =>
    unwrap<QuestionBank>(http.post(`/classes/${classId}/banks`, payload)),

  list: (classId: number, params: QuestionQuery = {}) =>
    unwrap<Paged<BankQuestion>>(http.get(`/classes/${classId}/questions`, { params })),
}
