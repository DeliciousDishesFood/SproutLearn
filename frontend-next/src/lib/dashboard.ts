/** 工作台新增面板共用的轻量类型与日期工具。 */

export interface TodoItem {
  id: string
  title: string
  meta: string
  tag: string
  tone: 'focus' | 'normal' | 'suggest'
  href?: string
  demo?: boolean
}

export interface CalendarEvent {
  id?: string
  date: string
  label: string
  kind: 'due' | 'practice'
  meta?: string
}

/** 本地日期键（YYYY-MM-DD），用于日历、待办与活动数据对齐。 */
export function dateKey(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(
    date.getDate(),
  ).padStart(2, '0')}`
}

export function startOfToday(): Date {
  const date = new Date()
  date.setHours(0, 0, 0, 0)
  return date
}

export function dayOffset(iso: string | null | undefined): number {
  if (!iso) return 0
  const target = new Date(iso)
  if (Number.isNaN(target.getTime())) return 0
  target.setHours(0, 0, 0, 0)
  return Math.round((target.getTime() - startOfToday().getTime()) / 86400000)
}

export function dueClock(iso?: string | null): string {
  if (!iso) return '不限时'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '不限时'
  return `${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
}

export function dueLabel(iso?: string | null): string {
  if (!iso) return '不限时'
  const offset = dayOffset(iso)
  if (offset < 0) return `已过 ${-offset} 天`
  if (offset === 0) return `今天 ${dueClock(iso)} 截止`
  if (offset === 1) return `明天 ${dueClock(iso)} 截止`
  const date = new Date(iso)
  return `${date.getMonth() + 1}/${date.getDate()} ${dueClock(iso)} 截止`
}

export function remainingLabel(iso?: string | null): string {
  if (!iso) return '自定节奏'
  const diff = new Date(iso).getTime() - Date.now()
  if (Number.isNaN(diff)) return '自定节奏'
  if (diff <= 0) return '已截止'
  const hours = Math.floor(diff / 3600000)
  const minutes = Math.floor((diff % 3600000) / 60000)
  if (hours >= 24) {
    const days = Math.floor(hours / 24)
    return `${days} 天 ${hours % 24} 小时`
  }
  return `${hours} 小时 ${minutes} 分`
}
