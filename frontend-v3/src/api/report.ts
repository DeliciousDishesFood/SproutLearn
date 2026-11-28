import { http } from './client'

export const reportApi = {
  download(from: string, to: string, extra: { class_id?: number; student_id?: number } = {}): Promise<Blob> {
    return http.get('/me/report', {
      params: { from, to, ...extra },
      responseType: 'blob',
      headers: { Accept: 'application/pdf' },
      timeout: 120000,
    }) as unknown as Promise<Blob>
  },
}
