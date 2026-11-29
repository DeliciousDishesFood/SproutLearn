<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import Icon from './Icon.vue'

interface Message {
  role: 'assistant' | 'user'
  text: string
  time: string
  demo?: boolean
}

const props = withDefaults(
  defineProps<{
    prefill?: string
    context?: string
    task?: string
  }>(),
  { prefill: '', context: '今日任务', task: '' },
)

const emit = defineEmits<{ close: [] }>()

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
  const target = task ? `今天还有一份《${task}》没完成。` : '今天的作业清完了，正好适合复盘。'
  return `${greeting()}。${target}\n\n要我帮你把今天的复习顺序排一下，还是先讲一个最容易丢分的知识点？`
}

const HANDSHAKE_ANSWER =
  '用一个打电话的比喻记：\n\n1. 你：「喂，听得到吗？」（SYN）\n2. 对方：「听得到，你听得到我吗？」（SYN + ACK）\n3. 你：「听得到。」（ACK）\n\n**关键在第二步**：它同时完成了「我收到了」和「我也在」两件事，所以三次就够。\n\n要不要我出 3 道小题，当场检验一下？'

const messages = ref<Message[]>([
  {
    role: 'assistant',
    text: openingFor(taskName.value),
    time: nowTime(),
    demo: true,
  },
  {
    role: 'user',
    text: '先讲讲三次握手，我总是记混。',
    time: nowTime(),
  },
  {
    role: 'assistant',
    text: HANDSHAKE_ANSWER,
    time: nowTime(),
    demo: true,
  },
])

const draft = ref('')
const typing = ref(false)
const body = ref<HTMLElement | null>(null)
const input = ref<HTMLInputElement | null>(null)

const prompts = ['帮我排一下今天的顺序', '三次握手怎么记？', '看看我的薄弱点']

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function render(text: string): string {
  return text
    .split('\n\n')
    .map(
      (paragraph) =>
        `<p>${escapeHtml(paragraph)
          .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
          .replace(/\n/g, '<br>')}</p>`,
    )
    .join('')
}

function scrollToEnd(): void {
  void nextTick(() => {
    if (body.value) body.value.scrollTop = body.value.scrollHeight
  })
}

function replyFor(text: string): string {
  if (/三次握手|握手/.test(text)) {
    return HANDSHAKE_ANSWER
  }
  if (/薄弱|错题|不会/.test(text)) {
    return '从最近 30 天的作答看，最值得先补的是 **TCP 三次握手（42%）**，其次是 **拥塞控制（58%）**。\n\n建议顺序：先用 10 分钟看握手的状态迁移，再做 5 道判断题；拥塞控制放到明天，不要一次塞太多。\n\n我可以从随堂练习里挑 5 道相关的题给你。'
  }
  if (/排|顺序|计划|先做/.test(text)) {
    return '今天这样排更稳：\n\n**1. 先做随堂练习（30 分钟）** — 22:00 截止，先清掉有硬截止的。\n**2. 再用 10 分钟看错题** — 只回看三次握手和拥塞控制。\n**3. 第三次作业留到明天** — 明天 23:59 截止，不抢今天的注意力。\n\n开始前先关掉消息提醒，20 分钟一轮就够了。'
  }
  if (/成绩|分数|得分/.test(text)) {
    return '最近三次：网络层 **86**、概论 **78**、OSI 随堂 **64**。整体在往上走，但 OSI 那次拖了后腿。\n\n拉低分数的不是概念题，而是「分层职责」的细节判断。要不要我用一张三层对照表帮你压缩记忆？'
  }
  if (/谢谢|好的|收到/.test(text)) {
    return '不客气。做完随堂练习回来找我，我帮你看错题。'
  }
  return '我先按今天的优先级理解：**随堂练习 > 错题回看 > 第三次作业**。\n\n如果你愿意，我可以把随堂练习里最容易错的 3 个知识点先列出来，做完再对照。'
}

async function send(text?: string): Promise<void> {
  const content = (text ?? draft.value).trim()
  if (!content || typing.value) return
  messages.value.push({ role: 'user', text: content, time: nowTime() })
  draft.value = ''
  typing.value = true
  scrollToEnd()

  await new Promise((resolve) => setTimeout(resolve, 700 + Math.random() * 500))
  messages.value.push({
    role: 'assistant',
    text: replyFor(content),
    time: nowTime(),
    demo: true,
  })
  typing.value = false
  scrollToEnd()
}

function usePrompt(prompt: string): void {
  void send(prompt)
}

watch(
  () => props.prefill,
  (value) => {
    if (!value) return
    draft.value = value
    void nextTick(() => input.value?.focus())
  },
)

// 真实数据晚于组件挂载时，只更新第一条问候，不改写已有对话。
watch(
  () => props.task,
  (task) => {
    const first = messages.value[0]
    if (first && first.role === 'assistant' && first.demo) first.text = openingFor(task.trim())
  },
)

onMounted(() => {
  if (body.value) body.value.scrollTop = 0
  if (props.prefill) {
    draft.value = props.prefill
    input.value?.focus()
  }
})
</script>

<template>
  <section class="dock" aria-label="小芽 AI 助手">
    <header class="dock__head">
      <div class="dock__identity">
        <span class="dock__avatar"><Icon name="leaf" :size="17" :stroke="1.9" /></span>
        <div>
          <p class="dock__name">小芽</p>
          <p class="dock__status"><span class="dock__live" />AI 学习助手 · 在线</p>
        </div>
      </div>
      <div class="dock__head-right">
        <span class="chip chip--demo">DEMO 对话</span>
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
          <div class="msg__text" v-html="render(message.text)" />
        </template>
        <template v-else>
          <p class="msg__bubble">{{ message.text }}</p>
        </template>
      </article>

      <div v-if="typing" class="msg msg--assistant">
        <p class="msg__meta">小芽 · 正在输入</p>
        <span class="typing" aria-label="正在输入"><i /><i /><i /></span>
      </div>

      <div class="prompts">
        <p class="prompts__label">试试这样问</p>
        <div class="prompts__row">
          <button v-for="prompt in prompts" :key="prompt" type="button" @click="usePrompt(prompt)">
            {{ prompt }}
          </button>
        </div>
      </div>
    </div>

    <div class="context">
      <span class="context__icon"><Icon name="target" :size="13" /></span>
      <p class="context__text">
        <span>正在聊</span>
        <b>{{ context }}</b>
      </p>
      <Icon name="chevronRight" :size="12" class="context__chev" />
    </div>

    <form class="composer" @submit.prevent="send()">
      <input
        ref="input"
        v-model="draft"
        type="text"
        placeholder="问小芽任何学习上的事…"
        aria-label="给小芽发消息"
        :disabled="typing"
      />
      <button type="submit" class="composer__send" :disabled="!draft.trim() || typing" aria-label="发送">
        <Icon name="send" :size="17" />
      </button>
    </form>
    <p class="dock__note">AI 生成内容可能有误，请对照教材与老师讲评。</p>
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

.dock__head-right {
  display: flex;
  align-items: center;
  gap: 8px;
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

.prompts button:hover {
  border-color: var(--color-ink);
  color: var(--color-ink);
  background: var(--color-paper-2);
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

.dock__note {
  margin: 9px 0 0;
  font-size: 9.5px;
  letter-spacing: 0.02em;
  color: var(--color-ink-3);
  text-align: center;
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
