import type {
  ActivityDay,
  AuthUser,
  MyClassItem,
  PaperItem,
  StudentWorkbench,
} from '@/api/types'

/**
 * 生产构建替身（VITE_USE_MOCK=false）：
 * `@/lib/demo` 在 build 时被别名到这里，真实演示数据不进入产物。
 * 只保留与现有页面兼容的空结构，真实数据一律来自后端。
 */
export const DEMO_USER: AuthUser = {
  id: 0,
  role: 'student',
  name: '同学',
  class_id: null,
  student_no: null,
  xp_total: 0,
  level: 1,
}

export const DEMO_COURSE: MyClassItem = {
  enrollment_id: 0,
  class_id: 0,
  class_code: null,
  class_name: null,
  course_name: null,
  teacher_name: '',
  roster_no: null,
  status: 0,
  is_active: false,
}

export const DEMO_ACTIVITY: ActivityDay[] = []

export const DEMO_WORKBENCH: StudentWorkbench = {
  student: { id: 0, name: '', class_id: 0, xp_total: 0, streak_days: 0 },
  level: {
    level: 1,
    title: '',
    min_xp: 0,
    next_level: null,
    next_min_xp: null,
    xp_to_next: null,
    progress_pct: 0,
  },
  xp_total: 0,
  streak_days: 0,
  today_xp: 0,
  pending: [],
  expired: [],
  recent: [],
  activity: [],
}

export const DEMO_ASSIGNMENTS: (PaperItem & { score?: number; attempts?: number })[] = []

export const DEMO_WEAKNESS: { tag: string; rate: number }[] = []
