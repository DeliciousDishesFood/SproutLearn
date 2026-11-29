// 接入提示词：与 public/connect.html 的模板保持一致；不含任何真实 Key。
export const CONNECT_DOC_URL = '/connect.html'

export function buildConnectPrompt(hostname: string, port = 8080): string {
  return [
    '你是接入「青芽 SproutLearn」MCP 服务的助手。请先阅读接入文档：',
    `http://${hostname}:${port}/connect.md`,
    '',
    '要点：',
    `1. MCP 端点 http://${hostname}:${port}/mcp，传输 HTTP JSON-RPC 2.0`,
    '2. 认证请求头：X-API-Key: <在此粘贴你的 Key>',
    '3. 先调用 initialize，再 tools/list 获取可用工具，然后按用户问题选择工具',
    '4. 只读工具可直接调用；draft_* 只创建草稿，需教师在平台确认后才会真正执行',
    '5. 遇到 40301/40302/43006/43008 请如实告知用户权限不足，不得猜测或编造数据',
  ].join('\n')
}
