# 控制台重设计与 Proxy 结构减熵（2026-12-27）

本轮按「系统的设计可以比现在优秀 100 倍，大刀阔斧调整，不限前后端」执行。只改工作区，
未提交、未推送、未部署；根工作区原有 77 个未提交改动（三 provider 合作 / Exa 默认停用等）全部保留。

## 1. 诊断

### 1.1 控制台

证据来自改造前截图（`.playwright-mcp/console-before.png` / `console-before-dark.png`）与源码统计。

- **顶栏挤压**：`.ops-bar` 中列是 `minmax(300px, 1fr)`，品牌与四个操作按钮吃掉其余宽度后，
  「当前工作台」kicker 被压成一字一行、状态 pill 折成两行（1280 宽即可复现）。
- **信息重复**：顶栏已经显示「当前工作台 + 状态」，摘要带第一格再重复一次；6 个摘要格中有
  4 个是纯计数，没有成功率、可调度 Key 这类运维真正要看的信号。
- **视觉语言**：冷灰蓝背景 + 32px 网格底纹 + 12/16px 圆角 + 阴影卡片，所有面板等权，
  层级主要靠字号堆叠；品牌感接近通用 SaaS 模板，与 `.impeccable.md` 写的
  「warm editorial operations-console」方向相反。
- **代码规模**：`console.css` 3,937 行 / 267 个类；`console.js` 5,048 行全局函数。

### 1.2 Proxy 后端

- `proxy/server.py` 5,151 行 / 170 个顶层定义 / 33 条路由，同时承担 app 装配、鉴权、
  Social 模型探测与选模、Tavily 上游/网关、Firecrawl/Exa 代理、用量同步、仪表盘聚合、
  控制台页面。
- 对顶层定义做 Tarjan SCC：231 个分量里 230 个是单点，唯一的环是 7 个 stats/social
  dashboard 函数 —— 说明**函数级依赖几乎无环**，存在可切分的接缝。
- 真正的约束来自测试：`tests/` 直接 patch `server.*`（如 `server.http_client`、
  `server.probe_social_model`、`server._post_tavily_with_gateway_fallback`）并读写可变全局
  （`server.social_upstream_key_schedule`、`server.social_upstream_key_cursor`）。
  抽取必须保留这些 patch 点，否则「重构」会变成大面积改测试。
- `mysearch/clients.py` 7,908 行 / 396 方法是强连通整体（llmdoc 已记录结构性上限），本轮不动。

## 2. 目标与落地

### 2.1 控制台设计语言

| 维度 | 改造前 | 改造后 |
|---|---|---|
| 背景 | 冷灰蓝 `#edf1f4` + 32px 网格底纹 | 暖纸色 `#f2efe7` + 径向青绿微光渐变，无网格 |
| 主色 | 蓝灰 + 靛蓝 focus | 墨色 `#1b1e23` + 克制青绿 `#0e6b62`；focus 与强调同色 |
| 标题字体 | Noto Sans SC 700 | 衬线展示字 Noto Serif SC（回退 Songti SC/Georgia），正文仍用 Noto Sans SC |
| 数据字体 | 无衬线大数字 | 衬线数字 + `tabular-nums`，等宽用于标识符 |
| 圆角/阴影 | 12/16px + 明显投影 | 10/14px + 发丝线 + 极浅投影（`--shadow`） |
| 深色 | 蓝黑 `#0b1016` | 暖炭 `#14161a` + 暖白文字 `#efeae0` + 青绿 `#4fd1c5` |
| 按钮 | 全 pill 999px | 9px 圆角，主按钮墨底纸色字 |

实现方式是**改令牌而不是加覆盖层**：`console.css` 顶部的 `:root` / `body.theme-dark`
重写，124 处旧色值 `rgba(...)` 按色系映射到新令牌（青绿/靛蓝/砖红/绿/琥珀/橙/墨），
组件几何与字号在各自规则内就地修改，没有第二份样式源。
测试钉住的字符串（`--muted: #606c7a;`、`--warn: #9a5708;` 等）原样保留。

### 2.2 布局与信息架构

- **顶栏**：`grid-template-columns: auto minmax(0,1fr) auto`，当前工作台改为左对齐、
  可换行但子项 `nowrap`；kicker/状态 pill 不再竖排或折行。
- **摘要带**：≥1024px 为 6 列一行（1280 宽不再掉到 3×2）；去重并换成 6 个运营信号：
  已接通工作台（含「待接通」列表）、今日调用（成功/失败）、今日成功率、本月调用、
  可调度 Key（活跃/总数）、MySearch Token。`renderGlobalSummary` 由逐字段重复改为一次聚合。
- **工作台**：标题用展示衬线体 32px；头部底色按 provider 主色 7% 微染；tab 改为下划线式
  （`margin-right` + 全宽 2px 指示条）；`.stat-box` / `.subcard` 统一圆角与内距。
- **空状态**：`🔑`/`🔍`/`🪙` emoji 换成与顶栏同风格的内联 SVG（发丝线圆底）；密码显示切换的
  `👁`/`🙈` 也换成同一套 line icon（模板 8 处 + 事件委托里两段 SVG 常量）。
- **文案**：切换栏说明从「已记住你的切换偏好」改为直接说明用途。
- 模板与 JS 只做最小结构改动；`tests/` 依赖的 class/id/函数名/字符串全部保留。
- 静态资源版本号 `?v=key-pool-ui-2` → `?v=console-redesign-5`，避免浏览器缓存旧样式。
- 隐藏 honeypot input（登录/设置页共 3 处）补 `width:0`：原先 `position:absolute` + 继承的输入宽度
  把设置弹窗 `scrollWidth` 撑到 1469px（既有缺陷），布局扫描抓出后修复。

第二轮复核（逐页截图走查后补齐的视觉缺陷）：

- **概览主指标**：`.stat-box-primary` 给每个工作台的第一张卡加青绿微染与 36px 主数值
  （Exa 为「今日代理调用」、Tavily 上游为「上游剩余额度」、其余为「真实剩余」）。
- **curl 示例默认折叠**：`<details class="api-example">` 收进「调用方式」卡片，展开才显示
  代码块与复制按钮；「调用方式」与「接线摘要」两列改 `align-items: start`，不再把左卡拉出空白。
- **Social 概览 2×2**：`#overview-social` 固定 4 张卡，`repeat(2, 1fr)` 消除 3+1 落单。
- **设置弹窗摘要带**：`.settings-summary-strip` 改 `repeat(auto-fit, minmax(150px, 1fr))`，
  Tavily / Social 的 4 张摘要卡铺满一行，控制台 3 张仍铺满。
- **MySearch 接入台**：`.quickstart-card-copy` 里的 `ACCESS CONFIG` 胶囊原被列向 flex 拉伸成
  整行横条，补 `align-self: flex-start` 收窄为胶囊。
- **焦点环**：程序化聚焦的对话框标题（`h3[tabindex="-1"]`）不再显示 UA 默认蓝框；
  `.input-reveal-btn:focus-visible` 从 `--info` 蓝改为 `--accent` 青绿。

### 2.3 Proxy 模块化

`proxy/server.py` 5,151 → 3,142 行（-39.0%），顶层定义 170 → 109，33 条路由不变；
新模块 8 个共 2,356 行。除 `social_admin` 的管理后台会话缓存外无模块级可变状态
（`http_client`、DB、settings 仍由 `server` 持有或显式传入）：

| 模块 | 职责 | 关键约定 |
|---|---|---|
| `proxy/runtime.py` | 纯函数（`_normalize_path`、`parse_usage_number`、`compute_remaining`、`parse_sync_time`、`is_usage_sync_stale`、`unique_preserve_order`、`parse_secret_values`）、`get_setting_text`、诊断 HTTP 钩子 `diagnostic_http` | 只依赖 `db` 模块对象与 `diagnostics`，不持有状态 |
| `proxy/tavily_upstream.py` | Tavily 上游/网关 URL 与 admin 头解析、`fetch_tavily_upstream_summary`、`probe_tavily_connection`、`get_runtime_tavily_config`、`resolve_tavily_runtime_mode`、`build_tavily_routing_meta`、`build_candidate_tavily_config` | HTTP client 作为显式参数注入；`server` 保留同名 wrapper，`patch.object(server, "http_client")` / `patch.object(server, "_post_tavily_with_gateway_fallback")` 继续生效 |
| `proxy/social_payloads.py` | 模型默认值派生、`extract_response_text` / `extract_json_object` / 引用提取、`build_social_search_upstream_payload`、`build_social_attempt_summary`、`build_social_route_metadata`、`attach_social_route_metadata`、`normalize_social_search_response` | 只依赖 `mysearch.social_normalization` 与 `runtime.get_setting_text` |
| `proxy/social_config.py` | `SOCIAL_GATEWAY_*` 环境常量、`_derive_social_gateway_admin_base_url`、`resolve_social_mode`、`get_runtime_social_config`、`build_candidate_social_config` | 常量只在本模块读；测试 patch 目标为 `server.social_config`（`test_proxy_social_modes` 已同步） |
| `proxy/social_admin.py` | grok2api v3 / legacy v2 管理后台访问、v3 登录会话缓存与锁、`flatten_social_tokens` / `build_social_token_stats` / `build_social_v3_account_stats`、`build_social_gateway_mode` / `build_social_token_source`、`resolve_social_gateway_state_for_config(config, client, fetch_v3_state=...)` | 唯一模块级状态是会话缓存；`server` 保留 `get_social_admin_v3_access_token` / `fetch_social_admin_v3_json` / `fetch_social_admin_v3_state` / `resolve_social_gateway_state_for_config` 薄封装；`_clear_social_admin_session` 按同一对象重导出 |
| `proxy/social_models.py` | 模型目录与探测的 4 个 HTTP 叶子函数：`fetch_social_upstream_json`、`probe_social_model`、`sync_social_upstream_models`、`collect_social_model_candidates` | `client` 与 `fetch_admin_v3_json` / `fetch_upstream_json` 由 `server` 封装显式传入，`patch.object(server, "probe_social_model" / "fetch_social_upstream_json" ...)` 继续生效 |
| `proxy/forwarding.py` | 转发头白名单 `build_forward_headers` / `build_exa_forward_headers`、`parse_json_body`、`forward_raw_response`、`_upstream_retry_headers` | 无状态 |
| `proxy/usage_payloads.py` | `normalize_usage_payload`（Tavily / Firecrawl 用量字段归一） | 只依赖 `runtime` 的两个纯函数 |

依赖方向：`runtime` ← `tavily_upstream` / `social_payloads` / `usage_payloads`；
`social_config` ← `social_admin` / `social_models` / `server`；`social_admin` 与 `social_models`
互不依赖；`forwarding` 独立；`server` 位于顶端，import 并重导出被移动的名字或提供同名薄封装，
`tests/` 中 `server.X` 的直接调用与 `patch.object(server, X)` 语义不变。
`DiagnosticMiddleware` 留在 `server.py`（它写 `server.logger`，测试按该名字断言告警）。

### 2.4 关键路径去重：三份 key 池转发循环收敛

Tavily（pool 模式）、Firecrawl、Exa 三条代理路由各有一份结构相同的循环：取 key →
发请求 → 分类失败 → `pool.report_result` → `db.log_usage` → 失败换 key / 池空选最可恢复失败。
本轮收敛为 `proxy/server.py` 中的 `_forward_via_key_pool(...)`：

- 路由只声明四件事：`next_key`（含 Firecrawl crawl job 归属 key 的优先路径）、
  `send`（含 Tavily gateway fallback / Firecrawl body 重写 / Exa 头）、
  `classify`（`_upstream_key_failure` 的 service/operation 参数）、`no_key_error`。
- Firecrawl 的 crawl 状态 403/404「scope miss 换 key」通过 `should_retry` /
  `exhausted_fallback` 两个可选钩子保留原语义；Exa 的 `operation` 通过 `report_operation` 传递。
- 「每次物理尝试必报池并记一条 usage」「失败分类决定轮换」「池空先选 429 再选终态失败」
  从此只有一个实现位置，后续改轮换语义不需要改三处。

新增 `tests/test_proxy_module_boundaries.py`（11 项）：重导出同一性（含 `social_config` /
`social_admin`）、注入 client 的契约（Tavily 摘要、Social admin JSON、Social 模型目录 GET、
`server.http_client` 替换后各 wrapper 读取新值）、`collect_social_model_candidates` 走可 patch 的
下游取数、`resolve_social_gateway_state_for_config` 经 server 封装读取当前 client、`build_candidate_social_config`
从 upstream 派生 admin base URL、纯函数边界行为。

抽取后自查（逐函数 AST 对比原 `server.py` 函数体）抓出并修复 1 处切块 off-by-one：
`_derive_social_gateway_admin_base_url` 丢了末尾 `return upstream_base_url`（非 `/v1` 结尾时返回 None），
补回并加回归测试（去掉修复会失败）。

## 2.5 截图

改造前（1280 浅色）：`images/console-before-light.png`

改造后：
- 桌面 1440 浅色：`images/console-after-light-1440.png`
- 桌面 1280 深色：`images/console-after-dark.png`
- 移动 390：`images/console-after-mobile-390.png`
- Social 工作台（2×2 概览）：`images/console-after-social.png`
- Firecrawl API Key 表：`images/console-after-firecrawl-keys.png`
- 控制台设置弹窗：`images/console-after-settings.png`
- MySearch 接入台：`images/console-after-mysearch.png`

## 3. 验证

- `python -m unittest discover -s tests`：1,436 项全部通过（见
  `.codex-tasks/20261227-design-overhaul/RESULTS.md` 的最终计数）。
- `ruff check .`、`node --check proxy/static/js/console.js`、`bash scripts/check_sync.sh` 通过。
- `ui_sweep.py`：86 项布局检查全部通过 —— 9 个宽度（320–1920）× 2 主题 × 3 工作台（54）+
  Key 表不溢出（18）+ 设置弹窗 2 宽度 × 2 主题（4）+ `/mysearch` 5 宽度 × 2 主题（10）
  （无横向溢出、摘要带 6 格不溢出、面板/tab 不溢出、kicker 与状态 pill 不竖排）。
- 浏览器走查（Playwright）：Tavily / Firecrawl / Social 三个工作台、Token / API Key 表、
  请求诊断抽屉、设置弹窗三个 tab、`/mysearch`、浅/深主题、390 宽移动端；预览服务重启后
  `/`、`/mysearch` 均 200。

## 4. 未完成与继续路径

`proxy/server.py` 仍有四个强耦合簇，本轮按依赖宽度判据判定「不划算」而未拆：

| 簇 | 外部依赖 | 阻塞点 |
|---|---|---|
| Social 运行时（key 调度 / 冷却 / 尝试执行） | `social_upstream_key_schedule` / `_cursor` / `_generation` 等可变全局 | 测试直接重赋 `server.social_upstream_key_cursor = 0`；需先迁到显式 state 对象并同步改测试 |
| Social 模型选模编排 | `probe_and_refresh_social_models` 及状态函数 + 6 个被 patch 的协作者（叶子 HTTP 适配器已拆到 `social_models.py`） | 编排器在 server 内直接按名字调用 `probe_social_model` / `collect_social_model_candidates` 等；整体迁出需把协作者全部改为注入 |
| 用量同步与仪表盘聚合 | 150 个闭包成员 | 与 Social/设置/统计互相引用；建议连同 `/api/stats` 视图模型一起重设计 |
| 控制台 API 形状 | `/api/stats`、`/api/settings`、`/api/keys`、`/api/tokens` 四个大 payload | 前端仍做大量派生计算；若要「服务端视图模型」需同步改 JS 与测试 |

`mysearch/clients.py` 的结构性上限见 `llmdoc/architecture/module-layout.md`，本轮未触碰。
