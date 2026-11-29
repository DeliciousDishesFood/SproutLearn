# P13 交付报告（MCP 接入文档站后端）

## 一、结论

A 段三项完成。

- 公开工具清单 `GET /api/v1/mcp/public-tools`：8 个工具，无鉴权，仅名称/标题/只读/描述/参数名。
- Key 日志补 `elapsed_ms`、`scope_snapshot`。
- 草稿清理新增 stale `confirming`（>5min）→ failed。
- 全量 pytest **224 passed**；ruff 全绿；0015 未执行；无新迁移。

## 二、A1 公开工具清单

实际响应（截断）：

```json
{"server":"sproutlearn-mcp","version":"1.0","transport":"http-json-rpc",
 "tools":[
  {"name":"papers","title":"作业列表","read_only":true,"params":["class_id"]},
  {"name":"draft_import_questions","title":"导入题目（草稿）","read_only":false,
   "params":["class_id","questions"]}
 ]}
```

- 动态读取 `app.mcp.registry.TOOLS`，当前 8 个。
- 不含 `inputSchema`、Key、内部地址。
- IP 限流 60/分钟（`rate:mcp:public:{ip}`）。
- 实际 curl 200；测试断言不含 `inputSchema`/`sk_sl_`/`http://`。

## 三、A2 Key 日志字段

实际：

```json
{"tool_name":"draft_import_questions","elapsed_ms":21,
 "scope_snapshot":"{\"layer\":\"management\",\"class_ids\":[95],\"requested_class_id\":95}"}
```

`GET /teacher/ai-keys/{id}/logs` 已补 `elapsed_ms`、`scope_snapshot`。

## 四、A3 草稿清理

新增：

```text
status='confirming' AND decided_at < now - 5min
→ status=failed, error_message='确认超时（进程中断）'
```

实际：

```text
dry_run=1 would_expire=0 would_fail_stale=1
expired=0 failed_stale=1
draft 9 failed 确认超时（进程中断）
```

## 五、测试与迁移

| 项 | 结果 |
|---|---|
| 全量 pytest | **224 passed** |
| ruff | All checks passed |
| alembic heads | 0015（唯一） |
| current | 0017_m2_action_draft |
| 0015 | 未执行 |
| 新迁移 | 无 |

## 六、改动文件

- `backend/app/mcp/registry.py`：TOOL_TITLES/read_only
- `backend/app/routers/public_mcp.py`（新增）
- `backend/app/main.py`：挂载
- `backend/app/routers/ai_keys.py`：日志字段
- `backend/scripts/ai_draft_cleanup.py`：stale confirming
- `backend/tests/test_public_mcp.py`（新增）

## 七、风险

- 公开清单限流依赖 Redis；Redis 故障时 rate_limit 有本地兜底。
- 工具标题由 `TOOL_TITLES` 映射；新增工具未配标题会回退 name。
- 前端文档站/复制提示词为 B/C 段，不在本执行体。

## 八、证据

- 公开清单：`public_tools.json`
- 日志字段：`logs_field.log`
- 清理：stale confirming 实际输出
- 全量：`E:\temporary-work\智能助学平台\logs\task40-full.log`
- P13：`E:\ai-dev-projects\SproutLearn\docs\派工-MCP文档站后端-P13.md`
