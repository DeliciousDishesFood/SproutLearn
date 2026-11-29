# 青芽 SproutLearn

> 面向中小学课堂的 AI 助学平台：把 **学生练、老师看、AI 答** 接成一个闭环，并让 AI 只能看到"它有权限看"的数据。

| 项目 | 内容 |
|---|---|
| 作品名称 | 青芽 SproutLearn |
| 组长学号 | 202504413 |
| 组长姓名 | 黄俊焯 |
| 技术栈 | FastAPI · Vue 3 + TypeScript · MySQL · Redis · Qdrant · Docker |
| 代码结构 | 前后端分离，单仓库（Monorepo） |

---

## 一、要解决的问题

中小学信息科技课的课后环节有三个具体落差：

1. **课上讲完，课后没人答**——学生遇到问题只能等下一节课；
2. **作业收上来，老师要逐题看**——主观题尤其耗时；
3. **学生想复习，却不知道自己哪里弱**——缺少可信的学情反馈。

市面上的题库产品大多只解决第 1 步"刷题"。本项目把三步接起来，并且回答一个常被忽略的问题：**当 AI 接入教学数据时，它的权限边界在哪里？**

---

## 二、功能全景

### 学生端

| 功能 | 说明 |
|---|---|
| 登录 / 注册 | 邮箱为账号主体，图形验证码 + 邮箱验证码双校验 |
| 工作台 | 今日待办、截止日历（黑点来自真实试卷截止日期）、每日刷题记录 |
| 课程与班级 | 一人可加入多个班，随时切换；切换后所有数据随之切换 |
| 作业作答 | 题目从服务端拉取，**答案不下发浏览器**，判分在服务端 |
| 结果与解析 | 逐题对错、解析、AI 讲评（流式输出） |
| 学情报告 | 一页 PDF：概览、趋势、薄弱点前三、AI 分析、三条建议 |
| 小芽助手 | 全站常驻悬浮球，流式回答、可调用查询工具 |
| 通知 | 接收作业提醒，点击直达对应题目（支持跨班自动切班） |

### 教师端

| 功能 | 说明 |
|---|---|
| 班级管理 | 创建班级、入班二维码、学生名单、停用/移出 |
| 题库 | 题库分组、题目增删改查、**模板导入 + AI 导入（三步：预览 → 对比 → 确认）** |
| 组卷与发布 | 固定/随机组卷、截止时间、发布与撤回 |
| 批改复核 | 客观题自动判分，主观题 AI 初判 + 教师复核（乐观锁防重复） |
| 知识库 | 上传讲义 → 切片入向量库 → 检索，AI 回答可回溯原文 |
| 班级看板 | 待批改、平均正确率、薄弱知识点 Top N |
| 学情与通知 | 班级学情、作业通知推送、QQ 群绑定 |
| 小芽助教 | 教师端常驻助手，必须先查数据再回答 |

### QQ 机器人（把闭环搬进学生每天在的地方）

| 能力 | 说明 |
|---|---|
| 群绑定 | 教师发送「绑定群 + 班级编号」建立群与班级的关联 |
| 学生绑定 | 网页生成 8 位一次性码，群内 @小芽「绑定 码」 |
| 查询命令 | 作业、成绩、帮助；同一命令按角色返回不同字段 |
| 主动通知 | 发布作业后推送群消息，含直达链接 |
| 知识问答 | 结合班级知识库回答，回答附来源 |

### 外部 AI 工具接入（本项目最具区分度的能力）

| 能力 | 说明 |
|---|---|
| MCP 网关 | 独立服务（8080），唯一对外 AI 工具入口 |
| 接入说明书 | `GET /connect.md` 无需密钥即可读取，AI 读它即可接入 |
| 两级权限 | `class:{id}` 只读；`class:{id}:draft` 只读 + 可起草稿；越权返回 `40301`，**不静默降级** |
| 人工确认 | 起草产物只是草稿，必须教师确认才执行（乐观锁防重复） |
| 审计 | 每次调用留痕（Key、工具、结果），审计故障返回错误码而非假数据 |

---

## 三、技术架构

```
浏览器（Vue3 + TS）
   │  /api/v1/*
   ▼
FastAPI（8000） ── MySQL（业务数据）
   │            ├─ Redis（会话 / 配额 / 限流）
   │            └─ Qdrant（知识库向量）
   │
   ├─ QQ 机器人 Worker ── QQ 开放平台
   └─ MCP 网关（8080） ── 外部 AI 客户端（Claude / Cursor 等）
```

### 目录结构

```text
SproutLearn/
├── backend/            # FastAPI 应用、QQ worker、MCP 网关、Alembic、pytest
│   ├── app/
│   │   ├── routers/    # 22 个路由模块，统一前缀 /api/v1
│   │   ├── services/   # 业务服务（作业、判分、学情、助手、机器人…）
│   │   ├── mcp/        # MCP 网关（独立 ASGI 应用）
│   │   └── utils/      # 响应包裹、分页、时区、缓存键
│   ├── alembic/        # 数据库迁移
│   ├── scripts/        # 种子数据、演示数据、运维脚本
│   └── tests/          # pytest 用例
├── frontend-next/      # 【主线】新前端，Vue3 + TS + Vite，端口 5274
├── frontend-v3/        # 旧前端（冻结，仅作视觉参考，端口 5174）
├── frontend/           # 早期原型（冻结，不部署）
├── deploy/             # Docker Compose、MySQL 初始化、Nginx
├── docs/               # 设计文档、任务包、接口契约、比赛材料
├── .env.example        # 环境变量模板（复制为 .env）
└── README.md
```

### 端口约定

| 服务 | 端口 | 说明 |
|---|---|---|
| 后端 API | 8000 | 统一前缀 `/api/v1`，另有 `GET /health` |
| 新前端 | 5274 | 主线，`/api` 代理到 8000 |
| 旧前端 | 5174 | 冻结，仅参考 |
| MCP 网关 | 8080 | `/connect.md`、`/mcp` |
| MySQL / Redis / Qdrant | 3306 / 6379 / 6333 | Docker 内部 |

---

## 四、创新点

### 1. AI 的三层权限模型（核心）

大多数"AI + 工具"的实现只回答"AI 能不能用这个工具"，本项目额外回答 **"AI 能看哪个班的数据"**：

```
第一层：数据范围   Key 绑定 class_id，只能看到一个班
第二层：操作权限   只读 / 只读+起草，越权明确拒绝（40301），不降级
第三层：人工确认   起草 ≠ 执行，必须教师确认，乐观锁防重复
```

三层之外还有审计：每次调用留痕，审计失败返回错误码，**不返回假数据**。

### 2. 防编造（Anti-hallucination）

- 数据不足时**不调用大模型**，直接返回固定文案"数据不足"；
- 工具调用失败返回错误码，不让模型"自由发挥"；
- 学情、薄弱点等结论均由 SQL 聚合计算，AI 只负责组织语言。

### 3. 同一套业务逻辑，三个入口

网页、QQ 群、外部 AI 走的是同一套服务与同一套权限判断，不是三份实现。因此"学生能看到什么"在三个入口完全一致。

### 4. 账号与班级解耦

邮箱是账号主体，班级通过"选课关系"关联，一人可多班。会话中的"当前激活班级"存在 Redis（不在 JWT），因此可以随时切班、也可被强制下线。

---

## 五、快速开始（复刻指南）

### 5.1 前置要求

- Docker Desktop（含 Compose v2）
- Node.js 20+（仅本地开发前端时需要）
- Windows / macOS / Linux 均可

### 5.2 一键启动

```bash
git clone <仓库地址> SproutLearn
cd SproutLearn

# 1) 生成环境变量文件（模板内所有必需项均有默认值）
cp .env.example .env        # Windows: Copy-Item .env.example .env

# 2) 启动基础服务
docker compose -f deploy/docker-compose.yml -f deploy/docker-compose.dev.yml up -d --build

# 3) 执行数据库迁移
docker compose -f deploy/docker-compose.yml exec api alembic upgrade head

# 4) 导入演示数据（可选）
docker compose -f deploy/docker-compose.yml exec api python -m scripts.seed_demo_data
# 开发测试账号（教师/学生沙盒班，可选）
docker compose -f deploy/docker-compose.yml exec api python -m scripts.seed_dev_accounts
```

访问：

- 新前端 <http://localhost:5274>
- 接口文档 <http://localhost:8000/docs>
- MCP 接入说明 <http://localhost:8080/connect.md>

### 5.3 本地开发前端

```bash
cd frontend-next
npm ci
npm run dev            # http://localhost:5274
```

默认代理到 `http://127.0.0.1:8000`，可用 `VITE_API_TARGET` 覆盖。

### 5.4 重要：修改 `.env` 后必须重建容器

`docker compose restart` **不会重新读取 `env_file`**。修改 `.env` 后请执行：

```bash
docker compose -f deploy/docker-compose.yml -f deploy/docker-compose.dev.yml up -d --force-recreate api mcp-gateway bot-worker
```

---

## 六、演示账号与数据

| 角色 | 账号 | 密码 | 说明 |
|---|---|---|---|
| 教师 | `demo.teacher@school.edu.cn` | `Demo@123` | 演示班 A，10 名学生 |
| 学生 | `20260104@school.edu.cn` | `Demo@123` | 含成绩与错题数据 |
| 学生 | `20260107@school.edu.cn` | `Demo@123` | 含待办作业 |

> 账号规则：**邮箱为登录名**（学号 + `@school.edu.cn`），不是直接用学号登录。
> 演示数据脚本见 `backend/scripts/seed_demo*.py` 与 `docs/demo/`。

---

## 七、验证与质量

```bash
# 后端
cd backend && pytest -q

# 新前端
cd frontend-next && npm run typecheck && npm run build
```

当前检查点：

| 项 | 结果 |
|---|---|
| 后端单测 | 全部通过（含判分、权限、配额、SSE、迁移链） |
| 新前端 typecheck | 0 error |
| 新前端 build | 成功，无 UI/图表/图标库依赖 |
| 生产构建残留扫描 | 无演示账号、无旧端口、无 demo 数据 |
| 响应式 | 390 / 768 / 1024 / 1440 四档 |

---

## 八、环境变量说明

完整清单见 [`.env.example`](.env.example)，下表只列关键项：

| 变量 | 说明 | 是否必填 |
|---|---|---|
| `SECRET_KEY` | JWT 签名密钥，生产必须替换 | 是 |
| `MYSQL_*` / `REDIS_*` / `QDRANT_*` | 基础设施连接信息 | 是 |
| `LLM_CHAIN` | 模型降级顺序，如 `amd,zhipu,deepseek` | 否 |
| `*_API_KEY` | 各厂商密钥，**留空即跳过该厂商** | 否 |
| `QQ_BOT_APP_ID` / `QQ_BOT_APP_SECRET` | QQ 开放平台凭证 | 否（不填则机器人不启动） |
| `EMAIL_SMTP_*` | 发验证码用的 SMTP | 否 |
| `MCP_KEY_PEPPER` | MCP Key 哈希盐 | 启用网关时必填 |
| `PUBLIC_WEB_BASE_URL` | 二维码/通知链接用的站点地址 | 是 |

> 安全约定：**所有密钥只放在本地 `.env`，`.env` 已在 `.gitignore` 中；仓库与提交包只含 `.env.example`。**
> 未配置外部 AI 密钥时，系统自动跳过该厂商并使用规则/模板能力，不会崩溃。

---

## 九、安全与隐私边界

- 不提交：`.env`、AppSecret、数据库密码、token、真实 openid、上传文件、构建产物；
- 密码使用 bcrypt 存储；会话存 Redis，支持强制下线；
- 登录、入班、上传、邀请码重置等接口均有限流；
- 学生接口不下发正确答案；
- AI 只读取 Key 所绑定班级的数据，越权返回 `40301`。

---

## 十、已知限制（如实说明）

1. 学情报告中的"趋势"需要至少 3 次作答，数据不足时明确显示"数据不足"，不生成虚构曲线；
2. QQ 主动群通知依赖群主在手机 QQ 中开启"机器人主动发言"权限，未开启时会返回真实权限错误；
3. 邮件验证码依赖真实 SMTP，未配置时注册流程不可完整走通（登录不受影响）；
4. 主观题 AI 初判为辅助，最终以教师复核为准；
5. 旧前端 `frontend/`、`frontend-v3/` 保留仅供对照，不再作为部署入口。

---

## 十一、提交物说明

| 内容 | 位置 |
|---|---|
| 操作录屏 | 由项目组自行录制，置于压缩包 `录屏/` 目录 |
| 项目源码与配置 | 仓库根目录（不含依赖与构建产物） |
| 项目说明文档 | 本 README + `docs/` 下设计与接口文档 |

打包脚本：`scripts/package_submission.ps1`（自动排除依赖、构建产物、上传文件与本地配置，并校验压缩包不超过 200MB）。

---

## 十二、文档索引

| 文档 | 用途 |
|---|---|
| `docs/前端接口总览-v1.md` | 前端接口契约（端点、错误码、响应结构） |
| `docs/任务包-*.md` | 迭代任务与验收记录 |
| `docs/demo/` | 演示数据与 QQ 录制脚本 |
| `docs/比赛/` | 演讲稿、提交清单 |
