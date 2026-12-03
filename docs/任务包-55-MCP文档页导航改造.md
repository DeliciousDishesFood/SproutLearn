# 任务包 55：MCP 技术文档页导航改造（执行体：claude）

> 状态：待执行　｜　发起：副指挥官　｜　来源：本轮新增体验项
> 目标文件：`frontend-next/public/connect.html`（Vite 原样拷贝，不经构建）
> 参考：`https://api-docs.deepseek.com/zh-cn/` 的三栏文档结构；旧前端 `frontend/src/views/docs/DocsView.vue:124-156` 的左侧目录形态

## 一、现状

`connect.html` 是单文件静态页（约 12KB，内联 CSS + 一段 host 替换脚本），当前只有一条居中的 920px 内容流，没有导航：

- 区块：hero → 服务地址/调用顺序卡片 → 工具清单表 → 三步接入 → 权限边界 → footer
- 脚本只做两件事：把 `#mcp-url` 填成 `http://<host>:8080/mcp`，把 `#md-url` / `#md-url-2` 填成 `/connect.md` 链接
- 被 MCP 网关 `backend/app/mcp/main.py:323-329` 以 307 重定向到 `PUBLIC_WEB_BASE_URL + /connect.html`

## 二、目标结构（三栏）

```
┌─────────────────────────────────────────────────────────────┐
│ 顶栏：芽 青芽 SproutLearn · MCP      [接入指南] [平台指南] [返回平台] │
├──────────────┬──────────────────────────────┬───────────────┤
│ 左侧大目录    │ 正文                          │ 右侧本页目录   │
│ 240px 固定    │ max-width 760px               │ 200px 固定     │
│ 分组可折叠    │                              │ 滚动高亮       │
└──────────────┴──────────────────────────────┴───────────────┘
```

- ≥1280px：三栏同时显示；
- 1024–1279px：隐藏右侧本页目录，保留左目录；
- <1024px：左目录收起为顶栏「目录」按钮唤出的抽屉；右目录不显示；
- 顶栏 sticky，`z-index` 高于两侧；正文 `scroll-margin-top` 需避开顶栏高度（建议 72px）。

## 三、内容分组与锚点（左目录与右目录共用）

按现有内容重组，不新增未核实的功能描述：

**开始使用**
- `#overview` 这是什么（hero + lead）
- `#get-key` 获取 Key（现 keypath 提示）
- `#endpoint` 服务地址（MCP Endpoint / 认证头 / Agent 文档）
- `#flow` 调用顺序（initialize → tools/list → tools/call）

**工具参考**
- `#tools` 工具清单（保留现有 8 个工具表：5 只读 + 3 草稿）
- `#tools-read` 只读工具（可从表中拆出 5 行，或作为 `#tools` 的子锚点）
- `#tools-draft` 草稿工具（3 行）

**接入实操**
- `#quickstart` 三步接入
- `#curl` curl 示例（现有 pre 代码块）
- `#clients` 客户端配置（Claude Desktop / Cursor / Cline 的文字说明，只写通用 JSON-RPC 形态，不编造各家配置键名）

**安全与边界**
- `#permissions` 权限边界（现有 4 条）
- `#revoke` 吊销与轮换
- `#faq` 常见问题（3–4 条，例如 401/Key 无效、返回空数据、草稿在哪确认）

> 左目录按上面 4 个分组渲染，**每个分组可折叠**；右目录只列当前分组内的 h2/h3，标题文案取正文实际标题。

## 四、交互要求

### 4.1 左侧目录

- 用 `<details open>` + `<summary>` 实现折叠，保证无 JS 时仍可展开（渐进增强）。
- 当前所在分组的 `<details>` 自动展开；其余保持用户手动状态，不要每次滚动强制重置。
- 当前区块对应的条目加 `aria-current="true"` 与高亮样式（左侧 2px 竖条 + 文字加深）。
- 点击条目：`scrollIntoView({ behavior: 'smooth', block: 'start' })`，并 `history.replaceState` 写 hash，**不要用 `location.hash` 造成二次跳动**。
- `prefers-reduced-motion: reduce` 时改用 `behavior: 'auto'`。

### 4.2 右侧本页目录（scroll-spy）

- 列出当前可视分组内的所有 `h2` 与 `h3` 锚点。
- 用 `IntersectionObserver` 监听，`rootMargin: '-72px 0px -65% 0px'`，取当前进入顶部判定区的最靠上条目为 active。
- 未进入任何条目时，保持上一个 active，不要闪空。
- 目录容器 `max-height: calc(100vh - 120px)`，自身可滚动，滚动条细样式。
- 点击行为与左目录一致。

### 4.3 移动端

- 顶栏左侧加「目录」按钮（汉堡图标用字符或内联 SVG，不引外部图标库）。
- 点击后左侧目录以抽屉形式覆盖，带遮罩；点击条目或遮罩关闭抽屉。
- 打开抽屉时 `body` 加 `overflow: hidden`，关闭时移除；Esc 关闭。
- 390×844 下正文不得出现横向滚动条。

### 4.4 保留项（不能丢）

- `#mcp-url`、`#md-url`、`#md-url-2` 三个 id 与现有 host 替换逻辑必须保留并继续生效；
- 工具表 8 行、三步接入、权限边界 4 条、footer 文案保持现有语义；
- 页面 `<title>`、`meta description` 不变；
- 所有链接可键盘聚焦，`:focus-visible` 有可见描边。

## 五、视觉与工程约束

- 继续用现有变量体系（`--ink/--ink-2/--ink-3/--line/--lime/--lime-wash/--lime-deep/--paper/--mono/--sans`），不换配色。
- 单文件、零外部依赖、零 CDN；新增 JS ≤ 120 行原生脚本。
- 总大小控制在 25KB 以内；不引入构建步骤。
- 语义化：`<nav aria-label="文档目录">`、`<main>`、`<aside>`、`<article>`；标题层级 h1 → h2 → h3 不跳级。
- 打印样式可选：打印时隐藏两侧目录。

## 六、验收

1. 1440×900：三栏显示；点击左目录任一条目精确滚动到对应标题（不被顶栏遮挡）；滚动时右目录高亮随动，且只高亮一个。
2. 折叠：四个分组均可收起/展开；滚动到「安全与边界」时该组自动展开，其它组保持用户手动状态。
3. 1024×768：右目录隐藏，左目录与正文正常。
4. 390×844：无横向滚动；「目录」按钮可开合抽屉；Esc 可关；点条目后抽屉关闭且滚动到位。
5. 关闭 JS（DevTools 禁用 JavaScript）：`<details>` 仍可展开，正文可读，`#mcp-url` 显示占位 `http://<host>:8080/mcp`。
6. Console 无报错；Lighthouse Accessibility ≥ 90（本地 `npm run preview` 后可测）。
7. 与 DeepSeek 文档页并排对比：信息密度、目录层级、阅读动线不逊色。

## 七、交付

- 改写后的 `frontend-next/public/connect.html`；
- 1440 与 390 两张截图（放 `frontend-next/shots/`）；
- 一句话说明改了什么、验证了哪几条。
