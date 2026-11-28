// M1 悬浮助手接口：SSE 八事件消费与配额查询（契约 §4.10 / §5 / §8.5）。
// 只做“事件名即类型 + 严格字段集合”的轻量校验；非法事件丢弃并埋点，不中断整流。
import { ApiError, api } from './client'
import { API_BASE_URL, ASSISTANT_ERROR_TEXT, STORAGE_KEYS } from '@/utils/constants'

export type AssistantRole = 'student' | 'teacher'
export type AssistantToolName =
  | 'study_overview'
  | 'wrong_questions'
  | 'papers'
  | 'scores'
  | 'knowledge_search'
export type AssistantLayer = 'public' | 'personal' | 'management'
export type AssistantToolStatus = 'ok' | 'denied' | 'error'

export interface AssistantMeta {
  request_id: string
  conversation_id: string
  model: string
  engine?: string
  policy_version?: string
  degraded?: boolean
}

export interface AssistantThinkingPayload {
  step: number
  text: string
}

export interface AssistantToolCallPayload {
  call_id: string
  tool_name: AssistantToolName
  arguments_summary?: Record<string, string | number | boolean>
  layer?: AssistantLayer
}

export interface AssistantToolResultPayload {
  call_id: string
  status: AssistantToolStatus
  summary?: string
  elapsed_ms?: number
}

export interface AssistantErrorPayload {
  code: number
  message: string
  retryable: boolean
}

export interface AssistantDonePayload {
  finish_reason: 'stop' | 'length'
  elapsed_ms?: number
  degraded?: boolean
  usage?: {
    prompt_tokens?: number
    completion_tokens?: number
    total_tokens?: number
  }
}

export interface AssistantQuota {
  role: AssistantRole
  date: string
  daily_limit: number
  used: number
  /** Redis 降级时后端返回 null，展示“配额暂不可查”。 */
  remaining: number | null
  cooldown_remaining: number
  degraded: boolean
}

export interface AssistantHistoryItem {
  role: 'user' | 'assistant'
  content: string
}

/** 契约 §4.10：学生禁止携带 class_id（后端 403/43006）。 */
export interface AssistantStreamPayload {
  conversation_id: string
  message: string
  history: AssistantHistoryItem[]
  class_id?: number
}

export interface AssistantStreamHandlers {
  onMeta?: (payload: AssistantMeta) => void
  onThinking?: (payload: AssistantThinkingPayload) => void
  onToolCall?: (payload: AssistantToolCallPayload) => void
  onToolResult?: (payload: AssistantToolResultPayload) => void
  onDelta: (content: string) => void
  onError?: (payload: AssistantErrorPayload) => void
  onDone?: (payload: AssistantDonePayload) => void
  /** 被丢弃的事件/协议异常埋点，不展示给用户。 */
  onProtocolNotice?: (kind: string) => void
}

export interface AssistantStreamHandle {
  promise: Promise<void>
  abort: () => void
}

const CONNECT_TIMEOUT_MS = 10000
const FIRST_EVENT_TIMEOUT_MS = 5000
const GAP_TIMEOUT_MS = 30000
const TOTAL_TIMEOUT_MS = 120000

const TOOL_NAMES: AssistantToolName[] = [
  'study_overview',
  'wrong_questions',
  'papers',
  'scores',
  'knowledge_search',
]
const CALL_ID_RE = /^tc_[0-9a-f]{8}$/
const FINISH_REASONS = ['stop', 'length'] as const
const TOOL_STATUS: AssistantToolStatus[] = ['ok', 'denied', 'error']
const LAYERS: AssistantLayer[] = ['public', 'personal', 'management']

type JsonObject = Record<string, unknown>

function isObject(value: unknown): value is JsonObject {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function isText(value: unknown, min = 0, max = Number.MAX_SAFE_INTEGER): value is string {
  return typeof value === 'string' && value.length >= min && value.length <= max
}

function isInt(value: unknown, min = 0, max = Number.MAX_SAFE_INTEGER): value is number {
  return typeof value === 'number' && Number.isInteger(value) && value >= min && value <= max
}

/** 严格字段集合：必填齐全且无多余键（对应 additionalProperties:false）。 */
function hasKeys(value: JsonObject, required: string[], optional: string[] = []): boolean {
  const allowed = new Set([...required, ...optional])
  for (const key of Object.keys(value)) {
    if (!allowed.has(key)) return false
  }
  return required.every((key) => key in value)
}

function readMeta(value: unknown): AssistantMeta | null {
  if (!isObject(value) || !hasKeys(value, ['request_id', 'conversation_id', 'model'], ['engine', 'policy_version', 'degraded'])) {
    return null
  }
  if (!isText(value.request_id, 8, 64) || !isText(value.conversation_id, 36, 36) || !isText(value.model, 1, 64)) return null
  if ('engine' in value && !isText(value.engine, 1, 32)) return null
  if ('policy_version' in value && !isText(value.policy_version, 1, 16)) return null
  if ('degraded' in value && typeof value.degraded !== 'boolean') return null
  return value as unknown as AssistantMeta
}

function readThinking(value: unknown): AssistantThinkingPayload | null {
  if (!isObject(value) || !hasKeys(value, ['step', 'text'])) return null
  if (!isInt(value.step, 1, 3) || !isText(value.text, 1, 2000)) return null
  return { step: value.step, text: value.text }
}

function readToolCall(value: unknown): AssistantToolCallPayload | null {
  if (!isObject(value) || !hasKeys(value, ['call_id', 'tool_name'], ['arguments_summary', 'layer'])) return null
  if (!isText(value.call_id) || !CALL_ID_RE.test(value.call_id)) return null
  if (!TOOL_NAMES.includes(value.tool_name as AssistantToolName)) return null
  if ('layer' in value && !LAYERS.includes(value.layer as AssistantLayer)) return null
  let summary: AssistantToolCallPayload['arguments_summary']
  if ('arguments_summary' in value) {
    if (!isObject(value.arguments_summary)) return null
    const entries = Object.entries(value.arguments_summary)
    if (entries.length > 8) return null
    summary = {}
    for (const [key, item] of entries) {
      if (key.length > 20) return null
      if (!['string', 'number', 'boolean'].includes(typeof item)) return null
      summary[key] = item as string | number | boolean
    }
  }
  return {
    call_id: value.call_id,
    tool_name: value.tool_name as AssistantToolName,
    ...(summary ? { arguments_summary: summary } : {}),
    ...('layer' in value ? { layer: value.layer as AssistantLayer } : {}),
  }
}

function readToolResult(value: unknown): AssistantToolResultPayload | null {
  if (!isObject(value) || !hasKeys(value, ['call_id', 'status'], ['summary', 'elapsed_ms'])) return null
  if (!isText(value.call_id) || !CALL_ID_RE.test(value.call_id)) return null
  if (!TOOL_STATUS.includes(value.status as AssistantToolStatus)) return null
  if ('summary' in value && !isText(value.summary, 0, 1000)) return null
  if ('elapsed_ms' in value && !isInt(value.elapsed_ms, 0, 8000)) return null
  return {
    call_id: value.call_id,
    status: value.status as AssistantToolStatus,
    ...('summary' in value ? { summary: value.summary as string } : {}),
    ...('elapsed_ms' in value ? { elapsed_ms: value.elapsed_ms as number } : {}),
  }
}

function readDelta(value: unknown): string | null {
  if (!isObject(value) || !hasKeys(value, ['content'])) return null
  return isText(value.content, 1, 4000) ? value.content : null
}

function readError(value: unknown): AssistantErrorPayload | null {
  if (!isObject(value) || !hasKeys(value, ['code', 'message', 'retryable'])) return null
  if (!isInt(value.code, 40000, 59999) || !isText(value.message, 1, 200)) return null
  if (typeof value.retryable !== 'boolean') return null
  return { code: value.code, message: value.message, retryable: value.retryable }
}

function readDone(value: unknown): AssistantDonePayload | null {
  if (!isObject(value) || !hasKeys(value, ['finish_reason'], ['elapsed_ms', 'degraded', 'usage'])) return null
  if (!FINISH_REASONS.includes(value.finish_reason as (typeof FINISH_REASONS)[number])) return null
  if ('elapsed_ms' in value && !isInt(value.elapsed_ms, 0, 90000)) return null
  if ('degraded' in value && typeof value.degraded !== 'boolean') return null
  if ('usage' in value) {
    if (!isObject(value.usage) || !hasKeys(value.usage, [], ['prompt_tokens', 'completion_tokens', 'total_tokens'])) return null
    for (const item of Object.values(value.usage)) {
      if (!isInt(item, 0)) return null
    }
  }
  return value as unknown as AssistantDonePayload
}

function parseBlock(block: string): { event: string; raw: string } | null {
  let event = 'message'
  const dataLines: string[] = []
  for (const line of block.split(/\r?\n/)) {
    if (!line || line.startsWith(':')) continue
    if (line.startsWith('event:')) event = line.slice(6).trim()
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).replace(/^ /, ''))
  }
  if (dataLines.length === 0) return null
  return { event, raw: dataLines.join('\n') }
}

/** 契约 §6.2：UUID v4 小写；新建/清空会话都走这里。 */
export function createConversationId(): string {
  const cryptoApi = typeof crypto === 'undefined' ? undefined : crypto
  if (cryptoApi && typeof cryptoApi.randomUUID === 'function') return cryptoApi.randomUUID().toLowerCase()
  const bytes = new Uint8Array(16)
  if (cryptoApi && typeof cryptoApi.getRandomValues === 'function') cryptoApi.getRandomValues(bytes)
  else {
    for (let i = 0; i < bytes.length; i += 1) bytes[i] = Math.floor(Math.random() * 256)
  }
  bytes[6] = (bytes[6] & 0x0f) | 0x40
  bytes[8] = (bytes[8] & 0x3f) | 0x80
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('')
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`
}

async function readErrorEnvelope(response: Response, fallback: string): Promise<ApiError> {
  let message = fallback
  try {
    const body = (await response.json()) as { message?: unknown }
    if (body && typeof body.message === 'string' && body.message) message = body.message
  } catch {
    // 非 JSON 响应保持默认文案
  }
  return new ApiError({ code: -1, message, http_status: response.status })
}

async function runStream(
  payload: AssistantStreamPayload,
  handlers: AssistantStreamHandlers,
  controller: AbortController,
): Promise<void> {
  const token = localStorage.getItem(STORAGE_KEYS.token)
  let connectTimedOut = false
  const connectTimer = window.setTimeout(() => {
    connectTimedOut = true
    controller.abort()
  }, CONNECT_TIMEOUT_MS)

  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}/ai/assistant/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'text/event-stream',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(payload),
      signal: controller.signal,
    })
  } catch {
    window.clearTimeout(connectTimer)
    if (connectTimedOut) throw new ApiError({ code: -1, message: '连接超时，请重试' })
    if (controller.signal.aborted) throw new ApiError({ code: -1, message: ASSISTANT_ERROR_TEXT.STOPPED })
    throw new ApiError({ code: -1, message: '网络异常，请稍后重试' })
  }
  window.clearTimeout(connectTimer)

  const contentType = response.headers.get('content-type') ?? ''
  if (!response.ok || !contentType.includes('text/event-stream') || !response.body) {
    throw await readErrorEnvelope(response, ASSISTANT_ERROR_TEXT.START_FAILED)
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let metaSeen = false
  let terminal = false
  let closed = false
  let invalidBlocks = 0
  let timeoutReason: 'first' | 'gap' | 'total' | 'parse' | 'protocol' | null = null

  const abortWith = (reason: typeof timeoutReason): void => {
    if (timeoutReason === null) timeoutReason = reason
    controller.abort()
  }

  let firstByte = false
  const firstTimer = window.setTimeout(() => abortWith('first'), FIRST_EVENT_TIMEOUT_MS)
  let gapTimer = window.setTimeout(() => abortWith('gap'), GAP_TIMEOUT_MS)
  const totalTimer = window.setTimeout(() => abortWith('total'), TOTAL_TIMEOUT_MS)

  const touch = (): void => {
    window.clearTimeout(gapTimer)
    gapTimer = window.setTimeout(() => abortWith('gap'), GAP_TIMEOUT_MS)
  }

  const notice = (kind: string): void => {
    handlers.onProtocolNotice?.(kind)
  }

  const dispatch = (block: string): void => {
    const parsed = parseBlock(block)
    if (!parsed) return
    let payloadValue: unknown
    try {
      payloadValue = JSON.parse(parsed.raw)
    } catch {
      invalidBlocks += 1
      notice('json_invalid')
      if (invalidBlocks >= 3) abortWith('parse')
      return
    }
    invalidBlocks = 0
    if (terminal) {
      notice('after_terminal')
      return
    }
    const { event } = parsed
    // meta 必须是首个事件；其余事件先到即协议违规。
    if (!metaSeen && event !== 'meta') {
      notice('event_before_meta')
      abortWith('protocol')
      return
    }
    switch (event) {
      case 'meta': {
        if (metaSeen) {
          notice('duplicate_meta')
          return
        }
        const meta = readMeta(payloadValue)
        if (!meta) {
          notice('invalid_meta')
          return
        }
        metaSeen = true
        window.clearTimeout(firstTimer)
        handlers.onMeta?.(meta)
        return
      }
      case 'thinking': {
        const thinking = readThinking(payloadValue)
        if (!thinking) {
          notice('invalid_thinking')
          return
        }
        handlers.onThinking?.(thinking)
        return
      }
      case 'tool_call': {
        const call = readToolCall(payloadValue)
        if (!call) {
          notice('invalid_tool_call')
          return
        }
        handlers.onToolCall?.(call)
        return
      }
      case 'tool_result': {
        const result = readToolResult(payloadValue)
        if (!result) {
          notice('invalid_tool_result')
          return
        }
        handlers.onToolResult?.(result)
        return
      }
      case 'delta': {
        const content = readDelta(payloadValue)
        if (content === null) {
          notice('invalid_delta')
          return
        }
        handlers.onDelta(content)
        return
      }
      case 'error': {
        const errorPayload = readError(payloadValue)
        if (!errorPayload) {
          notice('invalid_error')
          return
        }
        terminal = true
        closed = true
        handlers.onError?.(errorPayload)
        return
      }
      case 'done': {
        const done = readDone(payloadValue)
        if (!done) {
          notice('invalid_done')
          return
        }
        terminal = true
        closed = true
        handlers.onDone?.(done)
        return
      }
      case 'confirm_request':
        // M1 永不发送；收到即丢弃，不渲染、不执行（§5.3 / §5.9）。
        notice('confirm_request_dropped')
        return
      default:
        notice('unknown_event')
    }
  }

  try {
    while (!closed) {
      const { done, value } = await reader.read()
      if (done) break
      if (!firstByte) {
        firstByte = true
        window.clearTimeout(firstTimer)
      }
      touch()
      buffer += decoder.decode(value, { stream: true })
      const blocks = buffer.split(/\r?\n\r?\n/)
      buffer = blocks.pop() ?? ''
      for (const block of blocks) {
        dispatch(block)
        if (closed) break
      }
    }
    if (!closed && buffer.trim()) {
      dispatch(buffer)
      buffer = ''
    }
  } catch {
    window.clearTimeout(firstTimer)
    window.clearTimeout(gapTimer)
    window.clearTimeout(totalTimer)
    await reader.cancel().catch(() => undefined)
    if (timeoutReason === 'first') throw new ApiError({ code: -1, message: ASSISTANT_ERROR_TEXT.START_FAILED })
    if (timeoutReason === 'total') throw new ApiError({ code: -1, message: ASSISTANT_ERROR_TEXT.TIMEOUT })
    if (timeoutReason === 'gap' || timeoutReason === 'parse' || timeoutReason === 'protocol') {
      throw new ApiError({ code: -1, message: ASSISTANT_ERROR_TEXT.INTERRUPTED })
    }
    if (controller.signal.aborted) throw new ApiError({ code: -1, message: ASSISTANT_ERROR_TEXT.STOPPED })
    // 已收到 meta 但连接被对端关闭/读失败：断流，保留已收正文并允许重试（§5.7）。
    throw new ApiError({
      code: -1,
      message: metaSeen ? ASSISTANT_ERROR_TEXT.DISCONNECTED : ASSISTANT_ERROR_TEXT.START_FAILED,
    })
  }

  window.clearTimeout(firstTimer)
  window.clearTimeout(gapTimer)
  window.clearTimeout(totalTimer)
  // 终态后必须 cancel，不再处理后续字节（§4.2）。
  await reader.cancel().catch(() => undefined)

  if (!terminal) {
    if (timeoutReason === 'first') throw new ApiError({ code: -1, message: ASSISTANT_ERROR_TEXT.START_FAILED })
    if (timeoutReason === 'total') throw new ApiError({ code: -1, message: ASSISTANT_ERROR_TEXT.TIMEOUT })
    if (timeoutReason !== null) throw new ApiError({ code: -1, message: ASSISTANT_ERROR_TEXT.INTERRUPTED })
    if (controller.signal.aborted) throw new ApiError({ code: -1, message: ASSISTANT_ERROR_TEXT.STOPPED })
    // 无 done/error 直接 EOF：断流（不是超时，也不是用户停止）。
    throw new ApiError({
      code: -1,
      message: metaSeen ? ASSISTANT_ERROR_TEXT.DISCONNECTED : ASSISTANT_ERROR_TEXT.START_FAILED,
    })
  }
}

export function streamAssistant(
  payload: AssistantStreamPayload,
  handlers: AssistantStreamHandlers,
): AssistantStreamHandle {
  const controller = new AbortController()
  return {
    promise: runStream(payload, handlers, controller),
    abort: () => controller.abort(),
  }
}

export const assistantApi = {
  quota(): Promise<AssistantQuota> {
    return api.get<AssistantQuota>('/ai/assistant/quota', { skipGlobalError: true })
  },
}
