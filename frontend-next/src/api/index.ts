/**
 * API 桶文件：按域拆分后仍保留原有导出名（authApi / classesApi / workbenchApi），
 * 现有页面无需在阶段 0 改动即可继续编译。
 */
export {
  ApiError,
  TOKEN_KEY,
  USER_KEY,
  SESSION_CLEARED_EVENT,
  clearSession,
  http,
  setAuthRedirect,
  unwrap,
} from './client'

export { authApi } from './auth'
export { bindingApi } from './binding'
export { botApi } from './bot'
export { docsApi } from './docs'
export { classesApi } from './classes'
export { papersApi } from './papers'
export { attemptsApi } from './attempts'
export { workbenchApi } from './workbench'
export { notificationsApi } from './notifications'
export { questionsApi } from './questions'
export { reportApi } from './report'
export { knowledgeApi } from './knowledge'
export { assistantApi, buildAssistantStreamBody } from './assistant'
export { aiDraftsApi, aiKeysApi, buildConnectPrompt, fetchMcpTools } from './ai'

export type {
  ActivityDay,
  ActivitySummary,
  AiDraft,
  AiDraftPayload,
  AiDraftQuestion,
  AiDraftStatus,
  AiDraftType,
  AiKey,
  AiKeyCreated,
  AiKeyGrant,
  AiKeyLog,
  AiTool,
  BotConfig,
  AskSproutPayload,
  AskSproutResult,
  AssistantHistoryItem,
  AssistantQuota,
  AssistantStreamBody,
  AssistantStreamInput,
  AttemptDetail,
  AttemptInfo,
  AttemptListItem,
  AttemptResult,
  AuthResult,
  BankQuestion,
  AuthUser,
  CaptchaResult,
  ClassDetail,
  ClassListItem,
  ClassScores,
  ClassStudentRow,
  Difficulty,
  DocDetail,
  DocSummary,
  EmailCodePayload,
  EmailPurpose,
  EnrollPayload,
  EnrollResult,
  EnrollTokenResult,
  GrowthResult,
  ImportCommitResult,
  ImportPreviewResult,
  ImportPreviewRow,
  ImportRowError,
  KnowledgeChunk,
  KnowledgeDoc,
  KnowledgeDocDetail,
  KnowledgeUploadFailure,
  KnowledgeUploadResult,
  KnowledgeUploadSuccess,
  LevelInfo,
  ListOnly,
  LoginPayload,
  MyClassItem,
  NotificationItem,
  NotificationPage,
  Paged,
  PaperCreatePayload,
  PaperDetail,
  PaperItem,
  PaperKind,
  PaperListItem,
  PaperMode,
  PaperUpdatePayload,
  PendingPaper,
  QuestionBank,
  QuestionItem,
  QuestionQuery,
  QuestionUpdatePayload,
  QqBindCode,
  RecentAttempt,
  Role,
  StartAttemptResult,
  StudentWorkbench,
  TeacherAttemptRow,
  TeacherPaperBrief,
  TeacherStudentBrief,
  TeacherWorkbench,
  TodayXp,
  WorkbenchPaper,
  XpConfigItem,
  XpConfigResponse,
} from './types'
