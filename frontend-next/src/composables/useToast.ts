import { readonly, shallowReactive } from 'vue'

export type ToastTone = 'success' | 'error' | 'info' | 'warning'

export interface ToastItem {
  id: string
  tone: ToastTone
  title: string
  description?: string
  duration: number
}

export interface ToastInput {
  tone?: ToastTone
  title: string
  description?: string
  /** 0 表示不自动关闭。 */
  duration?: number
}

const DEFAULT_DURATION: Record<ToastTone, number> = {
  success: 3600,
  info: 4000,
  warning: 5200,
  error: 6000,
}

const MAX_VISIBLE = 4
const items = shallowReactive<ToastItem[]>([])
const timers = new Map<string, ReturnType<typeof setTimeout>>()
let counter = 0

function nextId(): string {
  counter += 1
  const random =
    typeof crypto !== 'undefined' && 'randomUUID' in crypto
      ? crypto.randomUUID()
      : `${Date.now()}-${counter}`
  return `toast-${random}`
}

function clearTimer(id: string): void {
  const timer = timers.get(id)
  if (timer) {
    clearTimeout(timer)
    timers.delete(id)
  }
}

export function dismissToast(id: string): void {
  clearTimer(id)
  const index = items.findIndex((item) => item.id === id)
  if (index >= 0) items.splice(index, 1)
}

export function clearToasts(): void {
  for (const timer of timers.values()) clearTimeout(timer)
  timers.clear()
  items.splice(0, items.length)
}

export function pushToast(input: ToastInput | string): string {
  const payload: ToastInput = typeof input === 'string' ? { title: input } : input
  const tone = payload.tone ?? 'info'
  const id = nextId()
  const duration = payload.duration ?? DEFAULT_DURATION[tone]

  items.push({
    id,
    tone,
    title: payload.title,
    description: payload.description,
    duration,
  })

  while (items.length > MAX_VISIBLE) {
    dismissToast(items[0].id)
  }

  if (duration > 0) {
    timers.set(
      id,
      setTimeout(() => {
        dismissToast(id)
      }, duration),
    )
  }
  return id
}

export const toast = {
  items: readonly(items),
  push: pushToast,
  dismiss: dismissToast,
  clear: clearToasts,
  success: (title: string, description?: string, duration?: number) =>
    pushToast({ tone: 'success', title, description, duration }),
  error: (title: string, description?: string, duration?: number) =>
    pushToast({ tone: 'error', title, description, duration }),
  info: (title: string, description?: string, duration?: number) =>
    pushToast({ tone: 'info', title, description, duration }),
  warning: (title: string, description?: string, duration?: number) =>
    pushToast({ tone: 'warning', title, description, duration }),
}

export function useToast() {
  return toast
}
