# 任务包 61：上线前双审（执行体：opencode + codex 共用）

> 状态：待执行　｜　发起：副指挥官　｜　前置：任务包 59、60 的报告与提交已完成
> 交付：`docs/双审-上线前.md`（一份文件，两段独立结论）　｜　门禁：阻断项为 0 才允许进入任务包 62

---

## 一、审查对象

1. 59 的全部提交（含任务包 58 的检索改动、53 的后端改动）；
2. 60 的全部提交（`_headers`、connect.html）；
3. 54 的四个提交：`59f7a28`、`3e965f7`、`e9bb2d9`、`2950493`；
4. 部署配置：`deploy/docker-compose.yml`、`deploy/nginx/nginx.conf`、Railway 服务配置（只读核对）。

审查范围用 diff 界定：

```powershell
git -C E:\ai-dev-projects\SproutLearn log --oneline 9071046..HEAD
git -C E:\ai-dev-projects\SproutLearn diff 9071046..HEAD -- backend frontend-next
```

## 二、opencode：正确性与安全

逐项给出 PASS/FAIL + 证据（文件:行 + 复现方式）。只报可复现问题。

### 2.1 QQ 检索（59 / 58）

- [ ] 向量检索阈值 0.35 是否合理：用「学校值班电话是多少」验证 top1 命中 id 910；
- [ ] 向量顺序是否被保留（不能回表后按 id 重排）；
- [ ] Qdrant 不可用时是否在 500ms 内降级，且不向学生抛错；
- [ ] 关键词兜底是否真的先取 50 条再打分，而非仍是 `limit(4)`；
- [ ] 术语切分是否不再因长词挤掉短词；停用词是否只降低权重、不误删关键实体；
- [ ] 提示词「资料不足直说不知道」是否保留，未被改成鼓励编造；
- [ ] 检索日志是否包含 `retrieval_mode / hit_count / top_score / elapsed_ms`，且不含学生隐私原文。

### 2.2 认证（53 / 54）

- [ ] `reset_password` 对未注册邮箱仍返回 `{"reset": True}`（防枚举未被破坏）；
- [ ] `rebind_email` 成功后 `auth_version+1`，旧 token 401，新 token 可用；
- [ ] 换绑前端是否 `session.adoptAuth(result)`，是否存在「换了邮箱但本地仍是旧 token」的窗口；
- [ ] 验证码 purpose 是否严格区分 `rebind_email` 与 `reset_password`；
- [ ] 图形码是否每次提交后消费/刷新；
- [ ] 学生是否能通过改 `class_id` 越权读取他班知识（换绑/找回路径顺带检查）。

### 2.3 剪贴板（54）

- [ ] 全仓是否还有裸 `navigator.clipboard`（`grep -rn "navigator.clipboard" frontend-next/src`）；
- [ ] `execCommand` 兜底在 `isSecureContext=false` 时是否真的执行，而不是提前 return；
- [ ] textarea 是否在复制后移除、是否影响焦点与滚动位置。

### 2.4 安全

- [ ] 仓库与 git 历史中是否出现 `cfat_`、`SECRET_KEY=`、SMTP 授权码等明文：
  ```powershell
  Select-String -Path (Get-ChildItem E:\ai-dev-projects\SproutLearn -Recurse -File -Exclude *.zip,*.log | Where-Object { $_.FullName -notmatch 'node_modules|\.git' }).FullName -Pattern 'cfat_' -SimpleMatch
  ```
- [ ] `/health` 是否仍暴露 JWT 指纹或环境信息（P2，可登记不阻断）；
- [ ] CORS 是否为通配符；生产域名是否正确；
- [ ] 上传接口是否校验扩展名与大小（`config.py:214-240`）。

## 三、codex：契约、回归与部署配置

### 3.1 接口契约

- [ ] 53/58 是否改动任何请求/响应字段、错误码、状态码；
- [ ] `bot_chat_max_chars` 的 `ge=100, le=2000` 是否与前端控件一致；
- [ ] 前端 `api/types.ts` 与后端 schema 是否仍然一一对应（重点 `rebindEmail`、`resetPassword` 字段名）；
- [ ] 是否新增了前端调用但后端不存在的端点。

### 3.2 部署配置一致性

- [ ] Railway 服务 `happy-perfection`：`rootDirectory=/backend`、Dockerfile 构建、启动 `uvicorn app.main:app --host 0.0.0.0 --port 8000` 是否与 `backend/Dockerfile` 的 EXPOSE/CMD 一致；
- [ ] `upload_dir=/data/uploads` 与实际挂载点一致；**当前 Railway 无卷**，是否已列入阻塞；
- [ ] 生产环境变量清单是否齐全：`PUBLIC_WEB_BASE_URL=https://sproutlearn.shiora.cc`、`CORS_ORIGINS` 含该域名、`APP_ENV=prod`、SMTP 非空；
- [ ] bot-worker 是否已建服务并指向 `python -m app.qq_bot_worker`；
- [ ] 迁移策略：部署流程是否明确「禁止 `upgrade head`」、0015 不执行；
- [ ] CF Pages：`VITE_API_BASE_URL=/api`、`/api/*` 代理是否保留 `/api/v1` 前缀、`_headers` 是否会被原样发布；
- [ ] 回滚步骤是否可执行：CF Pages 回滚、Railway 上一个 SUCCESS 重部署、演示库备份还原。

### 3.3 冒烟脚本可重复性

- [ ] 报告里的 curl 命令是否可直接复制执行（域名、路径、期望状态码齐全）；
- [ ] 是否有一步能证明「同域、无 OPTIONS」；
- [ ] 是否有一步能证明 `/assets/*` 返回 `immutable`。

## 四、输出格式（写进 `docs/双审-上线前.md`）

```markdown
# 上线前双审结论

## opencode
### 阻断项
1. [文件:行] 问题 / 复现 / 影响 / 建议
### 非阻断项
### 已验证通过
### 结论：PASS | FAIL

## codex
（同上）

## 分歧与裁决建议
```

## 五、门禁与纪律

- 阻断项定义：会导致演示错误、数据丢失、越权、密钥泄露、部署失败。
- 阻断项必须当天可修；否则降级为非阻断并写明接受理由。
- 审查期间**不改业务代码**；如需验证，只做只读查询或一次性脚本（不落库、不改配置）。
- 不把任何密钥、token、完整 `.env` 内容写进报告。
