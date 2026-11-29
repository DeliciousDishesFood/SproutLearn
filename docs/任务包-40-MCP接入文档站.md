# 任务包 40：MCP 接入文档站 + 复制提示词

> 派发人：副指挥官（Trae）
> 日期：2026-11-29
> 执行体：deepseekharness（A）、Trae 前端（B/C）
> 期限：今日 17:00 前
> 目标：让任何 AI 客户端（Claude Desktop / Cursor / Cline / 自研）能在 5 分钟内接上我们的 MCP

## 设计要点（先看，避免做成普通弹窗）

1. **不是弹窗，是独立页面**：`/connect.html`，`target="_blank"` 新标签打开，独立排版，不继承 AppShell；
2. **一份内容两个出口**：人看 `connect.html`，**agent 读 `connect.md`**——提示词里直接给 md 地址，让 AI 自己 fetch；
3. **工具清单动态生成**，不硬编码（今天 8 个，明天可能就是 10 个）。

## A 段（后端，3 项）

### A1 公开工具清单（无鉴权）

`GET /api/v1/mcp/public-tools`

```json
{
  "server": "sproutlearn-mcp",
  "version": "1.0",
  "transport": "http-json-rpc",
  "tools": [
    {"name": "papers", "title": "作业列表", "read_only": true, "description": "...", "params": ["class_id", "status", "paper_id"]},
    {"name": "draft_import_questions", "title": "导入题目（草稿）", "read_only": false, "description": "...", "params": ["class_id", "questions"]}
  ]
}
```

- 只返回 `name/title/read_only/description/参数名列表`，**不返回完整 JSON Schema**（避免暴露过多实现）、不返回任何 Key 或内部地址；
- 无鉴权可访问（工具名本身不是秘密），但加 IP 限流 60/分钟。

### A2 日志接口补字段

`GET /teacher/ai-keys/{id}/logs` 补 `elapsed_ms` 与 `scope_snapshot`（前端已做可选兼容，补上即可）。

### A3 草稿清理扩展

`scripts/ai_draft_cleanup.py` 增加：
- `status='confirming'` 且 `decided_at < now - 5min` → 置 `failed`，`error_message='确认超时（进程中断）'`；
- 原因：乐观锁把状态置 `confirming` 后若进程崩溃，草稿会永久卡住。

## B 段（前端）：`connect.html` 独立文档页

### 文件

`frontend-v3/public/connect.html`（纯静态，内联 CSS，**零依赖、零框架**）
`frontend-v3/public/connect.md`（同内容的 markdown 版，给 agent 读）

### 排版（参考 docs 站的干净阅读感）

- 左固定目录（sticky，≥1024px 显示；移动端折叠为顶部下拉）；
- 右正文，最大宽度 760px，行高 1.8，代码块深色底 + 一键复制；
- 顶部一行：标题 + 「复制接入提示词」主按钮 + 「下载 Markdown」次按钮；
- 配色沿用青柠主色，但**克制**：不用玻璃拟态，纯白底 + 细边框，保证打印/投影清晰。

### 章节（顺序即阅读顺序）

1. **这是什么**：一段话说清——外部 AI 可读取本班数据、并在你确认后创建草稿；**永远不能直接改数据**；
2. **快速开始（3 步）**：
   1. 在平台「AI 工作台」创建 Key（勾选课程与是否允许起草稿）；
   2. 把 Key 填进你的 AI 客户端配置（下方有各客户端示例）；
   3. 问它「看看演示课程 A 这周作业提交情况」验证连通。
3. **服务信息**：地址（用 `location.hostname` 动态拼，端口 8080）、传输方式、认证头、`initialize` → `tools/list` → `tools/call` 三步流程；
4. **工具清单**：从 `GET /api/v1/mcp/public-tools` 拉取渲染成表格（工具名 / 说明 / 只读或草稿 / 主要参数）；拉取失败时显示静态兜底表并提示"以服务端 tools/list 为准"；
5. **客户端配置**：
   - Claude Desktop（`claude_desktop_config.json` 完整片段，含 `command`/`url`/`headers`）；
   - Cursor / Cline（MCP 设置项截图式说明，用文字描述字段）；
   - 通用 HTTP 客户端（curl 示例：initialize / tools/list / tools/call 三段）；
6. **权限与安全**：只读 vs 可起草稿两级的区别；草稿必须教师在平台确认；Key 只显示一次；吊销与轮换；审计可查；
7. **常见问题**：401/43001（Key 无效）、40301（该 Key 无此权限）、43006（越权字段/跨班）、43008（多班需显式 class_id）、429（限流）；
8. **给 AI 的说明（agent 专用段）**：一段结构化文本，说明"你是被授权访问的助手，只能读、或创建草稿，遇到权限错误要如实告知"。

### 「复制接入提示词」按钮

点击复制以下内容（示例，执行时可微调措辞）：

```
你是接入「青芽 SproutLearn」MCP 服务的助手。请先阅读接入文档：
http://<当前host>:8080/connect.md

要点：
1. MCP 端点 http://<当前host>:8080/mcp，传输 HTTP JSON-RPC 2.0
2. 认证请求头：X-API-Key: <在此粘贴你的 Key>
3. 先调用 initialize，再 tools/list 获取可用工具，然后按用户问题选择工具
4. 只读工具可直接调用；draft_* 只创建草稿，需教师在平台确认后才会真正执行
5. 遇到 40301/40302/43006/43008 请如实告知用户权限不足，不得猜测或编造数据
```

- 复制成功要有 toast「提示词已复制」；
- **Key 不写进提示词**（安全），只留占位符 `<在此粘贴你的 Key>`。

### `connect.md`

纯 markdown，内容与 html 一致（章节 + 工具表 + 配置示例 + 错误码），开头加一行：

```
> 本文档面向 AI Agent。人类阅读请访问 connect.html
```

## C 段（前端）：入口

1. AI 工作台页「接入指引」折叠区顶部加按钮「打开完整文档 ↗」，`<a href="/connect.html" target="_blank" rel="noopener">`；
2. 创建 Key 成功后的明文弹层里，同期显示「复制接入提示词」与「打开文档」两个按钮（此时用户手上刚有 Key，转化最高）；
3. 侧栏「AI 工作台」保持不变，不新增菜单项。

## D 段：验收

1. `connect.html` 在 1440 与 390 宽下均可读，目录可用，代码块可复制；
2. 工具表动态拉到 8 个工具；断开 api 时显示兜底表 + 提示；
3. 复制提示词 → 剪贴板内容与模板一致，且**不含任何真实 Key**；
4. `connect.md` 可被 `curl` 直接取到，UTF-8 无 BOM；
5. 4 张截图：文档首屏、工具表、客户端配置段、明文弹层的双按钮。

## 红线

文档页不出现任何真实 Key、内网 IP、secret；`public-tools` 不返回 schema 全文；`connect.html` 是静态页，**不得**接入 Vue 路由或 AppShell；零新增依赖。
