> 本文档面向 AI Agent。人类阅读请访问 connect.html

# 青芽 MCP 接入文档（SproutLearn）

「青芽 SproutLearn」提供一套 MCP（Model Context Protocol）服务。教师授权后，外部 AI 可以读取指定班级的学习数据，并在教师确认后创建草稿：

- **读取**：班级学情概览、错题摘要、作业与试卷、成绩汇总、知识库检索；
- **起草稿**：导入题目、组卷、发布试卷——只生成待确认草稿，不会直接落库；
- **永远不能直接改数据**：所有写操作都必须由教师登录平台，在「AI 待办」里确认后执行。

> 一句话：外部 AI 只能读，或提议；执行权始终在教师手里。

本文档无需登录即可读取，也不包含任何真实 Key。

## 三步接入（老师版）

1. **创建 Key**：登录平台，进入「AI 工作台」，点击「创建 Key」，勾选允许访问的班级；需要 AI 起草题目或试卷时，把该班级选为「只读 + 起草稿」。明文 Key 只显示一次。
2. **复制提示词**：点击文档页右上角「复制接入提示词」，把提示词中的 `<你的 Key>` 替换为上一步保存的 Key。提示词本身不含 Key。
3. **粘贴给 AI**：把提示词发给支持 MCP 的客户端（Claude Desktop / Cursor / Cline / 自研 Agent），问一句「看看演示课程这周作业提交情况」验证连通。

## 服务信息

| 项 | 值 |
| --- | --- |
| 地址 | `https://sproutlearn.shiora.cc/mcp` |
| 传输 | HTTP JSON-RPC 2.0（POST，一次请求一次响应） |
| 认证头 | `X-API-Key: sk_sl_…`（在「AI 工作台」创建） |
| 文档 | `http://<host>:8080/connect.md`（给 Agent 读，无需 Key） |
| 人类文档 | `http://<host>:8080/connect.html` 或平台 `/connect.html` |

调用顺序固定三步：

```
initialize → tools/list → tools/call
```

先 `initialize` 协商协议版本，再 `tools/list` 获取可用工具，最后 `tools/call` 调用具体工具。每一步都要带 `X-API-Key`。

## 工具清单

清单来自 `GET /api/v1/mcp/public-tools`，由服务端动态生成；如与 `tools/list` 不一致，以 `tools/list` 为准。以下为当前示例（9 个）：

| 工具名 | 说明 | 类型 | 主要参数 |
| --- | --- | --- | --- |
| `my_classes` | 列出当前 Key 可访问的班级 | 只读 | 无 |
| `study_overview` | 班级学习概览 | 只读 | `class_id` |
| `wrong_questions` | 班级错题摘要 | 只读 | `class_id` |
| `papers` | 班级试卷列表 | 只读 | `class_id` |
| `scores` | 班级成绩汇总 | 只读 | `class_id` |
| `knowledge_search` | 知识库检索（向量旁路） | 只读 | `class_id` `query` `top_k` `score_threshold` |
| `draft_import_questions` | 提议向班级导入题目 | 草稿 | `class_id` `questions` |
| `draft_create_paper` | 提议组卷 | 草稿 | `class_id` `title` `question_ids` `due_at` |
| `draft_publish_paper` | 提议发布试卷 | 草稿 | `class_id` `paper_id` `due_at` |

- **只读**工具直接返回数据，不产生任何写入。
- **草稿**工具只生成一条待确认草稿，出现在平台的「AI 待办」里。

## 第一步永远是 my_classes

`class_id` 是数据库自增主键，**不同环境不一样**，文档里的 `96`、示例里的任何数字都只是样例。
正确的顺序：

1. 先调用 `my_classes`（无需参数）；
2. 从返回的 `classes[]` 里按班级名/课程名选目标班，**原样使用它返回的 `class_id`**；
3. 再调用 `study_overview` / `papers` / `scores` / `draft_*`。

如果 `my_classes` 返回空数组，说明这个 Key 没有授权班级，请让教师在「AI 工作台」勾选班级后重发 Key，
**不要拿猜测的 id 反复重试**（只会得到 40302 / 40306）。

## 文件与附件：MCP 不接收上传

MCP 是 JSON-RPC 通道，**没有文件上传入口**。如果你在对话里对 AI 说「我把试卷的 PDF 发给你，你导入」，
AI 只能回答「没有接收文件的入口」——这不是故障，是设计。

题目进青芽只有两条路：

1. **AI 直接内联（适合对话式 AI）**：让 AI 生成题目 JSON，调用 `draft_import_questions`，
   `questions` 数组就是题目本身，不涉及任何附件。
2. **平台导入（适合有文件的人）**：教师登录青芽 → 题库 → 导入题目，支持 PDF / Word / PPT / Excel / CSV / JSON / TXT / MD。

`draft_import_questions` 的单题结构（字段名必须一致）：

```json
{
  "class_id": 96,
  "questions": [
    {
      "type": "single",
      "stem": "TCP 三次握手第三次握手的报文是？",
      "options": [{"key": "A", "text": "SYN"}, {"key": "B", "text": "ACK"}, {"key": "C", "text": "FIN"}, {"key": "D", "text": "RST"}],
      "answer": "B",
      "score": 5
    }
  ]
}
```

> 上面 JSON 里的 `class_id: 96` 只是样例，实际值必须来自 `my_classes` 的返回。

- `type` 只能是 `single` / `multiple` / `judge` / `blank`；
- `answer`：单选传 `"A"`，多选传 `["A","C"]`，判断传 `true` / `false`，多空填空传 `["空1","空2"]`；
- `draft_create_paper` 的 `question_ids` **必须是题库里已存在的 id**：先让教师确认导入草稿，题目才真正入库并拿到 id。

## 客户端配置

> 两种接法**互斥**，同一个服务对象里只能选一种：
> 支持远程 HTTP 的客户端用 `url` + `headers`；只支持本地 stdio 的旧版客户端才用 `command` + `args` 桥接。
> 把两者写进同一个对象会导致客户端无法启动。

### Claude Desktop（推荐：远程 HTTP）

```json
{
  "mcpServers": {
    "sproutlearn": {
      "url": "https://sproutlearn.shiora.cc/mcp",
      "headers": {
        "X-API-Key": "sk_sl_在此粘贴你的Key"
      }
    }
  }
}
```

### Claude Desktop（旧版：仅支持 stdio 时用 mcp-remote 桥接）

需要 Node.js 18+。Key 放环境变量，避免写进配置文件：

```json
{
  "mcpServers": {
    "sproutlearn": {
      "command": "npx",
      "args": [
        "-y", "mcp-remote", "https://sproutlearn.shiora.cc/mcp",
        "--header", "X-API-Key:${SPROUTLEARN_API_KEY}"
      ]
    }
  }
}
```

```bash
# macOS / Linux
export SPROUTLEARN_API_KEY=sk_sl_你的Key
# Windows PowerShell
setx SPROUTLEARN_API_KEY "sk_sl_你的Key"
```

### Cursor / Cline

在 MCP 设置中新增一个 HTTP 类型服务：

| 字段 | 值 |
| --- | --- |
| Name | `sproutlearn` |
| Type | HTTP（Streamable HTTP / JSON-RPC） |
| URL | `https://sproutlearn.shiora.cc/mcp` |
| Headers | `X-API-Key` = 你在「AI 工作台」创建的 Key |

保存后刷新工具列表；若客户端要求重启，重启后再执行一次 `tools/list`。

### 通用 HTTP 客户端（curl）

```bash
# 1) initialize（参数可省略，服务端会按默认协议版本协商）
curl -s https://sproutlearn.shiora.cc/mcp \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: sk_sl_在此粘贴你的Key' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"curl","version":"1.0"}}}'

# 2) tools/list
curl -s https://sproutlearn.shiora.cc/mcp \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: sk_sl_在此粘贴你的Key' \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/list"}'

# 3) tools/call
curl -s https://sproutlearn.shiora.cc/mcp \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: sk_sl_在此粘贴你的Key' \
  -d '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"study_overview","arguments":{"class_id":95}}}'
```

## 限制与超时（调用前必读）

| 项 | 值 | 说明 |
| --- | --- | --- |
| 单次工具超时 | 8 秒 | 超时返回 `43010`，不要自动重试同一请求 |
| 请求体上限 | 64 KB | 超出返回 `40004`，批量导入请拆分为多次草稿 |
| 频率限制 | 60 次/分钟 | 超出返回 `42901`/`43007` |
| 日配额 | 2000 次/天 | 按 Key 计数，用尽当天不可恢复 |
| 协议版本 | `2025-06-18` | `initialize` 协商不一致时以服务端返回版本为准 |

> 以上数值来自服务端配置，可能随部署调整；以 `initialize` 响应与错误返回为准。

## 权限与安全

- **只读**：仅可调用只读工具读取授权班级；
- **只读 + 起草稿**：额外可调用草稿工具，但只生成草稿，仍需教师在平台确认；
- **草稿必须教师确认**：确认入口在平台「AI 待办」，Key 本身没有任何确认能力；
- **明文只显示一次**：平台只保存哈希；关闭弹层后无法再次查看，丢失请轮换；
- **吊销与轮换**：在「AI 工作台」随时吊销或轮换，旧 Key 立即失效；
- **审计可查**：每次调用记录时间、工具、状态、耗时与范围快照；审计写入失败时调用直接失败，不会无痕执行。

> 不要截图或提交真实 Key；文档、示例与提示词里只使用占位符。

## 常见问题

| 现象 | 含义 | 处理 |
| --- | --- | --- |
| `401 / 43001` | 缺少或无效的 Key | 检查 `X-API-Key` 是否完整、是否已吊销或过期 |
| `40301` | 该 Key 无此权限 | 确认该班级是否勾选了「可起草稿」；必要时重新创建 Key |
| `40302` | 班级不在授权范围 | 换用授权范围内的 `class_id` |
| `43006` | 越权字段或跨班访问 | 移除 `student_id` / `teacher_id` 等字段，只传授权班级 |
| `43008` | 多班 Key 必须显式 class_id | 在参数里补上 `class_id` |
| `429 / 43007` | 触发限流或日配额 | 降低调用频率，稍后重试；不要在循环里反复重试 |

## 给 AI 的说明（agent 专用）

你是被教师授权访问「青芽 SproutLearn」的助手。你只能**读取**授权班级的数据，或创建 `draft_*` 草稿；不能直接修改任何业务数据，也不能代替教师确认草稿。

调用前先 `initialize`，再 `tools/list`，按用户问题选择工具。遇到 `40301` / `40302` / `43006` / `43008` 要如实告知权限不足，不得猜测、补全或编造数据；没有数据就明确说没有。

需要完整字段与示例时，读取 `http://<host>:8080/connect.md`；面向人类的说明在 `http://<host>:8080/connect.html`。
