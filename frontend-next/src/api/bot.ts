import { http, unwrap } from './client'
import type {
  BotConfig,
  BotConfigUpdatePayload,
  BotGroupCodeResult,
  BotTestResult,
} from './types'

/**
 * QQ 机器人：AppID / Secret 由服务器 env 统一管理，前端只读展示。
 * 保存只提交开关、对话模式等可修改字段，不提交 AppID/Secret。
 */
export const botApi = {
  get: (classId: number) => unwrap<BotConfig>(http.get(`/classes/${classId}/bot-config`)),

  update: (classId: number, payload: BotConfigUpdatePayload) =>
    unwrap<BotConfig>(http.put(`/classes/${classId}/bot-config`, payload)),

  test: (classId: number) =>
    unwrap<BotTestResult>(http.post(`/classes/${classId}/bot-config/test`)),

  /** 后端 group-code 与 group-bind-code 实现一致，这里两个都保留。 */
  groupCode: (classId: number) =>
    unwrap<BotGroupCodeResult>(http.post(`/classes/${classId}/bot-config/group-code`)),

  groupBindCode: (classId: number) =>
    unwrap<BotGroupCodeResult>(http.post(`/classes/${classId}/bot-config/group-bind-code`)),
}
