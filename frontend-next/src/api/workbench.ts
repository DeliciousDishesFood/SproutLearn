import { http, unwrap } from './client'
import type {
  ActivitySummary,
  GrowthResult,
  StudentWorkbench,
  TeacherWorkbench,
  XpConfigResponse,
} from './types'

export const workbenchApi = {
  student: () => unwrap<StudentWorkbench>(http.get('/me/workbench')),

  activity: (weeks = 12) =>
    unwrap<ActivitySummary>(http.get('/me/activity', { params: { weeks } })),

  growth: () => unwrap<GrowthResult>(http.get('/me/growth')),

  teacher: (classId: number) => unwrap<TeacherWorkbench>(http.get(`/classes/${classId}/workbench`)),

  xpConfig: (classId: number) =>
    unwrap<XpConfigResponse>(http.get(`/classes/${classId}/xp-config`)),

  updateXpConfig: (classId: number, items: Array<{ code: string; enabled: boolean }>) =>
    unwrap<XpConfigResponse>(http.patch(`/classes/${classId}/xp-config`, { items })),
}
