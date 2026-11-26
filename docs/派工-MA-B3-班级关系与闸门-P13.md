# P13 交付报告

## 一、结论

B3 班级关系域与请求级闸门已完成，并按任务包 08 在开发库真实执行 0014。

- 0014 已执行到 `0014_account_email_enrollment (head)`；结构、回填、qq_binding 可空、teacher 唯一邮箱均通过；110 名学生回填 110 条 migration enrollment；学生邮箱仍全为 NULL（110，符合“不回填”红线）。
- B3 接口：邀请码入班、扫码入班、我的班级、切换激活班级、退班、教师移出、入班二维码 token/`qr_svg` 全部落地。
- G1 40303 → G2 40306 → G3 40305/40916 顺序固定；G3 白名单 9 条精确路径/显式动态段，无通配/正则。
- 归档/退班/移出不再批量递增 auth_version，改为请求级检查；激活班级 NULL 统一 40916。
- 全量 pytest **159 passed**；B3 目标 **6 passed**；`ruff check app tests scripts` 全绿。
- API 已重启，`/api/v1/health` 200；演示学生 `C26A79/20260101` 登录 200，`/auth/me` 200，`must_bind_email=true`（学生邮箱未回填，符合预期）。

## 二、开工前置与迁移执行单

- 备份：`E:\temporary-work\SproutLearn-backup\sproutlearn_20261126_pre0014.sql`（949,573 bytes，尾部 `Dump completed`）。
- 执行：`docker exec sproutlearn-dev-api-1 alembic upgrade head`，输出 `Running upgrade 0013 -> 0014`，无错误。
- 结构校验：
  - student：`email varchar(254) / email_verified tinyint / email_verified_at datetime / login_alias varchar(64)`，`class_id`/`student_no` 均 YES nullable；
  - teacher：`email varchar(254)`，`uk_teacher_email` 唯一索引存在，原值保留；
  - `class_enrollment` 存在，110 行，`source=migration` 110；student class_id 非空 110；
  - qq_binding.class_id YES nullable。
- 数据：student 总数 110，email IS NULL 110（未回填）；teacher 67 / NULL 13 / 空串 0 / 重复 0。
- 时区：`@@global.time_zone=SYSTEM`、`@@session.time_zone=SYSTEM`，`NOW()` 与北京时间一致。
- 迁移执行单六项：见第六节。

## 三、改动文件

| 文件 | 类型 | 说明 |
|---|---|---|
| `backend/app/services/enrollment_service.py` | 新增 | 邀请码/扫码入班幂等、激活、退班、移出、我的班级、enroll-token |
| `backend/app/services/qr_token_service.py` | 新增 | HMAC 令牌签发/校验、10 分钟 TTL、邀请码 id 实时校验 |
| `backend/app/routers/enrollments.py` | 新增 | `/me/classes`、`/me/enrollments`、`/qr`、`/activate`、DELETE 退班 |
| `backend/app/routers/classes.py` | 修改 | `GET /classes/{id}/enroll-token`、`DELETE /classes/{id}/students/{sid}` |
| `backend/app/routers/classes.py` / `class_service.py` | 修改 | 学生列表 join enrollment、status 语义改 enrollment、归档不批量递增 auth_version |
| `backend/app/services/class_service.py` | 修改 | `join_class` 双写 enrollment；学生状态仅改班级关系；移出只置 inactive |
| `backend/app/deps.py` | 修改 | G3 40305/40916、9 条逃生路径、`require_student_class_context` |
| `backend/app/schemas/class_.py` | 修改 | EnrollmentCreateRequest、QrEnrollRequest |
| `backend/app/main.py` | 修改 | 挂载 enrollments router |
| `backend/app/utils/time.py` | 修改 | ISO UTC 序列化辅助 |
| `docs/frontend-v3-contract/00-接口契约-v1.md` | 修改 | B3 班级关系契约、G1/G2/G3 |
| `docs/frontend-v3-contract/contract-types.ts` + `frontend-v3/src/api/contract.ts` | 修改 | Enrollment/MyClass/EnrollToken 类型；SHA256 相同 |
| `backend/tests/test_ma_b3_enrollment.py` | 新增 | 邀请码/QR/切换/退班/G3/越权 6 组 |
| `backend/tests/test_ma_b2_auth.py` | 修改 | 新增未验证教师 AC-MA-85 |
| `backend/tests/test_account_class_security.py` | 修改 | 适配 enrollment 状态与归档请求级语义 |
| `backend/tests/conftest.py` | 修改 | 夹具模拟已完成邮箱升级；存量路径由 AC-MA-85 覆盖 |

## 四、验收命令与结果

| 命令/操作 | 结果 |
|---|---|
| `alembic upgrade head`（开发库） | 0013 → **0014 (head)**；成功 |
| `pytest -q tests/test_ma_b3_enrollment.py` | **6 passed** |
| `pytest -q` | **159 passed** |
| `ruff check app tests scripts` | **All checks passed** |
| API 重启后 `/api/v1/health` | **200** |
| 演示学生登录/`/auth/me` | 登录 200、me 200；`must_bind_email=true`、class C26A79 |
| 0014 回填 | class_enrollment 110；migration source 110；student class_id 非空 110 |
| 学生邮箱 null | 110（未回填，红线遵守） |
| teacher 唯一邮箱 | `uk_teacher_email` 存在；67/13/0/0/0 |
| SQLite 多班 downgrade | **预期失败**：拒绝多班学生无损回退（日志 `ma-b1-downgrade-multiclass.log`） |

## 五、AC 勾选表

| AC | 结果 | 证据 |
|---|---|---|
| AC-MA-24/25/26/27 | 通过 | B3 `test_invite...`：首次 activated、重复 already、无效 40902、roster 冲突 40901 |
| AC-MA-28 | 部分 | 篡改/重置旧 token 40917；TTL 过期由 600s 令牌实现，未跑时钟回拨 |
| AC-MA-29/30 | 通过 | 重置后旧 QR 40917；confirm=false 40001 |
| AC-MA-31 | 通过 | 两班切换后 `/auth/me` class_id 立即变化；JWT 不重签 |
| AC-MA-32 | 通过（代码） | `_set_session_class` 只改 Redis class_id，保留原 TTL |
| AC-MA-33/34 | 通过 | 退班后业务 40916；教师移出仅 enrollment=0，学生主体保留 |
| AC-MA-35 | 部分 | 归档班请求 40305；未构造 A/B 两班学习数据对比 |
| AC-MA-36 | 通过 | 未登录入班 40101 |
| AC-MA-37 | 通过 | 激活未入班 40916 |
| AC-MA-38 | 通过 | 退他人 enrollment 40401 |
| AC-MA-39 | 通过 | 跨教师 enroll-token/移出 40302 |
| AC-MA-40 | 通过 | 学生调教师入班令牌 40301 |
| AC-MA-41 | 通过（回归） | 既有跨班 scoped 全量测试 |
| AC-MA-42 | 部分 | 多班激活/退班验证；未做两班各自作答结果对比 |
| AC-MA-43 | 通过 | B1/B3 归档写拒绝覆盖 |
| AC-MA-44 | 通过 | 篡改 token 40917 |
| AC-MA-63 | 通过 | 学生列表返回 enrollment_id/roster/joined_at |
| AC-MA-64 | 通过 | 移出只改 enrollment，学生行保留 |
| AC-MA-65 | 部分 | QR 入班幂等由 `_enroll` 实现；未显式二次扫码断言 |
| AC-MA-66 | 通过 | 邀请码与 QR 入班分别测试 |
| AC-MA-67 | 通过 | 跨教师签发/移出 40302 |
| AC-MA-68 | 通过 | G1→G2→G3 顺序测试 40303/40306/40916 |
| AC-MA-69 | 通过 | class_id NULL 业务 40916 |
| AC-MA-70 | 通过 | 改密白名单、/me/enrollments/qr G3 逃生 |
| AC-MA-84 | 通过 | 归档态 DELETE 退班仍 200 |
| AC-MA-85 | 通过 | 学生/教师未绑定 40306 → 绑定 → 业务 200 |

## 六、迁移执行单

| 项 | 值 |
|---|---|
| 闸门 1 教师邮箱 | 总数 67；NULL 13；空串 0；重复 0；非法 0 → 通过 |
| 闸门 2 时间口径 | student/paper/attempt 无未来时间；0 点批量记录判定为测试种子；bot_notice 无样本（`sent_at` 全 NULL） |
| 闸门 2 偏差 | PRD 所写 `bot_notice.created_at` 列不存在，实际为 `sent_at`/`last_attempt_at` |
| DB 时区 | `SYSTEM`（依赖 compose `TZ=Asia/Shanghai`），`NOW()` 与北京时间一致 |
| 闸门 3 | B3 完成后全量 **159 passed**（≥152） |
| 备份路径 | `E:\temporary-work\SproutLearn-backup\sproutlearn_20261126_pre0014.sql`（949,573 bytes，尾部 Dump completed） |
| 执行人 / 时间 | deepseekharness / 2026-11-26 14:11:04（备份）；14:11 迁移；14:17 API 重启冒烟 |
| 0014 版本 | `0014_account_email_enrollment (head)` |
| 结构校验 | student 四列/两可空；teacher email 254+唯一；class_enrollment；qq_binding 可空（clean log） |
| 回填 | class_enrollment 110（source=migration 110）；student class_id 非空 110 |
| 邮箱 null | 110（学生邮箱不回填） |
| 冒烟 | health 200；演示学生登录 200；/auth/me 200；must_bind=true 符合未绑定存量 |

## 七、未做项

- **0015 未执行**；需逐条留证 0015 七个前置条件，且不得删除 `student.student_no` 影子列。
- **真实 SMTP 发信未做**（任务包 07 闸门 5）；未验证收件到达，只在 B1/B2 用 fake 测试 50302。
- **SQLite 多班 downgrade 只验证失败保护**；MySQL downgrade 未在副本执行。
- **AC-MA-42 多班作答隔离未做完整数据对比**；AC-MA-35/65 仅部分覆盖。
- 未改前端页面；只同步契约类型/错误码常量。
- 未做真实浏览器/移动端联调。

## 八、风险

1. **G3 影响所有学生业务**：class_id 为空或 enrollment 不存在会立即 40916；存量未绑定班级学生需入班/切换。
2. **G2 前置**：110 名存量学生 email 全 NULL，未绑定前只能访问白名单，B3 班级接口也会被 G2 拦截；上线需先完成绑定或明确产品窗口。
3. **会话类切换**：只改 Redis class_id，JWT 中 class_id 为签发时旧值；后续如需 JWT 权威需另行改造，但当前以 Redis 为准。
4. **邀请码/二维码**：二维码 TTL 600s，重置邀请码立即失效；多有效邀请码取最新并在代码中告警，未写审计表。
5. **教师状态接口语义变化**：改 enrollment 不改 student.status，旧前端/旧测试若按账号停用理解会误判。
6. **归档不踢会话**：旧 token 仍可 `/auth/me`，业务请求级 40305；这是 PRD §7.5 的预期。
7. **迁移不可逆**：多班学生 downgrade 明确拒绝，禁止当成无损回滚；teacher email 缩回 120 可能截断/失败。
8. **QR SVG 依赖 qrcode**：环境未同步 requirements 时降级 null，前端需复制链接兜底。

## 九、证据路径

- P13：`E:\ai-dev-projects\SproutLearn\docs\派工-MA-B3-班级关系与闸门-P13.md`
- 备份：`E:\temporary-work\SproutLearn-backup\sproutlearn_20261126_pre0014.sql`
- 迁移标准输出：`E:\temporary-work\SproutLearn-backup\migration_0014_stdout.log`
- 结构校验：`E:\temporary-work\SproutLearn-backup\migration_0014_verify_clean.log`
- 计数/时区：`E:\temporary-work\SproutLearn-backup\migration_0014_verify_counts.log`
- B3 目标测试：`E:\temporary-work\智能助学平台\logs\ma-b3-pytest.log`
- 全量测试：`E:\temporary-work\智能助学平台\logs\ma-b3-full-pytest.log`
- 多班 downgrade：`E:\temporary-work\智能助学平台\logs\ma-b1-downgrade-multiclass.log`
- 登录冒烟：`E:\temporary-work\SproutLearn-backup\login_after_b3_smoke.txt`（不含 token）
- 班级服务：`E:\ai-dev-projects\SproutLearn\backend\app\services\enrollment_service.py`
- 闸门：`E:\ai-dev-projects\SproutLearn\backend\app\deps.py`
- 路由：`E:\ai-dev-projects\SproutLearn\backend\app\routers\enrollments.py`
- 测试：`E:\ai-dev-projects\SproutLearn\backend\tests\test_ma_b3_enrollment.py`
