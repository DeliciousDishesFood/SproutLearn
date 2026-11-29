# P13 交付报告（AI 助手 v2：真流式 + 角色化）

## 一、结论

A 段真流式与角色化已落地；B1 多轮默认 2 已接入；B2 工具细化未完成。

- `LLMRouter.chat_stream()` 同步迭代器；`generate_stream()` 逐 token 产出；SSE `delta` 不聚合。
- 学生/教师 system prompt 已分流；教师不出现“你的成绩”学生话术，学生不出现“本班”。
- 首包 `meta/thinking` 约 0.1s；但工具链首 `delta` 实测 5.3s（教师）/4.8s（学生），**未达 ≤1.5s**，原因仍是 planner+工具串行 + provider 网络。
- 全量 pytest **215 passed**；ruff 全绿；0015 未执行。
- B2 `class_overview`、papers 参数未做；B1 仅代码路径，无三组真实多轮抓包。

## 二、A 段：真流式

### 实现

- `router.py` 新增 `chat_stream()`：同步 `for chunk in provider.chat_stream()`；失败且未产出时切 provider，置 `last_stream_degraded`。
- `assistant_service.generate_stream()`：同步 token 生成器；流完全失败回退一次 `chat()` 并标记 degraded。
- `_events` 逐 token yield `delta`，不做聚合。
- `stream()` 仍 async 读 body；`_events` 同步生成器 + 线程池；心跳队列保持。
- 工具结果多轮时 `generate_stream(ctx, outcomes, state)`。

### 首字延迟

| 项 | 实测 |
|---|---|
| meta/thinking | ~0.1s |
| 教师首 delta | **5.319s** |
| 学生首 delta | **4.828s**（另一次 provider 缓冲达 72.8s） |
| 目标 | ≤1.5s |

未达标；真实 LLM/provider 与 planner+工具串行仍是瓶颈。未用假数据提前填 delta。

## 三、A 段：角色化

- 学生 system：「你是小芽…自己的学情…」，短句、亲切。
- 教师 system：「你是教学助理…本班学情/成绩分布/提交率…」，教学口径。
- 两者共享硬约束：工具为空不得推测；禁止数字/日期/题号/分数/进度；只读。
- 实测教师回复使用“本班活跃学生/已批阅试卷”，无“你的成绩”。
- 学生回复使用“你最近/你完成”，无“本班”。
- 前端空态/快捷问已有 role 分支：
  - 学生：我是小芽 + 4 条学生问题；
  - 教师：本班学情/知识点/班级成绩/知识库 + 教师问题。
- `npm run build` 成功；无新增依赖。

## 四、B1 多轮

- `AI_ASSISTANT_MAX_ROUNDS` 默认 2，上限 3（代码路径）。
- 第二轮仅在首工具后、非 knowledge、预算内、非重复参数时执行；卡片/审计照常。
- 单轮工具 8s，总预算配置 20s（当前只在第二轮前检查，未做全链路硬截止）。
- 未产出三组真实多轮抓包；B1 为代码完成、证据不足。

## 五、B2 工具细化

未完成：

- `class_overview` 未新增；
- `papers` status/paper_id 未加；
- `wrong_questions` paper_id 未加；
- `scores course_id` 未加。

`knowledge_search` 未重复实现。

## 六、抓包

- 学生/教师角色流式：`E:\temporary-work\SproutLearn-backup\m1_role_stream.log`
- 真流式首 delta 探测：`m1_stream_probe.log`
- 工具失败后仍出文字：`m1_tool_timeout.log`（任务29，mock 慢工具）

## 七、测试与迁移

| 项 | 结果 |
|---|---|
| 全量 pytest | **215 passed** |
| 新增测试 | 真流式 delta 不聚合、角色 prompt 差异 |
| ruff | All checks passed |
| 前端 build | 成功 |
| alembic heads | 0015（唯一） |
| current | 0016_m0_mcp_foundation |
| 0015 | 未执行 |

## 八、风险

- 首 delta 未达 1.5s；真实 provider 流式偶发整段缓冲（学生 72.8s）。
- B1 默认 2 轮会让演示更慢；现场可降 `AI_ASSISTANT_MAX_ROUNDS=1`。
- B2 未完成，不能回答“某次作业/单课成绩”的精确工具参数。
- 未做三组多轮抓包；不宣称 B 全绿。
- 教师/学生角色 prompt 已分流，但前端快捷问已有分支，无新截图。

## 九、证据

- 角色流式：`m1_role_stream.log`
- 首 delta：`m1_stream_probe.log`
- 工具失败流式：`m1_tool_timeout.log`
- 全量：`E:\temporary-work\智能助学平台\logs\task32-full.log`
- P13：`E:\ai-dev-projects\SproutLearn\docs\派工-AI助手v2-P13.md`
