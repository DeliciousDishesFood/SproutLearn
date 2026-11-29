// M3 AI Key 管理：仅教师 session 可操作；明文只在创建 / 轮换时返回一次。
// 契约见 backend/app/routers/ai_keys.py。
import { api } from './client'

export interface AiKeyGrant {
  class_id: number
  allow_draft: boolean
}

export interface AiKey {
  id: number
  key_prefix: string
  label: string
  scopes: string[]
  status: number
  last_used_at: string | null
  expires_at: string
}

export interface AiKeyCreated {
  id: number
  key_prefix: string
  key: string
  scopes: string[]
}

export interface AiKeyLog {
  id: number
  entry: string
  tool_name: string
  status: string
  error_code: number | null
  confirm_result: string | null
  degraded: boolean
  created_at: string
  /** 后端后续补齐字段；缺失时前端降级展示。 */
  elapsed_ms?: number | null
  scope_snapshot?: string | null
}

export interface AiTool {
  name: string
  description: string
  inputSchema?: {
    properties?: Record<string, unknown>
    required?: string[]
  }
}

export interface CreateKeyPayload {
  label: string
  grants: AiKeyGrant[]
  expires_days?: number
}

/** MCP JSON-RPC 入口：dev/preview 走 vite 代理 /mcp，避免跨域。 */
export const MCP_ENDPOINT = (import.meta.env.VITE_MCP_URL as string | undefined) || '/mcp'

export const aiKeysApi = {
  list(): Promise<{ list: AiKey[] }> {
    return api.get<{ list: AiKey[] }>('/teacher/ai-keys', { skipGlobalError: true })
  },

  create(payload: CreateKeyPayload): Promise<AiKeyCreated> {
    return api.post<AiKeyCreated>('/teacher/ai-keys', payload, { skipGlobalError: true })
  },

  revoke(id: number): Promise<{ revoked: boolean }> {
    return api.post<{ revoked: boolean }>(`/teacher/ai-keys/${id}/revoke`, undefined, {
      skipGlobalError: true,
    })
  },

  rotate(id: number): Promise<{ id: number; key_prefix: string; key: string }> {
    return api.post<{ id: number; key_prefix: string; key: string }>(
      `/teacher/ai-keys/${id}/rotate`,
      undefined,
      { skipGlobalError: true },
    )
  },

  logs(id: number): Promise<{ list: AiKeyLog[] }> {
    return api.get<{ list: AiKeyLog[] }>(`/teacher/ai-keys/${id}/logs`, {
      skipGlobalError: true,
    })
  },
}

/** 工具清单动态来自 MCP tools/list，前端不硬编码工具名。 */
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
