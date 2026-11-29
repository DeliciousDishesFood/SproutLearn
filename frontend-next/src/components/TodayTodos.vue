<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import Icon from './Icon.vue'
import type { PendingPaper } from '@/api/types'
import { dateKey, dueLabel, remainingLabel, startOfToday } from '@/lib/dashboard'
import { toast } from '@/composables/useToast'

/**
 * 今日待办 = 系统作业（只读，来自 /me/workbench）+ 自建待办（localStorage）。
 * 自建 key 固定为 sproutlearn.next.todos.{uid}.{YYYY-MM-DD}，跨日读新 key，旧 key 自然不再读取。
 */
const props = defineProps<{
  papers: PendingPaper[]
  classId: number | null
  uid: number | null
  loading: boolean
  error: string
}>()

const emit = defineEmits<{ ask: [question: string]; retry: [] }>()

interface LocalTodo {
  id: string
  text: string
  done: boolean
  created_at: string
}

const STORAGE_PREFIX = 'sproutlearn.next.todos'
const MAX_LOCAL = 10

const now = ref(new Date())
const localTodos = ref<LocalTodo[]>([])
const draft = ref('')
const formError = ref('')
const input = ref<HTMLInputElement | null>(null)
let clock: ReturnType<typeof setInterval> | null = null

const todayKey = computed(() => dateKey(now.value))
const storageKey = computed(() =>
  props.uid ? `${STORAGE_PREFIX}.${props.uid}.${todayKey.value}` : '',
)

const systemRows = computed(() =>
  props.papers.map((paper) => {
    const due = paper.due_at
    const diff = due ? new Date(due).getTime() - Date.now() : Number.POSITIVE_INFINITY
    return {
      id: paper.id,
      title: paper.title,
      meta: `${paper.question_count} 题 · ${dueLabel(due).replace(' 截止', '')}`,
      dueText: remainingLabel(due),
      urgent: Number.isFinite(diff) && diff > 0 && diff < 36 * 3600000,
      href: props.classId
        ? `/student/courses/${props.classId}/homework?paper=${paper.id}`
        : '/student/courses',
    }
  }),
)

const doneCount = computed(() => localTodos.value.filter((item) => item.done).length)
const ratio = computed(() => (localTodos.value.length ? doneCount.value / localTodos.value.length : 0))
const circumference = 2 * Math.PI * 21
const dashOffset = computed(() => (circumference * (1 - ratio.value)).toFixed(1))
const full = computed(() => localTodos.value.length >= MAX_LOCAL)
const isEmpty = computed(() => !props.loading && !props.error && !systemRows.value.length && !localTodos.value.length)

function isLocalTodo(value: unknown): value is LocalTodo {
  if (!value || typeof value !== 'object') return false
  const row = value as Record<string, unknown>
  return (
    typeof row.id === 'string' &&
    row.id.length > 0 &&
    typeof row.text === 'string' &&
    row.text.length > 0 &&
    row.text.length <= 100 &&
    typeof row.done === 'boolean' &&
    typeof row.created_at === 'string'
  )
}

function loadLocal(): void {
  if (!storageKey.value) {
    localTodos.value = []
    return
  }
  try {
    const raw = localStorage.getItem(storageKey.value)
    const parsed: unknown = raw ? JSON.parse(raw) : []
    localTodos.value = Array.isArray(parsed) ? parsed.filter(isLocalTodo).slice(0, MAX_LOCAL) : []
  } catch {
    localTodos.value = []
  }
}

function saveLocal(): void {
  if (!storageKey.value) return
  try {
    localStorage.setItem(storageKey.value, JSON.stringify(localTodos.value))
  } catch {
    toast.error('本地存储不可用，待办只在当前页面保留')
  }
}

function newId(): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) return crypto.randomUUID()
  return `todo-${Date.now()}-${Math.random().toString(16).slice(2)}`
}

function add(): void {
  formError.value = ''
  const text = draft.value.trim()
  if (!text) return
  if (text.length > 100) {
    formError.value = '一条待办最多 100 个字符'
    return
  }
  if (full.value) {
    formError.value = `自建待办最多 ${MAX_LOCAL} 条，先完成或删除一条`
    return
  }
  localTodos.value = [
    ...localTodos.value,
    { id: newId(), text, done: false, created_at: new Date().toISOString() },
  ]
  draft.value = ''
  saveLocal()
}

function toggle(id: string): void {
  localTodos.value = localTodos.value.map((item) =>
    item.id === id ? { ...item, done: !item.done } : item,
  )
  saveLocal()
}

function remove(id: string): void {
  localTodos.value = localTodos.value.filter((item) => item.id !== id)
  saveLocal()
}

function focusInput(): void {
  input.value?.focus()
}

watch(storageKey, loadLocal)
watch(
  () => props.uid,
  loadLocal,
)

onMounted(() => {
  loadLocal()
  clock = setInterval(() => {
    now.value = new Date()
  }, 60_000)
})

onBeforeUnmount(() => {
  if (clock) clearInterval(clock)
})

/** 仅用于模板展示的今天判断，避免凌晨后仍显示昨日。 */
const todayLabel = computed(() => {
  const today = startOfToday()
  return `${today.getMonth() + 1} 月 ${today.getDate()} 日`
})
</script>

<template>
  <section class="todo panel-glass" aria-labelledby="todo-title">
    <header class="todo__head">
      <div>
        <p class="eyebrow">TODAY · {{ todayLabel }}</p>
        <h2 id="todo-title" class="todo__title">把今天，<br />一件件收掉。</h2>
      </div>
      <div
        class="todo__ring"
        role="img"
        :aria-label="`自建待办已完成 ${doneCount} / ${localTodos.length}`"
      >
        <svg viewBox="0 0 52 52" aria-hidden="true">
          <circle class="todo__ring-track" cx="26" cy="26" r="21" />
          <circle
            class="todo__ring-fill"
            cx="26"
            cy="26"
            r="21"
            :stroke-dasharray="circumference.toFixed(1)"
            :stroke-dashoffset="dashOffset"
          />
        </svg>
        <span>{{ doneCount }}<em>/{{ localTodos.length }}</em></span>
      </div>
    </header>

    <div v-if="loading" class="todo__loading" aria-label="今日待办加载中">
      <span v-for="index in 3" :key="index" class="todo__skeleton" />
    </div>

    <div v-else-if="error" class="todo__state" role="alert">
      <p class="todo__state-title">系统作业没有加载出来</p>
      <p class="todo__state-sub">{{ error }}</p>
      <button type="button" class="todo__retry" @click="emit('retry')">
        <Icon name="refresh" :size="13" />
        重新加载
      </button>
    </div>

    <template v-else>
      <ol v-if="systemRows.length || localTodos.length" class="todo__list">
        <li
          v-for="row in systemRows"
          :key="`system-${row.id}`"
          class="todo__row is-system"
          :class="{ 'is-focus': row.urgent }"
        >
          <span class="todo__system-icon" aria-hidden="true">
            <Icon name="calendar" :size="13" />
          </span>

          <div class="todo__main">
            <p class="todo__name">{{ row.title }}</p>
            <p class="todo__meta">
              {{ row.meta }}
              <span class="todo__kind">系统作业</span>
            </p>
          </div>

          <span class="todo__due mono" :class="{ 'is-urgent': row.urgent }">{{ row.dueText }}</span>

          <RouterLink :to="row.href" class="todo__go" :aria-label="`前往作业：${row.title}`">
            <Icon name="arrowUpRight" :size="14" />
          </RouterLink>
        </li>

        <li
          v-for="item in localTodos"
          :key="`local-${item.id}`"
          class="todo__row is-local"
          :class="{ 'is-done': item.done }"
        >
          <button
            class="todo__check"
            type="button"
            :aria-label="item.done ? `取消完成：${item.text}` : `标记完成：${item.text}`"
            :aria-pressed="item.done"
            @click="toggle(item.id)"
          >
            <Icon v-if="item.done" name="check" :size="12" :stroke="2.6" />
          </button>

          <div class="todo__main">
            <p class="todo__name">{{ item.text }}</p>
            <p class="todo__meta">
              自建待办
              <span class="todo__kind">本地</span>
            </p>
          </div>

          <button
            type="button"
            class="todo__remove"
            :aria-label="`删除待办：${item.text}`"
            @click="remove(item.id)"
          >
            <Icon name="close" :size="13" />
          </button>
        </li>
      </ol>

      <div v-else-if="isEmpty" class="todo__empty">
        <p class="todo__empty-title">今天没有系统作业。</p>
        <p class="todo__empty-sub">写一条自己的小目标，或者让小芽帮你看看薄弱点。</p>
        <button type="button" class="todo__empty-action" @click="focusInput">
          加一条待办
          <Icon name="plus" :size="13" />
        </button>
      </div>

      <form class="todo__add" @submit.prevent="add">
        <span class="todo__add-icon" aria-hidden="true"><Icon name="plus" :size="14" /></span>
        <input
          ref="input"
          v-model="draft"
          type="text"
          maxlength="100"
          :placeholder="full ? `最多 ${MAX_LOCAL} 条，先收掉一条` : '加一条自己的待办…'"
          aria-label="添加自建待办"
          :disabled="full"
          @input="formError = ''"
        />
        <button type="submit" :disabled="!draft.trim() || full">添加</button>
      </form>
      <p v-if="formError" class="todo__form-error" role="alert">{{ formError }}</p>
    </template>

    <footer class="todo__foot">
      <p>
        系统作业 <b>{{ papers.length }}</b> 项
        <span class="todo__dot" />
        自建 <b>{{ localTodos.length }}</b>/{{ MAX_LOCAL }}
      </p>
      <button type="button" @click="emit('ask', '帮我排一下今天的顺序')">让小芽重排 →</button>
    </footer>
  </section>
</template>

<style scoped>
.todo {
  display: flex;
  flex-direction: column;
  min-width: 0;
  height: 100%;
  padding: 22px 22px 16px;
  background:
    radial-gradient(90% 80% at 100% 0%, rgba(154, 230, 0, 0.13), transparent 60%),
    linear-gradient(165deg, rgba(255, 255, 255, 0.82), rgba(255, 255, 255, 0.46));
}

.todo__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.todo__title {
  margin: 8px 0 0;
  font-size: 19px;
  font-weight: 650;
  line-height: 1.3;
  letter-spacing: -0.04em;
}

.todo__ring {
  position: relative;
  flex: none;
  width: 54px;
  height: 54px;
  margin-top: 2px;
}

.todo__ring svg {
  display: block;
  width: 54px;
  height: 54px;
  transform: rotate(-90deg);
}

.todo__ring circle {
  fill: none;
  stroke-width: 3.5;
}

.todo__ring-track {
  stroke: rgba(19, 26, 21, 0.09);
}

.todo__ring-fill {
  stroke: var(--color-lime);
  stroke-linecap: round;
  transition: stroke-dashoffset 520ms var(--ease-out);
}

.todo__ring span {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: baseline;
  justify-content: center;
  padding-top: 19px;
  font-size: 12px;
  font-weight: 650;
  letter-spacing: -0.02em;
  color: var(--color-ink);
}

.todo__ring em {
  font-style: normal;
  font-size: 8.5px;
  font-weight: 500;
  color: var(--color-ink-3);
}

/* ---------- 加载 / 错误 / 空态 ---------- */
.todo__loading {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 16px;
}

.todo__skeleton {
  height: 48px;
  border-radius: 12px;
  background: linear-gradient(100deg, rgba(19, 26, 21, 0.045) 30%, rgba(255, 255, 255, 0.7) 50%, rgba(19, 26, 21, 0.045) 70%);
  background-size: 220% 100%;
  animation: todo-shimmer 1.3s linear infinite;
}

@keyframes todo-shimmer {
  to {
    background-position: -120% 0;
  }
}

.todo__state {
  margin: 16px 0 0;
  padding: 14px;
  border-radius: 14px;
  background: rgba(180, 85, 63, 0.07);
  box-shadow: inset 0 0 0 1px rgba(180, 85, 63, 0.13);
}

.todo__state-title {
  margin: 0;
  font-size: 12.5px;
  font-weight: 650;
  color: #8f3f2e;
}

.todo__state-sub {
  margin: 5px 0 0;
  font-size: 11px;
  line-height: 1.55;
  color: var(--color-ink-2);
}

.todo__retry {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-top: 10px;
  padding: 6px 11px;
  border: 1px solid rgba(180, 85, 63, 0.25);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.6);
  font-size: 10.5px;
  font-weight: 600;
  color: #8f3f2e;
}

.todo__empty {
  margin: 14px 0 0;
  padding: 16px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.46);
  box-shadow: inset 0 0 0 1px rgba(19, 26, 21, 0.055);
}

.todo__empty-title {
  margin: 0;
  font-size: 13px;
  font-weight: 650;
  color: var(--color-ink);
}

.todo__empty-sub {
  margin: 5px 0 10px;
  font-size: 11px;
  line-height: 1.6;
  color: var(--color-ink-3);
}

.todo__empty-action {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 6px 11px;
  border: 1px solid var(--color-lime-line);
  border-radius: 999px;
  background: var(--color-lime-wash);
  font-size: 10.5px;
  font-weight: 650;
  color: var(--color-lime-deep);
}

/* ---------- 列表 ---------- */
.todo__list {
  display: flex;
  flex-direction: column;
  margin: 14px 0 0;
  padding: 0;
  list-style: none;
}

.todo__row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 11px 8px;
  border-top: 1px solid var(--color-line-soft);
  border-left: 3px solid transparent;
  border-radius: 0 10px 10px 0;
  transition: background var(--dur);
}

.todo__row:first-child {
  border-top: 0;
}

.todo__row.is-system {
  border-left-color: var(--color-lime-deep);
  background: linear-gradient(90deg, rgba(154, 230, 0, 0.09), rgba(154, 230, 0, 0.01));
}

.todo__row.is-system.is-focus {
  background: linear-gradient(90deg, rgba(154, 230, 0, 0.2), rgba(154, 230, 0, 0.02));
}

.todo__row.is-local {
  border-left-color: rgba(19, 26, 21, 0.2);
}

.todo__system-icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 22px;
  height: 22px;
  border-radius: 7px;
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
}

.todo__check {
  display: grid;
  place-items: center;
  flex: none;
  width: 19px;
  height: 19px;
  margin: 0 1px;
  border: 1px solid rgba(19, 26, 21, 0.2);
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.55);
  color: #1d2708;
  transition:
    background var(--dur),
    border-color var(--dur),
    transform var(--dur);
}

.todo__check:hover {
  border-color: var(--color-ink);
  transform: scale(1.08);
}

.todo__row.is-done .todo__check {
  border-color: var(--color-lime);
  background: var(--color-lime);
}

.todo__main {
  flex: 1;
  min-width: 0;
}

.todo__name {
  margin: 0;
  display: -webkit-box;
  overflow: hidden;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  font-size: 12.5px;
  font-weight: 550;
  line-height: 1.35;
  letter-spacing: -0.01em;
  color: var(--color-ink);
  word-break: keep-all;
  text-wrap: balance;
}

.todo__row.is-system.is-focus .todo__name {
  font-weight: 650;
}

.todo__meta {
  display: flex;
  align-items: center;
  gap: 5px;
  margin: 3px 0 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 9.5px;
  color: var(--color-ink-3);
}

.todo__kind {
  flex: none;
  padding: 1px 4px;
  border-radius: 4px;
  background: rgba(19, 26, 21, 0.055);
  font-size: 7px;
  font-weight: 700;
  letter-spacing: 0.06em;
}

.todo__row.is-system .todo__kind {
  background: rgba(154, 230, 0, 0.16);
  color: var(--color-lime-deep);
}

.todo__due {
  flex: none;
  font-size: 8.5px;
  font-weight: 550;
  color: var(--color-ink-3);
}

.todo__due.is-urgent {
  color: #a65138;
}

.todo__go,
.todo__remove {
  display: grid;
  place-items: center;
  flex: none;
  width: 22px;
  height: 22px;
  border: 0;
  border-radius: 50%;
  background: transparent;
  color: var(--color-ink-3);
  transition:
    color var(--dur),
    background var(--dur),
    transform var(--dur);
}

.todo__go:hover,
.todo__remove:hover {
  background: rgba(255, 255, 255, 0.6);
  color: var(--color-ink);
  transform: translateY(-1px);
}

.todo__remove:hover {
  color: #a65138;
}

.todo__row.is-done .todo__name {
  color: var(--color-ink-3);
  text-decoration: line-through;
  text-decoration-color: rgba(19, 26, 21, 0.28);
}

.todo__row.is-done {
  opacity: 0.6;
}

/* ---------- 添加 ---------- */
.todo__add {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-top: auto;
  padding: 5px 5px 5px 10px;
  border: 1px solid rgba(19, 26, 21, 0.1);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.55);
  transition:
    border-color var(--dur),
    box-shadow var(--dur);
}

.todo__add:focus-within {
  border-color: rgba(19, 26, 21, 0.28);
  box-shadow: 0 0 0 3px rgba(154, 230, 0, 0.13);
}

.todo__add-icon {
  display: grid;
  place-items: center;
  flex: none;
  color: var(--color-ink-3);
}

.todo__add input {
  flex: 1;
  min-width: 0;
  height: 28px;
  border: 0;
  background: transparent;
  font-size: 11.5px;
  outline: none;
}

.todo__add input::placeholder {
  color: var(--color-ink-3);
}

.todo__add button {
  flex: none;
  height: 28px;
  padding: 0 12px;
  border: 0;
  border-radius: 999px;
  background: var(--color-ink);
  color: var(--color-paper-2);
  font-size: 10.5px;
  font-weight: 600;
}

.todo__add button:disabled {
  opacity: 0.32;
}

.todo__form-error {
  margin: 6px 2px 0;
  font-size: 10px;
  color: #a65138;
}

.todo__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--color-line-soft);
}

.todo__foot p {
  display: flex;
  align-items: center;
  gap: 4px;
  margin: 0;
  font-size: 9.5px;
  color: var(--color-ink-3);
}

.todo__foot b {
  font-weight: 650;
  color: var(--color-ink);
}

.todo__dot {
  width: 3px;
  height: 3px;
  border-radius: 50%;
  background: var(--color-line);
}

.todo__foot button {
  flex: none;
  border: 0;
  background: transparent;
  font-size: 10.5px;
  font-weight: 600;
  color: var(--color-lime-deep);
  transition: color var(--dur);
}

.todo__foot button:hover {
  color: var(--color-ink);
}
</style>
