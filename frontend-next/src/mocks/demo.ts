import type { ActivityDay, AuthUser, MyClassItem, PaperItem, StudentWorkbench } from '@/api/types'

/** 所有 DEMO 数据集中在此；真实接口不足时按块降级，并在界面标注。 */

export const DEMO_USER: AuthUser = {
  id: 20260107,
  role: 'student',
  name: '郑建翔',
  email: 'demo.stu2007@example.com',
  class_id: 96,
  class_code: 'C26A79',
  student_no: '20260107',
  class_name: '计算机网络演示班',
  xp_total: 1280,
  level: 4,
}

export const DEMO_COURSE: MyClassItem = {
  enrollment_id: 1,
  class_id: 96,
  class_code: 'C26A79',
  class_name: '计算机网络演示班',
  course_name: '计算机网络',
  teacher_name: '王老师',
  roster_no: '20260107',
  status: 1,
  is_active: true,
}

function dayKey(offset: number): string {
  const date = new Date()
  date.setDate(date.getDate() + offset)
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(
    date.getDate(),
  ).padStart(2, '0')}`
}

function daysAgoIso(offset: number): string {
  const date = new Date()
  date.setDate(date.getDate() - offset)
  date.setHours(20, 30, 0, 0)
  return date.toISOString()
}

function todayAt(hour: number): string {
  const date = new Date()
  date.setHours(hour, 0, 0, 0)
  return date.toISOString()
}

function tomorrowAt(hour: number): string {
  const date = new Date()
  date.setDate(date.getDate() + 1)
  date.setHours(hour, 59, 0, 0)
  return date.toISOString()
}

/**
 * 近 12 周（84 天）的练习节奏。
 * 最后 14 天的数值是手工排的，保证与工作台的连续 6 天、最近成绩能对上；
 * 更早的 70 天用确定性的日期种子生成，避免每次刷新热力图都在跳。
 */
const ACTIVITY_TAIL = [1, 0, 4, 3, 6, 1, 0, 0, 7, 2, 4, 1, 8, 3]

export const DEMO_ACTIVITY: ActivityDay[] = Array.from({ length: 84 }, (_, index) => {
  const offset = index - 83
  if (offset >= -13) {
    return { date: dayKey(offset), answers: ACTIVITY_TAIL[offset + 13] }
  }

  const date = new Date()
  date.setDate(date.getDate() + offset)
  const weekday = date.getDay()
  const seed = Math.abs(offset) * 7 + date.getDate() + date.getMonth() * 3

  let answers = 0
  if (weekday === 0) answers = seed % 5 === 0 ? 2 : 0
  else if (seed % 9 >= 3) answers = (seed % 7) + 1

  return { date: dayKey(offset), answers }
})

export const DEMO_WORKBENCH: StudentWorkbench = {
  student: {
    id: 20260107,
    name: '郑建翔',
    class_id: 96,
    xp_total: 1280,
    streak_days: 6,
  },
  level: {
    level: 4,
    title: '抽枝',
    min_xp: 960,
    next_level: 5,
    next_min_xp: 1600,
    xp_to_next: 320,
    progress_pct: 68,
  },
  xp_total: 1280,
  streak_days: 6,
  today_xp: 40,
  pending: [
    {
      id: 1,
      title: 'TCP/IP 随堂练习',
      kind: 'practice',
      mode: 'fixed',
      status: 'published',
      question_count: 20,
      total_score: 100,
      duration_minutes: 30,
      published_at: daysAgoIso(1),
      due_at: todayAt(22),
      created_at: daysAgoIso(1),
      expired: false,
    },
    {
      id: 2,
      title: '第三次作业 · 传输层与拥塞控制',
      kind: 'homework',
      mode: 'fixed',
      status: 'published',
      question_count: 8,
      total_score: 50,
      duration_minutes: 25,
      published_at: daysAgoIso(1),
      due_at: tomorrowAt(23),
      created_at: daysAgoIso(1),
      expired: false,
    },
  ],
  expired: [],
  recent: [
    {
      attempt_id: 11,
      paper_id: 3,
      paper_title: '第二次作业 · 网络层',
      kind: 'homework',
      total_score: 86,
      full_score: 100,
      status: 'graded',
      needs_review: false,
      submitted_at: daysAgoIso(2),
    },
    {
      attempt_id: 12,
      paper_id: 4,
      paper_title: '第一次作业 · 计算机网络概论',
      kind: 'homework',
      total_score: 78,
      full_score: 100,
      status: 'graded',
      needs_review: false,
      submitted_at: daysAgoIso(5),
    },
    {
      attempt_id: 13,
      paper_id: 5,
      paper_title: '随堂练习 · OSI 与封装',
      kind: 'practice',
      total_score: 64,
      full_score: 100,
      status: 'graded',
      needs_review: false,
      submitted_at: daysAgoIso(8),
    },
  ],
  activity: DEMO_ACTIVITY,
}

export const DEMO_ASSIGNMENTS: (PaperItem & { score?: number; attempts?: number })[] = [
  {
    id: 1,
    class_id: 96,
    title: 'TCP/IP 随堂练习',
    mode: 'fixed',
    kind: 'practice',
    blank_mode: 'smart',
    shuffle: false,
    status: 'published',
    question_count: 20,
    total_score: 100,
    duration_minutes: 30,
    published_at: daysAgoIso(1),
    due_at: todayAt(22),
    due_at_utc: todayAt(22),
    expired: false,
    created_at: daysAgoIso(1),
    my_attempt_status: null,
  },
  {
    id: 2,
    class_id: 96,
    title: '第三次作业 · 传输层与拥塞控制',
    mode: 'fixed',
    kind: 'homework',
    blank_mode: 'smart',
    shuffle: false,
    status: 'published',
    question_count: 8,
    total_score: 50,
    duration_minutes: 25,
    published_at: daysAgoIso(1),
    due_at: tomorrowAt(23),
    due_at_utc: tomorrowAt(23),
    expired: false,
    created_at: daysAgoIso(1),
    my_attempt_status: null,
  },
  {
    id: 6,
    class_id: 96,
    title: '实验二 · 抓包与协议分析',
    mode: 'fixed',
    kind: 'homework',
    blank_mode: 'smart',
    shuffle: false,
    status: 'published',
    question_count: 5,
    total_score: 20,
    duration_minutes: 40,
    published_at: daysAgoIso(4),
    due_at: daysAgoIso(-3),
    due_at_utc: daysAgoIso(-3),
    expired: false,
    created_at: daysAgoIso(4),
    my_attempt_status: null,
  },
  {
    id: 3,
    class_id: 96,
    title: '第二次作业 · 网络层',
    mode: 'fixed',
    kind: 'homework',
    blank_mode: 'smart',
    shuffle: false,
    status: 'published',
    question_count: 10,
    total_score: 100,
    duration_minutes: 40,
    published_at: daysAgoIso(9),
    due_at: daysAgoIso(3),
    due_at_utc: daysAgoIso(3),
    expired: true,
    created_at: daysAgoIso(9),
    my_attempt_status: 'graded',
    score: 86,
  },
  {
    id: 4,
    class_id: 96,
    title: '第一次作业 · 计算机网络概论',
    mode: 'fixed',
    kind: 'homework',
    blank_mode: 'smart',
    shuffle: false,
    status: 'published',
    question_count: 10,
    total_score: 100,
    duration_minutes: 30,
    published_at: daysAgoIso(12),
    due_at: daysAgoIso(7),
    due_at_utc: daysAgoIso(7),
    expired: true,
    created_at: daysAgoIso(12),
    my_attempt_status: 'graded',
    score: 78,
  },
  {
    id: 5,
    class_id: 96,
    title: '随堂练习 · OSI 与封装',
    mode: 'fixed',
    kind: 'practice',
    blank_mode: 'smart',
    shuffle: false,
    status: 'published',
    question_count: 12,
    total_score: 100,
    duration_minutes: 20,
    published_at: daysAgoIso(10),
    due_at: daysAgoIso(9),
    due_at_utc: daysAgoIso(9),
    expired: true,
    created_at: daysAgoIso(10),
    my_attempt_status: 'graded',
    score: 64,
  },
]

export const DEMO_WEAKNESS = [
  { tag: 'TCP 三次握手与四次挥手', rate: 42 },
  { tag: 'TCP 拥塞控制', rate: 58 },
  { tag: 'OSI 七层模型', rate: 74 },
  { tag: '子网划分与 CIDR', rate: 81 },
]
