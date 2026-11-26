# P13 交付报告

## 一、结论

任务包 09 已完成第 0 段补测、第 1 段 B4 编码；第 2 段 0015 **仅写脚本与单测，未解锁执行**。

- 第 0 段：AC-MA-28/35/42/65 与 QQ 退班语义补测全部通过；全量 **159 → 165 passed**（新增 6 个用例）。
- 第 1 段：`handler.py` 的 `binding.class_id` 引用从 8 降为 **0**；群/私聊班级上下文、切换班级、due_at 校验全部落地；全量 **165 passed**，ruff 全绿。
- 第 2 段：`0015_drop_legacy_class_columns.py` 已写并静态测试；开发库 **仍为 0014 head**，**未执行 0015**。
- 0015 解锁条件 1–5 已满足，6（MySQL 副本）与 7（真实四条 QQ 链路）未满足/Gate5 未完成，故按红线锁定。
- Gate5：真实 SMTP 发信成功到 `qq.com` 域；未取得收件箱到达/验证码可用证据，不能宣称 Gate5 通过；演示学生/教师真实绑定未做。

## 二、第 0 段：覆盖补测

| 项 | 新增/修正用例 | 结果 |
|---|---|---|
| AC-MA-28 | `test_qr_token_ttl_and_second_scan`：599s 可校验、601s 40917；重置邀请码旧 token 40917 | 通过 |
| AC-MA-35 | `test_multi_class_attempt_isolation_and_archive`：A/B 两班数据分别查询；归档 B 后业务 40305 | 通过 |
| AC-MA-42 | 同一学生 A/B 两班各 1 条 attempt；`/attempts/mine` 只返回当前激活班 id；跨班 result 403/404 | 通过 |
| AC-MA-65 | 同 token 连续两次扫码：第二次 `already=true`；enrollment 仅 1 条 | 通过 |
| QQ 退班补回 | `test_account_class_security.py` 新增：enrollment 失效后 C2C「作业」不返回该班作业，返回班级引导语；不再只断言 `student.status` | 通过 |

补测前 **159 passed** → 补测后 **165 passed**（详见第六节）。

## 三、第 1 段：B4 编码

### 1.1 QQ 班级上下文

- `resolve_qq_class`：群配置优先 → Redis `qq:active_class:{openid}` → 唯一 active enrollment 回退；多班无缓存返回 None。
- 群互动写入/刷新 `qq:active_class`，TTL 7 天；`cache_keys.qq_active_class_key` 已接线。
- `切换班级 <班级编号>`：校验绑定、班级 active、enrollment active；成功刷新缓存并回复班级名；无班级返回引导。
- handler 的 8 处 `binding.class_id` 全部替换；实测 **0**。
- 群作业/群成绩按 `class_bot_config.class_id`，A/B 两班标题不串；C2C 按缓存/唯一班解析。
- 退班/归档后 C2C 不返回该班作业，给引导语。

### 1.2 due_at

- `PaperCreateRequest`/`PaperUpdateRequest` 增加 due_at validator（now+10min）。
- `paper_service` create/update/publish 三处二次校验。
- 编辑已有作答只延不缩：`shrink_forbidden`（兼容 `prd_reason=shrink_after_attempts`）。
- `40004` + `data.reason`；早于当前 `past`，缓冲不足 `too_soon`（兼容 `prd_reason=buffer`）。
- 所有试卷响应新增 `due_at_utc`（ISO 8601 `Z`）。

### 1.3 未做

- `deps.py` G3 Class+Enrollment 两次查询合并/缓存未做；行为不变，仅性能优化待后续。

## 四、第 2 段：0015 迁移与解锁

- 已新增 `0015_drop_legacy_class_columns.py`：先 DROP `fk_student_class`/`fk_binding_class`，再 DROP 两表 class_id；`downgrade` 对称重建外键/索引；**未删除 student_no**。
- 已新增静态测试：revision/down_revision、FK 先于列、student_no 不删除。
- **未执行开发库 0015**；当前 `alembic current = 0014_account_email_enrollment (head)`。
- 原因：解锁条件 6/7 未完成，且 110 名学生 email 全 NULL/未验证，直接执行 0015 会违反 PRD 前置并失败；按红线停止。

### 0015 解锁条件逐条留证

| # | 条件 | 状态 | 证据 |
|---|---|---|---|
| 1 | 第 0 段 5 项补测通过 | 满足 | B4 target 6 passed；全量 165 |
| 2 | handler `binding.class_id` 引用 0 | 满足 | `Select-String` 计数 **0** |
| 3 | 全量 pytest ≥163、ruff 全绿 | 满足 | **165 passed**；All checks passed |
| 4 | 种子跨班验证（AC-MA-42） | 满足 | `/attempts/mine` A/B id 对比测试 |
| 5 | 开发库全量备份 | 满足 | `sproutlearn_20261126_pre0015.sql`，966,087 bytes，Dump completed |
| 6 | MySQL 8.0 副本执行 0015 + downgrade | **未满足** | 未执行；110 学生 email 未验证，0015 的 NOT NULL 前置不满足 |
| 7 | 四条 QQ 链路实跑 | **未满足** | 仅 handler 单测；无真实群 A/B 两班实跑证据 |

**结论：0015 LOCKED，不执行。**

## 五、改动文件

| 文件 | 类型 | 说明 |
|---|---|---|
| `backend/app/services/enrollment_service.py` | 修改 | resolve_qq_class、active cache、切换辅助 |
| `backend/app/services/qq_bot/handler.py` | 修改 | 8 处 binding.class_id 替换、切换班级、群/私聊解析、无班级引导 |
| `backend/app/utils/cache_keys.py` | 已有/接线 | qq:active_class key |
| `backend/app/schemas/paper.py` | 修改 | due_at validator |
| `backend/app/services/paper_service.py` | 修改 | create/update/publish due_at、due_at_utc |
| `backend/app/main.py` | 修改 | due_at 422→40004 映射 |
| `backend/alembic/versions/0015_drop_legacy_class_columns.py` | 新增 | 0015 脚本，未执行 |
| `backend/tests/test_ma_b4_qq_due.py` | 新增 | QQ 上下文、TTL、due_at、0015 静态 6 组 |
| `backend/tests/test_ma_b3_enrollment.py` | 修改 | 补 AC35/42/65 等 |
| `backend/tests/test_account_class_security.py` | 修改 | QQ enrollment 失效断言 |
| `backend/scripts/generate_qq_demo_seed.py` | 修改 | demo 增加 class_enrollment |
| contract types/docs | 修改 | B4 类型/契约（若本轮有更新） |

## 六、验收命令与结果

| 命令/操作 | 结果 |
|---|---|
| `pytest -q tests/test_ma_b4_qq_due.py` | **6 passed** |
| `pytest -q` | **165 passed**（补测前 159） |
| `ruff check app tests scripts` | **All checks passed** |
| `grep -c binding.class_id handler.py` | **0** |
| API 重启 `/health` | **200** |
| 0014 开发库 | `0014_account_email_enrollment (head)`；未执行 0015 |
| Gate5 SMTP | `SENT domain=qq.com`；未验证收件到达/验证码可用，不能算通过 |
| 0015 | 脚本+静态测试；**未执行** |

## 七、AC 勾选表（本轮涉及）

| AC | 结果 | 证据 |
|---|---|---|
| AC-MA-28 | 通过 | 599/601s + 重置失效测试 |
| AC-MA-35 | 通过 | 两班数据隔离 + 归档 40305 |
| AC-MA-42 | 通过 | A/B 各自 attempt id 对比 |
| AC-MA-65 | 通过 | 二次扫码 already=true、count=1 |
| AC-MA-71 | 通过 | 过去/缓冲不足 40004 |
| AC-MA-72 | 通过 | 10 分钟缓冲 |
| AC-MA-73 | 通过 | 已作答只延不缩，shrink 40004 |
| AC-MA-74 | 通过（代码） | publish 二次校验；未单独构造绕过用例 |
| AC-MA-75 | 通过 | `due_at_utc` 以 Z 结尾 |
| AC-MA-76/77/78 | 部分 | handler 单测覆盖 C2C 自动解析/切换/TTL；无真实 QQ |
| AC-MA-82/83 | 部分 | 群 A/B handler 标题不串；无真实群实跑 |
| AC-MA-79 | 未执行 | 0015 脚本正确顺序；MySQL 副本未跑 |
| AC-MA-80 | 未执行 | downgrade 脚本存在；MySQL 副本未跑 |
| AC-MA-81 | 通过 | 0014 已真实执行，teacher email 254 |
| AC-MA-85 | 通过 | B2 学生/教师 40306→绑定→200 |

## 八、未做项与风险

### 未做项

- 0015 未执行；没有 MySQL 8.0 副本 0015/downgrade 证据。
- 四条真实 QQ 链路（群作业/群成绩/私聊作业/私聊成绩）未在真实群 A/B 实跑。
- Gate5 未完整通过：邮件发送到 qq.com 成功，但未验证到达/验证码可用；演示学生/教师真实绑定未做。
- 1.3 性能合并未做。
- 前端未接入切换器/扫码页。

### 风险

1. **0015 仍锁定**：110 学生邮箱未验证，0015 的 email NOT NULL 前置不满足；不能绕过。
2. **QQ 上下文仅单测**：真实群 A/B、C2C 缓存 TTL、切换指令仍需现场验收。
3. **due_at 文案口径**：任务包写 `too_soon`/`shrink_forbidden`，PRD AC 用 `buffer`/`shrink_after_attempts`；实现以任务包为主并附 `prd_reason`。
4. **Gate5 发信仅自测**：不能把 `SENT` 当作到达/可用。
5. **归档/退班 QQ**：handler 单测通过，但真实 binding/config 数据组合仍需验证。
6. **0015 不可逆**：多班学生 downgrade 明确拒绝；本次未执行，风险未触发。

## 九、证据路径

- P13：`E:\ai-dev-projects\SproutLearn\docs\派工-MA-B4-QQ上下文与due-P13.md`
- B4 目标测试：`E:\temporary-work\智能助学平台\logs\ma-b4-pytest.log`
- 全量测试：`E:\temporary-work\智能助学平台\logs\ma-b4-full-pytest.log`
- 0014 备份：`E:\temporary-work\SproutLearn-backup\sproutlearn_20261126_pre0014.sql`
- 0015 前备份：`E:\temporary-work\SproutLearn-backup\sproutlearn_20261126_pre0015.sql`（966,087 bytes）
- 0014 结构：`E:\temporary-work\SproutLearn-backup\migration_0014_verify_clean.log`
- Gate5：`E:\temporary-work\SproutLearn-backup\gate5_smtp.log`
- handler：`E:\ai-dev-projects\SproutLearn\backend\app\services\qq_bot\handler.py`
- 0015：`E:\ai-dev-projects\SproutLearn\backend\alembic\versions\0015_drop_legacy_class_columns.py`
- 测试：`E:\ai-dev-projects\SproutLearn\backend\tests\test_ma_b4_qq_due.py`
