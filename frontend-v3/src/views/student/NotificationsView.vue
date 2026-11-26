<script setup lang="ts">
// 学生通知：按课程聚合（分组头 = 课程名 + 未读数），作业通知直达课程作业页并高亮。
// 数据源：GET /notifications + GET /me/classes（不新增接口）。
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PaginationBar from '@/components/ui/PaginationBar.vue'
import { notificationsApi } from '@/api/notifications'
import { enrollmentsApi } from '@/api/enrollments'
import { toUserMessage } from '@/api/client'
import type { MyClassItem, NotificationItem } from '@/api/contract'
import { formatDateTime } from '@/utils/format'
import { useUiStore } from '@/stores/ui'
import { useToast } from '@/composables/useToast'

const router = useRouter()
const ui = useUiStore()
const toast = useToast()

const items = ref<NotificationItem[]>([])
const classes = ref<MyClassItem[]>([])
const unread = ref(0)
const total = ref(0)
const page = ref(1)
const pageSize = 15
const unreadOnly = ref(false)
const loading = ref(true)
const errorText = ref('')

const hasUnread = computed(() => unread.value > 0)

const classNames = computed(() => {
  const map = new Map<number, string>()
  for (const item of classes.value) {
    map.set(item.class_id, item.course_name || item.class_name || `课程 #${item.class_id}`)
  }
  return map
})

/** 按 class_id 聚合，保持接口返回的时间倒序。 */
const groups = computed(() => {
  const order: number[] = []
  const buckets = new Map<number, NotificationItem[]>()
  for (const item of items.value) {
    const key = item.class_id ?? 0
    if (!buckets.has(key)) {
      buckets.set(key, [])
      order.push(key)
    }
    buckets.get(key)!.push(item)
  }
  return order.map((key) => {
    const list = buckets.get(key) ?? []
    return {
      key,
      title: classNames.value.get(key) ?? (key ? `课程 #${key}` : '系统消息'),
      unread: list.filter((item) => !item.is_read).length,
      items: list,
    }
  })
})

function paperIdOf(item: NotificationItem): number | null {
  const path = item.target_path ?? ''
  const match = path.match(/\/student\/papers\/(\d+)/)
  if (match) return Number(match[1])
  const payloadId = item.payload?.paper_id
  return typeof payloadId === 'number' ? payloadId : null
}

function dueAtOf(item: NotificationItem): string | null {
  const due = item.payload?.due_at
  return typeof due === 'string' && due ? due : null
}

/** 非作业通知沿用既有目标路径；未知目标回落到通知页。 */
function fallbackTarget(item: NotificationItem): string {
  const path = item.target_path ?? ''
  if (/^\/student\/attempts\/\d+(\/result)?$/.test(path)) return path
  if (path === '/student/notifications') return path
  return '/student/notifications'
}

function targetOf(item: NotificationItem): string {
  const paperId = paperIdOf(item)
  if (paperId && item.class_id) {
    return `/student/courses/${item.class_id}/homework?paper=${paperId}`
  }
  return fallbackTarget(item)
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    const [result, classResult] = await Promise.all([
      notificationsApi.list({
        page: page.value,
        page_size: pageSize,
        unread_only: unreadOnly.value,
      }),
      enrollmentsApi.listMine(),
    ])
    items.value = result.items?.length ? result.items : result.list
    classes.value = classResult.list
    unread.value = result.unread_count
    total.value = result.total
    ui.setUnreadCount(result.unread_count)
  } catch (error) {
    errorText.value = toUserMessage(error)
  } finally {
    loading.value = false
  }
}

async function open(item: NotificationItem): Promise<void> {
  if (!item.is_read) {
    try {
      await notificationsApi.read(item.id)
      item.is_read = true
      unread.value = Math.max(0, unread.value - 1)
      ui.setUnreadCount(unread.value)
    } catch (error) {
      toast.error(toUserMessage(error))
    }
  }
  await router.push(targetOf(item))
}

async function readAll(): Promise<void> {
  try {
    const result = await notificationsApi.readAll()
    toast.success(`已全部标记为已读（${result.count}）`)
    await load()
  } catch (error) {
    toast.error(toUserMessage(error))
  }
}

function setFilter(value: boolean): void {
  if (unreadOnly.value === value) return
  unreadOnly.value = value
  page.value = 1
  void load()
}

watch(page, () => void load())
onMounted(load)
</script>

<template>
  <header class="page-head">
    <div class="page-head__main">
      <p class="page-head__crumb">我的 · 通知</p>
      <h1>通知</h1>
      <p class="page-head__lede">按课程聚合，点击作业通知可直接定位到对应课程作业。</p>
    </div>
    <div class="page-head__actions">
      <BaseButton :disabled="!hasUnread" @click="readAll">全部已读</BaseButton>
    </div>
  </header>

  <div v-if="errorText" class="notice notice--danger notice--with-action">
    <span>{{ errorText }}</span>
    <BaseButton size="sm" @click="load">重试</BaseButton>
  </div>

  <section class="card">
    <header class="card__head">
      <h2>消息列表</h2>
      <span class="card__meta">未读 {{ unread }} 条</span>
    </header>

    <div class="seg" role="group" aria-label="消息筛选">
      <span class="seg__thumb" :class="{ 'is-right': unreadOnly }" aria-hidden="true" />
      <button
        class="seg__item"
        type="button"
        :aria-pressed="!unreadOnly"
        @click="setFilter(false)"
      >
        全部
      </button>
      <button
        class="seg__item"
        type="button"
        :aria-pressed="unreadOnly"
        @click="setFilter(true)"
      >
        仅未读
      </button>
    </div>

    <div v-if="loading" class="stack" aria-hidden="true">
      <div v-for="index in 4" :key="index" class="skeleton row-skeleton" />
    </div>

    <EmptyState
      v-else-if="items.length === 0"
      title="暂无通知"
      description="老师发布作业或公告后会出现在这里。也可以先去课程页查看已有作业。"
    >
      <div class="row row--wrap" style="margin-top: 10px">
        <RouterLink class="btn btn--sm" to="/student/courses">去我的课程</RouterLink>
      </div>
    </EmptyState>

    <template v-else>
      <div class="notice-groups">
        <section v-for="group in groups" :key="group.key" class="notice-group">
          <header class="notice-group__head">
            <h3>{{ group.title }}</h3>
            <span class="notice-group__meta">
              <BaseBadge v-if="group.unread > 0" tone="lime">未读 {{ group.unread }}</BaseBadge>
              <span v-else class="small muted">已读</span>
            </span>
          </header>
          <div class="notice-list">
            <button
              v-for="item in group.items"
              :key="item.id"
              type="button"
              class="notice-item notice-item--btn"
              @click="open(item)"
            >
              <span class="notice-item__dot" :class="{ 'is-read': item.is_read }" />
              <span class="notice-item__body">
                <strong>{{ item.title }}</strong>
                <p>{{ item.body }}</p>
                <span class="notice-item__meta">
                  {{ formatDateTime(item.created_at) }}
                  <span v-if="dueAtOf(item)">截止 {{ formatDateTime(dueAtOf(item)) }}</span>
                  <BaseBadge v-if="!item.is_read" tone="lime">未读</BaseBadge>
                  <BaseBadge v-else tone="plain">已读</BaseBadge>
                </span>
              </span>
            </button>
          </div>
        </section>
      </div>
      <PaginationBar :page="page" :page-size="pageSize" :total="total" @change="page = $event" />
    </template>
  </section>
</template>

<style scoped>
/* 分段筛选：滑块指示器横向 translateX，不硬切换背景。 */
.seg {
  position: relative;
  display: grid;
  grid-template-columns: 1fr 1fr;
  width: 200px;
  max-width: 100%;
  margin: 11px 0 10px;
  padding: 3px;
  border-radius: 10px;
  background: var(--surface-sunken);
}

.seg__thumb {
  position: absolute;
  top: 3px;
  left: 3px;
  width: calc(50% - 3px);
  height: calc(100% - 6px);
  border-radius: 8px;
  background: var(--surface);
  box-shadow: 0 1px 2px rgba(16, 24, 40, 0.08);
  transition: transform var(--dur-fast) var(--ease-out);
}

.seg__thumb.is-right {
  transform: translateX(100%);
}

.seg__item {
  position: relative;
  z-index: 1;
  min-height: 32px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--muted);
  font-size: 12px;
  cursor: pointer;
}

.seg__item[aria-pressed='true'] {
  color: var(--text);
  font-weight: 600;
}

.notice-groups {
  display: flex;
  flex-direction: column;
  gap: 14px;
  /* 分组数量变化时保持最小高度，切筛选不抖。 */
  min-height: 240px;
}

.notice-group {
  border: 1px solid var(--line-soft);
  border-radius: 12px;
  padding: 10px 12px;
}

.notice-group__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding-bottom: 6px;
  border-bottom: 1px dashed var(--line);
}

.notice-group__head h3 {
  font-size: 13px;
  font-weight: 600;
}

.notice-group__meta {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.notice-item--btn {
  width: 100%;
  border: 0;
  background: transparent;
  text-align: left;
  cursor: pointer;
}

.notice-item--btn:focus-visible {
  outline: var(--focus-ring);
  outline-offset: 1px;
  border-radius: 8px;
}

@media (max-width: 640px) {
  .seg__item {
    min-height: 40px;
  }
}
</style>
