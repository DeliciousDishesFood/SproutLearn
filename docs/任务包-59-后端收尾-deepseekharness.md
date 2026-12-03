# 任务包 59：后端收尾与上线就绪（执行体：deepseekharness）

> 状态：待执行　｜　发起：副指挥官　｜　前置：无（可立即开始）
> 交付：`docs/收尾报告-后端.md` + 若干提交　｜　后续依赖：任务包 61 双审、62 部署

---

## 一、本包要解决什么

1. 修完 QQ 小芽检索排序（任务包 58），让库里有答案时不再答「资料没有」。
2. 把 53 的后端改动从工作区落到提交，保证 Railway 拉得到。
3. 用一套可复跑的命令证明「后端可以上线」，而不是口头说没问题。

## 二、任务清单（按顺序做）

### T1 · 执行任务包 58：QQ 检索改向量优先

- 文件：`backend/app/services/bot_chat_service.py`，只动 `retrieve_chunks` 与 `_terms`。
- 要求见 `docs/任务包-58-QQ知识检索排序修复.md`，核心三条：
  1. 先 `vector_service.search(question, {"class_id": ..., "source_type": "knowledge_doc"}, top_k=6)`，阈值 0.35；
  2. 向量不可用/为空时走关键词兜底：候选上限 50，Python 按词长加权打分，取前 4，同分按 id 升序；
  3. 术语不再 `terms[:8]` 硬截断，去重后最多 10 个。
- 必须新增日志字段：`retrieval_mode=vector|keyword`、`hit_count`、`top_score`、`elapsed_ms`。
- **禁止**修改 `assistant_tools.knowledge_search` 的阈值与行为；**禁止**放松「资料不足就直说不知道」的提示词约束。

验收命令（只读，可复跑）：

```powershell
docker exec -i sproutlearn-dev-api-1 python -c "from app.database import SessionLocal; from app.services.bot_chat_service import retrieve_chunks; db=SessionLocal(); [print(r.id, r.doc_name[:16]) for r in retrieve_chunks(db, class_id=106, question='学校值班电话是多少')]"
```

预期：前 4 条里出现 id 910（doc 42 校园值班电话）。

### T2 · 提交 53 的后端改动

当前工作区未提交：`backend/app/config.py`、`backend/app/services/bot_chat_service.py`、`.env.example`、`backend/tests/test_qq_notice_detail.py`、`backend/tests/test_bot_reply_cap.py`（若已存在）。

- 提交信息建议：`fix(qq-bot): 回复字数上限改为服务器安全上限 2000`
- 只提交上述与 T1 相关文件，**不要** `git add .`；`report_pdf.py` 等无关改动不要混入。
- 提交前确认 `.env` 未被跟踪：`git status --short | Select-String "\.env$"` 应为空。

### T3 · 全量回归

```powershell
cd E:\ai-dev-projects\SproutLearn\backend
python -m pytest -q
```

- 基线 235 passed；T1 后应 ≥ 238。
- 新增用例至少覆盖：
  - 向量命中时保持向量顺序；
  - 向量不可用时的关键词打分与同分稳定；
  - 术语切分不再因长词挤掉短词；
  - 班级上限 300/800/2000/5000/缺省五档（53 已有则复用）。
- ruff 全绿；不允许新增 skip/xfail。

### T4 · 迁移链演练（不改演示库）

在临时库或临时 schema 上按顺序执行，**不要对演示库执行 0015**：

```
0014 → 0016 → 0017 → 0018
```

- 记录每一步耗时与是否可重复执行。
- 确认 `alembic heads` 只有一个 head。
- 明确写出：本包**不执行** `alembic upgrade head`，不删 legacy 表。

### T5 · 环境变量审计（只读）

逐项核对根 `.env` 与 Railway 生产变量是否一致，输出表格（值用脱敏形式）：

| 变量 | 本机值 | 期望生产值 | 结论 |
|---|---|---|---|
| `APP_ENV` | | `prod` | |
| `PUBLIC_WEB_BASE_URL` | `http://10.48.75.91:5274` | `https://sproutlearn.shiora.cc` | 必须改 |
| `CORS_ORIGINS` | | 含 `https://sproutlearn.shiora.cc` | |
| `MYSQL_HOST` / `REDIS_HOST` / `QDRANT_HOST` | | Railway 内部主机名 | 不要覆盖 |
| `EMAIL_SMTP_USER/PASSWORD` | | 非空 | |
| `JWT_SECRET` / `MCP_KEY_PEPPER` | | 生产值，非 dev 默认 | |

**禁止**把 `.env` 内容贴进报告，只写「已配置/长度」或掩码。

### T6 · 镜像与进程验证

```powershell
cd E:\ai-dev-projects\SproutLearn
docker build -t sproutlearn-backend:check backend
docker run --rm --env-file .env sproutlearn-backend:check python -c "import app.main; print('import ok')"
```

- 确认 `python -m app.qq_bot_worker` 能启动（跑 10 秒无异常后手动结束，记录日志）。
- 确认容器内 `/data/uploads` 可写：挂卷后 `touch /data/uploads/.probe` 成功。

### T7 · 接口冒烟（本地）

用现有 dev 环境跑一遍并记录状态码与耗时：

1. `GET /health` → 200
2. 教师登录 → 200
3. 班级列表 → 200
4. 知识库上传一个小 txt → 200，切片数 > 0
5. 学生作答提交 → 200
6. 结果页 AI 讲解 → 200
7. QQ 群内提问 → 回复内容包含知识库事实

## 三、交付物

1. `docs/收尾报告-后端.md`，包含：
   - 每项任务 PASS/FAIL 与证据（命令 + 关键输出行）；
   - T4 迁移链记录；
   - T5 环境变量对照表（脱敏）；
   - 遗留风险清单。
2. 提交：T1 一个 commit、T2 一个 commit（若 T1 复用 53 文件可合并说明）。

## 四、验收标准

- pytest ≥ 238 全绿；ruff 无告警。
- 同一问题 `学校值班电话是多少` 前 4 条含 id 910。
- 停掉 Qdrant 容器后再问，接口不报错、能走关键词兜底。
- `git status` 干净（除明确声明不提交的文件）。
- 报告中不出现任何密钥明文。

## 五、禁止事项

- 不执行 `alembic upgrade head`，不动演示库数据。
- 不改任何接口出入参、错误码、依赖版本。
- 不改 `assistant_tools.knowledge_search` 的阈值。
- 不把 `.env`、日志中的密钥写进报告或提交。
