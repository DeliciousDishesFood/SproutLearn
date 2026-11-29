import { http, unwrap } from './client'
import type { ActivitySummary, GrowthResult, StudentWorkbench, TeacherWorkbench } from './types'

export const workbenchApi = {
  student: () => unwrap<StudentWorkbench>(http.get('/me/workbench')),

  activity: (weeks = 12) =>
    unwrap<ActivitySummary>(http.get('/me/activity', { params: { weeks } })),

  growth: () => unwrap<GrowthResult>(http.get('/me/growth')),

  teacher: (classId: number) => unwrap<TeacherWorkbench>(http.get(`/classes/${classId}/workbench`)),

  xpConfig: (classId: number) =>
    unwrap<Record<string, unknown>>(http.get(`/classes/${classId}/xp-config`)),

  updateXpConfig: (classId: number, payload: Record<string, unknown>) =>
    unwrap<Record<string, unknown>>(http.patch(`/classes/${classId}/xp-config`, payload)),
}
