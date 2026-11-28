# P13 交付报告（QQ 状态显示修复）

## 一、结论

A/B/C 后端与前端状态分离完成；真实网关状态源已建立。

- `qq:gateway:status` 真实键：ready → 停 worker → disconnected(worker_stopped) → 恢复 ready。
- `bot-config/test`：无配置 HTTP 400/40001；有配置返回 `gateway_status=ready` + token 成功 + `reason=qq_permission_denied`。
- 前端 chip 拆为“机器人进程 / 本班机器人 / 上次检测”；测试 catch 按业务码分支，不再无条件写 failed。
- 全量 pytest **213 passed**；ruff 全绿；0015 未执行。
- 四组 UI 截图未在本执行体生成（无浏览器自动化），以接口/键值证据替代；需前端窗口补截图。

## 二、A 段：真实状态源

### 状态键

```text
qq:gateway:status
{"status":"ready","since":1795875370,"close_code":null}
TTL=30s；worker 每 15s 续期；断开写 disconnected 保留 30s
```

### 停 worker → 离线 → 恢复

```text
ready_before:
{"status": "ready", "since": 1795875210, "close_code": null}

after_stop:
{"status": "disconnected", "since": 1795875364, "close_code": "worker_stopped"}

after_start:
{"status": "ready", "since": 1795875370, "close_code": null}
```

证据：`qq_gateway_status_sequence.log`

### test_config before/after

| 场景 | before | after |
|---|---|---|
| 班级 95 无配置 | 422/40001 | **400/40001 请先保存机器人配置** |
| 班级 2 有配置 | 无 gateway_status | `ok=true`、`gateway_status.status=ready`、`last_check_status=ok` |
| 群权限失败 | 仅 last_notice.reason | 顶层 `reason=qq_permission_denied` + 提示 |

班级 2 实际响应（截断）：

```json
{"ok":true,"message":"连接成功",
 "gateway_status":{"status":"ready","since":1795875096,"close_code":null},
 "last_check_status":"ok",
 "active_message_status":"qq_permission_denied",
 "reason":"qq_permission_denied",
 "active_message_hint":"...请群主在手机 QQ 群设置中开启机器人主动发言权限..."}
```

## 三、B 段：可观测性

- `gateway.py` 捕获 `ConnectionClosedError`，记录 `code/reason`，写 disconnected；其他异常写类型。
- worker 捕获 SIGTERM/SIGINT，退出前写 `disconnected/worker_stopped`。
- `handler.handle_event` 包装 INFO：
  - `message_type`、`intent`（命令）、`ok`、`elapsed_ms`、`openid_tail`；
  - 不含正文、不含完整 openid。
- 4914/4915 可直接在 `qq gateway closed code=...` 日志识别。

## 四、C 段：前端三层状态

`BotConfigForm.vue`：

- 三 chip：
  - 机器人进程：在线/离线/连接中/未知（`gateway_status`）；
  - 本班机器人：已启用/未启用（`config.enabled`）；
  - 上次检测：成功/失败/未检测；
  - `reason=qq_permission_denied` 显示黄色「主动发言权限未开通（不影响 @ 回复）」。
- 测试按钮：
  - 无配置禁用；
  - dirty 时提示先保存；
  - catch：40001「请先保存机器人配置」；40305「班级已归档」；网络错误「请求失败，请检查网络」；
  - 不再无条件写 `last_check_status='failed'`。
- 成功仅在服务端返回 ok 时同步 last_check；gateway 状态来自测试响应。

前端 `npm run build` 成功；preview 200。

## 五、截图

本执行体无浏览器自动化，未生成四组截图。建议前端窗口补：
1. 在线 + 已启用 + 上次成功；
2. 进程离线；
3. 无配置（测试禁用）；
4. `qq_permission_denied` 黄色提示。

接口/键值证据已覆盖对应状态；不伪造截图。

## 六、测试与迁移

| 项 | 结果 |
|---|---|
| 全量 pytest | **213 passed** |
| ruff | All checks passed |
| 前端 build | 成功 |
| alembic heads | 0015（唯一） |
| current | 0016_m0_mcp_foundation |
| 0015 | 未执行 |

## 七、改动文件

- `backend/app/services/qq_bot/gateway.py`：状态键、15s 续期、close code、断开状态。
- `backend/app/services/qq_bot/worker.py`：SIGTERM/SIGINT 写 disconnected。
- `backend/app/services/qq_bot/handler.py`：INFO 收发日志。
- `backend/app/services/bot_service.py`：400、gateway_status、reason。
- `backend/app/utils/cache_keys.py`：`qq:gateway:status`。
- `frontend-v3/src/api/contract.ts`、`docs/frontend-v3-contract/contract-types.ts`：BotTestResult 新字段。
- `frontend-v3/src/components/business/BotConfigForm.vue`：三层 chips、catch 分支。
- `backend/tests/test_m33.py`：无配置期望 400。

## 八、风险

- 四组截图未生成；需前端补。
- `gateway_status` 仅在测试响应/Redis 键中体现，前端未做轮询；要“实时”需后续加轮询或 SSE。
- 4914/4915 真实 close 未发生；仅代码路径，实际验证为 worker_stopped。
- 群主动发言权限仍由平台设置，代码不改。
- 0015 不动。

## 九、证据

- 状态时序：`E:\temporary-work\SproutLearn-backup\qq_gateway_status_sequence.log`
- 班级 2 测试：`bot_test_cases.log`
- 班级 95 无配置：`bot_test95.log`
- 全量：`E:\temporary-work\智能助学平台\logs\task36-full.log`
- P13：`E:\ai-dev-projects\SproutLearn\docs\派工-QQ状态修复-P13.md`
