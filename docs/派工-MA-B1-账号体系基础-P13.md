## P13 交付报告

### 一、结论

M-A 账号体系 B1 已完成：迁移 0014、模型与 schema 同步、SVG 验证码、QQ SMTP 邮件、邮箱验证码、二维码 SVG 与 §5.6 配置全部落地。

- 目标测试 **8 passed**；全量 **148 passed**；触及文件 `ruff` 全绿。
- 0014 在临时 SQLite 走完 11 步结构/回填：student 四列、teacher 两列、`class_enrollment`、qq_binding 可空、既有 teacher 邮箱原值保留。
- **MySQL 开发库未执行 0014**（红线：闸门未过不执行开发库）；MySQL SQL 只做静态检查。
- 未发送真实邮件；SMTP 测试使用 fake。未写入任何真实凭证/验证码到代码、文档或日志。

### 二、文件与迁移

| 文件 | 类型 | 说明 |
|---|---|---|
| `backend/alembic/versions/0014_account_email_enrollment.py` | 新增 | 按 PRD §3.1.2 顺序：student 四列 → 两唯一键 → student_no/class_id 可空 → teacher 两列 → teacher.email 254 → 唯一键替换 → class_enrollment → 回填 → qq_binding 可空 → 运维审计说明 |
| `backend/app/models/student.py` | 修改 | `email/email_verified/email_verified_at/login_alias`；class_id、student_no 可空；两唯一键 |
| `backend/app/models/teacher.py` | 修改 | `email_verified/email_verified_at`；email 254；唯一邮箱 |
| `backend/app/models/qq_binding.py` | 修改 | `class_id` 可空 |
| `backend/app/models/class_enrollment.py` | 新增 | 入班关系、两唯一键、状态/source/joined/left |
| `backend/app/models/__init__.py` | 修改 | 注册 `ClassEnrollment` |
| `deploy/db/schema.sql` | 修改 | 同步 student/teacher/qq_binding/class_enrollment |
| `backend/app/services/captcha_service.py` | 新增 | 4 位 SVG、TTL 300、HMAC、GETDEL 一次性、3 次上限、IP 限流 |
| `backend/app/services/mail_service.py` | 新增 | QQ SMTP 465 SSL、超时、缺失/异常 50302、脱敏日志 |
| `backend/app/services/email_code_service.py` | 新增 | 6 位、TTL 600、冷却 60s、5 条/小时、5 次尝试、邮箱哈希、purpose 隔离 |
| `backend/app/services/qr_service.py` | 新增 | qrcode + SvgPathImage，失败返回 None，不落库/不记录内容 |
| `backend/app/config.py` | 修改 | §5.6 14 项 + 6 个 SMTP 字段 |
| `.env.example` | 修改 | 新配置占位；SMTP 凭据仍为空 |
| `backend/requirements.txt` | 修改 | 新增纯 Python `qrcode==8.0`（无 Pillow/cairo/zbar） |
| `backend/app/exceptions.py` | 修改 | 40002/40003/40004/40306/40914-17/42902/42903/50302 |
| `backend/app/utils/cache_keys.py` | 修改 | 验证码/邮件/入班/QQ 班级上下文键工厂 |
| `backend/tests/test_ma_b1_services.py` | 新增 | 验证码、邮件码、SMTP、QR、迁移元数据 8 组 |

### 三、验收命令与结果

| 命令/操作 | 结果 |
|---|---|
| `pytest -q tests/test_ma_b1_services.py` | **8 passed** |
| `pytest -q` | **148 passed** |
| `ruff check app tests scripts` | **All checks passed** |
| 0014 临时 SQLite | **PASS**：11 步结构；student/teacher 新列；enrollment 回填 `(student 1, class 1, roster 20260101, status 1, source migration)`；teacher 邮箱原值 `old@example.com` 保留 |
| AC-MA-07/08 SVG 验证码 | 一次性；3 次错误后第 4 次正确仍 40002 |
| AC-MA-09/10/11/12 邮箱码 | 6 位、TTL/重放、60s 冷却 42902、5 条/小时 42903、purpose 隔离 |
| AC-MA-13/14 SMTP | 缺失/异常 50302；caplog 无验证码、无密码、无完整邮箱 |
| qr_svg | 成功含 `<svg>`/`<path>`；引擎异常返回 null 且不记录内容 |
| AC-MA-81 | 临时 SQLite 验证 teacher 120→254 且值保留；MySQL 未执行 |

### 四、未做项

- **MySQL 0014 未执行**；需要按 PRD §3.1.1 备份/预检后，在独立 demo/开发库执行 `alembic upgrade head`。
- B1 只做基础服务/迁移；注册、登录、绑定、入班、扫码、切换班级、截止时间校验等接口属于后续 B2+，未在本轮实现。
- 未发送真实 SMTP 邮件；未配置真实 QQ 授权码到仓库（只保留 `.env.example` 空占位）。
- 未做前端验证码/二维码页面。
- 未跑 MySQL 的 0014 downgrade 演练；SQLite downgrade 代码已写但未做数据无损演练。

### 五、风险

1. **MySQL DDL 锁/重复邮箱**：0014 逐步 DDL 非事务；teacher/student 唯一键可能因存量重复/非法邮箱失败，必须先跑 §3.4/§3.1.1 预检清洗。
2. **迁移 0015 不可逆点多班**：本轮只做 0014；0015 删除 legacy class_id 需等 enrollment/QQ 上下文全部验证。
3. **SMTP 交付**：QQ 授权码/端口/网络可能失败；服务 fail-closed 为 50302，不假装成功；真实验收需人工发信。
4. **验证码安全**：答案只存 HMAC；日志不写验证码；但 Redis 故障按依赖不可用处理。
5. **邮件码配额**：配额在发送前检查、发送失败会回滚码/冷却/配额成员；并发极端场景仍可能多一次发送。
6. **二维码依赖**：新增 `qrcode` 纯 Python 依赖；若环境未同步 requirements，render_svg 会降级 null。
7. **开发库未迁移**：B1 代码合入但开发库仍是 0013，直接启动新模型会因缺列失败；必须先过闸门执行 0014。
8. **student.class_id 仍保留**：0014 只改可空，旧代码仍可读写；双写 enrollment 需在 B2 补齐。

### 六、证据路径

- P13 文件：`E:\ai-dev-projects\SproutLearn\docs\派工-MA-B1-账号体系基础-P13.md`
- 目标测试：`E:\temporary-work\智能助学平台\logs\ma-b1-pytest.log`
- 全量测试：`E:\temporary-work\智能助学平台\logs\ma-b1-full-pytest.log`
- 迁移 SQLite：`E:\temporary-work\智能助学平台\logs\ma-b1-migration.log`
- 迁移：`E:\ai-dev-projects\SproutLearn\backend\alembic\versions\0014_account_email_enrollment.py`
- 验证码：`E:\ai-dev-projects\SproutLearn\backend\app\services\captcha_service.py`
- 邮件：`E:\ai-dev-projects\SproutLearn\backend\app\services\mail_service.py`
- 邮箱码：`E:\ai-dev-projects\SproutLearn\backend\app\services\email_code_service.py`
- 二维码：`E:\ai-dev-projects\SproutLearn\backend\app\services\qr_service.py`
- 模型：`E:\ai-dev-projects\SproutLearn\backend\app\models\class_enrollment.py`
- Schema：`E:\ai-dev-projects\SproutLearn\deploy\db\schema.sql`
- 测试：`E:\ai-dev-projects\SproutLearn\backend\tests\test_ma_b1_services.py`
