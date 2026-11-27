# 青芽 SproutLearn · 二次迭代 PRD 总册

> 状态：**契约冻结 v1.1（2026-11-27 冻结收尾）**（双审 P0/P1 归零、勘误抽查通过、登录唯一化与通知路径冻结；自本版起作为开发依据）
> 版本：总册 v1.1（2026-11-25 双审返工 + 勘误批次；2026-11-27 增补 D-ITER-21/22）
> 日期：2026-11-27
> 事实基线：真实仓库 `E:\ai-dev-projects\SproutLearn`，`main` @ `07520b1`（2026-11-27）+ 2026-11-27 工作区
> 上游依据：`docs/青芽二次迭代设计纪要（初稿）.md`（方向已冻结）、`docs/任务包-01-PRD总册与MA分册.md`
> 下游分册：`docs/prd/PRD-MA-账号体系.md`（已升 v1.1），M0–M3 分册待按第 6 章顺序编写

---

## 0. 文档定位与阅读约定

### 0.1 本册解决什么问题

二次迭代涉及账号体系、向量地基、MCP 网关、悬浮助手、确认动作、外部工作台六个方向。若各分册各自定义响应体、时间口径、限流键、权限判定位置与流式事件，会出现三类必然事故：

1. 同一业务在悬浮球（REST）与外部 Agent（MCP）两套入口行为漂移；
2. 主体 ID 被 LLM 作为入参传入，形成越权通道；
3. 时间、限流、审计口径不一致，导致演示数据与线上行为对不上。

本册只做三件事：**登记已冻结决策、冻结全局契约、划定各分册边界**。具体接口、表结构、页面规格由分册展开。

### 0.2 术语

| 术语 | 含义 |
|---|---|
| 主体（subject） | 账号体系中的唯一身份实体；二次迭代后以邮箱锚定，落库为 `student.id` / `teacher.id` |
| 激活班级（active class） | 学生当前会话选中的班级；沿用会话中的单值 `class_id`，只改语义不改字段 |
| 入班关系（enrollment） | 学生与班级的多对多关系，落库 `class_enrollment` |
| 个人域 | 只能访问当前主体自身数据的工具层 |
| 管理域 | 教师对其**自有班级**范围内数据的工具层 |
| 两个入口 | 悬浮球 REST/SSE 入口、外部 Agent 的 MCP 入口 |
| 冻结 | 已由指挥官 2026-11-25 拍板，变更必须走第 2.3 节流程 |

### 0.3 引用格式

- 代码引用统一写 `路径:行号`；行号基于 2026-11-25 工作区，漂移时以实际代码为准并在分册标注。
- 读不到或对不上的事实写「待核实」，并在第 7 章列出核实方法。
- 禁止在本套 PRD 中出现任何 SMTP 凭证、API Key、密钥、真实邮箱/手机号/姓名。

---

## 1. 迭代全景

### 1.1 两大模块

| 模块 | 面向对象 | 入口 | 一期范围 | 不做什么 |
|---|---|---|---|---|
| 模块 1：平台内置 AI 悬浮助手 | 学生、教师 | 前端悬浮球（学生端 + 教师端） | M0 地基 + M1 只读问答/查询 + 思考链可视化 | 不做自动写入、不做后台任务、不做跨班聚合 |
| 模块 2：外部 Agent 工作台 | 教师（生产效率场景） | 独立 `mcp-gateway` 容器 | M3：批量入库、题库整理、学情简报 | 不做学生侧开放、不做自然语言转 SQL |

与现有「问问小芽」的边界（设计纪要 §1，原文冻结）：

- 小芽 = 试卷内场景专用，独立限流与上下文；
- 悬浮助手 = 全平台通用，独立会话与配额；
- 二者复用 RAG 组件与鉴权组件，**不共用会话、不共用配额**。

### 1.2 里程碑地图

| 里程碑 | 目标 | 切片（可演示的最小闭环） | 依赖 | 粗估人天 |
|---|---|---|---|---|
| **M-A 账号体系** | 邮箱为唯一主体、学生多班级、验证码双轨、存量升级 | 邮箱注册 → 空状态 → 扫码/邀请码入班 → 多班切换 → 旧账号绑定升级 | 无（前置） | 12–18 |
| **M0 向量 / MCP 地基** | embedding-3 接入、Qdrant 写入与检索、MCP 网关骨架、三层权限中间件、工具调用审计表 | 文档入库产生向量 → 检索命中 → MCP 工具可被外部按 scope 调用 | M-A（主体与 API Key 归属） | 10–15 |
| **M1 悬浮助手（只读）** | 悬浮球 + SSE 流式 + 只读工具集 + 思考链可视化 | 学生问「我这次错在哪」→ 流式回答 + 工具调用可见 | M0 | 8–12 |
| **M2 确认动作 / 可观测** | 草稿确认动作、工具调用日志查询、限流与降级看板 | 生成学习计划草稿 → 用户确认 → 落业务库（仅草稿） | M1 | 8–12 |
| **M3 外部工作台** | 教师侧批量入库、题库整理、学情简报 | 教师用外部 Agent 批量导入并生成班级简报 | M2 + M-A/M0 的 API Key 体系 | 10–15 |

> 人天为区间估算，用于排期而非承诺。**2026-11-25 冻结基线为 72 人天（各里程碑取区间上限，不做 M0 spike）**；区间下限仅在复用现有 SSE、鉴权、审计组件且 Qdrant/MCP 链路调试顺利时成立。

### 1.3 依赖关系

```
M-A（账号主体 / enrollment / 会话激活班级）
  └─> M0（API Key 归属主体、工具权限依赖 subject 注入）
        └─> M1（只读工具 + SSE 会话）
              └─> M2（确认动作写草稿、审计查询）
                    └─> M3（外部 Agent 复用同一工具与 scope）
```

硬依赖只有三条：

1. M-A 不完成，M0 的 API Key 没有可归属的主体，个人域工具无法安全注入 subject；
2. M0 不完成，M1 只能做纯 LLM 闲聊，无法回答学情问题；
3. M1 的 SSE 契约不冻结，M2 的确认请求事件没有承载通道。

### 1.4 本轮明确不做

- 不做平台管理员角色、不做多教师协作、不做家长账号（技术债 TD-28，远期）；
- 不做自然语言转 SQL、不做后端代替前端执行路由跳转；
- 不做移动 App / 小程序；
- 不把二次迭代内容回流到 5 天参赛 TD 修复变更集（设计纪要 §8 范围纪律）。

---

## 2. 冻结决策登记表

### 2.1 架构决策

所有决策冻结日期均为 **2026-11-25**（D-ITER-21/22 为 2026-11-27 冻结收尾增补）。D-ITER-01～12 来源为设计纪要 §2；D-ITER-13～19 为双审派生、经指挥官 2026-11-25 追加冻结；D-ITER-21/22 为统一登录与通知路径改造派生、经指挥官 2026-11-27 拍板。D-ITER-20 本轮无登记（编号保留，后续不得复用）。

| 编号 | 决策项 | 冻结结论 | 影响分册 | 变更时须重验 |
|---|---|---|---|---|
| D-ITER-01 | Embedding 供应商 | 智谱 embedding-3，接入现有 zhipu provider 同链路，新增 `EmbeddingClient` 挂 LLM registry | M0 | LLM registry、失败降级链、向量维度 |
| D-ITER-02 | MCP 网关形态 | 独立容器 `mcp-gateway`，与 api 同仓库共享 service 层，独立 API Key 鉴权与限流 | M0/M3 | 部署编排、鉴权中间件、限流键 |
| D-ITER-03 | 学生写入边界 | 一期只读 + 学习计划草稿强确认；草稿确认后才进业务库；AI 自动写操作永久禁止 | M1/M2 | 工具清单、确认事件、审计字段 |
| D-ITER-04 | 首期演示切片 | M0（向量 + MCP 骨架 + 权限中间件）+ M1（悬浮球只读版）；M3 后排 | 全部 | 里程碑顺序与演示脚本 |
| D-ITER-05 | 账号底层锚点 | 邮箱为唯一主体标识，注册必填且唯一；`login_alias`/手机号仅为登录入口别名 | M-A/M0/M1 | 鉴权、scope、学情统计基准 |
| D-ITER-06 | 校验策略 | 注册/重置密码/换绑邮箱 = SVG 验证码 + 邮箱验证码；常规登录仅 SVG；改密、导出学情等敏感操作追加邮箱验证码 | M-A/M2 | 接口入参、前端表单、限流 |
| D-ITER-07 | 登录分阶段 | M-A 首版仅「邮箱 + 密码」；后续迭代加 `login_alias` 自动识别；手机号远期作为别名 | M-A | 登录分流逻辑、前端表单 |
| D-ITER-08 | 存量迁移 | 旧 `(class_id, student_no)` 账号登录后引导绑定邮箱升级；班内学号下沉 `class_enrollment` | M-A | 迁移脚本、兼容窗口、回滚 |
| D-ITER-09 | AI 输出形态 | 悬浮助手等 AI 响应全部 SSE 流式输出，前端 Markdown 渲染 | M1/M2/M3 | 流式契约、前端渲染 |
| D-ITER-10 | 教师身份 | M-A 同步邮箱化：`teacher.email` 必填且验证，`account` 降级为登录别名 | M-A | 教师注册/登录、存量回填 |
| D-ITER-11 | 里程碑顺序 | **M-A → M0 → M1 → M2 → M3**，不得跳跃 | 全部 | 排期与派工 |
| D-ITER-12 | 参数默认值 | 见 2.2 参数表 | M-A/M1/M2 | 接口默认值、前端倒计时、限流配置 |
| D-ITER-13 | 排期基线 | **72 人天，各里程碑取区间上限，不做 M0 spike** | 全部 | 排期、演示脚本、资源投入 |
| D-ITER-14 | 跨角色邮箱唯一性（DQ-01） | 全局唯一：各表内唯一 + 应用层跨表查重，冲突 `40914` | M-A | 注册/绑定/登录、验收 AC-MA-03 |
| D-ITER-15 | QQ 私聊班级上下文（DQ-02） | Redis `qq:active_class:{openid}`（TTL 7 天）+ 最小「切换班级」指令，**纳入 M-A** | M-A | handler 调用点、迁移 2 前置、QQ 验收 |
| D-ITER-16 | 二维码渲染位置（DQ-03） | **后端生成 SVG**，接口返回 `qr_svg`，前端零 qrcode 依赖 | M-A | 依赖清单、接口契约、前端渲染 |
| D-ITER-17 | 兼容入班接口删除时点（DQ-04） | `POST /classes/join` 与迁移 2 同期删除 | M-A | 兼容窗口、前端下线、验收 |
| D-ITER-18 | `student_no` 删除时点（DQ-05） | 迁移 2 **保留影子列**，后续版本单独删除 | M-A | 迁移设计、回滚能力 |
| D-ITER-19 | `due_at` 校验归属（DQ-06） | **并入 M-A**：创建/编辑/发布三处校验，`due_at >= now + 10min`，naive 口径 | M-A | 试卷 schema/service、错误码 40004、验收 |
| D-ITER-21 | 登录协议唯一化 | **`POST /auth/login` 仅收邮箱 + 密码 + 图形验证码**；不接受 `role`/`class_code`/`student_no`；角色由服务端按邮箱跨 `teacher`/`student` 唯一命中判定；班级码与角色 tab 永久移除；教师旧 `account` 仅走专用入口 `/auth/teacher/login` | M-A | 登录 schema、认证路由、前端登录页、错误码 |
| D-ITER-22 | 通知 `target_path` 归属 | **由后端按接收者角色生成**：教师 `/teacher/...`，学生 `/student/courses/{class_id}/homework?paper={paper_id}`；同一事件分别为师生生成各自路径；前端只校验站内绝对路径后 `router.push`，禁止拼接、映射或改写 | M-A/M2 | 通知生成点、契约类型、前端跳转、验收 |

### 2.2 冻结参数表

| 参数 | 冻结值 | 落点 |
|---|---|---|
| 花名册序号 `roster_no` | 可空 | `class_enrollment.roster_no` |
| 二维码有效期 | 10 分钟 | 签名令牌 `exp` |
| 二维码幂等 | 可重复扫描 + 确认入班 | 入班接口幂等语义 |
| 退班数据 | 全保留，关系置 `inactive` | `class_enrollment.status = 0` |
| 作业截止时间 | 必须晚于当前 ≥ 10 分钟 | 试卷创建/编辑/发布校验 |
| 时间存储 | 接口按 ISO 8601 带 `Z` 的 UTC 输出；数据库 S1 阶段仍存 `Asia/Shanghai` naive，前端本地时区渲染 | 全局契约 3.2 |
| SVG 验证码 | 一次性、TTL 5 分钟、验后即焚 | `captcha_service` |
| 邮箱验证码 | 6 位、TTL 10 分钟 | `email_code_service` |
| 邮箱验证码发送冷却 | 60 秒 | 同邮箱 |
| 邮箱验证码小时配额 | ≤ 5 条 / 邮箱 / 小时 | 同邮箱 |
| 助手限流（学生） | 10 次/日 + 10 秒冷却 | M1 |
| 助手限流（教师） | 60 次/日 | M1 |
| 助手上下文 | 10 轮 | M1 |
| QQ 私聊激活班级缓存 | 7 天（604800 秒） | `qq:active_class:{openid}` |
| 兼容入班接口 | 迁移 2 同期删除 | D-ITER-17 |
| `student_no` 影子列 | 迁移 2 保留，后续版本删除 | D-ITER-18 |
| 登录协议 | 唯一入口：邮箱 + 密码 + 图形验证码；角色服务端判定 | D-ITER-21 |
| 教师旧账号入口 | 仅 `/auth/teacher/login`（account + password），不对学生暴露 | D-ITER-21 |
| 班级码登录 | 永久移除，无兼容开关/隐藏分支 | D-ITER-21 |
| 通知 `target_path` | 后端按接收者角色生成；前端不改写 | D-ITER-22 |

### 2.3 决策变更流程

任何对 2.1 / 2.2 的修改，必须完成四步，缺一步不得进入开发：

1. **提交变更**：写明变更项、动机、是否影响已冻结结论；
2. **影响面清单**：列出引用该决策的分册章节、代码模块、接口、表结构；
3. **重验依赖**：按登记表「变更时须重验」列逐项给出结论（保留原样 / 同步修改 / 新增迁移）；
4. **登记**：在本表追加新行（旧行标记 `被 D-ITER-xx 取代`），更新时间戳与批准人，并在受影响分册顶部写变更提示。

> 只允许追加，不允许静默改写历史行；追溯链本身就是审计证据。

### 2.4 配套架构原则（同步冻结）

| 编号 | 原则 | 落地约束 |
|---|---|---|
| P-ITER-01 | 一套工具、两个入口 | 业务工具写成普通 service 函数；悬浮球走 REST/SSE，外部 Agent 走 MCP；禁止两套实现漂移 |
| P-ITER-02 | 三层权限在网关/工具层代码判定 | 公开 / 个人域（强制注入主体 ID）/ 管理域（scope 白名单）；prompt 不承载任何授权语义 |
| P-ITER-03 | 不做自然语言转 SQL | 只开放预定义参数化工具，入参 JSON Schema 白名单校验 |
| P-ITER-04 | 路由跳转不由后端执行 | 工具只返回跳转意图与 `path`，前端弹确认框后执行 |
| P-ITER-05 | 全量工具调用审计 | 新表 `ai_tool_call_log` 记录主体、角色、工具、入参摘要、出参摘要、确认结果、耗时 |

---

## 3. 全局契约约定

> 本章对 M-A 到 M3 全部分册生效。分册不得自行定义与本章冲突的响应体、时间格式、限流键或审计字段。

### 3.1 统一响应、分页、错误码

#### 3.1.1 响应体

沿用现状（`backend/app/utils/response.py:20-44`）：

```json
{
  "code": 0,
  "message": "ok",
  "data": {},
  "request_id": "由 RequestIdMiddleware 注入",
  "timestamp": "YYYY-MM-DD HH:MM:SS"
}
```

- 成功恒为 `code = 0`；业务失败使用 `ErrorCode` 枚举值，HTTP 状态码按 `DEFAULT_HTTP_STATUS` 映射（`backend/app/exceptions.py:7-80`）。
- `request_id` 必须回写响应头 `X-Request-Id`（CORS 已 expose，`backend/app/main.py:41`）。
- 新增错误码只能追加到 `ErrorCode`，禁止临时数字；每个新码必须同时登记 HTTP 状态码与前端文案。

#### 3.1.2 分页

沿用 `page_data`（`backend/app/utils/response.py:42-44`）：

```json
{"total": 0, "page": 1, "page_size": 20, "list": []}
```

- 查询参数统一 `page`（≥1）、`page_size`（1..`PAGINATION_MAX_SIZE`）；
- 排序缺省按主键或业务时间倒序，分册必须写明；禁止依赖数据库默认顺序。

#### 3.1.3 错误码分区（后续分册分配规则）

| 区段 | 用途 | 现状 |
|---|---|---|
| 40001–40099 | 参数与验证码类 | 已用 40001；M-A 追加验证码类 |
| 40101–40199 | 未认证 | 已用 40101–40103 |
| 40301–40399 | 角色/班级/绑定状态 | 已用 40301–40305；M-A 追加绑定引导 |
| 40401–40499 | 资源不存在 | 已用 40401 |
| 40901–40999 | 冲突与状态机 | 已用 40901–40913；M-A 追加邮箱/入班冲突 |
| 41301–41399 / 41501 / 422xx | 文件与解析 | 保持 |
| 42901–42999 | 限流与配额 | 已用 42901；M-A 追加验证码配额 |
| 50001 / 50301–50399 | 内部与依赖 | 已用 50001、50301；M-A 追加邮件发送失败 |

### 3.2 时间与时区

#### 3.2.1 目标口径

- **存储**：数据库统一存 UTC（`DATETIME`，无时区后缀，但语义为 UTC）。
- **传输**：接口返回 ISO 8601 带 `Z` 的 UTC 字符串，例如 `2026-11-25T04:30:00Z`。
- **渲染**：前端按浏览器本地时区渲染；教师/学生看到的截止时间必须是本地时间。
- **业务校验**：一律在服务端按 UTC 比较，禁止依赖前端传值。

#### 3.2.2 现状与迁移策略

现状（设计纪要 §5.2 B5）：全项目使用 naive datetime（`now_naive`），`Settings.tz = "Asia/Shanghai"`（`backend/app/config.py:153`），前后端时区口径未契约化。

迁移必须分三步，禁止一步切换：

| 阶段 | 动作 | 验收 |
|---|---|---|
| S1 冻结写入口径 | 所有新写入仍按 `now_naive()`（Asia/Shanghai），但在序列化层统一标注偏移量；接口新增 `time_contract: "utc_v1"` 能力标记 | 前端能识别并正确本地化 |
| S2 双读兼容 | 数据库新增列不再以本地时间写入；历史行保留原值，读取时按 `APP_TZ` 解释后转 UTC 输出 | 历史数据展示不偏移 |
| S3 物理切换 | 一次性迁移历史 `DATETIME` 值减去时区偏移，写入 UTC；切换后 `now_naive` 改为 `now_utc` | 迁移前后同一时刻渲染一致 |

> **本轮只冻结策略，不在 M-A 执行 S1–S3 的数据迁移。** M-A 的 `due_at` 校验在现有 naive 口径内实现「≥ 当前 + 10 分钟」，并在接口返回中补充 `due_at_utc` 字段供后续切换；时间物理切换单独立项，见第 7 章待核实项。

#### 3.2.3 强制规则

1. 任何接口不得返回无时区标记的时间字符串作为**新增**字段；存量字段保持兼容。
2. 前端不得用 `new Date("YYYY-MM-DD HH:MM:SS")` 直接解析后端时间（Safari 行为不一致），必须走统一 `parseServerTime()` 工具。
3. 截止时间规则：创建/编辑/发布三处均校验 `due_at >= now + 10min`；编辑时若已有学生作答，只允许延后，不允许提前到当前时间之前。**M-A 分册 §4.16 为唯一落点，错误码 `40004 DUE_AT_INVALID`**（D-ITER-19）。

### 3.3 限流键命名与 Redis Key 规范

#### 3.3.1 现状

统一工厂 `backend/app/utils/cache_keys.py`，业务代码禁止手拼 Key。滑动窗口实现 `backend/app/middleware/rate_limit.py:82-109`，Redis 故障时降级为进程内固定窗口。

#### 3.3.2 命名规范

格式：`<域>:<对象>:<限定>[:<时间片>]`，全小写，冒号分隔，禁止空格与中文。

| 前缀 | 用途 | 示例 |
|---|---|---|
| `session:` | 登录会话 | `session:{jti}` |
| `jwt:` | 黑名单 | `jwt:blacklist:{jti}` |
| `login:` | 登录失败计数 | `login:fail:{account}` |
| `rate:` | 通用限流 | `rate:login:{ip}` |
| `captcha:` | SVG 验证码 | `captcha:{captcha_id}` |
| `email:` | 邮箱验证码/冷却/配额 | `email:code:{purpose}:{email_hash}` |
| `enroll:` | 入班令牌与幂等 | `enroll:qr:{token_hash}` |
| `qq:` | QQ 绑定 | `qq:bind:code:{code}` |
| `lock:` | 分布式锁 | `lock:parse:{doc_id}` |
| `bot:` | 机器人会话 | `bot:chat:{openid}` |
| `ask:` | 小芽配额 | `ask:sprout:daily:{student_id}:{date}` |
| `ai:` | 悬浮助手配额 | `ai:assistant:daily:{role}:{subject_id}:{date}` |
| `mcp:` | MCP 网关限流 | `mcp:rate:{api_key_id}:{minute}` |

#### 3.3.3 强制规则

1. 新 Key 必须先在 `cache_keys.py` 注册常量与工厂函数，再使用；
2. 含邮箱、手机号、令牌的 Key **必须哈希后入键**（`sha256` 或 HMAC），禁止明文；
3. 所有 Key 必须设 TTL，禁止永久键（会话黑名单按剩余寿命设 TTL）；
4. 限流键与业务键分域，禁止复用同一前缀导致误删；
5. 限流阈值只能来自 `Settings`，禁止在业务代码写死。

### 3.4 审计日志字段规范

#### 3.4.1 现有账号审计

`account_audit_log`（`backend/app/models/account_audit_log.py`）字段：`actor_role`、`actor_id`、`target_role`、`target_id`、`class_id`（可空）、`action`、`result`、`request_id`、`created_at`。

规则：

- 只记录动作与结果，**禁止记录密码、验证码、令牌、完整邮箱**；需要定位主体时用 ID；
- `action` 采用 `域_动作` 小写下划线，例如 `class_archive`、`student_disable`、`email_bind`；
- 失败也要落审计（`result = "failed"`），不得只记成功；
- 审计写入必须与业务事务同提交，禁止异步队列（当前无队列基础设施）。

#### 3.4.2 新增工具调用审计（M0 建表，**M0 起写入**）

> 2026-11-27 订正：原写「M1 起写入」，与 M0 分册 AC-44/47（M0 即写审计）冲突。裁决为 **M0 即写**——MCP 网关一旦上线即产生审计，否则 M0 阶段工具调用无痕。

`ai_tool_call_log` 字段契约（M0 分册细化 DDL）：

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | BIGINT UNSIGNED PK | |
| `subject_role` | VARCHAR(8) | `teacher` / `student` |
| `subject_id` | BIGINT UNSIGNED | 由鉴权注入，不来自 LLM |
| `entry` | VARCHAR(16) | `floating` / `mcp` |
| `tool_name` | VARCHAR(64) | 注册表中的工具名 |
| `args_digest` | VARCHAR(512) | 入参摘要，敏感字段脱敏 |
| `result_digest` | VARCHAR(512) | 出参摘要 |
| `confirm_result` | VARCHAR(16) | `none` / `approved` / `rejected` / `expired` |
| `status` | VARCHAR(16) | `ok` / `denied` / `error` |
| `error_code` | INT NULL | 失败时的业务码 |
| `elapsed_ms` | INT UNSIGNED | |
| `created_at` | DATETIME | UTC |

强制：`subject_id` 只能由鉴权上下文写入；工具入参中若出现主体 ID 字段，直接判 `denied` 并记录。

### 3.5 ID、软删与归档约定

现状不统一（设计纪要 §5.3 第 3 条），本轮统一如下，工具层必须适配：

| 形态 | 现有实现 | 工具层过滤约定 |
|---|---|---|
| 题目软删 | `question.deleted_at` | 默认过滤 `deleted_at IS NULL` |
| 班级归档 | `class.status = 0` | 默认只查 `status = 1`；显式查归档需管理域权限 |
| 学生停用 | `student.status = 0` | 个人域查询直接拒绝；管理域列表可显式包含 |
| 入班退班 | M-A 新增 `class_enrollment.status` | 只读工具默认 `status = 1` |

禁止在工具实现里各自写过滤条件；M0 提供统一 `visible_scope()` 辅助函数。

---

## 4. 三层权限矩阵

### 4.1 分层定义

| 层 | 判定依据 | 主体 ID 来源 | 典型工具 |
|---|---|---|---|
| 公开层 | 无需登录或仅需登录态、不涉及个人数据 | 不注入 | 平台帮助、公开文档目录、课程简介 |
| 个人域 | 登录态 + 主体自身数据 | **鉴权上下文强制注入** | 我的试卷、我的成绩、我的成长记录 |
| 管理域 | 登录态 + 教师角色 + 班级归属 | 鉴权注入教师 ID，班级 ID 走 scope 白名单 | 班级花名册、班级学情、批量入库 |

### 4.2 红线（不可协商）

1. **主体 ID 由鉴权注入，禁止 LLM 传参。** 工具签名中不出现 `student_id` / `teacher_id` 入参；若模型生成该字段，网关直接拒绝并记审计。
2. **班级 ID 只能来自 scope 白名单。** 教师工具只接受其 `require_owned_class` 校验通过的 `class_id`；MCP 入口的 scope 中声明的班级集合是唯一来源。
3. **prompt 不承载授权。** 任何「你是管理员/你可以读取全部班级」式提示词都不改变判定结果。
4. **工具不得返回跨主体 PII。** 学生姓名在管理域可返回；邮箱、手机号、令牌一律不返回。
5. **写操作必须走确认动作。** 一期唯一允许的写是学习计划草稿，且必须 `confirm_request` → 用户确认 → 落草稿表。

### 4.3 权限矩阵

> 图例：✅ 允许；⛔ 禁止；🔒 需确认；— 不适用。
> 「REST」= 悬浮球入口（JWT）；「MCP」= 外部 Agent 入口（API Key + scope）。

#### 4.3.1 公开层

| 工具类别 | 教师 REST | 教师 MCP | 学生 REST | 学生 MCP | 禁止动作 |
|---|---|---|---|---|---|
| 平台帮助 / 使用说明 | ✅ | ✅ | ✅ | ✅ | 读取任何账号数据 |
| 公开课程/文档目录 | ✅ | ✅ | ✅ | ✅ | 读取未发布文档正文 |
| 健康与版本信息 | ✅ | ✅ | ✅ | ✅ | 暴露内部配置、连接串 |

#### 4.3.2 个人域

| 工具类别 | 教师 REST | 教师 MCP | 学生 REST | 学生 MCP | 禁止动作 |
|---|---|---|---|---|---|
| 我的试卷 / 作答记录 | ✅ | ✅ | ✅ | ✅ | 传 `student_id` 查他人 |
| 我的成绩与讲评 | ✅ | ✅ | ✅ | ✅ | 跨班聚合 |
| 我的成长记录 / XP | — | — | ✅ | ✅ | 修改 XP |
| 我的班级列表 | ✅ | ✅ | ✅ | ✅ | 查询未入班班级详情 |
| 我的通知 | ✅ | ✅ | ✅ | ✅ | 读取他人通知 |

#### 4.3.3 管理域

| 工具类别 | 教师 REST | 教师 MCP | 学生 REST | 学生 MCP | 禁止动作 |
|---|---|---|---|---|---|
| 班级花名册 | ✅ | ✅ | ⛔ | ⛔ | 学生读取他班名单 |
| 班级学情统计 | ✅ | ✅ | ⛔ | ⛔ | 跨教师班级聚合 |
| 题库 / 试卷只读查询 | ✅ | ✅ | ⛔ | ⛔ | 查询非自有班级 |
| 批量文档入库 | ✅ | ✅ | ⛔ | ⛔ | 学生触发写操作 |
| 学习计划草稿生成 | 🔒 | 🔒 | 🔒 | 🔒 | 未经确认直接写业务库 |
| 成绩修改 / 删除试卷 | ⛔ | ⛔ | ⛔ | ⛔ | 任何入口均禁止（一期） |

### 4.4 两个入口的等价性

同一工具在 REST 与 MCP 的**业务结果必须一致**，差异只在鉴权载体与限流键：

| 维度 | REST（悬浮球） | MCP（外部工作台） |
|---|---|---|
| 凭证 | `Authorization: Bearer <JWT>` | `X-API-Key` + scope |
| 主体来源 | `CurrentUser.user_id` | API Key 绑定的 `subject_id` |
| 限流键 | `ai:assistant:daily:{role}:{subject_id}:{date}` | `mcp:rate:{api_key_id}:{minute}` |
| 审计 `entry` | `floating` | `mcp` |
| 工具实现 | 同一个 service 函数 | 同一个 service 函数 |

MCP 的 API Key 表与 scope 枚举在 M0 分册定义；M-A 只保证主体模型可被引用（`student.id` / `teacher.id` 稳定、邮箱唯一）。

### 4.5 越权拦截落点

| 检查 | 落点 | 失败返回 |
|---|---|---|
| 未登录 / 会话失效 | `get_current_user`（`backend/app/deps.py:56-129`） | 40101 / 40102 |
| 角色不符 | `require_teacher` / `require_student`（`deps.py:164-175`） | 40301 |
| 班级归属 | `require_owned_class`（`backend/app/services/class_service.py:34-41`） | 40302 |
| 班级归档 | `require_active_class` 与各 service 显式校验 | 40305 |
| 入班关系存在性 | M-A 新增：请求级校验（见 M-A 分册 §7） | 40916 |
| 工具未注册 | M0 网关注册表 | 43004 |
| scope 不足 / 入参含越权字段 / 跨班资源 | M0 网关 + `visible_scope()` | 43006 |
| LLM 传入主体 ID（个人域跨主体） | M0 工具层 | 43003 + 审计 `denied` |

> 分工（D-ITER 裁决，2026-11-27）：`40301` **仅**表示角色无此入口；`40302` **仅**表示班级归属不符（含不在 Key scope）；缺 scope、入参越权字段、跨班子资源统一 `43006`；个人域跨主体统一 `43003`（M1 可达，M0 无入口）。三者不得混用，详见 M0 分册 §5.5。

---

## 5. 流式输出契约（SSE）

> 适用于悬浮助手（M1）、外部 Agent 的流式回传（M3），以及后续任何 AI 响应。现有「题目讲评」流（`backend/app/routers/questions.py` + `frontend-v3/src/api/questions.ts:56-112`）已使用 `meta` / `delta` / `done` 三事件，本契约是其超集，向后兼容。

### 5.1 传输约定

- 请求：`POST`，`Accept: text/event-stream`；鉴权头同普通接口。
- 响应头：`Content-Type: text/event-stream; charset=utf-8`、`Cache-Control: no-cache`、`X-Accel-Buffering: no`（Nginx 不缓冲）。
- 编码：每个事件 `event: <type>\ndata: <json>\n\n`；JSON 必须单行。
- 心跳：每 15 秒发送注释行 `: ping\n\n`，防止反代超时断链。
- 终止：一次流必须且只能以一个 `done` 或一个 `error` 结束；之后服务端关闭连接。

### 5.2 事件类型枚举

| 事件 | 方向 | 说明 | 是否必需 |
|---|---|---|---|
| `meta` | 服务端→客户端 | 流元信息，必须先于其他事件 | 必需（首个） |
| `thinking` | 服务端→客户端 | 思考/编排步骤摘要 | 可选 |
| `tool_call` | 服务端→客户端 | 工具调用开始 | 可选 |
| `tool_result` | 服务端→客户端 | 工具调用结果摘要 | 可选 |
| `delta` | 服务端→客户端 | 正文增量（Markdown 片段） | 可选 |
| `confirm_request` | 服务端→客户端 | 请求用户确认写操作 | 可选 |
| `error` | 服务端→客户端 | 终止性错误 | 终止事件之一 |
| `done` | 服务端→客户端 | 正常结束 | 终止事件之一 |

### 5.3 事件 JSON Schema

#### `meta`

```json
{
  "type": "object",
  "required": ["request_id", "conversation_id", "model"],
  "properties": {
    "request_id": {"type": "string"},
    "conversation_id": {"type": "string"},
    "model": {"type": "string"},
    "engine": {"type": "string"},
    "policy_version": {"type": "string"},
    "degraded": {"type": "boolean"}
  },
  "additionalProperties": false
}
```

#### `thinking`

```json
{
  "type": "object",
  "required": ["step", "text"],
  "properties": {
    "step": {"type": "integer", "minimum": 1},
    "text": {"type": "string", "maxLength": 2000}
  },
  "additionalProperties": false
}
```

> `thinking` 只放编排摘要（「正在查询你的最近一次作答」），**禁止**输出模型原始思维链、系统提示词、工具密钥。

#### `tool_call`

```json
{
  "type": "object",
  "required": ["call_id", "tool_name"],
  "properties": {
    "call_id": {"type": "string"},
    "tool_name": {"type": "string"},
    "arguments_summary": {"type": "object"},
    "layer": {"enum": ["public", "personal", "management"]}
  },
  "additionalProperties": false
}
```

> `arguments_summary` 只放可展示参数（如「班级：高一(3)班」），禁止放主体 ID、令牌、完整邮箱。

#### `tool_result`

```json
{
  "type": "object",
  "required": ["call_id", "status"],
  "properties": {
    "call_id": {"type": "string"},
    "status": {"enum": ["ok", "denied", "error"]},
    "summary": {"type": "string", "maxLength": 1000},
    "elapsed_ms": {"type": "integer", "minimum": 0}
  },
  "additionalProperties": false
}
```

#### `delta`

```json
{
  "type": "object",
  "required": ["content"],
  "properties": {"content": {"type": "string"}},
  "additionalProperties": false
}
```

> `delta.content` 是 Markdown 片段，前端累加后统一渲染；禁止前端逐片断解析 DOM。

#### `confirm_request`

```json
{
  "type": "object",
  "required": ["confirm_id", "action", "expires_in"],
  "properties": {
    "confirm_id": {"type": "string"},
    "action": {"type": "string"},
    "preview": {"type": "object"},
    "expires_in": {"type": "integer", "minimum": 30}
  },
  "additionalProperties": false
}
```

#### `error`

```json
{
  "type": "object",
  "required": ["code", "message", "retryable"],
  "properties": {
    "code": {"type": "integer"},
    "message": {"type": "string"},
    "retryable": {"type": "boolean"}
  },
  "additionalProperties": false
}
```

#### `done`

```json
{
  "type": "object",
  "required": ["finish_reason"],
  "properties": {
    "finish_reason": {"enum": ["stop", "length", "aborted", "confirm_pending"]},
    "elapsed_ms": {"type": "integer", "minimum": 0},
    "degraded": {"type": "boolean"},
    "usage": {"type": "object"}
  },
  "additionalProperties": false
}
```

### 5.4 顺序与状态机

```
meta → (thinking | tool_call → tool_result | delta)* → (done | error)
```

- `tool_call` 必须与同名 `tool_result` 成对；未成对即视为流异常；
- `confirm_request` 之后必须立即 `done`（`finish_reason = "confirm_pending"`），不得继续输出正文；
- 任何事件字段校验失败，客户端丢弃该事件并记录一次前端埋点，不得中断整流。

### 5.5 断线、重连与降级

| 场景 | 行为 |
|---|---|
| 客户端主动取消 | `AbortController.abort()`；服务端检测断开后停止 LLM 调用并记审计 `aborted` |
| 网络中断（只读回答） | 前端提示「回答中断」，提供「重试」按钮；重试是**新请求**，不复用被中断的流 |
| 网络中断（含 confirm_request） | 确认请求作废；用户重试后重新生成确认 |
| 服务端 LLM 不可用 | 发 `error`：`code = 50301`、`retryable = true`；前端提示稍后重试 |
| 限流命中 | 发 `error`：`code = 42901`、`retryable = false`；前端展示剩余配额 |
| 工具超时 | `tool_result.status = "error"` + 正文说明降级；流继续，不整体失败 |
| Redis / 会话失效 | HTTP 401，不进入 SSE；前端跳登录 |
| 不支持 SSE 的客户端 | 不提供非流式回退（D-ITER-09 冻结「全部流式」）；前端必须实现 fetch + `getReader()` |

> 断线重连**不允许**自动重放写操作；只读回答的重试必须是新请求并重新鉴权。

### 5.6 与现有讲评流的关系

现有讲评流事件为 `meta` / `delta` / `done`（`frontend-v3/src/api/questions.ts:93-99`），字段子集与本契约兼容。M1 起新增的 `thinking` / `tool_*` / `confirm_request` / `error` 由悬浮助手使用；讲评流不强制改造，但新增字段必须遵守 5.3 的 `additionalProperties: false`。

### 5.7 已知缺口（B-12，由 M0/M1 分册补齐）

以下四项**不在总册冻结**，M-A 不涉及；M0/M1 分册编写时必须给出明确结论，否则不得进入开发：

| # | 缺口 | 归属 | 需回答的问题 |
|---|---|---|---|
| 1 | 读超时阈值 | M1 | 首字节超时、事件间隔超时、服务端 LLM 超时分别取多少；超时后发 `error` 还是直接断流 |
| 2 | `meta` 失败断流 | M1 | 首个事件生成/发送失败时，是否允许无 `meta` 直接 `error`；是否重试；客户端如何区分「未开始」与「已中断」 |
| 3 | `confirm_id` 状态机 | M2 | 生成、幂等键、过期时间、重复确认、并发确认、确认后写失败的处理 |
| 4 | strict schema 适用范围 | M1 | `additionalProperties: false` 只约束 M1+ 新流；现有讲评流是否回填、何时回填 |

> 这四项是复审时明确允许延后的内容，不属于 M-A 返工遗漏；但 M1/M2 分册若跳过，双审不予放行。

---

## 6. 分册目录骨架与编写顺序

### 6.1 编写顺序

1. **M-A 账号体系**（本任务详写）
2. M0 向量 / MCP 地基
3. M1 悬浮助手
4. M2 确认动作 / 可观测
5. M3 外部工作台

每册完成后必须先过双审，再进入下一册；禁止并行编写互相依赖的分册。

### 6.2 分册骨架

#### `docs/prd/PRD-M0-向量与MCP地基.md`（提纲，不展开）

1. 向量链路：embedding-3 客户端、批量写入、维度与集合、失败重试与降级到关键词检索；
2. `knowledge_chunk.vector_id` 写入与回填；
3. MCP 网关：容器、协议版本、工具注册表、API Key 表与 scope 枚举；
4. 三层权限中间件与主体注入；
5. `ai_tool_call_log` DDL 与写入时机；
6. 工具清单（只读）与 JSON Schema；
7. 验收：检索命中率、越权用例、审计完整性。

#### `docs/prd/PRD-M1-悬浮助手.md`（提纲）

1. 前端悬浮球组件与路由无关的全局挂载；
2. SSE 客户端（复用 `questions.ts` 范式）与 Markdown 渲染；
3. 只读工具集与配额（学生 10/日 + 10 秒冷却，教师 60/日）；
4. 上下文 10 轮与「问问小芽」隔离；
5. 思考链可视化与错误降级；
6. 验收：流式完整性、配额命中、越权拦截。

#### `docs/prd/PRD-M2-确认动作与可观测.md`（提纲）

1. 学习计划草稿表与确认状态机；
2. `confirm_request` 前后端交互；
3. 审计查询接口（管理域）；
4. 敏感操作追加邮箱验证码；
5. 验收：确认超时、重复确认幂等、审计可追溯。

#### `docs/prd/PRD-M3-外部工作台.md`（提纲）

1. 外部 Agent 接入流程与 API Key 生命周期；
2. 批量入库、题库整理、学情简报三类工具；
3. scope 白名单与班级边界；
4. 验收：跨班拒绝、批量任务可中断、结果可审计。

### 6.3 分册统一模板

每册必须包含：范围与非目标、冻结决策引用、数据模型/DDL、接口契约、服务设计、前端规格、验收标准、风险与回滚、待核实项。缺任一节不得提交双审。

---

## 7. 事实基线与待核实项

### 7.1 已核实事实（2026-11-27 工作区实测）

| 事实 | 证据 |
|---|---|
| 28 张业务表 | `backend/app/models/` 下 28 个 `__tablename__` |
| 12 个业务路由模块、74 个路由装饰器 | `backend/app/routers/`；`grep -rhoE "@router\.(get\|post\|put\|patch\|delete)"` |
| `class_id` 引用：`backend/app` 63 文件 748 处；`backend` 全量 94 文件 923 处；`frontend-v3/src` 28 文件 216 处 | `grep -rl/-ro` 实测；前端为 `class_id|classId` 联合检索口径 |
| 教师 `email` 可空、非唯一、长度 `VARCHAR(120)`；`account` 唯一 | `backend/app/models/teacher.py:10-21`；`deploy/db/schema.sql:15` |
| 学生/QQ 绑定外键名 | `fk_student_class`、`fk_binding_class`（`deploy/db/schema.sql:112,175`） |
| Qdrant 镜像 | `qdrant/qdrant:v1.12.4`（`deploy/docker-compose.yml:41`） |
| 学生与班级 1:1：`student.class_id NOT NULL`，唯一键 `(class_id, student_no)` | `backend/app/models/student.py:10-19` |
| QQ 绑定携带 `class_id NOT NULL` | `backend/app/models/qq_binding.py:29-32` |
| 会话 `class_id` 来自 Redis 会话，非 JWT 强校验 | `backend/app/deps.py:95-102`；`backend/app/services/auth_service.py:45-65` |
| 归档班级按 `Student.class_id` 批量递增 `auth_version` | `backend/app/services/class_service.py:308-313` |
| 无 SVG 验证码模块、无邮件 service、Settings 未接 SMTP 字段 | 全仓检索 `captcha` / `smtp` / `EMAIL_SMTP` 均无业务代码命中；`backend/app/config.py` 无对应字段 |
| 既有 SSE 消费范式 | `frontend-v3/src/api/questions.ts:56-112` |
| 迁移头为 `0013_announcement_notice` | `backend/alembic/versions/0013_announcement_notice.py:10` |
| 统一登录协议 | `/auth/login` 仅 `email/password/captcha_id/captcha_code`（`extra="forbid"`）；`/auth/student/login` 404；教师旧账号保留 `/auth/teacher/login` | `backend/app/schemas/auth.py:123`、`backend/app/routers/auth.py:41,50`；`test_login_unified.py` |
| 存量影响面 | `student.email IS NULL OR email_verified = 0` = **109**；`email IS NULL` 者统一入口不可登录，属已知取舍 | `docs/派工-统一登录与通知路径-P13.md`；M-A §9.2 |
| 测试现状：33 个测试文件、159 个测试函数；2026-11-27 全量 pytest **173 passed**、ruff 全绿；前端 e2e **16/16** | `backend/tests/` 实测；`docs/派工-统一登录与通知路径-P13.md`（2026-11-27） |
| 统一响应含 `timestamp` 字段 | `backend/app/utils/response.py:20-39` |

### 7.2 待核实项

| 编号 | 事项 | 影响 | 核实方法 |
|---|---|---|---|
| V-01 | `student.class_id` 引用的精确调用面（哪些是读、哪些是写） | 决定迁移 2 的删除顺序 | 对 63 个文件逐个标注读写；优先 `repositories/` 与 `services/` |
| V-02 | QQ C2C 消息在 `qq_binding.class_id` 移除后如何确定班级上下文 | M-A 去班级化方案 | **已静态清点 8 行引用（M-A §2.4.2）；剩余运行时五链路验收** |
| V-03 | 现网 `teacher.email` 是否存在重复/非法值 | 教师邮箱唯一化前置 | **迁移前强制闸门 1**（M-A §3.5） |
| V-04 | ~~前端是否有可用的二维码渲染依赖~~ | ~~扫码入班前端方案~~ | **已关闭：DQ-03 冻结为后端 SVG，前端零 qrcode 依赖（M-A §6.5）** |
| V-05 | `attempt_service` 截止时间截断的精确行号 | M-A 时间校验联动 | 读 `backend/app/services/attempt_service.py` 提交路径 |
| V-06 | 历史 `DATETIME` 是否全部为 Asia/Shanghai 写入 | 3.2 的 S3 物理切换 | **迁移前强制闸门 2**（M-A §3.5）：抽样 20 行比对部署时区/审计日志/文件时间 |

---

## 8. 变更记录

| 版本 | 日期 | 编号 | 变更 |
|---|---|---|---|
| v1.0 | 2026-11-25 | — | 首版：迭代全景、冻结决策登记、全局契约、三层权限矩阵、SSE 契约、分册骨架 |
| v1.1 | 2026-11-25 | B-03 | §2.1 补登 D-ITER-13～19（72 人天基线、DQ-01～05、due_at 并入 M-A）；§1.2 明确基线 72、不做 M0 spike |
| v1.1 | 2026-11-25 | B-01 | V-04 关闭：DQ-03 冻结为后端 SVG，总册不再保留「前端二维码库」口径 |
| v1.1 | 2026-11-25 | B-12 | §5.7 新增 SSE 四项已知缺口，明确归属 M1/M2，M-A 不展开 |
| v1.1 | 2026-11-25 | B-08 | §3.2.3 截止时间规则指向 M-A §4.16 与 `40004` |
| v1.1 | 2026-11-25 | A-N1 | §7.1 注明前端 28/216 为 `class_id|classId` 联合检索口径 |
| v1.1 | 2026-11-25 | A-N2 | §7.1 补 Qdrant 镜像全名 `qdrant/qdrant:v1.12.4`、教师 email 长度、外键名 |
| v1.1 | 2026-11-25 | A-U1 | 删除无出处的历史通过数，改为「待全量 pytest 实测替换」 |
| v1.1 | 2026-11-25 | A-U2 | V-03/V-06 改为迁移前强制闸门，指向 M-A §3.5 |
| v1.1 | 2026-11-25 | 勘误 | 2026-11-25 勘误批次（R-01/R-02/R-03/40915 标注）仅在 M-A 分册落笔，本册无内容变更；M-A AC 总数 81→84 |
| v1.1 | 2026-11-27 | D-ITER-21 | §2.1 增登录协议唯一化；§2.2 增登录协议/教师旧账号入口/班级码移除参数；M-A §1.1、§4.5 同步 |
| v1.1 | 2026-11-27 | D-ITER-22 | §2.1 增通知 `target_path` 归属；§2.2 增「后端按角色生成、前端不改写」参数；M-A AC-MA-89 覆盖 |
| v1.1 | 2026-11-27 | 收尾 | M-A 接口 20→21、AC 85→89；「109 名未绑定学生不可登录」为已知取舍，登记于 M-A §9.2（空邮箱彻底不可登录，未验证受 G2 限制）；总册状态改「契约冻结 v1.1」 |

---

## 附录 A：本册引用的代码位置索引

| 主题 | 位置 |
|---|---|
| 统一响应 | `backend/app/utils/response.py:20-44` |
| 错误码 | `backend/app/exceptions.py:7-80` |
| 鉴权依赖 | `backend/app/deps.py:56-175` |
| 会话签发 | `backend/app/services/auth_service.py:45-65` |
| 班级守卫 | `backend/app/services/class_service.py:34-49` |
| 仓储作用域 | `backend/app/repositories/base.py:31-37` |
| 限流实现 | `backend/app/middleware/rate_limit.py:82-109` |
| Redis Key 工厂 | `backend/app/utils/cache_keys.py` |
| 配置 | `backend/app/config.py:14-229` |
| SSE 消费范式 | `frontend-v3/src/api/questions.ts:56-112` |
| 前端路由 | `frontend-v3/src/router/index.ts:15-264` |
