<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import Icon from './Icon.vue'
import { assistantApi, buildAssistantStreamBody } from '@/api'
import type { AssistantHistoryItem, AssistantQuota, Role } from '@/api/types'
import type { ToolRecord } from '@/composables/useSse'
import { useSse } from '@/composables/useSse'
import { session } from '@/lib/session'
import { renderMarkdown } from '@/lib/markdown'
import { toast } from '@/composables/useToast'

interface Message {
  role: 'assistant' | 'user'
  text: string
  time: string
  local?: boolean
  pending?: boolean
  error?: boolean
  interrupted?: boolean
  tools?: ToolRecord[]
}

const props = withDefaults(
  defineProps<{
    prefill?: string
    context?: string
    task?: string
    /** 自定义开场白；不给则按角色与 task 生成默认文案。 */
    opening?: string
    classId?: number | null
    /** 学生不带 class_id（后端 43006）；教师必须带 class_id（后端 40001）。 */
    role?: Role
  }>(),
  { prefill: '', context: '今日任务', task: '', opening: '', classId: null, role: 'student' },
)

const emit = defineEmits<{ close: [] }>()

/**
 * 角色契约写死在这里：
 * - 教师请求必须带 class_id；
 * - 学生请求禁止携带 class_id。
 * 任何一侧接错都在发请求前直接失败，不把错误参数发给后端。
 */
function assertRoleContext(role: Role, classId: number | null | undefined): void {
  if (role === 'teacher' && (!classId || classId < 1)) {
    throw new Error('教师助手必须提供 class_id')
  }
  if (role === 'student' && classId !== null && classId !== undefined) {
    throw new Error('学生助手禁止携带 class_id（后端会返回 43006）')
  }
}

assertRoleContext(props.role, props.classId)

const isTeacher = computed(() => props.role === 'teacher')
const agentRoleLabel = computed(() => (isTeacher.value ? '教学助手' : 'AI 学习助手'))

function nowTime(): string {
  const date = new Date()
  return `${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
}

function greeting(): string {
  const hour = new Date().getHours()
  if (hour < 6) return '夜深了'
  if (hour < 11) return '上午好'
  if (hour < 14) return '中午好'
  if (hour < 18) return '下午好'
  return '晚上好'
}

const taskName = computed(() => props.task.trim())

function openingFor(task: string): string {
  if (props.role === 'teacher') {
    return `${greeting()}。我可以帮你汇总这个班的学情、薄弱点、作业提交与成绩分布。\n\n想先看哪一块？`
  }
  if (props.opening.trim()) return props.opening.trim()
  const target = task ? `今天还有一份《${task}》没完成。` : '系统作业已经清完，正好适合复盘。'
  return `${greeting()}。${target}\n\n要我帮你把今天的复习顺序排一下，还是先讲一个最容易丢分的知识点？`
}

function uuidV4(): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) return crypto.randomUUID()
  // 非安全上下文（例如内网 http）没有 randomUUID，用随机字节生成合法 UUID v4。
  const bytes = new Uint8Array(16)
  for (let index = 0; index < bytes.length; index += 1) {
    bytes[index] = Math.floor(Math.random() * 256)
  }
  bytes[6] = (bytes[6] & 0x0f) | 0x40
  bytes[8] = (bytes[8] & 0x3f) | 0x80
  const hex = [...bytes].map((byte) => byte.toString(16).padStart(2, '0')).join('')
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`
}

const conversationId = uuidV4()
const messages = ref<Message[]>([
  { role: 'assistant', text: openingFor(taskName.value), time: nowTime(), local: true },
])
const draft = ref('')
const body = ref<HTMLElement | null>(null)
const input = ref<HTMLInputElement | null>(null)
const quota = ref<AssistantQuota | null>(null)
const quotaError = ref('')
const cooldown = ref(0)
const lastPrompt = ref('')
let activeMessage: Message | null = null
let clock: ReturnType<typeof setInterval> | null = null

const sse = useSse({ url: assistantApi.streamPath })

const prompts = computed(() => {
  if (isTeacher.value) {
    return ['这个班最近作业交得怎么样', '这个班网络部分薄弱吗', '看看本周班级学情']
  }
  const base = ['帮我排一下今天的顺序', '看看我的薄弱点']
  if (taskName.value) return [`《${taskName.value}》怎么复习`, ...base]
  return ['看看我的薄弱点', '帮我排一下今天的顺序', '这周怎么复盘']
})

const contextLabel = computed(() =>
  isTeacher.value ? props.context || '班级学情' : props.context,
)
const composerPlaceholder = computed(() =>
  isTeacher.value ? '问小芽这个班的学情…' : '问小芽任何学习上的事…',
)
const footNote = computed(() =>
  isTeacher.value
    ? 'AI 生成内容可能不准确，请对照班级真实数据与教学判断。'
    : 'AI 生成内容可能有误，请对照教材与老师讲评。',
)

const busy = computed(
  () => sse.status.value === 'connecting' || sse.status.value === 'streaming',
)
const cooldownActive = computed(() => cooldown.value > 0)
const quotaLeft = computed(() => quota.value?.remaining ?? null)
const canSend = computed(
  () =>
    !busy.value &&
    !cooldownActive.value &&
    (quotaLeft.value === null || quotaLeft.value > 0),
)
const thinkingText = computed(() => {
  const steps = sse.thinking.value
  return steps.length ? steps[steps.length - 1]?.text ?? '' : ''
})
const quotaLabel = computed(() => {
  if (cooldownActive.value) return `冷却 ${cooldown.value}s`
  if (quota.value) return `今日剩 ${quota.value.remaining}/${quota.value.daily_limit}`
  if (quotaError.value) return '配额未知'
  return '配额查询中'
})

function render(text: string): string {
  // 统一走 lib/markdown：此前此处只处理 **加粗** 和换行，
  // 导致 ```json 代码块被当成普通段落并压掉缩进（JSON 挤成一坨）。
  return renderMarkdown(text)
}

function scrollToEnd(): void {
  void nextTick(() => {
    if (body.value) body.value.scrollTop = body.value.scrollHeight
  })
}

const TOOL_LABELS: Record<string, string> = {
  study_overview: '学情概览',
  wrong_questions: '错题分析',
  papers: '作业与试卷',
  scores: '成绩查询',
  knowledge_search: '知识库检索',
  class_overview: '班级概览',
  student_trend: '学生趋势',
  class_weak_points: '班级薄弱点',
  platform_guide: '平台使用文档',
}

function toolLabel(name: string): string {
  return TOOL_LABELS[name] ?? name
}

function toolState(row: ToolRecord): string {
  if (!row.result) return '执行中'
  if (row.result.status === 'ok') return '已返回'
  if (row.result.status === 'denied') return '已拒绝'
  return '失败'
}

function toolArgs(row: ToolRecord): string {
  const entries = Object.entries(row.call.arguments_summary ?? {})
  if (!entries.length) return ''
  return entries.map(([key, value]) => `${key}: ${String(value)}`).join(' · ')
}

/** history 最多 20 条、总字符 12000；超限时从最旧的消息开始丢弃。 */
function buildHistory(): AssistantHistoryItem[] {
  const rows = messages.value
    .filter((message) => !message.local && !message.error && message.text.trim())
    .slice(-20)
    .map((message) => ({ role: message.role, content: message.text.trim() }))
  let chars = rows.reduce((sum, row) => sum + row.content.length, 0)
  while (rows.length && chars > 12000) {
    const dropped = rows.shift()
    chars -= dropped?.content.length ?? 0
  }
  return rows
}

async function loadQuota(): Promise<void> {
  try {
    const result = await assistantApi.quota()
    quota.value = result
    quotaError.value = ''
    if (result.cooldown_remaining > 0) cooldown.value = result.cooldown_remaining
  } catch (cause) {
    quotaError.value = cause instanceof Error ? cause.message : '配额查询失败'
  }
}

function finish(message: Message): void {
  message.pending = false
  const status = sse.status.value
  const text = sse.text.value

  if (status === 'done') {
    message.text = text
    if (!text.trim()) {
      message.error = true
      message.text = '助手没有返回内容，请稍后再试。'
    }
  } else if (status === 'aborted') {
    message.interrupted = true
    if (!text.trim()) message.text = '回答已停止。'
  } else {
    const reason = sse.failure.value?.message ?? '连接中断'
    if (text.trim()) {
      message.text = text
      message.interrupted = true
      message.error = true
      message.text += `\n\n（${reason}，以上是已经收到的内容）`
    } else {
      message.text = reason
      message.error = true
    }
  }

  if (status === 'done' || status === 'aborted') {
    cooldown.value = 10
    void loadQuota()
  }
}

async function send(text?: string): Promise<void> {
  const content = (text ?? draft.value).trim()
  if (!content) return
  if (busy.value) return
  if (cooldownActive.value) {
    toast.info(`再等 ${cooldown.value} 秒就能继续问`)
    return
  }
  if (quota.value && quota.value.remaining <= 0) {
    toast.warning('今天的 AI 次数已用完，明天再来')
    return
  }

  const role = props.role
  if (session.role.value && session.role.value !== role) {
    toast.error('登录角色与助手角色不一致，请重新登录')
    return
  }
  try {
    assertRoleContext(role, props.classId)
  } catch (cause) {
    toast.error(cause instanceof Error ? cause.message : '助手上下文不合法')
    return
  }

  const history = buildHistory()
  lastPrompt.value = content
  messages.value.push({ role: 'user', text: content, time: nowTime() })
  const assistant: Message = {
    role: 'assistant',
    text: '',
    time: nowTime(),
    pending: true,
  }
  messages.value.push(assistant)
  activeMessage = messages.value[messages.value.length - 1]
  draft.value = ''
  scrollToEnd()

  let payload
  try {
    payload = buildAssistantStreamBody(role, {
      conversationId,
      message: content,
      history,
      ...(role === 'teacher' ? { classId: props.classId ?? undefined } : {}),
    })
  } catch (cause) {
    assistant.pending = false
    assistant.error = true
    assistant.text = cause instanceof Error ? cause.message : '请求参数不合法'
    return
  }

  sse.reset()
  await sse.start(payload as unknown as Record<string, unknown>)
  finish(assistant)
  scrollToEnd()
}

function stop(): void {
  if (!busy.value) return
  sse.stop()
}

function retry(): void {
  if (!lastPrompt.value || busy.value) return
  void send(lastPrompt.value)
}

function usePrompt(prompt: string): void {
  void send(prompt)
}

watch(
  () => sse.text.value,
  (value) => {
    if (!activeMessage) return
    activeMessage.text = value
    scrollToEnd()
  },
)

watch(
  () => sse.tools.value,
  (rows) => {
    if (!activeMessage) return
    activeMessage.tools = rows.map((row) => ({ call: row.call, result: row.result }))
    scrollToEnd()
  },
)

watch(
  () => props.prefill,
  (value) => {
    if (!value) return
    draft.value = value
    void nextTick(() => input.value?.focus())
  },
)

watch(
  () => props.task,
  (task) => {
    const first = messages.value[0]
    if (first && first.local && messages.value.length === 1) first.text = openingFor(task.trim())
  },
)

onMounted(() => {
  if (body.value) body.value.scrollTop = 0
  if (props.prefill) {
    draft.value = props.prefill
    input.value?.focus()
  }
  void loadQuota()
  clock = setInterval(() => {
    if (cooldown.value > 0) cooldown.value -= 1
  }, 1000)
})

onBeforeUnmount(() => {
  if (clock) clearInterval(clock)
  sse.stop()
})
</script>

<template>
  <section class="dock" aria-label="小芽 AI 助手">
    <header class="dock__head">
      <div class="dock__identity">
        <span class="dock__avatar"><Icon name="leaf" :size="17" :stroke="1.9" /></span>
        <div>
          <p class="dock__name">小芽</p>
          <p class="dock__status">
            <span class="dock__live" :class="{ 'is-busy': busy }" />
            {{ busy ? '正在回答' : `${agentRoleLabel} · 在线` }}
          </p>
        </div>
      </div>
      <div class="dock__head-right">
        <span class="dock__quota mono" :class="{ 'is-low': quotaLeft !== null && quotaLeft <= 2 }">
          {{ quotaLabel }}
        </span>
        <button v-if="busy" class="dock__stop" type="button" @click="stop">停止</button>
        <button class="dock__close" type="button" aria-label="关闭助手" @click="emit('close')">
          <Icon name="close" :size="17" />
        </button>
      </div>
    </header>

    <div ref="body" class="dock__body">
      <article
        v-for="(message, index) in messages"
        :key="index"
        class="msg"
        :class="message.role === 'user' ? 'msg--user' : 'msg--assistant'"
      >
        <template v-if="message.role === 'assistant'">
          <p class="msg__meta">小芽 · {{ message.time }}</p>
          <div v-if="message.text" class="msg__text" :class="{ 'is-error': message.error }" v-html="render(message.text)" />
          <p v-if="message.interrupted" class="msg__note">
            <Icon name="info" :size="12" />
            回答中断，已保留收到的部分内容
          </p>
          <span v-if="message.pending && !message.text" class="typing" aria-label="正在回答">
            <i /><i /><i />
          </span>
          <p v-if="message.pending && thinkingText" class="msg__thinking">
            <Icon name="sparkle" :size="12" />
            {{ thinkingText }}
          </p>
          <div v-if="message.tools?.length" class="tool-cards">
            <p class="tool-cards__label">只读工具调用</p>
            <div
              v-for="row in message.tools"
              :key="row.call.call_id"
              class="tool-card"
              :class="row.result ? `is-${row.result.status}` : 'is-pending'"
            >
              <div class="tool-card__head">
                <span class="tool-card__icon"><Icon name="layers" :size="11" /></span>
                <b>{{ toolLabel(row.call.tool_name) }}</b>
                <span class="tool-card__state">{{ toolState(row) }}</span>
              </div>
              <p v-if="toolArgs(row)" class="tool-card__args">{{ toolArgs(row) }}</p>
              <p v-if="row.result?.summary" class="tool-card__summary">{{ row.result.summary }}</p>
              <p v-else-if="!row.result" class="tool-card__summary is-pending">正在读取班级数据…</p>
            </div>
          </div>
          <button
            v-if="message.error && !message.pending"
            type="button"
            class="msg__retry"
            @click="retry"
          >
            <Icon name="refresh" :size="12" />
            重新发送
          </button>
        </template>
        <template v-else>
          <p class="msg__bubble">{{ message.text }}</p>
        </template>
      </article>

      <div class="prompts">
        <p class="prompts__label">试试这样问</p>
        <div class="prompts__row">
          <button
            v-for="prompt in prompts"
            :key="prompt"
            type="button"
            :disabled="!canSend"
            @click="usePrompt(prompt)"
          >
            {{ prompt }}
          </button>
        </div>
      </div>
    </div>

    <div class="context">
      <span class="context__icon"><Icon name="target" :size="13" /></span>
      <p class="context__text">
        <span>正在聊</span>
        <b>{{ contextLabel }}</b>
      </p>
      <Icon name="chevronRight" :size="12" class="context__chev" />
    </div>

    <form class="composer" @submit.prevent="send()">
      <input
        ref="input"
        v-model="draft"
        type="text"
        :placeholder="composerPlaceholder"
        aria-label="给小芽发消息"
        :disabled="busy"
      />
      <button
        v-if="busy"
        type="button"
        class="composer__send is-stop"
        aria-label="停止回答"
        @click="stop"
      >
        <span class="composer__stop-square" />
      </button>
      <button
        v-else
        type="submit"
        class="composer__send"
        :disabled="!draft.trim() || !canSend"
        aria-label="发送"
      >
        <Icon name="send" :size="17" />
      </button>
    </form>
    <p v-if="quotaLeft === 0" class="dock__limit">
      今天的 AI 次数已用完。自建待办与系统作业不受影响。
    </p>
    <p v-else class="dock__note">{{ footNote }}</p>
  </section>
</template>

<style scoped>
.dock {
  display: flex;
  flex-direction: column;
  height: calc(100dvh - 88px);
  min-height: 520px;
  padding: 20px 20px 16px;
  border-radius: 32px;
  background: linear-gradient(165deg, rgba(255, 255, 255, 0.76), rgba(255, 255, 255, 0.42));
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.8),
    inset 0 1px 0 rgba(255, 255, 255, 0.95),
    0 34px 70px -52px rgba(30, 50, 60, 0.45);
  backdrop-filter: blur(22px) saturate(1.12);
  -webkit-backdrop-filter: blur(22px) saturate(1.12);
}

.dock__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--color-line-soft);
}

.dock__identity {
  display: flex;
  align-items: center;
  gap: 11px;
}

.dock__avatar {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: var(--color-lime);
  color: #1a2500;
}

.dock__name {
  margin: 0;
  font-size: 14px;
  font-weight: 650;
  letter-spacing: -0.01em;
  line-height: 1.2;
}

.dock__status {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 3px 0 0;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.dock__live {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--color-lime-deep);
  animation: pulse-dot 2.4s ease-in-out infinite;
}

.dock__live.is-busy {
  background: var(--color-lime);
  animation-duration: 1s;
}

.dock__head-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.dock__quota {
  padding: 4px 8px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.045);
  font-size: 8.5px;
  font-weight: 550;
  color: var(--color-ink-3);
  white-space: nowrap;
}

.dock__quota.is-low {
  background: rgba(180, 85, 63, 0.09);
  color: #8f3f2e;
}

.dock__stop {
  height: 26px;
  padding: 0 9px;
  border: 1px solid rgba(180, 85, 63, 0.25);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.6);
  font-size: 9.5px;
  font-weight: 650;
  color: #8f3f2e;
}

.dock__close {
  display: none;
  place-items: center;
  width: 30px;
  height: 30px;
  border: 0;
  border-radius: 50%;
  background: transparent;
  color: var(--color-ink-2);
}

.dock__body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  scrollbar-gutter: stable;
  padding: 16px 0 12px;
  scrollbar-width: thin;
  scrollbar-color: #c6d2c8 transparent;
  mask-image: linear-gradient(to bottom, #000 calc(100% - 14px), transparent);
}

.msg {
  margin-bottom: 24px;
  animation: rise 480ms var(--ease-out) both;
}

.msg__meta {
  margin: 0 0 7px;
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.12em;
  color: var(--color-ink-3);
}

.msg__text {
  font-size: 13.5px;
  line-height: 1.78;
  color: #2c3530;
}

.msg__text.is-error {
  color: #8f3f2e;
}

.msg__text :deep(p) {
  margin: 0 0 10px;
}

.msg__text :deep(p:last-child) {
  margin-bottom: 0;
}

.msg__text :deep(strong) {
  font-weight: 650;
  color: var(--color-ink);
  background: linear-gradient(transparent 62%, var(--color-lime-line) 62%);
}

/* 代码块：等宽、横向滚动、保留缩进；JSON 等长行不折行，避免结构被折断 */
.msg__text :deep(pre.md-pre) {
  position: relative;
  margin: 8px 0 12px;
  padding: 10px 12px;
  border: 1px solid #e3ebe2;
  border-radius: 10px;
  background: #f5f8f4;
  overflow-x: auto;
  max-height: 320px;
  overflow-y: auto;
}

.msg__text :deep(pre.md-pre code) {
  display: block;
  font-family: 'JetBrains Mono', 'Cascadia Code', Consolas, 'Courier New', monospace;
  font-size: 12px;
  line-height: 1.62;
  color: #2b3a31;
  white-space: pre;
  word-break: normal;
  tab-size: 2;
}

.msg__text :deep(pre.md-pre[data-lang])::before {
  content: attr(data-lang);
  position: sticky;
  left: 0;
  display: block;
  margin-bottom: 6px;
  font-size: 10.5px;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: #8a9a90;
}

.msg__text :deep(code) {
  padding: 1px 5px;
  border-radius: 5px;
  background: #eef4ec;
  font-family: 'JetBrains Mono', 'Cascadia Code', Consolas, 'Courier New', monospace;
  font-size: 12.5px;
}

.msg__text :deep(pre.md-pre code) {
  padding: 0;
  background: transparent;
}

.msg__text :deep(ul),
.msg__text :deep(ol) {
  margin: 6px 0 10px;
  padding-left: 20px;
}

.msg__text :deep(li) {
  margin: 3px 0;
}

.msg__text :deep(blockquote) {
  margin: 8px 0;
  padding: 6px 10px;
  border-left: 3px solid var(--color-lime-line);
  background: #f7faf5;
  color: #4a5a51;
}

.msg__text :deep(.md-table) {
  overflow-x: auto;
  margin: 8px 0 12px;
}

.msg__text :deep(table) {
  border-collapse: collapse;
  font-size: 12.5px;
}

.msg__text :deep(th),
.msg__text :deep(td) {
  border: 1px solid #e3ebe2;
  padding: 5px 8px;
  text-align: left;
}

.msg__text :deep(th) {
  background: #f1f6ef;
}

.msg__note {
  display: flex;
  align-items: center;
  gap: 5px;
  margin: 8px 0 0;
  font-size: 9.5px;
  color: var(--color-ink-3);
}

.msg__thinking {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  margin: 8px 0 0;
  font-size: 10px;
  line-height: 1.5;
  color: var(--color-ink-3);
}

.msg__thinking svg {
  flex: none;
  margin-top: 1px;
  color: var(--color-lime-deep);
}

.tool-cards {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 9px;
}

.tool-cards__label {
  margin: 0 0 1px;
  font-size: 9px;
  font-weight: 600;
  letter-spacing: 0.12em;
  color: var(--color-ink-3);
}

.tool-card {
  border-radius: 12px;
  padding: 8px 10px;
  background: rgba(19, 26, 21, 0.04);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.tool-card.is-ok {
  background: var(--color-lime-wash);
}

.tool-card.is-error,
.tool-card.is-denied {
  background: #fdf0ee;
}

.tool-card__head {
  display: flex;
  align-items: center;
  gap: 6px;
}

.tool-card__icon {
  display: grid;
  place-items: center;
  width: 18px;
  height: 18px;
  flex: none;
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.7);
  color: var(--color-ink-2);
}

.tool-card__head b {
  font-size: 10.5px;
  font-weight: 650;
  color: var(--color-ink);
}

.tool-card__state {
  margin-left: auto;
  font-size: 9px;
  color: var(--color-ink-3);
}

.tool-card.is-error .tool-card__state,
.tool-card.is-denied .tool-card__state {
  color: var(--color-danger);
}

.tool-card__args,
.tool-card__summary {
  margin: 5px 0 0;
  font-size: 10px;
  line-height: 1.55;
  color: var(--color-ink-3);
  word-break: break-word;
}

.tool-card__summary {
  max-height: 92px;
  overflow-y: auto;
  scrollbar-gutter: stable;
  color: var(--color-ink-2);
}

.tool-card__summary.is-pending {
  font-style: italic;
}

.msg__retry {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-top: 9px;
  padding: 6px 11px;
  border: 1px solid rgba(19, 26, 21, 0.14);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.55);
  font-size: 10px;
  font-weight: 600;
  color: var(--color-ink-2);
}

.msg--user {
  display: flex;
  justify-content: flex-end;
  margin-left: 28px;
}

.msg__bubble {
  margin: 0;
  padding: 10px 15px;
  border-radius: 16px 16px 4px 16px;
  background: var(--color-ink);
  color: #eef4ef;
  font-size: 13px;
  line-height: 1.6;
}

.prompts {
  padding: 2px 0 10px;
}

.prompts__label {
  margin: 0 0 8px;
  font-size: 9px;
  font-weight: 600;
  letter-spacing: 0.14em;
  color: var(--color-ink-3);
}

.prompts__row {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}

.prompts button {
  padding: 7px 12px;
  border: 1px solid rgba(255, 255, 255, 0.8);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.44);
  color: var(--color-ink-2);
  font-size: 11.5px;
  transition:
    border-color var(--dur),
    color var(--dur),
    background var(--dur);
}

.prompts button:hover:not(:disabled) {
  border-color: var(--color-ink);
  color: var(--color-ink);
  background: var(--color-paper-2);
}

.prompts button:disabled {
  opacity: 0.42;
}

.typing {
  display: inline-flex;
  gap: 4px;
  padding: 8px 0;
}

.typing i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--color-ink-3);
  animation: blink 1.2s ease-in-out infinite;
}

.typing i:nth-child(2) {
  animation-delay: 0.15s;
}

.typing i:nth-child(3) {
  animation-delay: 0.3s;
}

@keyframes blink {
  0%,
  80%,
  100% {
    opacity: 0.25;
    transform: translateY(0);
  }
  40% {
    opacity: 1;
    transform: translateY(-2px);
  }
}

.context {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 10px;
  border-radius: 10px;
  background: var(--color-lime-wash);
  box-shadow: inset 0 0 0 1px var(--color-lime-line);
}

.context__icon {
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  flex: none;
  border-radius: 7px;
  background: var(--color-lime);
  color: #1a2500;
}

.context__text {
  display: flex;
  align-items: baseline;
  gap: 6px;
  min-width: 0;
  margin: 0;
}

.context__text span {
  flex: none;
  font-size: 9px;
  letter-spacing: 0.1em;
  color: var(--color-lime-deep);
}

.context__text b {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 10.5px;
  font-weight: 600;
  color: #3f5147;
}

.context__chev {
  flex: none;
  margin-left: auto;
  color: #75867a;
}

.composer {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 9px;
  padding: 5px 5px 5px 16px;
  border: 1px solid rgba(255, 255, 255, 0.8);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.64);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.95);
  transition:
    border-color var(--dur),
    box-shadow var(--dur),
    background var(--dur);
}

.composer:focus-within {
  border-color: rgba(19, 26, 21, 0.28);
  background: rgba(255, 255, 255, 0.82);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.95),
    0 0 0 4px rgba(154, 230, 0, 0.14);
}

.composer input {
  flex: 1;
  min-width: 0;
  height: 36px;
  border: 0;
  background: transparent;
  font-size: 13px;
  outline: none;
}

.composer input::placeholder {
  color: var(--color-ink-3);
}

.composer__send {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border: 0;
  border-radius: 50%;
  background: var(--color-lime);
  color: #1a2500;
  transition:
    opacity var(--dur),
    transform var(--dur);
}

.composer__send:hover:not(:disabled) {
  transform: scale(1.04);
}

.composer__send:disabled {
  opacity: 0.35;
  cursor: default;
}

.composer__send.is-stop {
  background: rgba(19, 26, 21, 0.08);
}

.composer__stop-square {
  width: 9px;
  height: 9px;
  border-radius: 2px;
  background: var(--color-ink);
}

.dock__note,
.dock__limit {
  margin: 9px 0 0;
  font-size: 9.5px;
  letter-spacing: 0.02em;
  color: var(--color-ink-3);
  text-align: center;
}

.dock__limit {
  color: #8f3f2e;
}

@media (max-width: 1100px) {
  .dock {
    height: 100%;
    min-height: 0;
    padding: 0;
    border-radius: 0;
    background: transparent;
    box-shadow: none;
    backdrop-filter: none;
    -webkit-backdrop-filter: none;
  }

  .msg {
    margin-bottom: 16px;
  }

  .prompts__row {
    flex-wrap: nowrap;
    overflow-x: auto;
    padding-bottom: 2px;
    scrollbar-width: none;
  }

  .prompts__row::-webkit-scrollbar {
    display: none;
  }

  .prompts button {
    flex: none;
    padding: 6px 10px;
    font-size: 10.5px;
  }

  .msg__text {
    font-size: 13px;
    line-height: 1.72;
  }

  .dock__close {
    display: grid;
  }
}
</style>
