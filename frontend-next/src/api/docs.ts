import { http, unwrap } from './client'
import type { DocDetail, DocSummary } from './types'

/** 文档中心：清单与正文都由后端按当前角色过滤。 */
export const docsApi = {
  list: () => unwrap<DocSummary[]>(http.get('/docs')),

  detail: (slug: string) => unwrap<DocDetail>(http.get(`/docs/${slug}`)),
}
