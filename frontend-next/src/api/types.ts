export interface AuthUser {
  id: number
  role: 'student' | 'teacher'
  name: string
  email?: string | null
  class_id?: number
  class_code?: string
  student_no?: string
  class_name?: string
  xp_total?: number
  level?: number
}

export interface LoginPayload {
  email: string
  password: string
  captcha_id: string
  captcha_code: string
}

export interface CaptchaResult {
  captcha_id: string
  svg: string
  expires_in: number
}

export interface AuthResult {
  token: string
  user: AuthUser
}

export interface LevelInfo {
  level: number
  title: string
  next_level: number | null
  next_min_xp: number | null
  xp_to_next: number | null
  progress_pct: number
}

export interface ActivityDay {
  date: string
  answers: number
  xp?: number
}

export interface PendingPaper {
  id: number
  title: string
  kind: 'homework' | 'practice' | 'exam'
  question_count: number
  total_score: number
  duration_minutes: number
  due_at?: string | null
}

export interface RecentAttempt {
  attempt_id: number
  paper_id: number
  paper_title: string
  kind: 'homework' | 'practice' | 'exam'
  total_score: number
  full_score: number
  submitted_at: string | null
}

export interface StudentWorkbench {
  student: { id: number; name: string; class_id: number; xp_total: number; streak_days: number }
  level: LevelInfo
  xp_total: number
  streak_days: number
  today_xp: number
  pending: PendingPaper[]
  recent: RecentAttempt[]
  activity: ActivityDay[]
}

export interface MyClassItem {
  enrollment_id: number
  class_id: number
  class_code: string | null
  class_name: string | null
  course_name: string | null
  teacher_name: string
  roster_no: string | null
  is_active: boolean
}

export interface PaperItem extends PendingPaper {
  status: string
  due_at: string | null
  created_at: string
  my_attempt_status?: string | null
}

export interface Paged<T> {
  list: T[]
  total?: number
}
