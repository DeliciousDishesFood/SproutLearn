import { ApiError, TOKEN_KEY, handleBusinessCode, http, unwrap } from './client'
import type {
  BankQuestion,
  ImportCommitResult,
  ImportPreviewResult,
  Paged,
  QuestionBank,
  QuestionQuery,
  QuestionUpdatePayload,
} from './types'

export interface ExplainStreamHandlers {
  onMeta?: (data: Record<string, unknown>) => void
  onDelta: (content: string) => void
  onDone?: (data: Record<string, unknown>) => void
}

function previewForm(source: Blob, filename: string, bankId?: number): FormData {
  const form = new FormData()
  form.append('file', source, filename)
  if (bankId) form.append('bank_id', String(bankId))
  return form
}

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

  /** 模板解析预览：不落库，返回 token 供 commit。 */
  importPreview: (classId: number, source: Blob, filename: string, bankId?: number) =>
    unwrap<ImportPreviewResult>(
      http.post(`/classes/${classId}/questions/import/preview`, previewForm(source, filename, bankId), {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 60000,
      }),
    ),

  /** AI 智能识别预览：与模板预览同一份文本，不落库。 */
  aiPreview: (
    classId: number,
    source: Blob,
    filename: string,
    bankId?: number,
    maxQuestions = 50,
  ) => {
    const form = previewForm(source, filename, bankId)
    form.append('max_questions', String(maxQuestions))
    return unwrap<ImportPreviewResult>(
      http.post(`/classes/${classId}/questions/import/ai-preview`, form, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 180000,
      }),
    )
  },

  /** 提交预览 token；bank_id 为空时后端自动创建/复用「导入题库」。 */
  importCommit: (classId: number, payload: { token: string; bank_id?: number | null }) =>
    unwrap<ImportCommitResult>(
      http.post(`/classes/${classId}/questions/import/commit`, payload, { timeout: 120000 }),
    ),

  /**
   * 讲评 SSE：后端先发模板全文，再发 AI 增量。
   * 不走 axios，避免响应拦截器把 text/event-stream 当 JSON。
   */
  explainStream: async (
    questionId: number,
    handlers: ExplainStreamHandlers,
    signal?: AbortSignal,
  ): Promise<void> => {
    const token = typeof localStorage === 'undefined' ? null : localStorage.getItem(TOKEN_KEY)
    let response: Response
    try {
      response = await fetch(`/api/v1/questions/${questionId}/explain/stream`, {
        method: 'POST',
        headers: {
          Accept: 'text/event-stream',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        signal,
      })
    } catch (cause) {
      if ((cause as Error)?.name === 'AbortError') throw cause
      throw new ApiError(-1, '讲解连接失败，请稍后重试', { retryable: true })
    }

    if (!response.ok) {
      let code = -1
      let message = `讲解请求失败（HTTP ${response.status}）`
      try {
        const body = (await response.json()) as { code?: number; message?: string }
        if (typeof body.code === 'number') code = body.code
        if (body.message) message = body.message
      } catch {
        // 非 JSON 错误体，保留 HTTP 文案。
      }
      handleBusinessCode(code)
      throw new ApiError(code, message, { status: response.status })
    }

    const contentType = response.headers.get('content-type') ?? ''
    if (!response.body || !contentType.includes('text/event-stream')) {
      throw new ApiError(-1, '讲解响应格式异常，请稍后重试')
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder('utf-8')
    let buffer = ''
    let finished = false

    const consume = (block: string): void => {
      let event = 'message'
      const dataLines: string[] = []
      for (const line of block.split('\n')) {
        if (!line || line.startsWith(':')) continue
        const colon = line.indexOf(':')
        const field = colon < 0 ? line : line.slice(0, colon)
        let value = colon < 0 ? '' : line.slice(colon + 1)
        if (value.startsWith(' ')) value = value.slice(1)
        if (field === 'event') event = value.trim()
        else if (field === 'data') dataLines.push(value)
      }
      if (!dataLines.length) return

      let raw: Record<string, unknown>
      try {
        raw = JSON.parse(dataLines.join('\n')) as Record<string, unknown>
      } catch {
        return
      }
      if (event === 'delta' && typeof raw.content === 'string') {
        handlers.onDelta(raw.content)
      } else if (event === 'meta') {
        handlers.onMeta?.(raw)
      } else if (event === 'done') {
        finished = true
        handlers.onDone?.(raw)
      } else if (event === 'error') {
        const code = Number(raw.code)
        throw new ApiError(Number.isFinite(code) ? code : -1, String(raw.message || '讲解失败'))
      }
    }

    try {
      while (!finished) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n')
        let boundary = buffer.indexOf('\n\n')
        while (boundary >= 0 && !finished) {
          const block = buffer.slice(0, boundary)
          buffer = buffer.slice(boundary + 2)
          consume(block)
          boundary = buffer.indexOf('\n\n')
        }
      }
      if (!finished && buffer.trim()) consume(buffer)
    } finally {
      reader.releaseLock()
    }
  },
}
