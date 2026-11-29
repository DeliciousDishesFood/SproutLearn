import { http, unwrap } from './client'
import type { QqBindCode } from './types'

/** QQ 绑定：学生本人生成一次性绑定码 / 解绑。 */
export const bindingApi = {
  qqCode: () => unwrap<QqBindCode>(http.post('/binding/qq-code')),

  unbindQq: () => unwrap<unknown>(http.delete('/binding/qq')),
}
