## P13 交付报告

### 一、结论

M-A B2 认证域接口已完成：邮箱注册（双验证码）、邮箱/旧账号登录、存量账号 `must_bind_email` 引导与绑定升级、重置密码、换绑邮箱、带邮箱验证码的改密、跨表邮箱查重、邮箱掩码与新错误码。

- 目标测试 **4 passed**；全量 **152 passed**；`ruff check app tests scripts` 全绿。
- AC-MA-59/60/61 已覆盖：换绑后旧 token 失效、新邮箱可登录、旧邮箱不可登录；`already_bound` 与 `email_taken` 区分；`/auth/me` 邮箱掩码。
- AC-MA 8.1/8.3 主链路覆盖：邮箱注册、教师 `account=email`、跨角色查重、邮箱登录、旧 class_code/account 登录兼容、绑定升级、重置、改密。
- SMTP 不可用返回 `50302`，数据库中不产生半成品账号。
- **MySQL 0014 未执行**；B1 迁移闸门仍未过。**真实 SMTP 未发信**。未写入任何凭证或完整邮箱到响应/日志。

### 二、改动文件

| 文件 | 类型 | 说明 |
|---|---|---|
| `backend/app/schemas/auth.py` | 修改 | 新增学生/教师邮箱注册、登录联合体、EmailCode、Bind/Rebind、Reset、Change 的 `email_code` |
| `backend/app/services/ma_auth_service.py` | 新增 | 邮箱注册/登录、跨表查重、绑定升级、换绑、重置、掩码 |
| `backend/app/services/auth_service.py` | 修改 | 教师旧 account 注册兼容；登录分流到邮箱服务；`/auth/me` 掩码/classes_count/must_bind；旧账号登录返回 must_bind |
| `backend/app/services/password_service.py` | 修改 | 已绑定邮箱改密强制 email_code；当前密码错 40103；返回 `{changed:true}` |
| `backend/app/services/email_code_service.py` | 修改 | 支持 `deliver=False` 静默消耗（防枚举） |
| `backend/app/deps.py` | 修改 | `CurrentUser` 增加 email_verified/must_bind_email；G1 40303 → G2 40306；绑定白名单 |
| `backend/app/routers/auth.py` | 修改 | 新增 `GET /auth/captcha`、`POST /auth/email-code`、`POST /auth/student/register`、`POST /auth/email/bind|rebind`、`POST /auth/password/reset` |
| `backend/app/exceptions.py` | 修改 | 附录 A 全部新错误码 |
| `frontend-v3/src/utils/constants.ts` | 修改 | 新错误码与中文兜底文案 |
| `docs/frontend-v3-contract/00-接口契约-v1.md` | 修改 | 追加 B2 认证接口、掩码、G1/G2 |
| `docs/frontend-v3-contract/contract-types.ts` + `frontend-v3/src/api/contract.ts` | 修改 | 认证 payload/result 类型；SHA256 相同 |
| `backend/tests/test_ma_b2_auth.py` | 新增 | 邮箱注册/登录、must_bind/绑定、换绑、重置/改密、SMTP 失败、掩码 4 组 |
| `backend/tests/conftest.py` | 修改 | 既有测试学生夹具模拟已验证邮箱，避免 M-A G2 误伤旧业务用例 |
| `backend/tests/test_account_class_security.py` | 修改 | 改密错误码 40103、临时/教师账号改密按未验证邮箱口径适配 |

### 三、验收命令与结果

| 命令/操作 | 结果 |
|---|---|
| `pytest -q tests/test_ma_b2_auth.py` | **4 passed** |
| `pytest -q` | **152 passed** |
| `ruff check app tests scripts` | **All checks passed** |
| 学生邮箱注册 | 200；`account/class_id` 规则正确；`must_bind_email=false`；user.email 掩码 |
| 教师邮箱注册 | 200；`account=email`；邮箱掩码 |
| 跨角色重复邮箱 | 40914，`data.reason=email_taken` |
| 邮箱登录 | 需 SVG 验证码；200 返回 token/must_bind |
| 旧 class_code/account 登录 | 200 兼容；未验证邮箱返回 `must_bind_email=true` |
| must_bind 拦截 | 业务接口 40306；`/auth/me`、bind、change、logout 白名单 |
| 绑定升级 | 200；email_verified/掩码；补建 enrollment；旧 token 继续有效 |
| 已绑定再 bind | 40914，`data.reason=already_bound` |
| 换绑 | 200；返回新 token；旧 token 401；新邮箱登录 200；旧邮箱登录 401 |
| 重置密码 | 200；旧 token/旧密码失效；新密码可登录 |
| 改密（已绑定） | 无 email_code 40001；带码成功；旧 token 失效 |
| SMTP 失败 | 50302；无学生账号落库 |
| `/auth/me` | email 掩码；无完整邮箱 |
| 契约镜像 SHA256 | `E78D10AF4DE025471CE7BA35D309369C87588BF08A6A21060738B3487ABFBCFD` |

### 四、未做项

- **MySQL 0014 未执行**；B1 的迁移闸门仍未过，开发库尚未具备 email_verified/class_enrollment 列。
- **真实 SMTP 未发信**；测试使用 fake send。真实 QQ SMTP 凭证只在本地 `.env`，仓库/文档无值。
- 未改前端 UI：验证码/邮箱绑定/换绑/重置页面由前端窗口实现；本轮只同步错误码常量和契约类型。
- 未实现后续 B3+：入班、扫码、班级切换、退班、QQ 班级上下文、试卷截止时间。
- 未做真实 MySQL/浏览器联调。
- 未执行全量 0014 rollback。

### 五、风险

1. **旧账号兼容路径**：无 captcha 的旧 `account + email` 教师注册/旧 `class_code` 学生登录仍兼容；新邮箱登录强制 SVG。兼容路径不应长期保留。
2. **G2 影响面**：`must_bind_email` 会拦截所有非白名单业务；旧客户端必须处理 40306。测试夹具已模拟已验证邮箱。
3. **邮箱掩码与 PRD 换绑响应**：PRD 示例写完整新邮箱，但红线要求不回显完整邮箱；本实现统一掩码，前端需从用户输入/一次性展示获取。
4. **SMTP 风险**：QQ 授权码/端口/网络失败均 50302；不发送即失败，验证码不会产生半账号。
5. **验证码 Redis**：验证码/冷却/配额依赖 Redis；故障时按 50301 处理，不降级放行。
6. **跨表邮箱唯一性**：应用层查重 + 两表唯一键；并发注册仍可能由唯一键兜底返回 40914。
7. **旧 token/绑定**：bind 不递增 auth_version（PRD），rebind 递增；前端需保存 rebind 返回的新 token。
8. **开发库未迁移**：代码合入后直接启动会因缺列/缺表失败；必须先执行 0014。

### 六、证据路径

- P13 文件：`E:\ai-dev-projects\SproutLearn\docs\派工-MA-B2-认证域接口-P13.md`
- 目标测试：`E:\temporary-work\智能助学平台\logs\ma-b2-pytest.log`
- 全量测试：`E:\temporary-work\智能助学平台\logs\ma-b2-full-pytest.log`
- 认证服务：`E:\ai-dev-projects\SproutLearn\backend\app\services\ma_auth_service.py`
- 鉴权闸门：`E:\ai-dev-projects\SproutLearn\backend\app\deps.py`
- 路由：`E:\ai-dev-projects\SproutLearn\backend\app\routers\auth.py`
- 请求模型：`E:\ai-dev-projects\SproutLearn\backend\app\schemas\auth.py`
- 错误码：`E:\ai-dev-projects\SproutLearn\backend\app\exceptions.py`
- 前端常量：`E:\ai-dev-projects\SproutLearn\frontend-v3\src\utils\constants.ts`
- 测试：`E:\ai-dev-projects\SproutLearn\backend\tests\test_ma_b2_auth.py`
- 契约：`E:\ai-dev-projects\SproutLearn\docs\frontend-v3-contract\00-接口契约-v1.md`
- 类型镜像：`E:\ai-dev-projects\SproutLearn\docs\frontend-v3-contract\contract-types.ts` / `E:\ai-dev-projects\SproutLearn\frontend-v3\src\api\contract.ts`
