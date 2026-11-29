import { http, unwrap } from './client'
import type {
  KnowledgeChunk,
  KnowledgeDoc,
  KnowledgeDocDetail,
  KnowledgeUploadResult,
  Paged,
} from './types'

/** 知识库：教师批量上传文档、查看切片与删除。 */
export const knowledgeApi = {
  list: (
    classId: number,
    params: { status?: number; page?: number; page_size?: number } = {},
  ) =>
    unwrap<Paged<KnowledgeDoc>>(
      http.get('/knowledge/documents', { params: { class_id: classId, ...params } }),
    ),

  detail: (docId: number) =>
    unwrap<KnowledgeDocDetail>(http.get(`/knowledge/documents/${docId}`)),

  chunks: (docId: number, params: { page?: number; page_size?: number } = {}) =>
    unwrap<Paged<KnowledgeChunk>>(
      http.get(`/knowledge/documents/${docId}/chunks`, { params }),
    ),

  /**
   * 批量上传：后端同步解析，15s 默认超时会误判；这里单独放宽到 3 分钟。
   * 返回 success_list / fail_list，整体 HTTP 仍是 200。
   */
  upload: (classId: number, files: File[], courseName?: string) => {
    const form = new FormData()
    form.append('class_id', String(classId))
    if (courseName) form.append('course_name', courseName)
    for (const file of files) form.append('files', file)
    return unwrap<KnowledgeUploadResult>(
      http.post('/knowledge/documents', form, { timeout: 180000 }),
    )
  },

  remove: (docId: number) => unwrap<unknown>(http.delete(`/knowledge/documents/${docId}`)),
}
