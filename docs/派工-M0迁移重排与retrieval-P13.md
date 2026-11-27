# P13 交付报告（迁移链 + retrieval service）

## 一、结论

A 段迁移链已成立；C 段 retrieval service 已落地并补三类越权测试；0015 仍锁定。

- 单链：`0014 → 0016_m0_mcp_foundation → 0015_drop_legacy_class_columns`。
- `alembic heads` 只有 **0015**；`current` = **0016_m0_mcp_foundation**。
- 三张 M0 表存在；`student_no` 保留，`student.class_id` 保留。
- C：`visible_scope` 唯一入口 + `retrieve` 实现；跨班/跨主体/scope 缺失测试通过。
- 全量 pytest **179 passed**；ruff 全绿。

## 二、A 段：迁移链重排

| 项 | 结果 |
|---|---|
| 备份 | `E:\temporary-work\SproutLearn-backup\pre_m0_migrate.sql`，1,075,765 bytes |
| 迁移前 audit 行数 | **0** |
| 旧脚手架 | downgrade 到 0014 后删除 |
| 新 0016 | `0016_m0_mcp_foundation`，3 表 |
| 0015 | 仅 `down_revision` 改为 0016；DDL 未改；**未执行** |
| upgrade | 显式 `upgrade 0016_m0_mcp_foundation`，未 upgrade head |
| heads | 唯一 **0015** |
| current | **0016_m0_mcp_foundation** |
| student_no / class_id | 均保留 |

线性链（`alembic history`）：

```text
0016_m0_mcp_foundation -> 0015_drop_legacy_class_columns (head)
0014_account_email_enrollment -> 0016_m0_mcp_foundation
0013_announcement_notice -> 0014_account_email_enrollment
...
```

三表字段：

- `ai_api_key`：id,key_prefix,key_hash,name,owner_role,owner_id,scopes,status,expires_at,revoked_at,last_used_at,rotated_from_id,created_at,updated_at
- `ai_tool_call_log`：id,subject_role,subject_id,entry,tool_name,args_digest,result_digest,scope_snapshot,confirm_result,status,error_code,elapsed_ms,api_key_id,request_id,degraded,created_at
- `ai_vector_sync_job`：id,doc_id,class_id,operation,collection,status,attempts,chunk_total,chunk_done,cursor_index,last_error,started_at,finished_at,created_at,updated_at

## 三、C 段：retrieval service

新增：

- `backend/app/services/retrieval/service.py`
  - `SubjectScope`、`RetrievalResult`、`ScopeError(43006)`
  - `visible_scope(db, current, requested_class_id, allowed_class_ids)`：唯一 scope 计算入口；学生从 active enrollment，教师从自有班/Key 允许班。
  - `retrieve(query, subject_scope, top_k, score_threshold)`：
    - 恰好一个 class_id，否则 `ScopeError`（43006）；
    - 管理域 filter class_id；个人域额外强制 subject_id；
    - 分数阈值过滤；
    - 空向量默认不回关键词；`RETRIEVAL_EMPTY_FALLBACK=true` 才回 MySQL 并标 `degraded`；
    - 超长 query 截断到 500，返回 `original_len`（R-10）；
    - 仍为旁路，不接用户路由。

### 三类越权用例

| 用例 | 输出 |
|---|---|
| 跨班 | class 95/96 同文；管理 scope class_ids=(95) 检索仅返回 `class_id=95`，96 不串 |
| 跨主体 | 个人 scope subject_id=1、class 95；class95 点是 subject_id=2，结果 `items=[]` |
| scope 缺失 | `class_ids=()` → 抛 `ScopeError`（43006） |
| 多班缺省 | class_ids 长度 ≠1 → `ScopeError`，禁止聚合缺省（R-4） |

## 四、B 段脚手架状态

| # | 状态 |
|---|---|
| B-01 3 表 | PASS |
| B-02 去 raw 列 | PASS |
| B-03 冻结字段 | PASS |
| B-04 entry/confirm/CHECK | PASS |
| B-05 payload 8 字段 | PASS |
| B-06 去 content | PASS |
| B-07 knowledge_id=chunk.id + doc_id | PASS |
| B-08 去 chunk_id | PASS |
| B-09 vector_id 回填 | PASS（代码） |
| B-10 ai_api_key | PARTIAL：仅表；HMAC/CLI 待双审后 B10 |
| B-11 ai_vector_sync_job | PASS（表+job） |
| B-12 retrieval service | **PASS（本单 C）** |
| B-13 MCP gateway | 未做（后续 B13） |
| B-14 embedding 重试/熔断 | PASS（代码） |
| B-15 43001–43010 | PASS |
| B-16 AC/双审 | PARTIAL；50 AC 双审由 codex/opencode |

B5 真实检索：

- 1024 维、单条 544.5ms。
- upsert 2 条（95/96 同文），query `什么是光合作用`，top1 score **0.797228**，仅 class 95。
- payload：`subject_id/class_id/knowledge_id/doc_id/chunk_index/source_type/chunk_hash/indexed_at`；无 content。

## 五、测试与迁移

| 项 | 结果 |
|---|---|
| 全量 pytest | **179 passed** |
| 新增 | retrieval 三类越权用例 |
| ruff | All checks passed |
| alembic heads | 1 个（0015） |
| alembic current | 0016_m0_mcp_foundation |
| 0015 | 未执行 |
| student_no | 未删除 |

## 六、风险/遗留

- B10 HMAC/CLI、B13 gateway 待分册双审冻结后执行。
- 0015 在链尾未执行；`upgrade head` 会执行 0015，禁止。
- `ai_api_key` 暂无写入 API/CLI。
- audit 写入/UTC 保留期待 B10/MCP 网关落地；当前仅表。
- 向量检索仍是旁路，不接用户路由。

## 七、证据

- 备份：`E:\temporary-work\SproutLearn-backup\pre_m0_migrate.sql`
- audit 行数：`pre_m0_audit_count.log`
- downgrade：`pre_m0_downgrade.log`
- 0016 执行：`0016_m0_upgrade.log`
- heads/current/history：`m0_alembic_heads.log`、`m0_alembic_current2.log`、`m0_alembic_history_head.log`
- 三表字段：`m0_schema_verify.log`
- B5：`B5-vector-probe2.json`
- 全量：`E:\temporary-work\智能助学平台\logs\task21-full.log`
- P13：`E:\ai-dev-projects\SproutLearn\docs\派工-M0迁移重排与retrieval-P13.md`
