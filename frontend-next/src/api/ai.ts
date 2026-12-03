import { http, unwrap } from './client'
import type {
  AiDraft,
  AiDraftConfirmResult,
  AiDraftStatus,
  AiKey,
  AiKeyCreated,
  AiKeyGrant,
  AiKeyLog,
  AiTool,
} from './types'

/** MCP JSON-RPC 入口：dev / preview 都通过 vite 代理 /mcp，避免跨域。 */
export const MCP_ENDPOINT = (import.meta.env.VITE_MCP_URL as string | undefined) || '/mcp'

export const aiKeysApi = {
  list: () => unwrap<{ list: AiKey[] }>(http.get('/teacher/ai-keys')),

  create: (payload: { label: string; grants: AiKeyGrant[] }) =>
    unwrap<AiKeyCreated>(http.post('/teacher/ai-keys', payload)),

  revoke: (keyId: number) =>
    unwrap<{ revoked: boolean }>(http.post(`/teacher/ai-keys/${keyId}/revoke`)),

  rotate: (keyId: number) =>
    unwrap<{ id: number; key_prefix: string; key: string }>(
      http.post(`/teacher/ai-keys/${keyId}/rotate`),
    ),

  logs: (keyId: number) =>
    unwrap<{ list: AiKeyLog[] }>(http.get(`/teacher/ai-keys/${keyId}/logs`)),
}

export const aiDraftsApi = {
  list: (status?: AiDraftStatus) =>
    unwrap<{ list: AiDraft[] }>(
      http.get('/teacher/ai-drafts', { params: status ? { status } : undefined }),
    ),

  detail: (draftId: number) => unwrap<AiDraft>(http.get(`/teacher/ai-drafts/${draftId}`)),

  confirm: (draftId: number) =>
    unwrap<AiDraftConfirmResult>(http.post(`/teacher/ai-drafts/${draftId}/confirm`)),

  reject: (draftId: number, reason?: string) =>
    unwrap<{ draft_id: number; status: AiDraftStatus }>(
      http.post(`/teacher/ai-drafts/${draftId}/reject`, reason?.trim() ? { reason: reason.trim() } : undefined),
    ),
}

/** 工具清单来自 MCP tools/list，不在前端硬编码；只有明文 Key 才能拉取。 */
export async function fetchMcpTools(key: string): Promise<AiTool[]> {
  const response = await fetch(MCP_ENDPOINT, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-API-Key': key.trim() },
    body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/list' }),
  })
  const body = (await response.json().catch(() => null)) as
    | { result?: { tools?: AiTool[] }; error?: { message?: string } }
    | null
  if (!response.ok || !body?.result?.tools) {
    throw new Error(body?.error?.message ?? `工具清单拉取失败（HTTP ${response.status}）`)
  }
  return body.result.tools
}

export const CONNECT_DOC_URL = '/connect.html'

/** 与 MCP 网关的 connect.html 同源模板；提示词里只有占位符，不含真实 Key。 */
export function buildConnectPrompt(hostname: string, port = 8080): string {
  const mdUrl =
    typeof window !== 'undefined'
      ? `${window.location.origin}/connect.md`
      : `http://${hostname}:${port}/connect.md`
  const mcpUrl =
    typeof window !== 'undefined' && window.location.protocol === 'https:'
      ? `${window.location.origin}/mcp`
      : `http://${hostname}:${port}/mcp`
  return [
    '你是接入「青芽 SproutLearn」MCP 服务的助手。请先阅读接入文档：',
    mdUrl,
    '',
    '要点：',
    `1. MCP 端点 ${mcpUrl}，传输 HTTP JSON-RPC 2.0`,
    '2. 认证请求头：X-API-Key: <在此粘贴你的 Key>',
    '3. 先调用 initialize，再 tools/list 获取可用工具，然后按用户问题选择工具',
    '4. 先调用 my_classes 拿到真实 class_id，再做任何班级操作；文档和示例里的数字都只是样例，禁止直接使用',
    '5. 只读工具可直接调用；draft_* 只创建草稿，需教师在平台确认后才会真正执行',
    '6. 本服务不接收文件上传：题目请按 JSON 数组直接传给 draft_import_questions（type/stem/options/answer/score），不要要求用户发附件',
    '7. draft_create_paper 的 question_ids 必须是题库中已存在的 id，先确认导入草稿再组卷',
    '8. 遇到 40301/40302/43006/43008 请如实告知用户权限不足，不得猜测或编造数据；my_classes 返回空则请教师重新分配班级',
  ].join('\n')
}
