# 青芽 SproutLearn · 新前端设计 Demo（frontend-next）

独立目录的“破而后立”候选：只做 4 个页面/场景，验证“一屏一个主任务”的信息组织方式。
**不接主站、不修改 `frontend-v3/`、不修改后端**；所有接口均为只读，数据不足处使用带 `DEMO` 标记的占位数据。

## 启动

```bash
cd E:/temporary-work/frontend-next
npm install
npm run dev
# http://127.0.0.1:5274
```

- 端口 **5274**；`/api` 反向代理到 `http://127.0.0.1:8000`（可用 `VITE_API_TARGET` 覆盖）。
- 技术栈：Vue 3 + TypeScript + Vite + TailwindCSS v4；**未引入任何 UI 组件库**。
- 图表：12 周热力图用 CSS Grid + `aspect-ratio` 绘制，迷你得分趋势用纯 SVG `Sparkline`；
  移动端不整体缩放文字。
- 导航：大屏是一块离边缘 20–22px 的 236px 深色悬浮侧栏（品牌 / 学习空间 / 5 项导航 / 用户）；
  移动端收起为底部“当前位置 + 导航”触发条，点开是底部抽屉菜单，不再占用常驻 tab 栏。
  “今日待办”“学习节奏”是工作台页内锚点，跨页进入也会在组件就绪后自动定位。

## 页面

| 路由 | 页面 | 核心问题 |
|---|---|---|
| `/login` | 登录 | 一屏完成，邮箱 + 密码 + 图形验证码 |
| `/workbench` | 学生工作台 | 今天该做什么 + 今日待办/日历 + 近 12 周节奏 + 小芽对话 |
| `/course/96` | 课程详情 | 这门课的作业、成绩、薄弱点 |
| `/workbench?assistant=1` | AI 助手 | 工作台内常驻侧栏；移动端为底部抽屉，不独立成页 |

## 登录与数据

- 登录调用真实接口：`GET /api/v1/auth/captcha` → `POST /api/v1/auth/login`，成功后拉 `/auth/me`。
- 演示入口「先看看设计演示」只写入本地演示会话，不伪造登录成功；所有演示数据在界面明确标注 `DEMO`。
- 工作台读取 `/me/workbench`、`/me/activity?weeks=12`；课程页读取 `/me/classes`、`/classes/{id}/papers`。
  接口不可用或字段不足时，按块降级到 `src/lib/demo.ts` 的占位数据，并在对应区块保留 `DEMO` 标记。
- 热力图与月历的“练习点”来自 `/me/activity`，月历的“截止点”来自 `/me/workbench` 的 `pending`；
  今日待办的勾选只是页面内交互（`aria-pressed`），刷新后恢复未勾选。
- 本地 dev 种子账号（来自 `backend/scripts/seed_demo_data.py`）：
  `demo.stu2007@example.com / Demo@12345`，仅用于本机联调与截图。
- 真实登录截图由 `npm run shot:real` 复现：脚本读取验证码 SVG 文本、填写邮箱/密码/验证码、提交，
  成功后截取工作台。

## 截图

```bash
npm run shot
```

使用本机 Edge（Playwright `channel: 'msedge'`）输出到 `shots/`：
`login-1440 / login-390 / workbench-1440 / workbench-390 / menu-390 / course-1440 / course-390 / assistant-1440 / assistant-390`。

其中 `menu-390` 是手机端展开底部导航抽屉的状态。

真实登录证明：`login-real-filled-1440.png`（邮箱 + 密码 + 验证码）与 `workbench-real-1440.png`。

## 目录

```
src/
  api/          只读接口封装（axios，统一信封解包）
  components/   Icon / Sparkline / Heatmap / TodayTodos / CalendarPanel / AppShell / AssistantDock
  lib/          demo 数据、会话、尺寸与计数 hooks、dashboard 类型
  views/        LoginView / WorkbenchView / CourseView
  styles.css    设计 token、骨架、动效、响应式
scripts/shot.mjs 演示截图脚本
scripts/real-login.mjs 真实登录验证与截图
DESIGN.md        设计取舍与每页视觉块说明
```

## 边界

- 不改 `frontend-v3/`；不改后端；不引入 UI 组件库；不接主站路由。
- 不做答题页、教师端、注册/找回密码等主站已有能力——本轮只验证信息架构与视觉方向。
