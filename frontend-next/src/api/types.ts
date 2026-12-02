/** 真实接口 DTO。字段以 2026-11-29 curl 实测为准，见 docs-next/接口验证报告.md。 */

export type Role = 'student' | 'teacher'
export type PaperKind = 'homework' | 'practice' | 'exam'
export type PaperMode = 'fixed' | 'random'
export type BlankMode = 'smart' | 'strict'
export type Difficulty = 'easy' | 'medium' | 'hard'
export type EmailPurpose =
  | 'register_student'
  | 'register_teacher'
  | 'reset_password'
  | 'bind_legacy'
  | 'rebind_email'
  | 'rebind_email'
  | 'change_password'
  | 'export_data'

/* ---------- 通用包裹 ---------- */

export interface Paged<T> {
  total: number
  page: number
  page_size: number
  list: T[]
}

/** 形态 C：只有 list，没有 total（/me/classes、/ai-keys、/ai-drafts）。 */
export interface ListOnly<T> {
  list: T[]
}

/* ---------- 认证 ---------- */

export interface AuthUser {
  id: number
  role: Role
  name: string
  email?: string | null
  email_verified?: boolean
  must_bind_email?: boolean
  must_change_password?: boolean
  class_id?: number | null
  class_code?: string | null
  class_name?: string | null
  student_no?: string | null
  classes_count?: number
  level?: number
  xp_total?: number
  qq_bound?: boolean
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

/** 实测登录返回 `token`（不是总览早期的 access_token）。 */
export interface AuthResult {
  token: string
  role?: Role
  must_change_password?: boolean
  must_bind_email?: boolean
  user: AuthUser
}

/** API-17：8 位一次性 QQ 绑定码，10 分钟有效。 */
export interface QqBindCode {
  code: string
  expires_in: number
  expires_at?: string
}

/** 文档中心：清单按当前角色过滤。 */
export interface DocSummary {
  slug: string
  title: string
  summary: string
  updated_at?: string | null
}

export interface DocDetail extends DocSummary {
  content: string
  markdown?: string
}

export interface RegisterStudentPayload {
  email: string
  name: string
  password: string
  captcha_id: string
  captcha_code: string
  email_code: string
}

export interface RegisterTeacherPayload extends RegisterStudentPayload {
  phone?: string | null
}

/** 真实 schema 还要求图形验证码；总览早期写的只有 email+purpose 不完整。 */
export interface EmailCodePayload {
  email: string
  purpose: EmailPurpose
  captcha_id: string
  captcha_code: string
}

export interface BindEmailPayload {
  email: string
  password: string
  captcha_id: string
  captcha_code: string
  email_code: string
}

export interface RebindEmailPayload {
  new_email: string
  password: string
  captcha_id: string
  captcha_code: string
  email_code: string
}

export interface ResetPasswordPayload {
  email: string
  new_password: string
  captcha_id: string
  captcha_code: string
  email_code: string
}

export interface ChangePasswordPayload {
  current_password: string
  new_password: string
  email_code?: string
}

/* ---------- AI Key / AI 草稿（M2 / M3） ---------- */

export interface AiKeyGrant {
  class_id: number
  allow_draft: boolean
}

export interface AiKey {
  id: number
  key_prefix: string
  label: string
  scopes: string[]
  status: number
  last_used_at: string | null
  expires_at: string
}

export interface AiKeyCreated {
  id: number
  key_prefix: string
  key: string
  scopes: string[]
}

export interface AiKeyLog {
  id: number
  entry: string
  tool_name: string
  status: string
  error_code: number | null
  confirm_result: string | null
  degraded: boolean
  elapsed_ms: number | null
  scope_snapshot: string | null
  created_at: string
}

export interface AiTool {
  name: string
  description: string
  inputSchema?: {
    properties?: Record<string, unknown>
    required?: string[]
  }
}

export type AiDraftType = 'import_questions' | 'create_paper' | 'publish_paper'
export type AiDraftStatus = 'pending' | 'confirmed' | 'rejected' | 'expired' | 'failed'

export interface AiDraftQuestion {
  type: string
  stem: string
  options?: Array<Record<string, unknown>> | null
  answer: unknown
  score?: number
}

/** 三种草稿的 payload 字段并集；按 draft_type 取用。 */
export interface AiDraftPayload {
  class_id: number
  questions?: AiDraftQuestion[]
  title?: string
  question_ids?: number[]
  paper_id?: number
  due_at?: string | null
}

export interface AiDraft {
  id: number
  draft_type: AiDraftType
  class_id: number
  payload: AiDraftPayload
  preview_text: string
  status: AiDraftStatus
  source: string
  created_at: string
  expires_at: string
  decided_at: string | null
  error_message: string | null
}

export interface AiDraftConfirmResult {
  already: boolean
  draft_id: number
  status: AiDraftStatus
}

/* ---------- 班级机器人 / 经验规则 ---------- */

export interface BotConfig {
  class_id: number
  app_id: string | null
  callback_url: string | null
  enabled: boolean
  group_openid: string | null
  teacher_openid: string | null
  teacher_bound_at: string | null
  binding_enabled: boolean
  notify_assignment: boolean
  notify_due_soon: boolean
  mention_missing: boolean
  allow_query_assignments: boolean
  allow_query_scores: boolean
  bot_chat_mode: string
  bot_chat_enabled: boolean
  bot_chat_max_chars: number
  last_check_at: string | null
  last_check_status: string
  secret_managed_by_env: boolean
  gateway_status?: {
    status: string
    since: number | null
    close_code: number | string | null
  }
}

/** PUT bot-config 只提交可修改字段；AppID/Secret/回调/群 openid 不提交。 */
export interface BotConfigUpdatePayload {
  enabled: boolean
  binding_enabled: boolean
  notify_assignment: boolean
  notify_due_soon: boolean
  mention_missing: boolean
  allow_query_assignments: boolean
  allow_query_scores: boolean
  bot_chat_mode: 'strict' | 'balanced' | 'free'
  bot_chat_enabled: boolean
  bot_chat_max_chars: number
}

export interface BotTestResult {
  ok: boolean
  message: string
  gateway_status?: BotConfig['gateway_status']
  expires_in: number | null
  last_check_at: string | null
  last_check_status: string
  group_bound: boolean
  group_openid_tail: string | null
  active_message_status: string
  reason: string | null
  active_message_hint: string
  last_notice: {
    status: string
    reason: string | null
    error_code: string | number | null
    error_message: string | null
    attempt_count: number
    last_attempt_at: string | null
    sent_at: string | null
  } | null
}

export interface BotGroupCodeResult {
  code: string
  expires_in: number
  expires_at: string
}

export interface XpConfigItem {
  code: string
  name: string
  base_xp: number
  enabled: boolean
  overridden: boolean
}

export interface XpConfigResponse {
  class_id: number
  items: XpConfigItem[]
}

/* ---------- 班级 / 选课 ---------- */

export interface ClassListItem {
  id: number
  class_code: string
  class_name: string
  course_name: string
  student_count: number
  doc_count: number
  status: number
  created_at: string
}

export interface MyClassItem {
  enrollment_id: number
  class_id: number
  class_code: string | null
  class_name: string | null
  course_name: string | null
  teacher_name: string
  roster_no: string | null
  status: number
  is_active: boolean
}

export interface ClassDetail {
  id: number
  class_code: string
  class_name: string
  course_name: string
  teacher_name?: string
  student_count?: number
  doc_count?: number
  paper_count?: number
  invite_code?: string | null
  status: number
  created_at?: string
}

export interface ClassStudentRow {
  id: number
  enrollment_id: number
  student_no: string | null
  name: string
  level: number
  xp_total: number
  status: number
  must_change_password: boolean
  qq_bound: boolean
  created_at: string
  joined_at: string | null
  last_login_at: string | null
}

export interface ClassJoinInfo {
  id: number
  class_code: string
  class_name: string
  course_name: string
}

export interface ActivateClassResult {
  user: AuthUser
  class: ClassJoinInfo
}

/** 实测入班 body 是 `invite_code`（6 位），不是总览写的 class_code。 */
export interface EnrollPayload {
  invite_code: string
  roster_no?: string | null
}

/** 实测 /me/enrollments 与 /me/enrollments/qr 返回 enrollment 包裹，不是扁平字段。 */
export interface EnrollResult {
  enrollment: {
    id: number
    class_id: number
    class_code: string | null
    class_name: string | null
    roster_no: string | null
    status: number
  }
  activated: boolean
  already: boolean
}

export interface QrEnrollPayload {
  token: string
  confirm?: boolean
}

/** 实测字段是 invite_code（不是 code）。 */
export interface InviteCodeResult {
  invite_code: string
  status?: number
  expires_at?: string | null
  created_at?: string | null
}

export interface EnrollTokenResult {
  token: string
  join_url: string
  qr_svg: string
  expires_at: string
}

export interface ClassScores {
  class_id: number
  submitted_count: number
  average_rate: number
}

/* ---------- 题库 ---------- */

export interface QuestionBank {
  id: number
  class_id: number
  name: string
  description: string | null
  question_count: number
  created_at: string
  updated_at: string
}

/** 教师题库列表行：带答案与解析（学生不可见）。 */
export interface BankQuestion {
  id: number
  class_id: number
  bank_id: number | null
  bank_name: string | null
  type: string
  stem: string
  options: QuestionOption[] | null
  answer: unknown
  analysis: string | null
  knowledge_tag: string | null
  difficulty: Difficulty | null
  status: string
  created_at: string
  updated_at: string
}

export interface QuestionQuery {
  bank_id?: number
  type?: string
  tag?: string
  difficulty?: Difficulty
  status?: string
  keyword?: string
  page?: number
  page_size?: number
}

/** 编辑题目只提交改动字段；被已发布试卷引用时后端仅允许 analysis。 */
export interface QuestionUpdatePayload {
  bank_id?: number | null
  type?: string
  stem?: string
  options?: QuestionOption[] | null
  answer?: unknown
  analysis?: string | null
  knowledge_tag?: string | null
  difficulty?: Difficulty | null
}

/** 导入预览返回的一行；answer/options 形态不统一，渲染必须走 formatAnswer。 */
export interface ImportPreviewRow {
  type?: string | null
  stem?: string | null
  options?: QuestionOption[] | null
  answer?: unknown
  analysis?: string | null
  knowledge_tag?: string | null
  difficulty?: string | null
  status?: string | null
  [key: string]: unknown
}

export interface ImportRowError {
  row?: number
  index?: number
  column?: string
  message: string
}

export interface ImportPreviewResult {
  token: string
  total: number
  valid_count: number
  error_count: number
  errors: ImportRowError[]
  preview: ImportPreviewRow[]
  rows?: ImportPreviewRow[]
  stats?: { total?: number; valid?: number; invalid?: number }
  bank_id?: number | null
  bank_name?: string | null
  suggested_bank_name?: string | null
  mapping?: Record<string, string>
  mapping_meta?: Record<string, unknown>
  unmapped_columns?: string[]
  mode?: string
  engine?: string
  model?: string | null
  degraded?: boolean
  warnings?: string[]
  source_name?: string
  source_chars?: number
  truncated?: boolean
}

export interface ImportCommitResult {
  inserted: number
  question_ids: number[]
}

/* ---------- 知识库 ---------- */

/** status: 1 解析中 / 2 可用 / 3 解析失败。 */
export interface KnowledgeDoc {
  id: number
  title: string
  file_name: string
  file_ext: string | null
  file_size: number
  status: number
  chunk_count: number
  page_count: number | null
  error_message: string | null
  created_at: string
}

export interface KnowledgeDocDetail extends KnowledgeDoc {
  class_id: number
  course_name: string
  error_code: string | null
}

export interface KnowledgeChunk {
  id: number
  chunk_index: number
  doc_name: string
  chapter_title: string | null
  page_no: number | null
  char_count: number
  content: string
}

export interface KnowledgeUploadSuccess {
  file_name: string
  doc_id: number
  status: number
  chunk_count: number
  page_count: number | null
}

export interface KnowledgeUploadFailure {
  file_name: string
  error_code: number
  error_message: string
}

export interface KnowledgeUploadResult {
  total: number
  success_list: KnowledgeUploadSuccess[]
  fail_list: KnowledgeUploadFailure[]
}

/* ---------- 试卷 ---------- */

/**
 * 工作台里的试卷：**没有 due_at_utc**，只有无时区 due_at（裁决 §三-1）。
 * 月历截止日请用 PaperListItem.due_at_utc。
 */
export interface WorkbenchPaper {
  id: number
  title: string
  mode: PaperMode | string
  kind: PaperKind
  status: string
  question_count: number
  total_score: number
  duration_minutes: number
  published_at: string | null
  due_at: string | null
  created_at: string
  expired: boolean
}

/** 兼容现有视图的旧名字。 */
export type PendingPaper = WorkbenchPaper

/** 试卷列表（/classes/{cid}/papers）：同时有 due_at 与 due_at_utc。 */
export interface PaperListItem {
  id: number
  class_id: number
  title: string
  mode: PaperMode | string
  kind: PaperKind
  blank_mode: BlankMode
  duration_minutes: number
  shuffle: boolean
  question_count: number
  total_score: number
  status: string
  published_at: string | null
  due_at: string | null
  due_at_utc: string | null
  expired: boolean
  created_at: string
  my_attempt_status?: string | null
}

/** 教师试卷详情里题目的来源题库。 */
export interface PaperBankRef {
  id: number
  name: string
}

/** 教师单卷详情：题目带标准答案与解析（学生接口不返回）。 */
export interface PaperQuestionItem extends QuestionItem {
  answer?: unknown
  analysis?: string | null
}

/** 教师单卷详情（学生调用会 40301）。 */
export interface PaperDetail extends PaperListItem {
  questions?: PaperQuestionItem[]
  banks?: PaperBankRef[]
}

/** 兼容现有视图的旧名字。 */
export type PaperItem = PaperListItem

export interface PaperCreatePayload {
  title: string
  mode: PaperMode
  kind?: PaperKind
  question_ids?: number[]
  bank_ids?: number[]
  knowledge_tag?: string
  difficulty?: Difficulty
  count?: number
  duration_minutes?: number
  shuffle?: boolean
  blank_mode?: BlankMode
  due_at?: string
}

export interface PaperUpdatePayload {
  title?: string
  duration_minutes?: number
  blank_mode?: BlankMode
  kind?: PaperKind
  due_at?: string
}

/**
 * 实测 POST /papers/{id}/attempts 直接返回作答对象（顶层 `id`），
 * 不是总览写的 `{attempt_id}`；已有作答时原样返回，因此也可当作“恢复”用。
 */
export interface StartAttemptResult {
  id: number
  attempt_id?: number
  status?: string
  paper_id?: number
  questions?: QuestionItem[]
  answers?: Record<string, unknown>
  server_now?: string
  remaining_seconds?: number | null
}

/* ---------- 作答 ---------- */

export interface RecentAttempt {
  attempt_id: number
  paper_id: number
  paper_title: string
  /** /attempts/mine 不返回 kind / needs_review，只保证 /me/workbench 有。 */
  kind?: PaperKind
  total_score: number
  full_score: number
  status: string
  needs_review?: boolean
  submitted_at: string | null
}

/**
 * /attempts/mine 行：不含 kind / needs_review（实测 2026-11-29），一律按可选处理。
 * 教师 /papers/{id}/attempts 行另有学生字段与 needs_review_count。
 */
export interface AttemptListItem extends RecentAttempt {
  id: number
  started_at: string | null
  deadline_at: string | null
  student_id?: number
  student_no?: string | null
  student_name?: string
  needs_review_count?: number
}

export interface TeacherAttemptRow {
  id: number
  attempt_id: number
  student_id: number
  student_no: string | null
  student_name: string
  status: string
  total_score: number
  full_score: number
  needs_review_count: number
  started_at: string | null
  submitted_at: string | null
}

export interface QuestionOption {
  key: string
  text: string
}

export interface QuestionItem {
  id: number
  seq: number
  score: number
  type: string
  stem: string
  options?: QuestionOption[]
  knowledge_tag?: string | null
  difficulty?: Difficulty | null
}

export interface AttemptInfo {
  id: number
  paper_id: number
  class_id: number
  student_id: number
  status: string
  total_score: number
  full_score: number
  started_at: string | null
  deadline_at: string | null
  submitted_at: string | null
}

export interface AttemptDetail {
  attempt: AttemptInfo
  paper: { id: number; title: string; duration_minutes: number; blank_mode?: string; kind?: PaperKind }
  questions: QuestionItem[]
  /** 已保存答案：question_id -> answer。 */
  answers?: Record<string, unknown>
  server_now?: string
  remaining_seconds?: number | null
}

export interface AnswerResultRow {
  id: number
  answer_record_id: number
  question_id: number
  seq: number
  type: string
  stem: string
  options?: QuestionOption[]
  standard_answer?: unknown
  analysis: string | null
  knowledge_tag?: string | null
  difficulty?: Difficulty | null
  full_score: number
  raw_answer?: unknown
  score: number
  is_correct: boolean | null
  engine?: string
  confidence?: number | null
  needs_review: boolean
  detail?: Record<string, unknown>
  comment?: string | null
}

/** 教师复核记录。 */
export interface ReviewRow {
  id: number
  answer_record_id: number
  old_score: number
  new_score: number
  comment: string | null
  created_at: string
}

export interface AttemptResult {
  attempt: AttemptInfo & { late?: boolean; needs_review?: boolean }
  paper: Partial<PaperListItem> & { id: number; title: string }
  answers: AnswerResultRow[]
  reviews?: ReviewRow[]
  grading_ms?: number
}

export interface SaveAnswerPayload {
  answer: unknown
}

export interface AskSproutPayload {
  question_id: number
  selected_text?: string
  message?: string
  history?: { role: 'user' | 'assistant'; content: string }[]
}

export interface AskSproutResult {
  answer: string
  sources: { doc_id: number; doc_name: string }[]
}

export interface ReviewCreatePayload {
  answer_record_id: number
  new_score: number
  comment?: string | null
}

/* ---------- 工作台 / 成长 ---------- */

export interface ActivityDay {
  date: string
  answers: number
  xp?: number
}

export interface ActivitySummary {
  weeks: number
  items: ActivityDay[]
  activity?: ActivityDay[]
}

export interface LevelInfo {
  level: number
  title: string
  min_xp: number
  next_level: number | null
  next_min_xp: number | null
  xp_to_next: number | null
  progress_pct: number
}

export interface TodayXp {
  login_xp: number
  practice_xp: number
  streak_xp: number
  submission_xp: number
  total_xp: number
  cap: number
}

export interface StudentWorkbench {
  student: { id: number; name: string; class_id: number; xp_total: number; streak_days: number }
  level: LevelInfo
  xp_total: number
  streak_days: number
  today_xp: number
  today?: TodayXp
  pending: WorkbenchPaper[]
  pending_papers?: WorkbenchPaper[]
  expired: WorkbenchPaper[]
  expired_papers?: WorkbenchPaper[]
  recent: RecentAttempt[]
  recent_scores?: RecentAttempt[]
  activity: ActivityDay[]
}

export interface GrowthLedgerItem {
  id: number
  source: string
  ref_type: string
  ref_id: number
  xp: number
  note: string
  created_at: string
}

export interface GrowthResult {
  xp_total: number
  level: LevelInfo
  ledger: GrowthLedgerItem[]
}

export interface TeacherPaperBrief {
  id: number
  title: string
  mode: PaperMode | string
  kind: PaperKind
  status: string
  question_count: number
  total_score: number
  duration_minutes: number
  published_at: string | null
  due_at: string | null
  created_at: string
}

export interface TeacherStudentBrief {
  student_id: number
  student_no: string | null
  name: string
  xp_total: number
  level: number
  title: string
}

export interface TeacherWorkbench {
  class_id: number
  pending_review: number
  today_submissions: number
  active_students: number
  average_score: number
  average_score_rate: number
  recent_papers: TeacherPaperBrief[]
  top_students: TeacherStudentBrief[]
  top5: TeacherStudentBrief[]
  activity: { date: string; answers: number; active_students: number }[]
}

/* ---------- 通知 ---------- */

export interface NotificationItem {
  id: number
  recipient_role: Role
  recipient_id: number
  class_id: number | null
  type: string
  title: string
  body: string
  target_path: string
  payload: Record<string, unknown>
  is_read: boolean
  read_at: string | null
  created_at: string
}

/** 形态 B：list 与 items 双写，另有 unread_count。 */
export interface NotificationPage extends Paged<NotificationItem> {
  items: NotificationItem[]
  unread_count: number
}

/* ---------- AI 助手 ---------- */

export interface AssistantQuota {
  role: Role
  date: string
  daily_limit: number
  used: number
  remaining: number
  cooldown_remaining: number
  degraded: boolean
}

export interface AssistantHistoryItem {
  role: 'user' | 'assistant'
  content: string
}

export interface AssistantStreamInput {
  conversationId: string
  message: string
  history?: AssistantHistoryItem[]
  classId?: number
}

/** 学生禁止 class_id；教师必须带 class_id（PRD §6.2 / 裁决 §三-3）。 */
export interface AssistantStreamBody {
  conversation_id: string
  message: string
  history: AssistantHistoryItem[]
  class_id?: number
}
