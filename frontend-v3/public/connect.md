> 本文档面向 AI Agent。人类阅读请访问 connect.html

# 接入青芽 MCP（SproutLearn）

「青芽 SproutLearn」提供一套 MCP（Model Context Protocol）服务。授权后，外部 AI 可以读取指定班级的学习数据，并在教师确认后创建草稿：

- **读取**：学情概览、错题摘要、作业与试卷、成绩汇总、知识库检索；
- **起草稿**：导入题目、组卷、发布试卷——只生成待确认草稿，不会落库；
- **永远不能直接改数据**：所有写操作都必须由教师登录平台，在「AI 待办」里确认后执行。

> 一句话：外部 AI 只能读，或提议；执行权始终在教师手里。

## 快速开始（3 步）

1. 在平台「AI 工作台」创建 Key：勾选课程，并决定该班级是**只读**还是**只读 + 起草稿**。Key 明文只显示一次。
2. 把 Key 填进你的 AI 客户端配置（见下方示例）。
3. 问它「看看演示课程 A 这周作业提交情况」验证连通。

## 服务信息

| 项 | 值 |
| --- | --- |
| 地址 | `http://<host>:8080/mcp` |
| 传输 | HTTP JSON-RPC 2.0（POST，单次请求单次响应） |
| 认证头 | `X-API-Key: sk_sl_…`（在 AI 工作台创建） |
| 文档 | `http://<host>:8080/connect.md`（给 Agent 读） |

调用顺序固定三步：

```
initialize → tools/list → tools/call
```

`initialize` 用于协商协议版本；`tools/list` 返回当前可用工具；`tools/call` 真正调用工具。每一步都带 `X-API-Key`。

## 工具清单

清单来自 `GET /api/v1/mcp/public-tools`，由服务端动态生成；如与 `tools/list` 不一致，以 `tools/list` 为准。以下为当前示例（8 个）：

| 工具名 | 说明 | 类型 | 主要参数 |
| --- | --- | --- | --- |
| `study_overview` | 班级学习概览 | 只读 | `class_id` |
| `wrong_questions` | 班级错题摘要 | 只读 | `class_id` |
| `papers` | 班级试卷列表 | 只读 | `class_id` |
| `scores` | 班级成绩汇总 | 只读 | `class_id` |
| `knowledge_search` | 知识库检索（向量旁路） | 只读 | `class_id` `query` `top_k` `score_threshold` |
| `draft_import_questions` | 提议向班级导入题目 | 草稿 | `class_id` `questions` |
| `draft_create_paper` | 提议组卷 | 草稿 | `class_id` `title` `question_ids` `due_at` |
| `draft_publish_paper` | 提议发布试卷 | 草稿 | `class_id` `paper_id` `due_at` |

## 客户端配置

### Claude Desktop

编辑 `claude_desktop_config.json`，加入以下片段：

```json
{
  "mcpServers": {
    "sproutlearn": {
      "url": "http://<host>:8080/mcp",
      "headers": {
        "X-API-Key": "sk_sl_在此粘贴你的Key"
      },
      "command": "npx",
      "args": ["-y", "mcp-remote", "http://<host>:8080/mcp",
               "--header", "X-API-Key:${SPROUTLEARN_API_KEY}"]
    }
  }
}
```

支持远程 URL 的客户端直接用 `url` + `headers`；仅支持 stdio 的旧版可用 `mcp-remote` 桥接（`command` / `args`），Key 建议放在环境变量里。

### Cursor / Cline

在 MCP 设置中新增一个 HTTP 类型服务：

| 字段 | 值 |
| --- | --- |
| Name | `sproutlearn` |
| Type | HTTP（Streamable HTTP / JSON-RPC） |
| URL | `http://<host>:8080/mcp` |
| Headers | `X-API-Key` = 你在 AI 工作台创建的 Key |

保存后刷新工具列表；若客户端要求重启，重启后再执行一次 `tools/list`。

### 通用 HTTP 客户端（curl）

```bash
# 1) initialize
curl -s http://<host>:8080/mcp \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: sk_sl_在此粘贴你的Key' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize"}'

# 2) tools/list
curl -s http://<host>:8080/mcp \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: sk_sl_在此粘贴你的Key' \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/list"}'

# 3) tools/call
curl -s http://<host>:8080/mcp \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: sk_sl_在此粘贴你的Key' \
  -d '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"study_overview","arguments":{"class_id":95}}}'
```

## 权限与安全

- **只读** `class:<id>`：仅可调用 5 个只读工具读取授权班级。
- **只读 + 起草稿** `class:<id>:draft`：额外可调用 `draft_*`，但只生成草稿。
- **草稿必须教师确认**：确认入口在平台「AI 待办」，Key 本身没有任何确认能力。
- **明文只显示一次**：平台只保存哈希；关闭弹层后无法再次查看，丢失请轮换。
- **吊销与轮换**：在「AI 工作台」随时吊销或轮换，旧 Key 立即失效。
- **审计可查**：每次调用记录时间、工具、状态、耗时与范围快照；审计写入失败时调用直接失败，不会无痕执行。

> 不要截图或提交真实 Key；文档、示例与提示词里只使用占位符。

## 常见问题

| 现象 | 含义 | 处理 |
| --- | --- | --- |
| `401 / 43001` | 缺少或无效的 Key | 检查 `X-API-Key` 是否完整、是否已吊销或过期 |
| `40301` | 该 Key 无此权限 | 确认该班级是否勾选了「可起草稿」；必要时重新创建 Key |
| `40302` | 班级不属于该 Key 或不属于你 | 换用授权范围内的 `class_id` |
| `43006` | 越权字段或跨班访问 | 移除 `student_id` / `teacher_id` 等字段，只传授权班级 |
| `43008` | 多班 Key 必须显式 class_id | 在参数里补上 `class_id` |
| `429 / 43007` | 触发限流或日配额 | 降低调用频率，稍后重试；不要在循环里反复重试 |

## 给 AI 的说明（agent 专用）

你是被教师授权访问「青芽 SproutLearn」的助手。你只能**读取**授权班级的数据，或创建 `draft_*` 草稿；不能直接修改任何业务数据，也不能代替教师确认草稿。

调用前先 `initialize`，再 `tools/list`，按用户问题选择工具。遇到 `40301` / `40302` / `43006` / `43008` 要如实告知权限不足，不得猜测、补全或编造数据；没有数据就明确说没有。

需要完整字段与示例时，读取 `http://<host>:8080/connect.md`。
