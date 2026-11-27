// 学生班级关系接口（契约 §12 B3）：我的班级、邀请码/扫码入班、切换、退班。
import { api } from './client'
import type {
  ActivateClassResult,
  EnrollByInvitePayload,
  EnrollmentResult,
  LeaveClassResult,
  MyClassesResult,
  QrEnrollPayload,
} from './contract'

export const enrollmentsApi = {
  /** 我的班级列表；is_active 由服务端按当前会话计算。 */  listMine(includeInactive = false): Promise<MyClassesResult> {
    return api.get<MyClassesResult>('/me/classes', {
      params: { include_inactive: includeInactive || undefined },
    })
  },

  /** 邀请码入班；已在该班时 already=true（幂等，不报错）。 */
  enrollByInvite(payload: EnrollByInvitePayload): Promise<EnrollmentResult> {
    return api.post<EnrollmentResult>('/me/enrollments', payload, { skipGlobalError: true })
  },

  /** 扫码入班；必须 confirm=true，40917 表示二维码过期/篡改。 */
  enrollByQr(payload: QrEnrollPayload): Promise<EnrollmentResult> {
    return api.post<EnrollmentResult>('/me/enrollments/qr', payload, { skipGlobalError: true })
  },

  /** 切换激活班级（不重签 JWT，会话内 class_id 更新）。 */
  activate(classId: number): Promise<ActivateClassResult> {
    return api.post<ActivateClassResult>(`/me/classes/${classId}/activate`, undefined, {
      skipGlobalError: true,
    })
  },

  /** 退班；成功后 active_class_id 为服务端改选的班级（可能为 null）。 */
  leave(enrollmentId: number): Promise<LeaveClassResult> {
    return api.delete<LeaveClassResult>(`/me/enrollments/${enrollmentId}`, {
      skipGlobalError: true,
    })
  },
}

/**
 * 入班响应只带班级名（学生端不展示），按 /me/classes 反查 course_name 用于提示；
 * 查不到时返回空串，由调用方决定兜底文案。
 */
export async function courseNameOf(classId: number): Promise<string> {
  try {
    const result = await enrollmentsApi.listMine(true)
    return result.list.find((item) => item.class_id === classId)?.course_name ?? ''
  } catch {
    return ''
  }
}
