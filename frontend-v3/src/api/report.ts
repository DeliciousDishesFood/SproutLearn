import { http } from './client'
import { countPdfPages } from '@/utils/report'

export interface ReportFile {
  blob: Blob
  /** PDF 页数；解析失败为 null（仅影响结果提示，不阻断下载）。 */
  pages: number | null
}

export const reportApi = {
  download(from: string, to: string, extra: { class_id?: number; student_id?: number } = {}): Promise<Blob> {
    return http.get('/me/report', {
      params: { from, to, ...extra },
      responseType: 'blob',
      headers: { Accept: 'application/pdf' },
      timeout: 120000,
    }) as unknown as Promise<Blob>
  },

  async generate(
    from: string,
    to: string,
    extra: { class_id?: number; student_id?: number } = {},
  ): Promise<ReportFile> {
    const blob = await reportApi.download(from, to, extra)
    return { blob, pages: await countPdfPages(blob) }
  },
}
