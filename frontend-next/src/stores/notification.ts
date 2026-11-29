import { computed, reactive } from 'vue'
import { notificationsApi } from '@/api'
import type { NotificationItem } from '@/api/types'
import { SESSION_CLEARED_EVENT } from '@/api/client'
import { normalizePaged } from '@/composables/usePagination'

const state = reactive({
  items: [] as NotificationItem[],
  total: 0,
  unread: 0,
  page: 1,
  pageSize: 20,
  loading: false,
  loaded: false,
  error: '',
})

async function load(options: { page?: number; pageSize?: number; unreadOnly?: boolean } = {}) {
  state.loading = true
  state.error = ''
  try {
    const page = options.page ?? state.page
    const pageSize = options.pageSize ?? state.pageSize
    const raw = await notificationsApi.list({
      page,
      page_size: pageSize,
      unread_only: options.unreadOnly ?? false,
    })
    const normalized = normalizePaged<NotificationItem>(raw, { page, pageSize })
    state.items = normalized.items
    state.total = normalized.total
    state.unread = normalized.unreadCount ?? state.unread
    state.page = normalized.page
    state.pageSize = normalized.pageSize
    state.loaded = true
    return normalized
  } catch (cause) {
    state.error = cause instanceof Error ? cause.message : '通知加载失败'
    return null
  } finally {
    state.loading = false
  }
}

async function refreshUnread(): Promise<number> {
  try {
    const result = await notificationsApi.unreadCount()
    state.unread = result.count
    return result.count
  } catch {
    return state.unread
  }
}

async function markRead(id: number): Promise<boolean> {
  const item = state.items.find((row) => row.id === id)
  if (item?.is_read) return true
  try {
    await notificationsApi.read(id)
    if (item) {
      item.is_read = true
      item.read_at = new Date().toISOString()
    }
    state.unread = Math.max(0, state.unread - 1)
    return true
  } catch {
    return false
  }
}

async function markAllRead(): Promise<boolean> {
  try {
    await notificationsApi.readAll()
    for (const item of state.items) {
      item.is_read = true
      item.read_at = item.read_at ?? new Date().toISOString()
    }
    state.unread = 0
    return true
  } catch {
    return false
  }
}

function reset(): void {
  state.items = []
  state.total = 0
  state.unread = 0
  state.page = 1
  state.pageSize = 20
  state.loading = false
  state.loaded = false
  state.error = ''
}

if (typeof window !== 'undefined') {
  window.addEventListener(SESSION_CLEARED_EVENT, reset)
}

export const notificationStore = {
  state,
  items: computed(() => state.items),
  unread: computed(() => state.unread),
  hasUnread: computed(() => state.unread > 0),
  load,
  refreshUnread,
  markRead,
  markAllRead,
  reset,
}
