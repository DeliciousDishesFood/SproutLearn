import { computed, ref, shallowRef } from 'vue'

/**
 * 分页/列表四形态（总览 §0.6 + 裁决 §三-2）：
 * A `{total,page,page_size,list}`         —— 标准分页
 * B `{...,list,items,unread_count}`        —— /notifications，list 与 items 双写
 * C `{list}`                               —— /me/classes、/ai-keys、/ai-drafts
 * D 裸数组                                  —— /classes/{cid}/banks、/classes/{cid}/growth
 *
 * 双写别名（不得只写通用 res.data.items）：
 * - /notifications:  list === items
 * - /me/workbench:   pending === pending_papers；expired === expired_papers；recent === recent_scores
 * - /me/activity:    items === activity
 */

export type PageShape = 'paged' | 'notifications' | 'list-only' | 'bare-array' | 'unknown'

export interface NormalizedPage<T> {
  items: T[]
  total: number
  page: number
  pageSize: number
  unreadCount: number | null
  shape: PageShape
  /** 仅记录结构判断，不参与渲染。 */
  aliases: Record<string, boolean>
}

export interface AliasPair {
  primary: string
  alias: string
}

export const WORKBENCH_ALIASES: readonly AliasPair[] = [
  { primary: 'pending', alias: 'pending_papers' },
  { primary: 'expired', alias: 'expired_papers' },
  { primary: 'recent', alias: 'recent_scores' },
]

export const ACTIVITY_ALIASES: readonly AliasPair[] = [{ primary: 'items', alias: 'activity' }]

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function asNumber(value: unknown, fallback: number): number {
  return typeof value === 'number' && Number.isFinite(value) ? value : fallback
}

export function sameArray(a: readonly unknown[], b: readonly unknown[]): boolean {
  if (a === b) return true
  if (a.length !== b.length) return false
  try {
    return JSON.stringify(a) === JSON.stringify(b)
  } catch {
    return false
  }
}

/** 双写字段优先取主键；主键缺失时回退别名。 */
export function readArray<T>(
  source: Record<string, unknown> | null | undefined,
  key: string,
  alias?: string,
): T[] {
  if (!source) return []
  const primary = source[key]
  if (Array.isArray(primary)) return primary as T[]
  if (alias) {
    const fallback = source[alias]
    if (Array.isArray(fallback)) return fallback as T[]
  }
  return []
}

export interface AliasInspection {
  primary: string
  alias: string
  primaryCount: number
  aliasCount: number
  equal: boolean
}

export function inspectAliases(
  source: Record<string, unknown> | null | undefined,
  pairs: readonly AliasPair[],
): AliasInspection[] {
  if (!source) return []
  return pairs.map(({ primary, alias }) => {
    const a = Array.isArray(source[primary]) ? (source[primary] as unknown[]) : []
    const b = Array.isArray(source[alias]) ? (source[alias] as unknown[]) : []
    return {
      primary,
      alias,
      primaryCount: a.length,
      aliasCount: b.length,
      equal: sameArray(a, b),
    }
  })
}

export function normalizePaged<T>(
  raw: unknown,
  defaults: { page?: number; pageSize?: number } = {},
): NormalizedPage<T> {
  const fallbackPage = defaults.page ?? 1
  const fallbackSize = defaults.pageSize ?? 20

  // 形态 D：裸数组。
  if (Array.isArray(raw)) {
    return {
      items: raw as T[],
      total: raw.length,
      page: 1,
      pageSize: raw.length || fallbackSize,
      unreadCount: null,
      shape: 'bare-array',
      aliases: {},
    }
  }

  if (!isRecord(raw)) {
    return {
      items: [],
      total: 0,
      page: fallbackPage,
      pageSize: fallbackSize,
      unreadCount: null,
      shape: 'unknown',
      aliases: {},
    }
  }

  const list = Array.isArray(raw.list) ? (raw.list as T[]) : null
  const items = Array.isArray(raw.items) ? (raw.items as T[]) : null
  const source = list ?? items ?? []
  const hasTotal = typeof raw.total === 'number'
  const hasItemsAlias = Array.isArray(raw.list) && Array.isArray(raw.items)
  const shape: PageShape = hasItemsAlias
    ? 'notifications'
    : hasTotal
      ? 'paged'
      : list || items
        ? 'list-only'
        : 'unknown'

  return {
    items: source,
    total: hasTotal ? asNumber(raw.total, source.length) : source.length,
    page: asNumber(raw.page, fallbackPage),
    pageSize: asNumber(raw.page_size ?? raw.pageSize, fallbackSize),
    unreadCount: typeof raw.unread_count === 'number' ? raw.unread_count : null,
    shape,
    aliases:
      hasItemsAlias && list && items
        ? { 'list===items': sameArray(list, items) }
        : {},
  }
}

export interface PaginationQuery {
  page: number
  page_size: number
}

export interface UsePaginationOptions<T> {
  page?: number
  pageSize?: number
  immediate?: boolean
  fetcher: (query: PaginationQuery) => Promise<unknown>
  mapItem?: (raw: unknown) => T
}

export function usePagination<T>(options: UsePaginationOptions<T>) {
  const page = ref(options.page ?? 1)
  const pageSize = ref(options.pageSize ?? 20)
  const items = shallowRef<T[]>([])
  const total = ref(0)
  const unreadCount = ref<number | null>(null)
  const shape = ref<PageShape>('unknown')
  const aliases = ref<Record<string, boolean>>({})
  const loading = ref(false)
  const loaded = ref(false)
  const error = ref('')

  const hasPrev = computed(() => page.value > 1)
  const hasNext = computed(() => total.value > page.value * pageSize.value)
  const pageCount = computed(() => Math.max(1, Math.ceil(total.value / pageSize.value)))

  /** 把任意形态的原始响应灌进分页状态；也供自测直接调用。 */
  function apply(raw: unknown): NormalizedPage<T> {
    const normalized = normalizePaged<T>(raw, { page: page.value, pageSize: pageSize.value })
    const mapped = options.mapItem ? normalized.items.map(options.mapItem) : normalized.items
    items.value = mapped
    total.value = normalized.total
    unreadCount.value = normalized.unreadCount
    shape.value = normalized.shape
    aliases.value = normalized.aliases
    loaded.value = true
    return { ...normalized, items: mapped }
  }

  async function load(target = page.value): Promise<void> {
    if (loading.value) return
    loading.value = true
    error.value = ''
    try {
      const raw = await options.fetcher({ page: target, page_size: pageSize.value })
      page.value = target
      apply(raw)
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : '加载失败，请稍后重试'
    } finally {
      loading.value = false
    }
  }

  function setPage(next: number): void {
    const target = Math.max(1, Math.floor(next))
    if (target === page.value) {
      void load(target)
      return
    }
    page.value = target
    void load(target)
  }

  function setPageSize(next: number): void {
    pageSize.value = Math.max(1, Math.floor(next))
    page.value = 1
    void load(1)
  }

  function next(): void {
    if (hasNext.value) setPage(page.value + 1)
  }

  function prev(): void {
    if (hasPrev.value) setPage(page.value - 1)
  }

  function reset(): void {
    page.value = options.page ?? 1
    pageSize.value = options.pageSize ?? 20
    items.value = []
    total.value = 0
    unreadCount.value = null
    shape.value = 'unknown'
    aliases.value = {}
    loaded.value = false
    error.value = ''
  }

  if (options.immediate !== false) void load()

  return {
    page,
    pageSize,
    items,
    total,
    unreadCount,
    shape,
    aliases,
    loading,
    loaded,
    error,
    hasPrev,
    hasNext,
    pageCount,
    apply,
    load,
    refresh: () => load(page.value),
    setPage,
    setPageSize,
    next,
    prev,
    reset,
  }
}
