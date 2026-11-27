# 双审报告-02-M0分册（Codex 独立路径）

> 审核对象：`E:\ai-dev-projects\SproutLearn\docs\prd\PRD-M0-向量与MCP地基.md`（1974 行，v1.0-candidate，2026-11-27）
> 审核日期：2026-11-27
> 审核方式：只读复核；不修改分册、不修改业务代码、不执行迁移、不启动容器、不调用外部网络。
> 独立性说明：本报告按 **codex 独立路径**编写，未复制 opencode 报告内容，也未覆盖 `docs\双审报告-02-M0分册.md`。指挥官合并两份报告时按并集裁决。
> 总体结论：**不具备冻结条件**。P0 1 条、P1 11 条、P2 9 条；另有若干通过项和证据边界说明。

---

## 0. 重点复核结论

| 复核重点 | 结论 | 主要证据 |
|---|---|---|
| D-ITER-01/02/03/05/09 一致性 | **基本一致，但实现尚未完全按契约落地**。D-ITER-01 的“挂 LLM registry”在 `registry.py` 已有 `build_embedding()` 包装；D-ITER-02 独立容器、D-ITER-03 无写工具、D-ITER-05 主体来自鉴权、D-ITER-09 的 SSE 不适用于 M0 JSON-RPC，均可在契约层解释通。 | 总册 `:104-112`；M0 `:43-60`、`:680-693`；`backend/app/services/llm/registry.py:72-76` |
| 50 条 AC 是否可独立判定 | **50 条都写了，但分类统计错误，且 10 条口径需补条件、2 条被迁移冲突阻断、1 条归属 M1**。按本报告逐条表：A 可判定 13 条；B 实现后可直接判定 24 条；C 需补条件 10 条；D 不可执行 2 条；E 归属 M1 1 条。 | M0 `:1660-1750`；本报告第 4 节 |
| 3 张表与 0016 DDL | **表名、列名、顺序、索引、CHECK 基本对齐；类型/collation/ON UPDATE 存在漂移**。0016 使用有符号 `sa.BigInteger()`，DDL 为 `BIGINT UNSIGNED`；`key_hash` DDL 为 ASCII `CHAR(64)`，迁移为 `String(64)`；`updated_at` 未落 `ON UPDATE`。 | M0 `:1270-1410`；`backend/alembic/versions/0016_m0_mcp_foundation.py:20-113` |
| 5 个工具 schema 越权入口 | **没有发现可直接传 `student_id/subject_id/teacher_id/role` 的入参通道；但有“多班 Key 省略 class_id”的条件缺口，且 `scores` 教师 `paper_id` 的跨班校验未形成 AC**。 | M0 `:958-1230`、`:1714-1726` |
| 43001–43010 是否与现有码段冲突 | **无数字冲突，HTTP 映射一致；但总册分区表未登记 43xxx，且 M0 仍写“现有 ErrorCode 无 43xxx”的过期事实**。 | `backend/app/exceptions.py:42-51`、`:100-109`；总册 `:209-221`；M0 `:769-784`、`:1876` |
| “学生只读”是否写松 | **M0 没有学生写工具，也没有学生 MCP 入口；但总册 §4.3 仍把学生 MCP 标为 ✅，M0 `:876` 又写“未来只改开关、不改 middleware”，与 `:765` 的 `class_id` 禁入规则自相矛盾**。这是冻结前必须收口的文本口子，不是 M0 已有写权限。 | 总册 `:359-373`；M0 `:36`、`:522`、`:765`、`:876` |

**一句话结论**：M0 的安全主线（教师 Key、只读工具、主体来自鉴权、班级 scope）是成立的；当前不能冻结的主要原因不是“设计想放开学生”，而是迁移契约与指挥官 DQ-02=C 冲突，以及若干 AC/错误码/多班缺省行为尚未被写成唯一可判定规则。

---

### 0.1 D-ITER-01/02/03/05/09 逐项对照

| 决策 | 对照结论 | 证据 |
|---|---|---|
| D-ITER-01 | **契约一致，实现入口需统一**：M0 固定智谱 `embedding-3`、1024 维；`registry.py` 已有 `build_embedding()` 包装。当前 `vector_service` 直接调用 `build_embedding_client`，属于 P2-8 实现债，不改变 D-ITER-01 的契约结论。 | 总册 `:104`；M0 `:43-45`、`:130-143`；`backend/app/services/llm/registry.py:72-76` |
| D-ITER-02 | **一致**：M0 定义独立 `mcp-gateway` 容器、同仓库 service、独立 API Key 与限流；compose 片段 `:1584-1609`。实际 `deploy/docker-compose.yml` 尚未加入该服务，属于实现未交付，不是契约冲突。 | 总册 `:105`；M0 `:46`、`:680-693`、`:1584-1609` |
| D-ITER-03 | **一致**：5 个工具全部只读，没有写业务库工具；`confirm_result` 在 M0 固定 `none`，为 M2 确认动作保留字段，不应把 M2 规划当 M0 bug。 | 总册 `:106`；M0 `:33-34`、`:948-956`、`:1349` |
| D-ITER-05 | **一致**：工具主体 `subject_id` 来自 `teacher.id/student.id`，不接受入参；MCP 教师 class 来自 Key scope ∩ 自有 active 班；学生个人域只走 M1 REST/JWT。 | 总册 `:108`；M0 `:49`、`:509-524`、`:595-597` |
| D-ITER-09 | **不冲突**：M0 的 `/mcp` 是 JSON-RPC 工具入口，不是 AI 回答流；M0 明确不提供 SSE、`GET /mcp → 405`。D-ITER-09 约束 M1/M2/M3 的悬浮助手等 AI 响应，M1 再落 SSE 合理。 | 总册 `:112`；M0 `:58`、`:693`、`:1344` |

**D-ITER 小结**：五项均可解释为一致或“契约一致、实现待落地”；没有发现 M0 分册主动违反已冻结 D-ITER 的条款。

---

## 1. P0 必须修复（冻结阻断）

### P0-1 迁移契约仍写“双 head”，与指挥官 DQ-02=C 及工作区单链相反；AC-48/49 当前必失败

**证据类型：代码确证 + git diff 实测。**

- 任务包 20 已明确裁决：`DQ-02 = C（重排）`，形成 `0014 → 0016_m0_mcp_foundation → 0015` 单链，见 `docs\任务包-20-迁移链重排与M0对齐.md:13`；A 段执行要求修改 0015 的 `down_revision`，见同文件 `:34-38`。
- 工作区实际状态：
  - `backend\alembic\versions\0016_m0_mcp_foundation.py:3` 写“0014 → 0016 → 0015 单链”；
  - 同文件 `:12-13`：`revision="0016_m0_mcp_foundation"`、`down_revision="0014_account_email_enrollment"`；
  - `backend\alembic\versions\0015_drop_legacy_class_columns.py:18-19`：`revision="0015_drop_legacy_class_columns"`、`down_revision="0016_m0_mcp_foundation"`；
  - `git diff -- 0015` 只显示 `down_revision` 一行变化；`0016_ai_tool_call_log.py` 已删除、`0016_m0_mcp_foundation.py` 为新文件（`git status` 为 `D` / `??`）。
- M0 分册仍按旧双 head 写：
  - `:28` 交付项写“双 head 处理”；
  - `:1449-1455` 明确“0015 与 0016 是并列 head”，要求 `alembic heads` 看到两个 head，禁止把 0016 的 `down_revision` 改为 0015；
  - `:1518` 写“0015 未执行/已执行均不受影响（非其祖先/后代）”，在单链下这句话为假，0016 已是 0015 的祖先；
  - `:1525` CI 断言仍期望两个 head；
  - `:1746-1747` AC-48/49 仍按双 head 写；
  - `:1806` DQ-02 仍写“A（重写 0016，开发库降级重跑，本文默认）”；
  - `:1862` B-01、`:1942` 附录 E 仍按双 head。
- 因此按现状执行 AC-48 的 `git diff 0015 为空` 必定失败；AC-49 的“`upgrade head` 在多 head 下失败”也不可能按原断言成立。

**可执行结论（推荐，按指挥官 DQ-02=C）：**

1. 把 M0 `§0.1` 的“双 head 处理”改为“单链重排：`0014 → 0016 → 0015`；0015 保持未执行”。
2. 把 `§7.5.1` 改为：0016 的 `down_revision=0014`；0015 的 `down_revision=0016`；0015 内容除该行外不变；`alembic heads` 只有 `0015` 一个 pending head；`alembic current` 为 `0016`；禁止 `upgrade head` 的原因改为“会顺带执行 0015”，不再写“多 head 报错”。
3. AC-48 改为：`0016` 只建 3 表；0015 只改 `down_revision` 一行、未被升级；`alembic heads` **一个**（`0015_drop_legacy_class_columns`）；`alembic current` 为 `0016`；`git diff 0015` 预期只有 `down_revision` 一行，不能断言为空。
4. AC-49 改为：显式 `upgrade 0016_m0_mcp_foundation` 成功；`upgrade head` 由运行手册/CI 禁止；若误跑会执行 0015，必须被闸门拦截；`downgrade 0014` 从 current=0016 只删 3 表且不触业务数据。
5. `§7.5.4` 删除“0015 已执行也不受影响（非其祖先/后代）”；改为“0016 是 0015 的父 revision；0015 未执行时 downgrade 0016 只删 3 表；0015 已执行时须先回退 0015”。
6. `§7.5.5` CI、附录 E、B-01、DQ-02 表全部同步；DQ-02 建议列改为 **C**。

**备选方案（不推荐）**：如果坚持双 head，必须撤销 A 段对 0015 的修改并恢复旧 0016，重新裁决；这与当前已落地工作区相反，且会重新引入 `upgrade head` 多 head 问题。

---

## 2. P1 本次迭代必须处理（冻结前收口）

### P1-1 主体 ID 入参错误码双口径：总册 §4.5 写 40301，M0 写 43006；AC-29 又把两个码混在一条

**证据类型：代码/文档确证。**

- 总册 `:410`：“LLM 传入主体 ID → `40301` + 审计 denied”。
- M0 `:765`、`:780`：禁止键命中 → `43006 MCP_SUBJECT_PARAM_FORBIDDEN`；`:758-763` 列出的禁止键包含 `subject_id/student_id/teacher_id/user_id/owner_id/...`。
- M0 `:1712` AC-29 写“请求带 `student_id/subject_id` → 拒绝 43006（REST 侧 40301+审计 denied）”，同一条 AC 同时出现两个错误码，且 REST 入口在 M0 不存在（`:524` 明确学生个人域只走 M1 REST/JWT）。
- 这不是数值冲突，而是**入口语义未拆清**。

**可执行结论：**

- 固化映射：`MCP tools/call` 入参主体字段 → `43006`；M1 REST/悬浮球入参主体字段 → `40301`；两者都写 `status=denied` 审计。
- AC-29 拆成两条：
  - M0 可测：MCP `tools/call` 参数含 `subject_id/student_id` → 43006、handler 0 调用、审计 denied；
  - M1 生效：REST 请求带主体字段 → 40301、审计 denied；M0 只保留契约说明，不作为 M0 验收。
- 总册 §4.5 表格补脚注“MCP 入口为 43006；REST 入口为 40301”，D 段同步登记。

### P1-2 AC-32 与 AC-34 对“学生调工具”的期望互相矛盾，且 M0 不可构造

**证据类型：代码/执行顺序确证。**

- M0 `:745-748` 的中间件顺序：API Key 提取/校验在前，工具注册表和角色/scope 校验在后。
- `:522`、`:777`：M0 `MCP_ALLOW_STUDENT_KEYS=false`，学生 Key 在鉴权阶段直接 `43003`。
- AC-32 `:1715` 却写“角色不符 → 40301；测试要点：学生调教师工具”；AC-34 `:1717` 又写“手工插入 student Key 也 43003”。
- 因此“学生 Key 调教师工具”在 M0 永远先得到 43003，不可能得到 40301；AC-32 的该用例与 AC-34 不可能同时通过。

**可执行结论：**

- 把 AC-32 的 M0 可测场景改为：教师 Key 缺少某工具所需 resource scope（`overview:read` 等）→ 40301；教师 Key 请求不在 Key 班集合的 class_id → 40302；归档班 → 40305。
- “学生 Key 调教师工具”移到 M1 学生 REST 或未来学生 Key 评估项，并写明预期 43003 先于 40301。
- 增加判定表：鉴权阶段 43003 > 角色阶段 40301 > 班级阶段 40302/40305；AC-34 保留 M0 的 43003 断言。

### P1-3 多班 Key 省略 `class_id` 的条件未冻结；AC-38 的“缺必填”只对 `knowledge_search` 有 `required`

**证据类型：schema 代码确证；越权路径为机制推断（未实测）。**

- 5 个工具 schema 都有 `additionalProperties: false`，但 `study_overview:963-970`、`wrong_questions:1025-1036`、`papers:1073-1083`、`scores:1122-1132` 都没有 `required`；只有 `knowledge_search:1217` 有 `"required":["query"]`。
- 正文却写“`class_id` 必填（单班 Key 可省）”，见 `:975`、`:1089`、`:1167`、`:1223`；错误码和校验落点没有写明。
- 如果实现者把“多班 Key 省略 class_id”解释成“取 Key 的第一个班/聚合全部班”，就会形成跨班读取；`retrieve` 的单班不变量只保护检索，不保护直接查 DB 的 `study_overview/scores`。
- AC-38 `:1726` 说“5 个工具 schema 校验：缺必填……”，但其余 4 个工具没有 `required` 字段，fuzz 会空转。

**可执行结论：**

- 在 M0 §5.7 或工具总表补冻结规则：`class_id` 仅在 `key.class_count==1` 时可省；多班 Key 缺省一律 `43005`，handler 0 调用；任何 handler 禁止循环多班聚合，单次调用必须解析为恰好 1 个班。
- 5 个工具 schema 增加条件校验说明（JSON Schema 无法表达“按 Key 班数条件 required”时，写明 handler 前置校验及错误码）。
- AC-38 增加“多班 Key 省略 class_id → 43005、handler 0 调用”；AC-30 增加“多班 Key 缺省不落任一班”。

### P1-4 50 条 AC 的四类统计错误，无法作为覆盖率声明

**证据类型：脚本实测（`Select-String '^\\| AC-M0-\\d+'`）。**

- 实际 50 行 AC；标签出现次数：越权 16、降级 13、幂等 13、审计 7，合计 49 次。
- 5 条多标签（AC-18、AC-22、AC-27、AC-45、AC-46），6 条无标签（AC-01、04、11、28、36、43）。
- 44 条有至少一个标签 + 6 条无标签 = 50；49 次标签出现 - 5 次重复 = 44 条有标签。
- M0 `:1750` 写“越权 20、降级 14、幂等 11、审计 8，多标签重复计，按主标签统计合计 50”。20+14+11+8=53，既不是 49 次出现，也不是 50 条主标签；当前统计不可复现。

**可执行结论：**

- 二选一冻结口径：
  - “标签出现次数”：越权 16 / 降级 13 / 幂等 13 / 审计 7，无标签 6；明确多标签重复计。
  - “主标签唯一”：给每条 AC 指定唯一主标签，6 条无标签的 AC 分配到四类或新增“协议/实现”类，重新计数并保证合计 50。
- AC-18 的 `[审计]` 建议删掉或改成 `[幂等]`：向量 job 不是 `ai_tool_call_log` 工具审计，当前标签会让审计覆盖率虚高。
- 建议在 AC 表末尾增加“标签统计脚本”命令，避免手写数字漂移。

### P1-5 0016 迁移与 §7 DDL 的类型/collation/ON UPDATE 漂移

**证据类型：代码确证。**

| 对象 | §7 DDL | 0016 迁移 | 影响 |
|---|---|---|---|
| `ai_api_key.id/owner_id/rotated_from_id` | `BIGINT UNSIGNED`（`:1274`、`:1279`、`:1285`） | `sa.BigInteger()` 有符号（`:23`、`:28`、`:34`） | 模型使用 `bigint_unsigned()`，autogenerate 会漂移 |
| `ai_api_key.key_prefix` | `VARCHAR(12) ascii_bin`（`:1275`） | `sa.String(12)` 默认 utf8mb4（`:24`） | 排序/比较语义不同 |
| `ai_api_key.key_hash` | `CHAR(64) ascii_bin`（`:1276`） | `sa.String(64)`（`:25`） | 同上，长度一致但不是 CHAR/collation |
| `ai_tool_call_log.id/subject_id/api_key_id` | `BIGINT UNSIGNED`（`:1309-1321`） | `sa.BigInteger()`（`:80-92`） | 同上 |
| `ai_tool_call_log.elapsed_ms` | `INT UNSIGNED`（`:1320`） | `sa.Integer()` 有符号（`:91`） | 契约类型不一致 |
| `ai_vector_sync_job.id/doc_id/class_id` | `BIGINT UNSIGNED`（`:1388-1390`） | `sa.BigInteger()`（`:47-49`） | 同上 |
| `ai_vector_sync_job.attempts/chunk_total/chunk_done/cursor_index` | `INT UNSIGNED`（`:1394-1397`） | `sa.Integer()`（`:53-56`） | 契约类型不一致 |
| `updated_at` | `ON UPDATE CURRENT_TIMESTAMP`（`:1287`、`:1402`） | 只有 `server_default`，无 onupdate（`:36`、`:61`） | DB/ORM 更新时间行为不一致；§7.5.3 `:1503` 的说明也未落到模型 |

- 列名、顺序、索引、CHECK 约束基本一致；上述是类型层漂移，不是表结构缺失。当前尚未执行生产迁移，风险主要在“模型 autogenerate 漂移”和“MySQL 上实际列类型与契约不一致”。

**可执行结论：**

- 以总册/模型的无符号类型为准，0016 改为复用 `backend/app/models/base.py` 的 `pk_bigint()/bigint_unsigned()/int_unsigned()/tinyint()`；`key_prefix/key_hash` 显式使用 MySQL ASCII CHAR/VARCHAR collation。
- 若决定以 0016 有符号类型为准，则必须同步修改 §7 DDL 和三个模型；二选一，不能三处不一致。
- `updated_at` 在模型/迁移中至少落一处 `onupdate=func.now()`；AC-47 不涉及，但后续 autogenerate 验收应覆盖。

### P1-6 AC-04 的“超长拒绝”与 §3.3 的“截断”矛盾，三层边界未拆

**证据类型：文档交叉确证。**

- §1.2 `:167`：调用方保证单文本 ≤1000，client 不静默改写；
- §3.3 `:377`：管线实际执行 `text[:1000]`，这是静默截断；
- `:558`：`retrieve` query 1..500，超长 → `ValidationError`（网关 43005）；
- `:1212`：工具 schema query `maxLength=200`；
- AC-04 `:1667`：写“1000/1001；500/501；返回 43005”，没有区分 embed client、retrieve、工具 schema 三层。1001 在管线中可能先被 `text[:1000]` 截断，201..500 在工具 schema 层已被 200 拒绝，测试无法独立判定。

**可执行结论：**

- AC-04 拆成三条：
  1. `EmbeddingClient`：调用方传入 1001 字符时的行为必须唯一（建议明确为 `EmbeddingUnavailable(reason="text_too_long")`，或在 client 层不接收超长；二者只能选一）。
  2. `retrieve()`：query 500/501 → 43005。
  3. 工具 schema：query 200/201 → 43005，handler 0 调用。
- §3.3 的 `text[:1000]` 与“client 不静默改写”必须改成同一口径：要么管线先校验再截断并记录 `text_truncated`，要么删除“超长拒绝”措辞；不能同时存在。

### P1-7 AC-46 注入方式未定义；AC-50 的 `docker compose config` 不能证明密钥不泄漏

**证据类型：AC 文本确证；Compose 行为为机制推断（未在本报告重新执行）。**

- AC-46 `:1739` 只写“审计表只读/断开”，没有定义如何注入失败：是 revoke INSERT、替换 SessionLocal、还是关闭 DB？不同注入方式会得到不同的“是否返回工具数据/是否写日志”结果，测试者无法独立判定。
- AC-50 `:1748` 要求“构建后 `docker compose config` 无明文密钥”。当前 `deploy/docker-compose.yml` 的多个服务使用 `env_file: ../.env`（`:9`、`:28`、`:57`、`:74`）；Compose `config` 会渲染 resolved config，输出可能包含 `.env` 展开值，因此它不能作为“pepper 不泄漏”的证明，反而可能把真实密钥写进 CI 日志。`deploy/docker-compose.yml` 目前也没有 `mcp-gateway` 服务，AC-50 现在无法执行。

**可执行结论：**

- AC-46 固定注入方式，例如：测试用 dependency override/工厂注入一个 `audit_session_factory`，其 `commit()` 抛异常；断言 handler 被调用一次、响应 503 + `code=43008`、响应不含工具数据、审计行 0、服务端日志含 `audit_write_failed/request_id/tool/status`。
- AC-50 改为：
  - `docker compose config --quiet` 只验证语法；
  - 镜像 history、容器环境、仓库 grep 分别验证 `MCP_KEY_PEPPER` 只来自 secret/env，不写入镜像层；
  - 任何命令不得把 resolved config 打到 CI 标准输出；需要检查时写入临时文件并在同一步删除，且用占位符而非真实 `.env`。
- AC-50 的 `mcp-gateway` 服务必须先实现并加入 compose，否则该 AC 标记“实现后验”。

### P1-8 “学生只读”没有实际写松，但有两处文本口子必须冻结前修正

**证据类型：文档确证；未发现学生写工具。**

- 正面事实：M0 `:33-34` 明确 5 个工具只读、无写业务库工具；`:36` 明确不开放学生 MCP；`:522` 学生 MCP 直接 43003；`:869` scope 不允许 `*`、`admin`、`write`、`student:*`；工具总表 `:948-956` 无写工具。M0 没有学生写入口。
- 口子一：总册 §4.3 `:369-370` 仍把“我的试卷/作答记录”“我的成绩与讲评”的学生 MCP 标为 ✅，与 M0 DQ-01 A / `:36` 冲突。若不订正，后续实现者可以拿总册矩阵主张学生 MCP。
- 口子二：M0 `:876` 写“学生 Key 未来只改开关与签发策略，不改 middleware”；但 `:765` 明确“未来学生 Key 打开时，`class_id` 自动进入禁止集”，且 `:519` 学生 scope 只取激活班。学生 Key 的单班 scope 和 `class_id` 禁入必然涉及 middleware 分支，`":876"` 的“不改 middleware”与安全不变量自相矛盾。

**可执行结论：**

- D 段把总册 §4.3 学生 MCP 整列改为“M0 不开放；M1 后评估”，并补 DQ-01 登记。
- M0 `:876` 改为：“M0 不签发学生 Key；未来开放必须同时修改 middleware 的单班 scope、`class_id` 禁入集、审计主体来源，并走 D-ITER 变更流程；不得只改开关。”
- AC-34 保留“手工插入 student Key 也 43003”；增加“学生 Key 即使伪造成功，也不得进入管理工具 handler”的断言（实现后验）。

### P1-9 总册“M1 起写入审计”和 `created_at UTC` 与 M0 的 M0 审计/S1 naive 口径冲突

**证据类型：文档交叉确证。**

- 总册 `:298` 标题写“新增工具调用审计（M0 建表，M1 起写入）”；但 M0 的 MCP `tools/call` 在 M0 就写审计：`:754`、`:1376-1379`、AC-44 `:1737`、AC-45 `:1738`。这会让实现者误以为 M0 网关不需要写审计。
- 总册 `:315` 把 `created_at` 标为 UTC；M0 `:1356` 写 `created_at` 为 S1 naive Asia/Shanghai，`:409` 的 `started_at/finished_at` 也是 S1 naive。总册 §3.2.2 `:239` 又明确 S1 仍按 `now_naive()` Asia/Shanghai。总册自身 §3.2 与 §3.4.2 不一致；M0 跟随 S1，但 AC-44/47 对时间字段的断言会歧义。

**可执行结论：**

- 总册 §3.4.2 改为“M0 建表，M0 起写 `entry=mcp`；M1 起追加 `entry=floating`”，并明确 M0 审计写入时机。
- 总册 §3.2.2 或 §3.4.2 二选一：要么把 `created_at` 标为“S1 naive Asia/Shanghai，序列化转 Z”，要么把 M0 的 S1 说明改为 UTC；不能总册说 UTC、M0 说 naive。
- AC-44/47 增加字段级时间口径断言：DB 读出的 `created_at` 语义、API 输出的 Z 字符串、`started_at/finished_at` 的 naive 存储分别断言。

### P1-10 `initialize`/`notifications` 的鉴权矩阵不清，AC-36/37 无法独立判定

**证据类型：文档确证。**

- §5.4 `:735-755` 把 API Key 提取列为第 7 步，字面上对所有方法生效；但 AC-36 `:1724` 只写“`initialize` 返回允许协议版本……两次请求无状态”，没有说是否带 Key；AC-37 `:1725` 只点名“`tools/list` 无鉴权 → 401；有鉴权成功”，对 `initialize/ping/notifications/initialized` 的鉴权期望没有逐项写明。
- 如果 initialize 必须带 Key，AC-36 必须显式带 `X-API-Key`；如果 initialize 可匿名，则 §5.4 要加豁免，并明确不写工具审计。否则测试者可以写出两种都“符合”的用例。

**可执行结论：**

- M0 冻结方法矩阵：`GET /mcp/health` 独立、匿名；`POST /mcp` 的 `initialize/ping/tools/list/tools/call/notifications/initialized` 是否要求 Key 逐项列出；建议 M0 统一要求 Key（健康探针除外），避免公网探测面。
- AC-36 明确“带有效教师 Key”；AC-37 增补 `ping/notifications/initialized` 的无/有 Key 断言。
- 若不要求 initialize 带 Key，必须写明“不进入工具审计、只写安全日志”，并补 AC。

### P1-11 `scores` 教师 `paper_id` 跨班校验未形成 AC；`papers` 的 draft 可见性也缺少学生侧断言

**证据类型：schema/语义确证；跨班读取为机制推断（未实测）。**

- `scores` 教师语义 `:1170` 只写“该卷必须属于该班”，但 schema `:1122-1132` 只限制 `paper_id >=1`；AC-30 只测 `class_id` 交集，没有测“教师 Key 的 A 班 + B 班 paper_id”。如果 handler 先按 `paper_id` 取 attempt 再过滤，可能读到 B 班；如果先按 class_id 过滤则安全。当前契约没有给出唯一实现约束。
- `papers` 教师 `:1089` 默认返回 `draft/published/closed` 全部状态；学生只返回 `published`。M0 只签发教师 Key，所以 M0 不应返回学生视图；但 M1 学生视图需要一条“draft/closed 永不可见”的 AC，当前没有。

**可执行结论：**

- AC-30 增补：教师 Key scope=A 班，传 B 班 `paper_id` → 40302（或统一空结果，必须二选一）且不返回任何 attempt 行；handler 必须先做 `paper.class_id == class_id` 校验。
- AC-41 或 M1 清单增补：学生视图只返回 `published`，`draft/closed` 在任何参数组合下均不可见；M0 可先做 service 层单测。
- `papers` 教师返回 draft 是管理域允许行为，不应误判为越权；但必须在文档中写明“仅教师 MCP，学生 M1 视图不继承该默认”。

---

## 3. P2 远期优化/文档一致性（不阻断冻结，但应登记）

### P2-1 事实基线过期：43xxx 已存在、模型数与 B-01 旧脚手架描述不一致

- M0 `:771` 写“现有 `ErrorCode` 无 43xxx”，`:1876` B-15 写“无 43xxx 错误码”；实际 `backend/app/exceptions.py:42-51` 已有 43001–43010，`:100-109` 已有 HTTP 映射。应改为“截至基线已落地，冻结时核对”。
- M0 `:68` C-01 写“现有 30 个 `__tablename__`：29 + B 段 1”；实际脚本计数为 32 个（29 基线 + 3 个 M0 模型）。M0 自己又说“32 为 M0 定稿总数”，前后不一致。
- M0 `:1862` B-01 仍描述 `0016_ai_tool_call_log` 只建 1 表；该文件已删除，应改成“旧脚手架已删除，0016_m0_mcp_foundation 建 3 表”。

### P2-2 总册 §3.1.3 错误码分区表未登记 43xxx

- 总册 `:209-221` 的分区表只有 400/401/403/404/409/413/415/422/429/500/503，没有 43xxx；M0 `:769-784` 已使用 43001–43010。数值无冲突，但后续分册不知道 43xxx 已被 MCP 占用。
- 建议 D 段补一行：`43001–43099 | MCP 网关 | M0 已用 43001–43010`。

### P2-3 43008 与既有 50301 的语义重叠

- M0 `:782` 把 `43008` 同时用于“DB/Qdrant/embedding 全失败”和“审计写失败”；`:202`、`:611`、`:861`、`:1378` 又出现 `503/43008` 并列。
- 既有 `DEPENDENCY_UNAVAILABLE=50301`（`exceptions.py:62`）已表达依赖不可用。建议 M0 明确：`43008` 仅作为 MCP 网关出口码；内部 REST/服务仍用 50301；或把审计失败单独定义，避免前端分支二义。AC-39/46 需要写清“HTTP 503 + body code 43008”还是“50301”。

### P2-4 `ai_vector_sync_job.status=skipped` 无产生条件；`reindex` 状态迁移只在文字中带过

- DDL `:1408` 的 CHECK 包含 `skipped`；状态机 `:397-402` 只有 pending/running/succeeded/partial/failed，没有 `skipped` 的进入/退出条件。`:441` 的 health `qdrant=skipped` 是健康状态，不是 job 状态，不能作为 job `skipped` 的产生依据。
- `operation` CHECK 包含 `reindex`（`:1407`），状态机 `:401` 只在 `succeeded → pending` 括号中提到 reindex；建议补一条显式 `index/reindex/delete` 的 job 生命周期表，避免实现者把 reindex 当 index 复用。

### P2-5 `updated_at ON UPDATE` 未落模型/迁移

- §7 DDL `:1287`、`:1402` 有 `ON UPDATE CURRENT_TIMESTAMP`；0016 `:36`、`:61` 只有 server_default；模型 `ai_api_key.py:33`、`ai_vector_sync_job.py:37` 也没有 `onupdate`。`base.py:53-58` 的 `TimestampMixin` 有 onupdate，但这两个模型未继承。
- 影响：DB 直连更新与 ORM 更新的 `updated_at` 行为不一致；autogenerate 可能反复提示漂移。建议统一继承 `TimestampMixin` 或显式 `onupdate=func.now()`。

### P2-6 AC-18 的 `[审计]` 标签不准确

- AC-18 `:1691` 是“删除文档 + Qdrant job”，`[幂等][审计]` 中的审计对象没有定义；`ai_vector_sync_job` 不是 `ai_tool_call_log`。这会让“审计覆盖率”统计虚高。建议改成 `[幂等]`，或明确“审计=job 记录”并单独定义。

### P2-7 B 段实现与 M0 契约的已知漂移（实现债，不是分册设计错误）

以下均在 `backend/app/services/vector_service.py`，属于 B 段后续对齐项；本报告不据此否定契约，但冻结前必须让实现者知道“不能拿现状冒烟替代 M0 AC”：

- `ensure_collection()` 只用物理 `settings.qdrant_collection`（默认 `kb_chunks`），没有 alias `kb_chunks → kb_chunks_v1`、没有 alias 维度/距离校验（`:35-54`）；与 §2.1/§2.7 不一致。
- payload `source_type="knowledge_doc"`（`:134`），M0 `:271` 要求 `document`；`chunk_hash` 返回 `"sha256:" + hexdigest`（`:98-99`），M0 `:272` 要求 64 位小写 hex、无前缀。
- `upsert_chunks()` 每次对传入 chunks 全量 embed（`:116-118`），没有“同 id + 同 chunk_hash 跳过”的幂等判断；AC-14 的“embedding 调用数 0”当前不成立。
- `index_document()` 失败时 `raise`（`:286-298`），调用方 `knowledge_service.py:182-187` 已包 `try/except`，因此上传不 5xx 这一条当前可解释为满足；但 job 的 attempts 没有累加，AC-17 的 `attempts>=3` 需要实现补齐。

### P2-8 `vector_service` 直接调用 `build_embedding_client`，未走 registry 包装

- `backend/app/services/llm/registry.py:72-76` 已有 `build_embedding()`；但 `vector_service.py:21`、`:116`、`:160` 直接 import/调用 `build_embedding_client`。契约层 D-ITER-01 的“挂 registry”可以解释为已有入口，但实现没有使用该入口，后续替换 provider 时容易绕过统一配置。
- 建议 B 段统一从 `llm.registry.build_embedding()` 获取 client；这是实现债，不影响本次 M0 分册的 P0/P1 判定。

### P2-9 AC-42 的 Redis 故障日配额 fail-open 需要审计/可观测性说明

- M0 `:817` 写“Redis 故障：分钟限流退化进程内固定窗口；日配额记录 warning 后放行”；AC-42 `:1730` 只要求“Redis 故障退进程内不失效鉴权”。日配额在故障时是 fail-open，契约没有要求记录 `degraded`/审计或 health 标记，运营上无法发现配额保护失效。
- 建议明确：日配额 Redis 故障时 `warning + metric + health degraded`，且不影响鉴权；如果这是可接受的 fail-open，必须在 AC 中写明“放行且记录”，否则测试者会误以为应拒绝。

---

## 4. 通过项（不列入 P0/P1/P2）

1. **5 个工具均只读**：`study_overview/wrong_questions/papers/scores/knowledge_search` 无 INSERT/UPDATE/DELETE/DDL 工具；D-ITER-03 的“学生一期只读”在 M0 工具清单上成立。
2. **schema 无主体参数通道**：5 个 schema 都是 `additionalProperties: false`，参数集合仅 `class_id/range_days/knowledge_tag/page/page_size/status/paper_id/query/top_k/score_threshold/source_type`；没有 `subject_id/student_id/teacher_id/user_id/owner_id/role/openid/api_key_id` 等直接入参。
3. **班级 scope 主线成立**：MCP `class_id` 只能用于在 Key scope 内选班；scope 校验为 `key 班 ∩ 自有班 ∩ active 班`，越权走 40302/43006；未发现“凭 class_id 直接新增班”的 schema 通道。
4. **错误码数值无冲突**：`exceptions.py:42-51` 的 43001–43010 与 40001/401xx/403xx/404xx/409xx/413xx/415xx/422xx/429xx/50001/503xx 不重叠；`:100-109` 的 HTTP 映射与 M0 §5.5 表一致。
5. **D-ITER-02/03/05 基本一致**：独立 `mcp-gateway` 容器、同仓库 service、无写工具、主体 ID 来自鉴权；M0 `:680-693` 的“无状态、不持久化 session、不引入 MCP SDK”与总册方向一致。
6. **D-ITER-09 不构成 M0 冲突**：M0 `:693` 明确 `POST /mcp` JSON、`GET /mcp → 405`、不提供 SSE；D-ITER-09 约束的是悬浮助手等 AI 响应，M0 网关是 JSON-RPC 工具入口，不产生 SSE。M1 再落 SSE 是合理的分期。
7. **表结构骨架对齐**：3 张表的表名、列名、顺序、索引名和 CHECK 约束与 §7 基本一致；无 FK 的多态主体设计也符合总册方向。
8. **学生 MCP 默认拒绝**：`MCP_ALLOW_STUDENT_KEYS=false`、学生 Key 43003、`ai_api_key` 保留 student 枚举但 M0 不签发；未发现“学生可直接写”的实现路径。

---

## 5. 50 条 AC 逐条可判定性表

> 图例：
> **A** = 契约已足够，可直接写确定性测试；**B** = 契约可判定，但依赖尚未交付的 M0/B 段实现，需“实现后验”；**C** = 需补条件（入口/错误码/注入方式/边界口径未冻结）；**D** = 当前不可执行（P0 迁移冲突）；**E** = 归属 M1，M0 不可构造。

| AC | 结论 | 主要依据/缺口 |
|---|---|---|
| AC-M0-01 | A | 固定 embedding-3/1024；假 provider 可断言请求体 |
| AC-M0-02 | A | 32 条切批、顺序、空列表零请求均可 mock |
| AC-M0-03 | C | 写 10s/2 retry、查 3s/0 retry 与 breaker purpose 未定义如何传入；当前 `EmbeddingClient.embed` 无 purpose 参数 |
| AC-M0-04 | C | 1000/1001、500/501、200/201 三层边界与“截断 vs 拒绝”矛盾，见 P1-6 |
| AC-M0-05 | A | 坏向量整批失败、Qdrant 0 点可测 |
| AC-M0-06 | A | 禁止跨模型回退，配置单 provider 可测 |
| AC-M0-07 | A | 捕获日志断言敏感字段；需确保日志层可注入 |
| AC-M0-08 | B | alias/物理 collection 契约清楚，但当前实现无 alias，见 P2-7 |
| AC-M0-09 | B | 8 字段 payload 契约清楚，但当前 `source_type/chunk_hash` 不符 |
| AC-M0-10 | A | 维度/距离不符启动失败可构造 |
| AC-M0-11 | A | 800/100/700 与 chunk_index 连续可单测 |
| AC-M0-12 | B | 仅 status=2 索引；需实现解析失败分支 |
| AC-M0-13 | B | point id=`knowledge_chunk.id`、回填 vector_id；当前实现需补齐 |
| AC-M0-14 | B | resume 不重复 embed；当前 upsert 全量 embed，需实现跳过 |
| AC-M0-15 | B | 同 id 覆盖、hash 变化；当前需补 hash 比较 |
| AC-M0-16 | B | 批内失败无半批；当前单次 upsert 需改批事务 |
| AC-M0-17 | B | job failed/attempts>=3/上传 200；当前 attempts 未累加 |
| AC-M0-18 | A | 删除/0 点/失败重试可测；`[审计]` 标签对象不清，见 P2-6 |
| AC-M0-19 | B | 重建先删后写、点数=chunk_count；当前需补齐 |
| AC-M0-20 | A | `retrieve` 签名精确、单班不变量可反射/单测 |
| AC-M0-21 | B | filter 必含 class_id/source_type；当前 search 只传 class_id |
| AC-M0-22 | B | embedding 失败回关键词、只查本班；当前 degraded 语义需对齐 |
| AC-M0-23 | B | Qdrant 失败回关键词；当前需补 degraded/mode |
| AC-M0-24 | C | breaker open/60s 探针可测，但 write/query purpose 未定义 |
| AC-M0-25 | B | 回表二次校验跨班/已删/status/chunk；当前需实现 |
| AC-M0-26 | B | 空命中不默认回退；当前需区分“空”与“失败” |
| AC-M0-27 | B | 开关关闭不连 Qdrant/不写 job；当前需实现 |
| AC-M0-28 | B | QQ 原行为不变、shadow 只记日志；当前无 shadow |
| AC-M0-29 | C | MCP 43006 与 REST 40301 双口径；REST 分支 M1，见 P1-1 |
| AC-M0-30 | A | 教师 subject 来自鉴权、class 交集可测；需补多班缺省（P1-3） |
| AC-M0-31 | A | 任意深度禁止键 → 43006、handler 0 调用可测 |
| AC-M0-32 | E | “学生调教师工具”在 M0 被 43003 截断，且与 AC-34 冲突；M1 再做 |
| AC-M0-33 | A | 停用/吊销/过期/移出班可测 |
| AC-M0-34 | A | 不签发学生 Key、手工插入也 43003可测 |
| AC-M0-35 | B | 5 工具 schema/无 handler 泄漏；`app/mcp_gateway` 未实现 |
| AC-M0-36 | C | initialize 是否带 Key 未定义，见 P1-10 |
| AC-M0-37 | C | tools/list 鉴权清楚，但 ping/notifications/initialize 矩阵未定义 |
| AC-M0-38 | C | 5 工具中仅 knowledge_search 有 required；多班 class_id 缺省未定义 |
| AC-M0-39 | B | 未知工具/异常/超时 envelope 可测；网关未实现 |
| AC-M0-40 | B | 静态扫描只读 handler；网关未实现 |
| AC-M0-41 | B | 返回无 PII/正文、excerpt 上限；网关未实现 |
| AC-M0-42 | C | 60/2000 限流可测，但 Redis 故障日配额 fail-open 的审计/health 未定义 |
| AC-M0-43 | B | 64KiB/415/batch/Request-Id 可测；网关未实现 |
| AC-M0-44 | B | 每次 tools/call 恰 1 行审计；网关未实现，且时间口径见 P1-9 |
| AC-M0-45 | B | 不存 args/result 原文；网关未实现 |
| AC-M0-46 | C | 审计写失败 fail-closed 可测，但注入方式未定义；见 P1-7 |
| AC-M0-47 | B | 180 天清理/批量 5000 可测；CLI 未实现 |
| AC-M0-48 | D | 双 head/0015 未修改与现状单链冲突，见 P0-1 |
| AC-M0-49 | D | “upgrade head 在多 head 下失败”不成立，见 P0-1 |
| AC-M0-50 | C | `docker compose config` 不能证明 pepper 不泄漏；mcp-gateway 未加入 compose |

**逐条统计：A 13 条、B 24 条、C 10 条、D 2 条、E 1 条，合计 50 条。**

---

## 6. 建议修复顺序

1. **P0-1 迁移**：先按 DQ-02=C 改 M0 §0.1/§7.5/AC-48/49/CI/附录 E/DQ-02；这是唯一会让当前验收必然失败的阻断项。
2. **P1-1/P1-2/P1-3**：先冻结错误码入口、学生 Key 鉴权顺序、多班 Key `class_id` 条件；这三项直接决定越权测试是否可判定。
3. **P1-4/P1-6/P1-9/P1-10**：重写 AC 统计、拆三层文本边界、统一审计时间/M0 写入时点、冻结方法鉴权矩阵。
4. **P1-5/P1-7/P1-8/P1-11**：对齐 0016 类型、固定审计注入与密钥证据、收口学生只读文本、补 paper_id 跨班 AC。
5. **P2**：在冻结登记或 D 段一并修订；不阻断 M0 代码开工，但应在下一次分册版本中关闭。

---

## 7. 附录：核验证据与命令

### 7.1 迁移链

```text
任务包-20:13                         DQ-02 = C（重排，0014 → 0016 → 0015）
0015_drop_legacy_class_columns.py:18-19  revision=0015, down=0016
0016_m0_mcp_foundation.py:3,12-13       0014 → 0016 → 0015；revision=0016, down=0014
git diff -- 0015                        仅 down_revision 一行变化
git status                              0016_ai_tool_call_log.py = D；0016_m0_mcp_foundation.py = ??
```

### 7.2 AC 统计

```text
Select-String -Path PRD-M0-向量与MCP地基.md -Pattern '^\\| AC-M0-\\d+'
结果：50 行
越权 16；降级 13；幂等 13；审计 7；无标签 6
多标签：AC-18、AC-22、AC-27、AC-45、AC-46（5 条）
```

### 7.3 错误码与模型

```text
backend/app/exceptions.py:42-51     43001–43010 已存在
backend/app/exceptions.py:100-109   HTTP 映射已存在
总册:209-221                        分区表无 43xxx
backend/app/models/*.py              __tablename__ 计数 32
```

### 7.4 未实现模块（本报告未据此否定契约，仅说明 AC 当前不可执行）

```text
Test-Path backend/app/mcp_gateway                         -> False
Test-Path backend/app/services/retrieval/service.py      -> False
Test-Path backend/app/tools/mcp_key.py                   -> False
```

### 7.5 证据边界

- 本报告没有执行 `alembic upgrade/downgrade`，没有启动 MySQL/Qdrant/MCP 容器，没有联网，没有修改任何源文件。
- AC-35～AC-47 的“当前不可执行”是**实现未交付**，不是契约被判定为错误；其中 B 类 AC 在 M0 实现后可按契约写测试。
- `docker compose config` 的泄漏风险属于 Compose 配置展开机制的风险提示；建议在隔离环境用占位 `.env` 人工验证，禁止在 CI 直接输出 resolved config。
- 本报告只新增 `docs\\双审报告-02-M0分册-codex.md`，未覆盖 opencode 的 `docs\\双审报告-02-M0分册.md`。