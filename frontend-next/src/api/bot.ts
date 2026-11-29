import { http, unwrap } from './client'
import type { BotConfig } from './types'

/** QQ 机器人配置：AppID / Secret 由服务器 env 统一管理，前端只读展示。 */
export const botApi = {
  get: (classId: number) => unwrap<BotConfig>(http.get(`/classes/${classId}/bot-config`)),
}
