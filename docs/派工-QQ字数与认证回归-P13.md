# P13 交付报告（QQ 回复字数语义 + 认证契约回归）

## 一、结论

D-01 修复完成：`qq_bot_reply_max_chars` 改为服务器安全上限（默认 2000），班级配置不再被 300 压死。

- 班级 300 → 300；800 → **800**；2000 → 2000；5000 → 2000；空 → 1200。
- 提示词「控制在 N 字以内」与 `max_tokens` 均使用最终 `max_chars`。
- 补 reset_password 防枚举、rebind_email auth_version 两条契约测试。
- 全量 pytest **235 passed**；ruff 全绿；无新迁移。

## 二、必改项

### config.py

```python
# 服务器安全上限；教师 bot_chat_max_chars 不得超过此值
qq_bot_reply_max_chars: int = 2000
```

### bot_chat_service.py

新增：

```python
def effective_max_chars(config, settings=None) -> int:
    """最终回复上限：min(服务器安全上限, 班级配置)，缺省 1200，最低 100。"""
    cap = max(100, int(getattr(settings, "qq_bot_reply_max_chars", 2000)))
    configured = int(getattr(config, "bot_chat_max_chars", 0) or 1200)
    return max(100, min(cap, configured))
```

`answer()` 改为 `max_chars = effective_max_chars(config)`；提示词与 `max_tokens` 继续以该值为准。

### .env.example

```text
QQ_BOT_REPLY_MAX_CHARS=2000
```

根 `.env` 未显式配置该项，无需改；其它密钥未动。

### 演示班级

class95 配置 `bot_chat_max_chars=800`，实际 `effective=800`：

```text
class95 800 effective 800
```

## 三、测试

新增 `backend/tests/test_bot_reply_cap.py`：

- 300/800/2000/5000/None 五档上限；
- reset_password 未注册邮箱 `{"reset": True}`；
- rebind_email 后旧 token 401、新 token 200。

同时修正旧测试 `test_ai_budget_uses_class_config_and_free_mode`：班级 600 时不再固定 300，提示词为「600 字」。

全量：

```text
235 passed, 1 warning
```

## 四、验收对照

| # | 项 | 结果 |
|---|---|---|
| 1 | pytest ≥232 | **235 passed** |
| 2 | 班级 800 不再压 300 | `effective=800` |
| 3 | 不改接口/错误码/依赖 | 未改 |
| 4 | bot-worker 需重建 | 已列入提醒 |

## 五、改动文件

- `backend/app/config.py`
- `backend/app/services/bot_chat_service.py`
- `.env.example`
- `backend/tests/test_bot_reply_cap.py`（新增）
- `backend/tests/test_qq_notice_detail.py`（仅旧断言更新）

未改 `schemas/bot.py` 的 `ge=100, le=2000`；未动 `reset_password`/`rebind_email` 业务分支。

## 六、风险与提醒

- **bot-worker 无源码挂载，必须重建镜像才生效**；仅重启容器不会加载新代码。
- 班级上限由前端/接口 `le=2000` 约束；服务器上限默认同为 2000。
- 旧测试名改为 `test_ai_budget_uses_class_config_and_free_mode`，行为已锁 600。

## 七、证据

- 上限：`cap800.log`、`test_bot_reply_cap.py`
- 全量：`E:\temporary-work\智能助学平台\logs\task53-full.log`
- P13：`E:\ai-dev-projects\SproutLearn\docs\派工-QQ字数与认证回归-P13.md`
