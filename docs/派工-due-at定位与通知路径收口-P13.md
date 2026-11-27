# P13 交付报告（due_at 定位 + 通知路径收口）

## 一、结论

**due_at 500 未能复现。** 真实 HTTP 5 种输入全部 200，DB 落库全部为 `2026-11-28 18:00:00`，误差 0s；未改业务代码，补参数化测试与契约说明。

- 判定：前端所见为**旧进程/旧镜像或旧页面请求**；当前唯一 API 已加载 `_normalize_due_at`。
- 限制：前端未提供失败请求原文/发生时间，无法精确归因到具体旧实例。
- C 段历史通知：旧 `/student/papers/%` 共 **98** 条，已备份并更新，剩余 **0**。
- 全量 pytest **173 passed**；B4 **10 passed**；ruff 全绿；0015 仍 0014。

## 二、A1 真实 HTTP 证据

执行方式：api 容器内用 `issue_token` 取教师会话后，以 `httpx` 请求真实 `http://127.0.0.1:8000`（非 TestClient）。

| 输入 | HTTP | code | 响应 due_at | due_at_utc | DB due_at | 误差 |
|---|---|---|---|---|---|---|
| `2026-11-28T10:00:00Z` | 200 | 0 | 2026-11-28 18:00:00 | 2026-11-28T10:00:00Z | 2026-11-28 18:00:00 | 0s |
| `2026-11-28T10:00:00.000Z` | 200 | 0 | 2026-11-28 18:00:00 | 2026-11-28T10:00:00Z | 2026-11-28 18:00:00 | 0s |
| `2026-11-28T18:00:00+08:00` | 200 | 0 | 2026-11-28 18:00:00 | 2026-11-28T10:00:00Z | 2026-11-28 18:00:00 | 0s |
| `2026-11-28T18:00:00` | 200 | 0 | 2026-11-28 18:00:00 | 2026-11-28T10:00:00Z | 2026-11-28 18:00:00 | 0s |
| `2026-11-28 18:00:00` | 200 | 0 | 2026-11-28 18:00:00 | 2026-11-28T10:00:00Z | 2026-11-28 18:00:00 | 0s |

原始响应体已保存（含完整 paper data，无 token）；5 张探针草稿已清理。

### 环境排查

| 项 | 结果 |
|---|---|
| `docker ps` | 只有 `sproutlearn-dev-api-1` 一个 api；8000 仅一个监听 |
| API 容器启动 | `2026-11-27T03:37:47Z`（本地 **11:37:47**） |
| 真实探针 | 本地 **11:57:44**；API 日志 5 次 `POST /classes/95/papers 200` |
| schema 加载 | `/app/app/schemas/paper.py` |
| Vite proxy | `http://127.0.0.1:8000` |
| Vite 进程 | 11:44:27 启动；8000 无第二实例/8010 无监听 |
| 24h 日志 | 无 due_at TypeError、无 500；仅启动/重载 traceback |

### 时间线判断

- 若前端 500 发生在 **11:37 API 重启前**，属于旧进程；若发生在 **11:44 Vite 重启前**，属于旧页面。
- 当前容器已加载归一化代码，真实 HTTP 5/5 200；因缺少前端失败时间/请求体，无法更精确证明。
- **未改 due_at 业务代码**；新增 5 格式参数化测试 + 契约说明。

## 三、A2 处置

- 5 种输入全部 200，无 500，无需 traceback 修复。
- `tests/test_ma_b4_qq_due.py::test_due_at_accepts_z_offset_and_naive` 已扩展为 5 种输入。
- 契约 §17 已写明：`due_at` 接受带时区（Z/+08:00/毫秒）或无时区本地时间，后端统一按 Asia/Shanghai 归一化；前端无需绕开时区。

## 四、C 段历史通知

| 项 | 结果 |
|---|---|
| 旧 `target_path LIKE '/student/papers/%'` | **98** |
| 备份表 | `notification_target_backup`，98 行 |
| 更新 | 98 行改为 `/student/courses/{class_id}/homework?paper={paper_id}` |
| 剩余旧路径 | **0** |
| 可回滚 SQL | `E:\temporary-work\SproutLearn-backup\rehearsal\C-notification-rollback.sql` |

回滚：

```sql
UPDATE notification n
JOIN notification_target_backup b ON b.id = n.id
SET n.target_path = b.target_path;
```

## 五、改动文件

- `backend/tests/test_ma_b4_qq_due.py`：5 种 due_at 输入参数化。
- `docs/frontend-v3-contract/00-接口契约-v1.md`：due_at 时区口径。
- 数据库：`notification_target_backup` + 98 行 target_path 修正（无业务代码）。
- 无 due_at 代码改动。

## 六、验收与测试

| 项 | 结果 |
|---|---|
| 5 种输入真实 HTTP | 5/5 200 |
| DB 误差 | 0s（容差 1s） |
| 全量 pytest | **173 passed** |
| B4 目标 | **10 passed** |
| ruff | All checks passed |
| 历史通知旧路径 | 0 |
| 0015 | 仍 0014 |

## 七、风险与说明

1. 前端失败请求原文/时间未提供，无法把 500 精确归到某个旧实例；当前证据只能判定“未复现 + 旧进程/旧页面”。
2. 若前端仍 500，请提供：完整 URL、请求体（due_at 原串）、响应体、时间、浏览器 Network HAR；以便按相同实例复核。
3. 历史通知已改新路径；成绩复核/公告等非作业通知保留各自业务路径。
4. 前端登录已切后端新契约后仍需同步无 role 的登录页（上一任务遗留，不属本单）。

## 八、证据

- 真实响应：`E:\temporary-work\SproutLearn-backup\rehearsal\due-probe-responses.json`
- DB 校验：`E:\temporary-work\SproutLearn-backup\rehearsal\A3-due-db-verify.json`
- 环境日志：`E:\temporary-work\SproutLearn-backup\api-24h.log`
- 历史通知影响面：`E:\temporary-work\SproutLearn-backup\rehearsal\C-old-notifications.txt`
- 通知修正：`C-notification-fix.log`、`C-notification-verify.log`
- 全量：`E:\temporary-work\智能助学平台\logs\task17-full.log`
- B4：`E:\temporary-work\智能助学平台\logs\ma-b4-pytest.log`
- 契约：`docs/frontend-v3-contract/00-接口契约-v1.md` §17

## 九、遗留

- 1.5 前端登录页尚未同步统一登录（上一任务）。
- 前端若再报 500，需按第七节补齐失败请求原文。
- 0015 赛后执行。
