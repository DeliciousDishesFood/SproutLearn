# 青芽 SproutLearn 项目架构 & 功能说明文档

> 归档日期：2026-11-24  
> 代码基线：`main` 分支 `33a6b8b`（2026-11-17，“docs(competition): 重排教学演示与部署规划”）  
> 文档用途：软件教研室学生作品设计大赛归档、技术债清理前的现状快照、后续迭代交接  
> 说明：本文只描述**当前代码与已验证事实**，不包含修复方案；修复建议见《技术债待清理清单.md》。凡“计划/规划”内容均单独标注，未写成已实现。

---

## 1. 项目简介

### 1.1 一句话定位

青芽 SproutLearn 是面向中小学课堂的班级级 AI 助学 Web 平台：**教师上传的课程资料形成知识库，系统围绕这份资料完成答疑、导题、组卷、作答、判分、复核与学情反馈，并通过 QQ 机器人把提醒送到学生已经在的地方。**

### 1.2 核心价值

| 价值点 | 具体含义 | 代码落点 |
|---|---|---|
| 答案有出处 | AI 问答与讲评优先引用教师上传的班级资料，并返回来源文档名 | `bot_chat_service.retrieve_chunks`、`student_chat_service._build_sources` |
| 班级级教学闭环 | 知识库 → 题库 → 组卷 → 作答 → 判分 → 复核 → 学情，全部围绕一个班级 | 班级域 `class_id` 贯穿全部业务表 |
| 教师保留终审 | 客观题自动判分，主观/低置信度题进入 `needs_review`，教师复核可改分并留痕 | `answer_record.needs_review`、`review` 表 |
| 成长是反馈不是噪声 | 登录、练习、提交、连击形成经验，等级与 52 周热力图只做坚持反馈 | `growth_service`、`xp_ledger`、`student_daily_xp` |
| 提醒到位 | QQ 群内被动命令查询作业/成绩，教师可触发主动作业通知 | `app/qq_bot_worker.py`、`qq_bot/handler.py`、`notifier.py` |
| 入口清楚 | 教师侧工作台 + 班级上下文；学生侧“学习台”回答“现在该做什么” | `frontend-v3/src/views/teacher|student` |

### 1.3 面向用户

| 角色 | 使用场景 | 核心诉求 | 登录方式 |
|---|---|---|---|
| 教师（主用户） | 办公室 PC 浏览器；建班、传资料、导题、组卷、发布、复核、看学情 | 少重复劳动、入口好找、结果可追溯 | 账号（邮箱/手机号形态）+ 密码 |
| 学生（次用户） | PC 或手机网页；做练习/考试、看成绩与讲评、看成长 | 加载快、反馈清楚、知道下一步 | **班级编号 + 学号 + 密码**（班级域唯一） |
| 评审/演示观众 | 5–10 分钟答辩演示 | 快速理解“不是普通刷题站，而是有出处的班级教学闭环” | 无需登录 |
| QQ 群内学生/教师 | 班级 QQ 群 | 不打开网页也能查作业、查成绩、收提醒 | QQ openid 与学生/教师身份绑定 |

### 1.4 当前版本与边界

- 当前产品主线版本：**v1.5**（新前端演示视觉与「问问小芽」打磨 + QQ 通知结构化状态）。
- 前端唯一主线：`frontend-v3/`（Vue 3 + TypeScript + Vite，开发端口 5174）。
- `frontend/` 为旧 UI v2 前端，**已冻结**，仅作历史与原型参考，不再部署。
- 后端 `backend/` 同时提供 HTTP API 与独立 QQ worker 进程。
- 公网域名 `sproutlearn.shiora.cc` 仍属**规划**，未完成 HTTPS 上线验收；当前只在本机 `5174 / 8000` 演示。
- 演示数据：v1.2 独立 demo 库脚本（SQLite 已实测，MySQL 版已生成并静态检查、未在目标 demo 库实跑）。

### 1.5 仓库结构

```text
SproutLearn/
├── frontend-v3/        # 新前端主线（Vue3 + TS + Vite，5174）
│   ├── src/{api,views,components,composables,stores,router,design,layouts,utils}
│   ├── scripts/        # 对比度、v1.3 生长轨迹、v1.5 打磨验收脚本
│   └── shots/          # 各版本验收截图
├── frontend/           # 旧前端（冻结参考，不再部署；工作区有未提交改动）
├── backend/            # FastAPI + QQ worker + Alembic + pytest
│   ├── app/{routers,services,repositories,models,schemas,middleware,strategies,utils}
│   ├── alembic/versions/  # 0001–0012
│   ├── content/docs/      # 文档中心内置 Markdown + manifest
│   └── tests/             # 26 个测试文件，当前 134 passed
├── deploy/             # docker-compose、MySQL schema、Nginx
├── docs/               # 契约、派工、P13、验收、比赛材料、demo SQL
├── uploads/            # 本地上传文件（按 class_id / hash 前缀分片）
├── PRODUCT.md
└── README.md
```

---

## 2. 技术栈清单

### 2.1 后端

| 类别 | 技术 | 版本 | 用途 |
|---|---|---|---|
| 语言/框架 | Python + FastAPI | 0.115.6 | HTTP API、依赖注入、OpenAPI |
| ASGI | uvicorn[standard] | 0.32.1 | 开发热重载；生产 2 workers |
| 配置 | pydantic / pydantic-settings | 2.10.4 / 2.7.0 | 环境变量强类型配置 |
| ORM | SQLAlchemy | 2.0.36 | 声明式模型、事务 |
| 迁移 | Alembic | 1.14.0 | 0001–0012 版本化迁移 |
| 数据库 | MySQL 8.0（生产/演示）、SQLite（pytest） | — | 业务数据 |
| 驱动 | PyMySQL | 1.1.1 | MySQL 连接 |
| 缓存/会话 | Redis + redis-py | Redis 7 / 5.2.1 | 会话、限流、绑定码、金句缓存 |
| 向量库 | Qdrant | v1.12.4（Compose 中） | **当前仅健康探针，未写入/未检索** |
| 鉴权 | PyJWT + bcrypt | 2.10.1 / 4.2.1 | JWT HS256、密码哈希（12 rounds） |
| 文档解析 | pdfplumber / pypdf / python-docx / python-pptx / openpyxl / xlrd | 见 requirements | PDF/Word/PPT/Excel/TXT/MD 解析 |
| HTTP 客户端 | httpx | 0.28.1 | LLM、Jev、QQ、金句请求 |
| 日志 | loguru | 0.7.3 | 结构化运行日志 |
| 测试 | pytest / fakeredis | 8.3.4 / 2.26.2 | 26 个测试文件，134 passed |
| QQ | websockets | 17.4 | QQ 官方机器人 WebSocket 网关 |

### 2.2 前端（frontend-v3）

| 类别 | 技术 | 版本 | 用途 |
|---|---|---|---|
| 框架 | Vue | 3.5.45 | Composition API + `<script setup>` |
| 语言 | TypeScript + vue-tsc | 5.9.3 / 3.3.14 | 类型检查 |
| 构建 | Vite | 7.3.7 | 开发/构建（Node ≥ 20.19） |
| 路由 | vue-router | 4.6.3 | History 模式 + 角色守卫 |
| 状态 | Pinia | 3.0.4 | `auth`、`ui` 两个 store |
| 请求 | axios | 1.21.0 | 统一信封解包、错误映射 |
| Markdown | marked + DOMPurify | 12.0.2 / 3.2.3 | 讲评渲染（先净化再输出） |
| 图标 | lucide-vue-next | 1.0.0 | 线性图标 |
| 样式 | 原生 CSS + design tokens | — | `design/tokens.css` 唯一颜色来源，明暗双主题 |
| 验收脚本 | Node ESM | — | `contrast-check.mjs`、`v1.3-growth-track-check.mjs`、`ui-v1.5-polish-check.mjs` |

### 2.3 部署与外部服务

| 类别 | 技术/服务 | 说明 |
|---|---|---|
| 容器编排 | Docker Compose | MySQL + Redis + Qdrant + API + bot-worker + Web |
| 反向代理 | Nginx | 80 端口，`/api/` 反代 API，`/` 托管前端 SPA，上传体 110MB |
| 大模型 | AMD 免费池 / 智谱 GLM / DeepSeek 官方 | 自研 `ModelRouter` 顺序降级 + 内存熔断 |
| 语义判分 | 万维易源 Jev（JevK5-V0.3） | 填空题语义判分，独立链路，可回落 LLM |
| 即时通讯 | QQ 官方机器人开放平台 | 自建 WebSocket worker + HTTP 主动消息 |
| 金句 | shiora → hitokoto → 本地池 | 三级兜底，Redis 缓存 10 分钟 |
| 邮件 | QQ SMTP（`smtp.qq.com:465`） | 仅规划用于 M2 学生邮箱注册，**当前未实现** |
| 模型路由工具 Magpie | 团队侧统一路由调度工具 | **不在本仓库代码中**；仓库内路由由 `app/services/llm/router.py` 自研实现 |

---

## 3. 系统分层架构

### 3.1 文字分层描述

```text
┌────────────────────────────────────────────────────────────────────────────┐
│ 接入层                                                                      │
│  Nginx :80  →  SPA 静态资源 / /api/ 反代 / explain/stream 关闭缓冲          │
│  浏览器（桌面 1280–1440 为主，移动端 375–390 可用）                          │
│  QQ 群消息  →  QQ 开放平台 WebSocket  →  bot-worker 进程                     │
└───────────────────────────────┬────────────────────────────────────────────┘
                                │ HTTP / SSE / WebSocket
┌───────────────────────────────▼────────────────────────────────────────────┐
│ 应用层（backend/app）                                                       │
│  main.py：CORS、RequestId → RequestLog 中间件、统一异常、/health            │
│  routers/：auth classes knowledge banks questions papers attempts           │
│            workbench bot notifications binding health                     │
│  schemas/：Pydantic 请求/响应模型（snake_case）                              │
└───────────────────────────────┬────────────────────────────────────────────┘
                                │ 业务调用
┌───────────────────────────────▼────────────────────────────────────────────┐
│ 业务服务层（services/）                                                     │
│  账号班级：auth / class / password / audit / code                           │
│  知识库：knowledge + strategies/parser + strategies/storage                 │
│  题库试卷：question / question_bank / question_import / question_ai_import  │
│            paper / attempt / grading/* / student_chat                       │
│  成长工作台：growth / workbench / quote                                     │
│  通知机器人：notification / bot / binding / bot_chat / qq_bot/*             │
│  模型链路：llm/{base,errors,registry,router,openai_compat,jev_client}       │
└───────────────────────────────┬────────────────────────────────────────────┘
                                │ 仓储/事务
┌───────────────────────────────▼────────────────────────────────────────────┐
│ 数据访问层（repositories/ + models/）                                       │
│  15 个 Repository（class / student / doc / chunk / question / paper / ...）  │
│  28 个 SQLAlchemy 模型；统一 Base + TimestampMixin                          │
└───────────────────────────────┬────────────────────────────────────────────┘
                                │
┌───────────────────────────────▼────────────────────────────────────────────┐
│ 基础设施层                                                                  │
│  MySQL 8（业务数据）  Redis 7（会话/限流/缓存）  Qdrant（仅探针）            │
│  本地磁盘 uploads/（按 class_id + sha256 分片）                              │
│  外部：AMD / GLM / DeepSeek / Jev / QQ 开放平台 / shiora / hitokoto         │
└────────────────────────────────────────────────────────────────────────────┘
```

### 3.2 后端模块划分

| 目录/文件 | 职责 | 代表文件 |
|---|---|---|
| `app/main.py` | 应用工厂、路由注册、CORS、异常处理、健康别名 | `create_app()` |
| `app/config.py` | 全部环境变量与派生属性（连接串、限流规则、链顺序） | `Settings` |
| `app/database.py` | Engine / SessionLocal / `get_db` | 连接池 10 + 20 |
| `app/deps.py` | JWT + Redis 会话鉴权、角色依赖、机器人密钥 | `CurrentUser` |
| `app/middleware/` | `X-Request-Id`、慢请求日志、Redis 固定窗口限流 | `rate_limit.py` |
| `app/routers/` | 12 个路由模块，统一 `code/message/data` 信封 | `auth.py` 等 |
| `app/services/` | 业务编排与事务边界；共 30+ 服务文件 | `attempt_service.py` |
| `app/repositories/` | 数据访问，按班级作用域过滤 | `base.py` |
| `app/models/` | 28 张表的 ORM 定义与约束 | `models/__init__.py` |
| `app/schemas/` | 请求/响应校验 | `auth.py`、`paper.py` |
| `app/strategies/parser/` | 文档解析策略：PDF/DOCX/PPTX/Markdown/TXT | `registry.py` |
| `app/strategies/storage/` | 存储策略：本地磁盘（可扩展） | `local_storage.py` |
| `app/services/grading/` | 客观题确定性判分、填空 Jev/LLM 判分、置信度 | `grader.py`、`blank.py` |
| `app/services/llm/` | 厂商注册、OpenAI 兼容客户端、顺序降级路由 | `router.py` |
| `app/services/qq_bot/` | QQ 客户端、网关、消息处理、主动通知、worker | `handler.py` |
| `app/utils/` | 统一响应、错误、时间、文本、校验、缓存键 | `response.py` |
| `app/qq_bot_worker.py` | 独立进程入口 | `python -m app.qq_bot_worker` |

### 3.3 前端模块划分（frontend-v3）

| 目录 | 职责 | 关键内容 |
|---|---|---|
| `src/router/index.ts` | 路由表 + 守卫 | 公共/教师/学生三域；`/auth/me` 校验；强制改密拦截；角色互斥 |
| `src/views/auth` | 登录、教师注册、加入班级、强制改密 | `LoginView.vue`（17KB） |
| `src/views/teacher` | 教师 17 个页面 | 工作台、班级、知识库、题库、题目、试卷、组卷、批改、通知、文档、设置 |
| `src/views/student` | 学生 7 个页面 | 学习台、试卷、作答（独立外壳）、结果、成长、我的、通知、文档 |
| `src/views/shared` | 404 | `NotFoundView.vue` |
| `src/components/ui` | 19 个基础组件 | Button/Card/Field/Select/Modal/ConfirmDialog/Tabs/Toast/HeatDots/Typewriter |
| `src/components/business` | 12 个业务组件 | AskSproutPanel、AttemptAnswerSheet、BotConfigForm、GrowthTrack、StudentStatusTable 等 |
| `src/composables` | 组合式逻辑 | `useFocusTrap`、`useCountdown`、`useTheme`、`useAskSproutSelection` |
| `src/stores` | 会话与 UI 状态 | `auth.ts`（token/user/必须改密）、`ui.ts`（当前班级、toast、主题） |
| `src/api` | 12 个接口模块 + `contract.ts` 契约镜像 | `client.ts` 统一解包与错误映射 |
| `src/design` | tokens + base 样式 | 青柠 `#9AE600`、石墨 `#0E1210`、明暗主题 |
| `src/layouts` | 应用外壳 | `AppShell.vue` 侧栏/顶栏/导航金句；作答页独立聚焦 |
| `scripts` | 自动化验收 | 对比度、生长轨迹、v1.5 打磨断言 |

### 3.4 QQ 机器人模块

```text
QQ 群消息
   │ WebSocket
   ▼
app/qq_bot_worker.py  →  qq_bot/worker.py（连接、心跳、重连）
   │
   ▼
qq_bot/gateway.py（事件解包、@过滤、群/单聊分流）
   │
   ▼
qq_bot/handler.py（命令解析：帮助 / 绑定 / 解绑 / 作业 / 作业情况 / 催交 / 作业通知 / 成绩 / 绑定群 / 解绑教师）
   │
   ├─ binding_service.py     学生绑定码、教师群绑定
   ├─ bot_chat_service.py    群内 AI 问答（班级资料关键词检索 + 多模型竞速）
   ├─ notifier.py            教师发布作业后的主动通知 + T-2h 提醒，落 bot_notice
   └─ client.py              getAppAccessToken、发消息、主动消息权限错误解析
```

### 3.5 第三方依赖模块与降级策略

| 模块 | 入口 | 失败时行为 |
|---|---|---|
| LLM 顺序路由 | `llm/router.py` | 按 `LLM_CHAIN` 顺序尝试；key 为空跳过；连续 3 次失败熔断 60s；全部失败抛 `AllProvidersFailed` |
| LLM 并行竞速（QQ/小芽） | `bot_chat_service._race_chat` | 多个 provider 同时请求，先返回者胜；超时给固定文案 |
| Jev 判分 | `llm/jev_client.py` | Bearer 失败转网关；仍失败则回落 LLM；再失败转待复核 |
| Qdrant | `qdrant_client.py` | `VECTOR_INDEX_ENABLED=false` 时返回 `skipped`，不影响健康检查 |
| 金句 | `quote_service.py` | shiora → hitokoto → 本地 20 条池，始终 200 |
| QQ 主动通知 | `qq_bot/notifier.py` | 记录 `sent/failed/skipped` + `reason/error_code`，不抛出阻断业务 |
| QQ 被动命令 | `qq_bot/handler.py` | 未绑定/权限关闭/班级归档给明确中文提示 |

### 3.6 一次典型请求链路（学生提交试卷）

1. 前端 `attemptsApi.saveAnswer` → `PUT /api/v1/attempts/{id}/answers/{qid}`，axios 自动带 Bearer。
2. `deps.get_current_user` 校验 JWT 签名 → Redis 黑名单/会话 → DB `auth_version/status` → 强制改密。
3. `attempt_service.save_answer` 校验 attempt 属于当前学生与班级，upsert `answer_record`。
4. 学生点击提交 → `POST /attempts/{id}/submit`：attempt 行锁 + 幂等；逐题判分（客观题确定性、填空 Jev→LLM）。
5. 结果写 `answer_record`、`grading_result`，汇总 `attempt.total_score`，触发成长经验。
6. 前端跳结果页，`GET /attempts/{id}/result` 返回逐题得分、引擎、置信度、待复核标记与讲评入口。
7. 教师端 `POST /attempts/{id}/reviews` 改分，写 `review` 并重算总分。

---

## 4. 数据库表结构汇总

数据库共 **28 张业务表**，全部通过 `Base` / `TimestampMixin` 统一时间字段；MySQL 使用 `BIGINT UNSIGNED`、`TINYINT`、`MEDIUMTEXT`，SQLite 测试时自动降级。

### 4.1 分域总览

| 业务域 | 表 |
|---|---|
| 账号与班级 | `teacher`、`class`、`class_invite`、`student`、`account_audit_log` |
| 知识库 | `knowledge_doc`、`knowledge_chunk` |
| 题库与试卷 | `question_bank`、`question`、`paper`、`paper_question` |
| 作答与判分 | `attempt`、`answer_record`、`grading_result`、`review`、`grading_config` |
| 成长体系 | `xp_config`、`xp_limit_config`、`level_def`、`difficulty_factor`、`login_streak_rule`、`class_xp_switch`、`student_daily_xp`、`xp_ledger` |
| 通知与机器人 | `notification`、`class_bot_config`、`bot_notice`、`qq_binding` |

### 4.2 账号与班级

| 表 | 用途 | 核心字段 | 关系/约束 |
|---|---|---|---|
| `teacher` | 教师账号 | `account`、`password_hash`、`name`、`email`、`phone`、`status`、`auth_version`、`must_change_password`、`last_login_at` | `uk_teacher_account(account)`；email/phone 普通索引 |
| `class` | 班级 | `class_code`(6–8)、`class_name`、`course_name`、`status`（1 活跃 / 0 归档）、`teacher_id` | FK→`teacher.id` RESTRICT；`uk_class_code`；`idx_class_teacher` |
| `class_invite` | 入班邀请码（历史保留） | `code`(CHAR6)、`status`（1 有效 / 0 作废）、`expires_at`、`created_by` | FK→`class.id` CASCADE；FK→`teacher.id`；`uk_invite_code` |
| `student` | 学生（班级域唯一） | `class_id`、`student_no`、`name`、`password_hash`、`xp_total`、`level`、`status`、`auth_version`、`must_change_password`、`streak_days`、`last_login_date` | FK→`class.id` CASCADE；`uk_class_student_no` |
| `account_audit_log` | 最小账号/班级操作记录（不含密码/token） | `actor_role/actor_id`、`target_role/target_id`、`class_id`、`action`、`result`、`request_id` | 无外键；actor/target 组合索引 |

> 关键语义：`class_code` 是**身份**（创建即生成、不可改、用于登录）；`invite_code` 是**入场券**（可重置、加入后不参与登录）。

### 4.3 知识库

| 表 | 用途 | 核心字段 | 关系/约束 |
|---|---|---|---|
| `knowledge_doc` | 课程文档 | `class_id`、`course_name`、`title`、`file_name/ext/size/path`、`file_hash`(SHA256)、`status`（0 待/1 解析中/2 成功/3 失败）、`error_code/message`、`page_count`、`chunk_count`、`created_by` | FK→`class.id` CASCADE；FK→`teacher.id`；`uk_doc_class_hash(class_id,file_hash)` |
| `knowledge_chunk` | 文档切片 | `doc_id`、`class_id`、`doc_name`(冗余快照)、`chunk_index`、`content`(MEDIUMTEXT)、`char_count`、`chapter_title`、`page_no`、`vector_id`(预留) | FK→`knowledge_doc.id` CASCADE；`uk_chunk_doc_index(doc_id,chunk_index)` |

> `vector_id` 字段存在，但当前没有任何写入 Qdrant 的代码路径。

### 4.4 题库与试卷

| 表 | 用途 | 核心字段 | 关系/约束 |
|---|---|---|---|
| `question_bank` | 题库分类（M3.1） | `class_id`、`name`、`description`、`created_by`、`deleted_at` | FK→`class.id`；`uk_bank_class_name(class_id,name)` |
| `question` | 题目 | `class_id`、`bank_id`、`type`、`stem`、`options_json`、`answer_json`、`analysis`、`knowledge_tag`、`difficulty`、`status`(draft/published)、`deleted_at` | FK→`question_bank.id` RESTRICT；按班级/题库/状态/标签索引 |
| `paper` | 试卷 | `class_id`、`title`、`mode`(fixed/random)、`kind`(practice/homework/exam)、`blank_mode`(smart/strict/llm)、`duration_minutes`、`shuffle`、`question_count`、`total_score`、`status`(draft/published/closed)、`published_at`、`due_at`、`created_by` | FK→`class.id` CASCADE；`idx_paper_class_status` |
| `paper_question` | 试卷题目关联 | `paper_id`、`question_id`、`seq`、`score` | FK→`paper.id` CASCADE；`uk_paper_question_seq`、`uk_paper_question_question` |

### 4.5 作答与判分

| 表 | 用途 | 核心字段 | 关系/约束 |
|---|---|---|---|
| `attempt` | 一次作答 | `paper_id`、`class_id`、`student_id`、`started_at`、`deadline_at`、`submitted_at`、`status`(doing/submitted)、`total_score`、`full_score` | FK→`paper.id` CASCADE；`uk_attempt_paper_student`；`idx_attempt_class_student` |
| `answer_record` | 逐题作答与判分 | `attempt_id`、`question_id`、`raw_answer_json`、`score`、`is_correct`、`engine`(pending/deterministic/jev/llm)、`confidence`(0–1)、`needs_review`、`detail_json` | FK→`attempt.id` CASCADE；`uk_answer_attempt_question` |
| `grading_result` | 判分结果流水 | `class_id`、`student_id`、`question_ref`、`engine`、`score`、`full_score`、`correct`、`confidence`、`needs_review`、`detail_json` | 按班级/学生、班级/创建时间索引 |
| `review` | 教师复核留痕 | `attempt_id`、`answer_record_id`、`teacher_id`、`old_score`、`new_score`、`comment` | 无外键，应用层保证一致性 |
| `grading_config` | 判分配置（键值） | `code`、`value`、`remark` | 主键 `code` |

### 4.6 成长体系

| 表 | 用途 | 核心字段 | 关系/约束 |
|---|---|---|---|
| `xp_config` | 行为经验配置 | `code`、`name`、`base_xp`、`enabled` | 主键 `code` |
| `xp_limit_config` | 防刷/封顶配置 | `code`、`value`、`unit`、`remark` | 主键 `code` |
| `level_def` | 等级头衔 | `level`、`title`、`min_xp` | 主键 `level` |
| `difficulty_factor` | 难度系数 | `code`、`name`、`factor` | 主键 `code` |
| `login_streak_rule` | 连续登录奖励 | `streak_day`、`xp` | 主键 `streak_day` |
| `class_xp_switch` | 班级经验开关 | `class_id`+`code` 联合主键、`enabled` | FK→`class.id` CASCADE |
| `student_daily_xp` | 学生每日经验快照 | `student_id`、`stat_date`、`login_xp`、`practice_xp`、`streak_xp`、`submission_xp`、`total_xp`、`login_awarded` | FK→`student.id` CASCADE；`uk_daily_student_date` |
| `xp_ledger` | 经验流水（幂等） | `student_id`、`source`、`ref_type`、`ref_id`、`xp`、`note` | FK→`student.id` CASCADE；`uk_ledger_student_source_ref` |

### 4.7 通知与机器人

| 表 | 用途 | 核心字段 | 关系/约束 |
|---|---|---|---|
| `notification` | 站内通知中心 | `recipient_role/id`、`class_id`、`type`、`title`、`body`、`target_path`、`payload_json`、`is_read`、`read_at` | 收件人与班级/类型索引 |
| `class_bot_config` | 班级 QQ 机器人配置 | `class_id`(唯一)、`app_id`、`callback_url`、`enabled`、`group_openid`、`teacher_openid`、`binding_enabled`、`notify_assignment`、`notify_due_soon`、`mention_missing`、`allow_query_assignments`、`allow_query_scores`、`bot_chat_mode/enabled/max_chars`、`last_check_*` | FK→`class.id` CASCADE；class_id 唯一；**AppSecret 不入库** |
| `bot_notice` | QQ 通知幂等与状态 | `class_id`、`paper_id`、`kind`、`status`(pending/sent/failed/skipped)、`message_id`、`reason`、`error_code`、`error_message`、`attempt_count`、`last_attempt_at` | FK→`class/paper`；`uk_bot_notice_paper_kind` |
| `qq_binding` | 学生/教师 QQ 绑定（条件唯一） | `class_id`、`student_id`、`qq_openid`、`active_student_id`(生成列)、`active_qq_openid`(生成列)、`status`、`bound_at` | 两个 VIRTUAL 生成列 + 条件唯一；历史行 `status=0` 保留 |

### 4.8 主要关联链路

```text
teacher 1 ── n class 1 ── n student
                   │            │
                   │            ├── 1 ── n attempt ── n answer_record ── n review
                   │            │              │
                   │            │              └── paper 1 ── n paper_question ── question
                   │            │
                   │            ├── 1 ── n knowledge_doc ── n knowledge_chunk
                   │            ├── 1 ── n question_bank ── n question
                   │            ├── 1 ── 1 class_bot_config
                   │            ├── 1 ── n class_invite / bot_notice / class_xp_switch
                   │            └── 1 ── n notification
                   └── n qq_binding ── student

student ── 1 ── n xp_ledger / student_daily_xp
```

### 4.9 迁移历史（Alembic）

| 版本 | 内容 |
|---|---|
| `0001_initial` | M1 基础 13 张表：teacher/class/class_invite/student/knowledge_doc/knowledge_chunk/qq_binding + 配置表 |
| `0002_grading_result` | 新增 `grading_result` 判分结果表 |
| `0003_question_paper_attempt` | 题库/组卷/作答/复核六表，补 grading_result 外键 |
| `0004_paper_blank_mode` | `paper.blank_mode`，默认 `smart` |
| `0005_question_bank` | 题库分类表、未分类回填、`question.bank_id` 必填 |
| `0006_workbench_growth` | 试卷用途、连续登录、每日经验、经验流水、班级开关 |
| `0007_bot_config_docs` | 班级 QQ 机器人配置 |
| `0008_daily_submission_xp` | 每日经验拆出 `submission_xp` |
| `0009_notification_qq_permissions` | 密钥移出 DB、群权限、作业截止、通知中心、通知幂等 |
| `0010_bot_teacher_ai` | 机器人教师身份与 AI 问答配置 |
| `0011_account_class_security` | `auth_version`、`must_change_password`、`account_audit_log` |
| `0012_qq_notice_detail` | `bot_notice` 增加 `reason/error_code/error_message/attempt_count/last_attempt_at` |

> 当前 Docker MySQL 已执行到 `0012_qq_notice_detail (head)`；目标比赛 demo 库尚未实跑 MySQL seed。

---

## 5. 已落地功能清单

> 判定口径：**稳定可演示** = 代码完整 + 有测试或真实验收记录；**半成品** = 主链路可用但存在明确缺口或未验收边界；**仅规划** = 文档/契约有设想，代码未实现。三类不混写。

### 5.1 稳定可演示功能

#### A. 账号与班级

| 功能 | 说明 | 证据 |
|---|---|---|
| 教师注册 | 账号唯一、密码规则校验、注册即登录 | `POST /auth/teacher/register` |
| 教师登录 | 账号 + 密码，签发 JWT + Redis 会话（30 分钟滑动过期） | `auth_service.login` |
| 学生加入班级 | 邀请码 + 学号 + 密码；同班学号唯一 | `POST /classes/join` |
| 学生登录 | **班级编号 + 学号 + 密码**，与邀请码解耦 | `LoginRequest` |
| 登出 | 幂等：无 token/坏 token 也 200；合法 token 删会话并写黑名单 | `POST /auth/logout` |
| 当前用户 | 教师/学生字段分流，返回 `must_change_password` 等 | `GET /auth/me` |
| 班级创建/列表/详情 | 创建同事务生成 `class_code` + 首个 `invite_code`；活跃/归档筛选 | `class_service` |
| 班级归档/恢复 | 归档后学生登录 40305、写操作拦截；恢复需重新登录 | `class_service.archive/restore` |
| 邀请码查看/重置 | 查看当前有效码；重置时班级行锁 + Redis 限流 + 旧码立即失效 | 班级详情页已接 |
| 学生列表/停用/恢复 | 学号升序、关键词搜索、分页；停用后旧 token 失效 | `classes.py` |
| 教师重置学生密码 | 生成一次性临时密码，仅响应返回一次；强制改密 | `password_service` |
| 自助改密/强制改密 | 改密后 `auth_version+1`，旧 token 全部失效 | `POST /auth/password/change` |
| 统一密码规则 | 8–32 位且同时包含字母和数字 | 前后端一致 |

#### B. 知识库

| 功能 | 说明 |
|---|---|
| 批量上传 | PDF/DOC/DOCX/PPT/PPTX/MD/TXT；单文件 50MB、单次 100MB、最多 20 个 |
| 去重 | 同班同 SHA256 返回 40906 |
| 解析切片 | 按 `CHUNK_SIZE=800 / OVERLAP=100` 切片，记录章节/页码/字数 |
| 解析失败隔离 | 单文件独立事务，失败回写 `status=3` + 错误码，不阻塞同批其他文件 |
| 文档列表/详情/切片预览/删除 | 删除先删库提交、再删磁盘文件 |
| 文件安全 | 文件名清洗、落盘名由 `class_id + sha256` 生成、`realpath` 前缀校验 |

#### C. 题库与导题

| 功能 | 说明 |
|---|---|
| 题库分类 CRUD | 新建/改名/改描述/软删；重名 40913、库内有题 40912 |
| 模板导入 | JSON/XLSX/XLS/CSV：预览不落库 → token 提交入库，默认 `draft` |
| AI 智能识别导入 | PDF/Word/PPT/Excel/CSV/JSON/TXT/MD，≤20MB、≤100 题；返回题型/题干/答案/警告，入库前人工确认 |
| 题目筛选 | 按题库、题型、知识点、难度、状态、关键词、分页 |
| 题目编辑 | 已发布试卷引用时仅允许改解析 |
| 题目软删 | 被已发布试卷引用返回 40909 |

#### D. 组卷、作答与判分

| 功能 | 说明 |
|---|---|
| 固定组卷 | 按题目 ID 或整库选题 |
| 随机组卷 | 按题库/知识点/难度/数量随机抽题 |
| 试卷编辑/发布/撤回 | 草稿/已撤回可改标题、时长、填空模式；发布后学生可见 |
| 学生开卷 | 幂等：重复调用返回原 attempt；生成 `deadline_at` |
| 自动保存 | 单题 upsert；前端三轨保存状态（pending/inflight/versions） |
| 草稿恢复 | `GET /attempts/{id}` 返回已保存答案与题目结构 |
| 倒计时 | 使用服务端 `server_now` 校正偏移，按 `remaining_seconds` 递减 |
| 提交判分 | attempt 行锁 + 幂等；客观题确定性判分，填空 Jev 语义判分 + LLM 兜底 |
| 低置信度转复核 | `confidence` 低于阈值或引擎不可用 → `needs_review=1` |
| 结果页 | 总分、逐题得分、引擎、置信度、待复核标记；支持全部/错题/待复核本地筛选 |
| AI 讲评 | 按需 + SSE 流式；LLM 不可用时模板兜底，不 500 |
| 教师复核 | 改分写 `review` 留痕并重算总分 |
| 试卷成绩列表 | 教师查看某卷全班作答 |

#### E. 工作台与成长

| 功能 | 说明 |
|---|---|
| 教师班级工作台 | 班级概览、待办、近期试卷、活跃度 |
| 学生工作台 | 今日任务、待做试卷、近期成绩、成长摘要 |
| 每日活动 | 教师班级/学生个人按周聚合（1–52 周） |
| 经验体系 | 登录经验、连续登录、练习经验、提交经验；幂等流水 |
| 等级 | `level_def` 的 `min_xp` 推进等级 |
| 52 周热力图 | 单块 SVG、周日对齐、月份按列首左对齐 |
| 班级经验开关 | 教师逐项开关某个经验来源 |
| 金句 | 顶栏打字机金句，shiora → hitokoto → 本地池 |

#### F. 通知、QQ 与文档中心

| 功能 | 说明 |
|---|---|
| 站内通知 | 列表、未读数、单条已读、全部已读 |
| 教师公告 | 向班级学生发通知 |
| QQ 机器人配置 | AppID/回调/启用/群绑定/通知开关/AI 模式/字数上限；Secret 只显示是否已配置与末 4 位 |
| 机器人连通测试 | 调 QQ `getAppAccessToken`，8 秒超时 |
| 群绑定码 | 8 位、10 分钟、Redis 不落库；教师在群内发送“绑定群 <码>” |
| 学生绑定/解绑 | 8 位一次性绑定码；条件唯一保证一人一号、一号一人 |
| QQ 被动命令 | 帮助、绑定、解绑、作业、作业情况、催交、作业通知、成绩、绑定群、解绑教师 |
| QQ 群 AI 问答 | 班级资料关键词检索 + 多模型竞速；strict/balanced/free 三模式；10 秒限流；纯文本清洗 |
| 文档中心 | manifest + 3 篇内置文档（QQ 配置、题库导入、判分复核），按角色过滤 |
| 明暗主题 | 全站 token 切换，对比度 42/42 |
| 响应式 | 1440/1280/1024/375 主要页面不横向溢出；移动端侧栏抽屉 |
| 「问问小芽」 | 练习模式选中题干提问；苏格拉底式引导、不泄答案；3 秒/40 次限流；返回来源文档 |

### 5.2 有 bug / 待完善的半成品

| 项 | 现状 | 边界/缺口 |
|---|---|---|
| QQ 主动群通知 | 后端已实现 `sent/failed/skipped` 结构化状态、失败原因、`attempt_count`、教师显式重试接口 | **真实群主动发言权限未验收**；前端未接通知详情与重试按钮，页面不能“一键重试” |
| 知识库检索 | 实际为 MySQL `LIKE/contains` 关键词匹配（取前 4 条切片） | 未使用 Qdrant、无 embedding、无向量召回；复杂语义问题召回率有限 |
| Qdrant 向量库 | Compose 中有容器、健康探针有代码 | `VECTOR_INDEX_ENABLED=false`；`ensure_collection()` 定义但**无调用点**；`knowledge_chunk.vector_id` 从不写入 |
| AI 讲评/问答质量 | 依赖 AMD/GLM/DeepSeek 外部服务 | 额度、网络、模型漂移会改变输出；现场失败只能降级模板/固定文案 |
| Jev 判分 | 填空题接入，Bearer 优先、网关兜底 | 需要 `JEV_APPKEY`；未配置时全部回落 LLM；并发上限为**单进程**信号量 5 |
| 演示/验收证据 | 后端 134 passed；前端 typecheck/build、42/42 对比度、33/33 自包含夹具 | 浏览器断言来自**假响应夹具**，不等于真实 MySQL 全流程、真机软键盘或真实 AI 内容验收 |
| MySQL demo 数据 | `seed_qq_demo_v1.2.mysql.sql` 已生成并静态检查 | **未在目标 MySQL demo 库实跑**；SQLite 版已实测 |
| 热力图 | 52 周组件已修正 | 当前种子数据只覆盖约 84 天，图中左半会留白（数据形态，不是组件缺陷） |
| 旧前端 `frontend/` | 已冻结、不再部署 | 工作区仍有 20+ 个未提交修改；与 `frontend-v3` 并行存在，易误用 |
| 405 方法错误 | 全局异常把 405 映射为 `40001 参数校验失败` | 错误码语义不精确；正常业务路径不触发 |
| 上传解析超时 | 120 秒超时后请求返回 42202 | 解析线程无法强杀，`shutdown(wait=False)` 后线程仍可能占用资源 |
| 文档中心 | 只有 3 篇内置说明 | 内容偏薄，未覆盖学生侧全部功能 |
| 人工智能导入失败态 | AI 不可用返回明确中文提示 | 前端有“改用模板导入”出口，但没有更细的失败原因分层 |

### 5.3 仅规划、尚未实现

| 规划项 | 来源 | 当前状态 |
|---|---|---|
| 学生邮箱全局账号 + 多班级 | `docs/M2学生邮箱账号体系升级需求（草案）.md`、决策 D-006 | 只有草案；现仍为“班级编号 + 学号”班级域账号 |
| Qdrant 向量检索 / embedding 写入 | 技术栈与配置预留 | 仅容器与探针，无写入与检索 |
| 公网 HTTPS 上线 | README、提交清单 | `sproutlearn.shiora.cc` 未完成 HTTPS 与核心流程验收 |
| Magpie 统一模型路由 | 团队资源清单 | 仓库内未集成；现有为自研 `ModelRouter` |
| 平台管理员 / 多教师协作 / 家长账号 | P13 风险记录“未做” | 未实现；当前一师一班归属 |
| 密码找回、批量重置、设备管理、审计中心 | v1.4 未做项 | 未实现 |
| 图片 OCR / 多模态识题 | 提交清单“明确不作假” | 未实现；扫描 PDF 只能报无文本层 |
| Agent / MCP / Function Calling | 提交清单 | 未实现 |
| 学生自建题库 | PRODUCT.md 未决项 | 未实现 |
| 原生 App / 小程序 | PRODUCT.md 约束 | 不做，仅移动端 Web |
| 技术防作弊 | PRODUCT.md 约束 | 不做 |
| Safari / Firefox / 移动真机矩阵 | 技术债 TD-07 | 只跑过 Edge Headless 1440 |
| 邮件验证码注册 | M2 草案 | 未实现；`.env.example` 仅预留 SMTP 变量 |

### 5.4 当前验证口径（可引用）

- 后端：`pytest -q` → **134 passed, 1 warning**（2026-11-17 检查点）。
- 前端：`npm run typecheck`、`npm run build` 通过。
- 对比度：`node scripts/contrast-check.mjs` → **42/42 PASS**。
- v1.5 自包含浏览器夹具：**33/33 PASS**（假响应，不等于真实链路）。
- 契约镜像 SHA256：`B0440A8668050FD253FBC6F370C5EF9FECD4F4F9FECE67929D190E7C3DFEF0A2`（`docs/frontend-v3-contract/contract-types.ts` 与 `frontend-v3/src/api/contract.ts` 一致）。
- 生产 Compose：`docker compose config --quiet` 通过；**未构建镜像**。
- 全量 Ruff：变更文件通过；**全仓 `ruff check app tests scripts` 仍有约 255 个历史/风格问题**，不能写“全量全绿”。

---

## 6. 外部依赖与第三方服务清单

| 服务 | 作用 | 接入方式 | 关键配置 | 失败降级 | 当前状态 |
|---|---|---|---|---|---|
| **Qdrant** | 向量库（规划中的语义检索） | HTTP `:6333`，`/healthz` 探针 | `QDRANT_HOST/PORT/API_KEY/COLLECTION`、`VECTOR_DIM=1024`、`VECTOR_INDEX_ENABLED=false` | 关闭时不探活，健康检查返回 `skipped` | **仅容器与探针，检索未使用** |
| **Jev（万维易源）** | 客观题/填空语义判分 | `https://jev.showapi.com/v1/systemone` Bearer，失败转 `route.showapi.com/3627-1` 网关 | `JEV_ENABLED`、`JEV_APPKEY`、`JEV_MODEL=JevK5-V0.3`、`JEV_TIMEOUT_SECONDS=8`、`JEV_FALLBACK_TO_LLM=true` | 回落 LLM；仍失败 → 待复核 | 已接入；需自备 AppKey |
| **QQ 开放平台机器人** | 群内命令、AI 问答、主动通知 | WebSocket 网关（自建 worker）+ 主动消息 HTTP | `QQ_BOT_APP_ID/APP_SECRET/ENABLED`、`BOT_SHARED_SECRET`、回调地址 | 被动命令给中文提示；主动通知记 `failed/skipped` | 被动命令稳定；**主动群通知未真实验收** |
| **AMD 免费模型池** | LLM 链首 | OpenAI 兼容 | `AMD_BASE_URL`、`AMD_API_KEY`、`AMD_MODEL` | 顺序降级到下一厂商 | 可用（按团队额度） |
| **智谱 GLM** | LLM 链中 | OpenAI 兼容 | `ZHIPU_BASE_URL`、`ZHIPU_API_KEY`、`ZHIPU_MODEL`（含 fallback） | 顺序降级 | 可用 |
| **DeepSeek 官方** | LLM 链尾（QQ/小芽竞速时置首） | OpenAI 兼容 | `DEEPSEEK_BASE_URL`、`DEEPSEEK_API_KEY`、`DEEPSEEK_MODEL` | 顺序降级 | 可用 |
| **OpenRouter** | 探针 | OpenAI 兼容 | `OPENROUTER_*` | 不参与 `LLM_CHAIN` | **已冻结，不选用** |
| **shiora 金句** | 导航金句主源 | `https://quote.shiora.cc/api/quote` | 无 | 转 hitokoto | 可用 |
| **hitokoto** | 金句次源 | `https://v1.hitokoto.cn/` | 无 | 转本地 20 条池 | 可用 |
| **QQ SMTP** | M2 邮箱验证码 | `smtp.qq.com:465` SSL | `EMAIL_SMTP_USER/PASSWORD` | 规划中“失败即提示重试” | **仅预留配置，未实现** |
| **Magpie** | 团队统一模型路由调度 | 团队外部工具 | — | — | **不在仓库代码中** |

> 说明：仓库内的“模型路由”是 `app/services/llm/router.py`：按 `LLM_CHAIN=amd,zhipu,deepseek` 顺序降级、记审计日志、连续 3 次失败熔断 60 秒；QQ/小芽场景另用多 provider 并行竞速。它与 Magpie 不是同一实现。

---

## 7. 环境部署方案与启动方式

### 7.1 Docker Compose 拓扑

| 服务 | 镜像/构建 | 端口 | 卷 | 说明 |
|---|---|---|---|---|
| `mysql` | `mysql:8.0` | 不暴露 | `mysql_data` | utf8mb4；健康检查 `mysqladmin ping` |
| `redis` | `redis:7-alpine` | 不暴露 | `redis_data` | AOF + `requirepass` |
| `qdrant` | `qdrant/qdrant:v1.12.4` | 不暴露 | `qdrant_data` | 健康检查用 `bash /dev/tcp`（镜像无 wget） |
| `api` | `../backend/Dockerfile` | 内部 8000 | `uploads_data` | `uvicorn --workers 2` |
| `bot-worker` | 同 API 镜像 | 无 | 共享 uploads | `python -m app.qq_bot_worker` |
| `web` | `../frontend-v3/Dockerfile` | **80** | nginx 配置只读 | SPA + `/api/` 反代；443 留待域名接入 |

- Nginx：`client_max_body_size 110m`、`proxy_read_timeout 180s`；`/questions/{id}/explain/stream` 单独关闭缓冲。
- 启动前**必须先迁移**：`docker compose -f deploy/docker-compose.yml run --rm api alembic upgrade head`。

### 7.2 本地开发启动

```powershell
# 后端
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\uvicorn app.main:app --reload --port 8000

# QQ worker（需真实 AppID/AppSecret）
cd backend
.venv\Scripts\python -m app.qq_bot_worker

# 新前端
cd frontend-v3
npm ci
npm run dev          # http://127.0.0.1:5174，/api 代理到 127.0.0.1:8000
```

### 7.3 演示数据

- `docs/demo/seed_qq_demo_v1.2.mysql.sql` / `.sqlite.sql`：1 教师、1 班、10 学生、20 题、2 份试卷、知识文档与稀疏活动。
- 教师：`demo.teacher@school.edu.cn / Demo@123`。
- 学生：班级 `C26A79` + 学号 `20260101–20260110 / Demo@123`。
- 原则：先 `alembic upgrade head`，再导入**独立 demo 库**；不对现有业务库做全表清理。

### 7.4 环境变量清单（仅字段，不含真实值）

| 分组 | 变量 |
|---|---|
| 应用 | `APP_ENV`、`APP_NAME`、`APP_VERSION`、`APP_PORT`、`LOG_LEVEL`、`CORS_ORIGINS`、`REQUEST_ID_HEADER`、`SLOW_REQUEST_MS` |
| 安全 | `SECRET_KEY`、`JWT_ALGORITHM`、`ACCESS_TOKEN_MINUTES=720`、`SESSION_IDLE_MINUTES=30`、`BCRYPT_ROUNDS=12` |
| MySQL | `MYSQL_HOST/PORT/USER/PASSWORD/ROOT_PASSWORD/DATABASE/POOL_SIZE/POOL_MAX_OVERFLOW` |
| Redis | `REDIS_HOST/PORT/PASSWORD/DB` |
| Qdrant | `QDRANT_HOST/PORT/API_KEY/COLLECTION`、`VECTOR_DIM`、`VECTOR_DISTANCE`、`VECTOR_INDEX_ENABLED` |
| 上传解析 | `UPLOAD_DIR`、`UPLOAD_MAX_MB=50`、`MAX_TOTAL_UPLOAD_MB=100`、`UPLOAD_ALLOWED_EXT`、`PDF_MIN_TEXT_CHARS`、`PARSER_TIMEOUT_SECONDS=120`、`CHUNK_SIZE=800`、`CHUNK_OVERLAP=100`、`MAX_FILES_PER_REQUEST=20` |
| 编码生成 | `CLASS_CODE_LENGTH=6`、`MAX_CLASSES_PER_TEACHER=10`、`TEXT_FIELD_MAX_LEN=80`、`INVITE_CODE_LENGTH=6`、`INVITE_CODE_TTL_MINUTES`、`CODE_RETRY_LIMIT`、`BIND_CODE_LENGTH=8`、`BIND_CODE_TTL_SECONDS=600`、`BIND_MAX_ATTEMPTS=5`、`BIND_ATTEMPT_TTL_SECONDS` |
| 分页 | `PAGINATION_DEFAULT_SIZE=10`、`PAGINATION_MAX_SIZE=50` |
| 限流 | `RATE_LIMIT_LOGIN=5/300`、`RATE_LIMIT_JOIN=10/3600`、`RATE_LIMIT_INVITE_RESET=3/3600`、`RATE_LIMIT_UPLOAD=20/3600`、`PASSWORD_CHANGE_MAX_FAILURES=5`、`PASSWORD_CHANGE_WINDOW_SECONDS=900`、`PASSWORD_RESET_STUDENT_HOURLY=5`、`PASSWORD_RESET_TEACHER_DAILY=30` |
| 模型路由 | `LLM_CHAIN`、`LLM_TIMEOUT_SECONDS`、`LLM_EXPLAIN_TIMEOUT_SECONDS`、`LLM_MAX_RETRIES`、`AMD_*`、`ZHIPU_*`、`DEEPSEEK_*`、`OPENROUTER_*`（不参与链） |
| Jev | `JEV_ENABLED`、`JEV_BASE_URL`、`JEV_GATEWAY_URL`、`JEV_APPKEY`、`JEV_MODEL`、`JEV_TIMEOUT_SECONDS`、`JEV_FALLBACK_TO_LLM` |
| QQ | `BOT_SHARED_SECRET`、`QQ_BOT_APP_ID`、`QQ_BOT_APP_SECRET`、`QQ_BOT_ENABLED`、`QQ_BOT_GATEWAY_URL`、`QQ_BOT_EXPLAIN_TIMEOUT_SECONDS`、`QQ_BOT_REPLY_MAX_CHARS=300`、`QQ_BOT_LLM_TIMEOUT_SECONDS=6`、`QQ_BOT_LLM_MAX_TOKENS=700` |
| 题库导入/判分 | `QUESTION_IMPORT_MAX_MB=10`、`QUESTION_IMPORT_MAX_ROWS=500`、`QUESTION_IMPORT_TOKEN_TTL_SECONDS=1800`、`GRADING_CONCURRENCY=5` |
| 邮件（规划） | `EMAIL_SMTP_USER`、`EMAIL_SMTP_PASSWORD`、`EMAIL_SMTP_HOST`、`EMAIL_SMTP_PORT` |
| 其他 | `TZ=Asia/Shanghai`、`DATETIME_FORMAT` |

### 7.5 健康检查与验收命令

```powershell
# 后端
cd backend; .venv\Scripts\pytest -q

# 前端
cd frontend-v3; npm run typecheck; npm run build; node scripts/contrast-check.mjs

# 健康
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

`/health` 返回 `db/mysql/redis/qdrant` 四项状态；`vector_index_enabled=false` 时 qdrant 为 `skipped`；DB 或 Redis 异常返回 503 + `50301`。

---

## 8. 已知遗留技术债（摘要）

> 完整编号、影响范围与优先级见《技术债待清理清单.md》。本节只做索引。

- 仓库工作区脏：旧 `frontend/` 20+ 文件未提交，无法确认冻结基线。
- 目标 MySQL demo 库未实跑 seed；迁移依赖人工执行。
- 真实 QQ 主动群通知未验收；前端未接通知详情/重试。
- 知识库检索为 SQL 关键词匹配，Qdrant/embedding 未落地，与“向量检索”表述存在口径差。
- 登录/加入限流按 IP 固定窗口，机房 NAT 下全班共享配额。
- 测试仅 SQLite + fakeredis；全仓 Ruff 约 255 个历史问题；无 CI 门禁。
- 契约类型双份手工同步，无自动一致性校验。
- 解析超时线程不可终止；内存熔断与 Jev 信号量在多 worker 下不共享。
- 学生邮箱账号体系、管理员/多教师、密码找回、审计中心均为规划。
- 公网 HTTPS、浏览器矩阵、依赖漏洞扫描未完成。

---

## 9. 项目安全约束、限流规则与权限设计

### 9.1 身份与会话

| 机制 | 实现 |
|---|---|
| 密码存储 | bcrypt，12 rounds；账号不存在时执行 dummy bcrypt，避免时序探测 |
| JWT | HS256，含 `sub/jti/role/auth_version`，默认 720 分钟 |
| 会话 | Redis `session:{jti}` JSON，30 分钟滑动过期；登出写黑名单 |
| 会话撤销 | DB `auth_version` 是最终依据；改密/重置/停用/归档后旧 token 返回 40102 |
| 强制改密 | DB `must_change_password=1` 时仅放行 `/auth/me`、`/auth/password/change`、`/auth/logout`，其余返回 40303 |
| 账号停用 | `status != 1` → 40304 |
| 班级归档 | 学生登录 40305；写操作由 `require_active_class` 拦截 |

### 9.2 权限模型

| 主体 | 可见范围 | 关键校验 |
|---|---|---|
| 教师 | 仅自己创建的班级及其下所有资源 | `require_teacher` + `require_owned_class(class.teacher_id == current.user_id)` |
| 学生 | 仅自己所在班级 + 自己的作答 | `require_student` + `attempt.student_id/class_id` 双重校验 |
| 跨班访问 | 统一 40302，不泄露资源是否存在 | `ErrorCode.CLASS_FORBIDDEN` |
| 角色越权 | 教师调学生接口 / 学生调教师接口 → 40301 | `require_teacher` / `require_student` |
| 文档中心 | manifest `roles` 过滤；学生猜教师 slug → 40401 | `doc_service` |
| QQ 回调 | `X-Bot-Secret` 恒时比较，缺失或错误 → 40101 | `require_bot_secret` |
| QQ 群命令 | 学生命令需先绑定；教师命令需群绑定 + 教师身份；班级归档/学生停用拒绝 | `handler.py` |
| 学生 AI 问答 | 仅练习模式（`paper.kind=practice`）且作答未结束；永不读取 `answer_json/analysis` | `student_chat_service` |

### 9.3 限流与防刷

| 场景 | 规则 | 维度 | 存储 |
|---|---|---|---|
| 教师注册/登录 | 5 次 / 300 秒 | 客户端 IP | Redis 固定窗口 |
| 学生加入班级 | 10 次 / 3600 秒 | 客户端 IP | Redis |
| 邀请码重置 | 3 次 / 3600 秒 | `class_id` | Redis |
| 知识库上传 | 20 次 / 3600 秒 | 教师 ID | Redis |
| 改密失败 | 5 次 / 900 秒 | 账号维度 | Redis |
| 重置学生密码 | 5 次 / 小时 | 教师维度 | Redis |
| 重置教师密码 | 30 次 / 天 | 教师维度 | Redis |
| 「问问小芽」 | 3 秒 1 次 + 40 次/天 | 学生 ID | Redis |
| QQ 群 AI 问答 | 10 秒 1 次 | openid | Redis |
| 绑定码 | 8 位、TTL 600 秒、最多 5 次尝试 | 学生/群 | Redis GETDEL |

> 降级策略：Redis 异常时限流 **fail-open（放行）** 并记 WARN；这是可用性优先的取舍，不是强一致安全边界。

### 9.4 上传与内容安全

- 扩展名白名单：`pdf,doc,docx,ppt,pptx,md,txt`。
- 单文件 50MB、单批 100MB、单批 20 个文件；题库模板导入 10MB/500 行；AI 识题 20MB/100 题。
- 文件名清洗、路径裁剪；落盘名服务端生成；`realpath` 前缀校验防目录穿越。
- Markdown 输出：`marked` 渲染后统一经 `DOMPurify` 净化（`utils/markdown.ts`）。
- 文件解析在单文件独立事务中执行，失败状态回写不污染同批其他文件。

### 9.5 密钥与配置

- 所有真实密钥只存本机 `.env`（已 gitignore）；`.env.example` 仅占位。
- QQ `AppSecret` 不落库、不回显、不写日志；接口只返回 `has_secret` 与末 4 位。
- 临时密码仅响应返回一次，不写 Pinia/localStorage/URL/console。
- Jev 异常信息只含分类/状态码，不含 key 或带 appKey 的 URL。
- 仓库提交前执行敏感值扫描（历史记录：`NO HITS`）。

### 9.6 审计

- `account_audit_log` 记录 actor/target/class/action/result/request_id/时间，**不含密码、hash、token**。
- 覆盖：改密、教师重置学生密码、学生停用/恢复、班级归档/恢复等。
- 当前无查询接口与审计中心 UI。

### 9.7 安全边界与已知限制

- 无平台管理员、无多教师协作权限模型。
- 不做技术防作弊（切屏检测、摄像头等）。
- 限流 fail-open；Redis 故障时保护减弱。
- 归档只覆盖主写路径；若新增写路由未调用 `require_active_class`，可能绕过（需 review）。
- 教师归档自己的班级后仍可读取与恢复；写操作由 active guard 拦截。
- 每次鉴权多一次 DB 查询（auth_version/status），以换取会话可撤销。

---

## 附录 A：API 路由总表（`/api/v1`）

| 模块 | 方法 | 路径 | 角色 |
|---|---|---|---|
| 鉴权 | POST | `/auth/teacher/register` | 公开 |
| | POST | `/auth/login` | 公开 |
| | POST | `/auth/logout` | 可选 token |
| | POST | `/auth/password/change` | 登录用户 |
| | GET | `/auth/me` | 登录用户 |
| 班级 | POST | `/classes` | 教师 |
| | GET | `/classes` | 教师 |
| | POST | `/classes/join` | 公开 |
| | GET | `/classes/{class_id}` | 教师（本班） |
| | POST | `/classes/{class_id}/archive` | 教师 |
| | POST | `/classes/{class_id}/restore` | 教师 |
| | GET | `/classes/{class_id}/invite-code` | 教师 |
| | POST | `/classes/{class_id}/invite-code/reset` | 教师 |
| | GET | `/classes/{class_id}/students` | 教师 |
| | PUT | `/classes/{class_id}/students/{student_id}/status` | 教师 |
| | POST | `/classes/{class_id}/students/{student_id}/password-reset` | 教师 |
| 知识库 | POST/GET | `/knowledge/documents` | 教师 |
| | GET/DELETE | `/knowledge/documents/{doc_id}` | 教师 |
| | GET | `/knowledge/documents/{doc_id}/chunks` | 教师 |
| 题库分类 | GET/POST | `/classes/{class_id}/banks` | 教师 |
| | PATCH/DELETE | `/banks/{bank_id}` | 教师 |
| 题目 | POST | `/classes/{class_id}/questions/import/preview` | 教师 |
| | POST | `/classes/{class_id}/questions/import/ai-preview` | 教师 |
| | POST | `/classes/{class_id}/questions/import/commit` | 教师 |
| | GET | `/classes/{class_id}/questions` | 教师 |
| | PATCH/DELETE | `/questions/{question_id}` | 教师 |
| | POST | `/questions/{question_id}/explain` | 登录用户 |
| | POST | `/questions/{question_id}/explain/stream` | 登录用户（SSE） |
| 试卷 | POST/GET | `/classes/{class_id}/papers` | 教师创建；师生可列 |
| | GET/PATCH | `/papers/{paper_id}` | 教师 |
| | PATCH | `/papers/{paper_id}/withdraw` | 创建者 |
| | POST | `/papers/{paper_id}/publish` | 教师 |
| | POST | `/papers/{paper_id}/group-notice/retry`（别名 `/notify`） | 教师 |
| | GET | `/papers/{paper_id}/attempts` | 教师 |
| | POST | `/papers/{paper_id}/attempts` | 学生（开卷，幂等） |
| 作答 | GET | `/attempts/mine` | 学生 |
| | GET | `/attempts/{attempt_id}` | 本人学生 / 同班教师 |
| | PUT | `/attempts/{attempt_id}/answers/{question_id}` | 学生 |
| | POST | `/attempts/{attempt_id}/ask` | 学生（练习模式） |
| | POST | `/attempts/{attempt_id}/submit` | 学生 |
| | GET | `/attempts/{attempt_id}/result` | 本人 / 同班教师 |
| | POST | `/attempts/{attempt_id}/reviews` | 教师 |
| 工作台 | GET | `/me/workbench`、`/me/activity`、`/me/growth` | 学生 |
| | GET | `/classes/{class_id}/workbench`、`/activity` | 教师 |
| | GET/PATCH | `/classes/{class_id}/xp-config` | 教师 |
| | GET | `/quotes/random` | 公开 |
| 机器人/文档 | GET/PUT | `/classes/{class_id}/bot-config` | 教师 |
| | POST | `/classes/{class_id}/bot-config/test` | 教师 |
| | POST | `/classes/{class_id}/bot-config/group-code`（别名 `/group-bind-code`） | 教师 |
| | GET | `/docs`、`/docs/{slug}` | 登录用户（按角色过滤） |
| 通知 | GET | `/notifications`、`/notifications/unread-count` | 登录用户 |
| | POST | `/notifications/{id}/read`、`/notifications/read-all` | 登录用户 |
| | POST | `/classes/{class_id}/announcements` | 教师 |
| QQ 绑定 | POST | `/binding/qq-code`、`DELETE /binding/qq` | 学生 |
| | POST | `/binding/qq` | 机器人（`X-Bot-Secret`） |
| 健康 | GET | `/health`、`/api/v1/health` | 公开 |

> 统一响应：`{code, message, data, request_id, timestamp}`；业务成功 `code=0`。分页体：`{total, page, page_size, list}`。

---

## 附录 B：术语表

| 术语 | 含义 |
|---|---|
| 班级编号 `class_code` | 学生登录用的班级身份标识，创建即生成、不可修改 |
| 邀请码 `invite_code` | 新生加入班级的入场券，可重置、不参与登录 |
| `attempt` | 学生针对一份试卷的一次作答记录 |
| `blank_mode` | 填空题判分模式：`smart` / `strict` / `llm` |
| `engine` | 判分引擎：`deterministic` / `jev` / `llm` |
| `needs_review` | 需教师复核标记（低置信度或引擎不可用） |
| 生长轨迹 | 学生成长页的等级、经验、52 周热力可视化 |
| 「问问小芽」 | 练习页选中内容后的苏格拉底式 AI 引导 |
| bot_notice | QQ 主动通知的幂等与状态记录 |
| P13 | 项目内部交付报告格式（结论/文件/验收/未做/风险/证据） |
