// 班级接口（契约 §2.2）。
import { api } from './client'
import type {
  ClassCreatePayload,
  ClassCreateResult,
  ClassDetail,
  ClassListItem,
  ClassListQuery,
  ClassStatusResult,
  EnrollTokenResult,
  InviteCodeInfo,
  JoinClassResult,
  Paged,
  ResetInviteCodeResult,
  StudentJoinPayload,
  StudentListItem,
  StudentListQuery,
} from './contract'

export const classesApi = {
  create(payload: ClassCreatePayload): Promise<ClassCreateResult> {
    return api.post<ClassCreateResult>('/classes', payload, { skipGlobalError: true })
  },

  list(query: ClassListQuery = {}): Promise<Paged<ClassListItem>> {
    return api.get<Paged<ClassListItem>>('/classes', {
      params: {
        page: query.page ?? 1,
        page_size: query.page_size ?? 10,
        status: query.status,
      },
    })
  },

  detail(classId: number): Promise<ClassDetail> {
    return api.get<ClassDetail>(`/classes/${classId}`)
  },

  archive(classId: number): Promise<ClassStatusResult> {
    return api.post<ClassStatusResult>(`/classes/${classId}/archive`, undefined, {
      skipGlobalError: true,
    })
  },

  restore(classId: number): Promise<ClassStatusResult> {
    return api.post<ClassStatusResult>(`/classes/${classId}/restore`, undefined, {
      skipGlobalError: true,
    })
  },

  inviteCode(classId: number): Promise<InviteCodeInfo> {
    return api.get<InviteCodeInfo>(`/classes/${classId}/invite-code`)
  },

  resetInviteCode(classId: number): Promise<ResetInviteCodeResult> {
    return api.post<ResetInviteCodeResult>(`/classes/${classId}/invite-code/reset`, undefined, {
      skipGlobalError: true,
    })
  },

  students(classId: number, query: StudentListQuery = {}): Promise<Paged<StudentListItem>> {
    return api.get<Paged<StudentListItem>>(`/classes/${classId}/students`, {
      params: {
        keyword: query.keyword || undefined,
        page: query.page ?? 1,
        page_size: query.page_size ?? 10,
      },
    })
  },

  join(payload: StudentJoinPayload): Promise<JoinClassResult> {
    return api.post<JoinClassResult>('/classes/join', payload, {
      skipGlobalError: true,
      skipAuthRedirect: true,
    })
  },

  /** 教师签发扫码入班令牌（含二维码 SVG；渲染失败时为 null，降级展示 join_url）。 */
  enrollToken(classId: number): Promise<EnrollTokenResult> {
    return api.get<EnrollTokenResult>(`/classes/${classId}/enroll-token`, {
      skipGlobalError: true,
    })
  },
}
