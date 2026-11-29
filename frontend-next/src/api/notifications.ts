import { http, unwrap } from './client'
import type { NotificationPage } from './types'

export const notificationsApi = {
  list: (params: { page?: number; page_size?: number; unread_only?: boolean } = {}) =>
    unwrap<NotificationPage>(http.get('/notifications', { params })),

  unreadCount: () => unwrap<{ count: number }>(http.get('/notifications/unread-count')),

  read: (notificationId: number) =>
    unwrap<unknown>(http.post(`/notifications/${notificationId}/read`)),

  readAll: () => unwrap<unknown>(http.post('/notifications/read-all')),

  /** 教师发公告。 */
  announce: (classId: number, payload: { title: string; body: string }) =>
    unwrap<unknown>(http.post(`/classes/${classId}/announcements`, payload)),
}
