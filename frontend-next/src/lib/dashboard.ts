/** 工作台新增面板共用的轻量类型。 */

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
  date: string
  label: string
  kind: 'due' | 'practice'
}
