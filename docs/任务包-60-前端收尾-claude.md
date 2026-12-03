# 任务包 60：前端收尾与上线就绪（执行体：claude）

> 状态：待执行　｜　发起：副指挥官　｜　前置：无（可立即开始）
> 交付：`docs/收尾报告-前端.md` + 提交　｜　后续依赖：任务包 61 双审、62 部署

---

## 一、本包要解决什么

1. 把已完成的 54（入口补齐）与 55（MCP 文档页）落到提交，确保 CF 构建拿得到。
2. 补上静态资源缓存头 `_headers`，这是线上「资源永远 REVALIDATED」的直接修复项。
3. 用一次生产构建 + 手机实测证明前端可以上线。

## 二、任务清单（按顺序做）

### T1 · 提交 55 的 connect.html

- 当前 `frontend-next/public/connect.html` 未提交（约 24.9KB）。
- 提交前自检：
  - `#mcp-url`、`#md-url`、`#md-url-2` 三个 id 仍存在；
  - 8 个工具、三步接入、4 条权限、footer 文案未丢；
  - 无外部 CDN/字体依赖。
- 提交信息建议：`feat(frontend-next): MCP 文档页三栏导航与滚动高亮`

### T2 · 新增 `frontend-next/public/_headers`

内容按下面写，不要给 `connect.html` 长缓存（文件名不带 hash）：

```
/assets/*
  Cache-Control: public, max-age=31536000, immutable

/index.html
  Cache-Control: max-age=0, must-revalidate

/connect.html
  Cache-Control: max-age=0, must-revalidate

/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
```

提交信息：`chore(frontend-next): 静态资源长缓存与基础安全头`

### T3 · 生产构建与体积报告

```powershell
cd E:\ai-dev-projects\SproutLearn\frontend-next
$env:VITE_API_BASE_URL='/api'
npm run typecheck
npm run build
```

输出并写入报告：

- `dist/assets` 中最大的 5 个 JS/CSS 及 gzip 后体积；
- 主 JS gzip 目标 < 250KB，超出要给出可拆分的具体模块；
- > 80KB 的图片清单（文件名 + 体积 + 是否首屏）；
- `Select-String -Path dist\assets\*.js -Pattern 'railway'` 必须为空；
- `dist/_headers` 是否存在且内容正确。

### T4 · 手机端十条路径复测（新构建，非 5274 冻结包）

在局域网 HTTP、非安全上下文（`http://10.48.75.91:5278` 或等价端口）下逐条记录：

| # | 路径 | 通过标准 |
|---|---|---|
| 1 | 教师登录 → 工作台 | 无报错，数据非空 |
| 2 | 班级设置 → 机器人 → 字数改 800 → 保存 → 刷新 | 回显 800 |
| 3 | 群绑定码 / 邀请码 / 入班链接 / 班级详情邀请码 / 学生 QQ 绑定码 | 5 处复制成功且粘贴一致 |
| 4 | 教师换绑邮箱 | 旧 token 失效，新邮箱可登录 |
| 5 | 学生换绑邮箱 | 同上 |
| 6 | 忘记密码（已绑定） | 收码 → 重置 → 新密码登录成功 |
| 7 | 忘记密码（未绑定） | 中性提示，不泄露邮箱是否存在 |
| 8 | 登录页「忘记密码？」入口 | 390 宽可见可点 |
| 9 | `/connect.html` | 三栏 / 折叠 / 滚动高亮 / 抽屉 |
| 10 | 首页 → 答题 → 结果页 | 无白屏、无 console error |

每条附一张截图或一段录屏时间点，写入报告。

### T5 · 控制台与路由

- 首页、工作台、答题页、结果页、账号设置、`/connect.html` 六处 console 必须 0 error。
- 校验 `/forgot-password`：未登录可访问；登录态访问被重定向到角色首页。
- 校验 `/account/bind-email?mode=rebind`：未登录被拦截。

### T6 · 构建产物与部署一致性

- 确认 `frontend-next/Dockerfile` 与本地产物行为一致（构建阶段 Node 版本、nginx 托管目录）。
- 确认 `dist/index.html` 引用的资源路径均为 `/assets/...` 绝对路径。
- 记录 `dist` 总体积与文件数。

## 三、交付物

1. `docs/收尾报告-前端.md`：
   - 十条路径逐条 PASS/FAIL + 证据；
   - 体积报告表；
   - `_headers` 内容与生效预期；
   - 未解决问题清单（含影响与建议）。
2. 提交：T1 一个、T2 一个；如 T3-T6 有代码修正，单独提交。

## 四、验收标准

- `npm run typecheck` 0 error；`npm run build` 成功。
- `dist/assets/*.js` 无 railway 字样；`dist/_headers` 存在。
- 十条路径全 PASS，或未通过项有明确阻塞原因。
- 五处复制在非 HTTPS 手机环境全部成功。
- 不新增任何依赖（`package.json` 的 dependencies/devDependencies 无变化）。

## 五、禁止事项

- 不部署、不执行 `wrangler`、不改 CF 配置（部署归任务包 62）。
- 不改后端代码、不改接口字段。
- 不为通过验收而放宽断言或跳过用例。
- 不把 5274 冻结预览当作本轮验证环境。
