import { readonly, ref, shallowRef } from 'vue'
import { clearSession, handleBusinessCode, TOKEN_KEY } from '@/api/client'

/**
 * 助手 SSE 客户端（PRD-M1 §5.7 / §5.11）。
 * 只做解析与状态机，不发请求体：请求体由 api/assistant.ts 按角色构造。
 */

export interface AssistantMeta {
  request_id: string
  conversation_id: string
  model: string
  engine?: string
  policy_version?: string
  degraded?: boolean
}

export interface AssistantThinking {
  step: number
  text: string
}

export interface AssistantToolCall {
  call_id: string
  tool_name: string
  arguments_summary?: Record<string, string | number | boolean>
  layer?: 'public' | 'personal' | 'management'
}

export interface AssistantToolResult {
  call_id: string
  status: 'ok' | 'denied' | 'error'
  summary?: string
  elapsed_ms?: number
}

export interface AssistantDone {
  finish_reason: 'stop' | 'length'
  elapsed_ms?: number
  degraded?: boolean
  usage?: { prompt_tokens?: number; completion_tokens?: number; total_tokens?: number }
}

export interface AssistantError {
  code: number
  message: string
  retryable: boolean
}

export type AssistantEvent =
  | { type: 'meta'; data: AssistantMeta }
  | { type: 'thinking'; data: AssistantThinking }
  | { type: 'tool_call'; data: AssistantToolCall }
  | { type: 'tool_result'; data: AssistantToolResult }
  | { type: 'delta'; data: { content: string } }
  | { type: 'error'; data: AssistantError }
  | { type: 'done'; data: AssistantDone }

export interface ToolRecord {
  call: AssistantToolCall
  result: AssistantToolResult | null
}

export type SseStatus = 'idle' | 'connecting' | 'streaming' | 'done' | 'error' | 'aborted'

export interface SseFailure {
  message: string
  code?: number
  retryable?: boolean
  kind: 'http' | 'network' | 'timeout' | 'protocol' | 'server'
}

export interface UseSseOptions {
  url?: string
  body?: Record<string, unknown>
  headers?: Record<string, string>
  token?: string | null
  connectTimeoutMs?: number
  firstEventTimeoutMs?: number
  idleTimeoutMs?: number
  totalTimeoutMs?: number
  onEvent?: (event: AssistantEvent) => void
  onMeta?: (meta: AssistantMeta) => void
  onDone?: (done: AssistantDone) => void
  onError?: (error: SseFailure) => void
}

const TOOL_NAMES = new Set([
  'study_overview',
  'wrong_questions',
  'papers',
  'scores',
  'knowledge_search',
  'class_overview',
  'student_trend',
  'class_weak_points',
  'platform_guide',
])
const TOOL_CALL_ID = /^tc_[0-9a-f]{8}$/

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function isText(value: unknown, min = 1, max = Infinity): value is string {
  return typeof value === 'string' && value.length >= min && value.length <= max
}

function isInt(value: unknown, min = 0, max = Number.MAX_SAFE_INTEGER): value is number {
  return typeof value === 'number' && Number.isInteger(value) && value >= min && value <= max
}

/** 字段校验失败返回 null；调用方丢弃该事件并计数，不中断整流。 */
export function parseAssistantEvent(name: string, raw: unknown): AssistantEvent | null {
  if (!isRecord(raw)) return null

  switch (name) {
    case 'meta': {
      if (!isText(raw.request_id, 8, 64)) return null
      if (!isText(raw.conversation_id, 36, 36)) return null
      if (!isText(raw.model, 1, 64)) return null
      if (raw.engine !== undefined && !isText(raw.engine, 1, 32)) return null
      if (raw.policy_version !== undefined && !isText(raw.policy_version, 1, 16)) return null
      if (raw.degraded !== undefined && typeof raw.degraded !== 'boolean') return null
      return {
        type: 'meta',
        data: {
          request_id: raw.request_id,
          conversation_id: raw.conversation_id,
          model: raw.model,
          engine: raw.engine as string | undefined,
          policy_version: raw.policy_version as string | undefined,
          degraded: raw.degraded as boolean | undefined,
        },
      }
    }
    case 'thinking': {
      if (!isInt(raw.step, 1, 3) || !isText(raw.text, 1, 2000)) return null
      return { type: 'thinking', data: { step: raw.step, text: raw.text } }
    }
    case 'tool_call': {
      if (!isText(raw.call_id) || !TOOL_CALL_ID.test(raw.call_id)) return null
      if (!isText(raw.tool_name) || !TOOL_NAMES.has(raw.tool_name)) return null
      if (raw.layer !== undefined && !['public', 'personal', 'management'].includes(String(raw.layer))) {
        return null
      }
      if (raw.arguments_summary !== undefined) {
        if (!isRecord(raw.arguments_summary) || Object.keys(raw.arguments_summary).length > 8) return null
        for (const [key, value] of Object.entries(raw.arguments_summary)) {
          if (key.length > 20) return null
          if (typeof value !== 'string' && typeof value !== 'number' && typeof value !== 'boolean') {
            return null
          }
        }
      }
      return {
        type: 'tool_call',
        data: {
          call_id: raw.call_id,
          tool_name: raw.tool_name,
          arguments_summary: raw.arguments_summary as AssistantToolCall['arguments_summary'],
          layer: raw.layer as AssistantToolCall['layer'],
        },
      }
    }
    case 'tool_result': {
      if (!isText(raw.call_id) || !TOOL_CALL_ID.test(raw.call_id)) return null
      if (!['ok', 'denied', 'error'].includes(String(raw.status))) return null
      if (raw.summary !== undefined && !isText(raw.summary, 0, 1000)) return null
      if (raw.elapsed_ms !== undefined && !isInt(raw.elapsed_ms, 0, 8000)) return null
      return {
        type: 'tool_result',
        data: {
          call_id: raw.call_id,
          status: raw.status as AssistantToolResult['status'],
          summary: raw.summary as string | undefined,
          elapsed_ms: raw.elapsed_ms as number | undefined,
        },
      }
    }
    case 'delta': {
      if (!isText(raw.content, 1, 4000)) return null
      return { type: 'delta', data: { content: raw.content } }
    }
    case 'error': {
      if (!isInt(raw.code, 40000, 59999)) return null
      if (!isText(raw.message, 1, 200) || typeof raw.retryable !== 'boolean') return null
      return {
        type: 'error',
        data: { code: raw.code, message: raw.message, retryable: raw.retryable },
      }
    }
    case 'done': {
      if (raw.finish_reason !== 'stop' && raw.finish_reason !== 'length') return null
      if (raw.elapsed_ms !== undefined && !isInt(raw.elapsed_ms, 0, 90000)) return null
      if (raw.degraded !== undefined && typeof raw.degraded !== 'boolean') return null
      if (raw.usage !== undefined) {
        if (!isRecord(raw.usage)) return null
        for (const value of Object.values(raw.usage)) {
          if (!isInt(value, 0)) return null
        }
      }
      return {
        type: 'done',
        data: {
          finish_reason: raw.finish_reason,
          elapsed_ms: raw.elapsed_ms as number | undefined,
          degraded: raw.degraded as boolean | undefined,
          usage: raw.usage as AssistantDone['usage'],
        },
      }
    }
    // M1 永不发送；收到按非法事件丢弃。
    case 'confirm_request':
    default:
      return null
  }
}

export function useSse(options: UseSseOptions = {}) {
  const status = ref<SseStatus>('idle')
  const meta = ref<AssistantMeta | null>(null)
  const thinking = shallowRef<AssistantThinking[]>([])
  const tools = shallowRef<ToolRecord[]>([])
  const text = ref('')
  const done = ref<AssistantDone | null>(null)
  const failure = ref<SseFailure | null>(null)
  const invalidCount = ref(0)

  let controller: AbortController | null = null
  let userAborted = false
  let timeoutMessage = ''
  let connectTimer: ReturnType<typeof setTimeout> | null = null
  let firstTimer: ReturnType<typeof setTimeout> | null = null
  let idleTimer: ReturnType<typeof setTimeout> | null = null
  let totalTimer: ReturnType<typeof setTimeout> | null = null

  function clearTimers(): void {
    for (const timer of [connectTimer, firstTimer, idleTimer, totalTimer]) {
      if (timer) clearTimeout(timer)
    }
    connectTimer = firstTimer = idleTimer = totalTimer = null
  }

  function fail(error: SseFailure): void {
    failure.value = error
    status.value = 'error'
    options.onError?.(error)
  }

  function abortWith(message: string): void {
    timeoutMessage = message
    controller?.abort()
  }

  function armIdle(): void {
    if (idleTimer) clearTimeout(idleTimer)
    idleTimer = setTimeout(() => abortWith('回答中断'), options.idleTimeoutMs ?? 45000)
  }

  function close(): void {
    userAborted = true
    controller?.abort()
  }

  function reset(): void {
    clearTimers()
    controller = null
    userAborted = false
    timeoutMessage = ''
    status.value = 'idle'
    meta.value = null
    thinking.value = []
    tools.value = []
    text.value = ''
    done.value = null
    failure.value = null
    invalidCount.value = 0
  }

  async function start(payload?: Record<string, unknown>): Promise<void> {
    if (controller) return
    reset()
    status.value = 'connecting'

    const body = payload ?? options.body
    if (!body) {
      fail({ message: '缺少请求体', kind: 'protocol' })
      return
    }

    controller = new AbortController()
    const local = controller
    const token = options.token ?? localStorage.getItem(TOKEN_KEY)

    totalTimer = setTimeout(() => abortWith('回答超时'), options.totalTimeoutMs ?? 90000)
    connectTimer = setTimeout(() => abortWith('连接超时，请重试'), options.connectTimeoutMs ?? 10000)

    let response: Response
    try {
      response = await fetch(options.url ?? '/api/v1/ai/assistant/stream', {
        method: 'POST',
        headers: {
          Accept: 'text/event-stream',
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
          ...options.headers,
        },
        body: JSON.stringify(body),
        signal: local.signal,
      })
    } catch {
      clearTimers()
      controller = null
      if (userAborted) status.value = 'aborted'
      else fail({ message: timeoutMessage || '连接失败，请检查网络', kind: 'network', retryable: true })
      return
    }

    if (connectTimer) {
      clearTimeout(connectTimer)
      connectTimer = null
    }

    if (!response.ok) {
      clearTimers()
      controller = null
      let code: number | undefined
      let message = `请求失败（HTTP ${response.status}）`
      try {
        const body = (await response.json()) as { code?: number; message?: string }
        if (typeof body.code === 'number') code = body.code
        if (body.message) message = body.message
      } catch {
        // 非 JSON 错误体，保留 HTTP 文案。
      }
      if (code !== undefined) handleBusinessCode(code)
      if (code === 40101 || code === 40102) clearSession()
      fail({ message, code, kind: 'http', retryable: code === 50301 })
      return
    }

    const contentType = response.headers.get('content-type') ?? ''
    if (!contentType.includes('text/event-stream') || !response.body) {
      clearTimers()
      controller = null
      fail({ message: '助手响应格式异常', kind: 'protocol' })
      return
    }

    status.value = 'streaming'
    firstTimer = setTimeout(() => abortWith('助手启动超时'), options.firstEventTimeoutMs ?? 5000)
    armIdle()

    const reader = response.body.getReader()
    const decoder = new TextDecoder('utf-8')
    let buffer = ''
    let metaSeen = false
    let terminal = false
    let parseFailures = 0

    function firstEventReached(): void {
      if (firstTimer) {
        clearTimeout(firstTimer)
        firstTimer = null
      }
    }

    function dispatch(event: AssistantEvent): void {
      firstEventReached()
      if (event.type === 'meta') {
        if (metaSeen) {
          invalidCount.value += 1
          return
        }
        metaSeen = true
        meta.value = event.data
        options.onMeta?.(event.data)
      } else if (!metaSeen) {
        // meta 必须是第一个事件；违反按协议错误终止。
        invalidCount.value += 1
        fail({ message: '助手响应异常', kind: 'protocol' })
        terminal = true
        return
      }

      if (event.type === 'thinking') {
        if (text.value) {
          invalidCount.value += 1
          return
        }
        thinking.value = [...thinking.value, event.data]
      } else if (event.type === 'tool_call') {
        tools.value = [...tools.value, { call: event.data, result: null }]
      } else if (event.type === 'tool_result') {
        const index = tools.value.findIndex((row) => row.call.call_id === event.data.call_id)
        if (index < 0) {
          invalidCount.value += 1
          return
        }
        const next = [...tools.value]
        next[index] = { ...next[index], result: event.data }
        tools.value = next
      } else if (event.type === 'delta') {
        text.value += event.data.content
      } else if (event.type === 'done') {
        done.value = event.data
        status.value = 'done'
        options.onDone?.(event.data)
        terminal = true
      } else if (event.type === 'error') {
        fail({
          message: event.data.message,
          code: event.data.code,
          retryable: event.data.retryable,
          kind: 'server',
        })
        terminal = true
      }

      if (!terminal) armIdle()
      options.onEvent?.(event)
    }

    function consumeBlock(block: string): void {
      if (terminal) return
      const lines = block.split('\n')
      let eventName = 'message'
      const dataLines: string[] = []
      for (const line of lines) {
        if (!line || line.startsWith(':')) continue
        const colon = line.indexOf(':')
        const field = colon < 0 ? line : line.slice(0, colon)
        let value = colon < 0 ? '' : line.slice(colon + 1)
        if (value.startsWith(' ')) value = value.slice(1)
        if (field === 'event') eventName = value.trim()
        else if (field === 'data') dataLines.push(value)
      }
      if (!dataLines.length) return

      let raw: unknown
      try {
        raw = JSON.parse(dataLines.join('\n'))
        parseFailures = 0
      } catch {
        parseFailures += 1
        invalidCount.value += 1
        if (parseFailures >= 3) {
          fail({ message: '回答中断', kind: 'protocol' })
          terminal = true
        }
        return
      }

      const parsed = parseAssistantEvent(eventName, raw)
      if (!parsed) {
        invalidCount.value += 1
        return
      }
      dispatch(parsed)
    }

    try {
      while (!terminal) {
        const { done: streamDone, value } = await reader.read()
        if (streamDone) break
        buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n')
        let boundary = buffer.indexOf('\n\n')
        while (boundary >= 0 && !terminal) {
          const block = buffer.slice(0, boundary)
          buffer = buffer.slice(boundary + 2)
          consumeBlock(block)
          boundary = buffer.indexOf('\n\n')
        }
      }

      if (!terminal && buffer.trim()) consumeBlock(buffer)
      if (!terminal) {
        fail({ message: '回答中断', kind: 'network', retryable: true })
      } else {
        await reader.cancel().catch(() => undefined)
      }
    } catch {
      if (userAborted) status.value = 'aborted'
      else if (timeoutMessage) fail({ message: timeoutMessage, kind: 'timeout', retryable: true })
      else fail({ message: '回答中断', kind: 'network', retryable: true })
    } finally {
      clearTimers()
      reader.releaseLock()
      controller = null
    }
  }

  return {
    status: readonly(status),
    meta: readonly(meta),
    thinking: readonly(thinking),
    tools: readonly(tools),
    text: readonly(text),
    done: readonly(done),
    failure: readonly(failure),
    invalidCount: readonly(invalidCount),
    start,
    stop: close,
    reset,
  }
}
