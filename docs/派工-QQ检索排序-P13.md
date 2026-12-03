# P13 交付报告（QQ 小芽检索排序修复）

## 一、结论

方案 A 完成：QQ 路径改为向量优先（阈值 0.35）+ 关键词兜底，class106 正确切片进入 Top1。

- 「学校值班电话是多少」→ 模式 vector，**id 910 排名第 1**，score 0.673。
- 6 个验收问法全部命中相关切片；检索耗时 301–456ms。
- Qdrant 停机 → 静默降级关键词，488.6ms，返回 id 910。
- pytest **238 passed**；ruff 全绿。
- bot-worker 已**重建镜像并重启**。

## 二、实现

### 向量优先

```python
hits = vector_service.search(
    question, {"class_id": class_id, "source_type": "knowledge_doc"}, max(6, limit)
)
```

- 只保留 `score >= 0.35`；
- 按 `payload.knowledge_id` 回表，**保持向量顺序**；
- 只保留 `class_id` 匹配、`content` 非空；
- 向量搜索在 0.45s 线程超时内完成，超时立即降级，避免拖首包。

### 关键词兜底

- 候选上限 50；
- Python 打分：`Σ(len(term) for term in terms if term in content) + 2（doc_name 命中）`；
- 分数降序，同分 id 升序；
- 不再按 id 升序截断。

### 术语切分

- 2/3/4 字滑动窗口，短词优先；
- 去重、非停用词（是多少/多少/什么/怎么/请问/学校/班级）；
- 最多 10 个，不再 `terms[:8]`。

### 观测

`answer()` 日志新增：

```text
retrieval_mode=vector|keyword hit_count=4 top_score=0.673 retrieval_ms=455.6
```

## 三、验收结果

### 同问题

```text
学校值班电话是多少
mode=vector elapsed=455.6ms top_score=0.673
[(910, ...), (593, ...), (914, ...), (912, ...)]
```

id 910 内容：`校园24小时值班电话：13368352252...`。

### 6 个问法

| 问法 | 模式 | 耗时 | Top1 |
|---|---|---|---|
| 学校值班电话是多少 | vector | 455.6ms | 910 |
| 校园24小时值班电话 | vector | 355.3ms | 910 |
| 省二等奖加多少学分 | vector | 360.4ms | 797 |
| 宿舍报修电话 | vector | 346.6ms | 910 |
| 图书馆开放时间 | vector | 301.2ms | 732 在 Top4 |
| 教务处在哪 | vector | 337.3ms | 912 |

6/6 返回相关切片；答案上下文不再只有简介页。

### Qdrant 停机

```text
mode=keyword elapsed=488.6ms top_score=12
[(910, ...), (599, ...), (670, ...), (716, ...)]
```

- 不报错，静默降级。
- 断网时 0.45s 超时后回退，总耗时 <500ms。

## 四、测试

新增 `backend/tests/test_bot_retrieval.py`：

- 向量命中保持向量顺序；
- Qdrant 失败关键词打分（同分 id 稳定）；
- `_terms` 不再被长词挤掉短词、停用词过滤。

```text
238 passed, 1 warning
```

## 五、改动文件

- `backend/app/services/bot_chat_service.py`
- `backend/tests/test_bot_retrieval.py`（新增）

未改 `assistant_tools.knowledge_search` 阈值/行为；未改提示词「资料不足直说」。

## 六、部署

- bot-worker 已执行 `docker compose build bot-worker` 并重启；日志 `qq gateway READY`。
- 无源码挂载，后续改动仍需重建。

## 七、风险

- 向量路径 0.45s 超时在极慢 embedding 时会降级关键词，可能损失同义改写能力，但保证 QQ 首包 <500ms。
- 关键词兜底按字符命中，对纯同义改写仍弱；向量正常时优先。
- class106 文档标题均为「重庆商务职业学院简介」，doc_name 不具区分度，已以 content/id 校验。

## 八、证据

- 检索：`retrieval106_final.log`
- 离线：`retrieval_offline5.log`
- 构建：`bot_worker_build.log`
- 全量：`E:\temporary-work\智能助学平台\logs\task58-full.log`
- P13：`E:\ai-dev-projects\SproutLearn\docs\派工-QQ检索排序-P13.md`
