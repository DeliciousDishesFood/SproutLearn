# 青芽 SproutLearn · M-A 账号体系分册

> 状态：**契约冻结 v1.1（2026-11-27 冻结收尾）**（双审 P0/P1 归零、勘误抽查通过、统一登录与通知路径已登记；自本版起作为 M-A 开发依据）
> 版本：M-A v1.1（2026-11-27 冻结收尾：D-ITER-21/22 登记，89 条 AC）
> 日期：2026-11-27（v1.1 冻结收尾）
> 上游：`docs/prd/青芽二次迭代PRD-总册.md`、`docs/青芽二次迭代设计纪要（初稿）.md`
> 事实基线：`E:\ai-dev-projects\SproutLearn`，`main` @ `07520b1` + 2026-11-27 工作区

---

## 0. 范围与非目标

### 0.1 本册解决什么

把「班级作用域内的学生账号」升级为「邮箱锚定的全局主体 + 多班级入班关系」，并保持现有会话、仓储、班级隔离机制可继续工作。交付物包括字段设计、新表 DDL、两阶段迁移、接口契约、服务边界、前端规格、会话改造、验收标准与回滚方案。

### 0.2 本册不做

| 不做项 | 原因 |
|---|---|
| `login_alias` 实际启用 | D-ITER-07：M-A 仅邮箱 + 密码，别名后续迭代 |
| 手机号登录 | D-ITER-07：远期作为别名接入 |
| MCP / 向量库 / Qdrant 细节 | 任务红线 5；只在总册保留接口位 |
| 平台管理员、多教师协作、家长账号 | 技术债 TD-28，远期 |
| 时间物理切换为 UTC | 总册 3.2：策略冻结，数据迁移单独立项 |
| 学生自助注销账号 | 设计纪要未冻结，不新增业务功能 |

### 0.3 冻结依据

本册所有业务规则来自设计纪要 §2 / §4.3 / §6，不在本册新增业务功能。仅对设计纪要未覆盖的工程细节（字段长度、索引、错误码、Redis 键）做实现级设计；双审派生决策已在第 10 章登记为冻结结论，剩余不确定项列入待核实。

---

## 1. 身份模型

### 1.1 主体锚点

| 角色 | 主体表 | 锚点 | 登录入口（M-A） | 登录入口（后续） |
|---|---|---|---|---|
| 学生 | `student` | `email`（唯一、必填、已验证） | **仅** `POST /auth/login`：邮箱 + 密码 + 图形验证码 | `login_alias` 自动识别；手机号远期 |
| 教师 | `teacher` | `email`（唯一、必填、已验证） | 主入口同上；旧账号另走 `POST /auth/teacher/login`：`account` + 密码（教师专用，无图形码） | `account` / 手机号作为别名 |

规则：

1. **登录协议唯一（D-ITER-21）**：公开登录页只有一个表单，提交邮箱 + 密码 + 图形验证码；不传 `role`，角色由服务端按邮箱在 `teacher` / `student` 两表唯一命中判定；
2. 班级码（`class.class_code`）与班内学号（`student.student_no`）**永久退出登录协议**，不得以兼容开关、隐藏入口或后端回退分支恢复；
3. `POST /auth/student/login` 已删除（404）；教师旧账号入口只服务教师，不与学生入口共用 payload；
4. 业务、权限、MCP scope、悬浮球学情统计全部以 `student.id` / `teacher.id` 为基准；
5. 邮箱只用于登录识别与找回，不作为对外展示；
6. `account`（教师）与 `student_no`（学生，存量）不再承担主体标识职责。

### 1.2 `student` 字段设计

| 字段 | 类型 | 可空 | 默认 | 说明 |
|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | 主键，保持不变 |
| `email` | VARCHAR(254) | 迁移 1 可空；迁移 2 非空 | — | 唯一键 `uk_student_email`；小写存储 |
| `email_verified` | TINYINT | 否 | 0 | 1 = 已验证 |
| `email_verified_at` | DATETIME | 是 | NULL | 最近一次验证成功时间 |
| `login_alias` | VARCHAR(64) | 是 | NULL | **预留**，唯一键 `uk_student_login_alias`；M-A 不写入、不校验 |
| `password_hash` | VARCHAR(100) | 否 | — | bcrypt，保持不变 |
| `name` | VARCHAR(50) | 否 | — | 保持 |
| `xp_total` / `level` | INT UNSIGNED / TINYINT UNSIGNED | 否 | 0 / 1 | 全局资产，多班级共享（设计纪要 A9） |
| `status` | TINYINT | 否 | 1 | 账号级停用；1 正常 / 0 停用 |
| `auth_version` | INT | 否 | 1 | 账号级会话版本；停用/改密递增 |
| `must_change_password` | TINYINT | 否 | 0 | 保持 |
| `last_login_at` / `last_login_date` / `streak_days` | — | — | — | 保持 |
| `class_id` | BIGINT UNSIGNED | 迁移 1 可空；迁移 2 删除 | — | 兼容影子列，不再作为业务归属依据 |
| `student_no` | VARCHAR(32) | 迁移 1 改为可空 | — | 兼容影子列，迁移 2 后保留、后续版本删除 |
| `created_at` / `updated_at` | DATETIME | 否 | — | 保持 |

字段说明：

- **邮箱长度 254**：RFC 5321 上限。现有 `validate_email`（`backend/app/utils/validators.py:33-39`）无长度校验，M-A 必须补 `len ≤ 254`，否则 MySQL 唯一索引可能截断。
- **`email` 唯一性**：MySQL 唯一索引对 `NULL` 不去重，因此迁移 1 阶段可空且唯一并存；迁移 2 前置条件为「所有存量学生均已绑定邮箱」。
- **`student_no` 可空**：新注册学生没有班内学号，必须先解除 `NOT NULL`；`uk_class_student_no` 在迁移 1 保留（`(NULL, NULL)` 不冲突），迁移 2 随 `class_id` 一起删除。
- **`login_alias`**：只建列与唯一索引，不写业务代码；避免后续加列再迁移。M-A 验收不覆盖该字段功能。

### 1.3 `teacher` 字段设计

| 字段 | 类型 | 可空 | 默认 | 说明 |
|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | 保持 |
| `email` | VARCHAR(254) | 迁移 1 可空；迁移 2 非空 | — | 唯一键 `uk_teacher_email`；小写存储 |
| `email_verified` | TINYINT | 否 | 0 | 1 = 已验证 |
| `email_verified_at` | DATETIME | 是 | NULL | |
| `account` | VARCHAR(64) | 否 | — | 登录别名，保留唯一键 `uk_teacher_account` |
| `phone` | VARCHAR(20) | 是 | NULL | **预留**，M-A 不用于登录 |
| 其余字段 | — | — | — | 保持 |

教师存量风险：现有 `teacher.email` 可空、非唯一（`backend/app/models/teacher.py:12-20`），且 `account` 可能是手机号（`validate_account` 允许邮箱或 11 位手机号，`validators.py:14-21`）。迁移前必须做重复/非法值预检，见 §3.4。

### 1.4 与 `account` / `student_no` 的关系

| 字段 | M-A 前 | M-A 后 |
|---|---|---|
| `teacher.account` | 唯一登录标识 | 登录**别名**；邮箱绑定后仍可登录，但注册/找回以邮箱为准 |
| `student.student_no` | 班内唯一登录标识 | 降级为兼容影子列；登录标识改为邮箱；班内序号迁移到 `class_enrollment.roster_no` |
| `class.class_code` | 学生登录必填 | **已退出登录协议**；仅作为班级展示与教师识别 |
| `class_invite.code` | 注册即入班 | 仅作为入班凭证，不再创建账号 |

### 1.5 跨角色邮箱唯一性（已冻结 2026-11-25）

**结论：全局唯一（DQ-01 方案 A）。**

- 数据库层面：`student`、`teacher` 各自表内唯一；
- 应用层面：注册/绑定/换绑前跨 `student` + `teacher` 查重，冲突返回 `40914 EMAIL_EXISTS`；
- 不引入跨表数据库约束，避免两表写入顺序耦合；
- 同一邮箱不得同时拥有教师与学生身份；如业务确需双身份，另立账号合并项目，不在 M-A 范围。

本册全部接口与验收按此结论编写，不再保留方案 B。

---

## 2. 数据模型

### 2.1 新表 `class_enrollment`

#### 2.1.1 DDL（MySQL 8.0）

```sql
CREATE TABLE class_enrollment (
  id          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  student_id  BIGINT UNSIGNED NOT NULL,
  class_id    BIGINT UNSIGNED NOT NULL,
  roster_no   VARCHAR(32) NULL COMMENT '班内序号，可空',
  status      TINYINT NOT NULL DEFAULT 1 COMMENT '1=active, 0=inactive',
  source      VARCHAR(16) NOT NULL DEFAULT 'migration'
              COMMENT 'invite_code|qr|migration|teacher',
  joined_at   DATETIME NOT NULL,
  left_at     DATETIME NULL,
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_enroll_student_class (student_id, class_id),
  UNIQUE KEY uk_enroll_class_roster (class_id, roster_no),
  KEY idx_enroll_student_status (student_id, status),
  KEY idx_enroll_class_status (class_id, status),
  CONSTRAINT fk_enroll_student FOREIGN KEY (student_id)
    REFERENCES student (id) ON DELETE CASCADE,
  CONSTRAINT fk_enroll_class FOREIGN KEY (class_id)
    REFERENCES class (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
```

#### 2.1.2 字段语义

| 字段 | 规则 |
|---|---|
| `student_id` | 全局学生主体，跨班级唯一 |
| `class_id` | 班级；与 `student_id` 组成全生命周期唯一关系 |
| `roster_no` | 班内序号，可空；同班内非空值唯一 |
| `status` | `1` 在班；`0` 已退班/被移出。**不复用 `student.status`** |
| `source` | `invite_code` 邀请码、`qr` 扫码、`migration` 存量回填、`teacher` 教师手工添加（M-A 不开放入口，仅预留） |
| `joined_at` | 首次入班时间；重新入班时更新为本次时间（历史首次时间可由审计追溯） |
| `left_at` | 退班时间；在班时为 NULL |

#### 2.1.3 唯一键与空值行为

- `uk_enroll_student_class`：保证一个学生对一个班只有一条关系；重复入班走「重新激活」而不是插新行。
- `uk_enroll_class_roster`：MySQL 唯一索引允许多个 `NULL`，因此**同一班级可以有多个没有学号的学生**，符合 D-ITER-12「roster_no 可空」。
- 重新入班时若 `roster_no` 与班内他人冲突，返回 `40901 STUDENT_NO_EXISTS`。

#### 2.1.4 与现有表的关系

```
student 1 ──< class_enrollment >── 1 class
class_enrollment 不改变任何现有业务表的 class_id 外键；
试卷/作答/通知/错题仍按 class_id 隔离，学生维度靠 student_id。
```

### 2.2 `qq_binding` 去班级化

#### 2.2.1 现状

`qq_binding` 携带 `class_id NOT NULL`（`backend/app/models/qq_binding.py:29-32`），绑定与解绑均按班级作用域；QQ 机器人处理消息时用 `binding.class_id` 作为班级上下文（设计纪要 A6）。

#### 2.2.2 目标

QQ 绑定改为**学生全局绑定**：一个 openid 对一个学生，不再按班级重复绑定。

#### 2.2.3 分阶段

| 阶段 | 动作 | 兼容性 |
|---|---|---|
| 迁移 1 | `class_id` 改为可空；存量行保留原值 | 旧代码仍可读；新代码不得依赖 |
| M-A 运行期 | 新增 `resolve_qq_class(openid, student_id)`：优先取学生激活班级；多班时取 Redis `qq:active_class:{openid}`；无值则回退到最近一次群消息所属班 | 群消息可用 `class_bot_config.class_id`；C2C 需本函数 |
| 迁移 2 | 删除 `class_id` 列 | 需先确认 `resolve_qq_class` 覆盖全部调用点 |

#### 2.2.4 C2C 班级上下文（已冻结 2026-11-25）

**结论：纳入 M-A 范围（DQ-02 方案 A + B-04）。**

现有 C2C（私聊）消息没有群上下文，唯一班级来源是 `binding.class_id`。去班级化后改为：

1. 群内消息：优先用 `class_bot_config.class_id`，并在群互动时写入 `qq:active_class:{openid}`（TTL 7 天）；
2. 私聊消息：读取 `qq:active_class:{openid}`；无效时按学生 active enrollment 数量解析（唯一班直接用，多班提示切换）；
3. 提供最小「切换班级」指令；
4. `resolve_qq_class` 必须在迁移 2 前覆盖全部调用点，逐点方案见 §2.4。

> 双审报告记 handler.py「7 处回退点」，本册回仓实测为 **8 行 `binding.class_id` 直接引用**；§2.4 按行逐点给出替代方案，数量口径以实测为准。

### 2.3 存量数据回填映射

| 源 | 目标 | 规则 |
|---|---|---|
| `student.class_id` | `class_enrollment.class_id` | 非空才回填 |
| `student.student_no` | `class_enrollment.roster_no` | 原值 |
| `student.status` | `class_enrollment.status` | 1 → 1，其余 → 0 |
| `student.created_at` | `class_enrollment.joined_at` | 原值 |
| 固定值 | `source` | `'migration'` |

### 2.4 QQ 班级上下文解析与切换指令（M-A 范围）

#### 2.4.1 `resolve_qq_class` 解析顺序

```python
def resolve_qq_class(db, *, openid: str, student_id: int | None,
                     group_config: ClassBotConfig | None) -> int | None:
    # 1) 群内消息：群配置优先
    if group_config is not None:
        _remember_active_class(openid, group_config.class_id)  # TTL 7d
        return group_config.class_id
    # 2) 私聊：Redis 上次激活班级
    cached = _read_active_class(openid)
    if cached and _is_active_enrollment(db, student_id, cached):
        return cached
    # 3) 私聊回退：唯一 active enrollment
    enrollments = _active_enrollments(db, student_id)
    if len(enrollments) == 1:
        _remember_active_class(openid, enrollments[0].class_id)
        return enrollments[0].class_id
    # 0 个或多班且无缓存 → None，由调用方提示
    return None
```

规则：

- `student_id` 必须来自 `qq_binding.student_id`，不接受消息内容传入；
- 缓存值必须复核 enrollment 仍为 active，防止退班后继续访问；
- 多班且无缓存时返回 `None`，调用方回复「你有多个班级，请发送：切换班级 \<班级编号\>」；
- 无绑定返回 `None`，沿用现有「请先绑定」提示。

#### 2.4.2 `handler.py` 引用点逐点替代

回仓实测（2026-11-25）：`backend/app/services/qq_bot/handler.py` 共 **8 行** `binding.class_id` 直接引用。

| # | 行号 | 所在位置 | 现状用途 | 替代方案 |
|---|---|---|---|---|
| 1 | 328 | `_do_assignments` | 查 `class_bot_config` | 函数增加 `class_id` 入参，由调用方 `resolve_qq_class` 解析后传入 |
| 2 | 334 | `_do_assignments` | 过滤 `Paper.class_id` | 同上，使用入参 `class_id` |
| 3 | 344 | `_do_assignments` | 过滤 `Attempt.class_id` | 同上，使用入参 `class_id` |
| 4 | 359 | `_do_scores` | 查 `class_bot_config` | 函数增加 `class_id` 入参 |
| 5 | 366 | `_do_scores` | 过滤 `Attempt.class_id` | 同上，使用入参 `class_id` |
| 6 | 403 | `handle_event` | 群配置缺省时的班级回退 | 改为 `resolve_qq_class(db, openid=openid, student_id=binding.student_id if binding else None, group_config=config)` |
| 7 | 478 | `作业` 指令 | 查 `class_bot_config` 判断 `binding_enabled` | 使用第 6 行解析出的 `class_id`，不再单独查 `binding.class_id` |
| 8 | 506 | `chat` 分支 | 无群配置时查 `class_bot_config` | 使用第 6 行解析出的 `class_id`；为 `None` 时走「未识别命令/请切换班级」 |

迁移 2 前置条件：上表 8 行全部替换，且附「群内作业/成绩/私聊作业/私聊成绩/私聊问答」五条链路的验收证据。

#### 2.4.3 「切换班级」指令

| 项 | 内容 |
|---|---|
| 指令 | `切换班级 <班级编号>` |
| 前置 | 已绑定 QQ；班级编号存在且 `status=1`；该生存在 active enrollment |
| 成功 | 写 `qq:active_class:{openid}`（TTL 7 天），回复「已切换到《班级名》，7 天内私聊默认使用该班」 |
| 失败 | 班级不存在/已归档 → 「班级不存在或已归档」；未入班 → 「你尚未加入该班级」；未绑定 → 沿用「请先绑定」 |
| 限流 | 复用现有 QQ 消息频率限制；不新增配额 |

> 该指令只改 QQ 私聊的默认班级，不改 Web 会话的激活班级，也不改 `class_enrollment`。

---

## 3. Alembic 迁移设计

> 迁移头现状：`0013_announcement_notice`（`backend/alembic/versions/0013_announcement_notice.py:10`）。新迁移编号 `0014`、`0015`，`down_revision` 依次串联。

### 3.1 迁移 1：`0014_account_email_enrollment`

#### 3.1.1 前置检查（脚本，不阻断启动）

1. 备份：`mysqldump` 全库，校验 `Dump completed`；
2. 统计：`SELECT COUNT(*) FROM student WHERE class_id IS NULL` 应为 0；
3. 统计：`SELECT class_id, student_no, COUNT(*) FROM student GROUP BY 1,2 HAVING COUNT(*)>1` 应为空；
4. 教师邮箱预检见 §3.4。

#### 3.1.2 升级步骤（按序独立 DDL，非事务）

> **语义纠正（B-05）**：MySQL 8.0 的 DDL 会隐式提交，Alembic 的 `upgrade()` 不是单事务，任何一步失败都无法自动回滚。因此本迁移按「语句级原子、步骤级可重入」设计：每条 ALTER 自身原子，失败后按「失败处置」人工修复再重跑；`downgrade()` 只保证结构可逆，不保证数据无损（有损项见 §3.1.4）。

| # | DDL（单条语句） | 锁策略 | 失败处置 | 对应 downgrade |
|---|---|---|---|---|
| 1 | `ALTER TABLE student ADD COLUMN email VARCHAR(254) NULL, ADD COLUMN email_verified TINYINT NOT NULL DEFAULT 0, ADD COLUMN email_verified_at DATETIME NULL, ADD COLUMN login_alias VARCHAR(64) NULL` | `ALGORITHM=INPLACE, LOCK=NONE` | 语句原子，失败无残留；检查磁盘/元数据锁后重跑 | `DROP COLUMN` 四列 |
| 2 | `ALTER TABLE student ADD UNIQUE KEY uk_student_email (email), ADD UNIQUE KEY uk_student_login_alias (login_alias)` | `ALGORITHM=INPLACE, LOCK=NONE` | 若报重复键，先查重并置 NULL，再重跑；不要删除索引后继续 | `DROP INDEX` 两个键 |
| 3 | `ALTER TABLE student MODIFY student_no VARCHAR(32) NULL` | `ALGORITHM=INPLACE, LOCK=NONE` | 不支持 INPLACE 时降级 `ALGORITHM=COPY, LOCK=SHARED` 并安排停机窗口 | `MODIFY student_no VARCHAR(32) NOT NULL`（先补值） |
| 4 | `ALTER TABLE student MODIFY class_id BIGINT UNSIGNED NULL` | `ALGORITHM=INPLACE, LOCK=NONE` | 同上 | `MODIFY class_id ... NOT NULL`（先回填） |
| 5 | `ALTER TABLE teacher ADD COLUMN email_verified TINYINT NOT NULL DEFAULT 0, ADD COLUMN email_verified_at DATETIME NULL` | `ALGORITHM=INPLACE, LOCK=NONE` | 语句原子，重跑 | `DROP COLUMN` 两列 |
| 6 | `ALTER TABLE teacher MODIFY email VARCHAR(254) NULL`（B-06：现列 `VARCHAR(120)`，`deploy/db/schema.sql:15`） | `ALGORITHM=INPLACE, LOCK=NONE` | 120→254 均 ≤255 字节长度前缀，正常为元数据变更；不支持时降级 COPY | `MODIFY email VARCHAR(120) NULL`（先截断/清洗超长值） |
| 7 | `ALTER TABLE teacher DROP INDEX idx_teacher_email, ADD UNIQUE KEY uk_teacher_email (email)` | `ALGORITHM=INPLACE, LOCK=NONE` | 重复邮箱先按 §3.4 清洗；失败时索引变更整体回滚，重跑 | `DROP INDEX uk_teacher_email, ADD INDEX idx_teacher_email (email)` |
| 8 | 创建 `class_enrollment`（§2.1.1 全文） | 新建表，无锁表 | 表已存在则 `CREATE TABLE IF NOT EXISTS` 跳过；结构不符则人工比对 | `DROP TABLE class_enrollment` |
| 9 | 回填 `class_enrollment`（§3.1.3，按 1000 行分批） | DML 行锁，短事务 | 中断后重跑；`NOT EXISTS` 保证幂等 | 随表删除 |
| 10 | `ALTER TABLE qq_binding MODIFY class_id BIGINT UNSIGNED NULL` | `ALGORITHM=INPLACE, LOCK=NONE` | 同上 | `MODIFY class_id ... NOT NULL`（先回填） |
| 11 | 运维补录迁移审计（见下） | 普通 INSERT | 失败不影响结构，补录即可 | 追加一条 `result='rolled_back'` 记录 |

**步骤 11 审计补录（B-16）**：迁移本身没有业务主体，不写伪造的教师/学生 ID。由运维在迁移成功后手工插入 `account_audit_log`：

| 字段 | 值 |
|---|---|
| `actor_role` | `system` |
| `actor_id` | `0` |
| `target_role` | `schema` |
| `target_id` | `14`（迁移版本号整数） |
| `class_id` | `NULL` |
| `action` | `schema_migration` |
| `result` | `success` |
| `request_id` | `manual:<执行人>-<YYYYMMDDHHmm>` |

校验 SQL 结果、耗时、影响行数不写入该表（字段不足），由运维记录在迁移执行单中，随备份文件一并归档。

#### 3.1.3 回填 SQL

```sql
INSERT INTO class_enrollment
  (student_id, class_id, roster_no, status, source, joined_at, created_at, updated_at)
SELECT s.id, s.class_id, s.student_no,
       CASE WHEN s.status = 1 THEN 1 ELSE 0 END,
       'migration', s.created_at, s.created_at, s.created_at
FROM student s
WHERE s.class_id IS NOT NULL
  AND NOT EXISTS (
    SELECT 1 FROM class_enrollment e
    WHERE e.student_id = s.id AND e.class_id = s.class_id
  );
```

校验：

```sql
SELECT COUNT(*) FROM student WHERE class_id IS NOT NULL;          -- N
SELECT COUNT(*) FROM class_enrollment WHERE source = 'migration'; -- 应等于 N
SELECT COUNT(*) FROM class_enrollment e
  LEFT JOIN student s ON s.id = e.student_id
  WHERE s.id IS NULL;                                             -- 应为 0
```

#### 3.1.4 回滚（downgrade）

顺序与升级相反：

1. 删除 `class_enrollment`（**会丢失迁移后新增的入班关系**，回滚前必须导出）；
2. `qq_binding.class_id` 恢复 `NOT NULL`（存在 NULL 行时先回填或删除，回填规则见下方有损性声明）；
3. 删除 `teacher` 唯一键与新列；
4. `student.class_id` 恢复 `NOT NULL`（存在 NULL 行时回填，回填规则见下方有损性声明）；
5. `student.student_no` 恢复 `NOT NULL`（无学号学生需先补值）；
6. 删除 `student` 唯一键与新列。

> **0014 downgrade 有损性声明（B1/B2 验收修正）**：`0014` 的 downgrade **仅用于升级失败后的结构回滚，不承诺数据无损**。
>
> - 多班学生的 `student.class_id` / `qq_binding.class_id` 回填为任意一条 `status = 1` 的 enrollment（实现为 `SELECT ... WHERE student_id = ... AND status = 1 LIMIT 1`）；不保证是当前激活班，`student` 与 `qq_binding` 的回填结果也可能不一致；`class_enrollment` 删除后多班关系不可恢复；
> - 若学生在 `class_enrollment` 中**没有** `status = 1` 的记录，则上述子查询结果为 NULL（即使升级前有 legacy 值也会被覆盖为 NULL），downgrade 会在随后的 `MODIFY ... NOT NULL` 处失败；须人工补值或删除该类 `qq_binding` 行后再重跑；
> - `teacher.email` 由 `VARCHAR(254)` 回退为 `VARCHAR(120)`：超长值在严格 SQL 模式下报错、非严格模式下被截断，均不可逆；回退前须先清洗/截断并留档。
>
> 因此：**0014 downgrade 仅用于失败回滚，不承诺数据无损；多班场景禁止 downgrade 回 1:1**（回滚会丢失迁移后的多班关系）。确需回滚时先全库备份、导出 `class_enrollment` 全表，并在副本库演练（§3.5）；回滚后按业务需要人工重建 1:1 归属关系。

### 3.2 迁移 2：`0015_drop_legacy_class_columns`

#### 3.2.1 前置条件（全部满足才可执行）

| 条件 | 校验 SQL |
|---|---|
| 所有学生邮箱非空且已验证 | `SELECT COUNT(*) FROM student WHERE email IS NULL OR email_verified = 0;` → 0 |
| 所有教师邮箱非空且已验证 | `SELECT COUNT(*) FROM teacher WHERE email IS NULL OR email_verified = 0;` → 0 |
| 入班关系完整 | §3.1.3 校验通过 |
| QQ 班级上下文已切换 | §2.4.2 表中 8 行 `binding.class_id` 引用全部替换，且附五条链路验收证据：群内作业（AC-MA-82）、群内成绩（AC-MA-83）、私聊作业（AC-MA-76、AC-MA-77）、私聊成绩（AC-MA-77）、私聊问答（AC-MA-76、AC-MA-78） |
| QQ 切换指令可用 | `切换班级 <班级编号>` 写入 `qq:active_class:{openid}` 的验收通过（AC-MA-77） |
| 旧前端已下线 | 无客户端再调用 `POST /classes/join` |
| 代码不再读取 `student.class_id` | 全仓检索 `student.class_id` / `Student.class_id` 为 0 处；`current_user_info` 已改为读会话 |

#### 3.2.2 升级步骤（含外键处置，B-02）

> **设计依据**：MySQL 8.0 直接 `DROP COLUMN` 被外键引用的列会报 **ERROR 1828**（`Cannot drop column 'class_id': needed in a foreign key constraint`）。现有外键在 `deploy/db/schema.sql:112`（`fk_student_class`）与 `:175`（`fk_binding_class`），必须先删外键。

| # | DDL（单条语句） | 说明 |
|---|---|---|
| 1 | `ALTER TABLE student DROP FOREIGN KEY fk_student_class` | 先解除 `student.class_id → class.id` |
| 2 | `ALTER TABLE student DROP INDEX uk_class_student_no` | 唯一键依赖 `class_id`，先删 |
| 3 | `ALTER TABLE student DROP INDEX idx_student_class` | 外键辅助索引，先删 |
| 4 | `ALTER TABLE student DROP COLUMN class_id` | 此时无外键/索引依赖 |
| 5 | `ALTER TABLE qq_binding DROP FOREIGN KEY fk_binding_class` | 解除 `qq_binding.class_id → class.id` |
| 6 | `ALTER TABLE qq_binding DROP COLUMN class_id` | |
| 7 | `ALTER TABLE student MODIFY email VARCHAR(254) NOT NULL` | 前置：全部学生已验证邮箱 |
| 8 | `ALTER TABLE teacher MODIFY email VARCHAR(254) NOT NULL` | 前置：全部教师已验证邮箱 |

锁策略：步骤 1/2/3/5 为元数据操作，`ALGORITHM=INPLACE, LOCK=NONE`；步骤 4/6 删除列在 MySQL 8.0 为 INSTANT/INPLACE，若版本不支持则 `ALGORITHM=COPY, LOCK=SHARED` 并安排停机；步骤 7/8 为 NULL→NOT NULL，需全表校验，使用 `ALGORITHM=INPLACE, LOCK=SHARED`。

`student.student_no` **本迁移不删除**，保留为兼容影子列；待确认无读取后再单独立项删除（列入第 11 章遗留）。

#### 3.2.3 回滚（对称重建外键）

1. `ALTER TABLE student ADD COLUMN class_id BIGINT UNSIGNED NULL`；
2. `ALTER TABLE student ADD INDEX idx_student_class (class_id)`；
3. `ALTER TABLE student ADD CONSTRAINT fk_student_class FOREIGN KEY (class_id) REFERENCES class(id) ON DELETE CASCADE`；
4. `ALTER TABLE qq_binding ADD COLUMN class_id BIGINT UNSIGNED NULL`；
5. `ALTER TABLE qq_binding ADD CONSTRAINT fk_binding_class FOREIGN KEY (class_id) REFERENCES class(id) ON DELETE CASCADE`；
6. 按 enrollment 回填两表 `class_id`：仅当学生只有一条 active enrollment 时可精确恢复，多班学生留 NULL；
7. 恢复 `uk_class_student_no (class_id, student_no)`（NULL 组合不冲突）；
8. `student.email` / `teacher.email` 改回可空。

> 回滚顺序必须先建列、再建索引、最后建外键；外键名必须与 `schema.sql` 完全一致，否则后续 `alembic downgrade` 与人工脚本会命名漂移。
>
> 多班学生在迁移 2 后**无法无损回到 1:1 模型**，这是本方案唯一的不可逆点。必须在演示库先演练并留存导出。

### 3.3 双写兼容规则（迁移 1 → 迁移 2 之间）

兼容窗口内，任何仍写 `student.class_id` 的旧代码路径必须同时 upsert `class_enrollment`，否则两边数据漂移。已知路径：

| 路径 | 现状 | 兼容期动作 |
|---|---|---|
| `class_service.join_class` | 创建 `Student(class_id=...)` | 同时插入 enrollment，`source='invite_code'` |
| `class_service.set_student_status` | 改 `student.status` | 改为改 enrollment.status；账号级停用另设入口（M-A 不开放） |
| `class_service.archive_class` | 批量递增 `auth_version` | 取消批量递增，改请求级检查（§7） |

### 3.4 教师邮箱预检

```sql
-- 重复（忽略大小写）
SELECT LOWER(email), COUNT(*) FROM teacher
WHERE email IS NOT NULL AND email <> ''
GROUP BY LOWER(email) HAVING COUNT(*) > 1;

-- 非法格式（需人工复核）
SELECT id, email FROM teacher
WHERE email IS NOT NULL AND email <> ''
  AND email NOT REGEXP '^[A-Za-z0-9.!#$%&''*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(\\.[A-Za-z0-9-]+)+$';

-- 与 account 相同但未验证
SELECT id FROM teacher WHERE LOWER(account) = LOWER(email);
```

处置：重复邮箱保留最早注册者，其余置 NULL 并强制下次登录绑定；非法值置 NULL。所有处置写 `account_audit_log`。

### 3.5 演示库验证步骤

```bash
# 1. 备份
mysqldump -h <host> -u <user> -p <db> > backup_before_ma.sql

# 2. 迁移
cd backend && alembic upgrade head

# 3. 结构核对
mysql -h <host> -u <user> -p <db> -e "SHOW CREATE TABLE class_enrollment\\G"
mysql -h <host> -u <user> -p <db> -e "SHOW CREATE TABLE student\\G"

# 4. 数据核对（§3.1.3 三条 SQL）

# 5. 回滚演练（在副本库执行）
mysqldump ... > copy.sql && mysql ... copy < copy.sql
alembic downgrade -1
alembic upgrade head
```

> 禁止在演示主库直接演练 downgrade；必须在副本库完成一次再操作主库。演练只验证结构可逆，不得以「演练成功」推断数据无损；0014 downgrade 的有损性见 §3.1.4。

**迁移前强制闸门（A-U2，两项 UNVERIFIABLE 不得静默跳过）**：

| 闸门 | 动作 | 通过标准 | 记录 |
|---|---|---|---|
| 闸门 1：教师邮箱存量 | 在目标库执行 §3.4 三条 SQL | 重复/非法/未验证清单全部处置完毕 | 处置前后计数、处置人、时间写入迁移执行单 |
| 闸门 2：历史时间口径 | 抽取 `student`/`paper`/`attempt`/`bot_notice` 各 20 行 `created_at`，与部署时区、审计日志、文件时间比对 | 确认全部为 `Asia/Shanghai` naive 写入；若发现混入 UTC，暂停迁移并上报 | 抽样 SQL、样本数、结论写入迁移执行单 |

> 两项闸门未通过，不得执行 `0014`；`0015` 另需通过 §3.2.1 全部条件。

---

## 4. 接口契约

### 4.1 通用约定

- 前缀 `/api/v1`；响应体、分页、错误码沿用总册 §3.1。
- 所有写接口要求 `Content-Type: application/json`；验证码 SVG 为 JSON 字符串字段。
- 「鉴权」列：`公开` = 无需登录；`登录` = 任意已登录主体；`学生` = `require_student`；`教师` = `require_teacher`。
- 新增错误码见附录 A；未列出的错误码沿用 `backend/app/exceptions.py`。
- 所有接口的 `request_id` 由中间件注入，接口层不重复生成。
- **新增时间字段格式（B-11）**：`expires_at`、`joined_at`、`left_at`、`email_verified_at`、`due_at_utc` 一律按总册 §3.2.1 输出 ISO 8601 带 `Z` 的 UTC 字符串（如 `2026-11-25T04:30:00Z`）；数据库仍按 S1 阶段以 `Asia/Shanghai` naive 存储，序列化时补时区后转 UTC。存量字段（如 `created_at`）继续沿用 `YYYY-MM-DD HH:mm:ss`，不在此次批量改造。

### 4.2 SVG 验证码

#### API-MA-01 `GET /auth/captcha`

| 项 | 内容 |
|---|---|
| 鉴权 | 公开 |
| 限流键 | `rate:captcha:ip:{ip}`，`RATE_LIMIT_CAPTCHA`（建议 30/60s） |
| 请求 | 无 |
| 响应 | `{ "captcha_id": "uuid4", "svg": "<svg ...>...</svg>", "expires_in": 300 }` |
| 错误 | `42901` 限流 |

说明：

- `svg` 为完整 SVG 字符串，前端用 `v-html` 前必须经 DOMPurify 白名单过滤（仅允许 `svg/path/line/text/g` 及安全属性）；
- `captcha_id` 一次性，验证成功或超过 3 次失败即删除；
- 验证码答案不入日志、不返回客户端。

#### 校验语义

**不提供独立校验接口**。校验内嵌在消费方（登录、注册、发送邮箱验证码、重置密码、换绑邮箱、改密）中，入参统一为 `captcha_id` + `captcha_code`。理由：独立校验接口会成为枚举 oracle，且需要额外的一次性票据传递。

失败返回：

| 场景 | 错误码 | HTTP |
|---|---|---|
| `captcha_id` 不存在/已过期/已使用 | `40002 CAPTCHA_INVALID` | 400 |
| 答案不匹配 | `40002 CAPTCHA_INVALID` | 400 |
| 缺失字段 | `40001 VALIDATION_ERROR` | 422 |

### 4.3 邮箱验证码

#### API-MA-02 `POST /auth/email-code`

| 项 | 内容 |
|---|---|
| 鉴权 | 公开 |
| 限流 | ① 同邮箱冷却 60s：`email:cooldown:{purpose}:{sha256(email)}`；② 同邮箱小时配额 5 条：`email:quota:{sha256(email)}`；③ 同 IP：`rate:emailcode:ip:{ip}`，`RATE_LIMIT_EMAIL_CODE`（建议 20/3600s） |
| 请求 | `{ "email": "...", "purpose": "register_student", "captcha_id": "...", "captcha_code": "..." }` |
| `purpose` 枚举 | `register_student` / `register_teacher` / `reset_password` / `bind_legacy` / `rebind_email` / `change_password` / `export_data` |
| 响应 | `{ "expires_in": 600, "cooldown_seconds": 60 }` |
| 错误 | `40002` 验证码错误；`42902 EMAIL_CODE_COOLDOWN`；`42903 EMAIL_CODE_QUOTA`；`42901` IP 限流；`50302 EMAIL_SEND_FAILED`；`40914 EMAIL_EXISTS`（仅 `register_*`）；`40401`（仅 `reset_password` 内部判断，对外不暴露） |

行为规则：

1. `register_student` / `register_teacher`：邮箱已存在（含另一角色表）→ `40914`；
2. `reset_password` / `bind_legacy` / `rebind_email` / `change_password` / `export_data`：**不暴露邮箱是否存在**，统一返回 `200` 与通用文案；不存在时静默跳过发送（仍消耗冷却与配额，防止探测）；
3. 发送失败（SMTP 异常）→ `50302`，本次不计入小时配额，冷却保留（防止重试风暴）；
4. 验证码 6 位数字，`secrets` 生成，存 Redis 为 HMAC 摘要，TTL 600 秒；
5. 同一 `purpose` 重新发送会覆盖旧码（旧码立即失效）。

#### 校验语义

同 SVG：不提供独立校验接口，校验内嵌在注册/重置/绑定/改密接口中，入参 `email` + `email_code`。成功即焚（GETDEL）。

失败返回：

| 场景 | 错误码 | HTTP |
|---|---|---|
| 码不存在/过期/已使用 | `40003 EMAIL_CODE_INVALID` | 400 |
| 码不匹配（含超过 5 次尝试） | `40003 EMAIL_CODE_INVALID` | 400 |
| `purpose` 不匹配 | `40003 EMAIL_CODE_INVALID` | 400 |

### 4.4 学生注册

#### API-MA-03 `POST /auth/student/register`

| 项 | 内容 |
|---|---|
| 鉴权 | 公开 |
| 限流 | `rate:login:{ip}`（沿用现有登录限流，避免新增维度） |
| 请求 | `{ "email", "password", "name", "captcha_id", "captcha_code", "email_code" }` |
| 校验 | 邮箱格式 + ≤254；密码 8–32 且含字母数字；姓名 1–50；跨角色邮箱查重 |
| 响应 | `{ "token", "user": { "id", "role": "student", "email", "name", "must_change_password": false }, "must_bind_email": false }` |
| 错误 | `40002`、`40003`、`40914 EMAIL_EXISTS`、`40001` |

说明：

- 注册**不要求邀请码、不创建班级关系**；注册后进入空状态页；
- 注册成功即签发会话，`class_id = NULL`；
- 不自动登录到任何班级；前端跳转 `/student` 显示空状态。

### 4.4.1 教师注册

#### API-MA-06 `POST /auth/teacher/register`（改造）

| 项 | 内容 |
|---|---|
| 鉴权 | 公开 |
| 限流 | `rate:login:{ip}`（沿用现有注册限流） |
| 请求 | `{ "email", "name", "password", "captcha_id", "captcha_code", "email_code" }` |
| 校验 | 邮箱格式 + ≤254；密码 8–32 且含字母数字；姓名 1–50；跨角色邮箱查重 |
| 响应 | `{ "token", "user": { "id", "role": "teacher", "email", "name", "account" }, "must_bind_email": false }` |
| 错误 | `40002`、`40003`、`40914 EMAIL_EXISTS`、`40904 ACCOUNT_EXISTS`、`40001` |

规则：

- 新流程：`account` 由服务端自动生成并等于邮箱（小写），不接受客户端传入；
- `email_verified = 1`（邮箱码已验证），`email_verified_at = now`；
- 教师注册成功后不自动创建班级，跳转教师工作台空状态；
- 存量兼容：仅当请求完全没有 `captcha_id`/`email_code` 且带 `account` 时，走历史教师账号注册路径（邮箱可空、不验证）；该路径只服务教师，不得复制到学生侧，也不构成登录协议分支。

### 4.5 登录

#### API-MA-04 `POST /auth/login`（统一邮箱登录）

唯一请求体（`extra="forbid"`，多余字段一律拒绝）：

```json
{
  "email": "user@example.com",
  "password": "********",
  "captcha_id": "uuid",
  "captcha_code": "AB3D"
}
```

| 项 | 内容 |
|---|---|
| 鉴权 | 公开 |
| 限流 | IP：`rate:login:{ip}`；同邮箱失败计数：`login:fail:{email}`，超阈值 → `42901` |
| 响应 | `{ "token", "role": "student" \| "teacher", "must_change_password", "must_bind_email", "user": { ... } }` |
| 错误 | `40002` 验证码错误；`40001` 缺字段或携带已废弃字段；`40103` 账号或密码错误（含未知邮箱、账号停用）；`42901` 失败次数超限 |

规则：

1. **不接受 `role`**（D-ITER-21）：角色完全由服务端判定，客户端传 `role` 视为多余字段 → 422、`code=40001`；
2. 角色判定：邮箱 `strip().lower()` 后按 `teacher` → `student` 顺序唯一命中（DQ-01 保证全局唯一）；两表均未命中时执行一次等价密码哈希消耗并记失败，统一返回 `40103`，不得暴露"该邮箱不存在/属于哪类角色"；
3. **班级码登录已移除**：`class_code` + `student_no`、`account` 等旧字段一律 `40001`；`POST /auth/student/login` 已删除 → 404；不得保留隐藏回退分支；
4. 账号停用（`status != 1`）在登录阶段同样返回 `40103`，防止枚举；已建立会话的停用主体由 `get_current_user` 返回 `40304`；
5. `must_bind_email = true` 的条件：主体 `email_verified = 0`（含邮箱已填但未验证、教师旧账号）；仍签发 token，但除 G2 白名单外一律返回 `40306`（§7.3）；
6. 学生登录成功：若存在 active enrollment，取最早加入的 active 班级写入会话 `class_id`；无班级则 `class_id = NULL`，前端进入空状态/班级选择；`email IS NULL` 的存量学生无法命中主体，只能走批量绑定专项（§9.2）；
7. 登录成功更新 `last_login_at`；学生按现有规则应用登录成长值；失败计数键统一为 `login:fail:{email}`，成功后清除。

#### API-MA-21 `POST /auth/teacher/login`（教师专用旧账号入口）

| 项 | 内容 |
|---|---|
| 鉴权 | 公开 |
| 限流 | IP：`rate:login:{ip}`；同账号失败计数：`login:fail:{account}`，超阈值 → `42901` |
| 请求 | `{ "account": "...", "password": "..." }`，`account` 仅匹配 `teacher.account` |
| 响应 | 与 API-MA-04 同构，`role` 恒为 `"teacher"` |
| 错误 | `40001`、`40103`、`42901` |

规则：

- 仅服务 `account` 与邮箱不一致的存量教师；前端不得在学生登录页暴露该入口，也不得按邮箱前缀/域名猜测角色后自动切换；
- 学生主体即使构造 `account` 相同也不得命中；未命中与密码错误统一 `40103`；
- 该入口不接收图形验证码（历史教师账号协议），依赖 IP 限流 + 失败锁定；绑定邮箱后应引导改用 API-MA-04；
- 不得新增任何学生等价的 `account`/班级码入口。

### 4.6 密码重置

#### API-MA-05 `POST /auth/password/reset`

| 项 | 内容 |
|---|---|
| 鉴权 | 公开 |
| 限流 | `rate:login:{ip}`；邮箱维度冷却与配额同 §4.3 |
| 请求 | `{ "email", "new_password", "captcha_id", "captcha_code", "email_code" }` |
| 响应 | `{ "reset": true }` |
| 错误 | `40002`、`40003`、`40001`、`42902`、`42903`、`50302` |

规则：

- 邮箱不存在时返回 `{ "reset": true }`（防枚举），内部不执行任何写操作；
- 成功后 `auth_version + 1`，该主体所有旧会话立即失效；
- 重置后不自动登录，前端跳登录页；
- 旧账号（无邮箱）不能自助重置，前端提示「请联系老师重置」；教师可通过原有班级管理入口重置学生密码（保持现状）。

### 4.7 邮箱绑定与换绑

#### API-MA-07 `POST /auth/email/bind`

| 项 | 内容 |
|---|---|
| 鉴权 | 登录（`must_bind_email = true` 时也可访问） |
| 限流 | `email:cooldown:{purpose}:{sha256(email)}`、`email:quota:{sha256(email)}` |
| 请求 | `{ "email", "password", "captcha_id", "captcha_code", "email_code" }` |
| 响应 | `{ "user": { ... }, "must_bind_email": false }` |
| 错误 | `40002`、`40003`、`40103`（当前密码错误）、`40914 EMAIL_EXISTS`（区分 `reason`）、`40001` |

规则：

- 仅用于存量账号升级；`password` 为当前登录密码，防止会话被盗后绑定攻击者邮箱；
- 成功后 `email_verified = 1`、`email_verified_at = now`，若该学生有 legacy `class_id` 且无 enrollment，补建 enrollment（`source='migration'`）；
- 不递增 `auth_version`，当前会话继续有效；前端刷新 `/auth/me` 解除拦截；
- **已绑定账号再调本接口（B-15）**：返回 `40914`，`message = "该账号已绑定邮箱，请使用换绑邮箱"`，`data = {"reason": "already_bound"}`；前端据此跳 `/account/bind-email` 的换绑模式；
- 目标邮箱已被他人占用：同样返回 `40914`，`message = "该邮箱已被注册"`，`data = {"reason": "email_taken"}`；不复用同一文案，避免用户误判；
- 两种 `reason` 共用错误码，不新增枚举，附录 A 登记说明。

#### API-MA-08 `POST /auth/email/rebind`

| 项 | 内容 |
|---|---|
| 鉴权 | 学生 / 教师 |
| 限流 | 同 §4.3 |
| 请求 | `{ "new_email", "password", "captcha_id", "captcha_code", "email_code" }` |
| 响应 | `{ "email": "n***@example.com", "email_verified": true, "token": "<新 token>" }` |
| 错误 | `40002`、`40003`、`40103`、`40914`、`40001` |

规则：

- 必须验证当前密码 + 新邮箱验证码；不允许仅凭登录态换绑；
- 换绑成功后 `auth_version + 1`（踢掉其他设备），同时重新签发 token 并在响应体返回，当前设备用新 token 续期；旧 token 立即失效；
- **响应不返回完整邮箱（遵循总册红线）**：`email` 字段仅返回掩码，掩码规则同 §4.13（本地部分保留首字符，其余 `***`）；前端如需展示完整值，只能取自用户本次输入；AC-MA-61 同口径；
- 可选：向旧邮箱发送变更通知（非必需，未冻结，不做）。

### 4.8 改密（敏感操作追加邮箱验证码）

#### API-MA-09 `POST /auth/password/change`（改造）

| 项 | 内容 |
|---|---|
| 鉴权 | 登录 |
| 请求 | `{ "current_password", "new_password", "email_code" }` |
| 响应 | `{ "changed": true }` |
| 错误 | `40003`、`40103`、`40001` |

规则：

- **已绑定邮箱账号**（`email` 非空且 `email_verified = 1`）：必须校验 `email_code`（D-ITER-06 敏感操作）；缺失返回 `40001`，错误/过期返回 `40003 EMAIL_CODE_INVALID`；
- **未绑定邮箱账号**（`email IS NULL OR email_verified = 0`）：不要求 `email_code`（无法收码，否则死锁），仅校验当前密码 `current_password`；改密成功后仍需完成邮箱绑定才能使用业务接口；
- 上述判定与 §7.2 G2 白名单放行 `/auth/password/change` 的语义一致：G2 不拦截本接口，接口内部按账号是否完成邮箱验证决定是否要求邮箱码（避免与 `must_change_password` 互相锁死）；
- 成功后 `auth_version + 1`，旧 token 全部失效（沿用现状 `password_service.change_password`）。

### 4.9 入班（邀请码）

#### API-MA-12 `POST /me/enrollments`

| 项 | 内容 |
|---|---|
| 鉴权 | 学生 |
| 限流 | `rate:join:{ip}` 保留；新增学生维度 `rate:enroll:{student_id}`（建议 10/3600s），缓解 TD-06 的 NAT 问题 |
| 请求 | `{ "invite_code", "roster_no": "可选" }` |
| 响应 | `{ "enrollment": { "id", "class_id", "class_code", "class_name", "roster_no", "status" }, "activated": bool, "already": bool }` |
| 错误 | `40902 INVITE_INVALID`、`40305 CLASS_ARCHIVED`、`40901 STUDENT_NO_EXISTS`、`40001` |

规则：

1. 邀请码校验沿用 `class_service.join_class` 的规则（存在、未过期、班级活跃）；
2. **幂等**：已存在 active enrollment → 返回 `already = true`，不改数据；
3. 已存在 inactive enrollment → 重新激活（`status=1`、`left_at=NULL`、`joined_at=now`），`source` 更新为 `invite_code`；
4. 首次入班且当前无激活班级 → 自动激活（同步更新当前会话 Redis 的 `class_id`），`activated = true`；
5. 已有激活班级 → 不自动切换，`activated = false`，前端提示可去切换器；
6. `roster_no` 冲突返回 `40901`；未传则存 NULL。

### 4.10 入班（扫码）

#### API-MA-16 `GET /classes/{class_id}/enroll-token`

| 项 | 内容 |
|---|---|
| 鉴权 | 教师，`require_owned_class` + `require_active_class` |
| 限流 | `rate:enroll_token:{teacher_id}`（建议 30/60s） |
| 响应 | `{ "token", "expires_at", "join_url": "https://<公网域名>/join/scan?token=...", "qr_svg": "<svg ...>...</svg>" }` |
| 错误 | `40401`、`40302`、`40305` |

令牌结构：

```
token = base64url(payload_json) + "." + base64url(HMAC_SHA256(key, payload_b64))
payload = {"v":1, "class_id": int, "invite_id": int, "iat": int, "exp": int, "nonce": str}
key = HMAC_SHA256(settings.secret_key, "enroll-token:v1")
```

规则：

- `exp = iat + 600`（D-ITER-12）；
- `invite_id` 为当前有效邀请码 ID；邀请码重置或失效后旧令牌立即作废；
- **当前有效邀请码选取规则（B-19）**：`WHERE class_id=? AND status=1 AND (expires_at IS NULL OR expires_at > now) ORDER BY id DESC LIMIT 1`；`reset_invite_code` 已在同事务把旧行置 `status=0` 再插新行（`backend/app/services/class_service.py:164-203`），因此正常情况至多一条有效行；若历史数据出现多条，取 `id` 最大者，并在审计中记录 `invite_multi_active` 告警；
- **`nonce` 语义（B-18）**：仅用于日志追踪/排障，不参与防重放；防重放依赖 `exp`、`invite_id` 实时校验与学生维度幂等，不得在文档或实现中宣称 nonce 防重放；
- 令牌不落库、不入日志；服务端校验签名、`exp`、`class.status`、`invite_id` 是否仍为当前有效邀请码；
- `qr_svg` 由后端生成（§6.5），内容为 `join_url` 的二维码；前端不得自行拼接或改写二维码内容。

#### API-MA-13 `POST /me/enrollments/qr`

| 项 | 内容 |
|---|---|
| 鉴权 | 学生 |
| 限流 | `rate:enroll:{student_id}` |
| 请求 | `{ "token": "...", "confirm": true }` |
| 响应 | 同 §4.9 |
| 错误 | `40917 QR_TOKEN_INVALID`、`40305`、`40901`、`40001`（`confirm != true`） |

规则：

- `confirm` 必须为 `true`，前端先展示「加入 XX 班？」确认层；
- 幂等与激活规则同 §4.9；
- 同一令牌可重复扫描（D-ITER-12），但同一学生重复提交只返回 `already = true`；
- 令牌过期返回 `40917`，前端提示「二维码已过期，请让老师刷新」。

### 4.11 班级列表与切换

#### API-MA-10 `GET /me/classes`

| 项 | 内容 |
|---|---|
| 鉴权 | 学生 |
| 请求 | `?include_inactive=false` |
| 响应 | `{ "list": [ { "enrollment_id", "class_id", "class_code", "class_name", "course_name", "roster_no", "status", "is_active" } ] }` |
| 错误 | 无（空列表合法） |

`is_active` 由会话中的激活班级计算，不以数据库字段存储。

#### API-MA-11 `POST /me/classes/{class_id}/activate`

| 项 | 内容 |
|---|---|
| 鉴权 | 学生 |
| 限流 | `rate:activate:{student_id}`（建议 30/60s） |
| 请求 | 无 |
| 响应 | `{ "user": { ...CurrentUserInfo }, "class": { ... } }` |
| 错误 | `40916 ENROLLMENT_INVALID`（未入班/已退班）、`40305 CLASS_ARCHIVED`、`40401` |

规则：

1. 校验 `class_enrollment(student_id, class_id, status=1)` 存在；
2. 校验 `class.status = 1`；
3. 更新 Redis 会话 JSON 的 `class_id`，使用 `SET ... KEEPTTL` 保持会话剩余寿命；**不重新签发 JWT**（`get_current_user` 以 Redis 会话为准，`backend/app/deps.py:95-102`）；
4. 返回最新的 `current_user_info`，前端刷新用户状态。

### 4.12 退班与移出

#### API-MA-14 `DELETE /me/enrollments/{enrollment_id}`

| 项 | 内容 |
|---|---|
| 鉴权 | 学生 |
| 请求 | 无 |
| 响应 | `{ "left": true, "active_class_id": int \| null }` |
| 错误 | `40401`（非本人）、`40916` |

规则：

- 置 `status=0`、`left_at=now`，**不删除任何学习数据**（D-ITER-12）；
- 若退出的正是当前激活班级：优先切换到该生另一个 active enrollment；没有则 `class_id` 置 NULL，前端进入空状态；
- 不递增 `auth_version`；请求级 enrollment 校验会立即阻断后续访问（§7.2）。

#### API-MA-17 `PUT /classes/{class_id}/students/{student_id}/status`（改造）

| 项 | 内容 |
|---|---|
| 鉴权 | 教师，`require_active_class` |
| 请求 | `{ "status": 0 \| 1 }` |
| 响应 | `{ "student_id", "status", "changed" }` |
| 错误 | `40302`、`40305`、`40401` |

语义变更：

- M-A 前：修改 `student.status`（账号级停用），并递增 `auth_version`；
- M-A 后：修改 `class_enrollment.status`（班级关系停用），不递增 `auth_version`；
- 账号级停用不再通过该接口暴露；如需保留，另开教师后台接口并单独审计（本册不做）。

#### API-MA-19 `DELETE /classes/{class_id}/students/{student_id}`

| 项 | 内容 |
|---|---|
| 鉴权 | 教师，`require_active_class` |
| 响应 | `{ "removed": true }` |
| 错误 | `40302`、`40305`、`40401` |

规则：置 enrollment `status=0`、`left_at=now`；写 `account_audit_log`（`action="enrollment_remove"`）；不删学生主体、不删学习数据。

#### API-MA-18 `GET /classes/{class_id}/students`（改造）

- 查询改为 `class_enrollment JOIN student`，默认 `enrollment.status=1`；
- 返回字段 `student_no` 取 `enrollment.roster_no`（可能为 NULL），新增 `enrollment_id`、`joined_at`；
- `qq_bound` 改为按 `student_id` 查全局 binding（去班级化后语义不变）；
- 分页与排序：`roster_no` 升序，NULL 排最后（`ORDER BY roster_no IS NULL, roster_no, student.id`）。

### 4.13 当前用户信息

#### API-MA-15 `GET /auth/me`（改造）

新增字段：

```json
{
  "id": 1,
  "role": "student",
  "name": "张三",
  "email": "u***@example.com",
  "email_verified": true,
  "must_bind_email": false,
  "must_change_password": false,
  "class_id": 3,
  "class_code": "C2026001",
  "class_name": "高一(3)班",
  "student_no": "20260001",
  "classes_count": 2,
  "level": 1,
  "xp_total": 0,
  "qq_bound": false
}
```

规则：

- `email` 做掩码返回（本地部分保留首字符，其余 `***`），不返回完整邮箱；
- `class_id` 为激活班级，可空；`class_code` / `class_name` 来自激活班级；
- `student_no` 取当前激活班级的 `roster_no`，可空；
- `classes_count` 为 active enrollment 数量；
- 教师响应增加 `email`（掩码）、`email_verified`、`must_bind_email`。

### 4.14 兼容接口

#### API-MA-20 `POST /classes/join`（保留，标记 deprecated）

- 保持现有匿名入班行为（邀请码 + 学号 + 姓名 + 密码），用于兼容窗口内旧前端/演示脚本；
- 内部改为双写：创建 `Student(class_id, student_no)` + `class_enrollment(source='invite_code')`；
- 返回体增加 `must_bind_email: true`；
- 迁移 2 完成后删除；前端在 M-A 即下线该入口。

### 4.15 接口清单汇总

| 编号 | 方法 | 路径 | 鉴权 | 新增/改造 |
|---|---|---|---|---|
| API-MA-01 | GET | `/auth/captcha` | 公开 | 新增 |
| API-MA-02 | POST | `/auth/email-code` | 公开 | 新增 |
| API-MA-03 | POST | `/auth/student/register` | 公开 | 新增 |
| API-MA-04 | POST | `/auth/login` | 公开 | 改造 |
| API-MA-05 | POST | `/auth/password/reset` | 公开 | 新增 |
| API-MA-06 | POST | `/auth/teacher/register` | 公开 | 改造 |
| API-MA-07 | POST | `/auth/email/bind` | 登录 | 新增 |
| API-MA-08 | POST | `/auth/email/rebind` | 登录 | 新增 |
| API-MA-09 | POST | `/auth/password/change` | 登录 | 改造 |
| API-MA-10 | GET | `/me/classes` | 学生 | 新增 |
| API-MA-11 | POST | `/me/classes/{class_id}/activate` | 学生 | 新增 |
| API-MA-12 | POST | `/me/enrollments` | 学生 | 新增 |
| API-MA-13 | POST | `/me/enrollments/qr` | 学生 | 新增 |
| API-MA-14 | DELETE | `/me/enrollments/{enrollment_id}` | 学生 | 新增 |
| API-MA-15 | GET | `/auth/me` | 登录 | 改造 |
| API-MA-16 | GET | `/classes/{class_id}/enroll-token` | 教师 | 新增 |
| API-MA-17 | PUT | `/classes/{class_id}/students/{student_id}/status` | 教师 | 改造 |
| API-MA-18 | GET | `/classes/{class_id}/students` | 教师 | 改造 |
| API-MA-19 | DELETE | `/classes/{class_id}/students/{student_id}` | 教师 | 新增 |
| API-MA-20 | POST | `/classes/join` | 公开 | 保留（deprecated） |
| API-MA-21 | POST | `/auth/teacher/login` | 公开 | 新增（教师专用旧账号入口） |

合计：**21 个接口**（新增 14、改造 6、保留 1）。

### 4.16 试卷截止时间校验（并入 M-A，B-08）

> 背景：现状 `due_at` 仅为裸 `datetime`，创建/编辑/发布三处均无业务校验（`backend/app/schemas/paper.py:28,60`；`backend/app/services/paper_service.py:159,232-233,392-427`）。指挥官 2026-11-25 拍板并入 M-A。

#### 4.16.1 规则

| # | 规则 | 落点 |
|---|---|---|
| R1 | `due_at` 若提供，必须 `>= now + 10 分钟` | Pydantic validator + service 双重校验 |
| R2 | 创建时按 R1 校验 | `paper_service.create_paper` |
| R3 | 编辑时按 R1 校验；若该试卷已存在任意学生作答，新 `due_at` 只允许晚于或等于旧值，禁止提前或清空 | `paper_service.update_paper` |
| R4 | 发布时再次校验；`due_at` 为空允许发布（无截止），非空必须满足 R1 | `paper_service.publish_paper` |
| R5 | 已发布试卷仍禁止编辑（现有 `PAPER_PUBLISHED_FORBIDDEN` 不变）；撤回为 `closed` 后编辑按 R3 | 现状保持 |
| R6 | 校验与存储沿用 naive 口径（总册 §3.2 S1 阶段），比较基准为 `now_naive()`；不做 UTC 物理切换 | `app.utils.time` |
| R7 | 试卷响应在现有 `due_at` 外新增 `due_at_utc`（ISO 8601 带 `Z`），供前端统一本地化 | `_paper_item` |

#### 4.16.2 实现要点

- `PaperCreateRequest` / `PaperUpdateRequest` 增加 `field_validator("due_at")`，用 `now_naive() + timedelta(minutes=settings.due_at_min_buffer_minutes)` 比较；
- validator 只做快速失败；service 层必须再校验一次，防止绕过 schema（例如内部调用、批量脚本）；
- R3 的「已有作答」判定：`db.query(Attempt.id).filter(Attempt.paper_id == paper.id).first() is not None`；
- R3 的「只许延后」判定：`new_due_at is None` → 拒绝；`new_due_at < paper.due_at` → 拒绝；`paper.due_at is None` 时允许首次设置；
- 失败统一 `40004 DUE_AT_INVALID`，`data.reason` 区分 `past` / `buffer` / `shrink_after_attempts`；
- `due_at_utc` 计算：naive 值按 `settings.timezone` 补 tzinfo 后 `astimezone(timezone.utc).isoformat().replace("+00:00","Z")`；
- 前端编辑页展示本地时间，提交前做一次同样规则的前端提示，但**后端仍是唯一强制点**。

#### 4.16.3 影响接口

`POST /classes/{class_id}/papers`（创建）、`PATCH /papers/{paper_id}`（编辑）、`POST /papers/{paper_id}/publish`（发布）以及所有返回试卷的查询接口（新增 `due_at_utc`）。

---

## 5. 服务设计

### 5.1 模块划分

| 模块 | 文件（建议） | 职责 | 不负责 |
|---|---|---|---|
| `captcha_service` | `backend/app/services/captcha_service.py` | SVG 生成、Redis 存储、一次性校验 | 邮件、限流策略配置 |
| `mail_service` | `backend/app/services/mail_service.py` | SMTP 465 SSL 发信、脱敏日志、失败映射 | 验证码生成与存储 |
| `email_code_service` | `backend/app/services/email_code_service.py` | 6 位码生成、冷却/配额、一次性校验 | SMTP 连接细节 |
| `enrollment_service` | `backend/app/services/enrollment_service.py` | 入班、激活、退班、移出、列表、QQ 班级解析 | 班级 CRUD、教师权限 |
| `qr_token_service` | `backend/app/services/qr_token_service.py` | 签名令牌签发/校验；当前有效邀请码选取 | 入班业务规则、二维码 SVG 渲染 |
| `auth_service`（改造） | `backend/app/services/auth_service.py` | 邮箱注册/登录、绑定、换绑、当前用户 | 验证码实现细节 |
| `class_service`（改造） | `backend/app/services/class_service.py` | 兼容入班双写、学生列表、状态语义 | 邮箱逻辑 |

### 5.2 `captcha_service`

```python
issue() -> CaptchaIssue          # {captcha_id, svg, expires_in}
verify(captcha_id: str, code: str) -> None  # 失败抛 40002
```

- 字符集：`ABCDEFGHJKLMNPQRSTUVWXYZ23456789`（排除 O/0/I/1，与 `code_service._CODE_ALPHABET` 一致，`backend/app/services/code_service.py`）；
- 长度 4；`secrets.choice` 生成；
- SVG 规格：`viewBox="0 0 120 40"`，4 个 `<text>` 各自随机 `rotate(-18..18)` 与 `translate`，2 条随机折线 + 1 条直线噪声，`fill` 在深色系内随机；不引入外部字体与图片；
- Redis：`captcha:{uuid}` → JSON `{"answer_hash": "...", "attempts": 0}`，TTL 300 秒；
- 校验：`GETDEL` 原子取出；答案存 HMAC-SHA256(答案, `secret_key + ":captcha"`)，比较用 `hmac.compare_digest`；不匹配则 `attempts+1` 回写（TTL 保留），≥3 次直接删除；
- 禁止：答案写日志、答案进响应、把 `captcha_id` 当会话凭证。

### 5.3 `mail_service`

```python
send_verification_code(to_email: str, code: str, purpose: str) -> None
```

- 配置项（新增到 `Settings`）：`EMAIL_SMTP_USER`、`EMAIL_SMTP_PASSWORD`、`EMAIL_SMTP_HOST`（默认 `smtp.qq.com`）、`EMAIL_SMTP_PORT`（默认 465）、`EMAIL_SMTP_FROM_NAME`、`EMAIL_SEND_TIMEOUT_SECONDS`（默认 10）；
- 连接：`smtplib.SMTP_SSL(host, port, timeout=...)`，每次发送建立连接，发送后 `quit()`；不使用连接池（M-A 量级低，避免长连接状态问题）；
- 邮件内容：纯文本 + 简单 HTML 二选一，正文只含 6 位码、用途、有效期 10 分钟；**不含任何账号、姓名、令牌**；
- 失败映射：`smtplib.SMTPException` / `OSError` / `TimeoutError` → `50302 EMAIL_SEND_FAILED`；
- 日志：只记录 `purpose`、脱敏邮箱（`a***@domain`）、异常类型；**禁止记录验证码、SMTP 用户名/密码/授权码、完整邮件正文**；
- 配置缺失：启动时 `logger.warning`，发送时直接 `50302`（fail closed），不允许「假装发送成功」。

### 5.4 `email_code_service`

```python
send(email: str, purpose: str) -> None          # 含冷却/配额
verify(email: str, purpose: str, code: str) -> None  # 失败抛 40003
```

Redis 键（全部经 `cache_keys.py` 工厂）：

| 键 | 类型 | TTL | 值 |
|---|---|---|---|
| `email:code:{purpose}:{sha256(email)}` | STRING | 600s | `{"code_hash": "...", "attempts": 0}` |
| `email:cooldown:{purpose}:{sha256(email)}` | STRING | 60s | `"1"` |
| `email:quota:{sha256(email)}` | ZSET | 3600s | 每次发送一个 member |

规则：

- 码为 6 位数字，`secrets.randbelow(1_000_000)` 左侧补零；
- 存 HMAC-SHA256(code, `secret_key + ":email-code"`)，不存明文；
- 冷却：`SET key 1 NX EX 60`，失败 → `42902`；
- 配额：ZSET 去重计数 ≥5 → `42903`；
- 校验成功：`GETDEL` 删除；失败：`attempts+1`，≥5 删除并返回 `40003`；
- `purpose` 参与键名，跨用途不可复用。

### 5.5 `enrollment_service`

```python
enroll_by_invite(db, student_id, invite_code, roster_no) -> EnrollResult
enroll_by_qr(db, student_id, token) -> EnrollResult
list_my_classes(db, student_id, include_inactive=False) -> list[dict]
activate_class(db, student_id, class_id, jti) -> dict
leave_class(db, student_id, enrollment_id, jti) -> dict
remove_from_class(db, teacher_id, class_id, student_id) -> dict
resolve_qq_class(db, *, openid, student_id, group_config) -> int | None
issue_enroll_token(db, *, teacher_id, class_id) -> dict  # 含当前邀请码选取与 qr_svg
```

边界：

- 所有业务写操作在单事务内完成，冲突依赖唯一键兜底（迁移 DDL 不适用，见 §3.1.2）；
- `activate_class` 需要 `jti` 以更新 Redis 会话；不直接依赖 `CurrentUser`，便于单测；
- `resolve_qq_class` 在 M-A 必须覆盖群内/私聊全部调用点：群配置优先 → Redis `qq:active_class:{openid}` → 唯一 active enrollment 回退；多班无缓存返回 `None`（§2.4）；
- **当前有效邀请码选取（B-19）**：`WHERE class_id=? AND status=1 AND (expires_at IS NULL OR expires_at > now) ORDER BY id DESC LIMIT 1`；正常情况至多一条，多条时取最新并在审计记 `invite_multi_active`；重置邀请码必须在同事务把旧行置 `status=0`；
- `issue_enroll_token` 先选邀请码，再签令牌，再调 `qr_service.render_svg(join_url)`；令牌签发失败与二维码渲染失败分开处理（前者 50001，后者降级 `qr_svg=null`）。

### 5.6 配置新增

| 配置 | 默认 | 说明 |
|---|---|---|
| `CAPTCHA_TTL_SECONDS` | 300 | SVG 有效期 |
| `CAPTCHA_MAX_ATTEMPTS` | 3 | |
| `EMAIL_CODE_TTL_SECONDS` | 600 | |
| `EMAIL_CODE_LENGTH` | 6 | |
| `EMAIL_CODE_COOLDOWN_SECONDS` | 60 | |
| `EMAIL_CODE_HOURLY_QUOTA` | 5 | |
| `EMAIL_CODE_MAX_ATTEMPTS` | 5 | |
| `ENROLL_QR_TTL_SECONDS` | 600 | |
| `RATE_LIMIT_CAPTCHA` | `30/60` | |
| `RATE_LIMIT_EMAIL_CODE` | `20/3600` | |
| `RATE_LIMIT_ENROLL` | `10/3600` | 学生维度，缓解 TD-06 |
| `QQ_ACTIVE_CLASS_TTL_SECONDS` | `604800` | QQ 私聊激活班级缓存 7 天 |
| `DUE_AT_MIN_BUFFER_MINUTES` | `10` | 试卷截止时间最小缓冲 |
| `PUBLIC_WEB_BASE_URL` | 空 | 二维码内绝对地址；未配置时回退 `request.base_url`，部署必须显式配置 |

> 所有阈值只从 `Settings` 读取；`.env.example` 只保留占位，真实 SMTP 凭证仅存在于本地 `.env`（已 gitignore）。**PRD 与代码均不得出现凭证值。**

### 5.7 代码改造清单（开发排期输入）

| 文件 | 改造点 | 必要性 |
|---|---|---|
| `backend/app/models/student.py` | 加 email / email_verified / email_verified_at / login_alias；class_id、student_no 可空；**迁移 2 时移除 `class_id` 的 `ForeignKey` 声明** | 必需 |
| `backend/app/models/teacher.py` | 加 email_verified / email_verified_at；email 扩为 VARCHAR(254)；唯一索引替换普通索引 | 必需 |
| `backend/app/models/class_enrollment.py` | 新建模型 | 必需 |
| `backend/app/models/qq_binding.py` | class_id 可空；**迁移 2 时移除 `class_id` 的 `ForeignKey` 声明** | 必需 |
| `backend/app/services/qr_service.py` | 新建：后端生成二维码 SVG（§6.5），与 captcha_service 同属服务端内联 SVG 体系 | 必需 |
| `backend/app/services/password_service.py` | 改密追加邮箱验证码（已绑定账号） | 必需 |
| `backend/app/schemas/paper.py` | `due_at` 增加 validator（晚于当前 ≥10 分钟） | 必需 |
| `backend/app/services/paper_service.py` | 创建/编辑/发布三处服务端校验；已有作答后只许延后；响应补 `due_at_utc` | 必需 |
| `backend/requirements.txt` | 新增纯 Python 二维码依赖 `qrcode`（SVG factory，不引入 Pillow/原生依赖） | 必需 |
| `deploy/db/schema.sql` | 同步 student/teacher/qq_binding/class_enrollment 结构、`fk_student_class`/`fk_binding_class` 的删除与重建（B-16/TD-17） | 必需 |
| `backend/app/deps.py` | `CurrentUser` 加 email / email_verified / must_bind_email；请求级 enrollment 校验；绑定白名单 | 必需 |
| `backend/app/services/auth_service.py` | 学生邮箱登录、教师邮箱/别名登录、注册、绑定、换绑、`current_user_info` 改读会话 class_id | 必需 |
| `backend/app/services/class_service.py` | 兼容入班双写；归档取消批量 `auth_version`；学生列表 join enrollment；状态语义改 enrollment | 必需 |
| `backend/app/services/binding_service.py` | QQ 绑定不再写 class_id；新增 `resolve_qq_class` 调用 | 必需（QQ 链路） |
| `backend/app/services/qq_bot/handler.py` | `binding.class_id` 调用点替换为 `resolve_qq_class` | 必需（QQ 链路） |
| `backend/app/schemas/auth.py` | 统一 `LoginRequest`（email/password/captcha，`extra="forbid"`）、`TeacherAccountLoginRequest`、注册/绑定/重置/改密请求模型；删除班级码登录模型 | 必需 |
| `backend/app/exceptions.py` | 追加附录 A 错误码 | 必需 |
| `backend/app/config.py` | 追加 §5.6 配置与 SMTP 字段 | 必需 |
| `backend/app/utils/cache_keys.py` | 追加附录 B 键工厂 | 必需 |
| `backend/app/utils/validators.py` | 邮箱长度 ≤254；roster_no 校验 | 必需 |
| `backend/app/routers/auth.py` / `classes.py` | 新接口注册与限流 | 必需 |
| `backend/tests/*` | 夹具中的 `student.class_id` 硬编码同步；新增越权/验证码/迁移用例 | 必需 |
| `frontend-v3/src/api/contract.ts` | 新增请求/响应类型 | 必需 |
| `frontend-v3/src/api/auth.ts` / `classes.ts` | 新接口封装 | 必需 |
| `frontend-v3/package.json` | **不新增 qrcode 依赖**；二维码 SVG 由后端返回，前端仅内嵌渲染 | 约束项 |
| `frontend-v3/src/router/index.ts` | 新路由与守卫 | 必需 |
| `frontend-v3/src/stores/auth.ts` | 登录/注册/绑定/切换班级动作 | 必需 |
| `frontend-v3/src/views/auth/*` | 登录/注册/绑定页改造 | 必需 |
| `frontend-v3/src/layouts/AppShell.vue` | 班级切换器挂载 | 必需 |

> 该清单是改造面索引，不是派工单；实际派工以契约冻结后的开发任务包为准。

### 5.8 审计动作命名表（B-14）

写入 `account_audit_log`（`backend/app/models/account_audit_log.py`）。`target_role` 只有 8 字符，入班关系统一用 `enroll`。

| action | target_role | 触发 | result 取值 |
|---|---|---|---|
| `email_bind` | `student` / `teacher` | 存量账号绑定邮箱 | `success` / `failed` |
| `email_rebind` | `student` / `teacher` | 换绑邮箱 | `success` / `failed` |
| `enrollment_join` | `enroll` | 邀请码入班 | `success` / `failed` |
| `enrollment_join_qr` | `enroll` | 扫码入班 | `success` / `failed` |
| `enrollment_activate` | `enroll` | 切换激活班级 | `success` |
| `enrollment_leave` | `enroll` | 学生主动退班 | `success` |
| `enrollment_remove` | `enroll` | 教师移出学生 | `success` |
| `password_reset` | `student` / `teacher` | 重置密码（沿用现有） | `success` / `failed` |
| `password_change` | `student` / `teacher` | 改密（沿用现有） | `success` / `failed` |
| `class_archive` / `class_restore` | `class` | 班级归档/恢复（沿用现有） | `success` |
| `student_disable` / `student_enable` | `student` | 账号级停用/恢复（沿用现有） | `success` |
| `schema_migration` | `schema` | 迁移补录（§3.1.2 步骤 11） | `success` / `rolled_back` |

强制规则：

- 只记录 `actor_role` / `actor_id` / `target_role` / `target_id` / `class_id` / `action` / `result` / `request_id` / `created_at`；
- **禁止入库**：密码、验证码（SVG/邮箱）、JWT、二维码令牌、SMTP 凭证、完整邮箱/手机号；
- 失败也要落审计，`result = failed`，不得只记成功；
- 审计写入与业务事务同提交，禁止异步队列。

---

## 6. 前端规格

### 6.1 路由与页面

| 路由 | 页面 | 角色 | 新增/改造 |
|---|---|---|---|
| `/login` | `LoginView.vue` | public | 改造：单一邮箱表单 + SVG 验证码；无角色页签、无班级码入口；按响应 `role` 落点 |
| `/register/student` | `RegisterStudentView.vue` | public | 新增：邮箱 + 密码 + 姓名 + SVG + 邮箱码 |
| `/register/teacher` | `RegisterTeacherView.vue` | public | 改造：邮箱必填 + SVG + 邮箱码；`account` 移除 |
| `/account/bind-email` | `BindEmailView.vue` | any | 新增：强制绑定引导，布局仿 `ForcePasswordChangeView.vue` |
| `/account/change-password` | `ForcePasswordChangeView.vue` | any | 改造：已绑定邮箱时增加邮箱码输入 |
| `/join` | `JoinClassView.vue` | student | 改造：需登录；仅邀请码 + 可选学号；未登录跳注册 |
| `/join/scan` | `ScanJoinView.vue` | student | 新增：解析 `?token=`，确认后入班 |
| `/student` | `HomeView.vue` | student | 改造：无班级时渲染空状态 |
| `/student/profile` | `ProfileView.vue` | student | 改造：邮箱展示/换绑、退班入口 |
| `/teacher/classes/:classId/settings` | `ClassSettingsView.vue` | teacher | 改造：新增「入班二维码」面板 |

路由守卫（`frontend-v3/src/router/index.ts:229-257`）新增：

1. `auth.user.must_bind_email === true` 且目标不是 `/account/bind-email` → 强制跳转；
2. 学生 `classes_count === 0` 且目标不是 `/join`、`/join/scan`、`/student`、`/student/profile` → 跳 `/student` 空状态；
3. 退班/归档导致 40305/40916 时，清空当前班级并跳班级选择。

### 6.2 组件清单

| 组件 | 路径（建议） | 职责 |
|---|---|---|
| `CaptchaField.vue` | `components/auth/CaptchaField.vue` | 拉取 SVG、点击刷新、v-model 绑定 `{captcha_id, captcha_code}` |
| `EmailCodeField.vue` | `components/auth/EmailCodeField.vue` | 邮箱码输入 + 发送按钮 + 60s 倒计时状态机 |
| `ClassSwitcher.vue` | `components/business/ClassSwitcher.vue` | 学生端顶栏/侧栏班级切换 |
| `EmptyEnrollment.vue` | `components/business/EmptyEnrollment.vue` | 空状态：扫码/输入邀请码两个入口 |
| `QrEnrollCard.vue` | `components/business/QrEnrollCard.vue` | 教师端展示后端 `qr_svg`、有效期倒计时与刷新；不引入前端二维码库 |
| `EnrollConfirmSheet.vue` | `components/business/EnrollConfirmSheet.vue` | 学生扫码确认层 |

### 6.3 验证码交互

#### CaptchaField

- 挂载即请求 `GET /auth/captcha`；
- 图片区域可点击刷新；刷新时清空输入；
- 收到 `40002` 自动刷新并聚焦输入框；
- 无障碍：`role="img"` + `aria-label="图形验证码，点击刷新"`，提供「换一张」文字按钮（不仅靠点击图片）；
- SVG 渲染前经 DOMPurify 过滤，只允许白名单标签/属性。

#### EmailCodeField 状态机

| 状态 | 触发 | 按钮 | 文案 |
|---|---|---|---|
| `idle` | 初始 / 冷却结束 | 可点 | 获取验证码 |
| `disabled` | 邮箱非法 / SVG 未填 | 禁用 | 获取验证码 |
| `sending` | 点击 | 禁用 + spinner | 发送中… |
| `cooldown` | 发送成功 | 禁用 | `重新发送 (59s)`，每秒递减 |
| `error` | 发送失败 | 可点 | 显示错误文案，按钮恢复「重试」 |

规则：

- 冷却秒数以服务端返回 `cooldown_seconds` 为准，不用前端硬编码；
- 页面刷新后冷却状态丢失，允许重新点击，由服务端 `42902` 兜底；
- 邮箱输入变化时，若处于 `cooldown`，允许切换邮箱重新获取（服务端按邮箱维度限流）。

### 6.4 移动端与 PC 适配

- 断点沿用现有 `900px` / `640px`；
- 390px：表单单列，输入框 `font-size: 16px`（避免 iOS 聚焦缩放），按钮最小高度 44px，底部提交按钮吸底并留 `env(safe-area-inset-bottom)`；
- 验证码 + 输入框同行时，验证码宽度固定 120px，输入框占剩余；
- 二维码展示：教师端 PC 居中大图（≥ 240×240），移动端全宽并可保存/投屏；
- 学生扫码确认层：移动端底部抽屉，PC 居中弹窗，复用现有 `AppModal` / 抽屉模式。

### 6.5 二维码生成（后端 SVG，已冻结 2026-11-25）

**结论（DQ-03 方案 B）：后端生成二维码 SVG，前端零 qrcode 依赖。**

现状：`frontend-v3/package.json` 无二维码库，后端也无二维码生成库（已核实）。

#### 6.5.1 选型与依赖形态

| 项 | 结论 |
|---|---|
| 库 | `qrcode`（python-qrcode），MIT/BSD 类许可，**纯 Python** |
| SVG 工厂 | `qrcode.image.svg.SvgPathImage`，只依赖标准库 `xml.etree.ElementTree` |
| 不引入 | Pillow、cairo、zbar 等原生依赖；不引入前端 `qrcode`/`vue-qr` |
| 依赖声明 | `backend/requirements.txt` 新增 `qrcode`（锁定当时稳定版）；这是 M-A 唯一新增后端依赖 |
| 输出 | 单 `<svg>` 字符串，含 `viewBox`、单 `<path d="...">`，无外部字体/图片/脚本 |
| 参数 | 纠错级别 `M`、`box_size=8`、`border=2`；内容为 `join_url` 绝对地址 |
| 服务 | `backend/app/services/qr_service.py::render_svg(content: str) -> str` |

与 `captcha_service` 同技术体系：两者都在服务端生成内联 SVG、都不依赖外部资源、都可由前端 DOMPurify 白名单过滤后内嵌。区别仅在生成方式：captcha 手写随机图形，二维码用编码库生成 path。

#### 6.5.2 生成与下发

1. `GET /classes/{class_id}/enroll-token` 先签令牌，再拼 `join_url`；
2. `join_url` 优先级：`PUBLIC_WEB_BASE_URL` + `/join/scan?token=...`；未配置时回退 `request.base_url`（部署必须显式配置公网地址，否则手机扫码打不开）；
3. `qr_service.render_svg(join_url)` 生成 `qr_svg`；
4. 响应同时返回 `token`、`expires_at`、`join_url`、`qr_svg`，前端可任选展示；
5. 生成失败不阻断签发：记录 `logger.warning`，返回 `qr_svg: null`，前端降级为「复制链接/手动输入邀请码」；不得返回伪造二维码。

#### 6.5.3 前端渲染

- `QrEnrollCard.vue` 直接用 `v-html` 渲染 `qr_svg`，渲染前经 DOMPurify 白名单过滤（仅 `svg/path/g` 与 `xmlns/viewBox/d/fill/stroke` 等安全属性）；
- 或转为 `data:image/svg+xml;base64,...` 放入 `<img>`，避免 `v-html`；
- 不解析二维码内容、不重新编码、不缓存到 localStorage；
- 展示尺寸：PC ≥ 240×240，移动端全宽；下方显示有效期倒计时与「刷新二维码」按钮。

#### 6.5.4 安全边界

- 二维码内容只含 `join_url`（签名令牌，TTL 10 分钟），不含学生/教师信息、不含 SMTP 或任何密钥；
- `qr_svg` 每次请求实时生成，不落库、不进 Redis、不入日志；
- 令牌失效后二维码自然不可用，无需额外吊销列表。

### 6.6 班级切换器

- 位置：学生端侧栏底部（PC）/ 移动抽屉顶部（移动端）；
- 数据源：`GET /me/classes`；
- 交互：下拉列出 active 班级，当前班高亮；点击调用 `POST /me/classes/{id}/activate`，成功后刷新 `/auth/me` 并 `router.go(0)` 或按 key 重载页面数据；
- 空列表：显示「去加入班级」入口；
- 不在前端 localStorage 维护权威班级：现有 `ui.currentClassId`（`frontend-v3/src/stores/ui.ts:13-24`）降级为「上次选择提示」，实际以 `/auth/me.class_id` 为准。

### 6.7 空状态页

学生登录后 `classes_count === 0`：

- 标题「还没有加入班级」；
- 两个入口：扫码入班（打开摄像头/粘贴链接）、输入邀请码；
- 说明文案：「加入班级后即可看到老师发布的试卷」；
- 不展示任何伪造数据（沿用现有「接口失败不伪装成功」原则）。

---

## 7. 会话改造

### 7.1 `class_id` 语义变更

| 项 | M-A 前 | M-A 后 |
|---|---|---|
| JWT `class_id` | 学生唯一班级 | 签发时的激活班级（仅参考） |
| Redis 会话 `class_id` | 学生唯一班级 | **激活班级**（权威） |
| `CurrentUser.class_id` | 唯一班级 | 激活班级，可空 |
| `request.state.class_id` | 唯一班级 | 激活班级，可空 |
| `ScopedRepository.scoped(class_id)` | 学生唯一班级 | 激活班级，调用方式不变 |

关键结论（设计纪要 A4 的利好）：保留会话单值 `class_id`，748 处引用与 `scoped()` 机制基本不动。

### 7.2 请求级校验与闸门顺序（B-09）

#### 7.2.1 闸门定义

| 闸门 | 触发条件 | 返回 | 判定位置 |
|---|---|---|---|
| **G1** 强制改密 | `must_change_password = 1` 且路径不在 G1 白名单 | `40303 PASSWORD_CHANGE_REQUIRED` | `get_current_user`，现有逻辑（`deps.py:121-125`） |
| **G2** 强制绑邮箱 | `email IS NULL OR email_verified = 0` 且路径不在 G2 白名单 | `40306 EMAIL_BIND_REQUIRED` | `get_current_user`，M-A 新增 |
| **G3** 班级上下文 | 学生 `class_id` 非空但班级归档 / enrollment 非 active；或业务路径要求班级但 `class_id IS NULL` | `40305 CLASS_ARCHIVED` / `40916 ENROLLMENT_INVALID` | `get_current_user` + 学生业务路由依赖 |

**固定顺序：G1 → G2 → G3。** 同时命中多个闸门时只返回优先级最高的一个；禁止先查班级再查账号状态，避免向未升级账号泄露班级是否归档。

#### 7.2.2 路径 × 闸门矩阵

图例：`—` 不适用/不校验；`放行` 明确跳过；`拦截` 返回对应错误码；`目标` 该端点就是完成此闸门。

| 路径 | 鉴权 | G1 | G2 | G3 | 说明 |
|---|---|---|---|---|---|
| `GET /auth/captcha` | 公开 | — | — | — | 不经 `get_current_user` |
| `POST /auth/email-code` | 公开 | — | — | — | 不经 `get_current_user`；登录取码场景可用 |
| `POST /auth/login` | 公开 | — | — | — | 登录本身；单一邮箱协议，不接受班级码/角色 |
| `POST /auth/teacher/login` | 公开 | — | — | — | 教师旧账号专用；学生不可用 |
| `POST /auth/student/register` | 公开 | — | — | — | |
| `POST /auth/teacher/register` | 公开 | — | — | — | |
| `POST /auth/password/reset` | 公开 | — | — | — | |
| `POST /classes/join` | 公开 | — | — | — | 兼容期 deprecated |
| `GET /auth/me` | 登录 | 放行 | 放行 | 放行 | 必须能读取自身状态 |
| `POST /auth/logout` | 登录 | 放行 | 放行 | 放行 | |
| `POST /auth/password/change` | 登录 | 目标 | 放行 | — | 绑定前允许先改密 |
| `POST /auth/email/bind` | 登录 | 放行 | 目标 | — | |
| `POST /auth/email/rebind` | 登录 | 拦截 | 拦截 | — | 必须先完成改密与绑定 |
| `GET /me/classes` | 学生 | 拦截 | 拦截 | 放行 | 班级选择逃生口 |
| `POST /me/classes/{class_id}/activate` | 学生 | 拦截 | 拦截 | 放行 | 当前班失效时仍可切换 |
| `POST /me/enrollments` | 学生 | 拦截 | 拦截 | 放行 | 入班逃生口 |
| `POST /me/enrollments/qr` | 学生 | 拦截 | 拦截 | 放行 | **B-07 新增放行**，否则扫码被 40916 误拦 |
| `DELETE /me/enrollments/{enrollment_id}` | 学生 | 拦截 | 拦截 | 放行 | 退班逃生口 |
| 其他学生业务路径 | 学生 | 拦截 | 拦截 | 强制 | 见 7.2.3 |
| 其他教师业务路径 | 教师 | 拦截 | 拦截 | — | 教师无班级上下文闸门 |

补充：

- `/auth/captcha` 与 `/auth/email-code` 是匿名端点，不经过 `get_current_user`；即使请求携带失效 token 也不触发 G1/G2，这是有意设计（否则用户无法完成绑定）；
- 白名单按**路径精确匹配 + 指定前缀**实现，禁止正则宽松匹配，避免 `/auth/email/bind-evil` 绕过；
- 新增任何学生业务路由必须显式选择「G3 强制」或「逃生口」，代码评审检查。

#### 7.2.3 激活班级为 NULL 的统一行为（B-10）

学生 `class_id IS NULL`（刚注册、已退出全部班级）访问需要班级上下文的业务接口时：

- **统一返回 `40916 ENROLLMENT_INVALID`**，文案「尚未加入班级，请先加入班级」；
- **禁止**调用 `ScopedRepository.scoped(None)` 或构造 `class_id IS NULL` 查询后返回空列表；空列表会被前端误判为「没有试卷」，掩盖账号状态问题；
- 实现方式：新增学生业务路由依赖 `require_student_class_context`，在 `current.class_id is None` 时直接抛 40916；
- 不要求班级上下文的路径（与 §7.2.4 白名单逐条一致，禁止使用通配前缀）：`/auth/me`、`/auth/logout`、`/auth/email/bind`、`/auth/email/rebind`、`/me/classes`、`/me/classes/{class_id}/activate`、`/me/enrollments`（POST 入班）、`/me/enrollments/qr`（POST 扫码入班）、`/me/enrollments/{enrollment_id}`（DELETE 退班）、`/student` 空状态页所需的最小信息；
- 教师路径不受影响。

#### 7.2.4 请求级 enrollment 校验

在 `get_current_user`（`backend/app/deps.py:56-129`）中，学生且 `class_id` 非空时增加：

1. 查 `Class.status`（现状已有，`deps.py:118-120`）；
2. 查 `class_enrollment(student_id=user_id, class_id=class_id, status=1)` 是否存在；
3. 任一不满足：班级归档 → `40305`；关系不存在/已退班 → `40916`。

白名单（G3 放行）：

```
/api/v1/auth/me
/api/v1/auth/logout
/api/v1/auth/email/bind
/api/v1/auth/email/rebind
/api/v1/me/classes
/api/v1/me/classes/{class_id}/activate
/api/v1/me/enrollments
/api/v1/me/enrollments/qr
/api/v1/me/enrollments/{enrollment_id}
```

- 每次请求多一次索引查询（`uk_enroll_student_class` 命中），可接受；
- 不引入 Redis 缓存，避免退班后缓存未失效导致越权。

### 7.3 `must_bind_email` 拦截

新增 `CurrentUser.must_bind_email`，来源：数据库 `email IS NULL OR email_verified = 0`（学生与教师一致）。

拦截逻辑与 `must_change_password` 同构（`deps.py:121-125`）：

```
if current.must_bind_email and path not in ALLOWED_WHEN_EMAIL_BIND:
    raise AppException(40306, "请先绑定邮箱")
```

白名单：

```
/api/v1/auth/me
/api/v1/auth/email/bind
/api/v1/auth/password/change
/api/v1/auth/logout
/api/v1/auth/captcha
/api/v1/auth/email-code
```

顺序与实现要求：

1. 优先级固定为 G1（40303）→ G2（40306）→ G3（40305/40916），完整矩阵见 §7.2.2；两者同时为真时返回 40303；
2. G2 白名单包含 `/auth/password/change`，允许绑定前先改密；
3. `ALLOWED_WHEN_PASSWORD_CHANGE`（`backend/app/deps.py:30-34`）必须增加 `/api/v1/auth/email/bind`，允许改密前先绑定；
4. 改密页与绑定页互相提供跳转链接，用户可任选顺序完成；
5. 两个白名单都必须用精确路径匹配，并在单元测试中覆盖「带后缀的恶意路径不放行」。

### 7.4 切换班级

- 仅更新 Redis 会话 JSON 的 `class_id`，`SET key value KEEPTTL`；
- 不重新签发 JWT，不递增 `auth_version`；
- 若 Redis 不支持 `KEEPTTL`（版本 < 6.0）→ 先 `TTL` 再 `SET EX`；当前 Redis 7 满足；
- 并发切换：以最后一次写入为准，不保证顺序。

### 7.5 归档、退班、移出的会话效果

| 事件 | M-A 前 | M-A 后 |
|---|---|---|
| 班级归档 | 批量递增该班所有学生 `auth_version`，全体被踢 | 不再批量递增；请求级检查返回 `40305`，学生可切换到其他班 |
| 学生退班 | 不存在 | `40916` 阻断该班访问；激活班级自动切换或置空 |
| 教师移出学生 | 账号级停用 + 踢全部会话 | enrollment 置 inactive；请求级检查阻断该班；其他班不受影响 |
| 账号停用 | 递增 `auth_version` | 保持（账号级安全事件，踢全部会话合理） |

> 这是 M-A 的行为变更点，必须在测试中覆盖「归档一个班不影响该生在其他班的学习」。

### 7.6 旧 token 兼容

- 迁移上线后，旧 token 的 Redis 会话里 `class_id` 仍是旧班级；请求级校验会检查 enrollment，回填后仍然有效；
- 若旧 token 对应学生尚未绑定邮箱 → `must_bind_email` 拦截，引导绑定；
- 迁移 2 删除 `student.class_id` 后，`current_user_info` 不能再读 `student.class_id`，必须改为会话 `class_id` + enrollment；列入开发检查清单。

---

## 8. 验收标准

> 每条可独立勾选；测试用例要点写在括号内。验收环境必须使用真实 MySQL（技术债 TD-08：SQLite 测不到生成列/唯一键行为）。

### 8.1 身份与注册

| 编号 | 验收项 | 测试要点 |
|---|---|---|
| AC-MA-01 | 学生可用邮箱 + 密码 + 双验证码注册，注册后无班级 | 弱密码拒绝；重复邮箱 `40914`；验证码错误 `40002/40003` |
| AC-MA-02 | 教师注册邮箱必填且验证，`account` 自动等于邮箱 | 缺邮箱 `40001`；重复邮箱 `40914` |
| AC-MA-03 | 同一邮箱不能同时注册教师与学生（方案 A） | 先注册学生，再用同邮箱注册教师 → `40914` |
| AC-MA-04 | 邮箱统一小写存储，大小写不同视为同一邮箱 | `User@X.com` 与 `user@x.com` 冲突 |
| AC-MA-05 | 邮箱长度 >254 被拒绝 | 边界测试 254/255 |
| AC-MA-06 | `login_alias` 列存在但无任何接口读写 | 代码检索无引用；接口不接受该字段 |

### 8.2 验证码

| 编号 | 验收项 | 测试要点 |
|---|---|---|
| AC-MA-07 | SVG 验证码一次性，TTL 5 分钟 | 同一 `captcha_id` 第二次使用 → `40002` |
| AC-MA-08 | SVG 验证码连续 3 次错误后失效 | 第 4 次即使正确也 `40002` |
| AC-MA-09 | 邮箱验证码 6 位、TTL 10 分钟、验后即焚 | 重放同一码 → `40003` |
| AC-MA-10 | 同邮箱 60 秒冷却 | 连续发送第二次 → `42902` |
| AC-MA-11 | 同邮箱每小时 ≤5 条 | 第 6 条 → `42903` |
| AC-MA-12 | 验证码按用途隔离 | 注册码不能用于重置密码 |
| AC-MA-13 | 验证码与 SMTP 凭证不出现在日志 | 检索日志文件无 6 位码、无凭证 |
| AC-MA-14 | SMTP 不可用时返回 `50302`，不假装成功 | 停用 SMTP 或错误端口 |

### 8.3 登录与存量升级

| 编号 | 验收项 | 测试要点 |
|---|---|---|
| AC-MA-15 | 学生邮箱 + 密码登录成功，返回激活班级（若有） | 无班级时 `class_id=null` |
| AC-MA-16 | 旧班级码 payload 调用 `/auth/login` → 422 `40001`；`/auth/student/login` → 404；无隐藏兼容分支 | `{class_code,student_no,password,...}` 与带 `role` 两种 payload 实测；路由检索 |
| AC-MA-17 | 邮箱已填未验证的存量学生登录后完成绑定，原班级关系仍可见 | 绑定后 `/auth/me` 显示 `email_verified=true`、`classes_count≥1` |
| AC-MA-18 | 绑定邮箱需当前密码 + 双验证码 | 错密码 `40103`；错码 `40002/40003` |
| AC-MA-19 | `email` 为空的存量学生无法通过 `/auth/login` 登录 | 任意学号/班级码/姓名组合 → `40103`；恢复须走批量绑定专项 |
| AC-MA-20 | 密码重置成功后所有旧会话失效 | 旧 token 请求 → `40102` |
| AC-MA-21 | 重置不存在的邮箱不泄露存在性 | 返回 200 通用文案 |
| AC-MA-22 | 改密在已绑定邮箱时必须带邮箱码 | 缺失 → `40001`；错误 → `40003` |
| AC-MA-23 | 教师旧 `account` 通过 `/auth/teacher/login` 登录，未验证邮箱被 `40306` 拦截 | 绑定后 `/auth/login` 邮箱登录可用，旧入口仍可用 |

### 8.4 入班、切换、退班

| 编号 | 验收项 | 测试要点 |
|---|---|---|
| AC-MA-24 | 邀请码入班成功，首次入班自动激活 | 返回 `activated=true` |
| AC-MA-25 | 重复邀请码入班幂等 | 第二次返回 `already=true`，不新增行 |
| AC-MA-26 | 无效/过期邀请码 → `40902` | |
| AC-MA-27 | 学号冲突 → `40901` | 同班两人同 roster_no |
| AC-MA-28 | 扫码令牌 10 分钟有效，过期 → `40917` | 伪造签名 → `40917` |
| AC-MA-29 | 邀请码重置后旧二维码失效 | 重置后扫码 → `40917` |
| AC-MA-30 | 扫码需确认（`confirm=true`） | `confirm=false` → `40001` |
| AC-MA-31 | 多班级学生可切换激活班级，会话立即生效 | 切换后访问新班数据成功 |
| AC-MA-32 | 切换班级不重新签发 JWT，会话 TTL 不重置 | 对比切换前后 `exp` 与 Redis TTL |
| AC-MA-33 | 退班后该班数据不可访问，其他班不受影响 | 退 A 班后访问 A 班 → `40916`；B 班正常 |
| AC-MA-34 | 教师移出学生等同退班，学习数据保留 | 数据库作答记录仍存在 |
| AC-MA-35 | 归档一个班不影响该生在其他班的学习 | 归档 A 班后 B 班正常；A 班 → `40305` |

### 8.5 越权与隔离（必测）

| 编号 | 验收项 | 测试要点 |
|---|---|---|
| AC-MA-36 | 未登录调用入班接口 → `40101` | |
| AC-MA-37 | 学生 A 不能激活未入班的班级 → `40916` | 直接构造 `class_id` |
| AC-MA-38 | 学生 A 不能退学生 B 的 enrollment → `40401` | 枚举 ID |
| AC-MA-39 | 教师不能查看/移出非自有班级学生 → `40302` | 跨教师构造请求 |
| AC-MA-40 | 学生不能调用教师入班令牌/学生列表接口 → `40301` | |
| AC-MA-41 | 跨班查询拦截：激活 A 班时读取 B 班试卷/作答 → 404/403 | 沿用 `scoped()` 机制 |
| AC-MA-42 | 多班级数据隔离：同一学生在 A/B 班的作答互不串扰 | 两班各做一份卷，结果分开 |
| AC-MA-43 | 归档班级的写操作全部拒绝 | 沿用 `require_active_class` |
| AC-MA-44 | 伪造/篡改二维码令牌 → `40917`，不泄露班级信息 | |

### 8.6 迁移与兼容

| 编号 | 验收项 | 测试要点 |
|---|---|---|
| AC-MA-45 | 迁移 1 在演示库副本执行成功，数据零丢失 | 迁移前后各表计数一致 + enrollment 回填数 |
| AC-MA-46 | 迁移 1 downgrade 成功（副本库） | 结构恢复，数据可读 |
| AC-MA-47 | 迁移 1 幂等：重复执行不重复回填 | 二次 upgrade 不产生重复行 |
| AC-MA-48 | `POST /classes/join` 兼容期仍可用且双写 enrollment | 旧脚本跑通 |
| AC-MA-49 | 迁移 2 前置检查脚本能正确阻断未完成数据 | 构造未验证邮箱 → 阻断 |
| AC-MA-50 | 迁移 2 后 `/auth/me` 不再读 `student.class_id` | 代码检索 + 运行验证 |

### 8.7 前端

| 编号 | 验收项 | 测试要点 |
|---|---|---|
| AC-MA-51 | 登录页 SVG 验证码可刷新、错误自动刷新 | 手动 + 自动化 |
| AC-MA-52 | 邮箱码按钮 60 秒倒计时，刷新页面后由服务端兜底 | 修改系统时间不绕过 |
| AC-MA-53 | 390px 下表单无横向滚动，输入框不触发 iOS 缩放 | DevTools 390×844 |
| AC-MA-54 | 强制绑定页无法通过侧栏/路由绕过 | 直接访问 `/student` → 跳绑定页 |
| AC-MA-55 | 空状态页无伪造数据 | 断网/空列表 |
| AC-MA-56 | 班级切换器切换后页面数据刷新 | 切换后试卷列表变化 |
| AC-MA-57 | 后端返回 `qr_svg`，手机相机可识别并打开正确 `join_url`；前端无 qrcode 依赖 | 真机或解码工具；`package.json` 检索 |
| AC-MA-58 | SVG 经 DOMPurify 过滤，注入脚本不执行 | 构造恶意 SVG 响应 |

**8.1～8.7 合计 58 条（AC-MA-01～58）。**

### 8.8 账号安全与邮箱（B-13/B-15 补充）

| 编号 | 验收项 | 测试要点 |
|---|---|---|
| AC-MA-59 | 换绑邮箱全链路：旧 token 失效、新 token 生效、新邮箱可登录、旧邮箱不可登录 | 换绑后分别用新旧邮箱登录 |
| AC-MA-60 | 已绑定账号调用 bind 返回 `40914` 且 `data.reason="already_bound"`，前端跳换绑 | 与 `email_taken` 文案区分 |
| AC-MA-61 | `/auth/me` 邮箱掩码，不返回完整邮箱 | 抓包检查响应体 |
| AC-MA-62 | 三类限流分别命中：SVG 签发 42901、邮箱码冷却/配额 42902/42903、入班 42901 | 用时间窗口与计数触发 |

### 8.9 入班与班级关系（B-07/B-13 补充）

| 编号 | 验收项 | 测试要点 |
|---|---|---|
| AC-MA-63 | 花名册展示 enrollment 关系，`roster_no` 可空；退班学生默认不出现 | 教师端分页与排序 |
| AC-MA-64 | 教师移出学生只失效该班关系，不踢全站、不影响其他班与其他会话 | 同一学生 A/B 班验证 |
| AC-MA-65 | 同一二维码重复扫描幂等 | 第二次返回 `already=true`，不新增行 |
| AC-MA-66 | 邀请码入班与扫码入班结果一致 | 两路径分别入同一班，比对返回与库内数据 |
| AC-MA-67 | 教师对非自有班级签发 enroll-token / 移出学生 → 40302 | 跨教师构造请求 |

### 8.10 闸门顺序与空状态（B-09/B-10 补充）

| 编号 | 验收项 | 测试要点 |
|---|---|---|
| AC-MA-68 | 同时 `must_change_password` + `must_bind_email` → 40303；改密后 → 40306；绑定后班级失效 → 40305/40916 | 按 G1→G2→G3 顺序断言 |
| AC-MA-69 | 激活班级为 NULL 时学生业务接口返回 40916，不返回空列表 | 新注册学生直接访问 `/student/papers` |
| AC-MA-70 | `/auth/password/change` 在 G2 下放行；`/me/enrollments/qr` 不被 G3 误拦 | 白名单矩阵逐路径断言 |
| AC-MA-84 | 班级归档或 enrollment 失效（G3 拦截态）下，`DELETE /me/enrollments/{enrollment_id}` 仍可访问、不被 40916 误拦；退班成功后会话激活班级置空 | 归档班与失效关系两种前置各测，对照 §7.2.2 矩阵与 §7.2.4 白名单 |
| AC-MA-85 | 邮箱已填但未验证的存量学生 / 未验证教师登录后，访问任一非白名单业务接口均返回 `40306`；完成邮箱绑定后同一接口恢复 200；`/auth/me`、`/auth/email/bind`、`/auth/password/change`、`/auth/logout` 全程可通行 | 分别以「未验证学生」「未验证教师」两种主体，对同一业务接口断言「拦截 40306 → 绑定 → 放行 200」；绑定前逐一请求四条白名单路径，断言均不返回 40306 |

### 8.11 试卷截止时间（B-08 补充）

| 编号 | 验收项 | 测试要点 |
|---|---|---|
| AC-MA-71 | 创建/编辑/发布使用过去时间 → `40004`，`reason=past` | 三入口分别测 |
| AC-MA-72 | 截止时间距当前不足 10 分钟 → `40004`，`reason=buffer` | 边界 9/10/11 分钟 |
| AC-MA-73 | 已有学生作答后提前或清空 `due_at` → `40004`，`reason=shrink_after_attempts` | 先作答再编辑 |
| AC-MA-74 | 发布链路拦截：草稿设置过去时间后直接发布 → `40004` | 模拟绕过前端 |
| AC-MA-75 | 试卷响应含 `due_at_utc`，格式为 ISO 8601 带 `Z` | 抓包断言正则 |

### 8.12 QQ 班级上下文（B-04 补充）

| 编号 | 验收项 | 测试要点 |
|---|---|---|
| AC-MA-76 | C2C 单班学生无缓存时自动解析并写入 `qq:active_class:{openid}` | 私聊「作业」成功 |
| AC-MA-77 | 多班无缓存提示切换；`切换班级 <班级编号>` 成功后私聊查询使用新班 | 两班各一份作业 |
| AC-MA-78 | 群互动刷新缓存 TTL；退班后缓存值失效并提示 | 退班后私聊原班查询被拒 |
| AC-MA-82 | 群内作业链路：群消息「作业」按 `class_bot_config.class_id` 解析班级（不读 `binding.class_id`），返回该班作业列表，并刷新 `qq:active_class:{openid}` TTL | 同一学生两班各建群配置，分别在两群发送「作业」，比对各自班级数据 |
| AC-MA-83 | 群内成绩链路：群消息「成绩」按 `class_bot_config.class_id` 解析班级，返回该班成绩，不串班 | 两班各一份成绩，分别在两群发送「成绩」比对返回 |

### 8.13 迁移与外键（B-02/B-05/B-06 补充）

| 编号 | 验收项 | 测试要点 |
|---|---|---|
| AC-MA-79 | `0015` 先 `DROP FOREIGN KEY fk_student_class` / `fk_binding_class` 再 `DROP COLUMN`，MySQL 8.0 不报 ERROR 1828 | 真实 MySQL 执行 |
| AC-MA-80 | `0015` downgrade 对称重建 `fk_student_class`、`fk_binding_class` 与索引 | 副本库 downgrade 后 `SHOW CREATE TABLE` |
| AC-MA-81 | `0014` 分步 DDL 失败可按表处置重跑；`teacher.email` 120→254 成功且保留原值 | 构造超 120 字符邮箱 |

### 8.14 统一登录与通知路径（D-ITER-21/22 冻结收尾）

| 编号 | 验收项 | 测试要点 |
|---|---|---|
| AC-MA-86 | `/auth/login` 请求 schema 唯一：只收 `email/password/captcha_id/captcha_code`；注入 `role`、`class_code`、`student_no`、`account` 任一字段 → 422 `40001` | 四个旧字段逐个注入，断言均 422 |
| AC-MA-87 | 班级码登录入口彻底移除：`POST /auth/student/login` → 404；代码检索无 `class_code` 登录分支、无兼容开关 | smoke 404；`grep -rn "class_code" backend/app/services backend/app/schemas` 仅剩班级展示字段 |
| AC-MA-88 | 教师专用入口 `POST /auth/teacher/login` 仅命中 `teacher.account`；学生凭学号/邮箱无法登录；成功响应 `role="teacher"` | 教师两入口交叉验证；学生构造 account 请求 → 40103 |
| AC-MA-89 | 通知 `target_path` 由后端按接收者角色生成：教师侧 `/teacher/...`，学生侧 `/student/courses/{class_id}/homework?paper={paper_id}`；前端无改写函数 | 发布作业后查两侧通知；`grep -rn "resolveTeacherTarget\\|target_path.*replace" frontend-v3/src` = 0 |

**全册合计 89 条验收项（AC-MA-01～89）。**

---

## 9. 风险与回滚

### 9.1 迁移失败

> **前提（B-05）**：MySQL 8.0 的 DDL 隐式提交，Alembic 不会把整个 `upgrade()` 包在一个可回滚事务里。失败时已执行的 DDL 仍然生效，`alembic_version` 可能尚未推进。因此迁移脚本必须用 `sa.inspect(bind)` 先判断列/索引/表是否存在，保证重复执行幂等；禁止假设「失败就等于没改」。

| 风险 | 影响 | 缓解 |
|---|---|---|
| 唯一键创建失败（重复邮箱） | 迁移中断，列已存在 | §3.4 预检；失败即停，先清洗数据，再用幂等脚本重跑；不要删列重来 |
| 大表加列/改列锁表 | 演示环境短暂不可用 | 低峰执行；按 §3.1.2 的 `ALGORITHM/LOCK`；不支持 INPLACE 时降级 COPY 并安排停机 |
| 回填中断 | 部分学生无 enrollment | 回填按 1000 行分批 + `NOT EXISTS`，可重复执行至 0 行 |
| 迁移 2 不可逆 | 多班学生无法回到 1:1 | 迁移 2 前全库备份 + 副本演练；保留 `student_no` 影子列 |
| 迁移 1 downgrade 有损 | 多班学生归属随机取一班；无 active enrollment 者在 `MODIFY ... NOT NULL` 处失败；超长 `teacher.email` 被截断或报错 | 仅用于失败回滚；多班场景禁止 downgrade 回 1:1；回滚前导出 `class_enrollment` + 全库备份，先清洗超长邮箱（§3.1.4） |
| 外键未先删 | `DROP COLUMN` 报 ERROR 1828 | §3.2.2 固定先 `DROP FOREIGN KEY fk_student_class` / `fk_binding_class` |

失败处置流程：

```
1. 停止后续步骤，记录失败语句与错误码
2. 用 SHOW CREATE TABLE / sa.inspect 确认已生效的结构
3. 按 §3.1.2 / §3.2.2 对应行的「失败处置」修复数据或结构
4. 用幂等迁移脚本重跑；不盲目 alembic downgrade
5. 仅在结构损坏且无法前向修复时，才恢复备份并重来
```

回滚决策树：

```
单步失败 → 前向修复 + 幂等重跑（首选）
结构损坏/数据错乱 → 停服 → 恢复备份 → 重新执行迁移
迁移完整成功但业务异常 → 优先修代码；downgrade 会丢新 enrollment，且 0014 downgrade 多班归属有损，非必要不用
```

### 9.2 存量未绑定账号：已知取舍（非兼容窗口）

- **影响面**：`SELECT COUNT(*) FROM student WHERE email IS NULL OR email_verified = 0` 快照为 **109**（`docs/派工-统一登录与通知路径-P13.md`，2026-11-27）。
- **精确口径**：
  - `email IS NULL`：统一入口无法命中主体，**彻底不可登录**；无班级码/学号回退，不得为其保留任何隐藏分支；
  - `email_verified = 0` 且邮箱已填：可登录，但 G2 返回 `40306`，完成绑定前仅可访问 G2 白名单。
- **已知取舍**：上述 `email IS NULL` 学生不可登录是**有意取舍**，不是缺陷；演示统一使用种子账号（教师 `hu***@qq.com`、种子学生）。
- **恢复路径**：赛后如需恢复，另立「批量绑定专项」——由教师/运维批量导入学生邮箱，走 `bind_legacy` 或一次性管理脚本写 `email` + `email_verified=1`，并保留审计与回滚；不在 M-A 范围（§11）。
- **迁移 2 解锁条件**：`SELECT COUNT(*) FROM student WHERE email IS NULL` 必须为 0 且持续 7 天；因此 0015 在批量绑定专项完成前保持锁定。
- 监控指标：每日 `email IS NULL` 学生数、G2 拦截数；不得为降低拦截数放宽 G2 白名单。

### 9.3 SMTP 不可用

| 场景 | 表现 | 处理 |
|---|---|---|
| QQ SMTP 拒绝连接/超时 | 发送接口 `50302` | 前端提示「邮件服务暂不可用，请稍后重试」；不自动重试 |
| 凭证失效 | 同上 | 运维检查 `.env`（凭证不入库、不入日志） |
| 发信频率被限 | 同上或 `42903` | 降低重试；提示用户稍后 |
| 用户收不到邮件 | 前端「重新发送」受 60s 冷却 | 提示检查垃圾箱；支持联系老师重置（保留现有教师重置入口） |

降级原则：**fail closed**，绝不返回「发送成功」但实际未发。

### 9.4 其他风险

| 风险 | 影响 | 缓解 |
|---|---|---|
| 邮箱枚举 | 攻击者探测注册情况 | 重置/绑定类接口统一返回通用成功；注册类必须提示已存在（产品需要） |
| 验证码被自动化识别 | 注册滥用 | 噪声 + 旋转；IP 限流；后续可升级为行为验证（不在 M-A） |
| 二维码被截图转发 | 非本班人员入班 | 10 分钟 TTL + 教师可重置邀请码；入班仍需登录 |
| 多班学生激活错班 | 看到错误数据 | 切换器显式展示班级名；切换后强制刷新 |
| 旧前端缓存 token | 请求 40306/40916 未处理 | 前端拦截器统一处理并跳转 |
| 时间口径未切换 | 截止时间显示偏差 | M-A 不改时间存储；新增字段带 UTC 标记 |

### 9.5 上线顺序

1. 迁移 1 → 2. 后端接口（先兼容双写）→ 3. 前端新页面 → 4. 存量账号引导绑定 → 5. 观察窗口 → 6. 迁移 2 → 7. 删除兼容接口。

任何一步失败，回退到上一步，不跨步回滚。

---

## 10. 已冻结决策与待核实

### 10.1 已冻结决策（2026-11-25）

> 本节全部为已确认结论（2026-11-25）。变更必须走总册 §2.3 的「变更→重验依赖」流程。

| 编号 | 问题 | 冻结结论 | 影响 |
|---|---|---|---|
| DQ-01 | 同一邮箱能否跨教师/学生角色 | **全局唯一**：各表内唯一 + 应用层跨表查重，冲突 `40914` | §1.5、§4.3、§4.7、AC-MA-03 |
| DQ-02 | QQ 私聊的班级上下文来源 | **Redis `qq:active_class:{openid}` + 最小「切换班级」指令**，纳入 M-A 验收 | §2.2.4、§2.4、§3.2.1、AC-MA-76～78 |
| DQ-03 | 二维码渲染位置 | **后端生成 SVG**，前端零 qrcode 依赖 | §4.10、§6.5、§5.7、AC-MA-57 |
| DQ-04 | 兼容接口 `POST /classes/join` 删除时点 | **迁移 2 同期删除** | §4.14、§3.2.1、§9.5 |
| DQ-05 | `student.student_no` 删除时点 | **保留影子列**，后续版本单独删除 | §3.2.2、§11 |
| DQ-06 | `due_at` 校验归属 | **并入 M-A**，创建/编辑/发布三处校验，naive 口径实现 | §4.16、AC-MA-71～75 |
| DQ-07 | 排期基线 | **72 人天，不做 M0 spike** | 总册 §1.2、§2.1 |
| DQ-08 | 登录协议（D-ITER-21） | **唯一邮箱入口**：`/auth/login` 仅收 `email+password+captcha`，角色由服务端跨表判定；班级码与角色 tab 永久移除；教师旧账号 `account` 仅走专用路由 | §1.1、§4.5、AC-MA-16/86～88 |
| DQ-09 | 通知目标路径（D-ITER-22） | **后端按接收者角色生成** `target_path`，教师 `/teacher/...`、学生 `/student/courses/...`；前端只做安全前缀校验后 `router.push`，不改写 | 总册 §2.1、§2.2、AC-MA-89 |

### 10.2 待核实

| 编号 | 事项 | 核实方法 |
|---|---|---|
| V-MA-01 | `student.class_id` 63 文件 748 处的读写分布 | 逐文件标注；优先 `repositories/`、`services/` |
| V-MA-02 | QQ C2C 全部班级上下文使用点 | 已完成静态清点：8 行 `binding.class_id` 见 §2.4.2；剩余待验证的是群内/私聊五条运行时链路验收 |
| V-MA-03 | 现网教师邮箱重复/非法数量 | **迁移前强制闸门 1**（§3.5），执行 §3.4 三条 SQL |
| V-MA-04 | `attempt_service` 截止时间截断行号 | 读提交路径 |
| V-MA-05 | 前端 `ui.currentClassId` 的全部消费点 | 检索 `currentClassId`，确认切换器改造面 |
| V-MA-06 | 测试夹具中 `student.class_id` 的硬编码 | 检索 `backend/tests`，迁移后需同步 |

---

## 11. 遗留待办（不在 M-A）

1. `login_alias` 启用与自动识别登录；
2. 手机号作为登录别名；
3. `student.student_no` 影子列删除（DQ-05 约定后续版本）；
4. 时间存储 UTC 物理切换（总册 3.2 S3）；
5. 账号级停用的独立教师后台入口；
6. 审计中心查询界面（技术债 TD-19/TD-31）；
7. **存量未绑定学生批量绑定专项**：赛后为 `email IS NULL` 的 109 名存量学生批量导入/绑定邮箱，解锁 0015 与账号恢复；须独立立项、备份与审计（§9.2）。

---

## 附录 A：新增错误码

| 码 | 枚举名 | HTTP | 文案 | 使用场景 |
|---|---|---|---|---|
| 40002 | `CAPTCHA_INVALID` | 400 | 图形验证码错误或已过期 | SVG 校验失败 |
| 40003 | `EMAIL_CODE_INVALID` | 400 | 邮箱验证码错误或已过期 | 邮箱码校验失败 |
| 40004 | `DUE_AT_INVALID` | 400 | 截止时间不合法 | 过去时间/缓冲不足/作答后提前；`data.reason` 区分 |
| 40306 | `EMAIL_BIND_REQUIRED` | 403 | 请先绑定邮箱 | 存量账号拦截 |
| 40914 | `EMAIL_EXISTS` | 409 | 该邮箱已被注册 / 该账号已绑定邮箱 | 注册/绑定冲突；`data.reason` 区分 `email_taken` / `already_bound` |
| 40915 | `ENROLLMENT_EXISTS` | 409 | 已加入该班级 | **预留冲突码，M-A 无消费点**；入班幂等走 `already=true`，仅非幂等兜底场景启用 |
| 40916 | `ENROLLMENT_INVALID` | 409 | 尚未加入该班级或已退班 | 激活/访问拦截、激活班级为空 |
| 40917 | `QR_TOKEN_INVALID` | 409 | 二维码已失效，请让老师刷新 | 扫码令牌校验失败 |
| 42902 | `EMAIL_CODE_COOLDOWN` | 429 | 发送过于频繁，请稍后再试 | 60s 冷却 |
| 42903 | `EMAIL_CODE_QUOTA` | 429 | 今日发送次数已达上限 | 每小时 5 条 |
| 50302 | `EMAIL_SEND_FAILED` | 503 | 邮件服务暂不可用 | SMTP 失败 |

> 新增码必须同步：`backend/app/exceptions.py` 的 `ErrorCode` 与 `DEFAULT_HTTP_STATUS`、前端 `ERROR_CODE` 常量、契约类型文件（技术债 TD-11）。
>
> **班级码登录无专属错误码**：旧 payload 统一由 schema 拒绝为 `40001`，因此本表无「已废弃班级码」条目需删除；`40901` 仍表示班内学号冲突，`40902` 仍表示邀请码无效，二者不得误删。

## 附录 B：新增 Redis 键

| 键模板 | 类型 | TTL | 用途 |
|---|---|---|---|
| `captcha:{captcha_id}` | STRING | 300s | SVG 答案摘要与尝试次数 |
| `email:code:{purpose}:{sha256(email)}` | STRING | 600s | 邮箱码摘要与尝试次数 |
| `email:cooldown:{purpose}:{sha256(email)}` | STRING | 60s | 发送冷却 |
| `email:quota:{sha256(email)}` | ZSET | 3600s | 小时配额 |
| `enroll:qr:{sha256(token)}` | STRING | 600s | 令牌使用记录（可选，幂等辅助） |
| `qq:active_class:{openid}` | STRING | 7d | QQ 私聊班级上下文（DQ-02 方案 A） |
| `rate:captcha:ip:{ip}` | ZSET | 60s | SVG 签发限流 |
| `rate:emailcode:ip:{ip}` | ZSET | 3600s | 邮箱码发送 IP 限流 |
| `rate:enroll:{student_id}` | ZSET | 3600s | 学生入班限流 |
| `rate:activate:{student_id}` | ZSET | 60s | 切换班级限流 |
| `rate:enroll_token:{teacher_id}` | ZSET | 60s | 二维码令牌签发限流 |

> 所有键必须经 `backend/app/utils/cache_keys.py` 工厂生成；含邮箱的键必须哈希。

## 附录 C：本册引用的代码位置

| 主题 | 位置 |
|---|---|
| 学生模型 | `backend/app/models/student.py:8-29` |
| 教师模型 | `backend/app/models/teacher.py:8-25` |
| 班级模型 | `backend/app/models/class_.py:9-23` |
| QQ 绑定模型 | `backend/app/models/qq_binding.py:21-49` |
| 鉴权依赖 | `backend/app/deps.py:30-129` |
| 会话签发 | `backend/app/services/auth_service.py:45-65` |
| 登录分流 | `backend/app/services/auth_service.py:106-202` |
| 当前用户 | `backend/app/services/auth_service.py:205-239` |
| 入班 | `backend/app/services/class_service.py:206-263` |
| 归档 | `backend/app/services/class_service.py:299-327` |
| 学生状态 | `backend/app/services/class_service.py:356-388` |
| 请求模型 | `backend/app/schemas/auth.py:39-253`（`TeacherRegisterRequest`/`StudentRegisterRequest`/`LoginRequest`/`TeacherAccountLoginRequest`/绑定重置改密） |
| 校验工具 | `backend/app/utils/validators.py:7-63` |
| 错误码 | `backend/app/exceptions.py:7-80` |
| 配置 | `backend/app/config.py:14-229` |
| Redis 键 | `backend/app/utils/cache_keys.py` |
| 登录页 | `frontend-v3/src/views/auth/LoginView.vue` |
| 路由守卫 | `frontend-v3/src/router/index.ts:229-257` |
| 会话 store | `frontend-v3/src/stores/auth.ts:31-129` |
| 班级 UI 状态 | `frontend-v3/src/stores/ui.ts:13-44` |

---

## 变更记录

| 版本 | 日期 | 编号 | 变更 |
|---|---|---|---|
| v1.0 | 2026-11-25 | — | 首版：身份模型、enrollment DDL、两阶段迁移、20 接口、服务/前端/会话设计、58 条验收 |
| v1.1 | 2026-11-25 | B-01 | 二维码改后端 SVG：§4.10 增 `qr_svg`，§6.5 重写选型/依赖/渲染/安全，§5.7 增 `qr_service` 与依赖约束，AC-MA-57 改写 |
| v1.1 | 2026-11-25 | B-02 | §3.2.2 增 `DROP FOREIGN KEY fk_student_class` / `fk_binding_class`，§3.2.3 对称重建外键；§5.7 注明移除模型 ForeignKey |
| v1.1 | 2026-11-25 | B-03 | §1.5、§2.2.4、§10.1 全部改「已冻结」并写结论；总册同步补登 D-ITER-13～19 |
| v1.1 | 2026-11-25 | B-04 | 新增 §2.4 QQ 上下文解析、8 行 `binding.class_id` 逐点替代、切换指令；§3.2.1 增前置证据；新增 AC-MA-76～78 |
| v1.1 | 2026-11-25 | B-05 | §3.1.2 由「单事务」改为按序独立 DDL，逐句 `ALGORITHM/LOCK`、失败处置、downgrade 动作；§9.1 重写 |
| v1.1 | 2026-11-25 | B-06 | §3.1.2 步骤 6 增 `teacher.email VARCHAR(120)→VARCHAR(254)`；§5.7 增模型与 schema.sql 同步 |
| v1.1 | 2026-11-25 | B-07 | §7.2.2 矩阵明确 `/me/enrollments/qr` 放行；§7.2.4 白名单补该路径；AC-MA-66/70 覆盖双路径 |
| v1.1 | 2026-11-25 | B-08 | 新增 §4.16 试卷截止时间校验（R1–R7、三处落点、`due_at_utc`）；附录 A 增 40004；AC-MA-71～75 |
| v1.1 | 2026-11-25 | B-09 | §7.2 固定 G1→G2→G3，新增「路径 × 闸门」矩阵与顺序说明；AC-MA-68/70 |
| v1.1 | 2026-11-25 | B-10 | §7.2.3 明确激活班级为 NULL 统一返回 40916，禁止 `scoped(None)`；AC-MA-69 |
| v1.1 | 2026-11-25 | B-11 | §4.1 声明新增时间字段统一 ISO 8601 带 Z |
| v1.1 | 2026-11-25 | B-12 | SSE 四项缺口**不在本册展开**，移至总册 §5 末尾「已知缺口」 |
| v1.1 | 2026-11-25 | B-13 | 新增 AC-MA-59～67（换绑、移出、花名册、跨教师、掩码、QR 幂等、三类 429） |
| v1.1 | 2026-11-25 | B-14 | 新增 §5.8 审计动作命名表与敏感字段禁入规则 |
| v1.1 | 2026-11-25 | B-15 | §4.7 bind 已绑定场景改为 `40914 + reason=already_bound`，与 `email_taken` 文案区分；附录 A 同步 |
| v1.1 | 2026-11-25 | B-16 | §3.1.2 步骤 11 改为明确表/字段的运维补录；§5.7 增 `deploy/db/schema.sql` 同步项 |
| v1.1 | 2026-11-25 | B-17 | 随 B-03 一并关闭（全部改为已确认结论） |
| v1.1 | 2026-11-25 | B-18 | §4.10 明确 `nonce` 仅日志追踪，不宣称防重放 |
| v1.1 | 2026-11-25 | B-19 | §4.10、§5.5 增当前有效邀请码选取规则（`status=1` + 未过期 + `id DESC`） |
| v1.1 | 2026-11-25 | A-F1 | 第 6 行上游路径改为 `docs/prd/青芽二次迭代PRD-总册.md` |
| v1.1 | 2026-11-25 | A-F2 | 附录 C `schemas/auth.py:19-118` 改为 `19-117` |
| v1.1 | 2026-11-25 | A-U2 | §3.5 增「迁移前强制闸门」：教师邮箱存量、历史时间口径抽样，未通过不得执行 0014 |
| v1.1 | 2026-11-25 | R-01 | 勘误：§3.2.1「QQ 切换指令可用」AC 引用 `AC-MA-74`→`AC-MA-77`（AC-MA-74 实为 due_at 发布链路用例） |
| v1.1 | 2026-11-25 | R-02 | 勘误：§7.2.4 白名单补 `DELETE /api/v1/me/enrollments/{enrollment_id}` 与矩阵一致；§7.2.3 删除 `/me/enrollments*` 通配前缀，改逐条精确路径；新增 AC-MA-84 |
| v1.1 | 2026-11-25 | R-03 | 勘误：新增 AC-MA-82（群内作业）、AC-MA-83（群内成绩）；§3.2.1 五链路闸门逐条挂 AC 编号 |
| v1.1 | 2026-11-25 | 40915 | 附录 A 标注 40915 为预留冲突码，M-A 无消费点，入班幂等走 `already=true` |
| v1.1 | 2026-11-27 | D-ITER-21 | 登录唯一化：§1.1、§4.5 改为单一邮箱 + 密码 + 图形验证码；删除班级码分流、角色 tab 与 `/auth/student/login`；新增教师专用入口 API-MA-21 |
| v1.1 | 2026-11-27 | D-ITER-22 | 通知 `target_path` 由后端按接收者角色生成（教师 `/teacher/...`、学生 `/student/courses/...`），前端只校验前缀后跳转、不改写；AC-MA-89 |
| v1.1 | 2026-11-27 | 取舍 | §9.2 重写：109 名未绑定学生不可登录为已知取舍（空邮箱彻底不可登录，未验证受 G2 限制）；恢复走批量绑定专项，§11 增项 |
| v1.1 | 2026-11-27 | 自洽 | 接口总数 20→**21**（新增 API-MA-21）；AC 总数 85→**89**（新增 AC-MA-86～89）；错误码仍 **11** 个（班级码无专属错误码，无需删除）；Redis 键仍 **11** 个 |
| v1.1 | 2026-11-26 | B1/B2 验收修正 | 2026-11-26 B1/B2 验收修正批次（换绑掩码、改密免码、0014 降级有损、AC-85）；属勘误级，不改契约要素 |
