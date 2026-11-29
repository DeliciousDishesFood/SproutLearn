/** 全站格式化：时间、题型、答案、得分率。页面不各写一套。 */

export function parseTime(value?: string | null): Date | null {
  if (!value) return null
  // 后端返回 "2026-11-29 21:37:19"（本地时间）或 ISO；补 T 让 Safari 也能解析。
  const normalized = value.includes('T') ? value : value.replace(' ', 'T')
  const date = new Date(normalized)
  return Number.isNaN(date.getTime()) ? null : date
}

export function formatDateTime(value?: string | null): string {
  const date = parseTime(value)
  if (!date) return '—'
  return `${date.getMonth() + 1} 月 ${date.getDate()} 日 ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export function formatDate(value?: string | null): string {
  const date = parseTime(value)
  if (!date) return '—'
  return `${date.getMonth() + 1} 月 ${date.getDate()} 日`
}

export function formatShort(value?: string | null): string {
  const date = parseTime(value)
  if (!date) return '—'
  return `${date.getMonth() + 1}/${date.getDate()}`
}

export function formatClock(value?: string | null): string {
  const date = parseTime(value)
  if (!date) return '—'
  return `${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export function pad(value: number): string {
  return String(value).padStart(2, '0')
}

/** 秒 → mm:ss；超过 1 小时用 h:mm:ss。 */
export function formatDuration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || Number.isNaN(seconds)) return '—'
  const total = Math.max(0, Math.floor(seconds))
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const secs = total % 60
  if (hours > 0) return `${hours}:${pad(minutes)}:${pad(secs)}`
  return `${pad(minutes)}:${pad(secs)}`
}

/** 截止时间的人话：已截止 / 还剩 3 小时 / 11 月 30 日 23:00。 */
export function dueText(value?: string | null): string {
  const date = parseTime(value)
  if (!date) return '不限时'
  const diff = date.getTime() - Date.now()
  if (diff <= 0) return '已截止'
  const minutes = Math.round(diff / 60000)
  if (minutes < 60) return `还剩 ${minutes} 分钟`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `还剩 ${hours} 小时`
  const days = Math.round(hours / 24)
  if (days <= 7) return `还剩 ${days} 天`
  return formatDateTime(value)
}

export function dueUrgent(value?: string | null): boolean {
  const date = parseTime(value)
  if (!date) return false
  const diff = date.getTime() - Date.now()
  return diff > 0 && diff < 12 * 3600 * 1000
}

export function rateOf(total: number, full: number): number {
  if (!full || full <= 0) return 0
  return Math.round((total / full) * 100)
}

/* ---------- 题型 / 状态 ---------- */

export function questionTypeLabel(type?: string | null): string {
  switch ((type ?? '').toLowerCase()) {
    case 'single':
      return '单选'
    case 'multiple':
      return '多选'
    case 'judge':
      return '判断'
    case 'blank':
      return '填空'
    default:
      return type || '题目'
  }
}

export function paperKindLabel(kind?: string | null): string {
  switch (kind) {
    case 'homework':
      return '作业'
    case 'exam':
      return '测验'
    case 'practice':
      return '练习'
    default:
      return '试卷'
  }
}

export function paperStatusLabel(status?: string | null): string {
  switch (status) {
    case 'draft':
      return '草稿'
    case 'published':
      return '已发布'
    case 'closed':
      return '已收卷'
    case 'withdrawn':
      return '已撤回'
    default:
      return status || '未知'
  }
}

export function attemptStatusLabel(status?: string | null): string {
  switch (status) {
    case 'doing':
      return '作答中'
    case 'submitted':
      return '已提交'
    case 'graded':
      return '已批改'
    default:
      return status || '—'
  }
}

export function difficultyLabel(value?: string | null): string {
  switch (value) {
    case 'easy':
      return '简单'
    case 'medium':
      return '中等'
    case 'hard':
      return '困难'
    default:
      return ''
  }
}

/* ---------- 答案 ---------- */

export function formatAnswer(value: unknown, type?: string | null): string {
  if (value === null || value === undefined || value === '') {
    return type === 'blank' ? '（空）' : '未作答'
  }
  if (type === 'judge' && typeof value === 'boolean') return value ? '正确' : '错误'
  if (Array.isArray(value)) {
    if (!value.length) return '未作答'
    return value.map((item) => String(item)).join('、')
  }
  if (typeof value === 'boolean') return value ? '正确' : '错误'
  if (typeof value === 'object') {
    const record = value as Record<string, unknown>
    if (typeof record.text === 'string') return record.text
    try {
      return JSON.stringify(value)
    } catch {
      return String(value)
    }
  }
  return String(value)
}

export function isAnswered(value: unknown): boolean {
  if (Array.isArray(value)) return value.some((item) => String(item ?? '').trim() !== '')
  if (typeof value === 'string') return value.trim() !== ''
  return value !== null && value !== undefined
}

/** 把标准答案 / 学生答案统一成可比较的字符串键数组。 */
export function answerKeys(value: unknown): string[] {
  if (Array.isArray(value)) return value.map((item) => String(item)).filter(Boolean)
  if (value === null || value === undefined || value === '') return []
  return [String(value)]
}

/** 多选无序比较；判断、填空、单选同样适用。 */
export function sameAnswer(left: unknown, right: unknown): boolean {
  const a = [...answerKeys(left)].sort()
  const b = [...answerKeys(right)].sort()
  return a.length === b.length && a.every((item, index) => item === b[index])
}

export interface AnswerOptionState {
  /** 该选项是标准答案。 */
  correct: boolean
  /** 学生选中了该选项。 */
  picked: boolean
  /** 学生选中但不是标准答案。 */
  wrong: boolean
}

export function optionState(standard: unknown, picked: unknown, key: string): AnswerOptionState {
  const correct = answerKeys(standard).includes(key)
  const chosen = answerKeys(picked).includes(key)
  return { correct, picked: chosen, wrong: chosen && !correct }
}
