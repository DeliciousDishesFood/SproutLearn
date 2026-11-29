import { http } from './client'

/** 学情报告 PDF：后端直接返回 application/pdf，不走统一 JSON 包装。 */
export const reportApi = {
  download(from: string, to: string, classId?: number): Promise<Blob> {
    return http
      .get('/me/report', {
        params: { from, to, ...(classId ? { class_id: classId } : {}) },
        responseType: 'blob',
        headers: { Accept: 'application/pdf' },
        timeout: 120000,
      })
      .then((response) => response.data as Blob)
  },
}
