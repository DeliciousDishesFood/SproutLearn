// M2 写操作草稿接口：外部 AI 只能创建草稿，执行必须由教师 session 确认。
// 契约见 backend/app/routers/ai_drafts.py 与 action_draft_service.py。
import { api } from './client'

export type AiDraftType = 'import_questions' | 'create_paper' | 'publish_paper'
export type AiDraftStatus = 'pending' | 'confirmed' | 'rejected' | 'expired' | 'failed'

export interface AiDraftQuestion {
  type: string
  stem: string
  options?: Array<Record<string, unknown>> | null
  answer: unknown
  score?: number
}

/** 三种草稿的 payload 字段并集；按 draft_type 取用。 */
export interface AiDraftPayload {
  class_id: number
  questions?: AiDraftQuestion[]
  title?: string
  question_ids?: number[]
  paper_id?: number
  due_at?: string | null
}

export interface AiDraft {
  id: number
  draft_type: AiDraftType
  class_id: number
  payload: AiDraftPayload
  preview_text: string
  status: AiDraftStatus
  source: string
  created_at: string
  expires_at: string
  decided_at: string | null
  error_message: string | null
}

export interface AiDraftConfirmResult {
  already: boolean
  draft_id: number
  status: AiDraftStatus
}

export interface AiDraftRejectResult {
  draft_id: number
  status: AiDraftStatus
}

export const aiDraftsApi = {
  list(status?: AiDraftStatus): Promise<{ list: AiDraft[] }> {
    return api.get<{ list: AiDraft[] }>('/teacher/ai-drafts', {
      params: status ? { status } : undefined,
      skipGlobalError: true,
    })
  },

  detail(id: number): Promise<AiDraft> {
    return api.get<AiDraft>(`/teacher/ai-drafts/${id}`, { skipGlobalError: true })
  },

  confirm(id: number): Promise<AiDraftConfirmResult> {
    return api.post<AiDraftConfirmResult>(`/teacher/ai-drafts/${id}/confirm`, undefined, {
      skipGlobalError: true,
    })
  },

  /**
   * 拒绝草稿。原因当前后端未落库，仅随 body 透传；待 A/B 在 reject 接口接 reason。
   */
  reject(id: number, reason?: string): Promise<AiDraftRejectResult> {
    const body = reason?.trim() ? { reason: reason.trim() } : undefined
    return api.post<AiDraftRejectResult>(`/teacher/ai-drafts/${id}/reject`, body, {
      skipGlobalError: true,
    })
  },
}
