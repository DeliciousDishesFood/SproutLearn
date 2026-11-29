import { http, unwrap } from './client'
import type {
  AssistantHistoryItem,
  AssistantQuota,
  AssistantStreamBody,
  AssistantStreamInput,
  Role,
} from './types'

const UUID_V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/

const ALLOWED_INPUT_KEYS = new Set(['conversationId', 'message', 'history', 'classId'])
const ALLOWED_BODY_KEYS = new Set(['conversation_id', 'message', 'history', 'class_id'])

function assertHistory(history: AssistantHistoryItem[]): void {
  if (history.length > 20) throw new Error('history 最多 20 条')
  let chars = 0
  for (const item of history) {
    if (item.role !== 'user' && item.role !== 'assistant') {
      throw new Error('history.role 只能是 user/assistant')
    }
    if (item.content.length < 1 || item.content.length > 2000) {
      throw new Error('history.content 长度必须为 1–2000')
    }
    chars += item.content.length
  }
  if (chars > 12000) throw new Error('history 总字符超过 12000')
}

/**
 * SSE 请求体构造（PRD §6.2 / 裁决 §三-3）：
 * - 学生：请求体禁止出现 class_id（传了 → 43006，且已消耗配额）；
 * - 教师：必须带 class_id（不带 → 422 40001）；
 * - 多余键直接断言，避免把 UI 状态误带进契约。
 */
export function buildAssistantStreamBody(
  role: Role,
  input: AssistantStreamInput,
): AssistantStreamBody {
  for (const key of Object.keys(input)) {
    if (!ALLOWED_INPUT_KEYS.has(key)) throw new Error(`不允许的请求字段：${key}`)
  }

  const conversationId = input.conversationId.trim().toLowerCase()
  if (!UUID_V4.test(conversationId)) throw new Error('conversation_id 必须是 UUID v4')

  const message = input.message.trim()
  if (!message) throw new Error('message 不能为空')
  if (message.length > 2000) throw new Error('message 不能超过 2000 字符')

  const history = input.history ?? []
  assertHistory(history)

  const body: AssistantStreamBody = {
    conversation_id: conversationId,
    message,
    history: history.map((item) => ({ role: item.role, content: item.content })),
  }

  if (role === 'student') {
    if (input.classId !== undefined) throw new Error('学生请求禁止携带 class_id')
  } else {
    if (input.classId === undefined || input.classId < 1) {
      throw new Error('教师必须提供 class_id')
    }
    body.class_id = input.classId
  }

  for (const key of Object.keys(body)) {
    if (!ALLOWED_BODY_KEYS.has(key)) throw new Error(`不允许的请求体字段：${key}`)
  }
  return body
}

export const assistantApi = {
  quota: () => unwrap<AssistantQuota>(http.get('/ai/assistant/quota')),
  streamPath: '/api/v1/ai/assistant/stream',
  buildStreamBody: buildAssistantStreamBody,
}
