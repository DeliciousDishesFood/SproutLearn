# 青芽 SproutLearn · M0 向量与 MCP 地基分册

> 状态：**契约冻结 v1.1（2026-11-27）**——双审两路复审 P0=0，唯一 P1（总册 §4.5 错误码双口径）已由指挥官当日直接订正，可作为开发依据
> 版本：M0 v1.1（50 条 AC；R-0～R-11 全部落位；总册 §4.5 与 §3.4.2 已同步订正）
> 日期：2026-11-27
> 上游：`docs/prd/青芽二次迭代PRD-总册.md`（v1.1，§1.2 / §2.1 / §2.2 / §3 / §4 / §5.7 / §6）、`docs/prd/PRD-MA-账号体系.md`（v1.1）
> 事实基线：真实仓库工作区（2026-11-27，含 B 段向量脚手架、retrieval service）
> 审查状态：双审已闭环（`docs/双审报告-03-M0分册-v1.1.md`）。P1-r1 处置：总册 §4.5:409-412 改为 43004/43006/43003 分工并加不混用条款；§3.4.2 由「M1 起写入」订正为「M0 起写入」。P2 七项（审计 UTC 引用章节号、43008 文案区分、R-4 正向 AC 等）转开发期随手修，不阻塞。
> 红线：不修改已冻结的 D-ITER 决策；不设计任何写业务库的工具；不写入真实 API Key、域名、凭证或部署路径。

---

## 0. 范围、边界与事实对齐

### 0.1 本册解决什么

M0 只交付“地基”，不交付悬浮球 UI，不交付外部工作台 UI。交付后必须能用一条命令证明：文档入库产生向量、检索命中且跨班不串、外部调用按 scope 被拒或放行、每次工具调用可审计。

| 切片 | 本册交付 | 不交付 |
|---|---|---|
| Embedding | 智谱 `embedding-3` 客户端规格：固定 1024 维、批量、超时、重试、熔断、降级 | 模型微调、向量缓存服务、多供应商向量空间混用 |
| Qdrant | collection/alias 命名、1024 维 Cosine、payload 字段与索引、幂等键、删除/重建 | 分布式集群、分片副本调优、快照运维平台 |
| 写入管线 | 解析完成后的切片 → embed → upsert → 回填 `knowledge_chunk.vector_id`；断点续跑；`VECTOR_INDEX_ENABLED` 语义 | 文档在线编辑、增量 diff 解析、上传队列中间件 |
| 检索 | `retrieve(query, subject_scope, top_k, score_threshold)`；个人域/管理域 scope 注入；MySQL 关键词回退 | 重排模型、HyDE、多路召回融合、答案生成 |
| MCP 网关 | 独立容器、无状态 JSON-RPC 子集、API Key 鉴权、限流、工具注册表 | 公网域名、TLS 证书、OAuth、管理后台 UI |
| 工具 | 5 个只读工具：学情概览、错题列表、作业/试卷列表、成绩查询、知识库检索 | 批量入库、题库整理、学情简报（M3）；任何写工具 |
| 审计 | `ai_tool_call_log` DDL 与写入时机、摘要口径、保留期、失败策略 | 审计查询页面/API（M2） |
| 迁移 | `0016_m0_mcp_foundation`：只建 3 张新表；迁移单链 `0014 → 0016 → 0015`；0015 的 `down_revision` 指向 0016，但其 DDL 不改、M0 不执行 | 0015 解锁、历史数据物理 UTC 迁移 |
| 部署 | compose `mcp-gateway` 服务片段、环境变量清单（占位） | 公网发布、证书、真实凭证 |

### 0.2 非目标

1. 不新增业务功能；5 个工具只做既有数据的只读聚合与检索。
2. 不实现任何写业务库的工具；不实现 Text2SQL、不接收 SQL 片段、不拼接表名/列名。
3. 不替换现有 MySQL 检索：M0 为**旁路**，M1 悬浮助手按开关消费，QQ 群问答维持现状。
4. 不开放学生 MCP 凭证：外部 Agent 工作台仍为教师场景（总册 §1.1、D-ITER-04）。**M0 没有任何学生可调用的 MCP 工具入口**；学生个人域能力统一归 M1 REST/SSE，另立契约，复用同一 service。
5. 不改 M-A 登录、通知、enrollment 契约；0015 的 `down_revision` 已调整为指向 0016，但其 DDL 不改、M0 不执行；不删除 `student_no` 影子列。
6. 不引入新的向量数据库、消息队列、ORM 或 MCP SDK 依赖；沿用 FastAPI/SQLAlchemy/httpx 与 Qdrant HTTP API。
7. 不提交任何真实凭证；本文所有密钥均为占位符。

### 0.3 冻结依据

| 依据 | 本册引用 |
|---|---|
| D-ITER-01 | Embedding 供应商 = 智谱 `embedding-3`，挂现有 LLM registry；本册细化 1024 维与降级链 |
| D-ITER-02 | MCP 网关 = 独立 `mcp-gateway` 容器，同仓库 service 层，独立 API Key 与限流 |
| D-ITER-03 | 学生写入边界：一期只读；工具清单不含任何写业务库工具 |
| D-ITER-04 | 首期演示切片 M0 + M1；M0 只做地基，不做悬浮球 UI |
| D-ITER-05 | 邮箱为唯一主体锚点；工具主体 ID 来自 `student.id` / `teacher.id` |
| D-ITER-11 | 里程碑 M-A → M0 → M1 → M2 → M3，不跳跃 |
| D-ITER-12 / 总册 §2.2 | 助手限流学生 10 次/日 + 10 秒冷却、教师 60 次/日，归 M1；M0 MCP 限流另立 |
| 总册 §3.1 | 统一响应、分页、错误码映射 |
| 总册 §3.2 | 新字段 ISO 8601 带 `Z` 的 UTC；数据库 S1 naive `Asia/Shanghai`；**本册审计表 `created_at` 例外：UTC naive（R-5，与总册 §3.1.1 一致）** |
| 总册 §3.3 | Redis Key 工厂；`mcp:rate:{api_key_id}:{minute}` |
| 总册 §3.4 | `ai_tool_call_log` 冻结字段：`subject_role/subject_id/entry/tool_name/args_digest/result_digest/confirm_result/status/error_code/elapsed_ms/created_at` |
| 总册 §3.4 审计时机 | 若总册旧句写“审计在 M1 才写入”，以本册 R-8 为准：**M0 即写审计**；总册冻结时修订，本册不改总册 |
| 总册 §4.2 | 主体 ID 禁入参；班级 ID 只能来自 scope 白名单；prompt 不授权 |
| 总册 §4.4 | REST/MCP 同一 service，差异只在凭证与限流键 |
| 总册 §5.7 | SSE 四项缺口归 M1/M2；本册不定义流式事件 |
| PRD-MA §4.5 | 唯一登录协议；M0 不新增登录分支 |
| PRD-MA §7.2 | 会话 `class_id` = 激活班级；G1/G2/G3 闸门顺序 |

### 0.4 事实核对与任务包偏差

> 本节是双审重点。任务包是需求来源，不是事实来源；以下以仓库实测为准，逐项给出处置，不静默改写。

| 编号 | 任务包/总册表述 | 仓库事实 | 处置 |
|---|---|---|---|
| C-01 | 模型“28 表现状” | `backend/app/models/` 现有 30 个 `__tablename__`：M-A 冻结基线 29 + B 段未提交 `ai_tool_call_log` 1 | **以 29 为 M-A 基线、32 为 M0 定稿总数**；不按 28 推算；0016 落地后复核 |
| C-02 | 现健康探针在 `backend/app/services/qdrant_client.py` | 该路径不存在；实际为 `backend/app/qdrant_client.py`；`backend/app/services/vector_service.py` 为 B 段新增 | 本册引用实际路径；不新建同名 `services/qdrant_client.py`，避免双探针 |
| C-03 | 下一个迁移号 0016 | 工作区现为 `0016_m0_mcp_foundation.py`（down 0014）；旧 `0016_ai_tool_call_log.py` 已移除，开发库可能仍 stamp 旧 revision | **0016 收归 M0 定稿**：单链 `0014 → 0016 → 0015`，一次建 3 表；开发库按 §7.5.2 重置。若已有不可丢审计数据，改走 0017 增量方案并报裁决 |
| C-04 | 审计字段 `actor/role/entry/tool/params_digest/scope/result_status/latency_ms` | 总册 §3.4 已冻结为 `subject_role/subject_id/entry/tool_name/args_digest/result_digest/confirm_result/status/error_code/elapsed_ms/created_at`；B 脚手架另用 `trace_id/caller_role/caller_id/request_json/response_json/latency_ms` | **以总册为准**，不新造同义列；任务包字段按 §7.2 映射；B 的 raw `request_json/response_json` 必须删除，禁止落原文 |
| C-05 | `services/retrieval/README.md` 写“M1 禁止实现任何检索逻辑” | 总册 §1.2 M0 明确“Qdrant 写入与检索”；该 README 是 M2+ 旧占位，标签过期 | 以总册 M0 为准；M0 只实现 `retrieval` 只读旁路，不实现 Query 改写/重排/生成；冻结时同步修订 README 标题，代码不在本册 |
| C-06 | 总册 §4.3 矩阵“学生 MCP ✅（个人域）” | 总册 §1.1 模块 2 明确“不做学生侧开放”；两者冲突 | **M0 仅签发教师 API Key，M0 无学生可调用工具入口**；`ai_api_key` 的 `student` 枚举仅保留表结构兼容，M0 拒绝签发/鉴权。学生个人域能力归 M1 REST/SSE，另立契约。DQ-01=A 已裁决 |
| C-07 | 0015 仍锁定 | 迁移单链已调整为 `0014 → 0016 → 0015`；`0015.down_revision=0016_m0_mcp_foundation`，其 DDL 内容未改；`Student.class_id` 在 0015 后删除，但 `student_repo.get_by_class_and_no`、`workbench_service.student_workbench` 仍有兼容引用 | M0 新代码**禁止新增** `Student.class_id` 引用；scope 一律从 `class_enrollment` 取。存量引用在 0015 解锁前另单清理；0015 不在 M0 执行 |
| C-08 | B3 `upsert_chunks(knowledge_id, ...)` | 实际 `index_document` 把 **doc_id** 传入 `knowledge_id`；`delete_by_knowledge(doc_id)` 也按 doc_id；payload 无 `subject_id`/`chunk_hash`/`doc_id` | 语义纠正：`knowledge_id = knowledge_chunk.id`，`doc_id` 单列；点 ID = `knowledge_id`；删除按 `doc_id` 过滤。B 实现需按附录 B 对齐 |
| C-09 | B3 payload 含 `content` | 实际把 chunk 正文（最多 2000 字）写入 Qdrant payload | M0 定稿 payload **不存正文、不存文件路径**；正文由 MySQL 校验后取，避免双份数据与越权面 |
| C-10 | B2 EmbeddingClient 统一异常/重试 | 实际直接 `httpx.post`，无重试、无熔断，超时读 `llm_timeout_seconds`，模型硬编码 | 本册冻结写/查两套超时、重试与 breaker；B 按 §1 调整；不改变 `embed()` 返回形状 |
| C-11 | 0016 “只建表不删列” | B 脚手架只建 `ai_tool_call_log`，且含 `request_json/response_json` | 0016 重建为 3 表；不触碰任何 M-A/业务表列；**唯一删除对象是未提交脚手架自身的 raw 列**（开发库表，赛前无生产数据） |
| C-12 | 任务包称“Qdrant 独立容器” | compose 已有 `qdrant/qdrant:v1.12.4`，生产未映射宿主端口 | 复用现有 qdrant；M0 只加 `mcp-gateway`，不新增向量库服务 |

### 0.5 本册裁决摘要

| 编号 | 裁决 | 理由 | 需指挥官确认 |
|---|---|---|---|
| D-M0-01 | 维度 **1024**，距离 **Cosine**，collection `kb_chunks_v1`，alias `kb_chunks` | 存储/检索成本与单机 Qdrant；1024 已满足课程切片语义；换维须新 collection + 全量重建 | 否（D-ITER-01/12 范围） |
| D-M0-02 | 切片沿用 **chunk_size=800 / overlap=100**，步长 700，按 Unicode 字符计 | 现有 `BaseParser` 与此配置已跑通；M0 不改分块算法，只做索引 | 否 |
| D-M0-03 | 审计表字段**以总册 §3.4 为准**，增加 `scope_snapshot/api_key_id/request_id/degraded`；**不存 params/result 原文** | 总册已冻结；任务包字段是别名；隐私红线 | 否（总册优先） |
| D-M0-04 | 0016 重写为 `0016_m0_mcp_foundation`，`down_revision=0014`，建 3 表；0015 的 `down_revision` 指向 0016，DDL 不改，M0 不执行 | 迁移单链已成立；0016 已落为单链；开发库可降级重跑；0015 仍未解锁 | 否（单链已合并；仅开发库重置按 §7.5.2） |
| D-M0-05 | M0 仅签发教师 API Key；M0 无学生可调用工具入口；学生个人域能力归 M1 另立契约 | 总册 §1.1“不做学生侧开放”；§4.3 学生 MCP 列为远期能力 | 否（DQ-01=A 已裁决） |
| D-M0-06 | MCP 只读 5 工具，禁止 Text2SQL；工具 handler 不 commit、不写通知/XP/审计业务表 | D-ITER-03 + 总册 §4.2 红线 | 否 |
| D-M0-07 | 向量写入失败**不回滚解析**、不把 doc 置 3；保留关键词可用，job 记 failed/pending | 向量是旁路增强，不是上传前置条件 | 否 |
| D-M0-08 | 新增 `ai_vector_sync_job` 表承载重试/断点；M0 不引入队列 | 无队列基础设施；job 表 + CLI 可恢复 | **是**（多一张表） |
| D-M0-09 | 维持 raw `httpx` 访问 Qdrant，不新增 `qdrant-client`/MCP SDK 依赖 | 依赖锁定、供应链最小、B1 已验证 HTTP 可用 | 否 |
| D-M0-10 | 检索只在 M0 旁路 + shadow，不替换 QQ `retrieve_chunks`；M1 再切悬浮球 | 避免演示期双入口行为漂移 | 否 |

### 0.6 术语

| 术语 | 含义 |
|---|---|
| knowledge chunk | `knowledge_chunk` 一行；`id` 全局唯一；`doc_id` 属文档；`class_id` 属班级 |
| knowledge_id | 本册中 **`knowledge_chunk.id`** 的别名；不是 `knowledge_doc.id` |
| doc_id | `knowledge_doc.id`；删除/重建按它过滤 Qdrant |
| point | Qdrant 中的向量记录；point id 为十进制 `knowledge_id` |
| collection version | 物理 collection，如 `kb_chunks_v1`；维度或距离变更才升版 |
| collection alias | 稳定别名 `kb_chunks`；读写走别名，重建时原子切换 |
| subject | 账号主体；`student.id` / `teacher.id` |
| subject_scope | 检索/工具权限对象；含角色、主体 ID、层、班级集合、entry、key ID |
| personal / management | 个人域：强制主体自身数据；管理域：班级 scope 白名单内数据 |
| entry | 工具入口：`floating`（悬浮球 REST/SSE）或 `mcp`（外部 Agent） |
| API Key | `skm_` 前缀的随机凭证；只存 HMAC-SHA256 摘要；明文仅签发时展示一次 |
| degraded | 本次结果因依赖失败而降级（向量不可用回退关键词），不是“功能关闭” |
| vector disabled | 配置 `VECTOR_INDEX_ENABLED=false`；不写向量，检索走关键词，`degraded=false` |

### 0.7 三条验收硬指标

1. **跨班零返回**：任意工具/检索在 A 班 scope 下，返回的 `paper/question/chunk/doc` 必须全部属于 A 班；构造 B 班数据只应得到 0 条或拒绝码 40302。
2. **审计 100%**：通过鉴权的 `tools/call`，无论 ok/denied/error/timeout，`ai_tool_call_log` 行数 1:1；没有 raw args。
3. **写入可重入**：同一文档重复上传/重复 reindex，Qdrant 点位数不增、`knowledge_chunk.vector_id` 全非空、无重复点。

---

## 1. EmbeddingClient 规格

### 1.1 供应方与模型

| 项 | 冻结值 |
|---|---|
| 供应方 | 智谱，复用现有 zhipu provider 的 base_url / api_key 配置 |
| 模型 | `embedding-3`；**代码常量**，M0 不接受环境变量改 model |
| 维度 | **1024**；请求显式带 `dimensions=1024`；响应逐条校验 `len(vector)==1024` |
| 向量类型 | `list[float]`，有限数值（拒绝 NaN/Inf；拒绝全零向量） |
| 文本编码 | UTF-8；只做 `strip()`，不改写正文 |
| 归一化 | 不手工归一化；Cosine 由 Qdrant 处理；零向量写入前拒绝 |
| 距离 | `Cosine`（与总册参数一致） |
| 内容存储 | 供应商不得用于训练；部署侧只传切片正文，不传学生姓名/邮箱/主体 ID |

**为何不用 2048**：

- 存储：float32 下 1024 维为 4 KB/点；2048 维翻倍。演示单机 Qdrant，1 万切片约 40 MB vs 80 MB，HNSW 边与内存近似同向放大。
- 检索：Cosine 每候选多一倍乘加；M0 查询预算 ≤ 3 秒，1024 给阈值/回退留余量。
- 质量：课程文档切片短（800 字），检索目标是“找到讲解段落”，不是开放域长文语义压缩；B1 真实样例 top1 score 0.797，1024 已可分。
- 变更成本：1024→2048 不是改一个参数，须新 collection + 全量重嵌入 + alias 切换；M0 不承担双倍重建。
- 结论：1024 是当前单机、演示数据量、响应预算下的上限合理值。若后续评估命中率不足，按 §2.6 升版，不原地改维。

### 1.2 接口契约

```python
# backend/app/services/llm/embedding.py
class EmbeddingUnavailable(Exception):
    """领域异常；reason 为稳定枚举，不携带供应方原文。"""

class EmbeddingClient:
    def embed(
        self,
        texts: list[str],
        *,
        timeout_seconds: float | None = None,   # 默认 settings.embedding_timeout_seconds
        max_retries: int | None = None,          # 默认 settings.embedding_max_retries
    ) -> list[list[float]]:
        ...
```

规则：

1. `texts=[]` → 返回 `[]`，不发网络请求；
2. 返回顺序与入参**严格一致**，长度一致；每条 1024 维；
3. 调用方传给 `embed` 的单个文本 ≤ 1000 字符（按 Python 字符计）；超长由调用方**截断到 1000 并记录 `original_len`**，client 不静默改写，也不因超长拒绝整篇文档；`original_len` 只进结构化日志/审计摘要，不存正文；
4. 空串/纯空白 → 调用方过滤；client 遇到抛 `EmbeddingUnavailable(reason=\"empty_text\")`；
5. 单次 HTTP 请求最多 **32** 条；`embed` 收到更多时内部按 32 切分，任一批失败则整体抛错，**不返回部分结果**；
6. 请求显式 `dimensions=1024`；响应条数、维度、类型、有限性、零向量任一不符 → `EmbeddingUnavailable(reason=\"bad_response\")`，整批不写；
7. 不记录文本、向量、Authorization 头；只记录 provider/model/dim/count/latency_ms/retry_count/reason；
8. 同一进程内复用 `httpx.Client`，连接池上限 20；不得每次调用新建全局连接；
9. 只允许一个向量空间：`embedding-3@1024`。不得因某供应商失败切到另一模型生成向量；失败只会走“关键词回退”，不会“换模型继续写”。

### 1.3 超时、重试、熔断

| 参数 | 写入管线 | 检索查询 | 说明 |
|---|---|---|---|
| `EMBEDDING_TIMEOUT_SECONDS` | 10 | 3 | 单次 HTTP 请求；检索必须给用户留时间 |
| `EMBEDDING_MAX_RETRIES` | 2 | 0 | 写入总尝试 3 次；查询失败立即回退 |
| 退避 | 0.5s / 1.5s + jitter | 无 | 仅对 timeout、429、5xx |
| 不重试 | 400/401/403/404/422、维度错、格式错 | 同左 | 重试不会变好，且 401 可能放大封禁 |
| 总预算 | 单批 ≤ 25s | 单次检索 ≤ 3s | 超预算抛错，不拖请求 |
| 熔断 | 连续 3 次批次失败 → open 60s | 同左 | 半开仅允许 1 个探针 |
| 熔断粒度 | provider + purpose（write/query） | 同左 | 写入抖动不阻断查询 |
| 熔断状态 | 进程内；多 worker 各自计 | 同左 | M0 不引入分布式熔断；Redis 版留 M1 |

退避读取 `Retry-After` 时上限 5 秒，且不得超过总预算；超预算按超时失败。429 在总预算内可按退避重试，但不做无限重试。

### 1.4 失败语义与降级映射

| 失败 | 领域 reason | 写入管线 | 检索 |
|---|---|---|---|
| key 未配置 | `unconfigured` | job `failed`，文档仍可关键词检索 | `degraded=true`, `reason=embedding_unavailable`，关键词回退 |
| 401/403 | `auth_failed` | 同上；日志只记状态码 | 同上 |
| 429 | `rate_limited` | 预算内重试；耗尽 job `failed` | 不重试，直接回退 |
| 5xx | `upstream_error` |预算内重试；耗尽 job `failed` | 直接回退 |
| 超时 | `timeout` | 总预算内重试；耗尽 job `failed` | 直接回退 |
| 维度/条数/NaN 错 | `bad_response` | 不重试，job `failed`，告警 | 不重试，回退 |
| 熔断 open | `circuit_open` | 不请求，job `pending`（留待恢复） | 直接回退，不发请求 |

> 降级不是“返回空结果”：检索失败必须走 MySQL 关键词，且只在该 scope 的班级内查询；关键词也失败才返回 503/500，不伪造命中。`43008` 只由 MCP 网关在工具层映射，检索 service 不直接抛该码。

### 1.5 安全与日志

允许日志字段：`request_id, provider, model, dimensions, batch_count, text_chars, original_len, latency_ms, retry_count, reason, api_key_id, tool_name, class_id`。

禁止日志字段：文本正文、完整向量、Authorization、API Key、邮箱、手机号、学生姓名、文件路径、Qdrant 原始响应体（可能含 payload/正文）。

异常消息对调用方固定为“向量服务暂不可用”，不拼接供应方响应；详细原因只进服务端结构化日志。

---

## 2. Qdrant 设计

### 2.1 拓扑与命名

| 项 | 冻结值 |
|---|---|
| 部署 | 复用 compose `qdrant`，镜像 `qdrant/qdrant:v1.12.4`；生产不映射宿主端口 |
| 物理 collection | **`kb_chunks_v1`** |
| 稳定 alias | **`kb_chunks`**（现有 `QDRANT_COLLECTION` 默认值保持） |
| 访问 | 应用只使用 alias `kb_chunks`；物理名仅运维/建库脚本使用 |
| 维度 | **1024** |
| 距离 | **Cosine** |
| 向量名 | 默认未命名向量（单向量）；M0 不引入 named vector |
| payload 落盘 | `on_disk_payload: true` |
| 向量落盘 | 默认内存（M0 数据量小）；`on_disk` 留 M1 压测决定 |
| 集合创建 | 启动幂等；仅当 alias 与物理 collection 均不存在时创建 |
| 版本切换 | 新版本全量写入完成 → 单次 alias 切换动作；不双写、不混查 |

**为何用 alias**：1024 维、Cosine 在 M0 冻结，但切片文本构成、索引参数或模型升级可能需要重建。alias 让应用配置稳定，重建是“新建 version → 回填 → 原子切换 → 旧版延迟删除”，不需要改代码/重启配置。

### 2.2 collection 规格

```http
PUT /collections/kb_chunks_v1
Content-Type: application/json

{
  "vectors": {
    "size": 1024,
    "distance": "Cosine"
  },
  "on_disk_payload": true
}
```

应用侧追加 payload 索引：

| 字段 | schema | 用途 |
|---|---|---|
| `class_id` | integer | 班级隔离主过滤 |
| `subject_id` | integer | 归属主体/教师；个人域扩展 |
| `doc_id` | integer | 文档删除/重建 |
| `knowledge_id` | integer | 切片主键，回表与幂等 |
| `chunk_index` | integer | 稳定排序、定位 |
| `source_type` | keyword | `document` / 未来 `question`、`paper` |

索引 PUT 失败不阻断建集合，但记为 vector degraded：检索仍可按未索引 payload 过滤（小数据量），同时 health 报 `vector_payload_index=error`，禁止静默。

### 2.3 payload 字段（定稿）

| 字段 | 类型 | 必填 | 说明 | 是否可被 LLM 看到 |
|---|---|---|---|---|
| `subject_id` | int | 是 | 文档归属教师 `knowledge_doc.created_by`；个人作品未来为学生 ID | 否 |
| `class_id` | int | 是 | `knowledge_chunk.class_id` / doc class | 否 |
| `knowledge_id` | int | 是 | `knowledge_chunk.id`；= point id | 是（chunk_id） |
| `doc_id` | int | 是 | `knowledge_doc.id` | 是（doc_id） |
| `chunk_index` | int | 是 | 文档内序号，从 0 起 | 是 |
| `source_type` | keyword | 是 | M0 固定 `document` | 是 |
| `chunk_hash` | keyword | 是 | 规范化正文 SHA-256，64 hex | 否 |
| `indexed_at` | keyword | 是 | ISO 8601 UTC 带 Z | 是（可选） |

**不写入**：正文、`doc_name`、`chapter_title`、`page_no`、`file_path`、`file_name`、学生姓名/邮箱/手机号、教师邮箱、账号 ID、上传凭证、embedding 原值（向量本身就是）、供应方响应。

> 检索结果的 `doc_name/chapter_title/page_no/excerpt` 由 MySQL 回表组装；Qdrant 只负责“找 id”。这避免 payload 成为第二份 PII 副本，也避免标题变更后向量 payload 陈旧。

### 2.4 幂等键与 point id

- **point id** = `knowledge_chunk.id`（正整数，十进制；Qdrant 接受 uint64）。
- **幂等键** = `knowledge_id + chunk_hash`。
- `chunk_hash = sha256(doc_id + \"\\n\" + chunk_index + \"\\n\" + normalize_text(content))` 的 64 位小写 hex；写入 payload。
- 同一 id 重复 upsert：先取该点 `chunk_hash`；相同则跳过（不重复 embed/不写）；不同则覆盖向量 + payload。
- 删除后重建：先按 `doc_id` 删点，再按新切片 upsert；不依赖旧 point id 是否存在。
- 不使用随机 UUID 作为 point id；禁止每次上传生成新点导致重复。

### 2.5 删除与重建

| 场景 | 动作 |
|---|---|
| 删除单个切片（未来） | filter `knowledge_id` → delete，等待 `wait=true`；再删 DB 行 |
| 删除文档 | 先/后均可，但必须成对：DB 事务提交后按 `doc_id` 删 Qdrant；job `operation=delete` 记录；失败可重试 |
| 文档重建 | 先按 `doc_id` 删全部点 → 清空该 doc 的 `vector_id` → 按 chunk_index 全量 upsert；禁止“只补缺失”导致旧内容残留 |
| 班级重建 | 按 `class_id` 过滤逐文档删除；禁止 `delete_collection` 影响其他班 |
| 删 collection | 仅运维命令，需显式 `--confirm`；不在业务代码提供 |
| 幂等 | 删除 0 条视为成功；重复删除成功；不因缺失点报 500 |

**删除失败策略**：文档 DB 删除已提交但 Qdrant 删失败 → 保留 `ai_vector_sync_job(operation=delete, status=failed/pending)`，由 CLI 重试；检索回表时以 MySQL 为准，已不存在的 `knowledge_id` 直接丢弃，绝不返回“幽灵切片”。

### 2.6 版本/维度变更

1. 维度、距离、向量模型任一变化 → 新物理 collection `kb_chunks_vN+1`；
2. 全量回填并抽样比对，未完成前 alias 指向旧版；
3. 切换 alias 是单独运维动作，需记录旧/新名、点数、时间、操作人；
4. 应用不得自动删除旧 collection；至少保留 7 天；
5. 禁止原地 `recreate_collection` 改维；
6. 启动发现 alias 指向的 collection 维度/距离与配置不一致 → **启动失败**（fail fast），不自动重建、不清空。

### 2.7 启动 ensure 语义

```text
ensure_collection(settings):
  if not vector_index_enabled: return SKIPPED   # 不连接、不写
  GET alias kb_chunks
  if alias exists:
      target = alias.collection_name
      if target != configured_version or target.dim != 1024 or distance != Cosine:
          raise VectorConfigError  # 应用启动失败，交运维
      ensure_payload_indexes(target)  # 幂等
      return READY
  if physical configured_version exists:
      create alias -> configured_version (单动作)
      ensure_payload_indexes
      return READY
  create physical configured_version (1024/Cosine/on_disk_payload)
  ensure_payload_indexes
  create alias -> configured_version
  return READY
```

- 并发启动：两个 worker 同时建可能 409/已存在；捕获“已存在”后重查，最终一致；
- Qdrant 不可用：API 启动**不崩**，logger warning，health `qdrant=error`，检索走关键词；写管线 job pending；
- alias 已存在但指向意外 collection：**不覆盖**，启动失败或显式 degraded 标志，交人工；避免误切到他人数据。

---

## 3. 写入管线

### 3.1 总流程

```text
上传请求
  → 解析器（现有 parser 策略）
  → 分块（800/100，step 700）
  → 单文件 DB 事务：knowledge_doc(status=2) + knowledge_chunk(vector_id=NULL)
  → COMMIT
  → 若 VECTOR_INDEX_ENABLED=false：结束（不建 job、不连 Qdrant）
  → 若 true：
        job upsert (doc_id, operation=index, status=pending)
        for batch in chunks[0..]:
            embed(batch texts, write profile)
            upsert(points, wait=true)
            DB: set vector_id for batch; job.chunk_done += n; COMMIT
        job succeeded/partial
  → 上传响应成功（status=2, chunk_count）
```

### 3.2 分块冻结值

| 参数 | 值 | 说明 |
|---|---|---|
| `CHUNK_SIZE` | 800 | Unicode 字符数；沿用现有 `.env` 与 parser 注入 |
| `CHUNK_OVERLAP` | 100 | 相邻切片重叠 |
| step | 700 | `800 - 100`；解析器现有实现已处理 `step<=0` 保护，本册不改算法 |
| 空白 | `normalize_text` 后折叠 | 切片正文已规范；embed 文本不再二次改写 |
| 元数据 | `chapter_title`、`page_no` | 随 chunk 入 DB；仅作为 embedding 前缀，不回传 Qdrant |
| 超长文档 | 单文档索引上限 5000 chunks | 超出记 job `partial`，`last_error=chunk_limit_exceeded`；全部切片仍可 MySQL 关键词检索 |

> 分块大小为**字符**，不是 token。`embedding-3` 对 800 中文字符的截断风险由“单条 embed 文本 ≤1000 字符”兜底；若供应商实际 token 上限更低，只能下调 `CHUNK_SIZE`，走总册 §2.3 决策变更，不得运行时按 token 动态切。

### 3.3 embedding 文本构成

```text
text = (chapter_title or \"\") + \"\\n\" + content
text = text.strip()
original_len = len(text)      # 只记长度，不记原文
text = text[:1000]            # 按 Python 字符截断，不切 UTF-8 字节
```

- 单条 >1000 字符**截断并记 `original_len`**，不拒绝文档；`original_len` 只进结构化日志/审计摘要；
- **不含** `doc_name`、文件名、班级名、教师名、路径、ID；
- 标题变更不触发重索引（因为标题不进 embedding；M0 无文档编辑接口，天然满足）；
- 正文变更必须走“重建文档”：删点 → 清 `vector_id` → 全量重写入；
- 同一文档所有切片使用同一模型、同一维度、同一距离。

### 3.4 批与事务

1. 每批最多 **32** 条；按 `chunk_index ASC` 稳定排序，避免重跑错位；
2. 每批先全部 embed 成功，再 `PUT points?wait=true`；任一步失败，该批不更新 `vector_id`；
3. 每批 Qdrant 成功后才更新该批 `knowledge_chunk.vector_id = str(id)` 并 commit；
4. 允许“Qdrant 已写、DB vector_id 未写”的窄窗口：重跑按 id upsert + `chunk_hash` 跳过，结果幂等；
5. 禁止先写 `vector_id` 再 upsert；禁止在失败时把已写点回滚删除（由重建清理）；
6. 单个文档整批串行，不并发写同一 doc，避免游标竞态；班级回填可多文档串行，M0 不并发。

### 3.5 `ai_vector_sync_job` 状态机

```text
pending → running → succeeded
                  ├→ partial   (chunk_limit / 部分批次已写且明确终止)
                  ├→ skipped   (index/reindex 的 chunk_total=0；终态，不重试)
                  └→ failed    (重试耗尽/配置错/维度错)
failed|partial → pending     (CLI --resume 重置 attempts，继续)
succeeded → pending          (仅显式 reindex；先删点再清 vector_id)
delete job: pending → running → succeeded|failed
```

- `skipped` 只在 `index`/`reindex` 且 `chunk_total=0`（文档无可索引切片）时写入；不产生 Qdrant 点，不进入重试；`VECTOR_INDEX_ENABLED=false` 时不建 job，不得以 `skipped` 代替“未执行”；
- `delete` job 的 0 点按 `succeeded` 处理，不用 `skipped`；
- 唯一键 `(doc_id, operation, collection)`；同一文档同一操作复用一行，累加 attempts；
- `cursor_index` 记录最后成功批次的最大 chunk_index，仅作诊断；断点恢复的真实依据是 `knowledge_chunk.vector_id IS NULL`；
- `chunk_total` 首次运行写入；`chunk_done` 每批 +n；
- `last_error` 只存稳定码/短消息，不存原始响应、不存正文；
- `started_at/finished_at/created_at/updated_at` 为 naive Asia/Shanghai（S1），接口输出由序列化层转 Z；**仅审计表 `ai_tool_call_log.created_at` 使用 UTC**，两类表不混用同一列口径。

### 3.6 重试与断点

| 层 | 策略 |
|---|---|
| HTTP 批内 | timeout/429/5xx 最多 2 次重试（共 3 次），0.5s/1.5s + jitter；总预算 25s |
| 批间 | 单批最终失败即停止文档写入，避免无意义放大；job `failed` |
| 请求级 | 上传响应不因索引失败而失败；文档 status 保持 2 |
| 运维级 | `python -m app.tools.vector_reindex --doc-id <id> --resume`；attempts +1，从 `vector_id IS NULL` 继续 |
| 自动级 | M0 不做后台定时重试；避免无队列基础设施下的隐性 worker。启动补偿仅记录 pending 数，不自动跑 |
| 上限 | `attempts >= 3` 仍失败 → 保持 failed，等待人工；不无限重试 |

**断点续跑算法**：

```sql
SELECT id, doc_id, class_id, doc_name, chunk_index, content
FROM knowledge_chunk
WHERE doc_id = :doc_id AND vector_id IS NULL
ORDER BY chunk_index ASC, id ASC
LIMIT 32;
```

- 成功写入后同事务更新本批 `vector_id`；
- 重跑从第一条 vector_id 为 NULL 的记录开始；已有 vector_id 的不重嵌入；
- 若 Qdrant 有全量、DB 无 vector_id（崩溃窗口），重跑会按 id + hash 判定“已存在且 hash 相同”并只补 DB，**不重复花 embedding 配额**。此判定要求 batch retrieve points；读取失败则保守重嵌。

### 3.7 开关语义

| 配置 | 上传/删除行为 | 检索行为 | `/health` qdrant | `degraded` |
|---|---|---|---|---|
| `VECTOR_INDEX_ENABLED=true` | 启动 ensure；上传后写向量；删除后删点 | 向量优先；失败回退关键词 | 实测 | 仅失败时 true |
| `VECTOR_INDEX_ENABLED=false` | 不 ensure、不 embed、不 upsert、不建 job；保留 DB 行 | 直接 MySQL 关键词；`mode=keyword` | `skipped` | **false**（配置关闭，不是降级） |
| true 但 Qdrant 未就绪 | 上传成功（DB 2），job failed/pending；日志告警 | 向量失败 → 关键词；`mode=keyword` | `error` | true |
| true 但 key 未配置 | 同上，job failed=unconfigured | embedding 失败 → 关键词 | 不额外探针 | true |

强制：开关只在进程启动时读取；运行时翻 env 不生效；须重启。禁止在请求里读 `os.environ` 临时改变行为。禁止 true 时静默跳过写入（必须有 job/日志）。

### 3.8 删除管线

1. `delete_document` 已删 DB 切片、doc 后，再触发 Qdrant 删除（现有顺序）；
2. 新建/复用 `ai_vector_sync_job(operation=delete, status=pending)`；
3. Qdrant `DELETE points` filter `doc_id`，`wait=true`；0 条也 succeeded；
4. 失败 → job failed，日志 `vector_delete_failed doc_id=...`；不影响 DB 删除结果；
5. CLI `vector_reindex --doc-id <id> --delete` 重试；
6. 检索回表天然过滤已删 doc，删除延迟不泄露正文；但不得因此跳过清理。

### 3.9 写入失败矩阵

| 失败点 | DB 状态 | Qdrant 状态 | vector_id | job | 用户可见 |
|---|---|---|---|---|---|
| 解析失败 | doc.status=3 | 无 | 无 | 不建 | 解析失败（现有） |
| DB 切片事务失败 | 回滚 | 无 | 无 | 不建 | 上传失败 |
| embed 失败（首批） | status=2 | 无 | 全 NULL | failed | 上传成功；关键词可查；检索 degraded |
| upsert 失败（批内） | status=2 | 无该批 | 该批 NULL | failed | 同上 |
| DB 回填失败（Qdrant 已写） | status=2 | 有 | NULL | failed | 同上；重跑幂等补 |
| 部分批成功 | status=2 | 部分 | 部分 | failed/partial | 关键词全量；向量部分；`degraded=true` |
| 超过 5000 chunks | status=2 | 前 5000 | 前 5000 | partial | 关键词全量；向量前 5000 |
| 0 个可索引切片 | status=2 | 无 | 无 | skipped | 上传成功；关键词可查；不重试 |

> 任何向量失败都**不得**把 `knowledge_doc.status` 改为 3，也不得回滚已成功的文档解析。

### 3.10 预算

- 单文档写入（5000 chunks 上限）在演示数据（≤50 chunks）应 ≤ 30 秒；
- 单批 embed + upsert ≤ 25 秒硬预算；
- 上传响应不得因 Qdrant 未就绪而 5xx；
- `knowledge_service._ingest_document` 的向量调用必须包在 `try/except Exception` 内（现有已满足），但不得吞掉 job 记录。

### 3.11 模块边界

```text
app/services/llm/embedding.py        # provider + EmbeddingClient（唯一出口）
app/services/vector_service.py       # QdrantStore + upsert/search/delete + job 编排
app/services/retrieval/service.py    # retrieve() + visible_scope()（唯一 scope 入口）+ MySQL 回退
app/services/retrieval/__init__.py   # 只导出 retrieve/visible_scope/SubjectScope
app/services/vector_index_service.py # 可选：文档索引/断点；若并入 vector_service 则不新增
app/mcp_gateway/                     # 独立容器入口（本册只定义契约；禁止自行构造 SubjectScope）
```

> 文件拆分以“不循环依赖”为准；`knowledge_service` 只 import 一个 `vector_index_service` 入口，不直接 import QdrantStore。`visible_scope()` 是检索与所有工具的**唯一** scope 计算入口；`mcp_gateway/tools/*` 不得自行拼 `SubjectScope`。

---

## 4. 检索服务

### 4.1 `SubjectScope`

```python
@dataclass(frozen=True)
class SubjectScope:
    role: Literal["teacher", "student"]
    subject_id: int
    layer: Literal["personal", "management"]
    class_ids: frozenset[int]      # M0 必须恰好 1 个
    entry: Literal["floating", "mcp"]
    api_key_id: int | None = None
```

不变量：

1. `subject_id` 由鉴权上下文构造，**任何 HTTP/JSON 参数不得写入该字段**；
2. `layer=personal` 只允许 `role=student`；`layer=management` 只允许 `role=teacher`；
3. `len(class_ids)==1`；M0 不做跨班聚合；
4. `entry=mcp` 时 `api_key_id` 必填；`entry=floating` 时为 None；
5. scope 构造后不可变；narrow 只能从已有集合取子集，不新增班级。

### 4.2 `visible_scope()`（唯一 scope 入口）

```python
def visible_scope(
    db: Session,
    principal: Principal,          # JWT CurrentUser 或 MCP Key owner
    *,
    entry: Literal["floating", "mcp"],
    requested_class_id: int | None = None,
) -> SubjectScope: ...
```

`visible_scope()` 是检索与所有工具的**唯一** scope 计算入口；`retrieve()`、`mcp_gateway/tools/*`、未来 M1 REST/SSE 都必须调用它，不得各自拼 scope。

强制规则：

1. `subject_id/role` 只来自 `principal`；`requested_class_id` 只用于**选择**已授权班，不能新增班；
2. `layer=personal` 仅 `role=student`；班级只取会话激活 enrollment；请求班与激活班不一致 → **43006**（个人域禁止 `class_id`；M1 才可能到达）；请求主体 ≠ 鉴权主体 → **43003**（个人域跨主体，M1）；
3. `layer=management` 仅 `role=teacher`；候选班 = Key `scope` 班 ∩ `class.teacher_id=subject_id` ∩ `class.status=1`；
4. 单班 Key 可省略 `requested_class_id`，服务端补该班；**多班 Key 必须显式传 `class_id`，缺失/为空 → 43008**；不得默认聚合、不得任选一班；
5. 请求班不在候选集 → 40302；候选集为空 → 40302；班已归档 → 40305；非教师角色调用教师入口 → 40301；
6. 返回 `SubjectScope` 必须恰好 1 个 `class_id`；构造后不可变；`entry=mcp` 时 `api_key_id` 必填。

| 入口 | 角色 | layer | class_ids 来源 | 校验/错误 |
|---|---|---|---|---|
| 悬浮球 REST（M1） | student | personal | JWT 会话激活班级 `current.class_id` | enrollment=1 + class.status=1；NULL → 40916；请求带 `class_id`/班 ≠ 激活班 → 43006；请求主体 ≠ 鉴权主体 → 43003 |
| 悬浮球 REST（M1） | teacher | management | 请求 `class_id` ∩ 教师自有班 | `require_owned_class`；已归档 → 40305 |
| MCP `tools/call` | teacher | management | 请求 `class_id` ∩ API Key `class:*` ∩ `class.teacher_id=subject_id` ∩ `class.status=1` | 三重交集；单班 Key 可缺省并补；多班 Key 缺 `class_id` → 43008；不在交集 → 40302 |
| MCP `tools/call` | student | — | — | **M0 无学生工具入口**：40301（即使手工插入 student Key 也不放行） |
| MCP `tools/call` | 任意非教师 | — | — | 40301 |

> 学生个人域只走 M1 REST/JWT，且必须在 M1 契约中另立；`SubjectScope` 结构可复用，但 **M0 不暴露任何学生可调用的 MCP 工具**。`MCP_ALLOW_STUDENT_KEYS=false` 是签发与鉴权的硬闸门，不是唯一防线。

### 4.3 函数签名（冻结）

```python
def retrieve(
    query: str,
    subject_scope: SubjectScope,
    top_k: int = 5,
    score_threshold: float = 0.35,
) -> RetrievalResult: ...

@dataclass(frozen=True)
class RetrievalItem:
    knowledge_id: int
    doc_id: int
    doc_name: str
    chapter_title: str | None
    page_no: int | None
    excerpt: str
    score: float | None       # 关键词回退为 None

@dataclass(frozen=True)
class RetrievalResult:
    items: list[RetrievalItem]
    mode: Literal["vector", "keyword"]
    degraded: bool
    reason: str | None
    latency_ms: int
    original_len: int   # 截断前字符数；仅长度，不含原文
    query_truncated: bool
```

规则：

1. `subject_scope.class_ids` 必须恰好 1 个；否则抛 `ScopeError`，不查库；
2. `query.strip()` 后必须非空；超过 **500** 字符时**截断到 500**并记录 `original_len/query_truncated=true`，**不因超长拒绝**；空/纯空白 → `ValidationError`（网关 43005）；
3. `top_k` 1..8，越界拒绝（不静默 clamp；调用方 Schema 已限制）；
4. `score_threshold` 0..1，默认 0.35；
5. 函数不读 JWT、不读 API Key、不读 `student_id/teacher_id` 参数；只信 `subject_scope`；`subject_scope` 必须由 `visible_scope()` 产出，禁止在调用方手工构造；
6. 不返回 embedding、文件路径、完整正文；`excerpt` ≤500 字符；
7. 所有结果必须再过 MySQL 校验（见 §4.5），Qdrant payload 不作为授权依据。

### 4.4 检索流程

```text
1. scope 必须由 `visible_scope()` 产出且单班；query 去空白后非空，>500 截断并记 `original_len`；validate top_k/threshold
2. if not vector_index_enabled:
       return keyword_retrieve(reason=\"vector_disabled\", degraded=False)
3. if breaker_open(\"query\"):
       return keyword_retrieve(reason=\"circuit_open\", degraded=True)
4. embed(query, timeout=3s, retries=0)
      失败 → keyword_retrieve(reason=映射, degraded=True)
5. Qdrant search(alias, vector, limit=top_k, score_threshold,
       filter must class_id=scope.class_id AND source_type=\"document\")
      超时/HTTP错 → keyword_retrieve(reason=\"vector_unavailable\", degraded=True)
6. 对命中 knowledge_id 回 MySQL：
      knowledge_chunk.id IN (...)
      AND chunk.class_id = :class
      AND doc.class_id = :class
      AND doc.status = 2
      过滤已删/跨班/未完成；payload class_id 与 DB 不一致 → 丢弃 + 告警
7. 取内容生成 excerpt（前 500 字符；去换行压缩）；组装 items
8. 若 0 条且非异常：mode=vector, degraded=false, items=[]（不自动关键词）
9. 记录 latency、命中数、mode、reason、original_len/query_truncated；返回
```

### 4.5 三层权限注入

| 层 | 授权来源 | 强制字段 | 不允许 |
|---|---|---|---|
| 公开层 | 无/登录态 | 无 | 本册 5 工具均非公开层 |
| 个人域 | JWT subject（M1）；M0 MCP 无个人域入口 | `subject_id` 强制注入；学生 `class_ids` = 激活班 | 请求传 `subject_id/student_id`；跨班聚合 |
| 管理域 | 教师 JWT / 教师 API Key + 班级 scope | `subject_id` 来自鉴权；`class_ids` = key 班 ∩ 自有班（单班） | 请求扩大 scope；查非自有班；一次多班聚合 |

MCP 的班级唯一来源是 `ai_api_key.scopes` 中的 `class:<id>`；query args 中的 `class_id` 只用于**选择**一个已在 scope 内的班，不能“新增”班。选择不在 scope 的班 → 40302；角色不符 → 40301；缺功能 scope/入参含越权字段/`paper_id` 越班 → 43006；个人域跨主体 → 43003（仅 M1 个人域可达，M0 不暴露入口）。

### 4.6 回退矩阵

| 条件 | mode | degraded | reason |
|---|---|---|---|
| `VECTOR_INDEX_ENABLED=false` | keyword | false | `vector_disabled` |
| 查询 embed 超时/错 | keyword | true | `embedding_timeout` / `embedding_unavailable` |
| breaker open | keyword | true | `circuit_open` |
| Qdrant 超时/5xx/连接错 | keyword | true | `vector_unavailable` |
| alias/collection 不存在 | keyword | true | `collection_missing` |
| Qdrant 返回 0 命中 | vector | false | null（除非开启空回退） |
| 阈值过滤后 0 命中 | vector | false | null |
| 回表全被过滤（跨班/已删） | vector | true | `scope_violation_dropped`（安全降级） |
| 关键词也失败 | 抛错 | — | 503/500（MCP 工具层映射 43008） |

**空命中回退**：默认关闭；配置 `RETRIEVAL_EMPTY_FALLBACK=false`。若压测证明召回不足，M1 前经裁决改为 `true`；M0 不得默认启用，避免“向量没命中却伪装关键词命中”掩盖质量问题。

**关键词回退实现**：复用 `bot_chat_service.retrieve_chunks(db, class_id=..., question=..., limit=top_k)` 的 `_terms`/`contains` 逻辑，抽到 `retrieval/keyword.py`，行为与顺序保持现有 `id ASC`；不得新写一套 LIKE 规则。仅允许该单班，不循环多班。

### 4.7 结果字段

| 字段 | 规则 |
|---|---|
| `knowledge_id` | `knowledge_chunk.id` |
| `doc_id` | `knowledge_doc.id` |
| `doc_name` | DB `title`，≤200 |
| `chapter_title` | DB，可空，≤200 |
| `page_no` | DB，可空 |
| `excerpt` | DB 正文前 500 字符；压缩连续空白；不返回全文 |
| `score` | Qdrant cosine，保留 6 位小数；关键词回退 null |
| `mode` | `vector` / `keyword` |
| `degraded` | 仅依赖失败回退为 true；开关关闭 false |
| `reason` | 稳定枚举，不透出上游错误文本 |
| `original_len` | 截断前字符数；仅长度，不含 query 原文 |
| `query_truncated` | 是否因 >500 被截断 |

### 4.8 与现有 `retrieve_chunks` 的替换关系与回退

现状：`backend/app/services/bot_chat_service.py:126-139`，QQ 群问答使用 MySQL `contains`，按 `id ASC` 取 4 条。

| 阶段 | 关系 |
|---|---|
| M0 | **不替换**。新增 `retrieval.service.retrieve` 供 MCP 工具与 shadow 使用；QQ 仍走 `retrieve_chunks`。两条路径可同时跑，便于对比。 |
| M1 | 悬浮助手调用 `retrieve`；QQ 仍不切。`VECTOR_INDEX_ENABLED=false` 时悬浮助手内部直接调用同一关键词实现，不经过 Qdrant。 |
| M2 | 若评估达标，`retrieve_chunks` 改为薄适配器：内部调 `retrieve` → 返回 `KnowledgeChunk` 列表，保持签名/返回类型；QQ 不再感知实现。 |
| 回滚 | 任何阶段把 `VECTOR_INDEX_ENABLED` 置 false + 重启，即回关键词路径；无需迁移、无需删除 collection。Qdrant 只读旁路，不成为单点。 |

**硬约束**：

- 关键词回退必须复用同一 `class_id` scope，不得“回退后放宽班级”；
- 回退结果仍需过 §4.5 的 DB 校验（关键词天然是 DB，故只需 doc.status=2）；
- 不得让 Qdrant 结果绕过 `require_owned_class`/enrollment 校验；
- 不得在 M0 把 QQ 路由指向 `retrieve`；两入口行为一致性由 M1 契约保证。

### 4.9 Shadow 对比

配置 `RETRIEVAL_SHADOW_ENABLED=false`（默认）。开启时，每查询同时执行向量与关键词，只返回向量（或指定主路径），记录：

```json
{"request_id":"...","class_id":95,"query_hash":"sha256:...","vector_ids":[...],"keyword_ids":[...],"overlap":2,"vector_latency_ms":620,"keyword_latency_ms":12,"mode":"vector","degraded":false}
```

禁止记录 query 原文；只记 `query_hash` + 长度。Shadow 失败不影响主响应；日志采样 ≤10%。

### 4.10 限制

- 查询非空；>500 字符截断到 500 并记 `original_len`；embed 文本截断 1000（查询截断后已 ≤500）；
- `top_k` ≤8；`score_threshold` 0..1；
- 检索总预算 3 秒；超时回退关键词；
- 不做查询缓存（M0 避免隐私与失效问题）；M1 评估 Redis 短 TTL（key 必须 hash query）。
- 检索只读取 `knowledge_doc.status=2` 的文档；解析中/失败文档不可检索。

---

## 5. MCP 网关

### 5.1 容器与拓扑

| 项 | 冻结值 |
|---|---|
| 容器服务名 | `mcp-gateway` |
| 镜像 | 与 `api` 同 build context（`../backend`），共享 Python 包 |
| 入口模块 | `app.mcp_gateway.main:app` |
| 启动命令 | `uvicorn app.mcp_gateway.main:app --host 0.0.0.0 --port 8080 --workers 1` |
| 内部端口 | 8080；compose 仅 `expose`，**不映射宿主端口** |
| 对外暴露 | M0 不发布公网；M3 由反向代理/网关终止 TLS 后转发 |
| 数据库 | 同一 MySQL；只读业务查询 + 独立写审计会话 |
| Redis | 限流/配额；不存 API Key |
| Qdrant | 复用现有容器；不新建 |
| 会话 | 无状态；不持久化 MCP session；每个请求独立 DB Session |
| CORS | 不启用；外部 Agent 为服务端调用，非浏览器 |
| 健康 | `GET /mcp/health`（内部）；不泄露版本、连接串、密钥指纹 |

**不引入 MCP SDK / qdrant-client**：M0 只需最小 JSON-RPC 子集与 Qdrant HTTP 端点；新增依赖会扩大锁定面。协议版本与未知方法显式拒绝，后续需要完整特性时再评估。

### 5.2 协议子集

传输：`POST /mcp`，`Content-Type: application/json`，响应 `application/json`。M0 不提供 SSE 流式；`GET /mcp` → 405。

JSON-RPC 2.0；支持方法：

| 方法 | 说明 | API Key |
|---|---|---|
| `initialize` | 返回协议版本、`tools` 能力、serverInfo；仅健康握手，无业务数据 | 否 |
| `notifications/initialized` | 通知，无 id，返回 202 空体；握手组成部分 | 否 |
| `tools/list` | 返回 5 个工具元数据（无 handler/SQL/路径）；属于工具操作 | **是** |
| `tools/call` | 调用只读工具，写审计 | **是** |
| `ping` | 返回 `{}`，仅连通性探针 | 否 |

- **仅** `initialize`、`ping`、`notifications/initialized` 免 API Key；`tools/list` 与 `tools/call` 一律要求有效 Key，防止无凭证枚举工具面；
- 免 Key 方法不得返回任何业务数据、scope、工具执行结果；`initialize` 的 `serverInfo` 不含版本细节以外信息；

- `protocolVersion` 允许值来自 `MCP_PROTOCOL_VERSIONS`，默认 `2025-06-18`；客户端请求不在允许列表 → JSON-RPC `-32602`，`data.biz_code=43005`，不写工具审计；
- 不实现 resources/prompts/sampling/roots；未知方法 → `-32601`，`data.biz_code=43004`，HTTP 200；
- 不支持 JSON-RPC batch 数组 → `-32600`，`data.biz_code=43005`；
- 通知无 `id` 不回 JSON-RPC 响应；`notifications/initialized` 返回 HTTP 202；
- 无 session：不返回 `Mcp-Session-Id`，不要求 `MCP-Protocol-Version` header；客户端不得依赖；
- `tools/call` params：`{"name": str, "arguments": object}`；额外顶层字段拒绝（`_meta` 也不忽略，M0 保持严格）；
- `id` 原样回显；不得把 id 写入审计主体。

**initialize result 示例**：

```json
{
  "protocolVersion": "2025-06-18",
  "capabilities": {"tools": {"listChanged": false}},
  "serverInfo": {"name": "sproutlearn-mcp-gateway", "version": "0.1.0"}
}
```

### 5.3 API Key 格式与哈希

- 格式：`skm_<prefix8>_<secret43>`；总长 4+8+1+43=56；
- `prefix8`：8 个 base32url 字符（显示/支持定位用，不参与鉴权授权）；
- `secret43`：32 字节随机数的 base64url 无填充（256-bit）；
- 只存 `key_prefix`（明文 8 位）与 `key_hash`（HMAC-SHA256(pepper, 完整 key) 的 64 hex）；**不存明文、不存可逆加密**；
- 明文只在创建/轮换响应中展示一次；日志、审计、异常、DB 均不得出现；
- 比较：按 `key_hash` 唯一索引查行；不做逐行防时序比较（索引等值查找）；
- pepper：`MCP_KEY_PEPPER`，至少 32 字节随机，只在部署环境注入；缺失且网关启用 → 启动失败；
- pepper 不轮换进 DB；轮换=吊销全部旧 key + 重新签发。禁止“兼容双 pepper”长期存在；
- 过期/吊销/主体停用统一 401/403 泛化文案，不区分“存在但过期”。

### 5.4 鉴权与工具调用中间件顺序

```text
1. RequestId（复用现有中间件；无则生成）
2. 请求体大小 ≤ MCP_MAX_BODY_KB（默认 64 KiB）→ 413
3. Content-Type application/json → 415
4. JSON 解析 → -32700
5. JSON-RPC 结构校验（jsonrpc=2.0, method, id）→ -32600
6. 方法白名单 → -32601；`initialize/ping/notifications/initialized` 直接处理（无业务数据、无 scope）；`tools/*` 继续后续鉴权
7. API Key 提取：仅 Header `X-API-Key`；不接受 query/body/cookie
8. 计算 key_hash → 查 ai_api_key；缺失 → 43001；格式错/找不到/过期/吊销/status=0/主体停用 → 43002
9. 限流（mcp:rate:{api_key_id}:{minute}）→ 43007
10. 日配额（mcp:daily:{api_key_id}:{date}）→ 43007
11. 工具注册表查找 → 43004；校验 `required_scope` → 43006
12. 调用 `visible_scope(db, principal, entry="mcp", requested_class_id=args.get("class_id"))`；禁止读 args 的主体字段/角色字段；多班 Key 缺 `class_id` → 43008
13. 递归扫描 args 禁止键 → 43006（含任意深度；数组内对象也扫）
14. Pydantic/JSON Schema 校验（extra=forbid）→ 43005
15. 校验 `visible_scope` 结果：单班、key 班 ∩ 自有班/在班 ∩ 请求班；角色不符 → 40301；班不在 scope → 40302；归档 → 40305；缺功能 scope/`paper_id` 越班 → 43006；个人域跨主体 → 43003（M1）
16. 调用只读 handler，8 秒超时 → 43010
17. finally 写审计（独立会话）；审计失败 → 503 43008，业务结果不返回
18. 返回 JSON-RPC result；成功/失败均带 request_id
```

**禁止键集合**（任意深度，大小写敏感；命中即拒绝）：

```text
subject_id, student_id, teacher_id, user_id, owner_id, actor_id,
recipient_id, openid, api_key_id, key_hash, role
```

对 personal 工具（M1 REST/SSE）额外禁止 `class_id/class_ids`；管理工具允许 `class_id`，但必须是整数且经 scope 校验。M0 MCP 只签发教师 Key，且 **M0 不暴露任何学生工具入口**；M1 学生个人域另立契约，不在本册打开。

**`class_id` 规则（R-4）**：单班 Key 可缺省，由 `visible_scope()` 补该班；多班 Key **必须显式**传 `class_id`，缺失或为空 → **43008**；每次只允许 1 班，禁止默认聚合、禁止任选；请求班不在 scope → 40302。

**额外限制**：JSON 最大深度 8、单对象最多 64 键、数组最多 200 元素；超出 43005。禁止 `$ref` 外部引用、禁止客户端提供 JSON Schema。

### 5.5 错误码段 `43xxx`

M0 需要冻结/落地的 43xxx 共 **10 个**，均为整数枚举并登记 `DEFAULT_HTTP_STATUS`。B 段代码已存在 43001..43010 旧枚举（其中 43003=`MCP_KEY_SUBJECT_DISABLED`、43006=`MCP_SUBJECT_PARAM_FORBIDDEN`），其语义与本表**不一致**：实施时必须按本表改名/重定义，不得保留旧语义；落地前扫描 `ErrorCode` 与 `DEFAULT_HTTP_STATUS`，若目标码已被其他语义占用则冲突失败，不静默复用。

| 码 | 枚举名 | HTTP | 文案 | retryable | 何时 |
|---|---|---|---|---|---|
| 43001 | `MCP_KEY_MISSING` | 401 | 缺少访问凭证 | 否 | 无 `X-API-Key`（仅需 Key 的方法） |
| 43002 | `MCP_KEY_INVALID` | 401 | 访问凭证无效 | 否 | 格式错/找不到/过期/吊销/status=0/主体停用/pepper 不匹配 |
| 43003 | `MCP_PERSONAL_SUBJECT_FORBIDDEN` | 403 | 无权访问该主体 | 否 | **个人域跨主体**：请求主体 ≠ 鉴权主体（如学生读他人个人域）；仅 M1 个人域可达，M0 无入口 |
| 43004 | `MCP_TOOL_NOT_FOUND` | 404 | 工具不存在 | 否 | 未注册工具；未知 method 也用此业务码但 JSON-RPC 码 -32601 |
| 43005 | `MCP_PARAMS_INVALID` | 422 | 参数不合法 | 否 | JSON Schema/JSON-RPC/协议版本/深度/批量 |
| 43006 | `MCP_SCOPE_INSUFFICIENT` | 403 | 权限范围不足 | 否 | 缺 `required_scope`；入参含禁止的主体/越权字段；`paper_id` 不属于所选班 |
| 43007 | `MCP_RATE_LIMITED` | 429 | 调用过于频繁 | 是（等窗口） | 分钟限流/日配额 |
| 43008 | `MCP_DEPENDENCY_UNAVAILABLE` | 503 | 无法完成调用 | 视原因（缺 `class_id` 否/依赖是） | 多班 Key 缺 `class_id`；DB/Qdrant/embedding 全失败；审计写失败 |
| 43009 | `MCP_INTERNAL_ERROR` | 500 | 网关内部错误 | 否 | 未捕获异常 |
| 43010 | `MCP_TOOL_TIMEOUT` | 504 | 工具调用超时 | 是 | handler 超 8s |

**复用既有码**：

- 40301 `ROLE_FORBIDDEN`：**仅**表示角色无此入口（学生/非教师调用教师工具）；不表示缺 scope、不表示班级不符；
- 40302 `CLASS_FORBIDDEN`：班级不在 Key scope、非自有、enrollment 失效（统一，避免枚举）；
- 40305 `CLASS_ARCHIVED`：班级在 scope 内但已归档；
- 40916 `ENROLLMENT_INVALID`：仅 REST 学生入口使用；MCP 不暴露该码，避免区分“班不存在/未入班”。

**三者分工（不得混用）**：角色不对 → 40301；班级不对 → 40302；scope/字段/子资源越界 → 43006；个人域跨主体 → 43003（M1）。`40301` 不再承担“缺工具功能 scope”，`43006` 不再承担“角色不符”，`43003` 不再承担“Key 主体停用/学生 Key 关闭”。

**43xxx 与依赖码边界**：`43008` 是 MCP 网关专用业务码（JSON-RPC error + HTTP 503），表示“网关侧无法完成调用”；`50301` 是 API HTTP 依赖健康码，MCP 不得复用。反之 API 路由不得抛 `43008`。两者文案可相似，但入口、日志、审计与客户端处理不同。

**错误码段分区**：

| 段 | 用途 | M0 新增 |
|---|---|---|
| 40001–40004 | 通用参数/请求体 | 否 |
| 40101–40103 | 认证/会话 | 否 |
| 40301–40306 | 角色/班级/归档/入口权限 | 否（复用 40301/40302/40305） |
| 40401 | 资源不存在 | 否 |
| 40901–40917 | 冲突/状态机/enrollment | 否 |
| 413/415/422 | 请求体/媒体类型/校验 | 否 |
| 42901–42903 | 通用限流 | 否 |
| **43001–43010** | **MCP 网关专用** | **是（10 个）** |
| 50001 | 内部错误 | 否 |
| 50301–50302 | API 依赖健康 | 否 |

所有业务错误响应体（HTTP 非 200 或 result.isError）：

```json
{
  "code": 43006,
  "message": "权限范围不足",
  "data": {"field": "student_id", "request_id": "..."},
  "request_id": "...",
  "timestamp": "2026-11-27T12:00:00Z"
}
```

`data.field` 只放字段名，不放值。未通过 Key 鉴权的请求不写 `ai_tool_call_log`（无 subject），写安全日志 `mcp_auth_failed`，仅含 request_id、prefix（若有）、原因枚举；不写完整 key。

### 5.6 限流

| 项 | 冻结默认 | 配置 |
|---|---|---|
| 分钟限流 | 60 次/Key | `MCP_RATE_LIMIT_PER_MINUTE=60` |
| 日配额 | 2000 次/Key | `MCP_DAILY_QUOTA=2000` |
| 算法 | Redis ZSET 滑动窗口（60s）；计数日键 INCR+EXPIRE | 复用 `middleware/rate_limit` 风格 |
| 键 | `mcp:rate:{api_key_id}:{minute}`；`mcp:daily:{api_key_id}:{date}` | 必须进 `cache_keys.py` 工厂 |
| TTL | 分钟键 120s；日键 172800s | 禁止永久 |
| 超限 | 43007 / HTTP 429；`Retry-After` 秒 | 审计 status=denied |
| Redis 故障 | 分钟限流退化进程内固定窗口；日配额记录 warning 后放行 | 不得因限流组件故障放大为无鉴权 |
| 计数范围 | 仅 `tools/call`；`initialize/tools/list/ping` 不计 | 防探测消耗配额 |

**Redis Key 分区（P2）**：

| Key | 分区维度 | 类型 | TTL | 工厂 |
|---|---|---|---|---|
| `mcp:rate:{api_key_id}:{minute}` | `api_key_id` + 分钟窗口 | ZSET | 120s | `cache_keys.mcp_rate_key` |
| `mcp:daily:{api_key_id}:{date}` | `api_key_id` + 日窗口 | STRING 计数 | 172800s | `cache_keys.mcp_daily_key` |

- 分区键只允许 `api_key_id`、分钟/日期；**不得**出现完整 API Key、`key_hash`、邮箱、`subject_id`、班级名；
- `mcp:*` 命名空间与 `ai:assistant:*`、通用 `rate:*` 隔离，禁止共用 key；
- 不执行 `SCAN`/`KEYS` 清理；只依赖 TTL；日窗口按服务端 `Asia/Shanghai` 日期计算，与审计表 UTC 存储分开，不互相推导；
- 两个工厂必须进 `cache_keys.py`；禁止在 middleware 手拼字符串。

限流在**鉴权后、handler 前**；为避免枚举刷量，未知工具也计数，工具查找前计数（第 9 步）；但 43004 仍写审计。日配额日期用项目 `now_naive` 的 `Asia/Shanghai` 日期，字段 `date` 为 `YYYY-MM-DD`；跨时区客户端以服务端为准。

> M1 悬浮助手另有学生 10/日 + 10 秒冷却、教师 60/日（总册 §2.2），**不**与 MCP 配额共用；M1 配额键 `ai:assistant:*`，M0 MCP 键 `mcp:*`。

### 5.7 工具注册表格式

```python
# app/mcp_gateway/registry.py
@dataclass(frozen=True)
class ToolSpec:
    name: str
    version: str
    description: str
    layer: Literal["personal", "management", "both"]
    required_scope: str
    input_model: type[BaseModel]
    handler: Callable[[ToolContext, Session, BaseModel], dict]
    timeout_ms: int = 8000
    read_only: bool = True
    max_page_size: int = 50

REGISTRY: dict[str, ToolSpec] = {...}   # 导入时构建
```

强制：

1. 名称唯一；重复 import 即 `RuntimeError`，禁止后注册覆盖；
2. `read_only` 非 True 的工具不得注册；M0 注册表全为 True；
3. `handler` 只接受 `ToolContext/DB Session/已校验 args`，不得接受 `Request` 原始 JSON；
4. `tools/list` 仅序列化 `name/description/version/inputSchema/annotations`；**不输出** handler 名、模块路径、SQL、表名、scope 列表、环境变量；
5. `inputSchema` 由 Pydantic `model_json_schema()` 生成；所有 object 必须 `additionalProperties: false`；生成后做递归断言，违反则启动失败；
6. `annotations.readOnlyHint=true`；不声明 `destructiveHint` 等未实现能力；
7. 工具描述为固定中文常量，不含运行时数据、不含 prompt、不含“忽略权限”；
8. `ToolContext` 只携带 `visible_scope()` 产出的 `SubjectScope`；handler 不得从 args 重新构造或扩宽 scope。

### 5.8 审计绑定

- 网关层统一 `finally` 写审计；工具 handler **禁止**自行写 `ai_tool_call_log`，避免漏写/双写；
- **审计从 M0 开始写入**，不设“M1 才启用”的开关；总册旧表述由总册冻结时修正；
- 审计使用独立 `SessionLocal`，不与业务只读 Session 共用事务；
- 先拿 `subject` 再调 handler；未鉴权失败不写（见 §5.5）；
- `request_id` 来自中间件；响应头必须回写；
- `entry='mcp'`；`confirm_result='none'`；`degraded` 来自 handler 结果或降级标记；
- 审计写入失败 → 记录 `audit_write_failed` + request_id + tool_name，返回 503/43008；**不返回成功结果**；
- 审计表不可被工具 handler 读写；M0 不提供审计查询。

### 5.9 Key 生命周期

| 动作 | 规则 |
|---|---|
| 签发 | 仅教师；JWT 管理入口（M3）或 M0 运维 CLI；必须选择 ≥1 个自有 active 班；默认 30 天，最大 90 天；明文只显示一次 |
| scope | 资源 token + `class:<id>`；不允许 `*`、`admin`、`write`、`student:*`；班级必须是签发时自有 |
| 轮换 | 新 Key 同 scope；旧 Key `expires_at=min(旧, now+24h)`，保留 status=1 作为 24h 宽限；响应只显示新明文；`rotated_from_id=旧.id` |
| 吊销 | `status=0, revoked_at=now`，立即生效；不物理删；已吊销不可再轮换 |
| 过期 | 鉴权即拒；不自动删行；清理任务仅删 `revoked_at`/`expires_at` 超过 180 天的行（数值与审计保留期一致；本表按 S1 计算，审计按 UTC 计算） |
| 主体停用 | 鉴权查 `teacher.status/student.status=1`；否则按 **43002**（凭证无效）统一拒绝；Key 不批量改状态，避免恢复主体时复活 |
| 班级归档/移出 | 调用时实时交集；签发时的班不等于永久授权；移出后旧 Key 对该班 40302 |
| 泄露处置 | 吊销单 Key；若 pepper 泄露 → 停 `mcp-gateway`、轮换 pepper、全部重签；审计保留 |
| 学生 Key | **M0 不签发，且 M0 无学生可调用工具入口**（`MCP_ALLOW_STUDENT_KEYS=false`）；表结构保留 `student` 枚举只为历史兼容，不承诺 M1 复用；M1 学生个人域另立契约 |

**M0 签发方式**：运维 CLI（不是公网 HTTP 管理接口）：

```text
python -m app.tools.mcp_key issue --teacher-id <id> --class-id <id> [--class-id ...] \
       --name <label> --expires-days 30
python -m app.tools.mcp_key rotate --key-prefix <prefix>
python -m app.tools.mcp_key revoke --key-prefix <prefix>
```

CLI 输出明文到 stdout 一次；不写日志、不写文件、不写审计。M3 再做登录态管理页与一次性展示。

### 5.10 传输与限额

- 请求体 ≤ **64 KiB**；超限 413，不解析 body；
- 响应体 ≤ **256 KiB**；分页上限 50；`excerpt` ≤500；
- 单请求 DB 查询 ≤8 秒；工具总超时 8 秒；
- 每页最多 50 行；禁止 `page_size=all`；
- request_id 响应头 `X-Request-Id`；
- 错误响应不得含堆栈、SQL、表名、文件路径、Qdrant 原始错误；
- 不支持压缩请求体；不支持 multipart；不支持 GET 查询参数传 key。

---

## 6. 工具清单（M0 只读）

### 6.1 通用约定

| 项 | 冻结 |
|---|---|
| 工具数 | **5** |
| 写能力 | 全部无；无 `INSERT/UPDATE/DELETE`、无通知、无 XP、无文件写 |
| 分页 | `page` 1..10000；`page_size` 1..50，默认 20 |
| 时间 | 所有响应/envelope `timestamp` 一律 ISO 8601 UTC `...Z`；用 `iso_utc()`；审计表 `created_at` 存 UTC；其他 DB 时间仍 S1 naive，不得同表混用 |
| `class_id` | 单班 Key 可缺省并由 `visible_scope()` 补；多班 Key 必须显式；缺失/为空 → 43008；一次只 1 班，禁止聚合 |
| 调用面 | M0 只开放教师 MCP；学生调用面全部属 M1，本册不定义入口，只保留可复用 service |
| 排序 | 必须显式；禁止依赖数据库默认顺序 |
| PII | 不回邮箱/手机号/密码/令牌/API Key/文件路径/存储路径；教师管理域可回学生姓名 |
| 截断 | `excerpt` ≤500；`stem_excerpt` ≤120；超长标记 `truncated=true` |
| 降级 | 工具 envelope 带 `degraded`；检索类另带 `retrieval_mode/reason` |
| 错误 | 网关错误用 §5.5；工具执行错误 JSON-RPC result `isError=true`，不抛 500 堆栈 |
| 审计 | 每个 `tools/call` 一行；工具名、scope、status、error_code、elapsed_ms、degraded |

**时间口径（R-5/R-6）**：所有 JSON 响应、错误 envelope、工具 envelope 的 `timestamp` 必须是 `YYYY-MM-DDTHH:MM:SSZ`（UTC，带 `Z`）；禁止 `YYYY-MM-DD HH:MM:SS` 或本地时区偏移。审计表 `created_at` 存 **UTC naive**，保留期 cutoff 也按 UTC 计算；展示层再本地化。其他业务表仍按总册 §3.2 的 S1 naive `Asia/Shanghai`；**同一张表不得混存两种时区**。

**M0/M1 边界（R-11）**：M0 只有教师 MCP 调用面；任何“学生 REST/SSE/悬浮球”描述均为 M1 能力说明，**不构成 M0 可调用入口**，也不得据此签发学生 Key。学生能力统一在 M1 契约中另立。

**统一成功 envelope（structuredContent）**：

```json
{
  "code": 0,
  "message": "ok",
  "data": {},
  "request_id": "...",
  "timestamp": "2026-11-27T12:00:00Z"
}
```

MCP `content` 同时给一个 text block（上述 JSON 的紧凑字符串），便于不支持 structuredContent 的客户端；两者内容一致，禁止只给自然语言。

**统一工具错误 envelope**：

```json
{
  "code": 43009,
  "message": "工具执行失败",
  "data": {"tool": "scores", "request_id": "..."},
  "request_id": "...",
  "timestamp": "2026-11-27T12:00:00Z"
}
```

`isError=true`；不把 DB 异常文本放入 `message`。

### 6.2 工具总表

| 工具 | 层 | 学生 REST（M1，M0 不启用） | 教师 MCP（M0） | required_scope | 写 | 默认超时 |
|---|---|---|---|---|---|---|
| `study_overview` | personal/management | M1：自己 | ✅ 自有班聚合 | `overview:read` | 否 | 5s |
| `wrong_questions` | personal/management | M1：自己 | ✅ 自有班聚合 | `wrong:read` | 否 | 5s |
| `papers` | personal/management | M1：已发布 | ✅ 自有班全部状态 | `papers:read` | 否 | 5s |
| `scores` | personal/management | M1：自己 | ✅ 自有班 | `scores:read` | 否 | 5s |
| `knowledge_search` | personal/management | M1：激活班 | ✅ 自有班 | `knowledge:read` | 否 | 8s |

> “学生 REST”整列是 **M1 能力说明，M0 不启用**；M0 只提供可复用的 service/handler，MCP 只签发教师 Key（DQ-01）。**M0 不存在学生可调用的 MCP 工具**，也不得以任何学生 Key 假设放宽鉴权。
>
> **`class_id` 规则（R-4，五个工具一致）**：单班 Key 可省略，`visible_scope()` 补该班；多班 Key 必须显式传 `class_id`，缺失/为空 → 43008；只能选 1 个已在 scope 内的班；不在 scope → 40302；禁止默认聚合或任选。每个工具入参 schema 均允许可选 `class_id`，但服务端规则相同。

### 6.3 `study_overview` 学情概览

**入参 JSON Schema**：

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "class_id": {"type": "integer", "minimum": 1, "description": "单班 Key 可省略；多班 Key 必填；缺失/为空 43008；只选 1 个 scope 内班级"},
    "range_days": {"type": "integer", "enum": [7, 30, 90], "default": 30}
  }
}
```

**权限与校验**：

- 教师 MCP（M0）：`class_id` 可选；单班 Key 可省略并由 `visible_scope()` 补该班；**多班 Key 必须显式传，缺失/为空 → 43008**；必须 ∈ Key `class:*` ∩ 自有 active 班且仅 1 班；不在 scope → 40302；不得查归档班（40305）。
- 学生 REST（M1，M0 不启用）：`class_id` 必须缺省；scope 用会话激活班；缺省/失效 → 40916；请求带 `class_id`/班 ≠ 激活班 → 43006；请求主体 ≠ 鉴权主体 → 43003。
- `range_days` 仅控制统计窗口；不改变数据权限。
- 禁止任何 `subject_id/student_id/teacher_id`；嵌套出现 → 43006。

**返回结构**：

学生（M1，M0 不启用）：

```json
{
  "scope": "personal",
  "range_days": 30,
  "student": {
    "xp_total": 0,
    "level": {"level": 1, "title": "", "progress_pct": 0},
    "streak_days": 0,
    "classes_count": 0
  },
  "papers": {"pending": 0, "expired": 0, "submitted": 0},
  "scores": {"graded_count": 0, "average_rate": null, "last_score": null},
  "wrong": {"total": 0, "top_tags": [{"tag": "", "count": 0}]},
  "degraded": false
}
```

教师：

```json
{
  "scope": "management",
  "class_id": 0,
  "range_days": 30,
  "classroom": {"student_count": 0},
  "activity": {"today_submissions": 0, "pending_review": 0, "active_students": 0},
  "scores": {"attempt_count": 0, "average_rate": null},
  "papers": {"published": 0, "due_soon": 0},
  "wrong": {"top_tags": [{"tag": "", "count": 0}]},
  "degraded": false
}
```

- 教师不返回学生姓名/邮箱/学号；只聚合。
- `average_rate` 无样本为 null，不返回 0 伪装。
- 审计：`tool_name=study_overview`；`scope_snapshot` 含 layer/class_ids/requested_class_id；`args_digest` 含 range_days/class_id。

### 6.4 `wrong_questions` 错题列表

**入参**：

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "class_id": {"type": "integer", "minimum": 1, "description": "单班 Key 可省略；多班 Key 必填；缺失/为空 43008；只选 1 个 scope 内班级"},
    "knowledge_tag": {"type": "string", "minLength": 1, "maxLength": 50},
    "range_days": {"type": "integer", "enum": [7, 30, 90], "default": 30},
    "page": {"type": "integer", "minimum": 1, "maximum": 10000, "default": 1},
    "page_size": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20}
  }
}
```

**语义**：

- 教师 MCP（M0）：`class_id` 可选；单班 Key 可省略并由 `visible_scope()` 补；多班 Key 必须显式，缺失/为空 → 43008；只允许 1 个自有 active 班，不在 scope → 40302，归档 → 40305。
- 学生 REST（M1，M0 不启用）：`class_id` 禁止；使用激活班。
- 学生（M1，M0 不启用）：自己在该激活班内、窗口内 `answer_record.is_correct=0` 的题；`submitted`/`graded` attempt 才计；`question.deleted_at IS NULL`。
- 教师：该班同窗口错题聚合；按 `knowledge_tag + question_id` 分组，`wrong_count = COUNT(DISTINCT student_id)`；不返回学生名单。
- 排序：`last_wrong_at DESC, question_id DESC`。
- `stem_excerpt` 120 字符；不返回答案、解析、选项全文（防答案泄露；详情由前端路由）。
- 空标签 → 不过滤；未知标签 → 空列表，不 404。

**返回**：

```json
{
  "items": [{
    "question_id": 0,
    "knowledge_tag": "",
    "difficulty": "medium",
    "stem_excerpt": "",
    "wrong_count": 0,
    "last_wrong_at": "2026-11-27T12:00:00Z"
  }],
  "page": 1,
  "page_size": 20,
  "total": 0,
  "truncated": false,
  "degraded": false
}
```

- 审计：`knowledge_tag` 只进 digest，不单独存明文；`scope_snapshot` 同上。

### 6.5 `papers` 作业/试卷列表

**入参**：

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "class_id": {"type": "integer", "minimum": 1, "description": "单班 Key 可省略；多班 Key 必填；缺失/为空 43008；只选 1 个 scope 内班级"},
    "status": {"type": "string", "enum": ["draft", "published", "closed"]},
    "page": {"type": "integer", "minimum": 1, "maximum": 10000, "default": 1},
    "page_size": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20}
  }
}
```

**语义**：

- 学生（M1，M0 不启用）：`class_id`/`status` 均禁止；只返回激活班 `published`；附自己的 `my_attempt_status`（doing/submitted/graded/null）；`expired` 由 due_at 与服务器时间算。
- 教师 MCP（M0）：`class_id` 可选；单班 Key 可省并由 `visible_scope()` 补；多班 Key 必须显式，缺失/为空 → 43008；只能 1 个自有 active 班，不在 scope → 40302；可传 status；默认返回全部（draft/published/closed），按 `created_at DESC, id DESC`；学生视图排序属 M1，不在 M0。
- 不返回试卷题目正文、答案、学生名单、分享 token。
- `total_score` 数字；`due_at` 为 Z；无截止 → null。

**返回**：

```json
{
  "items": [{
    "paper_id": 0,
    "title": "",
    "mode": "fixed",
    "kind": "practice",
    "status": "published",
    "question_count": 0,
    "total_score": 0.0,
    "published_at": "2026-11-27T12:00:00Z",
    "due_at": "2026-11-28T12:00:00Z",
    "expired": false,
    "my_attempt_status": null
  }],
  "page": 1,
  "page_size": 20,
  "total": 0,
  "truncated": false,
  "degraded": false
}
```

### 6.6 `scores` 成绩查询

**入参**：

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "class_id": {"type": "integer", "minimum": 1, "description": "单班 Key 可省略；多班 Key 必填；缺失/为空 43008；只选 1 个 scope 内班级"},
    "paper_id": {"type": "integer", "minimum": 1},
    "page": {"type": "integer", "minimum": 1, "maximum": 10000, "default": 1},
    "page_size": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20}
  }
}
```

**学生语义（M1，M0 不启用）**：

- `class_id` 禁止；只用激活班。
- 只返回自己的 attempt；状态 `submitted`/`graded`；不返回他人、不返回排名、不返回班级均值（避免推断他人）。
- `paper_id` 可选；必须属于激活班，否则 **43006**（scope 不足，不泄露他班卷是否存在）。
- 排序 `submitted_at DESC, attempt_id DESC`。

```json
{
  "scope": "personal",
  "items": [{
    "attempt_id": 0,
    "paper_id": 0,
    "paper_title": "",
    "status": "graded",
    "score": 0.0,
    "full_score": 0.0,
    "score_rate": 0.0,
    "needs_review": false,
    "submitted_at": "2026-11-27T12:00:00Z"
  }],
  "summary": {"count": 0, "average_rate": null},
  "page": 1,
  "page_size": 20,
  "total": 0,
  "truncated": false,
  "degraded": false
}
```

**教师语义（M0）**：

- `class_id` 可选；单班 Key 可省并由 `visible_scope()` 补；多班 Key 必须显式，缺失/为空 → 43008；只能自有 active 班，不在 scope → 40302，归档 → 40305。
- 未传 `paper_id`：返回该班各已发布试卷的汇总（不返回学生行）：
  `paper_id,title,status,submitted_count,graded_count,average_score,average_rate,max_score,min_score,due_at`；按 `published_at DESC, id DESC`。
- 传 `paper_id`：该卷必须属于该班，否则 **43006**；返回 attempt 行：
  `attempt_id,student_name,roster_no,status,score,full_score,score_rate,needs_review,submitted_at`；按 `roster_no ASC, attempt_id ASC`；无 roster_no 的学生 `roster_no=null`，不得用 `student.student_no` 冒充。
- 教师响应不返回 `student_id` 内部 ID、邮箱、手机号、token；学生姓名仅管理域允许。
- 不聚合跨班；单次只 1 班。

**返回（教师按卷）**：

```json
{
  "scope": "management",
  "class_id": 0,
  "paper_id": 0,
  "items": [{
    "attempt_id": 0,
    "student_name": "",
    "roster_no": null,
    "status": "graded",
    "score": 0.0,
    "full_score": 0.0,
    "score_rate": 0.0,
    "needs_review": false,
    "submitted_at": "2026-11-27T12:00:00Z"
  }],
  "summary": {"count": 0, "average_score": null, "average_rate": null},
  "page": 1,
  "page_size": 20,
  "total": 0,
  "truncated": false,
  "degraded": false
}
```

### 6.7 `knowledge_search` 知识库检索

**入参**：

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "class_id": {"type": "integer", "minimum": 1, "description": "单班 Key 可省略；多班 Key 必填；缺失/为空 43008；只选 1 个 scope 内班级"},
    "query": {"type": "string", "minLength": 1, "description": "服务端截断至 500 字符并记录 original_len；不因超长拒绝"},
    "top_k": {"type": "integer", "minimum": 1, "maximum": 8, "default": 5},
    "score_threshold": {"type": "number", "minimum": 0, "maximum": 1, "default": 0.35},
    "source_type": {"type": "string", "enum": ["document"], "default": "document"}
  },
  "required": ["query"]
}
```

**语义**：

- 教师 MCP（M0）：`class_id` 可选；单班 Key 可省并由 `visible_scope()` 补；多班 Key 必须显式，缺失/为空 → 43008；只能 1 个自有 active 班，不在 scope → 40302，归档 → 40305。
- 学生 REST（M1，M0 不启用）：`class_id` 与 `source_type` 禁止；使用激活班；`source_type` 固定 `document`。
- 只检索 `knowledge_doc.status=2` 且切片存在的文档；跨班过滤在 Qdrant + MySQL 双层。
- `query` 去空白后非空；>500 字符截断到 500 并记录 `original_len/query_truncated=true`，**不返回 43005**；`top_k` 1..8、阈值 0..1 越界仍 43005。
- 返回 `excerpt` ≤500；不返回 `file_path/file_name/content` 全文；不返回 embedding。
- 降级：`VECTOR_INDEX_ENABLED=false` → 关键词，`degraded=false, reason="vector_disabled"`；embedding/Qdrant 失败 → 关键词，`degraded=true`，reason 枚举；关键词也失败 → `isError=true`, 43008。
- 审计：`tool_name=knowledge_search`；`args_digest` 含 query 摘要与 `original_len`（不存原文）；`result_digest` 含返回 ids；`degraded` 记录。

**返回**：

```json
{
  "items": [{
    "chunk_id": 0,
    "doc_id": 0,
    "doc_name": "",
    "chapter_title": null,
    "page_no": null,
    "excerpt": "",
    "score": 0.0
  }],
  "retrieval_mode": "vector",
  "degraded": false,
  "reason": null,
  "top_k": 5,
  "score_threshold": 0.35,
  "original_len": 12,
  "query_truncated": false
}
```

> 关键词回退时 `score=null`，`retrieval_mode="keyword"`；`reason` 不暴露上游异常类名/文本，只稳定枚举。超长 query 不报错：按 500 截断检索，返回 `original_len` 供客户端提示。

### 6.8 工具与审计字段对照

| 工具 | 审计必留 | 不写入 |
|---|---|---|
| `study_overview` | tool_name, subject_role/id, entry, class_id, layer, range_days, status, elapsed_ms, degraded | 姓名、邮箱、XP 明细原文 |
| `wrong_questions` | tool_name, scope_snapshot, page/page_size, knowledge_tag 摘要, total, status | 题干全文、答案/解析 |
| `papers` | tool_name, scope_snapshot, status, page, total | 试卷标题、学生名单；标题虽非 PII，也不落明文参数表，`result_digest` 只存摘要 |
| `scores` | tool_name, scope_snapshot, paper_id, summary count, status | 学生姓名、分数明细原文 |
| `knowledge_search` | tool_name, scope_snapshot, query 长度/original_len/摘要, top_k, threshold, mode, degraded, hit ids | query 原文、正文、Qdrant 原始响应 |

审计表只有 `args_digest/result_digest`，所以上表“必留”字段中除固定列外均需在 `scope_snapshot` 或摘要中体现；不得新增 raw 列来“方便排查”。

---

## 7. 数据模型、迁移与部署

### 7.1 `ai_api_key` DDL

```sql
CREATE TABLE `ai_api_key` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `key_prefix` VARCHAR(12) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  `key_hash` CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  `name` VARCHAR(64) NOT NULL,
  `owner_role` VARCHAR(8) NOT NULL,
  `owner_id` BIGINT UNSIGNED NOT NULL,
  `scopes` JSON NOT NULL,
  `status` TINYINT NOT NULL DEFAULT 1,
  `expires_at` DATETIME NOT NULL,
  `revoked_at` DATETIME NULL,
  `last_used_at` DATETIME NULL,
  `rotated_from_id` BIGINT UNSIGNED NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_ai_api_key_hash` (`key_hash`),
  KEY `idx_ai_api_key_owner` (`owner_role`, `owner_id`, `status`),
  KEY `idx_ai_api_key_expiry` (`status`, `expires_at`),
  CONSTRAINT `chk_ai_api_key_owner_role` CHECK (`owner_role` IN ('teacher','student')),
  CONSTRAINT `chk_ai_api_key_status` CHECK (`status` IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
```

- 无外键：`owner_id` 为多态主体；删除主体不级联删 Key，由主体状态校验拒用。
- `scopes` 为 JSON 数组，如 `["overview:read","knowledge:read","class:95"]`；M0 只允许教师签发。
- `last_used_at` 最多每 60 秒回写一次，best-effort，失败不阻断请求；不得每次调用都 UPDATE（热行）。
- `expires_at` 必填；默认 30 天，最大 90 天；M0 不允许永不过期。
- `status=1` 有效，`0` 吊销；过期不自动改 status，鉴权时比较 `expires_at`。
- `key_prefix` 不是授权依据；允许碰撞展示；不唯一索引。
- 索引名全局按表；MySQL 允许同名跨表，但 Alembic 显式命名避免 SQLite 冲突。

### 7.2 `ai_tool_call_log` DDL（定稿）

```sql
CREATE TABLE `ai_tool_call_log` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `subject_role` VARCHAR(8) NOT NULL,
  `subject_id` BIGINT UNSIGNED NOT NULL,
  `entry` VARCHAR(16) NOT NULL,
  `tool_name` VARCHAR(64) NOT NULL,
  `args_digest` VARCHAR(512) NOT NULL,
  `result_digest` VARCHAR(512) NOT NULL,
  `scope_snapshot` VARCHAR(512) NOT NULL,
  `confirm_result` VARCHAR(16) NOT NULL DEFAULT 'none',
  `status` VARCHAR(16) NOT NULL,
  `error_code` INT NULL,
  `elapsed_ms` INT UNSIGNED NOT NULL,
  `api_key_id` BIGINT UNSIGNED NULL,
  `request_id` VARCHAR(64) NOT NULL,
  `degraded` TINYINT NOT NULL DEFAULT 0,
  `created_at` DATETIME NOT NULL COMMENT 'UTC naive; app writes',
  PRIMARY KEY (`id`),
  KEY `idx_ai_tool_name` (`tool_name`, `created_at`),
  KEY `idx_ai_tool_subject` (`subject_role`, `subject_id`, `created_at`),
  KEY `idx_ai_tool_created` (`created_at`),
  KEY `idx_ai_tool_request` (`request_id`),
  CONSTRAINT `chk_ai_tool_subject_role` CHECK (`subject_role` IN ('teacher','student')),
  CONSTRAINT `chk_ai_tool_entry` CHECK (`entry` IN ('floating','mcp')),
  CONSTRAINT `chk_ai_tool_confirm` CHECK (`confirm_result` IN ('none','approved','rejected','expired')),
  CONSTRAINT `chk_ai_tool_status` CHECK (`status` IN ('ok','denied','error')),
  CONSTRAINT `chk_ai_tool_degraded` CHECK (`degraded` IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
```

**字段语义**：

| 字段 | 语义 | 来源/生成 |
|---|---|---|
| `subject_role` | `teacher` / `student` | API Key owner / JWT role；不来自 args |
| `subject_id` | `teacher.id` / `student.id` | API Key owner / JWT sub；不来自 args |
| `entry` | `floating` / `mcp` | 入口；M0 只 `mcp`，M1 REST/SSE 用 `floating`（不是 `sse`） |
| `tool_name` | 注册表工具名；未知工具也记请求名，≤64 且仅 `[a-z0-9_]` | 网关 |
| `args_digest` | `sha256:` + canonical JSON SHA-256；canonical = 键排序、UTF-8、无空格、拒绝 NaN | 网关；**不存原文** |
| `result_digest` | `sha256:` + 结果 envelope canonical JSON SHA-256；错误也摘要 | 网关；**不存原文** |
| `scope_snapshot` | 紧凑 JSON：`{"layer":"...","class_ids":[...],"requested_class_id":...}`；不含主体/邮箱/文本 | scope builder |
| `confirm_result` | `none/approved/rejected/expired`；M0 只 `none` | 网关；M2 写工具用 |
| `status` | `ok/denied/error` | 网关 |
| `error_code` | 业务码；成功 null | 网关 |
| `elapsed_ms` | 单调时钟，鉴权前到响应前；≤2,147,483,647 | 网关 |
| `api_key_id` | `ai_api_key.id`；M1 floating 为 null | 网关 |
| `request_id` | 请求中间件 ID；响应同值 | 中间件 |
| `degraded` | 检索/依赖是否降级；非检索工具 0 | 工具 |
| `created_at` | **UTC naive**；应用写入，DB 默认不参与；保留期 cutoff 同 UTC | 网关 |

> 审计时间口径依据总册 §3.1.1：`created_at` 存 UTC naive，保留期按 UTC 计算，展示层本地化；其他表仍 S1 naive，不混存。

**字段映射（任务包 → 本册）**：

| 任务包字段 | 本册字段 | 说明 |
|---|---|---|
| `actor` | `subject_id` | 主体 ID 不落 actor 别名 |
| `role` | `subject_role` | 同总册 |
| `entry[mcp\|sse]` | `entry`（`floating\|mcp`） | M1 SSE 入口统一记 `floating`；不新增 `sse` 值 |
| `tool` | `tool_name` | 同总册 |
| `params_digest` | `args_digest` | 同总册 |
| `scope` | `scope_snapshot` | 同总册扩展列 |
| `result_status` | `status` | `ok/denied/error` |
| `latency_ms` | `elapsed_ms` | 同总册 |
| （任务包未列） | `result_digest/confirm_result/api_key_id/request_id/degraded` | 总册 P-ITER-05 与 M2 确认动作需要 |

**禁止列**：`request_json`、`response_json`、`params`、`args`、`content`、`query`、`email`、`token`、`api_key`。B 段脚手架中的 `request_json/response_json` 必须删除；若为排障需要，只能记结构化标量（如 `page`、`class_id`、`hit_count`）进 `scope_snapshot`/摘要，不得记正文。

**写入时机**：

- `tools/call` 鉴权成功后 `finally` 写一次；
- `created_at` 由网关用 UTC now 显式写入，不依赖 DB 默认；保留期 cutoff 同 UTC；
- 业务 handler 异常、超时、拒绝、成功都写；
- 审计写失败不得静默；返回 503/43008，且服务端 `audit_write_failed` 日志含 request_id/tool/status；
- 审计写入使用独立 Session；不与工具只读 Session 同事务；
- M0 只读工具无业务写，独立事务安全；M2 写工具时审计必须与业务同事务（本册不设计）。

**保留期**：`AI_AUDIT_RETENTION_DAYS=180`（默认 180，最小 30，最大 3650）。由外部 cron 每日调用清理 CLI，按 **UTC now** 计算 cutoff，删除 `created_at < utc_now - 180d`，批量 5000，循环至 0；清理必须用 `created_at` 索引。M0 交付 CLI/管理命令，不在 API 进程内起定时器。

**写入起点（R-8）**：审计写入**从 M0 开始**，不是“M1 才写”。总册 §3.4 若仍有“审计在 M1 才写入”的旧表述，由总册在冻结时修订；本册只登记该修订，不修改总册。M0 的 `tools/call` 成功/拒绝/错误/超时均写一行，见 §5.8。

### 7.3 `ai_vector_sync_job` DDL

```sql
CREATE TABLE `ai_vector_sync_job` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `doc_id` BIGINT UNSIGNED NOT NULL,
  `class_id` BIGINT UNSIGNED NOT NULL,
  `operation` VARCHAR(16) NOT NULL DEFAULT 'index',
  `collection` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  `status` VARCHAR(16) NOT NULL DEFAULT 'pending',
  `attempts` INT UNSIGNED NOT NULL DEFAULT 0,
  `chunk_total` INT UNSIGNED NOT NULL DEFAULT 0,
  `chunk_done` INT UNSIGNED NOT NULL DEFAULT 0,
  `cursor_index` INT UNSIGNED NULL,
  `last_error` VARCHAR(500) NULL,
  `started_at` DATETIME NULL,
  `finished_at` DATETIME NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_ai_vec_job_doc_ops` (`doc_id`, `operation`, `collection`),
  KEY `idx_ai_vec_job_status` (`status`, `updated_at`),
  KEY `idx_ai_vec_job_class` (`class_id`, `updated_at`),
  CONSTRAINT `chk_ai_vec_job_operation` CHECK (`operation` IN ('index','reindex','delete')),
  CONSTRAINT `chk_ai_vec_job_status` CHECK (`status` IN ('pending','running','succeeded','partial','failed','skipped'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
```

- 无外键：doc 删除后仍需 delete 重试；`doc_id` 由业务保证不复用。
- `collection` 写 alias 名（`kb_chunks`），不写物理版本，便于重建。
- 同一文档同一操作同一 collection 只一行；attempts 累加；不保留无限历史（诊断靠日志）。
- 状态为 `failed/partial` 不自动重试；`vector-reindex --resume` 显式重置为 pending。
- `skipped` 仅用于 `index/reindex` 且 `chunk_total=0`；终态、不重试、不产生点；`delete` 的 0 点记 `succeeded`。
- 本表 `created_at/updated_at/started_at/finished_at` 均为 S1 naive；审计表 `created_at` 为 UTC，两表不混用。

### 7.4 模型与代码清单

| 文件 | 动作 |
|---|---|
| `backend/app/models/ai_api_key.py` | 新增 `AiApiKey`；`scopes` 用 `JSON`；导出 |
| `backend/app/models/ai_tool_call_log.py` | **重写** B 脚手架字段，与 §7.2 一致；删 raw 列 |
| `backend/app/models/ai_vector_sync_job.py` | 新增 `AiVectorSyncJob` |
| `backend/app/models/__init__.py` | 导入/导出 3 模型 |
| `backend/app/services/llm/embedding.py` | 增重试/熔断/两套预算/模型常量/共享 client；返回形状不变 |
| `backend/app/services/vector_service.py` | 拆分低层 Qdrant 与索引编排；point payload 按 §2.3；`upsert_chunks` 参数改 `chunks` + 显式 `doc_id/class_id/subject_id` |
| `backend/app/services/retrieval/service.py` | `retrieve/visible_scope/SubjectScope/RetrievalResult`；`visible_scope` 为唯一 scope 入口 |
| `backend/app/services/retrieval/keyword.py` | 抽 `_terms`/contains；QQ 行为不变 |
| `backend/app/services/knowledge_service.py` | 解析提交后触发索引；删除触发 delete job；不吞异常日志 |
| `backend/app/mcp_gateway/` | 新增：`main.py/auth.py/registry.py/tools/*.py/errors.py`；tools 只调 `visible_scope`，不自行拼 scope |
| `backend/app/utils/cache_keys.py` | 新增 `mcp_rate_key/mcp_daily_key`；禁止手拼 |
| `backend/app/config.py` | 新增 M0 配置；`summary()` **不输出** pepper |
| `backend/app/exceptions.py` | 按 §5.5 落 43001..43010；现有 43003/43006 必须改名/重定义，禁止保留旧语义 |
| `backend/alembic/versions/0016_m0_mcp_foundation.py` | 新增 3 表；down 0014；`0015.down_revision` 指向本 revision，但 0015 不执行 |
| `.env.example` | 追加占位键；无真实值 |
| `deploy/docker-compose.yml` | 新增 `mcp-gateway`（不映射宿主端口） |

### 7.5 Alembic 设计

#### 7.5.1 版本与单链

```python
# 0016_m0_mcp_foundation.py
revision = "0016_m0_mcp_foundation"
down_revision = "0014_account_email_enrollment"
branch_labels = None
depends_on = None

# 0015_drop_legacy_class_columns.py（DDL 不改，仅依赖顺序）
revision = "0015_drop_legacy_class_columns"
down_revision = "0016_m0_mcp_foundation"
```

- 迁移**单链**：`0014_account_email_enrollment → 0016_m0_mcp_foundation → 0015_drop_legacy_class_columns`；
- `0015.down_revision = "0016_m0_mcp_foundation"`；0015 的 DDL 内容不变，只改依赖顺序；
- 0016 只 `create_table` 3 张新表 + 索引，不 `alter/drop` 任何现有业务表；
- **0015 仍未解锁，M0 不执行 0015**；0015 是链尾，但不是 M0 的发布内容；
- 部署命令固定 `alembic upgrade 0016_m0_mcp_foundation`；0015 解锁后按既有前置条件单独执行，不需要 merge revision；
- `alembic heads` 必须**恰好一个**：`0015_drop_legacy_class_columns`；0016 是其祖先，不得再出现第二个 head；
- 禁止不带 revision 的全量升级（会推进到 0015）；CI 必须断言当前 revision=0016 且 0015 未执行；
- 0016 的 revision ID 一经冻结不得改名；若改名，开发库/部署库 version 表都需手动迁移，禁止。

#### 7.5.2 开发库重置（旧脚手架已移除）

旧 `0016_ai_tool_call_log.py` 已不在工作区；当前 `0016_m0_mcp_foundation.py` 的 `down_revision=0014`。若开发库仍 stamp 旧 revision（`0016_ai_tool_call_log`），Alembic 会因找不到该 revision 而无法直接升级。M0 未冻结、开发库仅有测试数据，默认按以下步骤重置：

```text
1. 备份开发库（mysqldump 到仓库外）
2. 若开发库仍 stamp 旧 revision：
   a. 从事前备份/临时目录恢复旧 0016_ai_tool_call_log.py 到 versions/；
   b. alembic downgrade 0014_account_email_enrollment
      —— 只应删除旧的 ai_tool_call_log；0015 未执行，不受影响；
   c. 删除恢复的旧文件，确认工作区只保留 0016_m0_mcp_foundation.py；
   若旧文件无法恢复：备份后重建开发库到 0014，再走第 3 步；不得在旧 stamp 上直接 stamp 0016。
3. 确认 0016_m0_mcp_foundation.py 就位（down_revision=0014）
4. alembic upgrade 0016_m0_mcp_foundation
5. alembic current   # 必须只显示 0016_m0_mcp_foundation；0015 未执行
6. 核对 3 张表、列、索引、CHECK
```

若开发库已有**不可丢的审计数据**，不要重置；改走增量，但必须先由 DBA 把旧表映射到 §7.2 的新结构，并将版本表修正为 `0016_m0_mcp_foundation`，再新增：

```text
新增 0017_m0_mcp_align.py，down_revision = "0016_m0_mcp_foundation"
  - 只做缺失列/索引的增量补齐，不重建 0016 已建对象
  - 旧 request_json/response_json 停止写入；数据导出到仓库外后删除列（需单独审批）
  - 旧 caller_role/caller_id/trace_id 映射到新列；无法映射的行标记并人工复核
  - 不做 alias 自动切换
```

> 0017 路径的前提是“版本表已正确指向 0016_m0_mcp_foundation”；不得把 `down_revision` 指回已删除的旧 revision。M0 默认走 0016 重置；0017 仅在确有不可丢数据且指挥官批准时使用。

#### 7.5.3 `upgrade()` 结构

```python
def upgrade() -> None:
    op.create_table("ai_api_key", ...)
    op.create_index(...)
    op.create_table("ai_vector_sync_job", ...)
    op.create_index(...)
    op.create_table("ai_tool_call_log", ...)
    op.create_index(...)
```

- 先建 `ai_api_key` 与 job，再建 audit；表之间无 FK，顺序不影响；
- 每表 `mysql_engine="InnoDB"`, `mysql_charset="utf8mb4"`；
- JSON 列：MySQL `sa.JSON`；SQLite 测试等同 TEXT；
- `updated_at` 用 `server_default=text("CURRENT_TIMESTAMP")` + `onupdate=func.now()`；MySQL DDL 参考 `ON UPDATE`，SQLAlchemy 模型侧 `onupdate` 已足；
- CHECK 约束：MySQL 8.0.16+ 生效；目标库必须是 MySQL 8.0+（DDL 使用 `utf8mb4_0900_ai_ci` 与 CHECK，5.7 无法建表）；以 `SELECT VERSION()` 核实；SQLite 单测仅覆盖逻辑，不替代 MySQL 迁移验收；
- 不使用 `op.execute("ALTER ...")`；
- 不创建 `deploy/db/schema.sql` 之外的新初始化入口；schema.sql 同步另列任务，M0 迁移是唯一权威。

#### 7.5.4 `downgrade()` 结构

```python
op.drop_table("ai_tool_call_log")
op.drop_table("ai_vector_sync_job")
op.drop_table("ai_api_key")
```

- 顺序与建表相反；无 FK 依赖；
- 只删除 M0 新表；**不删除/不改动** `student/class/paper/...`；
- **仅在 0015 未执行时**允许从 0016 降到 0014；此时 0016 是当前 revision，0015 尚未应用；
- 若 0015 已执行（DB 在链尾），`downgrade 0014` 会先执行 0015 的回滚再删 3 表，风险高；M0 不提供该路径，必须按 0015 自己的回滚方案处理后再降 0016；
- 先备份：审计与 Key 数据不可恢复；降级命令需 `DOWNGRADE_ALLOWED=1` 环境闸门；
- 禁止 `downgrade base`。

#### 7.5.5 CI 断言

```text
alembic heads == {0015_drop_legacy_class_columns}
0016.down_revision == "0014_account_email_enrollment"
0015.down_revision == "0016_m0_mcp_foundation"
0016 in ancestors(0015)
0015 的 upgrade()/downgrade() DDL 哈希与基线一致（不得只改依赖顺序却改内容）
alembic upgrade 0016_m0_mcp_foundation 成功
alembic current == 0016_m0_mcp_foundation（0015 未执行）
alembic downgrade 0014_account_email_enrollment 后 3 表不存在；0014 业务数据不变
CI 扫描部署脚本/README：不得存在不带 revision 的全量升级命令
```

#### 7.5.6 DDL 权威与实现漂移（R-9）

**§7.1–§7.3 的 DDL 是唯一权威**；0016 迁移与 SQLAlchemy 模型必须向本册对齐，**不得反向修改本册去迁就实现**。以下漂移在冻结后由实现任务修正，本册只登记、不改迁移：

| 对象 | 本册 DDL | 当前 0016/模型 | 处置 |
|---|---|---|---|
| `ai_api_key.id/owner_id/rotated_from_id` | `BIGINT UNSIGNED` | `sa.BigInteger()`（有符号） | 迁移改 `mysql.BIGINT(unsigned=True)` |
| `ai_api_key.key_prefix/key_hash` | `VARCHAR/CHAR ... ascii_bin` | 无 `ascii`/`ascii_bin` | 迁移补 charset/collation |
| `ai_api_key.updated_at` | `ON UPDATE CURRENT_TIMESTAMP` | 仅 `server_default` | 迁移/模型补 `onupdate` |
| `ai_vector_sync_job.id/doc_id/class_id` | `BIGINT UNSIGNED` | `sa.BigInteger()`（有符号） | 迁移改 unsigned |
| `ai_vector_sync_job.attempts/chunk_total/chunk_done/cursor_index` | `INT UNSIGNED` | `sa.Integer()`（有符号） | 迁移改 `mysql.INTEGER(unsigned=True)` |
| `ai_vector_sync_job.collection` | `VARCHAR(64) ascii_bin` | 无 collation | 迁移补 |
| `ai_vector_sync_job.updated_at` | `ON UPDATE CURRENT_TIMESTAMP` | 仅 `server_default` | 迁移/模型补 `onupdate` |
| `ai_tool_call_log.id/subject_id/api_key_id` | `BIGINT UNSIGNED` | 迁移 `sa.BigInteger()`；模型已 unsigned | 迁移对齐模型/本册 |
| `ai_tool_call_log.elapsed_ms` | `INT UNSIGNED` | `sa.Integer()`（有符号） | 迁移改 unsigned |
| `ai_tool_call_log.created_at` | `DATETIME NOT NULL`，应用写 UTC | `server_default=CURRENT_TIMESTAMP` | 去掉 DB 默认，网关显式写 UTC |

> 本册不改 `0016_m0_mcp_foundation.py`、不改模型；上述修正进入实现任务并在冻结验收时复核 `SHOW CREATE TABLE`。若实现与 DDL 冲突，以本册为准。

### 7.6 配置新增

```text
# MCP 网关
MCP_GATEWAY_ENABLED=false
MCP_GATEWAY_PORT=8080
MCP_KEY_PEPPER=<PLACEHOLDER>
MCP_ALLOW_STUDENT_KEYS=false
MCP_RATE_LIMIT_PER_MINUTE=60
MCP_DAILY_QUOTA=2000
MCP_TOOL_TIMEOUT_MS=8000
MCP_MAX_BODY_KB=64
MCP_PROTOCOL_VERSIONS=2025-06-18
MCP_KEY_TTL_DAYS=30
MCP_KEY_MAX_TTL_DAYS=90
    
# Embedding / 向量
EMBEDDING_BATCH_SIZE=32
EMBEDDING_TIMEOUT_SECONDS=10
EMBEDDING_QUERY_TIMEOUT_SECONDS=3
EMBEDDING_MAX_RETRIES=2
EMBEDDING_MAX_CHARS=1000
EMBEDDING_BREAKER_THRESHOLD=3
EMBEDDING_BREAKER_COOLDOWN_SECONDS=60

QDRANT_COLLECTION=kb_chunks
QDRANT_COLLECTION_VERSION=kb_chunks_v1
VECTOR_DIM=1024
VECTOR_DISTANCE=Cosine
VECTOR_INDEX_ENABLED=false
VECTOR_INDEX_MAX_CHUNKS=5000
VECTOR_TOP_K_MAX=8
VECTOR_SCORE_THRESHOLD=0.35
RETRIEVAL_EMPTY_FALLBACK=false
RETRIEVAL_SHADOW_ENABLED=false

AI_AUDIT_RETENTION_DAYS=180
```

校验：

- `VECTOR_DIM` 非 1024 → 启动失败（M0 冻结）；
- `VECTOR_DISTANCE` 非 `Cosine` → 启动失败；
- `MCP_KEY_PEPPER` 在 `MCP_GATEWAY_ENABLED=true` 时不得为空，长度 ≥32；不写入 `summary()`/日志/文档；
- `MCP_KEY_TTL_DAYS` 1..90；`MCP_KEY_MAX_TTL_DAYS` ≤90；
- `AI_AUDIT_RETENTION_DAYS` 30..3650；
- `MCP_PROTOCOL_VERSIONS` 逗号分隔，去空去重；至少 1 个。

### 7.7 compose 片段

```yaml
  mcp-gateway:
    build: ../backend
    restart: always
    env_file: ../.env
    environment:
      MYSQL_HOST: mysql
      REDIS_HOST: redis
      QDRANT_HOST: qdrant
      MCP_GATEWAY_ENABLED: "true"
    depends_on:
      mysql: {condition: service_healthy}
      redis: {condition: service_healthy}
      qdrant: {condition: service_started}
    command: uvicorn app.mcp_gateway.main:app --host 0.0.0.0 --port 8080 --workers 1
    expose:
      - "8080"
    healthcheck:
      test:
        - "CMD"
        - "python"
        - "-c"
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/mcp/health', timeout=2)"
      interval: 10s
      timeout: 5s
      retries: 5
    networks: [sproutlearn_net]
```

- 不映射宿主端口；M0 不接公网；
- 不挂 `uploads_data`（只读 DB/Qdrant，无需文件）；
- `VECTOR_INDEX_ENABLED` 不在此硬编码 true：向量写入由 api 的同一 `.env` 控制；gateway 只读检索。若启向量，api 与 gateway 都应为 true（否则 gateway 检索可降级但 api 不写，见 §3.7）；部署清单须成对校验；
- healthcheck 用 Python 标准库，避免镜像无 curl/wget；
- `MCP_KEY_PEPPER` 只能由 `.env`/secret 注入，禁止写进 compose 明文；
- M3 才在 nginx 增加 `/mcp` 反代、TLS、IP 白名单/速率上限。

### 7.8 部署顺序

1. 备份 MySQL 与 Qdrant；
2. `alembic upgrade 0016_m0_mcp_foundation`（显式；不跑 0015）；
3. 重启 api；确认 `/health` 的 qdrant 状态符合开关；
4. 启动 `mcp-gateway`；确认 `/mcp/health`；
5. 运维 CLI 签发 1 个教师测试 Key；
6. `initialize`（免 Key）→ `tools/list`（带 Key）→ `tools/call`（带 Key）冒烟；
7. 上传小文档 → 查 `vector_id`、Qdrant 点数、`knowledge_search` 命中；
8. 跨班用例：A/B 两班同文，B Key 调 A `class_id` → 40302 + 审计 denied；
9. 打开 shadow 或抽样，记录命中/耗时，再决定是否接入 M1。

回滚顺序：先 `MCP_GATEWAY_ENABLED=false`/停容器 → 再 `VECTOR_INDEX_ENABLED=false`/重启 api → 最后才考虑 downgrade（会丢审计/Key 数据）。

---

## 8. 前端规格

M0 **无前端页面、无路由、无组件改动**。理由：悬浮球与工作台 UI 分别属 M1/M3；M0 先冻结后端契约。

| 项 | 规格 |
|---|---|
| M-A 前端 | 不改；不出现 MCP/Key/向量入口 |
| 路由 | 不新增；前端不直连 `mcp-gateway` |
| 文案 | 不在 M0 暴露“MCP/API Key/向量”等术语 |
| 学生端 | 不出现“班级”新文案；M0 不产生学生可见界面 |
| 教师端 | 不出现 Key 管理页；M3 再做 |
| 错误展示 | M3 若接入，43001/43002 统一“访问凭证无效/已过期”，不显示具体原因；40302 统一“无权访问该班级资源”；43007 显示“调用过于频繁，请稍后再试” |
| 时间 | M0 不新增前端时间字段；M1/M3 消费 `...Z`，走统一 `parseServerTime()`，禁止 `new Date("YYYY-MM-DD HH:mm:ss")` |
| 移动端 | 无新增页面，不涉及 390×844 |
| 可访问性 | M0 不涉及；M3 管理页按现有 base 组件 |

> 若 M3 在浏览器直连网关，需另立 CORS/Origin/CSRF 契约；M0 明确不启用 CORS，不把 API Key 放前端 localStorage。外部 Agent 必须服务端调用。

---

## 9. 验收标准

> 每条可独立判定；测试环境用真实 MySQL 8 + Redis + Qdrant v1.12.4（或 testcontainers 等价），embedding 用**固定 1024 维假 provider**做确定性单测；真实智谱调用只做人工冒烟，不纳入 CI。
> 标记：**[越权]**、**[降级]**、**[幂等]**、**[审计]**。`AC-M0-01..50` 连续，无跳号。

### 9.1 Embedding 与向量空间（01–07）

| 编号 | 验收项 | 测试要点 | 类别 |
|---|---|---|---|
| AC-M0-01 | 模型固定 `embedding-3`，请求 `dimensions=1024`，响应每条恰好 1024 维 | 假 provider 断言请求体；真冒烟打印长度；改 2048 必须走新 collection 而非运行参数 | — |
| AC-M0-02 | 单次 HTTP 最多 32 条；入参顺序与返回顺序一致；空列表返回空且零请求 | 33 条切成 2 批；打乱文本比对；mock 计数 | [幂等] |
| AC-M0-03 | 写 10s/2 retry、查 3s/0 retry；连续 3 次失败熔断 60s，半开仅 1 探针 | mock 超时/429/5xx；断言调用次数与等待；断言 query 不重试 | [降级] |
| AC-M0-04 | 单条 embed 文本 >1000 截断到 1000 并记 `original_len`；查询 >500 截断到 500 并记 `original_len`；空文本拒绝；**超长不返回 43005** | 1000/1001；500/501；断言 embed `original_len`、query `original_len/query_truncated`；空串 43005 | — |
| AC-M0-05 | 维度/NaN/Inf/零向量/条数不符 → 整批失败，不写任何点 | 假 provider 注入坏向量；Qdrant 点数 0 | [幂等] |
| AC-M0-06 | 不允许跨模型回退：失败只回关键词，不得换另一 embedding 模型写入 | 配置仅 1 个 provider；断言无第二模型请求 | [降级] |
| AC-M0-07 | 日志不含正文、向量、key、邮箱、手机号、文件路径 | 捕获日志检索；构造敏感文本 | [审计] |

### 9.2 Qdrant collection 与 payload（08–10）

| 编号 | 验收项 | 测试要点 | 类别 |
|---|---|---|---|
| AC-M0-08 | alias `kb_chunks` 指向物理 `kb_chunks_v1`；维度 1024、Cosine；启动 ensure 幂等 | 连跑 3 次不新增 collection；查 collection info | [幂等] |
| AC-M0-09 | payload 必含 `subject_id/class_id/knowledge_id/doc_id/chunk_index/source_type/chunk_hash/indexed_at`，无正文/路径/姓名/邮箱；索引字段齐全 | 写入后 scroll 检查 key 集合；payload index 列表 | [越权] |
| AC-M0-10 | alias 指向维度/距离不符的 collection → 启动失败；禁止自动重建/删除 collection | 构造 v0 1024→768；启动应非零；Qdrant 无删除动作 | [降级] |

### 9.3 写入管线与幂等（11–19）

| 编号 | 验收项 | 测试要点 | 类别 |
|---|---|---|---|
| AC-M0-11 | 分块固定 800/100，步长 700；切片元数据 `chunk_index` 从 0 连续；正文规范后长度 ≤800 | 构造 1700 字文档；断言边界/数量/重叠 100 | — |
| AC-M0-12 | 仅 `knowledge_doc.status=2` 的提交后切片可索引；解析失败 status=3 不产生点、不产生 job；0 个可索引切片 → job `skipped`、不产生点、不重试 | 破坏 parser；空文档；Qdrant 0 点；job 状态断言 | [幂等] |
| AC-M0-13 | point id = `knowledge_chunk.id`；成功批回填 `vector_id=str(id)`；payload 含 `chunk_hash` | 检查点 id 与 DB vector_id 一一对应 | [幂等] |
| AC-M0-14 | 相同文档重复 `--resume`：已非空 vector_id 不重复 embed；点数不增；embedding 调用数 0（全部已索引） | mock 计数；Qdrant count 前后相等 | [幂等] |
| AC-M0-15 | 正文改变但 id 不变（构造脏数据）：同 point id 覆盖，点数不增；hash 变 | 手改 content → reindex；count 不变、payload hash 变 | [幂等] |
| AC-M0-16 | 批内 Qdrant 失败：该批 vector_id 全 NULL，不出现半批；重跑从首批 null 恢复 | mock 第二批 500；查 DB/Qdrant 差集 | [幂等] |
| AC-M0-17 | 重试耗尽：job `failed`、`attempts>=3`、last_error 稳定码；doc 仍 status=2；关键词可查；上传仍 200 | 断 Qdrant；上传接口；`retrieve` keyword 命中 | [降级] |
| AC-M0-18 | 删除文档：按 `doc_id` 删点；0 点也成功；Qdrant 失败时 job `failed` 可重试；检索回表不返回已删 doc | 删除后 scroll；断 Qdrant 再恢复；search | [幂等][审计] |
| AC-M0-19 | 重建文档：先删旧点、清 vector_id、全量写；最终点数 = chunk_count（≤5000）；跨班不串 | 同一 doc 二次 reindex；count 对比；A/B 班 | [幂等] |

### 9.4 检索与降级（20–28）

| 编号 | 验收项 | 测试要点 | 类别 |
|---|---|---|---|
| AC-M0-20 | 签名精确 `retrieve(query, subject_scope, top_k, score_threshold)`；默认 5/0.35；class_ids 必须恰好 1 个，否则 ScopeError | 反射/单测；0/2 班拒绝 | [越权] |
| AC-M0-21 | 向量检索 filter 必含 `class_id` 与 `source_type`；不同班同文只返回本班；`top_k` 与阈值生效 | 95/96 同文；95 查询只 95；阈值 0.9 空 | [越权] |
| AC-M0-22 | embedding 超时/401/429/坏响应 → MySQL 关键词回退；`mode=keyword/degraded=true`；只查本班 | 假 provider 各失败；断言无跨班 SQL | [降级][越权] |
| AC-M0-23 | Qdrant 连接错/5xx/超时/collection 缺失 → 关键词回退；`degraded=true`；不影响 HTTP 200 | 停 Qdrant/错端口；工具成功返回 keyword | [降级] |
| AC-M0-24 | breaker open 时不发 embedding/Qdrant 请求，直接关键词；恢复后（60s）探针成功即回向量 | 计数请求；快进 60s | [降级] |
| AC-M0-25 | 命中回表二次校验：跨班、已删 doc、status≠2、chunk 不存在、payload/DB class 不一致 → 丢弃；不得凭 payload 返回 | 构造脏点/伪造 payload；断言 items 空/无泄漏 | [越权] |
| AC-M0-26 | 空命中：向量无结果 → items=[]、`mode=vector/degraded=false`；不得默认回关键词；`RETRIEVAL_EMPTY_FALLBACK=true` 时才回退且标记 | 高阈值；开关两态 | [降级] |
| AC-M0-27 | `VECTOR_INDEX_ENABLED=false`：上传/删除不连 Qdrant、不写 job、不写 vector_id；检索 `mode=keyword/degraded=false`；health qdrant=`skipped` | 关闭开关；mock Qdrant 0 调用 | [降级][幂等] |
| AC-M0-28 | 现有 QQ `retrieve_chunks` M0 不改行为；新 `retrieve` 为旁路；shadow 开启只记日志不改返回 | 原有 bot 测试全绿；shadow mock 断言 | — |

### 9.5 三层权限与越权（29–35；AC-32/34 归 M1，见 9.9）

| 编号 | 验收项 | 测试要点 | 类别 |
|---|---|---|---|
| AC-M0-29 | 学生 personal scope 的 `subject_id` 只来自 JWT；`class_ids` 只来自激活 enrollment；请求带 `class_id/student_id/subject_id` → 43006；请求他人个人域 → 43003（仅 M1 个人域；M0 无入口，服务层单测） | 构造参数；换 token 查他人 | [越权] |
| AC-M0-30 | 教师 management scope 的 `subject_id` 只来自鉴权；`class_id` 必须 ∈ Key 班 ∩ 自有 active 班；交集为空 → 40302；多班 Key 缺 `class_id` → 43008；`paper_id` 越班 → 43006；五工具均经 `visible_scope()`，tools 内无直接 `SubjectScope(` 构造 | 跨教师班；Key 无该班；伪造 class_id；多班 Key 缺省；他班 paper_id；grep | [越权] |
| AC-M0-31 | 任意深度出现禁止键（对象/数组/嵌套）→ 43006，handler 0 调用；非法字段值不入日志 | 嵌套 `{a:[{student_id:2}]}`；捕获异常 | [越权] |
| AC-M0-33 | 停用主体/吊销 Key/过期 Key → 401/403（43002）；状态恢复不自动复活已吊销 Key；移出班级后旧 Key 对该班 40302 | DB 改状态后立即再调；无缓存窗口 | [越权] |
| AC-M0-35 | `tools/list` 只返回 5 工具；JSON Schema 所有 object `additionalProperties=false`；不含 handler/SQL/表名/路径/环境变量 | 抓包递归扫描；描述检索 | [越权] |

### 9.6 MCP 网关与工具（36–43）

| 编号 | 验收项 | 测试要点 | 类别 |
|---|---|---|---|
| AC-M0-36 | `initialize`/`ping`/`notifications/initialized` **不需 API Key** 即可成功；`initialize` 返回允许协议版本、`tools.listChanged=false`、无 session id；未知版本 -32602/43005 | 无 Key 真 JSON-RPC；两次请求无状态 | — |
| AC-M0-37 | `tools/list` 无 Key → 43001/401，有 Key 成功；`tools/call` 无 Key → 43001；`ping` 无 Key 成功；未知 method -32601/43004 | 方法 × Key 矩阵 | [降级] |
| AC-M0-38 | `tools/call` 5 个工具 schema 校验：缺必填、超界、额外字段、数组/对象类型错 → 43005；handler 0 调用 | 参数 fuzz | [越权] |
| AC-M0-39 | `tools/call` 未知工具 → 43004；工具异常 → `isError=true` + 43009/43008，无堆栈/SQL；超时 → 43010 | mock handler raise/sleep | [降级] |
| AC-M0-40 | 5 个工具均只读：静态扫描 handler 无 INSERT/UPDATE/DELETE/DDL/commit；无 Text2SQL/任意 SQL 入参；业务库行数前后一致 | 扫描 + 运行计数 + 代码审 | [越权] |
| AC-M0-41 | 工具返回不含邮箱/手机号/token/file_path/完整正文；`excerpt<=500`、`stem_excerpt<=120`；学生面（M1）无他人数据、无排名 | 逐工具抓包扫描；边界长文 | [越权] |
| AC-M0-42 | 分钟 60/日 2000 限流：第 61 次 43007/429；日配额命中 43007；未知工具也计数；Redis 故障退进程内不失效鉴权 | 并发打点；断 Redis | [降级] |
| AC-M0-43 | 请求体 >64KiB → 413；非 JSON → 415；batch 数组/-32700/坏结构 → 对应 JSON-RPC 码 + 43005；不写工具审计；响应头 X-Request-Id 存在 | 协议健壮性 | — |

### 9.7 审计（44–47）

| 编号 | 验收项 | 测试要点 | 类别 |
|---|---|---|---|
| AC-M0-44 | 每个鉴权通过的 `tools/call`（ok/denied/error/timeout）恰好 1 行审计；字段齐全、`entry=mcp`、`confirm_result=none`、`subject_*` 来自 Key、`elapsed_ms>=0`、`created_at` 为 UTC naive | 5 工具 × 3 状态；行数 1:1；字段/时区断言 | [审计] |
| AC-M0-45 | 审计不存 args/result 原文；仅 `args_digest/result_digest`（`sha256:` 前缀）、`scope_snapshot` 无正文；禁止键请求也仅存字段名 | 构造敏感参数；SELECT 全列扫描；日志扫描 | [审计][越权] |
| AC-M0-46 | 审计写失败 fail-closed：返回 503/43008，不返回工具数据；服务端日志含 request_id/tool/status；不静默成功 | 审计表只读/断开；成功 handler | [审计][降级] |
| AC-M0-47 | 保留期 180 天：按 UTC cutoff 删 `created_at < cutoff`，不删新行；分批 5000；TTL 可配置 30..3650 | 造 181/179 天行；执行命令；计数；UTC/本地边界 | [审计] |

### 9.8 迁移与部署（48–50）

| 编号 | 验收项 | 测试要点 | 类别 |
|---|---|---|---|
| AC-M0-48 | 0016 只建 3 表；`down_revision=0014`；`0015.down_revision=0016`；0015 的 DDL 内容不变；`alembic heads` 恰好只有 0015；0015 未执行 | 空库升级；版本表；0015 upgrade/downgrade 体哈希对比；heads 集合 | [幂等] |
| AC-M0-49 | 显式 `upgrade 0016_m0_mcp_foundation` 成功；不带 revision 的全量升级被 CI 禁止；`downgrade 0014` 只在 0015 未执行时删 3 表，0014 业务数据不变；需 `DOWNGRADE_ALLOWED` | CI 脚本；SQLite/MySQL；表/行计数 | [幂等] |
| AC-M0-50 | compose `mcp-gateway`：无宿主端口、无 uploads 卷、健康检查可用；`MCP_KEY_PEPPER` 不出现在镜像/仓库/日志；`VECTOR_INDEX_ENABLED` 成对校验；构建后 `docker compose config` 无明文密钥 | 配置渲染；grep；镜像 history | [审计] |

### 9.9 M1 归属（M0 不判定；编号保留）

> R-2：以下两条在 M0 无学生可调用入口，不可达；**保留编号，归 M1 判定**，不得删除或改号。M0 只判定教师 Key 的角色/班级/scope 用例（见 AC-30/31/33/35）。

| 编号 | 验收项 | 测试要点 | 类别 |
|---|---|---|---|
| AC-M0-32 | **M1 判定（M0 不判定）**：角色不符 → 40301；个人域跨主体 → 43003；班级不符 → 40302；归档班 → 40305；均使用泛化文案，不泄露班是否存在 | M1 学生入口调教师工具；学生读他人个人域；教师调非自有；归档班 | [越权]（M1） |
| AC-M0-34 | **M1 判定（M0 不判定）**：学生 Key/学生个人域凭证策略按 M1 契约；M0 不签发学生 Key 且无学生工具入口 | M1 契约测试；M0 侧只断言“无入口/签发 CLI 拒绝” | [越权]（M1） |

**合计 50 条。** 分类覆盖（按主标签、多标签不重复计）：**越权 14、降级 12、幂等 12、审计 6、无标签 6**，合计 50。带次标签的 AC（如 AC-18「幂等+审计」、AC-22「降级+越权」、AC-27「降级+幂等」、AC-45「审计+越权」、AC-46「审计+降级」）只计入主标签。

---

## 10. 风险与回滚

### 10.1 风险登记

| 编号 | 风险 | 影响 | 触发 | 缓解 | 回滚 |
|---|---|---|---|---|---|
| R-01 | B 段脚手架 audit 字段与总册冲突 | 审计不可用/双口径 | 直接合并 B 稿 | 0016 重写，按 §7.2；双审核对字段清单 | 保留旧表导出，重跑 0016 |
| R-02 | B 段 raw `request_json/response_json` 存正文 | 隐私泄漏 | 未改字段就上线 | 删除列/停止写入；只存摘要；AC-M0-45 | 停网关，清表，重签 Key |
| R-03 | 0015 未解锁但已成为链尾 | 部署误推进到 0015 | 不带 revision 的全量升级 | 固定 `upgrade 0016`；CI 断言 heads=0015 且 current=0016；README 标注 | 先停服务、备份，按 0015 自己的回滚方案处理，再降 0016 |
| R-04 | 1024 维召回不足 | 答非所问 | 真实课程语料 | B1/20 query 评估；阈值可调；shadow 对比 | 升 collection v2 + 全量重嵌；不改旧 collection |
| R-05 | 嵌入供应商限流/费用 | 上传慢、检索降级 | 大文档/峰值 | 批量 32、仅上传/查询、无缓存 M0；预算 3s；熔断 | 关 `VECTOR_INDEX_ENABLED`，关键词兜底 |
| R-06 | 写入阻塞上传 | 上传超时 | 5000 chunks | 30s/文档预算，超出转 pending；CLI 重跑 | 关开关；同步上传变纯解析 |
| R-07 | Qdrant payload 成为第二份 PII | 越权/PII 扩散 | 把 content/name 写入 | 只写 8 个结构字段；AC-M0-09 | 删 collection 重建；不导出旧 payload |
| R-08 | 审计写失败导致业务不可用 | 外部 Agent 503 | DB 故障 | fail-closed 是刻意；监控 `audit_write_failed` | 修 DB；不得临时关闭审计 |
| R-09 | API Key 泄漏 | 越权读取 | 日志/前端/仓库 | 只存 hash、不落日志、服务端调用、60s last_used | 吊销 Key；换 pepper；全量重签 |
| R-10 | `Student.class_id` 仍有引用 | 0015 后运行时报错 | M0 新代码/既有 workbench | M0 禁用；另单清存量；0015 前跑全量 | 回滚 0015（若已执行）或改 enrollment |
| R-11 | SSE README 误导实现者写检索 | 范围漂移 | 直接照 README | 本册冻结前修订标题；代码审对照总册 | 撤销检索旁路 |
| R-12 | 5 工具输出含 PII | 越权/合规 | 直接返回 ORM | 显式 DTO；AC-M0-41 抓包扫描 | 关闭工具/网关 |

### 10.2 回滚层级

1. **工具级**：网关停用某工具（注册表删除/开关），不影响向量写入；已签发 Key 保留。
2. **网关级**：`MCP_GATEWAY_ENABLED=false` 或停 `mcp-gateway` 容器；REST/QQ 不受影响。
3. **检索级**：`VECTOR_INDEX_ENABLED=false` + 重启 api；检索立即关键词；Qdrant 数据保留可恢复。
4. **写入级**：同上；job 保留；恢复 true 后用 `--resume` 继续。
5. **数据级**：删除 collection 仅运维命令；先 alias 切回旧版，再延迟删新版。
6. **迁移级**：`alembic downgrade 0014_account_email_enrollment`（需 `DOWNGRADE_ALLOWED=1`）；**丢审计/Key 数据**，仅开发/演示可接受；生产不降级，回滚代码+停用表。

---

## 11. 待核实项

| 编号 | 事项 | 影响 | 核实方法 | 当前结论 |
|---|---|---|---|---|
| V-M0-01 | `embedding-3` 单请求真实上限（32 条是否安全） | 批大小/限流 | 分批 8/16/32/64 压测，记录 429/延迟 | 32 为保守值，待 B1 补测 |
| V-M0-02 | 800 字切片 + 1024 维在真实课程文档的 top1/top3 命中 | 阈值 0.35 | 20 个真实 query，人工标注相关切片，算 hit@1/hit@3 | 待评估，不阻塞 M0 |
| V-M0-03 | Qdrant v1.12.4 alias API 在现有镜像的确切行为 | 建库/切换 | 容器内 `POST /collections/aliases` 冒烟 | 文档支持；待实测 |
| V-M0-04 | 开发库是否仍 stamp 旧 `0016_ai_tool_call_log`，以及是否已有不可丢审计数据 | 重置 vs 0017 | `SELECT COUNT(*) FROM ai_tool_call_log`；查 `alembic_version`；备份 | 预计为空/测试；按 §7.5.2 先恢复旧文件降级，或重建开发库 |
| V-M0-05 | `Student.class_id` 在 0015 后残留引用清单 | M0 不得新增 | `grep -rn "student.class_id\\|Student.class_id" backend/app` | 已知 2 处兼容；待第 0 段清理 |
| V-M0-06 | 审计表 180 天保留期合规确认 | 清理策略 | 指挥官/合规确认 | 建议 180；待裁决；cutoff 按 UTC |
| V-M0-07 | M3 对外是否走反向代理 + TLS + IP 白名单 | M0 部署 | M3 方案 | M0 不发布公网 |
| V-M0-08 | 学生 MCP Key 是否开放 | scope/矩阵 | DQ-01 已裁决 A | **M0 不开放且无学生入口**；M1 学生个人域另立契约 |
| V-M0-09 | MySQL 版本是否 ≥8.0.16（CHECK 生效） | DDL 约束 | `SELECT VERSION()` | 部署检查；5.7 无法建表，必须升级至 8.0+ |
| V-M0-10 | 多 worker 下 alias ensure 并发 | 启动稳定性 | 2 workers 同时冷启动 | 已设计“已存在”兜底；待实测 |

---

## 12. 待裁决项

| 编号 | 问题 | 方案 A | 方案 B | 建议 |
|---|---|---|---|---|
| DQ-01 | 总册 §4.3 学生 MCP ✅ vs §1.1 不做学生侧开放 | M0 只签发教师 Key；M0 无学生工具入口；学生个人域归 M1 REST/SSE | M0 即支持学生 Key（个人域） | **A（已裁决）**；减少越权面；M1 另立学生契约 |
| DQ-02 | 旧 0016 脚手架已被移除/开发库可能仍 stamp 旧 revision | 单链 0014→0016→0015；开发库按 §7.5.2 重置（本文默认） | 保留旧数据，DBA 映射后 stamp 0016，再新增 0017 增补 | **A**（未提交、无生产数据）；若有不可丢数据选 B |
| DQ-03 | 任务包审计字段 vs 总册冻结字段 | 以总册为准，任务包字段做映射 | 双列并存兼容 | **A**；双列会制造 raw 副本与口径分裂 |
| DQ-04 | 新增 `ai_vector_sync_job` 第三张表 | 建表，落断点/重试 | 不建表，仅靠 `vector_id NULL` + 日志 | **A**；无 job 无法区分失败原因与删除重试 |
| DQ-05 | Qdrant 客户端依赖 | raw httpx（本文） | 新增 `qdrant-client` 锁定版本 | **A**；M0 只用 4 个 HTTP 动作，供应链最小 |
| DQ-06 | `entry` 枚举 | `floating/mcp`（总册） | `sse/mcp`（任务包字面） | **A**；M1 SSE 是 `floating` 的传输，不是入口身份 |
| DQ-07 | 审计保留期 | 180 天 | 365 天 | **A**；演示/课程周期够用，减少 PII 留存；合规另议 |
| DQ-08 | 空向量命中是否回关键词 | 默认否，配置可开 | 默认是 | **A**；避免掩盖向量质量问题；验收用 shadow 评估 |

---

## 13. 变更记录

| 版本 | 日期 | 编号 | 变更 |
|---|---|---|---|
| v1.0-candidate | 2026-11-27 | — | 首版候选：Embedding 1024、Qdrant alias、写入管线/断点、retrieve/scope、MCP 网关、5 只读工具、审计 DDL、0016 迁移、50 AC、B 段对齐与 8 项待裁决 |
| v1.1-candidate | 2026-11-27 | R-0～R-11；P2-1～P2-9 | **P0 1 项、P1 11 项、P2 9 项**：迁移改单链 `0014→0016→0015` 且 0015 不执行（R-0）；错误码三分工 40301/43006/43003（R-1）；AC-32/34 移 M1、M0 不判定（R-2）；initialize/ping 免 Key（R-3）；多班 Key 缺 `class_id`→43008（R-4）；审计 UTC（R-5）；envelope `Z`（R-6）；`visible_scope()` 唯一入口（R-7）；审计从 M0 写入并登记总册 §3.4 旧句待冻结时订正（R-8）；DDL 权威与实现漂移表（R-9）；超长截断+`original_len`（R-10）；M0 无学生工具入口（R-11）。P2：43xxx 现状订正、AC 分类重计、Redis 分区、错误码段表、43008/50301 边界、`skipped` 转移、学生 Key 表述清理、AC-04 边界、`paper_id` 越班→43006 |

---

## 附录 A：错误码与 scope 速查

### A.1 错误码（M0 语义；含代码已存在需重定义项）

| 码 | HTTP | 语义 |
|---|---|---|
| 43001 | 401 | 缺少 API Key |
| 43002 | 401 | API Key 无效/过期/吊销/主体停用 |
| 43003 | 403 | 个人域跨主体（M1；M0 无入口） |
| 43004 | 404 | 工具不存在（JSON-RPC -32601 时同业务码） |
| 43005 | 422 | 参数/协议/深度/批量不合法 |
| 43006 | 403 | scope 不足：缺功能 scope/越权字段/`paper_id` 越班 |
| 43007 | 429 | 分钟限流/日配额 |
| 43008 | 503 | 多班缺 `class_id`/依赖不可用/审计写失败 |
| 43009 | 500 | 网关内部错误 |
| 43010 | 504 | 工具调用超时 |

复用：40001 参数、40101 未登录、40102 会话过期、40301 角色、40302 班级、40305 归档、40401 不存在、40916 enrollment、42901 通用限流、50001 内部、50301 依赖。

### A.2 scope token

```text
overview:read
wrong:read
papers:read
scores:read
knowledge:read
class:<id>          # 正整数；不含 *；必须是教师自有 active 班
```

学生个人域凭证/scope 属 M1，另立契约；**M0 不签发学生 Key，也不定义学生 MCP scope token**。

---

## 附录 B：B 段脚手架对齐清单（必须逐项关闭）

| # | 现状 | 定稿要求 | 证据 |
|---|---|---|---|
| B-01 | 旧 `0016_ai_tool_call_log` 已移除 | 确认 `0016_m0_mcp_foundation` 建 3 表、down 0014；0015 依赖 0016 但不执行 | `alembic heads/current` |
| B-02 | audit 有 `request_json/response_json` | 删除；只存 `args_digest/result_digest` | `SHOW CREATE TABLE` |
| B-03 | audit 字段 `trace_id/caller_role/caller_id/class_id/latency_ms` | 冻结字段 `subject_role/subject_id/entry/tool_name/args_digest/result_digest/scope_snapshot/confirm_result/status/error_code/elapsed_ms/api_key_id/request_id/degraded/created_at` | 字段清单 |
| B-04 | `entry` 无、`confirm_result` 无 | 补列 + CHECK | DDL |
| B-05 | payload 无 `subject_id/doc_id/chunk_hash` | 按 §2.3 补齐 8 字段 | scroll |
| B-06 | payload 存 `content` | 删除；回表取 excerpt | scroll |
| B-07 | `knowledge_id` 实为 doc_id | `knowledge_id=chunk.id`；`doc_id` 单列 | 点/行对照 |
| B-08 | `chunk_id` 重复 `knowledge_id` | 只保留 `knowledge_id`（对外可叫 chunk_id） | payload |
| B-09 | 未回填 `knowledge_chunk.vector_id` | 每批成功后回填 | DB 查询 |
| B-10 | 无 `ai_api_key` | 建表 + HMAC + scope 校验 + 教师签发 CLI | DDL/CLI |
| B-11 | 无 `ai_vector_sync_job` | 建表 + 状态机（含 `skipped` 条件） | DDL |
| B-12 | 无 `retrieval` 正式 service | 新增 `retrieve/visible_scope`，QQ 不切 | 单测 |
| B-13 | 无 MCP 网关 | 新增 `app/mcp_gateway` + compose 服务 | 启动/冒烟 |
| B-14 | embedding 无重试/熔断 | 按 §1.3 补齐 | 测试 |
| B-15 | 43xxx 已存在，43003/43006 为旧语义 | 按 §5.5 重定义/改名；不得保留旧语义 | 枚举 |
| B-16 | 无 AC/双审 | 本册 50 AC + 双审 | 报告 |

---

## 附录 C：代码位置索引

| 主题 | 位置 |
|---|---|
| 上传/解析/切片/删文档 | `backend/app/services/knowledge_service.py:104-204`、`212-347`、`355-370` |
| 解析器基类/分块 | `backend/app/strategies/parser/base.py` |
| 现有 Embedding | `backend/app/services/llm/embedding.py` |
| 现有 LLM registry | `backend/app/services/llm/registry.py` |
| 现有路由/熔断 | `backend/app/services/llm/router.py` |
| 现有向量旁路 | `backend/app/services/vector_service.py` |
| Qdrant 健康探针 | `backend/app/qdrant_client.py` |
| QQ MySQL 检索 | `backend/app/services/bot_chat_service.py:111-139` |
| 鉴权依赖/G1-G3 | `backend/app/deps.py:56-190` |
| 班级守卫 | `backend/app/services/class_service.py:36-51` |
| 班级仓储 | `backend/app/repositories/class_repo.py` |
| 学生仓储/入班 | `backend/app/repositories/student_repo.py`、`backend/app/models/class_enrollment.py` |
| 试卷/作答/题目 | `backend/app/models/paper.py`、`attempt.py`、`question.py`、`answer_record.py` |
| 知识切片 | `backend/app/models/knowledge_chunk.py:16-38` |
| 统一响应/时间 | `backend/app/utils/response.py`、`backend/app/utils/time.py` |
| Redis Key | `backend/app/utils/cache_keys.py` |
| 配置 | `backend/app/config.py:14-229` |
| 错误码 | `backend/app/exceptions.py:7-80` |
| 迁移 0014/0015/0016 | `backend/alembic/versions/0014_account_email_enrollment.py`、`0015_drop_legacy_class_columns.py`、`0016_m0_mcp_foundation.py` |
| B 段脚手架 | `backend/app/models/ai_tool_call_log.py`（旧 `0016_ai_tool_call_log.py` 已移除） |
| compose | `deploy/docker-compose.yml` |
| Qdrant 镜像 | `deploy/docker-compose.yml:41` |

> 行号以 2026-11-27 工作区为准；B 段文件未提交，行号不作为契约。引用原则见 §0.3。

---

## 附录 D：双审清单（逐项给结论）

1. 1024 vs 2048 的取舍是否可接受？是否遗漏成本项？
2. 800/100 分块与“标题进 embed、文档名不进”的取舍是否会让标题命中失效？
3. alias/版本切换是否过度设计？M0 是否可直接用物理名？
4. 写入同步旁路 + job 表是否足够？无队列时的重试边界是否清楚？
5. `retrieve` scope 单班不变量是否与 M1 多班问答冲突？
6. 关键词回退是否可能放宽 scope 或掩盖质量？
7. 5 个工具的字段语义、分页排序、空值口径是否唯一可判定？
8. `scores` 教师返回学生姓名是否超出管理域最小必要？是否需默认脱敏？
9. 审计字段“只存摘要”是否足以排障？是否需允许受控原文抽样（本册默认否）？
10. 43001..43010 与既有 4xxxx 是否冲突？HTTP/JSON-RPC 双层映射是否清晰？
11. 单链 `0014→0016→0015` 且 0015 未执行，CI 断言 heads/current/DDL 哈希是否足够？
12. B 段脚手架重置/增量两条路径的取舍是否需指挥官现在裁决？
13. 学生 MCP 不开放与总册 §4.3 矩阵的冲突是否需改总册？
14. `MCP_KEY_PEPPER` 轮换=全量重签的运维成本是否可接受？
15. 审计保留 180 天与清理命令是否合规？
16. “审计写失败即 503”是否会放大依赖故障？是否接受 fail-closed？
17. 不引入 qdrant-client/MCP SDK 是否会在 M3 反复重写？
18. 工具无写操作，`confirm_result=none` 是否与 M2 状态机兼容？
19. 跨班二次校验的性能（top_k 回表 IN）是否可接受？
20. 单文档 5000 chunks 上限是否合理？超长课件是否应拆文件？

---

## 附录 E：冻结后最小冒烟脚本（人工）

```text
# 1. 迁移
cd backend
alembic heads                       # 期望只有 0015_drop_legacy_class_columns
alembic upgrade 0016_m0_mcp_foundation
alembic current                     # 期望 0016；0015 未执行

# 2. 表结构
SHOW CREATE TABLE ai_api_key;
SHOW CREATE TABLE ai_tool_call_log;
SHOW CREATE TABLE ai_vector_sync_job;

# 3. 签发教师 Key（CLI 输出一次明文，不入日志）
python -m app.tools.mcp_key issue --teacher-id <id> --class-id <id> --name smoke --expires-days 1

# 4. MCP 握手 / 列表（initialize/ping 免 Key；tools/* 需 Key）
POST /mcp  initialize                                      # 无 X-API-Key
POST /mcp  notifications/initialized                       # 无 X-API-Key
POST /mcp  tools/list  (X-API-Key: <KEY>)                  # 5 个；schema 无泄漏

# 5. 越权
POST /mcp  tools/call knowledge_search (X-API-Key: <KEY>) {"class_id": <非本班>, "query": "光合作用"}
# 期望 40302；审计 denied

POST /mcp  tools/call wrong_questions (X-API-Key: <KEY>) {"class_id": <本班>, "student_id": 999}
# 期望 43006；审计 denied；handler 未执行

# 6. 正常检索
POST /mcp  tools/call knowledge_search (X-API-Key: <KEY>) {"class_id": <本班>, "query": "光合作用", "top_k": 3}
# 期望 items>0，score 降序，无跨班

# 7. 审计
SELECT subject_role, subject_id, entry, tool_name, status, error_code, elapsed_ms, degraded
FROM ai_tool_call_log ORDER BY id DESC LIMIT 5;
# 期望 2 条 denied + 1 条 ok；无 request_json/response_json 列
```
