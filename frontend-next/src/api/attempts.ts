import { http, unwrap } from './client'
import type {
  AskSproutPayload,
  AskSproutResult,
  AttemptDetail,
  AttemptListItem,
  AttemptResult,
  Paged,
  ReviewCreatePayload,
  SaveAnswerPayload,
} from './types'

/** 实测提交返回完整结果（attempt / paper / answers），与 GET /result 同形。 */
export type SubmitAttemptResult = AttemptResult

export const attemptsApi = {
  mine: (params: { page?: number; page_size?: number } = {}) =>
    unwrap<Paged<AttemptListItem>>(http.get('/attempts/mine', { params })),

  /** 学生本人 / 同班教师；学生视角无标准答案。 */
  detail: (attemptId: number) => unwrap<AttemptDetail>(http.get(`/attempts/${attemptId}`)),

  saveAnswer: (attemptId: number, questionId: number, payload: SaveAnswerPayload) =>
    unwrap<unknown>(
      http.put(`/attempts/${attemptId}/answers/${questionId}`, payload),
    ),

  submit: (attemptId: number) =>
    unwrap<SubmitAttemptResult>(http.post(`/attempts/${attemptId}/submit`)),

  result: (attemptId: number) => unwrap<AttemptResult>(http.get(`/attempts/${attemptId}/result`)),

  /** 练习页「问问小芽」，非流式，不返回标准答案。 */
  ask: (attemptId: number, payload: AskSproutPayload) =>
    unwrap<AskSproutResult>(http.post(`/attempts/${attemptId}/ask`, payload)),

  /** 教师复核改分，返回更新后的完整结果。 */
  review: (attemptId: number, payload: ReviewCreatePayload) =>
    unwrap<AttemptResult>(http.post(`/attempts/${attemptId}/reviews`, payload)),
}
