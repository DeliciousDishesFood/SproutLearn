// M1 悬浮助手状态：面板开关、轮次状态机、模块级单飞锁、本地会话与配额（PRD §4.2 / §4.8 / §8.5）。
import { computed, reactive, ref, watch } from 'vue'
import { defineStore } from 'pinia'
import {
  assistantApi,
  createConversationId,
  streamAssistant,
  type AssistantDonePayload,
  type AssistantErrorPayload,
  type AssistantHistoryItem,
  type AssistantQuota,
  type AssistantStreamHandle,
  type AssistantThinkingPayload,
  type AssistantToolCallPayload,
  type AssistantToolName,
  type AssistantToolResultPayload,
} from '@/api/assistant'
import { ApiError } from '@/api/client'
import { classesApi } from '@/api/classes'
import { courseNameOf } from '@/api/enrollments'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import {
  ASSISTANT_ERROR_TEXT,
  ASSISTANT_HINT_KEY,
  ASSISTANT_STORAGE_KEY,
  ERROR_CODE,
} from '@/utils/constants'

export type AssistantRoundStatus = 'idle' | 'streaming' | 'tool_running' | 'error'
export type AssistantView = 'chat' | 'history'

export interface AssistantToolState {
  toolName: AssistantToolName
  status: 'running' | 'ok' | 'denied' | 'error'
  summary?: string
  elapsedMs?: number
  args?: Record<string, string | number | boolean>
  expanded?: boolean
  /** 仅内存匹配 tool_result 用；落盘时剔除（PRD §4.8）。 */
  callId?: string
}

export interface AssistantMessageRecord {
  role: 'user' | 'assistant'
  content: string
  createdAt: string
  thinking?: AssistantThinkingPayload[]
  tool?: AssistantToolState
  stopped?: boolean
  truncated?: boolean
}

export interface AssistantSession {
  id: string
  conversationId: string
  title: string
  role: 'student' | 'teacher'
  classId: number | null
  /** 仅本地展示用课程/班级名，不参与请求体。 */
  className?: string
  createdAt: string
  updatedAt: string
  messages: AssistantMessageRecord[]
}

export interface AssistantErrorState {
  code: number
  message: string
  retryable: boolean
  kind: 'start' | 'interrupted' | 'quota' | 'server'
}

interface StoredEnvelope {
  version: number
  ownerId: number | null
  activeId: string
  sessions: AssistantSession[]
}

const MAX_SESSIONS = 20
const MAX_ROUND_MESSAGES = 20
const MAX_STORAGE_BYTES = 200 * 1024
const MAX_HISTORY_ITEMS = 20
const MAX_HISTORY_CHARS = 12000
const MAX_MESSAGE_CHARS = 2000
const RENDER_THROTTLE_MS = 50

/** 模块级单飞锁：非空直接 return，双击/Enter 连按/300ms 双击只发 1 次（§4.2）。 */
let inflight: AssistantStreamHandle | null = null
let renderTimer: number | null = null
let cooldownTimer: number | null = null
/** 用户主动停止/切会话/切课程导致的 abort，不显示错误条，也不标记“中断”。 */
let stopRequested = false

function nowIso(): string {
  return new Date().toISOString()
}

function byteLength(value: string): number {
  return new TextEncoder().encode(value).length
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function normalizeMessages(raw: unknown): AssistantMessageRecord[] {
  if (!Array.isArray(raw)) return []
  const messages: AssistantMessageRecord[] = []
  for (const item of raw) {
    if (!isRecord(item)) continue
    if (item.role !== 'user' && item.role !== 'assistant') continue
    if (typeof item.content !== 'string') continue
    const message: AssistantMessageRecord = {
      role: item.role,
      content: item.content,
      createdAt: typeof item.createdAt === 'string' ? item.createdAt : nowIso(),
    }
    if (Array.isArray(item.thinking)) {
      message.thinking = item.thinking
        .filter((step): step is AssistantThinkingPayload => isRecord(step) && typeof step.text === 'string' && typeof step.step === 'number')
        .slice(0, 3)
    }
    if (isRecord(item.tool) && typeof item.tool.toolName === 'string') {
      message.tool = {
        toolName: item.tool.toolName as AssistantToolName,
        status: (['running', 'ok', 'denied', 'error'] as const).includes(item.tool.status as AssistantToolState['status'])
          ? (item.tool.status as AssistantToolState['status'])
          : 'ok',
        summary: typeof item.tool.summary === 'string' ? item.tool.summary : undefined,
        elapsedMs: typeof item.tool.elapsedMs === 'number' ? item.tool.elapsedMs : undefined,
        args: isRecord(item.tool.args) ? (item.tool.args as AssistantToolState['args']) : undefined,
        expanded: item.tool.expanded === true,
      }
    }
    if (item.stopped === true) message.stopped = true
    if (item.truncated === true) message.truncated = true
    messages.push(message)
  }
  return messages
}

function normalizeSession(raw: unknown): AssistantSession | null {
  if (!isRecord(raw)) return null
  if (typeof raw.id !== 'string' || typeof raw.conversationId !== 'string') return null
  if (raw.role !== 'student' && raw.role !== 'teacher') return null
  return {
    id: raw.id,
    conversationId: raw.conversationId,
    title: typeof raw.title === 'string' ? raw.title : '',
    role: raw.role,
    classId: typeof raw.classId === 'number' ? raw.classId : null,
    ...(typeof raw.className === 'string' ? { className: raw.className } : {}),
    createdAt: typeof raw.createdAt === 'string' ? raw.createdAt : nowIso(),
    updatedAt: typeof raw.updatedAt === 'string' ? raw.updatedAt : nowIso(),
    messages: normalizeMessages(raw.messages),
  }
}

/** 只发 role + content；历史是双约束：≤20 条且总字符 ≤12000，从最旧丢。 */
function buildHistory(messages: AssistantMessageRecord[]): AssistantHistoryItem[] {
  const items: AssistantHistoryItem[] = []
  for (const message of messages) {
    if (message.role !== 'user' && message.role !== 'assistant') continue
    const content = message.content.slice(0, MAX_MESSAGE_CHARS)
    if (!content.trim()) continue
    items.push({ role: message.role, content })
  }
  while (items.length > MAX_HISTORY_ITEMS) items.shift()
  let total = items.reduce((sum, item) => sum + item.content.length, 0)
  while (items.length > 0 && total > MAX_HISTORY_CHARS) {
    total -= items[0].content.length
    items.shift()
  }
  return items
}

export const useAssistantStore = defineStore('assistant', () => {
  const auth = useAuthStore()
  const ui = useUiStore()

  const sessions = ref<AssistantSession[]>([])
  const activeId = ref('')
  const open = ref(false)
  const view = ref<AssistantView>('chat')
  const roundStatus = ref<AssistantRoundStatus>('idle')
  const errorBar = ref<AssistantErrorState | null>(null)
  const draft = ref('')
  const quota = ref<AssistantQuota | null>(null)
  const cooldown = ref(0)
  const storageDegraded = ref(false)
  const degradedNotice = ref(false)
  const teacherClasses = ref<Array<{ id: number; name: string }>>([])
  const teacherClassId = ref<number | null>(ui.currentClassId)
  /** 学生端只显示课程名，不暴露教学班名。 */
  const studentCourseName = ref('')
  const hintSeen = ref(localStorage.getItem(ASSISTANT_HINT_KEY) === '1')
  let cooldownRefreshPending = false

  const busy = computed(() => roundStatus.value === 'streaming' || roundStatus.value === 'tool_running')
  const isTeacher = computed(() => auth.isTeacher)
  const classId = computed<number | null>(() =>
    auth.isTeacher ? teacherClassId.value : (auth.student?.class_id ?? null),
  )
  const className = computed(() => {
    if (auth.isTeacher) {
      return teacherClasses.value.find((item) => item.id === teacherClassId.value)?.name ?? '未选择班级'
    }
    return studentCourseName.value || '当前课程'
  })
  const activeSession = computed(() => sessions.value.find((item) => item.id === activeId.value) ?? null)
  const sortedSessions = computed(() => [...sessions.value].sort((a, b) => b.updatedAt.localeCompare(a.updatedAt)))
  const sessionReadOnly = computed(() => {
    const session = activeSession.value
    if (!session) return false
    return session.classId !== classId.value || session.role !== (auth.role ?? 'student')
  })
  const quotaExhausted = computed(
    () => quota.value !== null && quota.value.remaining !== null && quota.value.remaining <= 0,
  )
  const canSend = computed(
    () => !busy.value && !sessionReadOnly.value && classId.value !== null && cooldown.value === 0 && !quotaExhausted.value,
  )
  const lockReason = computed(() => {
    if (classId.value === null) return auth.isTeacher ? '先创建/选择班级' : '先加入课程'
    if (sessionReadOnly.value) return '该会话属于另一课程，不能继续追问'
    if (quotaExhausted.value) return ASSISTANT_ERROR_TEXT.QUOTA_DAILY
    if (cooldown.value > 0) return `${cooldown.value} 秒后可再问`
    return ''
  })
  const quotaText = computed(() => {
    if (!quota.value) return ''
    if (quota.value.degraded || quota.value.remaining === null) return ASSISTANT_ERROR_TEXT.QUOTA_UNKNOWN
    if (cooldown.value > 0) return `${cooldown.value} 秒后可再问`
    if (quota.value.remaining <= 0) return ASSISTANT_ERROR_TEXT.QUOTA_DAILY
    return `今日剩余 ${quota.value.remaining} 次`
  })

  function ownerId(): number | null {
    return auth.user?.id ?? null
  }

  function stripSession(session: AssistantSession): AssistantSession {
    return {
      id: session.id,
      conversationId: session.conversationId,
      title: session.title,
      role: session.role,
      classId: session.classId,
      ...(session.className ? { className: session.className } : {}),
      createdAt: session.createdAt,
      updatedAt: session.updatedAt,
      messages: session.messages.map((message) => ({
        role: message.role,
        content: message.content,
        createdAt: message.createdAt,
        ...(message.thinking?.length ? { thinking: message.thinking.slice(0, 3) } : {}),
        ...(message.tool
          ? {
              tool: {
                toolName: message.tool.toolName,
                status: message.tool.status,
                ...(message.tool.summary ? { summary: message.tool.summary } : {}),
                ...(message.tool.elapsedMs !== undefined ? { elapsedMs: message.tool.elapsedMs } : {}),
                ...(message.tool.args ? { args: message.tool.args } : {}),
                ...(message.tool.expanded ? { expanded: true } : {}),
              },
            }
          : {}),
        ...(message.stopped ? { stopped: true } : {}),
        ...(message.truncated ? { truncated: true } : {}),
      })),
    }
  }

  function buildEnvelope(): string {
    const payload: StoredEnvelope = {
      version: 1,
      ownerId: ownerId(),
      activeId: activeId.value,
      sessions: sessions.value.map(stripSession),
    }
    return JSON.stringify(payload)
  }

  function persist(session?: AssistantSession): void {
    if (session) session.updatedAt = nowIso()
    try {
      let payload = buildEnvelope()
      // 总量超 200KB：先删最旧会话，再退化为只留最近 4 条消息。
      while (byteLength(payload) > MAX_STORAGE_BYTES && sessions.value.length > 1) {
        const oldest = [...sessions.value].sort((a, b) => a.updatedAt.localeCompare(b.updatedAt))[0]
        sessions.value = sessions.value.filter((item) => item.id !== oldest.id)
        if (activeId.value === oldest.id) activeId.value = sessions.value[0]?.id ?? ''
        payload = buildEnvelope()
      }
      if (byteLength(payload) > MAX_STORAGE_BYTES && sessions.value.length === 1) {
        const only = sessions.value[0]
        only.messages = only.messages.slice(-4)
        payload = buildEnvelope()
      }
      localStorage.setItem(ASSISTANT_STORAGE_KEY, payload)
      storageDegraded.value = false
    } catch {
      // 配额/隐私模式：降级为内存会话，提示“本次会话不会保留”。
      storageDegraded.value = true
    }
  }

  function loadSessions(): void {
    try {
      const raw = localStorage.getItem(ASSISTANT_STORAGE_KEY)
      if (!raw) return
      const parsed = JSON.parse(raw) as unknown
      if (!isRecord(parsed) || !Array.isArray(parsed.sessions)) return
      if (typeof parsed.ownerId === 'number' && ownerId() !== null && parsed.ownerId !== ownerId()) {
        localStorage.removeItem(ASSISTANT_STORAGE_KEY)
        return
      }
      const list = parsed.sessions
        .map(normalizeSession)
        .filter((item): item is AssistantSession => item !== null)
        .slice(0, MAX_SESSIONS)
      sessions.value = list
      activeId.value =
        typeof parsed.activeId === 'string' && list.some((item) => item.id === parsed.activeId)
          ? parsed.activeId
          : (list[0]?.id ?? '')
    } catch {
      localStorage.removeItem(ASSISTANT_STORAGE_KEY)
    }
  }

  function createSession(): AssistantSession {
    const timestamp = nowIso()
    const session: AssistantSession = {
      id: createConversationId(),
      conversationId: createConversationId(),
      title: '',
      role: auth.role ?? 'student',
      classId: classId.value,
      ...(classId.value !== null && className.value ? { className: className.value } : {}),
      createdAt: timestamp,
      updatedAt: timestamp,
      messages: [],
    }
    sessions.value = [session, ...sessions.value].slice(0, MAX_SESSIONS)
    activeId.value = session.id
    draft.value = ''
    errorBar.value = null
    persist()
    return session
  }

  function ensureSession(): AssistantSession {
    const session = activeSession.value
    if (session) return session
    return createSession()
  }

  function requestStop(): void {
    if (!inflight) return
    stopRequested = true
    inflight.abort()
  }

  function switchSession(id: string): void {
    if (!sessions.value.some((item) => item.id === id)) return
    if (inflight) {
      stopRequested = true
      inflight.abort()
      inflight = null
    }
    roundStatus.value = 'idle'
    errorBar.value = null
    degradedNotice.value = false
    draft.value = ''
    activeId.value = id
    view.value = 'chat'
    persist()
  }

  function deleteSession(id: string): void {
    const removingActive = activeId.value === id
    sessions.value = sessions.value.filter((item) => item.id !== id)
    if (removingActive) {
      const next = sortedSessions.value[0]
      if (next) activeId.value = next.id
      else createSession()
    }
    persist()
  }

  function clearAllSessions(): void {
    if (inflight) {
      stopRequested = true
      inflight.abort()
      inflight = null
    }
    sessions.value = []
    activeId.value = ''
    roundStatus.value = 'idle'
    errorBar.value = null
    createSession()
  }

  /** 清空当前会话：本地清空 + 新 conversation_id，不调用服务端删除（AC-05）。 */
  function clearActiveMessages(): void {
    const session = ensureSession()
    if (inflight) {
      stopRequested = true
      inflight.abort()
      inflight = null
    }
    session.messages = []
    session.conversationId = createConversationId()
    session.title = ''
    roundStatus.value = 'idle'
    errorBar.value = null
    degradedNotice.value = false
    draft.value = ''
    persist(session)
  }

  function startCooldown(seconds: number): void {
    cooldown.value = Math.max(0, Math.floor(seconds))
    if (cooldownTimer !== null) window.clearInterval(cooldownTimer)
    if (cooldown.value <= 0) {
      cooldownTimer = null
      return
    }
    cooldownTimer = window.setInterval(() => {
      cooldown.value = Math.max(0, cooldown.value - 1)
      if (cooldown.value === 0 && cooldownTimer !== null) {
        window.clearInterval(cooldownTimer)
        cooldownTimer = null
        if (!cooldownRefreshPending) {
          cooldownRefreshPending = true
          void refreshQuota().finally(() => {
            cooldownRefreshPending = false
          })
        }
      }
    }, 1000)
  }

  async function refreshQuota(): Promise<void> {
    try {
      const result = await assistantApi.quota()
      quota.value = result
      startCooldown(result.cooldown_remaining)
    } catch {
      // 配额查询失败不阻断发送；错误由主接口结果决定。
    }
  }

  async function loadTeacherClasses(): Promise<void> {
    if (!auth.isTeacher) return
    try {
      const result = await classesApi.list({ page: 1, page_size: 50 })
      teacherClasses.value = result.list
        .filter((item) => item.status === 1)
        .map((item) => ({ id: item.id, name: item.class_name }))
      if (!teacherClassId.value || !teacherClasses.value.some((item) => item.id === teacherClassId.value)) {
        teacherClassId.value = teacherClasses.value[0]?.id ?? null
      }
    } catch {
      teacherClasses.value = []
    }
  }

  function handleClassChanged(): void {
    if (inflight) {
      stopRequested = true
      inflight.abort()
      inflight = null
    }
    roundStatus.value = 'idle'
    errorBar.value = null
    degradedNotice.value = false
    draft.value = ''
    createSession()
  }

  function setTeacherClass(id: number): void {
    if (id === teacherClassId.value) return
    teacherClassId.value = id
    handleClassChanged()
  }

  function trimMessages(session: AssistantSession): void {
    while (session.messages.length > MAX_ROUND_MESSAGES) session.messages.shift()
  }

  async function runTurn(session: AssistantSession, text: string): Promise<void> {
    const assistant = reactive<AssistantMessageRecord>({
      role: 'assistant',
      content: '',
      createdAt: nowIso(),
    })
    session.messages.push(assistant)
    trimMessages(session)
    roundStatus.value = 'streaming'
    errorBar.value = null
    degradedNotice.value = false

    let pending = ''
    let metaSeen = false
    let doneReceived = false
    let errorReceived = false
    stopRequested = false

    const flush = (): void => {
      if (assistant.content !== pending) assistant.content = pending
    }
    const scheduleFlush = (): void => {
      if (renderTimer !== null) return
      renderTimer = window.setTimeout(() => {
        renderTimer = null
        flush()
      }, RENDER_THROTTLE_MS)
    }

    const payload = {
      conversation_id: session.conversationId,
      message: text.slice(0, MAX_MESSAGE_CHARS),
      history: buildHistory(session.messages.slice(0, -2)),
      ...(auth.isTeacher && classId.value !== null ? { class_id: classId.value } : {}),
    }

    const handle = streamAssistant(payload, {
      onMeta: (meta) => {
        metaSeen = true
        session.conversationId = meta.conversation_id
      },
      onThinking: (payloadValue) => {
        if (!assistant.thinking) assistant.thinking = []
        if (assistant.thinking.length >= 3) return
        if (assistant.thinking.some((step) => step.step === payloadValue.step)) return
        assistant.thinking.push({ step: payloadValue.step, text: payloadValue.text })
      },
      onToolCall: (payloadValue: AssistantToolCallPayload) => {
        assistant.tool = {
          toolName: payloadValue.tool_name,
          status: 'running',
          args: payloadValue.arguments_summary,
          callId: payloadValue.call_id,
        }
        roundStatus.value = 'tool_running'
      },
      onToolResult: (payloadValue: AssistantToolResultPayload) => {
        if (!assistant.tool || assistant.tool.callId !== payloadValue.call_id) return
        assistant.tool.status = payloadValue.status
        if (payloadValue.summary) assistant.tool.summary = payloadValue.summary
        if (payloadValue.elapsed_ms !== undefined) assistant.tool.elapsedMs = payloadValue.elapsed_ms
        roundStatus.value = 'streaming'
      },
      onDelta: (content) => {
        pending += content
        scheduleFlush()
      },
      onError: (payloadValue: AssistantErrorPayload) => {
        errorReceived = true
        flush()
        errorBar.value = {
          code: payloadValue.code,
          message: payloadValue.message,
          retryable: payloadValue.retryable,
          kind: payloadValue.code === ERROR_CODE.RATE_LIMITED ? 'quota' : 'server',
        }
        roundStatus.value = 'error'
        // 错误态保留最后一条用户消息，允许修改后重发（PRD §4.2）。
        draft.value = text
        if (payloadValue.code === ERROR_CODE.RATE_LIMITED) void refreshQuota()
      },
      onDone: (payloadValue: AssistantDonePayload) => {
        doneReceived = true
        flush()
        if (payloadValue.finish_reason === 'length') assistant.truncated = true
        degradedNotice.value = payloadValue.degraded === true
        roundStatus.value = 'idle'
        void refreshQuota()
      },
    })
    inflight = handle

    try {
      await handle.promise
      if (!doneReceived && !errorReceived) {
        throw new ApiError({
          code: -1,
          message: metaSeen ? ASSISTANT_ERROR_TEXT.DISCONNECTED : ASSISTANT_ERROR_TEXT.START_FAILED,
        })
      }
    } catch (error) {
      flush()
      if (stopRequested) {
        assistant.stopped = true
        roundStatus.value = 'idle'
      } else if (!metaSeen) {
        // 启动失败：移除占位气泡，错误条可重试（§3.6 / §5.8）。
        session.messages = session.messages.filter((item) => item !== assistant)
        errorBar.value = {
          code: error instanceof ApiError ? error.code : -1,
          message: error instanceof ApiError && error.message ? error.message : ASSISTANT_ERROR_TEXT.START_FAILED,
          retryable: true,
          kind: 'start',
        }
        roundStatus.value = 'error'
        draft.value = text
      } else {
        const message = error instanceof ApiError && error.message ? error.message : ASSISTANT_ERROR_TEXT.INTERRUPTED
        errorBar.value = {
          code: error instanceof ApiError ? error.code : -1,
          message: message === ASSISTANT_ERROR_TEXT.STOPPED ? ASSISTANT_ERROR_TEXT.INTERRUPTED : message,
          retryable: true,
          kind: 'interrupted',
        }
        roundStatus.value = 'error'
        draft.value = text
      }
    } finally {
      if (renderTimer !== null) {
        window.clearTimeout(renderTimer)
        renderTimer = null
      }
      flush()
      inflight = null
      persist(session)
    }
  }

  async function send(raw?: string): Promise<void> {
    const text = (raw ?? draft.value).trim()
    // 单飞锁：非空直接 return，不发第二个请求。
    if (!text || inflight || busy.value || !canSend.value) return
    const session = activeSession.value ?? ensureSession()
    if (!session || sessionReadOnly.value) return
    draft.value = ''
    const createdAt = nowIso()
    session.messages.push({ role: 'user', content: text.slice(0, MAX_MESSAGE_CHARS), createdAt })
    trimMessages(session)
    if (!session.title) session.title = text.slice(0, 24)
    persist(session)
    await runTurn(session, text)
  }

  async function retry(): Promise<void> {
    if (inflight || busy.value) return
    const session = activeSession.value
    if (!session) return
    if (errorBar.value && !errorBar.value.retryable) return
    const lastUser = [...session.messages].reverse().find((item) => item.role === 'user')
    if (!lastUser) return
    const last = session.messages[session.messages.length - 1]
    if (last && last.role === 'assistant') session.messages.pop()
    errorBar.value = null
    await runTurn(session, lastUser.content)
  }

  function openPanel(): void {
    open.value = true
    view.value = 'chat'
    ensureSession()
  }

  function closePanel(): void {
    open.value = false
  }

  function markHintSeen(): void {
    hintSeen.value = true
    localStorage.setItem(ASSISTANT_HINT_KEY, '1')
  }

  function toggleTool(index: number): void {
    const message = activeSession.value?.messages[index]
    if (!message?.tool) return
    message.tool.expanded = !message.tool.expanded
    persist(activeSession.value ?? undefined)
  }

  function clearLocal(): void {
    if (inflight) {
      stopRequested = true
      inflight.abort()
      inflight = null
    }
    sessions.value = []
    activeId.value = ''
    open.value = false
    roundStatus.value = 'idle'
    errorBar.value = null
    cooldown.value = 0
    quota.value = null
    draft.value = ''
    if (cooldownTimer !== null) {
      window.clearInterval(cooldownTimer)
      cooldownTimer = null
    }
    localStorage.removeItem(ASSISTANT_STORAGE_KEY)
  }

  loadSessions()

  watch(
    () => open.value,
    (value) => {
      if (value) {
        void refreshQuota()
        if (auth.isTeacher) void loadTeacherClasses()
      }
    },
  )

  watch(
    () => auth.isLoggedIn,
    (value) => {
      if (!value) clearLocal()
    },
  )

  watch(
    () => auth.user?.id,
    (next, prev) => {
      if (prev !== undefined && next !== prev) clearLocal()
    },
  )

  watch(
    () => auth.student?.class_id,
    (next, prev) => {
      if (prev !== undefined && next !== prev && !auth.isTeacher) handleClassChanged()
    },
  )

  watch(
    () => classId.value,
    async (id) => {
      if (auth.isTeacher || id === null) {
        studentCourseName.value = ''
        return
      }
      studentCourseName.value = await courseNameOf(id)
    },
    { immediate: true },
  )

  watch(
    () => ui.currentClassId,
    (next) => {
      if (!auth.isTeacher || !next) return
      if (next === teacherClassId.value) return
      teacherClassId.value = next
      handleClassChanged()
    },
  )

  return {
    sessions,
    activeId,
    open,
    view,
    roundStatus,
    errorBar,
    draft,
    quota,
    cooldown,
    storageDegraded,
    degradedNotice,
    teacherClasses,
    teacherClassId,
    hintSeen,
    busy,
    isTeacher,
    classId,
    className,
    activeSession,
    sortedSessions,
    sessionReadOnly,
    canSend,
    lockReason,
    quotaText,
    createSession,
    ensureSession,
    send,
    stop: requestStop,
    retry,
    switchSession,
    deleteSession,
    clearAllSessions,
    clearActiveMessages,
    setTeacherClass,
    refreshQuota,
    openPanel,
    closePanel,
    markHintSeen,
    toggleTool,
  }
})
