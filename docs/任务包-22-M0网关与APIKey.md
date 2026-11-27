# 任务包 22：M0-B10 API Key 体系 + M0-B13 MCP 网关

> 派发人：副指挥官（Trae）
> 日期：2026-11-27
> 执行体：deepseekharness
> 前提：M0 分册已冻结 v1.1（P0=0、P1 归零）；retrieval service 已落地（179 passed）
> 依据文档（绝对路径，禁止其它副本）
> - `E:\ai-dev-projects\SproutLearn\docs\prd\PRD-M0-向量与MCP地基.md`（§5 网关、§6 五工具、§7 表与部署、§9 AC-36~47）
> - `E:\ai-dev-projects\SproutLearn\docs\prd\青芽二次迭代PRD-总册.md`（§3 全局约定、§4.5 错误码分工、§3.4.2 审计 M0 起写入）

## B10：API Key 体系

### B10-1 密钥格式与存储

1. 格式：`sk_sl_<key_id>_<secret>`，`key_prefix` 存前 8 位用于检索与展示，`key_hash` 存 `HMAC-SHA256(secret, pepper)`，**不存明文**；
2. `pepper` 走配置（`MCP_KEY_PEPPER`），`.env.example` 只放空占位；生产缺失启动即失败（fail-closed）；
3. 校验顺序：前缀查行 → status/expires_at/revoked_at → HMAC 比对（常数时间）→ 主体状态；
4. 主体停用/学生 Key 不存在，统一 `43002`，不得区分（防枚举）。

### B10-2 管理 CLI

1. 新增 `backend\scripts\mcp_key.py`，子命令：`issue`（`--owner-role teacher --owner-id N --scopes a,b --expires-days 90`）、`list`、`revoke`、`rotate`；
2. `issue` 只在终端打印一次明文 Key，DB 只落 hash；`rotate` 生成新 key 并写 `rotated_from_id`，旧 key 立即失效；
3. 仅 dev/staging 可运行；`app_env=production` 需显式 `--allow-prod` 且在审计表留痕；
4. 单班 Key 与多班 Key 的 scope 表达：`classes:[95,96]`，多班即需调用方显式传 `class_id`（R-4）。

### B10-3 验收

- 签发 → 用 Key 调网关 → 吊销后立即 43002 → 轮换后旧 Key 43002、新 Key 可用；
- DB 内不存在明文 secret（`grep` 报告为空）；
- 无 Key / 错 Key / 过期 Key 均 43002，HTTP 401；`initialize`/`ping` 无 Key 可用（R-3）。

## B13：MCP 网关

### B13-1 容器

1. 新增 `backend\app\mcp\`（或独立入口模块）+ `deploy\docker-compose.dev.yml` 服务 `mcp-gateway`，端口 8080，复用同一镜像不同 command；
2. 健康检查 `GET /mcp/health`（免 Key，不含业务数据）；业务端点 `POST /mcp`（JSON-RPC 2.0 子集）；
3. 启动即校验 pepper 与 DB 连通，失败退出（不降级放行）。

### B13-2 JSON-RPC 与鉴权

1. 方法：`initialize`、`notifications/initialized`、`ping`（免 Key）、`tools/list`、`tools/call`（必须 Key）；
2. 顺序固定：Key 鉴权 → 工具存在性（43004）→ 参数 Schema（43005）→ `visible_scope()`（43006/43003/40302）→ 限流（43007）→ 执行（43010 超时 8s）→ 审计；
3. `visible_scope()` 必须与 retrieval service 共用同一实现，禁止网关另写；
4. 多班 Key 缺 `class_id` → `43008`，禁止默认聚合（R-4）；
5. 学生 Key 在 M0 不签发、不校验通过（`40301`）。

### B13-3 五工具（只读，参数化，禁 Text2SQL）

按分册 §6 实现 `study_overview`、`wrong_questions`、`papers`、`scores`、`knowledge_search`：

- 复用 service 层函数，REST 与 MCP 同一套；
- `knowledge_search` 调 `retrieve()`，`degraded` 透传到响应与审计；
- 任何工具不得写业务库；不得接受 LLM 传入的主体 ID（出现即 `43003`）。

### B13-4 限流与审计

1. 限流：`mcp:rate:{key_id}` 分钟窗口 + `mcp:daily:{key_id}` 日配额，Redis 故障时 fail-closed（`43008`）；
2. 审计：每次 `tools/call` 写 `ai_tool_call_log`（`entry='mcp'`、`subject_role/subject_id` 取自 Key、`args_digest`/`result_digest` 只存摘要、`scope_snapshot`、`degraded`、`elapsed_ms`、`error_code`），与业务同事务；
3. 审计写失败 → 整个调用失败 `43008`（不允许无痕调用）；
4. 保留期 180 天，提供清理脚本（不自动跑）。

## 验收（对应 AC-M0-36~47）

| AC 段 | 必须给证据 |
|---|---|
| 36–38 | 免 Key / 有 Key / 错 Key 三种响应原文 |
| 39–41 | 越权三例：越班 paper_id → 43006、跨主体 → 43003、班级不符 → 40302 |
| 42–43 | 多班缺 `class_id` → 43008；单班省略 → 成功 |
| 44–47 | 审计行样例（含 degraded、error_code）、审计写失败即拒绝、180 天清理脚本 dry-run |

全量 pytest 不低于 179；ruff 全绿。

## 红线

1. `0015` 不得执行（`alembic upgrade head` 禁止）；
2. 不接学生侧入口，不签发学生 Key；
3. 不替换现有 REST 问答链路，MCP 为新增入口；
4. 五工具全只读，任何写库即违规；
5. 不得在代码、日志、审计、响应中出现完整 Key、完整邮箱、正文内容；
6. 网关异常不得影响 api 容器（独立进程/容器，独立重启）。

## 汇报格式

P13 九字段 + Key 全生命周期实测（签发→调用→轮换→吊销）+ 越权三例 + 审计行原文 + `alembic heads/current` 原文 + 测试数。
