<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import { notificationsApi } from '@/api'
import type { NotificationItem } from '@/api/types'
import { session } from '@/lib/session'
import { uiStore } from '@/stores/ui'
import { toast } from '@/composables/useToast'
import { formatClock, formatDate, formatDateTime } from '@/lib/format'

const router = useRouter()

const loading = ref(true)
const loadingMore = ref(false)
const errorText = ref('')
const items = ref<NotificationItem[]>([])
const total = ref(0)
const unread = ref(0)
const page = ref(1)
const pageSize = 20
const filter = ref<'all' | 'unread'>('all')
const openingId = ref<number | null>(null)
const markingAll = ref(false)

interface NoticeGroup {
  key: string
  label: string
  items: NotificationItem[]
}

const hasMore = computed(() => items.value.length < total.value)

const groups = computed<NoticeGroup[]>(() => {
  const order: string[] = []
  const map = new Map<string, NotificationItem[]>()
  for (const item of items.value) {
    const key = dateKey(item.created_at)
    if (!map.has(key)) {
      order.push(key)
      map.set(key, [])
    }
    map.get(key)!.push(item)
  }
  return order.map((key) => ({
    key,
    label: dayLabelOf(items.value.find((item) => dateKey(item.created_at) === key)?.created_at),
    items: map.get(key) ?? [],
  }))
})

function dateKey(value?: string | null): string {
  if (!value) return 'unknown'
  return String(value).slice(0, 10)
}

function dayLabelOf(value?: string | null): string {
  if (!value) return '更早'
  const key = dateKey(value)
  const today = new Date()
  const todayKey = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`
  const yesterday = new Date(today)
  yesterday.setDate(yesterday.getDate() - 1)
  const yesterdayKey = `${yesterday.getFullYear()}-${String(yesterday.getMonth() + 1).padStart(2, '0')}-${String(yesterday.getDate()).padStart(2, '0')}`
  if (key === todayKey) return '今天'
  if (key === yesterdayKey) return '昨天'
  return formatDate(value)
}

function iconOf(item: NotificationItem): string {
  if (item.type.includes('paper')) return 'book'
  if (item.type.includes('attempt') || item.type.includes('review')) return 'chart'
  if (item.type.includes('announce')) return 'sparkle'
  return 'mail'
}

function classNameOf(classId: number | null): string {
  if (!classId) return '系统'
  const found = uiStore.state.classes.find((item) => item.id === classId)
  return found?.courseName || found?.name || `课程 #${classId}`
}

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function load(reset = true): Promise<void> {
  if (reset) {
    loading.value = true
    page.value = 1
  } else {
    loadingMore.value = true
  }
  errorText.value = ''
  try {
    if (reset) void uiStore.loadClasses()
    const result = await notificationsApi.list({
      page: page.value,
      page_size: pageSize,
      unread_only: filter.value === 'unread',
    })
    const rows = result.items?.length ? result.items : (result.list ?? [])
    if (reset) {
      items.value = rows
    } else {
      const seen = new Set(items.value.map((item) => item.id))
      items.value = [...items.value, ...rows.filter((item) => !seen.has(item.id))]
    }
    total.value = result.total ?? rows.length
    unread.value = result.unread_count ?? 0
  } catch (cause) {
    if (reset) items.value = []
    errorText.value = messageOf(cause, '通知加载失败')
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

function setFilter(next: 'all' | 'unread'): void {
  if (filter.value === next) return
  filter.value = next
  // 两个筛选的内容高度不同，切换时统一回到页面顶部，避免停在旧位置。
  const scroller = document.querySelector<HTMLElement>('.main')
  if (scroller) scroller.scrollTo({ top: 0 })
  else window.scrollTo({ top: 0 })
  void load()
}

async function loadMore(): Promise<void> {
  if (loadingMore.value || !hasMore.value) return
  page.value += 1
  await load(false)
}

async function markAllRead(): Promise<void> {
  if (markingAll.value || !unread.value) return
  markingAll.value = true
  try {
    await notificationsApi.readAll()
    for (const item of items.value) item.is_read = true
    unread.value = 0
    toast.success('已全部标为已读')
    if (filter.value === 'unread') await load()
  } catch (cause) {
    toast.error(messageOf(cause, '标记失败，请稍后重试'))
  } finally {
    markingAll.value = false
  }
}

function isSafeTarget(path: unknown): path is string {
  return typeof path === 'string' && path.startsWith('/') && !path.startsWith('//')
}

async function openNotice(item: NotificationItem): Promise<void> {
  if (openingId.value !== null) return
  if (!isSafeTarget(item.target_path)) {
    toast.error('这条通知没有可打开的目标')
    return
  }
  openingId.value = item.id
  try {
    if (!item.is_read) {
      await notificationsApi.read(item.id)
      item.is_read = true
      unread.value = Math.max(0, unread.value - 1)
    }

    // 跨班通知：先按 class_id 切到对应班级，再把 target_path 原样交给路由。
    if (
      session.role.value === 'student' &&
      item.class_id &&
      item.class_id !== session.activeClassId.value
    ) {
      const target = uiStore.state.classes.find((row) => row.id === item.class_id)
      await session.ensureActiveClass(item.class_id)
      await uiStore.loadClasses(true)
      toast.success(`已切换到《${target?.courseName || target?.name || '目标课程'}》`)
    }

    await router.push(item.target_path)
  } catch (cause) {
    toast.error(messageOf(cause, '打开通知失败'))
  } finally {
    openingId.value = null
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page inbox">
    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">INBOX · 通知</p>
        <h1 class="page-title">
          <template v-if="unread">有 {{ unread }} 条还没看。</template>
          <template v-else-if="!loading">都看过了，专心学习。</template>
          <template v-else>正在取回通知…</template>
        </h1>
        <p class="page-sub">
          作业发布、批改结果和班级公告都会落在这里。点任意一条，会直接去往它指向的位置。
        </p>
      </div>
      <div class="page-actions">
        <button
          type="button"
          class="btn btn--ghost btn--sm"
          :disabled="!unread || markingAll"
          :aria-busy="markingAll || undefined"
          @click="markAllRead"
        >
          <Icon name="check" :size="13" />
          {{ markingAll ? '标记中…' : '全部已读' }}
        </button>
      </div>
    </header>

    <div class="inbox-grid">
      <main class="inbox-main reveal" style="--i: 1">
        <div class="inbox-toolbar">
          <div class="seg" role="tablist" aria-label="筛选通知">
            <button
              type="button"
              class="seg__btn"
              :class="{ 'is-on': filter === 'all' }"
              role="tab"
              :aria-selected="filter === 'all'"
              @click="setFilter('all')"
            >
              全部
            </button>
            <button
              type="button"
              class="seg__btn"
              :class="{ 'is-on': filter === 'unread' }"
              role="tab"
              :aria-selected="filter === 'unread'"
              @click="setFilter('unread')"
            >
              未读
              <span v-if="unread" class="seg__badge mono">{{ unread }}</span>
            </button>
          </div>
          <p class="inbox-toolbar__count mono">{{ items.length }} / {{ total }}</p>
        </div>

        <div v-if="loading" class="inbox-skeleton" aria-label="通知加载中">
          <span v-for="index in 4" :key="index" class="inbox-sk-row">
            <span class="sk-line" style="width: 38%" />
            <span class="sk-line" style="width: 66%; height: 9px" />
          </span>
        </div>

        <div v-else-if="errorText" class="state-card" role="alert">
          <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
          <p class="state-card__title">通知没有加载出来</p>
          <p class="state-card__sub">{{ errorText }}</p>
          <button type="button" class="btn btn--ink btn--sm" @click="load()">
            <Icon name="refresh" :size="14" />重新加载
          </button>
        </div>

        <div v-else-if="!items.length" class="state-card">
          <span class="state-card__icon"><Icon name="mail" :size="19" /></span>
          <p class="state-card__title">
            {{ filter === 'unread' ? '没有未读通知。' : '暂时还没有通知。' }}
          </p>
          <p class="state-card__sub">
            {{ filter === 'unread' ? '都看完了，回到工作台继续今天的作业。' : '老师发布作业或批改后，通知会出现在这里。' }}
          </p>
          <RouterLink to="/student" class="btn btn--ink btn--sm">
            回到工作台
            <Icon name="arrowRight" :size="13" />
          </RouterLink>
        </div>

        <template v-else>
          <section v-for="group in groups" :key="group.key" class="notice-group">
            <h2 class="notice-group__label">{{ group.label }}</h2>
            <ol class="notice-list">
              <li
                v-for="item in group.items"
                :key="item.id"
                class="notice"
                :class="{ 'is-unread': !item.is_read }"
              >
                <button
                  type="button"
                  class="notice__btn"
                  :disabled="openingId === item.id"
                  @click="openNotice(item)"
                >
                  <span class="notice__dot" aria-hidden="true" />
                  <span class="notice__icon"><Icon :name="iconOf(item)" :size="15" /></span>
                  <span class="notice__body">
                    <span class="notice__top">
                      <span class="notice__title">{{ item.title }}</span>
                      <span class="notice__time mono">{{ formatClock(item.created_at) }}</span>
                    </span>
                    <span class="notice__text">{{ item.body }}</span>
                    <span class="notice__meta">
                      <span class="notice__class">{{ classNameOf(item.class_id) }}</span>
                      <span class="notice__sep">·</span>
                      <span>{{ formatDateTime(item.created_at) }}</span>
                    </span>
                  </span>
                  <span class="notice__go">
                    <span v-if="openingId === item.id" class="spinner" aria-hidden="true" />
                    <Icon v-else name="arrowUpRight" :size="14" />
                  </span>
                </button>
              </li>
            </ol>
          </section>

          <div v-if="hasMore" class="inbox-more">
            <button
              type="button"
              class="btn btn--ghost btn--sm"
              :disabled="loadingMore"
              @click="loadMore"
            >
              {{ loadingMore ? '加载中…' : '加载更多' }}
            </button>
          </div>
        </template>
      </main>

      <aside class="inbox-side reveal" style="--i: 2">
        <div class="inbox-summary panel-glass">
          <p class="eyebrow">UNREAD · 未读</p>
          <p class="inbox-summary__value mono">{{ unread }}</p>
          <p class="inbox-summary__label">
            {{ unread ? '条通知等你打开' : '没有未读通知' }}
          </p>
          <div class="inbox-summary__track">
            <span
              class="inbox-summary__fill"
              :style="{ width: `${items.length ? ((items.length - unread) / items.length) * 100 : 100}%` }"
            />
          </div>
          <button
            type="button"
            class="btn btn--ink btn--sm inbox-summary__btn"
            :disabled="!unread || markingAll"
            @click="markAllRead"
          >
            全部标为已读
          </button>
        </div>

        <div class="inbox-note">
          <p class="inbox-note__title">关于跨班通知</p>
          <p class="inbox-note__text">
            如果通知属于另一门课，会先切换到那门课，再打开通知自带的目标地址；路径不会被改写。
          </p>
        </div>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.inbox {
  padding-bottom: 96px;
}

.inbox-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 264px;
  align-items: start;
  gap: 30px;
}

.inbox-main {
  min-width: 0;
}

/* ---------- 工具条 ---------- */
.inbox-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 18px;
}

.seg {
  display: inline-flex;
  gap: 2px;
  padding: 3px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.045);
}

.seg__btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 14px;
  border: 0;
  border-radius: 999px;
  background: transparent;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-ink-3);
  transition: background var(--dur), color var(--dur);
}

.seg__btn:hover {
  color: var(--color-ink);
}

.seg__btn.is-on {
  background: var(--color-paper-2);
  color: var(--color-ink);
  box-shadow: 0 1px 2px rgba(13, 23, 18, 0.08);
}

.seg__badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 17px;
  height: 17px;
  padding: 0 5px;
  border-radius: 999px;
  background: var(--color-lime);
  color: #16200a;
  font-size: 9.5px;
  font-weight: 700;
}

.inbox-toolbar__count {
  font-size: 11px;
  color: var(--color-ink-3);
}

/* ---------- 分组 ---------- */
.notice-group + .notice-group {
  margin-top: 26px;
}

.notice-group__label {
  margin: 0 0 9px;
  font-size: 10.5px;
  font-weight: 650;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--color-ink-3);
}

.notice-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.notice {
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.52);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
  transition:
    background var(--dur),
    box-shadow var(--dur),
    transform var(--dur) var(--ease-out);
}

.notice:hover {
  transform: translateY(-1px);
  box-shadow: inset 0 0 0 1px var(--color-line);
}

.notice.is-unread {
  background: rgba(255, 255, 255, 0.82);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-lime-line);
}

.notice__btn {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  width: 100%;
  padding: 16px 18px;
  border: 0;
  border-radius: inherit;
  background: transparent;
  text-align: left;
}

.notice__dot {
  width: 6px;
  height: 6px;
  flex: none;
  margin-top: 7px;
  border-radius: 50%;
  background: transparent;
}

.notice.is-unread .notice__dot {
  background: var(--color-lime-deep);
  box-shadow: 0 0 0 3px rgba(154, 230, 0, 0.18);
}

.notice__icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  flex: none;
  border-radius: 11px;
  background: rgba(19, 26, 21, 0.045);
  color: var(--color-ink-2);
}

.notice.is-unread .notice__icon {
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
}

.notice__body {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
  gap: 3px;
}

.notice__top {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 14px;
}

.notice__title {
  overflow: hidden;
  font-size: 13.5px;
  font-weight: 550;
  color: var(--color-ink-2);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.notice.is-unread .notice__title {
  font-weight: 650;
  color: var(--color-ink);
}

.notice__time {
  flex: none;
  font-size: 10px;
  color: var(--color-ink-3);
}

.notice__text {
  overflow: hidden;
  font-size: 11.5px;
  line-height: 1.55;
  color: var(--color-ink-3);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.notice__meta {
  display: flex;
  align-items: center;
  gap: 5px;
  margin-top: 3px;
  font-size: 10px;
  color: var(--color-ink-3);
}

.notice__class {
  font-weight: 600;
  color: var(--color-ink-2);
}

.notice__sep {
  color: var(--color-line);
}

.notice__go {
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  flex: none;
  margin-top: 4px;
  border-radius: 50%;
  color: var(--color-ink-3);
  transition: background var(--dur), color var(--dur);
}

.notice:hover .notice__go {
  background: var(--color-ink);
  color: var(--color-paper-2);
}

.spinner {
  width: 12px;
  height: 12px;
  border: 1.5px solid currentColor;
  border-right-color: transparent;
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.inbox-more {
  display: flex;
  justify-content: center;
  margin-top: 20px;
}

/* ---------- 侧栏 ---------- */
.inbox-side {
  position: sticky;
  top: 96px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.inbox-summary {
  border-radius: 24px;
  padding: 24px 22px;
}

.inbox-summary__value {
  margin: 12px 0 0;
  font-size: 46px;
  font-weight: 600;
  line-height: 1;
  letter-spacing: -0.05em;
}

.inbox-summary__label {
  margin: 6px 0 0;
  font-size: 11.5px;
  color: var(--color-ink-3);
}

.inbox-summary__track {
  height: 5px;
  margin-top: 18px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.07);
  overflow: hidden;
}

.inbox-summary__fill {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--color-lime-deep);
  transition: width 360ms var(--ease-out);
}

.inbox-summary__btn {
  width: 100%;
  margin-top: 18px;
}

.inbox-note {
  border-radius: 18px;
  padding: 16px 18px;
  background: rgba(19, 26, 21, 0.03);
}

.inbox-note__title {
  margin: 0;
  font-size: 11.5px;
  font-weight: 650;
  color: var(--color-ink-2);
}

.inbox-note__text {
  margin: 6px 0 0;
  font-size: 11px;
  line-height: 1.7;
  color: var(--color-ink-3);
}

/* ---------- 骨架 ---------- */
.inbox-skeleton {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.inbox-sk-row {
  display: flex;
  flex-direction: column;
  gap: 10px;
  border-radius: 18px;
  padding: 20px 18px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

@media (max-width: 960px) {
  .inbox-grid {
    grid-template-columns: 1fr;
  }

  .inbox-side {
    position: static;
    display: grid;
    grid-template-columns: 1fr 1fr;
  }
}

@media (max-width: 640px) {
  .inbox-side {
    grid-template-columns: 1fr;
  }

  .inbox-summary {
    display: grid;
    grid-template-columns: auto 1fr;
    align-items: center;
    gap: 4px 16px;
    padding: 20px;
  }

  .inbox-summary .eyebrow {
    grid-column: 1 / -1;
  }

  .inbox-summary__value {
    margin: 0;
    font-size: 38px;
  }

  .inbox-summary__label {
    margin: 0;
  }

  .inbox-summary__track {
    grid-column: 1 / -1;
    margin-top: 10px;
  }

  .inbox-summary__btn {
    grid-column: 1 / -1;
  }

  .notice__btn {
    padding: 14px 14px;
    gap: 10px;
  }

  .notice__icon {
    display: none;
  }

  .notice__text {
    white-space: normal;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
  }

  .notice__go {
    display: none;
  }
}
</style>
