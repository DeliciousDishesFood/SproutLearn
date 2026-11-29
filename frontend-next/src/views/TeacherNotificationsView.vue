<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppSelect from '@/components/ui/AppSelect.vue'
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

const announceClassId = ref(0)
const announceTitle = ref('')
const announceBody = ref('')
const announceError = ref('')
const sending = ref(false)

interface NoticeGroup {
  key: string
  label: string
  items: NotificationItem[]
}

const hasMore = computed(() => items.value.length < total.value)
const classOptions = computed(() =>
  uiStore.state.classes.map((item) => ({
    value: item.id,
    label: item.courseName ? `${item.courseName}（${item.name}）` : item.name,
  })),
)
const canSend = computed(
  () =>
    Boolean(announceClassId.value) &&
    announceTitle.value.trim().length > 0 &&
    announceBody.value.trim().length > 0 &&
    !sending.value,
)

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
  const pad = (num: number) => String(num).padStart(2, '0')
  const todayKey = `${today.getFullYear()}-${pad(today.getMonth() + 1)}-${pad(today.getDate())}`
  const yesterday = new Date(today)
  yesterday.setDate(yesterday.getDate() - 1)
  const yesterdayKey = `${yesterday.getFullYear()}-${pad(yesterday.getMonth() + 1)}-${pad(yesterday.getDate())}`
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

function typeLabel(item: NotificationItem): string {
  if (item.type === 'paper_published') return '作业发布'
  if (item.type === 'attempt_submitted') return '学生提交'
  if (item.type.includes('review')) return '批改完成'
  if (item.type.includes('announce')) return '班级公告'
  return '系统通知'
}

function classNameOf(classId: number | null): string {
  if (!classId) return '系统'
  const found = uiStore.state.classes.find((item) => item.id === classId)
  return found?.courseName || found?.name || `班级 #${classId}`
}

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  if (code === 42901) return '操作太频繁，请稍后再试'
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
    const result = await notificationsApi.list({
      page: page.value,
      page_size: pageSize,
      unread_only: filter.value === 'unread',
    })
    const rows = result.items?.length ? result.items : (result.list ?? [])
    if (reset) items.value = rows
    else {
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

async function boot(): Promise<void> {
  await uiStore.loadClasses(true)
  if (!announceClassId.value && uiStore.state.classes.length) {
    announceClassId.value = uiStore.state.classes[0].id
  }
  await load()
}

function setFilter(next: 'all' | 'unread'): void {
  if (filter.value === next) return
  filter.value = next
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
    await router.push(item.target_path)
  } catch (cause) {
    toast.error(messageOf(cause, '打开通知失败'))
  } finally {
    openingId.value = null
  }
}

async function sendAnnouncement(): Promise<void> {
  if (!canSend.value) return
  const title = announceTitle.value.trim()
  const body = announceBody.value.trim()
  if (title.length > 120) {
    announceError.value = '公告标题最多 120 个字'
    return
  }
  if (body.length > 500) {
    announceError.value = '公告正文最多 500 个字'
    return
  }
  sending.value = true
  announceError.value = ''
  try {
    await notificationsApi.announce(announceClassId.value, { title, body })
    announceTitle.value = ''
    announceBody.value = ''
    toast.success('公告已发送到班级')
    await load()
  } catch (cause) {
    announceError.value = messageOf(cause, '公告发送失败，请稍后重试')
  } finally {
    sending.value = false
  }
}

onMounted(() => {
  if (!session.isLoggedIn.value) return
  void boot()
})
</script>

<template>
  <div class="page teacher-inbox">
    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">INBOX · 通知与公告</p>
        <h1 class="page-title">
          <template v-if="unread">有 {{ unread }} 条教学动态还没看。</template>
          <template v-else-if="!loading">都处理完了，可以专心备课。</template>
          <template v-else>正在取回教学动态…</template>
        </h1>
        <p class="page-sub">
          作业发布、学生提交和批改结果都会落在这里；右侧可以把公告直接发到班级群。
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

    <div class="tinbox-grid">
      <main class="tinbox-main reveal" style="--i: 1">
        <div class="tinbox-toolbar">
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
          <p class="tinbox-toolbar__count mono">{{ items.length }} / {{ total }}</p>
        </div>

        <div v-if="loading" class="tinbox-skeleton" aria-label="通知加载中">
          <span v-for="index in 4" :key="index" class="tinbox-sk-row">
            <span class="sk-line" style="width: 38%" />
            <span class="sk-line" style="width: 68%; height: 9px" />
          </span>
        </div>

        <div v-else-if="errorText" class="state-card" role="alert">
          <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
          <p class="state-card__title">通知没有加载出来</p>
          <p class="state-card__sub">{{ errorText }}</p>
          <button type="button" class="btn btn--ink btn--sm" @click="load()">
            <Icon name="refresh" :size="14" />
            重新加载
          </button>
        </div>

        <div v-else-if="!items.length" class="state-card">
          <span class="state-card__icon"><Icon name="mail" :size="19" /></span>
          <p class="state-card__title">
            {{ filter === 'unread' ? '没有未读通知。' : '暂时还没有教学动态。' }}
          </p>
          <p class="state-card__sub">
            {{
              filter === 'unread'
                ? '都看完了，可以去班级里看看学生进度。'
                : '学生提交作业或试卷发布后，通知会出现在这里。'
            }}
          </p>
          <RouterLink to="/teacher" class="btn btn--ink btn--sm">
            回到教师工作台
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
                      <span class="notice__kind">{{ typeLabel(item) }}</span>
                      <span class="notice__sep">·</span>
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

          <div v-if="hasMore" class="tinbox-more">
            <button type="button" class="btn btn--ghost btn--sm" :disabled="loadingMore" @click="loadMore">
              {{ loadingMore ? '加载中…' : '加载更多' }}
            </button>
          </div>
        </template>
      </main>

      <aside class="tinbox-side reveal" style="--i: 2">
        <section class="announce panel-glass" aria-label="发班级公告">
          <p class="eyebrow">ANNOUNCE · 发公告</p>
          <h2 class="announce__title">一句话，让全班都知道。</h2>
          <p class="announce__sub">公告会发给所选班级的全部学生，并进入他们的通知中心。</p>

          <form class="announce__form" @submit.prevent="sendAnnouncement">
            <AppSelect v-model="announceClassId" :options="classOptions" label="发给班级" />
            <AppInput
              v-model="announceTitle"
              label="公告标题"
              placeholder="例如：今晚作业截止时间延后"
              :maxlength="120"
            />
            <label class="announce__field">
              <span class="announce__label">正文</span>
              <textarea
                v-model="announceBody"
                class="announce__textarea"
                rows="5"
                maxlength="500"
                placeholder="写清楚时间、地点或需要学生做什么。"
              />
              <span class="announce__hint">{{ announceBody.length }} / 500</span>
            </label>
            <p v-if="announceError" class="announce__error" role="alert">{{ announceError }}</p>
            <button type="submit" class="btn btn--primary btn--sm announce__send" :disabled="!canSend">
              <Icon name="send" :size="13" />
              {{ sending ? '发送中…' : '发送公告' }}
            </button>
          </form>
        </section>

        <section class="tinbox-summary">
          <p class="eyebrow">UNREAD · 未读</p>
          <p class="tinbox-summary__value mono">{{ unread }}</p>
          <p class="tinbox-summary__label">
            {{ unread ? '条教学动态等你处理' : '没有未读通知' }}
          </p>
          <div class="tinbox-summary__track">
            <span
              class="tinbox-summary__fill"
              :style="{ width: `${items.length ? ((items.length - unread) / items.length) * 100 : 100}%` }"
            />
          </div>
        </section>

        <p class="tinbox-note">
          点通知会先标为已读，再按后端给的 target_path 原样跳转；跨班通知不会改写路径。
        </p>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.teacher-inbox {
  padding-bottom: 96px;
}

.tinbox-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 318px;
  align-items: start;
  gap: 28px;
}

.tinbox-main {
  min-width: 0;
}

.tinbox-toolbar {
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
  font-size: var(--text-sm);
  font-weight: 600;
  color: var(--color-ink-3);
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

.tinbox-toolbar__count {
  font-size: var(--text-xs);
  color: var(--color-ink-3);
}

/* ---------- 通知列表 ---------- */
.notice-group + .notice-group {
  margin-top: 26px;
}

.notice-group__label {
  margin: 0 0 9px;
  font-size: var(--text-2xs);
  font-weight: 650;
  letter-spacing: 0.14em;
  color: var(--color-ink-3);
  text-transform: uppercase;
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
  font-size: var(--text-base);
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
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.notice__text {
  overflow: hidden;
  font-size: var(--text-xs);
  line-height: 1.55;
  color: var(--color-ink-3);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.notice__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px;
  margin-top: 3px;
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.notice__kind {
  font-weight: 650;
  color: var(--color-lime-deep);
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

.tinbox-more {
  display: flex;
  justify-content: center;
  margin-top: 20px;
}

/* ---------- 侧栏 ---------- */
.tinbox-side {
  position: sticky;
  top: 96px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.announce {
  border-radius: 24px;
  padding: 22px;
}

.announce__title {
  margin: 8px 0 0;
  font-size: var(--text-lg);
  font-weight: 650;
  letter-spacing: -0.02em;
  color: var(--color-ink);
}

.announce__sub {
  margin: 6px 0 0;
  font-size: var(--text-2xs);
  line-height: 1.65;
  color: var(--color-ink-3);
}

.announce__form {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 16px;
}

.announce__field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.announce__label {
  font-size: var(--text-xs);
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--color-ink-2);
  text-transform: uppercase;
}

.announce__textarea {
  min-height: 108px;
  padding: 11px 12px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.72);
  font-size: var(--text-base);
  line-height: 1.6;
  resize: vertical;
}

.announce__textarea:focus {
  outline: 0;
  border-color: var(--color-lime-deep);
  background: #fff;
  box-shadow: 0 0 0 3px rgba(154, 230, 0, 0.18);
}

.announce__hint {
  align-self: flex-end;
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.announce__error {
  margin: 0;
  border-radius: 10px;
  padding: 8px 10px;
  background: #fdf0ee;
  color: var(--color-danger);
  font-size: var(--text-2xs);
}

.announce__send {
  justify-content: center;
}

.tinbox-summary {
  border-radius: 20px;
  padding: 18px 20px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.tinbox-summary__value {
  margin: 8px 0 0;
  font-size: 38px;
  font-weight: 600;
  line-height: 1;
  letter-spacing: -0.05em;
}

.tinbox-summary__label {
  margin: 4px 0 0;
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.tinbox-summary__track {
  height: 5px;
  margin-top: 12px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.07);
  overflow: hidden;
}

.tinbox-summary__fill {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--color-lime-deep);
  transition: width 360ms var(--ease-out);
}

.tinbox-note {
  margin: 0;
  padding: 0 4px;
  font-size: var(--text-2xs);
  line-height: 1.7;
  color: var(--color-ink-3);
}

/* ---------- 骨架 ---------- */
.tinbox-skeleton {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.tinbox-sk-row {
  display: flex;
  flex-direction: column;
  gap: 10px;
  border-radius: 18px;
  padding: 20px 18px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

@media (max-width: 1020px) {
  .tinbox-grid {
    grid-template-columns: 1fr;
  }

  .tinbox-side {
    position: static;
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(220px, 0.6fr);
    align-items: start;
  }

  .tinbox-note {
    grid-column: 1 / -1;
  }
}

@media (max-width: 640px) {
  .tinbox-side {
    grid-template-columns: 1fr;
  }

  .notice__btn {
    padding: 14px;
    gap: 10px;
  }

  .notice__icon {
    display: none;
  }

  .notice__text {
    display: -webkit-box;
    white-space: normal;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
  }

  .notice__go {
    display: none;
  }
}
</style>
