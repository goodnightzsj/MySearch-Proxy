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
- 近 30 天用量趋势（第三轮）：`images/console-after-trend-30.png`
- 系统总览工作台（第四轮）：`images/console-after-overview-light-1440.png`、
  `images/console-after-overview-dark.png`、`images/console-after-overview-mobile-390.png`
- 最近调用（第五轮）：`images/console-after-recent-calls-light-1440.png`、`images/console-after-recent-calls-dark.png`
- 命令面板与窗口聚合（第八轮）：`images/console-after-palette-light-1440.png`、
  `images/console-after-palette-dark.png`、`images/console-after-palette-mobile-390.png`、
  `images/console-after-trend-delta-1440.png`、`images/console-after-recent-summary-1440.png`
- 总览 sparkline 与跨工作台最近调用（第十轮）：`images/console-after-overview-sparklines-1440.png`、
  `images/console-after-overview-recent-1440.png`
- 快捷键说明（第十二轮）：`images/console-after-shortcut-help-1440.png`、`images/console-after-shortcut-help-mobile-390.png`
- 趋势「24 小时」视图（第十三轮）：`images/console-after-trend-hourly-1440.png`、
  `images/console-after-trend-hourly-dark.png`、`images/console-after-trend-hourly-mobile-390.png`
- 自动刷新开关（第十四轮）：`images/console-after-auto-refresh-1440.png`、`images/console-after-auto-refresh-dark.png`
- 24 小时环比（第十五轮）：`images/console-after-trend-hourly-delta-1440.png`
- 命令面板「最近使用」（第十六轮）：`images/console-after-palette-recent-1440.png`
- 趋势「上期」空心柱对照（第十七轮）：`images/console-after-trend-ghost-1440.png`、`images/console-after-trend-ghost-dark.png`
- 趋势数据表「上期」列（第十八轮）：`images/console-after-trend-table-prev-1440.png`
- 近 28 天活跃度热力图（第十九轮）：`images/console-after-heatmap-1440.png`、`images/console-after-heatmap-dark.png`、
  `images/console-after-heatmap-mobile-390.png`
- 工作台级热力图（第二十轮）：`images/console-after-heatmap-workspace-1440.png`
- MySearch 接入台最近调用（第二十一轮）：`images/console-after-mysearch-recent-1440.png`
- 近 7 天调用构成（第二十二轮）：`images/console-after-usage-mix-1440.png`、`images/console-after-usage-mix-dark.png`、
  `images/console-after-usage-mix-mobile-390.png`
- 导出范围与同步按钮去死控件（第二十三轮）：`images/console-after-sync-button-1440.png`
- 调用构成环比（第二十四轮）：`images/console-after-usage-mix-delta-1440.png`
- 热力图数据表（第二十五轮）：`images/console-after-heatmap-table-1440.png`
- 延迟可见性（第二十七轮）：`images/console-after-latency-1440.png`
- 调用构成按端点（第二十八轮）：`images/console-after-mix-endpoint-1440.png`、`images/console-after-mix-endpoint-mobile-390.png`
- 调用构成按 Token（第二十九轮）：`images/console-after-mix-token-1440.png`、`images/console-after-mix-token-mobile-390.png`
- 接入台上游分布（第三十轮）：`images/console-after-mysearch-upstream-1440.png`、`images/console-after-mysearch-upstream-mobile-390.png`
- 工作台失败原因（第三十二轮）：`images/console-after-workspace-failures-1440.png`、`images/console-after-mysearch-failures-1440.png`
- 回到顶部（第三十五轮）：`images/console-after-back-to-top-1440.png`、`images/console-after-back-to-top-mobile-390.png`
- 界面偏好重置（第三十六轮）：`images/console-after-prefs-reset-1440.png`

## 3. 验证

- `python -m unittest discover -s tests`：1,571 项全部通过（第三十六轮后；见
  `.codex-tasks/20261227-design-overhaul/RESULTS.md` 的最终计数）。
- `ruff check .`、`node --check proxy/static/js/console.js`、`bash scripts/check_sync.sh` 通过。
- `ui_sweep.py`：132 项布局检查全部通过 —— 9 个宽度（320–1920）× 2 主题 × 4 工作台（72，第四轮加入总览）+
  Key 表不溢出（18）+ 命令面板 18（第八轮）+ 设置弹窗 2 宽度 × 2 主题（4）+ `/mysearch` 5 宽度 × 2 主题（10）+
  `/mysearch` 命令面板 10（第八轮）
  （无横向溢出、摘要带 6 格不溢出、面板/tab 不溢出、总览卡片/告警/接入条不溢出、kicker 与状态 pill 不竖排）。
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

## 5. 第三轮（2026-12-27 深夜）：用量趋势与刷新体验

前两轮解决「看起来怎么样」和「代码怎么分」；这一轮补控制台最缺的**时间维度**——
此前所有用量数字都是「今日 / 本月」计数器，看不到趋势，也看不到失败分布。

### 5.1 后端：每日用量趋势

- `proxy/database.py` 新增 `get_usage_trend(days=14, service=None, token_ids=None)`：
  按 UTC 日期 `substr(created_at, 1, 10)` 分组返回 `{date, success, failed, total}`，
  升序、缺失日期补零；窗口用 `created_at >= 起始日` 走既有索引；
  过滤语义与 `get_usage_stats` 一致（`service="mysearch"` 不按 service 过滤；
  `token_ids=[]` 直接返回全零不查库）；`days` 夹在 1..90。
- `proxy/server.py`：`USAGE_TREND_DAYS = 30`（一次取 30 天，前端按 7/14/30 切片）；
  `build_service_dashboard` 加 `trend`（按 service 过滤），`build_mysearch_dashboard` 加
  `trend`（按 mysearch token 集合过滤），随 `/api/stats` 的 8 秒缓存一起返回。

### 5.2 前端：趋势卡（dataviz 规范）

- `renderUsageTrend(service, payload)` 渲染在服务概览统计卡与「调用方式 / 接线摘要」之间，
  `/mysearch` 页配置 tab 底部同样渲染（`#trend-mysearch`）。
- 形式：成功 / 失败**堆叠柱**（成功在基线、失败在上），柱宽上限 24px、堆叠段 2px 表面间隙、
  顶部 4px 圆角、发丝线网格（顶 / 中 / 0）、y 轴取整刻度 `niceTrendMax`（2/4/10/20/40/…，
  峰值保留真实数值）、x 轴只标首 / 中 / 末日期。
- 摘要行：N 天合计、成功率、失败次数、峰值（日期）；时间范围 **7 / 14 / 30 天** 切换
  （复用 `.mini-switch` 分段控件，方向键可达），选择写入 `localStorage` 的
  `mysearch_proxy_trend_days`，切换时重渲染所有可见工作台与 mysearch。
- 交互：每根柱可聚焦（`role="img"` + `aria-label`），悬停 / 聚焦由 `showTrendTip` 显示
  单行 tooltip 并**夹在卡片边界内**（避免窄屏横向溢出）；`<details>` 提供 14/30 行数据表。
- 配色用 `dataviz/scripts/validate_palette.js` 实测通过（不是目测）：
  light `#0f7d5a` / `#c23c2c`（CVD ΔE 8.9），dark `#2fb878` / `#bf3a2a`（ΔE 14.8），
  亮度带、色度下限、3:1 对比度全部 PASS；令牌为 `--chart-ok` / `--chart-fail`。
- 空数据：全零时只显示「近 N 天暂无调用记录」与范围切换，不画空图。

### 5.3 刷新体验

- 顶栏「最近刷新 …」从静态 `<span>` 改为按钮（`#hero-focus-stamp`）：点击 `refreshFromStamp`
  强制刷新，刷新中显示「刷新中…」，失败恢复原文本并 toast。
- 窗口重新获得焦点 / 标签页切回可见时，若距上次成功刷新超过 20 秒，`maybeRefreshOnReturn`
  静默刷新一次（不打断、不报错）。
- 静态资源版本 `?v=console-redesign-6`。

### 5.4 测试与验证

- `tests/test_usage_trend.py`（4 项）：零填充 / 升序 / 今日收尾、service 过滤与 mysearch 语义、
  `token_ids` 过滤与空列表、`days` 夹取。
- `tests/test_console_usage_trend.py`（6 项）：堆叠柱与摘要 / 数据表 / 无障碍属性、
  空态与缺失态、`niceTrendMax` 取整、7/14/30 切换重渲染与 localStorage 持久化。
- 浏览器走查（Playwright）：浅 / 深 / 390 宽截图、tooltip 夹边、键盘聚焦、数据表展开、
  7→14→30 切换与刷新后保持、刷新按钮时间戳更新、`/mysearch` 趋势切换。
- `ui_sweep.py` 86/86 通过；全量测试 1,446 项通过；`ruff check .`、`node --check`、`check_sync.sh` 通过。

## 6. 第四轮（2026-12-28 凌晨）：系统总览工作台

前三轮分别解决视觉、结构、时间维度；这一轮补**空间维度**——控制台此前默认落在某个 provider 工作台，
没有一页能同时回答「现在哪个工作台需要处理、各自水位如何、全站调用趋势怎样」。

### 6.1 后端：全站用量趋势端点

- `proxy/server.py` 新增 `GET /api/overview`（`verify_admin`）：返回
  `{"trend": db.get_usage_trend(days=USAGE_TREND_DAYS)}`——`service=None` 汇总全部 service，
  含记在 `mysearch` 下的 Social 搜索记录（`endpoint='social/search'`，`token_id` 可为空）。
- 独立于 `/api/stats`：后者的顶层键集合 `{"services","social","mysearch","meta"}` 是既有契约
  （`tests/test_scoped_stats.py` 精确断言），不往里塞新键。前端 `refresh()` 在 `scope.core`
  时与 `/api/stats` 并行请求该端点（先发 stats 再发 overview，保持既有测试的请求顺序断言），
  失败只丢弃趋势、不阻塞主刷新；响应沿用 `statsMetaGeneration` 的代次守卫，旧代次不覆盖新数据。

### 6.2 前端：总览工作台

- `WORKSPACE_META` 增加 `overview`（label `总览`，排在最前）；`activeService` 默认值由 `tavily`
  改为 `overview`（未保存过偏好的新会话直接落到总览；已保存的偏好不变；非法/被禁用偏好仍回退 `tavily`）。
- `getOverviewSummary(services, social)` 复用各工作台既有 `workspaceSignal` / `getWorkspaceSnapshot`，
  汇总 danger / warn 列表、已接通数、今日调用、Key / Token 合计；`workspaceSignal('overview')`
  给出聚合状态：有 danger → `${n} 项待接通`，否则有 warn → `${n} 项需关注`，否则 `全部正常`。
- `renderSystemOverview()` 渲染四块：
  1. **需要关注**（`#overview-alerts`）：仅 danger / warn 工作台，逐条给出状态、说明与「查看 X」按钮；全部正常时不渲染。
  2. **工作台卡片**（`#overview-grid`）：Tavily / Exa / Firecrawl / Social 各一张，含状态 pill、
     模式、主指标（上游活跃 Key / 可用账号 / 真实剩余等，取 `getWorkspaceSnapshot`）、今日调用、Token、
     底部额度或 `活跃 Key X / Y`、进入工作台按钮。
  3. **全站用量趋势**（`#trend-overview`）：复用 `renderUsageTrend('overview', latestOverview)`，
     标题为「全站近 N 天用量」，说明注明「全部工作台（含 Social）」，7/14/30 切换同步重渲染。
  4. **MySearch 接入**（`#overview-access`）：通用 Token 数、今日调用 / 成功率、本月调用与打开接入台按钮。
- 头部 Live Status：`已接通 X / Y 个工作台 · N 项需要关注 · 最近刷新 …`；「刷新总览」按钮走
  `runWithBusyButton` + `refresh({force: true})`。顶栏 hero 在总览下直接显示聚合摘要；
  「请求诊断」在总览下打开「全站请求诊断」（`/api/diagnostics?service=mysearch` 即全 provider 范围）。
- 样式：复用 `service-toggle-mark` / `service-chip` 配色并新增 `overview`（墨色），卡片顶边用各 provider
  主色发丝线；`grid-template-columns: repeat(auto-fit, minmax(220px, 1fr))`（1440 四列、1280 四列、
  720 两列、390 单列）；告警条沿用 `dashboard-error` 的 `color-mix` 危险/警告底色约定；移动端
  `总览` 切换项加宽到 196px，避免计数状态 pill 把「总览」挤成竖排。
- 静态资源版本 `?v=console-redesign-7`。

### 6.3 测试与验证

- `tests/test_overview_endpoint.py`（2 项）：未认证 401；响应仅含 `trend`、30 天、零填充升序、
  含 `mysearch`/Social 记录、窗口外不计。
- `tests/test_console_overview.py`（6 项）：聚合信号与合计、总览渲染（告警 / 卡片 / 趋势 / 接入 / 空告警）、
  7/14/30 同步重渲染总览趋势、默认落地与切换器首位、禁用 provider 仍回退 tavily、
  `refresh()` 并行取 `/api/overview` 且失败不阻塞、非 core scope 不请求。
- `tests/test_console_refresh_controls.py`（4 项，第三轮刷新按钮 / 返回自动刷新的行为回归，随本轮补入）。
- 全量 **Ran 1458 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；
  `ui_sweep.py` **104/104**（新增 overview 工作台 × 9 宽度 × 2 主题，并检查卡片 / 告警 / 接入条不溢出）。
- 浏览器走查（Playwright）：默认落到总览、切换器首位与计数 pill、卡片 / 告警跳转、刷新按钮、
  范围切换、全站诊断抽屉、浅 / 深 / 1440 / 1280 / 720 / 390 截图。
- 截图：`images/console-after-overview-light-1440.png`、`images/console-after-overview-dark.png`、
  `images/console-after-overview-mobile-390.png`。

## 7. 第五轮（2026-12-28 凌晨）：最近调用与首屏传输

第四轮补了全站总览，但「请求诊断」抽屉只读 MCP 上报的 tool_requests / request_attempts
（生产近 7 天仅 3 条），而代理真正落盘的 usage_logs 近 30 天有 751 条、近 7 天失败原因
（如 exa `key_pool_empty` ×4）在控制台无处可看。这一轮把 usage_logs 接到工作台，并把
控制台首屏传输量压到原来的约 22%。

### 7.1 后端：最近调用查询与 payload

- `proxy/database.py` 新增 `get_recent_usage_logs(service=None, limit=10, hours=168)`：
  按 `id` 倒序取窗口内最近记录；`created_at` 用 `strftime('%Y-%m-%dT%H:%M:%SZ', …)` 转成
  带 `Z` 的 ISO UTC 字符串（前端 `formatTime` 才能按本地时区正确显示）；`LEFT JOIN tokens`
  带出 `token_name`；只返回 `id / service / endpoint / success / latency_ms / created_at /
  failure_reason / upstream_status / token_id / token_name`，不含任何凭证或请求内容；
  `hours` 夹 1..168、`limit` 夹 1..100；`service="mysearch"` 与 `get_usage_stats` 一致不过滤。
- `proxy/server.py`：`RECENT_USAGE_HOURS = 168`、`RECENT_USAGE_LIMIT = 10`；
  `build_service_dashboard` payload 增加 `recent_usage`，随 `/api/stats` 的 8 秒缓存一起下发
  （不改 `/api/stats` 顶层键）。

### 7.2 前端：工作台「最近调用」卡

- 三个 provider 的概览 tab 在趋势卡与「调用方式 / 接线摘要」之间新增 `#recent-usage-{service}`，
  `renderProviderWorkspace` 调用 `renderRecentUsage(service, payload.recent_usage)`：
  表头 时间 / 端点 / 结果 / 耗时 / 失败原因 / Token；失败行浅红底 + 红点「失败」并显示
  `failure_reason` 与 `HTTP <upstream_status>`；Token 列显示备注名，空名时退回 `#id`；
  无记录时只显示空态说明（近 N 天）。
- 时间列用 `formatTime(ISO Z)` 按本地时区显示（与顶栏「最近刷新」同一时钟）。
- 移动端（≤720px）不沿用 `.table-wrap` 的「一行一卡」，改为两列三行网格
  （时间 / 结果、端点 / 耗时、失败原因），成功行隐藏失败原因列，10 条记录从约 2,100px 压到约 840px。
- 静态资源版本 `?v=console-redesign-8`。

### 7.3 传输：gzip 与版本化静态资源长期缓存

- `proxy/server.py` 加 `GZipMiddleware(minimum_size=1024)`：控制台首屏
  console.js 245,530 → 57,790 B（-76%）、console.css 88,737 → 16,007 B（-82%）、
  控制台 HTML 36,144 → 7,618 B（-79%），合计约 370KB → 81KB；`/health`（947 B）等小响应不压缩。
  proxy 无流式响应，不存在与 SSE 冲突。
- `VersionedStaticFiles`：静态资源 URL 带 `?v=` 时返回
  `Cache-Control: public, max-age=31536000, immutable`（配合每次发版 bump 版本串），
  无版本串保持默认协商缓存。
- 新增 `tests/test_proxy_static_delivery.py`（3 项）：版本化资源 gzip + immutable 且解压后与
  磁盘字节一致、无版本串不返回 immutable、HTML 压缩而小响应不压缩。

### 7.4 测试与验证

- `tests/test_recent_usage_logs.py`（3 项）：倒序 / ISO Z / token 名 join / 不泄露原始 token/key、
  service 过滤与 mysearch 语义 / limit / hours 夹取、`build_service_dashboard` payload 含 `recent_usage`。
- `tests/test_console_recent_usage.py`（4 项）：行渲染（状态 / 耗时 / 原因 / HTTP 码 / Token 名 / 移动端
  data-label）、XSS 转义与空值占位、空态与缺失态、`formatUsageWindow`、移动端规则确实位于
  `@media (max-width: 720px)` 块内（修掉本轮把规则误写进 `@container key-list` 块导致静默失效的问题）。
- 全量 **Ran 1468 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 104/104。
- 浏览器走查：tavily / firecrawl 概览的最近调用（失败行 / HTTP 502 / Token 名）、深色、390 宽两列三行、空态。
- 截图：`images/console-after-recent-calls-light-1440.png`、`images/console-after-recent-calls-dark.png`。


## 8. 第六轮（2026-12-28 凌晨）：总览失败原因与无障碍清零

第五轮把 usage_logs 接到各工作台；这一轮把「失败」提到总览首屏，并用 axe-core 把控制台的
无障碍违规清零（修复前 4 类、修复后 19 个屏幕/主题组合 0 违规）。

### 8.1 总览：近 7 天失败原因

- `proxy/database.py` 新增 `get_usage_failures(hours=168, limit=5)`：失败调用按
  `(service, failure_reason)` 聚合、按次数倒序（并列按 service/reason 排序），`total` 始终是窗口内
  全部失败数；`failure_reason` 为空归入 `""`（前端显示 `unknown`）。
- `GET /api/overview` 响应扩展为 `{"trend", "failures"}`（端点第四轮新增，无既有契约包袱；
  `USAGE_FAILURE_HOURS=168`、`USAGE_FAILURE_LIMIT=5`）。
- 总览新增 `#overview-failures`（告警条与工作台卡片之间）：标题「近 7 天失败原因」+「共 N 次失败」，
  每个 `service · reason ×count` 渲染为可点击 chip，点击跳到对应工作台（记在 mysearch 下的
  Social 搜索失败跳到 Social 工作台）；无失败时不渲染。`overview-failures-card` 已纳入 `ui_sweep` 溢出检查。

### 8.2 无障碍：axe-core 清零

用 axe-core 4.10.2 对登录页、overview / tavily / firecrawl / social（浅/深）、Token / Key 表、
诊断抽屉、设置弹窗三个 tab、`/mysearch` 三个 tab 共 19 个屏幕组合扫描，修复以下问题后全部为 0：

| 问题 | 位置 | 修复 |
|---|---|---|
| `landmark-one-main` / `page-has-heading-one` / `region` | 登录页 | `#login-box` 由 `<div>` 改为 `<main>`，登录标题 `<h2>` → `<h1>`（CSS `.auth h2` → `.auth h1`） |
| `landmark-one-main` / `region` | `/mysearch` | `#dashboard > .container` 改为 `<main class="container">` |
| `aria-allowed-role`（minor） | 详情抽屉 | `<aside role="dialog">` 改为 `<div role="dialog">`（`aside` 不允许 `dialog` 角色） |
| `scrollable-region-focusable`（serious） | `/mysearch` 与 Social 的 `.env` / 安装命令 / curl 代码块 | 5 个 `<pre class="code-block">` 加 `tabindex="0"` |
| `nested-interactive`（serious） | Token 表行 | 行不再 `role="button"` + `tabindex`（内含「复制」按钮）；改为与 Key 表一致的 `token-detail-button` 真按钮（`aria-label` + `event.stopPropagation()`），行保留 `onclick` 供鼠标；删除因此失效的 `handleTableRowKey` |

- 新增 `tests/test_console_accessibility_markup.py`（4 项）钉住登录 main/h1、抽屉 div dialog、mysearch main、代码块 tabindex。
- `tests/test_console_operations.py` 的 `test_row_keyboard_leaves_nested_button_activation_alone` 随行键盘处理删除，
  替换为 `test_token_rows_use_detail_button_instead_of_row_button_role`。
- 资源版本 `?v=console-redesign-9`（CSS/JS 变化必须 bump，否则 `immutable` 缓存会一直返回旧资源）。

### 8.3 测试与验证

- `tests/test_overview_endpoint.py` 更新为断言 `{"trend", "failures"}` 与失败聚合（exa `key_pool_empty` ×2、
  firecrawl `rate_limited` ×1，7 天窗外不计）；`tests/test_recent_usage_logs.py` 新增 `get_usage_failures` 聚合测试；
  `tests/test_console_overview.py` 新增失败 chip 渲染 / 空态测试。
- 全量 **Ran 1474 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 104/104；
  axe-core 19 个屏幕组合 0 违规；浏览器走查失败 chip 点击、Token 详情按钮 Enter 打开抽屉。
- 截图刷新：`images/console-after-overview-light-1440.png`（含失败原因卡）、`console-after-overview-dark.png`、
  `console-after-overview-mobile-390.png`。


## 9. 第七轮（2026-12-28 凌晨）：Social 最近调用与 llmdoc 同步

- **Social 工作台最近调用**：`get_recent_usage_logs` 增加 `exact_service` 与 `endpoint` 过滤
  （`service="mysearch"` 默认不按 service 过滤的语义保持不变；Social 面板按
  `service="mysearch" AND endpoint="social/search"` 精确取数，避免把 mysearch token 打到
  provider 路由的记录混进来）。`build_social_dashboard` payload 增加 `recent_usage`；
  Social 状态 tab 在 `#social-board` 下方新增 `#recent-usage-social`，`renderSocialWorkspace`
  入口处调用 `renderRecentUsage('social', social?.recent_usage)`（两个早返回分支之前，保证
  任何状态都渲染）。无 `social/search` 记录时显示空态。
- **llmdoc 同步**：`llmdoc/architecture/proxy-first.md` 的控制台条目与 `llmdoc/guides/common-workflows.md`
  第 6–11 条更新为当前实现（默认落 `overview`、趋势卡 / 最近调用卡、summary-strip 六信号、
  Token 行真实按钮、main 地标与 axe 清零），并新增第 12 条记录 `/api/stats` 顶层键契约、
  `/api/overview`、gzip 与 `?v=` immutable 缓存。
- 资源版本 `?v=console-redesign-10`。
- 测试：`tests/test_recent_usage_logs.py` 补 `exact_service` / `endpoint` 过滤与
  `build_social_dashboard` payload（共 5 项）；`tests/test_console_recent_usage.py` 补 Social 容器接线（共 5 项）；
  全量 **Ran 1476 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 104/104；
  axe-core 复查 Social 0 违规。


## 10. 第八轮（2026-12-28 凌晨）：命令面板、趋势环比与最近调用窗口聚合

### 10.1 命令面板（⌘K / Ctrl+K）

- 前端（`proxy/static/js/console.js`）：新增 `getCommandPaletteItems` / `filterCommandPaletteItems` /
  `renderCommandPalette` / `openCommandPalette` / `closeCommandPalette` / `toggleCommandPalette` /
  `onCommandPaletteInput` / `moveCommandPaletteActive` / `handleCommandPaletteKey` / `runCommandPaletteItem`。
  - 条目：工作台切换（`WORKSPACE_META` 全量）、当前工作台分区（provider 概览 / Token / API Key；Social 状态 / 接线）、
    动作（刷新控制台数据 / 切换主题 / 请求诊断 / 控制台设置 / 打开 MySearch 接入台或返回控制台 / 复制 `.env`）、
    Token 直达（`openTokenDetail`，label 带服务名，匿名 token 用 `maskToken` 掩码）。
  - 过滤：label / hint / group / keywords 子串不区分大小写；渲染上限 12 条；空结果渲染「没有匹配的命令」。
  - 键盘：全局 `Cmd/Ctrl+K` 切换开关（`#dashboard` 隐藏时不响应）；输入框内 ↑↓ 循环、Enter 执行、Esc 关闭；
    ARIA combobox + listbox + `aria-activedescendant` + option `aria-selected`。
  - 与既有 overlay 机制统一：`OVERLAY_PRIORITY` 首位加入 `command-palette`，复用 `syncOverlayState` /
    `rememberOverlayFocus` / `restoreOverlayFocus` / `focusOverlay` / `trapOverlayFocus`；关闭时若隐藏输入框
    仍持焦（Cmd+K 从 body 唤起的情况），焦点回落到可见的 `.palette-trigger, .palette-btn`。
  - 模板：`console.html` 在 `switcher-head` 顶部加 `.switcher-head-top` + `.palette-trigger`（「搜索 ⌘K」，
    ≤720 随 `switcher-head` 一起隐藏，不挤占移动端顶栏）；`mysearch.html` 在 `access-shell-actions` 加
    `.palette-btn`；两页都新增 `#command-palette` 对话框壳（`.command-palette-shell.hidden`）。
  - 非 Mac 平台由 `isMacPlatform()` 把 `.palette-kbd` 文案换成 `Ctrl K`。
- 刷新动作与顶栏刷新按钮共用 `forceRefreshConsole()`（`refreshFromStamp` 改为薄封装）。
- CSS：`.command-palette*` / `.command-option*` / `.palette-kbd` / `.palette-trigger` / `.switcher-head-top`；
  移动端规则（≤720）在 `@media (max-width: 720px)` 块内（贴近顶部、隐藏 hint 与 footer）。

### 10.2 用量趋势环比

- 后端：`USAGE_TREND_DAYS` 30 → 60（`get_usage_trend` 上限 90 不变）；前端按所选 7/14/30 天切片，
  取紧邻的等长上一周期（`allDays.slice(len - 2w, len - w)`），仅当上一周期完整且有调用时显示
  「较前 N 天 ↑/↓ x% / → 持平」。切换窗口时环比随所选天数重新对齐。

### 10.3 最近调用窗口聚合

- 后端：`get_recent_usage_logs` 返回新增 `summary`（`{total, success, failed, p50_ms, p95_ms}`，
  最近秩分位 `_percentile`，覆盖窗口内全部记录，不受 `limit` 截断）与 `top_endpoints`
  （按次数倒序前 3，`[{endpoint, count}]`）；空窗口 `p50_ms` / `p95_ms` 为 `null`。
- 前端：`renderRecentUsage` 在表头上方渲染 `.recent-usage-summary`（复用 `.usage-trend-summary`
  样式）+ 端点 chips（`.recent-usage-endpoint`）；缺 `summary` 的旧 payload 不渲染该条（向后兼容）。

### 10.4 测试与验证

- 新增 `tests/test_console_command_palette.py`（8 项：条目/执行、过滤、渲染上限与空态、开关与 overlay 状态、
  键盘导航、同步/异步失败 toast、overlay 优先级与快捷键接线、两页模板契约）。
- `tests/test_console_refresh_controls.py` 抽出 `forceRefreshConsole` 并新增 1 项；
  `tests/test_recent_usage_logs.py` 补 summary / top_endpoints / 分位 / 空窗口（+1 项，共 6 项）；
  `tests/test_console_recent_usage.py` 补 summary 条与端点 chip 渲染（+1 项，共 6 项，并在移动端块检查加入
  `.command-palette-foot`）；`tests/test_console_usage_trend.py` 补环比（+1 项，共 7 项）；
  `tests/test_overview_endpoint.py` 把「窗口外」种子行改到 70 天（60 天趋势外）。
- 全量 **Ran 1488 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 132/132
  （新增命令面板：console 9 宽度 × 2 主题 + `/mysearch` 5 宽度 × 2 主题，检查对话框在视口内且不溢出）；
  axe-core 4.10.2：console 关闭/打开命令面板、`/mysearch` 打开命令面板均 0 违规；Playwright 走查
  真实 Meta+K、输入过滤、Enter 执行切换工作台、Esc 关闭与焦点回落、深色与 390 宽。
- 文档：`proxy/README.md` 更新工作台 / 命令面板说明与 `/api/overview`、`/api/diagnostics`、`/api/stats`
  的 trend / recent_usage 说明。
- 截图：`images/console-after-palette-light-1440.png`、`console-after-palette-dark.png`、
  `console-after-palette-mobile-390.png`、`console-after-trend-delta-1440.png`、
  `console-after-recent-summary-1440.png`。
- 资源版本 `?v=console-redesign-11`。


## 11. 第九轮（2026-12-28 凌晨）：URL 深链、趋势图键盘导航与移动端 a11y 补漏

### 11.1 URL hash 深链

- 控制台：hash 与 `activeService` + 当前 workspace tab 双向同步。
  - 格式：`#/overview`、`#/tavily`（概览）、`#/tavily/tokens`、`#/firecrawl/keys`、`#/social/integration`；
    `parseWorkspaceHash` 对未知 service 返回 `null`（禁用/未知服务不生效），未知 tab 回退 `overview`；
    `buildWorkspaceHash` 生成规范形式（overview tab 省略）。
  - 同步策略：用户切工作台（`setActiveService`）`history.pushState`（浏览器后退可回到上一个工作台）；
    切分区（`setWorkspaceTab`）与初始规范化 `history.replaceState`（不污染历史）；
    hash 驱动的切换（`{fromHash: true}`）不再 push。
  - 启动：`initWorkspaceHash()` 在 `renderServiceShells()` 之后运行；合法 hash 覆盖 localStorage 偏好并
    `applyActiveService()` + `setWorkspaceTab()`；无 hash 时把当前工作台写成规范 hash。
  - 前进/后退：监听 `popstate` 与 `hashchange` → `applyWorkspaceHash(location.hash)`。
- `/mysearch`：`#/config` / `#/install` / `#/tokens` 与 quickstart tab 同步（启动时设置
  `activeQuickstartTab`，`setQuickstartTab` 用 `replaceState` 写回）。
- 命令面板新增动作「复制当前视图链接」（`copyCurrentViewLink`，成功 toast「已复制当前视图链接」）。

### 11.2 趋势图键盘导航

- `.trend-col` 改为 roving tabindex（仅首柱 `tabindex="0"`，其余 `-1`），`.trend-chart` 绑定
  `onkeydown="handleTrendChartKey(event)"`：←/↑ 上一柱、→/↓ 下一柱（首尾循环）、Home/End 首尾，
  移动后更新 roving tabindex 并 focus（触发既有 `showTrendTip` onfocus）。

### 11.3 移动端 a11y 补漏

- 390 宽 axe 扫描发现 `#global-summary`（≤720px 横向滚动）无焦点内容触发 `scrollable-region-focusable`；
  给 `#global-summary` 加 `tabindex="0"` 后，390 宽 4 工作台 + tavily Token/Key + 命令面板 7 个状态全部 0 违规。

### 11.4 测试与验证

- 新增 `tests/test_console_hash_routing.py`（8 项：parse/build、quickstart hash、sync push/replace、
  applyWorkspaceHash、setActiveService 的 push 语义、copyCurrentViewLink 成功/失败、趋势图方向键、源码接线）。
- `tests/test_console_command_palette.py` 补 `action-copy-link`；`tests/test_console_accessibility_markup.py`
  补 `#global-summary` tabindex。
- 全量 **Ran 1497 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 132/132；
  axe-core：390 宽 7 个状态 + 1440 命令面板 0 违规；Playwright 走查 `#/firecrawl/keys` 深链冷启动、
  `setActiveService('social')` push `#/social`、切 tab replace `#/social/integration`、`history.back()`
  还原 `#/firecrawl/keys` + API Key 分区、趋势图 ←/→ 焦点与 tooltip、`/mysearch#/install` 深链、复制链接 toast。
- 资源版本 `?v=console-redesign-12`。


## 12. 第十轮（2026-12-28 凌晨）：总览卡片 sparkline、跨工作台最近调用与 Social 趋势卡

### 12.1 后端

- `get_usage_trend(days, service=None, token_ids=None, exact_service=False, endpoint=None)`：
  新增 `exact_service` 与 `endpoint` 过滤（与 `get_recent_usage_logs` 同语义；`service="mysearch"`
  默认仍不按 service 过滤）。
- `build_social_dashboard` 增加 `trend`：`get_usage_trend(days=USAGE_TREND_DAYS, service="mysearch",
  exact_service=True, endpoint="social/search")`，与 Social 最近调用同口径。
- `GET /api/overview` 增加 `recent_usage`（无 service 过滤 → 跨工作台最近 10 条 + 窗口聚合），
  响应为 `{"trend", "recent_usage", "failures"}`。

### 12.2 前端

- 总览卡片：`getWorkspaceSparkline(service, services, social)` 从各工作台 `trend` 取最近 14 天，
  `renderOverviewSparkline` 渲染 `.overview-card-spark`（`role="img"` + aria-label「近 N 天调用共 X 次，峰值 Y 次」，
  柱色取卡片 `--card-accent`，零调用日为 `is-zero` 基线短柱）。
- 总览新增 `#recent-usage-overview`（`#trend-overview` 与 `#overview-access` 之间），
  `renderSystemOverview` 调用 `renderRecentUsage('overview', latestOverview?.recent_usage)`，复用既有汇总条与表格样式。
- Social 状态 tab 新增 `#trend-social`（`#social-board` 与 `#recent-usage-social` 之间），
  `renderSocialWorkspace` 入口调用 `renderUsageTrend('social', social)`；`setUsageTrendDays` 同步重渲染 Social 趋势。
- CSS：`.overview-card-spark` / `.overview-spark-bar` / `.is-zero`。

### 12.3 测试与验证

- `tests/test_usage_trend.py` 增 `exact_service` 与 `endpoint` 过滤（+2 项，共 6 项）；
  `tests/test_overview_endpoint.py` 断言 `{"trend","recent_usage","failures"}` 与跨工作台 recent_usage 聚合；
  `tests/test_recent_usage_logs.py` 补 Social dashboard `trend`（仅 social/search）；
  `tests/test_console_overview.py` 补 sparkline 渲染与边界（缺失/短窗口/全零，+1 项）与总览最近调用卡；
  `tests/test_console_usage_trend.py` 补 Social 趋势卡与范围切换（+1 项，共 9 项）。
- 全量 **Ran 1501 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 132/132；
  axe-core 1440 overview / social 0 违规；Playwright 走查总览卡片 sparkline（3 张卡片各 14 柱）、
  总览最近调用（汇总条 + 3 端点 chip + 10 行）、Social 趋势空态与范围切换。
- 截图：`images/console-after-overview-sparklines-1440.png`、`images/console-after-overview-recent-1440.png`。
- 资源版本 `?v=console-redesign-13`。


## 13. 第十一轮（2026-12-28 凌晨）：Key 直达、最近调用→诊断入口与移动端刷新按钮

- 命令面板：`getCommandPaletteItems` 的 console 分支在 Token 之后追加 API Key 条目
  （`key-{service}-{id}`，label 为 `email · 服务名`，无邮箱回退 `key_masked`，无掩码回退 `Key #id`；
  keywords 含 email 与 `key_masked`，执行 `openKeyDetail(service, id)`）。
- 最近调用卡：`renderRecentUsage` 头部（含空态）新增「请求诊断」按钮 → `openRequestDiagnostics()`
  （provider / social / overview 分别打开对应或全站诊断抽屉）；新增 `.recent-usage-head` flex 布局
  （space-between + wrap，按钮 `flex: 0 0 auto`）。
- 移动端刷新：≤720px 不再隐藏 `#hero-focus-stamp`（原 `display: none` 去掉，改 `margin-left: auto`
  换行右对齐），手机上也有显式的「最近刷新 …」强制刷新按钮。
- 测试：`tests/test_console_command_palette.py` 补 Key 条目（label/回退/执行/按邮箱与掩码过滤）；
  `tests/test_console_recent_usage.py` 补非空态/空态诊断按钮与 `.recent-usage-head`、720 块不再隐藏 stamp 的断言。
- 全量 **Ran 1501 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 132/132；
  axe-core 390 宽 0 违规；Playwright 走查最近调用「请求诊断」打开 `Tavily 请求诊断`、面板搜索 `pending@example`
  直达 `Firecrawl Key #3` 抽屉、390 宽 stamp 可见且无横向溢出。
- 资源版本 `?v=console-redesign-14`。


## 14. 第十二轮（2026-12-28 凌晨）：usage CSV 导出、告警「去配置」与快捷键说明

### 14.1 usage_logs CSV 导出

- 后端：`db.export_usage_logs(days=7, service=None, limit=50000)`（UTC 日窗口，按 id 倒序；
  `service="social"` 取 `mysearch + social/search`，`None`/`"all"` 不过滤；只含
  id/created_at/service/endpoint/success/latency_ms/failure_reason/upstream_status/token_id/token_name）；
  `GET /api/usage/export.csv?days=&service=`（管理员鉴权，非法 service → 400，days 夹取 1–90，
  UTF-8 BOM、`text/csv; charset=utf-8`、`Content-Disposition: attachment; filename="mysearch-usage-<scope>-<days>d-<yyyymmdd>.csv"`；
  `_csv_cell` 对 `= + - @ \t \r` 开头的文本单元格前置 `'` 防 CSV 公式注入）。
- 前端：`renderRecentUsage` 头部动作组 `.recent-usage-actions`：`导出 CSV`（`<a download>`，
  href `/api/usage/export.csv?days=7&service=<service|all>`，overview → all）+ `请求诊断`，空态同样显示。

### 14.2 告警「去配置」与设置直达

- `openSettingsModal(tabName)` 接受可选 tab（`console` / `tavily` / `social`，未知或缺省回落到当前 tab）。
- 总览告警条按钮包进 `.overview-alert-actions`：Tavily / Social 告警额外给「去配置」按钮
  （`openSettingsModal('tavily'|'social')`）；Firecrawl / Exa 无设置 tab 不显示。
- 命令面板新增动作：「打开 Tavily 设置」「打开 Social / X 设置」「查看键盘快捷键」。

### 14.3 键盘快捷键说明（`?`）

- 新增 overlay `#shortcut-help`（`OVERLAY_PRIORITY` 第二，紧随 `command-palette`）：
  `openShortcutHelp` / `closeShortcutHelp` / `toggleShortcutHelp`，复用 overlay 焦点回收；
  `isEditableTarget(target)` 让输入框/textarea/select/contenteditable 里的 `?` 照常输入；
  全局 keydown 处理 `?` 切换、`Esc` 依次关闭 command-palette → shortcut-help → app-dialog → drawer → settings。
- 模板两页新增对话框壳（`role="dialog"` + `aria-labelledby="shortcut-help-title"`、`data-overlay-autofocus` 关闭按钮、
  `kbd.palette-kbd` 随平台显示 ⌘K / Ctrl K）；CSS `.shortcut-help*` / `.shortcut-list*`，≤720 把说明折到按键下方。

### 14.4 文案修正

- 控制台 rail 的 Social Compatibility 说明里字面反引号改为 `<code>g2a_</code>` / `<code>/social/search</code>`（补 `.rail-note code` 样式）。
- `.btn` 增加 `text-decoration: none`，让 `<a class="btn">` 导出链接与按钮一致。

### 14.5 测试与验证

- 新增 `tests/test_usage_export.py`（4 项：DB 导出字段/过滤/窗口夹取/无凭证；端点鉴权、非法 service 400、
  CSV BOM/header/行值/公式注入中和/scope 文件名）。
- 新增 `tests/test_console_shortcut_help.py`（6 项：开/关/toggle 与未登录守卫、可编辑目标判断、
  `openSettingsModal(tab)` 回落、overlay 优先级与键盘接线、两页模板契约、rail 反引号修正）。
- `tests/test_console_command_palette.py` 补 3 个新动作；`tests/test_console_overview.py` 补告警「去配置」；
  `tests/test_console_recent_usage.py` 补导出链接（tavily / social / overview）与 720 块 `.shortcut-help-shell`。
- 全量 **Ran 1511 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 132/132；
  axe-core overview / tavily / 快捷键说明打开态 0 违规；Playwright 走查 `?` 打开（焦点在关闭按钮、dashboard inert）、
  Esc 关闭、命令面板输入框内 `?` 不误触发、告警「去配置」→ settings social tab、面板「Tavily 设置」→ tavily tab、
  `fetch('/api/usage/export.csv?days=7&service=tavily')` 200 + text/csv + attachment + 73 行。
- 截图：`images/console-after-shortcut-help-1440.png`、`images/console-after-shortcut-help-mobile-390.png`。
- 资源版本 `?v=console-redesign-15`。


## 15. 第十三轮（2026-12-28 凌晨）：趋势卡「24 小时」按小时视图

### 15.1 后端

- `db.get_usage_hourly(hours=24, service=None, token_ids=None, exact_service=False, endpoint=None)`：
  最近 hours 个 UTC 小时（含当前小时）的每桶 `{hour: "YYYY-MM-DDTHH:00Z", success, failed, total}`，缺失小时补零、按时间升序；
  hours 夹取 1–168；过滤语义与 `get_usage_trend` 一致（`service="mysearch"` 不过滤、`exact_service=True` 严格按 service、
  `endpoint` 精确匹配、`token_ids` 空列表返回全零不查库、非法 exact service 抛 ValueError）。
- `USAGE_HOURLY_HOURS = 24`；`/api/overview` 与 `/api/stats` 各工作台 payload（provider / mysearch / social）新增 `hourly` 字段；
  Social 的 `hourly` 同样严格按 `service="mysearch"` + `endpoint="social/search"` 过滤；`/api/stats` 顶层键集合不变。

### 15.2 前端

- 趋势卡分段控件扩为 4 项：`7 天 / 14 天 / 30 天 / 24 小时`（`renderTrendRangeButtons`；`setUsageTrendMode('hourly')`，
  localStorage 键 `mysearch_proxy_trend_mode`，默认 `daily`；点任一「N 天」会切回 daily 并写 `mysearch_proxy_trend_days`）。
- `renderUsageTrend` 统一按 `usageTrendMode` 归一化序列：daily 走 `trend`（保留上一周期环比），hourly 走 `hourly`
  （无环比，标题「近 24 小时用量」、合计「24 小时合计」、表头「时间」、图组 `aria-label="近 24 小时每小时调用量柱状图"`）。
  `formatTrendHour` / `formatTrendHourStamp` 把 UTC 小时桶换算成本地时区 `HH:MM` 与 `MM-DD HH:MM`（轴标签、aria-label、tooltip、数据表）。
- `rerenderTrendCards` 供 `setUsageTrendDays` / `setUsageTrendMode` 共用：同步重渲染可见的 provider / mysearch / overview / social 趋势卡；
  roving tabindex 与方向键/Home/End 导航在 hourly 下照常工作；空态仍保留 4 项切换按钮。
- 移动端 ≤720px：`.trend-range .mini-switch-btn` 覆盖为 `min-height: 44px`（4 个触控目标达到 44px）。

### 15.3 测试与验证

- `tests/test_usage_trend.py` 新增 `UsageHourlyTests` 3 项（补零升序/窗口边界/过滤语义/夹取）；
  `tests/test_overview_endpoint.py` 断言 payload 键 `{"trend","hourly","recent_usage","failures"}` 与 24 小时桶；
  `tests/test_recent_usage_logs.py` 补 provider / Social `hourly` 断言；
  `tests/test_console_usage_trend.py` 新增 2 项（24 列渲染、本地时区标签、模式切换与持久化、空态、缺字段清空；
  `formatTrendHour` 在 Asia/Shanghai 与 UTC 下的换算），并更新既有 harness（`usageTrendMode` / `renderTrendRangeButtons` / `rerenderTrendCards`）。
- 全量 **Ran 1516 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150（新增 hourly 状态检查）；
  axe-core overview / mysearch hourly 视图（1440/390 浅深）0 违规；Playwright 走查预览 hourly 切换、本地时区轴标签、
  键盘导航、刷新后保持、`/mysearch` 同步渲染。
- 截图：`images/console-after-trend-hourly-1440.png`、`images/console-after-trend-hourly-dark.png`、
  `images/console-after-trend-hourly-mobile-390.png`。
- 资源版本 `?v=console-redesign-17`。


## 16. 第十四轮（2026-12-28 凌晨）：Live Status 自动刷新开关

### 16.1 行为

- 全局「自动刷新」开关：`AUTO_REFRESH_KEY = 'mysearch_proxy_auto_refresh'`（`'1'`/`'0'`，默认关），
  `AUTO_REFRESH_INTERVAL_MS = 30000`；开启后每 30 秒调用一次 `forceRefreshConsole()`（`refresh({force: true})`），
  页面不可见（`document.hidden`）、未登录（`#dashboard` 隐藏）或上一次刷新未完成（`autoRefreshInFlight`）时跳过本次 tick。
- 入口：总览 / Provider / Social 工作台的 Live Status 工具盒（`.service-tool-actions` 并排于「刷新总览 / 同步用量」旁）
  与 `/mysearch` 接入台的 Live Status 工具盒各有一个 `data-auto-refresh-toggle` 按钮（`aria-pressed`，
  激活时 `is-active` + 绿点，文案「自动刷新中」）；命令面板新增「开启自动刷新（每 30 秒）/ 关闭自动刷新」动作（`action-auto-refresh`）。
- 初始化：`setAutoRefresh(autoRefreshEnabled)` 在 `renderServiceShells()` 后执行（读取 localStorage、按需启动单一定时器并同步全部按钮状态）；
  切换时写 localStorage 并 toast「已开启自动刷新（每 30 秒）/ 已关闭自动刷新」。按钮 markup 由 `autoRefreshButtonHtml()` 按当前状态生成，重渲染不丢状态。

### 16.2 测试与验证

- 新增 `tests/test_console_auto_refresh.py`（5 项：按钮状态 markup、持久化与单定时器管理、切换 toast、
  tick 仅在开启/可见/空闲时触发、模板/CSS/初始化接线）；`tests/test_console_command_palette.py` 补 `action-auto-refresh` 动作与文案切换断言。
- 全量 **Ran 1521 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；axe-core 0 违规；
  Playwright 走查预览：四个工作台按钮同步、点击后 aria-pressed/文案/绿点/toast、`runAutoRefreshTick` 推进 `lastStatsRefreshAt`、
  刷新页面后保持开启并恢复定时器、面板「自动刷新」动作切换、390 宽两按钮 44px 并排无溢出、`/mysearch` 接入台同步状态。
- 截图：`images/console-after-auto-refresh-1440.png`、`images/console-after-auto-refresh-dark.png`。
- 资源版本 `?v=console-redesign-18`。


## 17. 第十五轮（2026-12-28 凌晨）：「24 小时」视图环比（较前 24 小时）

### 17.1 后端

- `USAGE_HOURLY_HOURS` 24 → 48：`hourly` 一次返回近 48 个 UTC 小时桶（每桶仍为 `{hour, success, failed, total}`），
  前端只显示最近 24 小时，并用紧邻的前 24 小时计算「较前 24 小时」环比；`db.get_usage_hourly(hours=24)` 默认值不变。

### 17.2 前端

- `renderUsageTrend` 的 hourly 分支：`allHours = payload.hourly` → `series = allHours.slice(-24)`；当 `allHours.length >= 48`
  且前 24 小时合计 > 0 时，`deltaHtml = <span>较前 24 小时 <b>↑/↓ x% | → 持平</b></span>`，与日视图环比同一算法（四舍五入整数百分比）；
  前 24 小时为 0 或只有 24 桶（旧后端）时不显示环比。summary 模板合并为 `${windowSize} ${unitLabel}合计 …${deltaHtml}`。

### 17.3 测试与验证

- `tests/test_usage_trend.py` 新增 `test_hourly_supports_48_hour_window`（48 桶、起始桶、窗口外排除）；
  `tests/test_console_usage_trend.py` 新增 `test_hourly_view_compares_last_24h_with_previous_24h`（48 桶只画 24 列、↑50% / ↓50% / 持平、
  前 24 小时为 0 无基线、仅 24 桶不显示环比）；`test_overview_endpoint.py` / `test_recent_usage_logs.py` 随 `USAGE_HOURLY_HOURS=48` 自动适配。
- 全量 **Ran 1523 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；
  Playwright 走查预览（hourly 摘要出现「较前 24 小时 ↓ 36%」、仍 24 列、本地时区轴标签）。
- 截图：`images/console-after-trend-hourly-delta-1440.png`。
- 资源版本 `?v=console-redesign-19`。


## 18. 第十六轮（2026-12-28 凌晨）：命令面板「最近使用」

### 18.1 行为

- 执行命令时记录 `item.id`：`rememberPaletteItem(id)` 去重置顶，最多保留 `PALETTE_RECENT_LIMIT = 5` 个，
  存 localStorage `mysearch_proxy_palette_recent`（JSON 数组；损坏或非数组按空处理）。
- 空查询（或纯空白）时 `filterCommandPaletteItems` 调用 `withRecentPaletteItems`：命中的最近命令克隆为
  `group: '最近使用'` 并置顶（保留原 `run`/`label`/`hint`），其余条目顺序不变、不产生重复 id；
  已不存在的 id 跳过；非空查询仍按原分组与顺序过滤（不重排、不出现「最近使用」分组）。

### 18.2 测试与验证

- `tests/test_console_command_palette.py` 新增 `test_recent_commands_float_to_top_when_query_empty`（去重与顺序、置顶与分组、
  不重复且保留 run 处理器、非空查询不重排、上限 5 淘汰最旧、失效 id 跳过、损坏 JSON 容错、`runCommandPaletteItem` 记录）；
  harness 补 `PALETTE_RECENT_KEY` / `PALETTE_RECENT_LIMIT` 并抽取新函数。
- 全量 **Ran 1524 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；
  Playwright 走查预览（执行「切换主题」「刷新控制台数据」后重开面板，前两项为「最近使用」分组）。
- 截图：`images/console-after-palette-recent-1440.png`。
- 资源版本 `?v=console-redesign-20`。


## 19. 第十七轮（2026-12-28 凌晨）：趋势图「上期」空心柱对照

### 19.1 行为

- `renderUsageTrend` 统一维护 `previousSeries` / `previousTotals`：日视图取紧邻等长上一周期（与环比同源），
  24 小时视图取 `hourly` 前 24 个桶；`showPrevious = previousSeries.length === series.length && previousTotals > 0`。
- 有上期时：每个当前柱后垫一根空心柱（`.trend-ghost`，`height = 上期值 / 共享轴最大值`），当前柱收窄居中
  （`.trend-columns.has-prev .trend-stack { width: 56%; max-width: 16px }`，ghost `max-width: 30px`）；
  坐标轴上限取当前峰值与上期峰值的较大值再 `niceTrendMax`；图例追加「上期」空心 swatch（`.trend-swatch-prev`）；
  说明文案追加「空心柱为上一周期同日调用量 / 前 24 小时同时段调用量」；每列 `aria-label` 与 tooltip 追加
  `上期同日/同小时 N 次`；上期为 0 的列不画 ghost。上期为 0 或数据不足时完全不显示空心柱/图例/文案（与环比一致）。
- 环比计算统一到 `totals`/`previousTotals` 之后，文案为 `较前 ${windowSize} ${unitLabel}`（日视图「较前 14 天」、24 小时「较前 24 小时」）。

### 19.2 测试与验证

- `tests/test_console_usage_trend.py` 新增 `test_previous_period_ghost_bars_and_tooltips`（ghost 高度与共享轴、收窄容器、
  图例/说明/aria/tooltip、上期为 0 不显示、上期峰值决定坐标轴、24 小时视图同小时 ghost）。
- 全量 **Ran 1525 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；axe-core 0 违规；
  Playwright 走查预览浅/深 1440 与 390 宽（ghost 可见、legend「成功 失败 上期」、tooltip 含上期值、无横向溢出）。
- 截图：`images/console-after-trend-ghost-1440.png`、`images/console-after-trend-ghost-dark.png`。
- 资源版本 `?v=console-redesign-22`。


## 20. 第十八轮（2026-12-28 凌晨）：趋势数据表「上期」列与标签页告警计数

### 20.1 行为

- 趋势卡「查看数据表」：`showPrevious` 时表头追加 `<th scope="col">上期</th>`，每行追加第 5 列（上期同日 / 同小时总数，
  无上期数据时为 `0`）；无上期时保持原 4 列。
- 标签页告警计数：`updateDocumentTitleBadge(alertCount)` 在 `PAGE_KIND === 'console'` 时把 `document.title` 设为
  `(N) MySearch Proxy Console`（N = `getOverviewSummary` 的 danger + warn 数），为 0 时恢复 `MySearch Proxy Console`；
  `renderGlobalSummary` 每次刷新时调用，`showLogin()` 重置为 0；`/mysearch` 页标题不受影响。

### 20.2 测试与验证

- `tests/test_console_usage_trend.py` ghost 测试补数据表断言（上期表头、第 5 列值、无上期时 4 列、hourly 表 5 列）；
  `tests/test_console_global_summary.py` 抽取 `updateDocumentTitleBadge` 并断言标题 `(3) …`、归零恢复、mysearch 页不改标题。
- 全量 **Ran 1525 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；axe-core 0 违规；
  Playwright 走查预览（标题 `(1) MySearch Proxy Console`、展开数据表见「时间/成功/失败/合计/上期」5 列）。
- 截图：`images/console-after-trend-table-prev-1440.png`。
- 资源版本 `?v=console-redesign-23`。


## 21. 第十九轮（2026-12-28 下午）：近 28 天活跃度热力图 + 移动端规则归位

### 21.1 后端

- `db.get_usage_heatmap(days=28, service=None, token_ids=None, exact_service=False, endpoint=None)`：
  最近 days 天（UTC，含今天）按星期（0=周一 … 6=周日）与小时的分布，返回长度 168 的列表
  （索引 = weekday*24 + hour，每项 `{weekday, hour, success, failed, total}`，缺失格补零）；
  SQLite `strftime('%w')`（0=周日）转成 0=周一；过滤语义与 `get_usage_trend` 一致；days 夹取 1–90。
- `USAGE_HEATMAP_DAYS = 28`；`/api/overview` 新增 `heatmap` 字段（其余 payload 不变）。

### 21.2 前端

- 总览新增 `#heatmap-overview` 容器与 `renderUsageHeatmap(latestOverview)`：`getLocalHeatmapCells` 把 UTC 星期×小时桶换算成
  本地时区（按 `getTimezoneOffset()` 分钟级平移，支持半小时时区与跨日/跨周回绕）；
  7 行（周一…周日）× 24 列（0–23 时）热力格 `.heat-cell`，按峰值分 4 档单色顺序色阶（`--heat-0..4`，浅/深两套），
  图例「少 → 多」、摘要「28 天合计 N 次 · 最活跃时段 周X HH:00（N 次）」、x 轴 00:00/06:00/12:00/18:00；
  每格 `role="img"` + `aria-label`（星期 小时：共 N 次（成功 X，失败 Y））与 tooltip（复用 `.trend-tip`，`showTrendTip`/`hideTrendTip`
  的 card 选择器扩为 `.usage-trend-card, .usage-heatmap-card`）；roving tabindex + `handleHeatmapKey`
  （←→ 横向 ±1、↑↓ 纵向 ±24、Home/End 行首尾，边界回绕）；空态「近 28 天暂无调用记录」，无 `heatmap` 字段清空容器。
- 移动端规则修复：原先 `.usage-trend-card` / `.usage-trend-head` / `.trend-plot` 等「移动端」规则位于
  `@container key-list (max-width: 800px)`（只作用于 `.keys-table-wrap` 内）而从未在 ≤720px 生效；
  本轮把趋势卡与热力图的移动端规则一并移入 `@media (max-width: 720px)`（趋势卡 padding 16、头部纵向、plot 104px、
  columns gap 2px、summary 12px；热力格 14px 行高、26px 日标签列、2px 间距），并加回归测试锁住块归属。

### 21.3 测试与验证

- 新增 `tests/test_console_heatmap.py`（5 项：UTC / Asia/Shanghai / Asia/Kolkata 本地换算与非法输入容错；
  168 格、4 档 level、摘要、峰值、aria-label、tooltip、空态与清空；键盘导航；模板/CSS 契约；移动端规则位于 720 媒体块）；
  `tests/test_usage_trend.py` 新增 `UsageHeatmapTests` 3 项；`tests/test_overview_endpoint.py` 断言 payload 键含 `heatmap`、
  168 格与当前格计数、28 天窗口外排除。
- 全量 **Ran 1533 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150
  （overviewBlocks 纳入 `.usage-heatmap-card`）；axe-core 0 违规；Playwright 走查预览 1440 浅/深、390 宽
  （168 格、level 分布、tooltip、键盘 ←→↑↓/Home/End、移动端计算样式生效、无横向溢出）。
- 截图：`images/console-after-heatmap-1440.png`、`images/console-after-heatmap-dark.png`、`images/console-after-heatmap-mobile-390.png`。
- 资源版本 `?v=console-redesign-25`。


## 22. 第二十轮（2026-12-28 下午）：工作台级热力图、命令面板趋势切换与快捷键说明

### 22.1 行为

- 热力图推广到每个工作台：`/api/stats` 的 provider / mysearch / social payload 新增 `heatmap`
  （过滤语义同各自的 `trend`/`hourly`，Social 严格 `service="mysearch"` + `endpoint="social/search"`）；
  `renderUsageHeatmap(service, payload)` 改为按 `#heatmap-${service}` 容器渲染（标题 id `heatmap-title-${service}`，
  overview 文案带「全站」前缀）；provider 概览、Social 状态、`/mysearch` 接入台各加一个热力图容器，调用点分别在
  `renderProviderWorkspace` / `renderSocialWorkspace` / `renderMySearchQuickstart`；无数据工作台显示空态卡片。
- 命令面板新增动作 `action-trend-mode`：在「按日（7/14/30 天）」与「24 小时」之间切换用量趋势视图，
  文案与 hint 随当前模式变化（`切换用量趋势为 24 小时` / `切换用量趋势为按日`）。
- 快捷键说明 overlay 的方向键条目更新为「在趋势图柱 / 热力图格间移动，或切换工作台 / 接入台分区」。

### 22.2 测试与验证

- `tests/test_console_heatmap.py` 适配 `renderUsageHeatmap(service, payload)` 并断言四处容器与调用点；
  `tests/test_console_command_palette.py` 补 `action-trend-mode`（动态文案与 run 切换）；
  `tests/test_recent_usage_logs.py` 的 provider / Social dashboard payload 测试补 `heatmap` 168 格与合计断言。
- 全量 **Ran 1533 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150
  （`.usage-heatmap-card` 溢出检查覆盖 provider / Social / overview）；axe-core 0 违规（provider / social / mysearch / overview 1440+390）；
  Playwright 走查预览：Tavily 219 次 / Firecrawl 32 次 / mysearch 18 次热力图、Social 空态、命令面板「趋势」动作切换模式。
- 截图：`images/console-after-heatmap-workspace-1440.png`。
- 资源版本 `?v=console-redesign-26`。


## 23. 第二十一轮（2026-12-28 下午）：`/mysearch` 接入台最近调用（token_ids 过滤）

### 23.1 后端

- `db.get_recent_usage_logs(..., token_ids=None)`：新增 `token_ids` 过滤（`u.token_id IN (...)`；空列表直接返回空 rows / 全零 summary /
  空 top_endpoints，不查库）；`service` 过滤与 `token_ids` 互斥（传 `token_ids` 时忽略 service）。
- `build_mysearch_dashboard()` 新增 `recent_usage = db.get_recent_usage_logs(limit=RECENT_USAGE_LIMIT, hours=RECENT_USAGE_HOURS,
  token_ids=[token["id"] for token in tokens])`，按 mysearch 通用 Token 聚合最近 7 天调用。

### 23.2 前端

- `/mysearch` 接入台 `#recent-usage-mysearch` 容器（位于热力图之后）与 `renderRecentUsage('mysearch', mysearch?.recent_usage)`，
  复用最近调用卡（窗口聚合、端点 chip、最近 10 条、空态、导出 CSV、请求诊断）。
- `renderRecentUsage` 的导出链接：`mysearch` 与 `overview` 一样映射为 `service=all`
  （`/api/usage/export.csv` 的合法 service 集合不含 `mysearch`，避免 400）。

### 23.3 测试与验证

- `tests/test_recent_usage_logs.py` 新增 `test_token_ids_filter_and_empty_list` 与
  `test_mysearch_dashboard_payload_carries_token_recent_usage`（mysearch token 的调用进入 recent_usage，tavily token 不计入；heatmap 同步为 2）；
  `tests/test_console_recent_usage.py` 补 `recent-usage-mysearch` 容器、导出链接映射与接入台接线断言。
- 全量 **Ran 1536 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；axe-core 0 违规；
  Playwright 走查预览 `/mysearch`（6 条 mysearch token 调用、摘要、`service=all` 导出链接、请求诊断按钮、无溢出）。
- 截图：`images/console-after-mysearch-recent-1440.png`。
- 资源版本 `?v=console-redesign-27`。


## 24. 第二十二轮（2026-12-28 下午）：总览「近 7 天调用构成」（按上游服务排行）

### 24.1 后端

- `db.get_usage_breakdown(hours=168)`：与 `get_recent_usage_logs` 同一时间窗口（`created_at >= now - hours`，clamp 1..168），
  按 bucket 聚合 `{service, success, failed, total}`：`service="mysearch"` 且 `endpoint="social/search"` 归入 `social`，
  其余 `mysearch` 端点归 `mysearch`，其他 service 原样；已知工作台按 `USAGE_BREAKDOWN_ORDER`（tavily / firecrawl / exa / social / mysearch）
  固定顺序，未知 service 按调用量倒序追加，只含窗口内有记录的分组；返回 `{"hours", "total", "items"}`，`total` 与同窗口 `recent_usage.summary.total` 一致。
- `GET /api/overview` 新增 `breakdown` 字段（`db.get_usage_breakdown(hours=RECENT_USAGE_HOURS)`）；`/api/stats` 顶层键契约不变。

### 24.2 前端

- 总览在热力图与最近调用之间新增 `#breakdown-overview` 容器与 `renderUsageBreakdown(payload)`（`renderSystemOverview` 传入 `latestOverview?.breakdown`）。
- 卡片「近 7 天调用构成」（`USAGE MIX`）：按调用量倒序排行，每行 = 服务色点 + 名称 + 单色占比条（`--accent`，宽度 = 占比，非零最小 1%）+
  `N 次 · P%` + `成功 X · 失败 Y`；已知工作台行是 `<button class="usage-mix-row is-link">`，点击 `setActiveService(...)` 进入对应工作台，
  `mysearch` 与未知 service 为不可点击 `<div>` 行；摘要条显示「近 7 天共 N 次 · 有调用工作台 K · 成功率 P%」；空数据显示空态卡。
- 卡片位置与窗口与「最近调用」一致（同一 168h 窗口，`total` 相等）；配色遵循单色顺序条形（无需分类色板校验），
  身份由文字与圆点表达，数值直接标注（不依赖颜色）。
- CSS：`.usage-mix-card` / `.usage-mix-row`（桌面 5 列 grid：name / track / value / detail / go），移动端 `@media (max-width: 720px)` 内
  切为 `name value / track track / detail go` 三行布局；深色主题沿用 `--accent`、`--border` 与各服务色 token。

### 24.3 测试与验证

- 新增 `tests/test_usage_breakdown.py`：DB 侧（social / mysearch 归桶、固定顺序、未知 service 按量倒序、窗口外排除、hours clamp、空态）与
  Node harness 侧（倒序排行、占比与成功/失败文案、已知工作台链接、mysearch / 未知 service 不可点、XSS 转义、1% 最小宽度与零桶过滤、空态、CSS/移动端规则）。
- `tests/test_overview_endpoint.py` 顶层键集合加 `breakdown` 并断言与 `recent_usage.summary.total` 同窗口相等；
  `tests/test_console_overview.py` harness 补 `renderUsageBreakdown` 与 `breakdown-overview` 容器。
- 全量 **Ran 1543 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150（overviewBlocks 纳入 `.usage-mix-card`）；
  axe-core 0 违规（总览浅/深）；Playwright 走查预览 1440 浅/深、390 宽（4 行排行 72/15/6/2、点击行进入 Tavily、无横向溢出）。
- 截图：`images/console-after-usage-mix-1440.png`、`images/console-after-usage-mix-dark.png`、`images/console-after-usage-mix-mobile-390.png`。
- 资源版本 `?v=console-redesign-30`（本轮中途修过调用参数，版本串由 28 → 29 → 30）。


## 25. 第二十三轮（2026-12-28 下午）：`/mysearch` 导出范围与同步按钮去死控件

### 25.1 后端

- `db.export_usage_logs(..., service="mysearch")`：按 `u.token_id IN (SELECT id FROM tokens WHERE service = 'mysearch')` 过滤，
  与 `/mysearch` 接入台「最近调用」卡（`token_ids` 过滤）同口径；`GET /api/usage/export.csv` 的 `USAGE_EXPORT_SERVICES` 加入 `mysearch`，
  文件名 `mysearch-usage-mysearch-<days>d-<date>.csv`。

### 25.2 前端

- `renderRecentUsage` 导出链接：`overview` 仍映射 `all`，`mysearch` 改为 `service=mysearch`
  （此前为避免 400 映射成 `all`，导出的记录集与卡片显示的 mysearch token 记录不一致）。
- Provider Live Status 同步按钮：`renderProviderWorkspace` 在不支持同步时（`payload.usage_sync.supported === false` 或 `meta.syncSupported === false`）
  用 `.hidden` 隐藏按钮并清空文案（`title` 保留原因），不再显示禁用态的「暂不支持同步」；恢复支持时还原文案与可用态；
  Exa 的 `syncButton` 文案改为「同步 Exa 额度」，模板初始 class 对 `syncSupported === false` 直接加 `hidden` 避免首屏闪现。

### 25.3 测试与验证

- `tests/test_usage_export.py` 新增 DB 侧 `test_export_mysearch_scope_uses_mysearch_tokens` 与端点侧 `test_mysearch_scope_exports_only_mysearch_token_rows`；
  `tests/test_console_recent_usage.py` 断言 mysearch 导出链接为 `service=mysearch`；新增 `tests/test_console_sync_button.py`（2 项）。
- 全量 **Ran 1547 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；
  Playwright 走查预览（Tavily 上游模式同步按钮 `display:none` 且 title 说明原因、Firecrawl 仍显示「同步 Firecrawl 额度」、
  `/mysearch` 导出链接 `service=mysearch`、预览 `service=mysearch` 导出 6 行 == mysearch token 7 天记录数，`all` 为 85 行）。
- 截图：`images/console-after-sync-button-1440.png`。
- 资源版本 `?v=console-redesign-31`。


## 26. 第二十四轮（2026-12-28 下午）：调用构成「较前 7 天」环比

### 26.1 后端

- `db.get_usage_breakdown(hours=168)` 返回值新增 `previous_total`：紧邻前一个等长窗口
  （`[now - 2*hours, now - hours)`）的调用总数，无基线为 0；主窗口口径与返回的 `items`/`total` 不变。
- `/api/overview` 的 `breakdown` 随之带 `previous_total`，无需改端点代码。

### 26.2 前端

- `renderUsageBreakdown` 在摘要条插入环比：`previous_total > 0` 时按与趋势卡相同的口径计算
  `change = Math.round((total - previousTotal) / previousTotal * 100)`，显示 `较前 7 天 <b>↑/↓ N%</b>` 或 `→ 持平`，
  并带 `title="前 7 天共 N 次"`；`previous_total` 为 0 或缺省时不显示环比。

### 26.3 测试与验证

- `tests/test_usage_breakdown.py`：DB 侧断言 8 天前的记录落入 `previous_total`、15 天前不计入、`hours=2` 时 3 小时前记录在上一窗口；
  Node 侧新增 `test_previous_period_delta`（↑19% / → 持平 / ↓21% / 基线为 0 或缺省不显示）；`tests/test_overview_endpoint.py` 断言 `previous_total == 1`。
- 全量 **Ran 1548 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；
  Playwright 走查预览（摘要 `近 7 天共 94 次 较前 7 天 ↓ 10% 有调用工作台 4 成功率 93%`、1440 与 390 宽无溢出）。
- 截图：`images/console-after-usage-mix-delta-1440.png`。
- 资源版本 `?v=console-redesign-32`。


## 27. 第二十五轮（2026-12-28 下午）：热力图数据表视图

### 27.1 前端

- `renderUsageHeatmap` 在完整热力图卡（非空态）底部追加 `<details class="trend-table heat-table">` 数据表视图，
  复用趋势卡 `.trend-table` 样式：`<summary>查看数据表（N 个非零时段）</summary>`，表头 `星期 / 小时 / 成功 / 失败 / 合计`，
  按网格顺序（周一到周日、00:00–23:00，本地时区格）只列出 `total > 0` 的时段，避免 168 行零值噪音；
  补齐 dataviz 对图表「表格视图」的要求（与趋势卡数据表一致）。
- 同时修复趋势卡与热力图卡数据表的可访问性：`.trend-table-wrap` 是 `overflow:auto` 的滚动区域，展开后 axe 报
  `scrollable-region-focusable`；两处容器都加 `tabindex="0" role="region" aria-label="…数据表"`，并加 `.trend-table-wrap:focus-visible`
  品牌色 outline。

### 27.2 测试与验证

- `tests/test_console_heatmap.py` 新增 `test_heatmap_data_table_lists_nonzero_slots_in_grid_order`
  （3 个非零时段的表格顺序与数值、零值时段不出现、无 NaN/undefined），并断言两处 `.trend-table-wrap` 的 `tabindex="0"` / `role="region"` / aria-label 与 focus-visible 样式。
- 全量 **Ran 1549 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；
  Playwright 走查预览（总览热力图数据表展开：141 个非零时段、表头与行顺序正确、展开后无横向溢出）；
  axe-core 0 违规（浅/深，趋势与热力图数据表均展开状态下复扫，修复了展开时暴露的 `scrollable-region-focusable`）。
- 截图：`images/console-after-heatmap-table-1440.png`。
- 资源版本 `?v=console-redesign-34`（数据表焦点修复后由 33 升到 34）。


## 28. 第二十六轮（2026-12-28 下午）：全站生产 QA 复扫与空数据审计

### 28.1 生产 QA（Playwright，`192.168.31.122:9874`）

- 资产版本确认 `?v=console-redesign-34`。
- 100 个状态：console 9 个视图（overview / tavily overview+tokens+keys / firecrawl overview+tokens+keys /
  social overview+integration）× 2 宽度（1440 / 390）× 2 主题（light / dark），加 overview 趋势 daily/hourly、
  趋势与热力图数据表展开态、命令面板、快捷键说明、设置弹窗 3 tab、请求诊断，以及 `/mysearch` 3 个 tab、
  daily/hourly 与数据表展开态。
- 断言：无横向溢出、无 `undefined` / `NaN` / `[object Object]` 文本、无 pageerror。
- axe-core 4.10.2（document 级）：overview（数据表展开态 + hourly）、tavily / firecrawl / social overview、
  `/mysearch` × light / dark → **0 violations**。

### 28.2 空数据审计（本地临时端口 9875，空 DB）

- 总览 / 三工作台 / Token / Key 分区 × 1440 / 390 × light / dark：无溢出、无异常文本、无 pageerror。
- 空态卡片：调用构成「近 7 天暂无调用记录」、热力图「近 28 天暂无调用记录」、最近调用空态；
  标题 `(3) MySearch Proxy Console`；`/mysearch` 配置 / Token 空态正常。

### 28.3 结论

- 无新增缺陷，无需改代码；资源版本保持 `console-redesign-34`，生产 revision 与 `main` 同步。


## 29. 第二十七轮（2026-12-28 下午）：延迟可见性（构成卡 p50 + 慢调用标记）

### 29.1 后端

- `db.get_usage_breakdown(hours=168)` 每个分组新增 `p50_ms`：该分组窗口内全部记录（含失败）的耗时中位数
  （复用 `_percentile` 最近秩分位；无耗时数据为 `None`），`/api/overview` 的 `breakdown.items` 随之带出。

### 29.2 前端

- `renderUsageBreakdown`：行明细追加 `· p50 N ms`（仅 `p50_ms > 0` 时显示，0/缺省不显示）。
- `renderRecentUsage`：把 `summary` 计算提前到行渲染之前；行耗时严格大于窗口 `summary.p95_ms`（且 p95 > 0）时，
  耗时单元格追加琥珀色「偏慢」胶囊 `.recent-usage-slow`（`title="高于窗口 p95（N ms）"`）。

### 29.3 测试与验证

- `tests/test_usage_breakdown.py`：DB 断言各分组 `p50_ms`，新增 `test_breakdown_p50_is_per_bucket_median`（100/200/900 → 200；无耗时 → null）
  与 `test_mix_rows_show_p50_only_when_positive`；`tests/test_console_recent_usage.py` 新增 `test_slow_rows_marked_above_p95`
  （仅严格大于 p95 才标记、p95 为 0 或缺 summary 不标记）；`tests/test_overview_endpoint.py` 期望补 `p50_ms`。
- 全量 **Ran 1552 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；
  Playwright 走查预览（构成行 `成功 65 · 失败 5 · p50 407 ms`、最近调用 880 ms 行带「偏慢」胶囊、1440 与 390 宽无溢出）。
- 截图：`images/console-after-latency-1440.png`。
- 资源版本 `?v=console-redesign-35`。


## 30. 第二十八轮（2026-12-28 下午）：调用构成卡「按服务 / 按端点」维度切换

### 30.1 后端

- 新增 `db.get_endpoint_breakdown(hours=168, limit=5)`：与 `get_usage_breakdown` 同窗口，按 `COALESCE(endpoint, '')` 分组，
  按调用量倒序（同量按端点名升序）取前 `limit` 个，其余合并为 `other: true` 一行（`endpoint=""`、`p50_ms=None`）；
  返回 `{"hours", "total", "previous_total", "endpoint_count", "items": [{endpoint, success, failed, total, p50_ms, other}]}`。
- `GET /api/overview` 新增 `breakdown_endpoints` 字段（顶层键 7 个）。

### 30.2 前端

- 常量 `USAGE_MIX_MODE_KEY='mysearch_proxy_mix_mode'` 与 `usageMixMode`（`service` / `endpoint`，localStorage 持久化）；
  `setUsageMixMode(mode)` 校验取值、写存储并用 `latestOverview` 重渲染。
- `renderUsageBreakdown(payload, endpointsPayload)` 重写：卡片头只保留文案，新增 `.usage-mix-toolbar`（摘要左、`按服务 / 按端点`
  分段控件右，复用 `mini-switch trend-range` 样式，移动端 44px 触控）；端点模式读取 `endpointsPayload`，行标签为端点名
  （`.usage-mix-name-endpoint` mono 省略 + title 全名），空端点显示「未记录端点」，`other` 行显示「其他」并固定排最后，
  行不可点击；摘要标签在端点模式为「有调用端点」（取 `endpoint_count`）；列表加 `.is-endpoint` 类使桌面端名称列宽 120–200px，
  720 块内用同权重选择器覆盖回移动端两列布局。
- `renderSystemOverview` 调用改为 `renderUsageBreakdown(latestOverview?.breakdown, latestOverview?.breakdown_endpoints)`。

### 30.3 测试与验证

- `tests/test_usage_breakdown.py`：DB 新增 `test_endpoint_breakdown_groups_top_n_and_other`（分组、前 N + other 合并、p50、endpoint_count、
  全量 limit）与 `test_endpoint_breakdown_empty_window_and_clamp`；Node 新增 `test_endpoint_mode_rows_and_toggle`
  （端点模式文案/行/不可点/other 排最后/省略类/持久化/非法 mode 忽略/切回服务模式），harness 增加 `USAGE_MIX_MODE_KEY`、`usageMixMode`、`localStorage` stub；
  `tests/test_console_overview.py` harness 增加 `usageMixMode`；`tests/test_overview_endpoint.py` 键集合加 `breakdown_endpoints` 并断言其内容。
- 全量 **Ran 1555 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；
  Playwright 走查预览（切到按端点：3 行 `/api/search` 70、`/firecrawl/v2/search` 15、`/exa/search` 8，含 p50；刷新后保持端点模式；
  1440/390 无溢出；320 宽长端点名省略不溢出）。
- 截图：`images/console-after-mix-endpoint-1440.png`、`images/console-after-mix-endpoint-mobile-390.png`。
- 资源版本 `?v=console-redesign-37`（列宽调整后由 36 升到 37）。


## 31. 第二十九轮（2026-12-28 下午）：调用构成卡「按 Token」第三维度

### 31.1 后端

- 新增 `db.get_token_breakdown(hours=168, limit=5)`：与 `get_usage_breakdown` 同窗口，`LEFT JOIN tokens` 按 `u.token_id` 分组；
  有名称用名称、无名称用 `#<id>`、未关联 token 的 `token=""`；按调用量倒序取前 `limit`（同量按 token_id 升序、未归属排最后），
  其余合并为 `other: true` 一行；返回 `{"hours", "total", "previous_total", "token_count",
  "items": [{token_id, token, service, success, failed, total, p50_ms, other}]}`。
- `GET /api/overview` 新增 `breakdown_tokens` 字段（顶层键 8 个）。

### 31.2 前端

- `renderUsageBreakdown(payload, endpointsPayload, tokensPayload)` 支持第三维度 `token`（`usageMixMode` / `setUsageMixMode` 取值
  `service | endpoint | token`）；分段控件 `按服务 / 按端点 / 按 Token`；Token 模式行标签 `.usage-mix-name-token`（mono 省略，
  title 为 `token · service`）、无名称 `#id`、未关联「未归属 Token」、`其他` 排最后且行不可点；摘要标签「有调用 Token」取 `token_count`；
  `renderSystemOverview` 传入 `latestOverview?.breakdown_tokens`。`usageMixMode` 初始化只接受已存的 `endpoint` / `token`，其余回落 `service`，
  刷新后保持所选维度。

### 31.3 测试与验证

- `tests/test_usage_breakdown.py`：DB 新增 `test_token_breakdown_groups_named_unnamed_and_other`（命名/无名称 `#id`/已删除 token `#999`/未归属/other 合并/排序/`token_count`）
  与 `test_token_breakdown_empty_window_and_clamp`；Node 新增 `test_token_mode_rows_and_summary`（三按钮、摘要、行名与 title、不可点、p50）
  与 `test_initializer_restores_saved_mix_mode`（刷新后恢复 `token`/`endpoint`，未知值与异常回落 `service`）；
  `tests/test_overview_endpoint.py` 键集合加 `breakdown_tokens` 并断言内容（未归属 6 行在前、token A 1 行）。
- 全量 **Ran 1559 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；
  Playwright 走查预览（按 Token：未归属 71、demo-docs-bot 13、`#2` 6、demo-nightly 2，含 p50；刷新后保持 token 维度；1440 与 390 宽无溢出）。
- 截图：`images/console-after-mix-token-1440.png`、`images/console-after-mix-token-mobile-390.png`。
- 资源版本 `?v=console-redesign-39`。

## 32. 第三十轮（2026-12-28 傍晚）：MySearch 接入台「近 7 天上游分布」卡

### 32.1 后端

- `db.get_usage_breakdown(hours=168, token_ids=None)` 支持按 Token 过滤（与 `get_recent_usage_logs` 同写法：`ids = None if token_ids is None else [int(t) ...]`，
  空列表直接返回 `{"hours", "total": 0, "previous_total": 0, "items": []}`；主查询、`previous_total`、耗时查询共用同一 `token_id IN (...)` 过滤）。
- `build_mysearch_dashboard` 复用 `token_ids` 列表，payload 新增 `breakdown`（`get_usage_breakdown(hours=RECENT_USAGE_HOURS, token_ids=token_ids)`），
  展示接入台通用 Token 的 MCP 流量实际打到了哪些上游服务（prod 行记录 `service` 为解析后的上游）。

### 32.2 前端

- `/mysearch` 配置 tab 新增 `<div id="breakdown-mysearch" class="usage-mix-shell"></div>`（热力图与最近调用之间）；`renderMySearchQuickstart` 调用
  `renderMysearchBreakdown(mysearch?.breakdown)`。
- 新增 `renderMysearchBreakdown(payload)`：复用 `.usage-mix-card` 样式（kicker `Upstream Mix`、标题「近 7 天上游分布」、desc「按上游服务汇总接入台通用 Token 的调用，
  与下方最近调用使用同一时间窗口。」），按调用量倒序、服务色点 + 标签、单色占比条、`N 次 · P%`、`成功/失败 · p50`、摘要「较前 7 天 环比 / 有调用上游 N / 成功率 P%」；
  行不可点（div）；空态卡含说明与「近 7 天暂无调用记录。」。

### 32.3 测试与验证

- `tests/test_usage_breakdown.py`：DB 新增 `test_breakdown_token_ids_filter`（过滤/前窗口同过滤/空列表/hours 钳制）；Node 新增 `test_mysearch_breakdown_card`
  （标题、摘要、环比、排序、dot+label、p50>0 才显示、无链接、空态与 undefined）；markup 断言加 `#breakdown-mysearch` 与调用点。
- `tests/test_recent_usage_logs.py`：mysearch dashboard 测试补 `payload["breakdown"]`（social 1 + mysearch 1，other token 被排除）。
- 全量 **Ran 1561 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；axe 0 违规（`/mysearch` light/dark）；
  Playwright 走查预览（Exa 6 / Tavily 3、摘要 近 7 天共 9 次 较前 7 天 → 持平 有调用上游 2 成功率 89%；1440 与 390 无溢出）。
- 截图：`images/console-after-mysearch-upstream-1440.png`、`images/console-after-mysearch-upstream-mobile-390.png`。
- 资源版本 `?v=console-redesign-40`。

## 33. 第三十一轮（2026-12-28 傍晚）：命令面板「切换调用构成维度」动作

### 33.1 前端

- `getCommandPaletteItems` 在 `action-trend-mode` 之后新增 `action-mix-mode`（仅 `PAGE_KIND === 'console'`）：三档循环
  `service → endpoint → token → service`，label「切换调用构成为按端点 / 按 Token / 按服务」，hint「当前：按服务 / 按端点 / 按 Token」，
  keywords `mix breakdown service endpoint token 构成 维度 切换`；run 调用 `setUsageMixMode(next)`（写 localStorage 并重渲染构成卡）。

### 33.2 测试与验证

- `tests/test_console_command_palette.py`：HARNESS 增加 `usageMixMode` / `setUsageMixMode` stub；期望 id 列表加 `action-mix-mode`；
  断言三档循环 label / hint 与调用；`/mysearch` 页面断言不含 `action-mix-mode`。
- 全量 **Ran 1561 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；
  Playwright 走查预览（命令面板搜「构成」→ 唯一项 `切换调用构成为按端点` / `当前：按服务`，Enter 后 usageMixMode=endpoint、
  localStorage=endpoint、构成卡切到端点列表、面板关闭）。
- 资源版本 `?v=console-redesign-41`。

## 34. 第三十二轮（2026-12-28 傍晚）：Provider / Social / 接入台「近 7 天失败原因」卡

### 34.1 后端

- `db.get_usage_failures(hours=168, limit=5, service=None, exact_service=False, endpoint=None, token_ids=None)`：过滤语义与
  `get_recent_usage_logs` / `get_usage_trend` 一致（`service="mysearch"` 默认不过滤、`exact_service` 严格过滤、`endpoint` 精确过滤、
  `token_ids` 只统计这些 token 且空列表直接空结果不查库）；主查询与 total 共用同一 WHERE。
- `build_service_dashboard` / `build_social_dashboard` / `build_mysearch_dashboard` payload 新增 `failures`
  （`USAGE_FAILURE_HOURS` / `USAGE_FAILURE_LIMIT`，分别按 service、`mysearch+social/search`、mysearch 通用 Token 的 `token_ids` 过滤）。

### 34.2 前端

- 从 `renderSystemOverview` 抽出共享 `renderUsageFailures(containerId, failureData, options = {})`：无失败清空容器（`.overview-failures:empty` 隐藏）；
  `options.current` 让指向当前工作台的 chip 渲染为只读 span；`options.consoleLinks` 让 chip 渲染为 `<a href="/#/<workspace>">`；
  其余仍为 `setActiveService` 按钮（总览行为不变）。CSS 补 `a.overview-failure-chip` 的 cursor / hover / focus-visible 与去下划线。
- 容器：provider 工作台 `#failures-${service}`、Social `#failures-social`（均在热力图与最近调用之间）、`/mysearch` `#failures-mysearch`
  （上游分布与最近调用之间）；调用点分别在 `renderProviderWorkspace`（`{current: service}`）、`renderSocialWorkspace`（`{current: 'social'}`）、
  `renderMySearchQuickstart`（`{consoleLinks: true}`）。

### 34.3 测试与验证

- `tests/test_recent_usage_logs.py`：DB 新增 `test_usage_failures_filters_by_service_endpoint_and_tokens`（service / exact+endpoint / token_ids / 空列表 / hours 钳制）；
  dashboard 新增 `test_dashboards_carry_filtered_failures`（firecrawl / mysearch / social 三处 payload 过滤）。
- `tests/test_console_overview.py`：两处函数元组补 `renderUsageFailures`；新增 `test_failures_renderer_modes_for_workspace_and_mysearch`
  （current 只读 span、consoleLinks 链接、空态清空）。`tests/test_console_sync_button.py` harness 补 `renderUsageFailures` stub。
- 全量 **Ran 1564 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；
  axe 0 违规（`/mysearch`、Tavily 工作台 × light/dark）；Playwright 走查预览（总览 3 按钮不变、Tavily 2 个只读 chip、Firecrawl 1 个、
  Social 空态隐藏、`/mysearch` 1 个 `/#/tavily` 链接，均无溢出无 page error）。
- 截图：`images/console-after-workspace-failures-1440.png`、`images/console-after-mysearch-failures-1440.png`。
- 资源版本 `?v=console-redesign-42`。

## 35. 第三十三轮（2026-12-28 傍晚）：失败 chip 服务名兜底 + 全站生产 QA 复扫

### 35.1 前端

- `renderUsageFailures` 服务名兜底顺序改为 `USAGE_MIX_META[service]?.label || WORKSPACE_META[service]?.label || service || '未知'`：
  生产 `EXA_ENABLED` 未开启时 Exa 工作台被隐藏，原兜底让失败 chip 显示小写 `exa`，现统一显示 `Exa`。
- `tests/test_console_overview.py` 的 `test_failures_renderer_modes_for_workspace_and_mysearch` 追加 `delete WORKSPACE_META.exa` 断言：
  标签仍为 `Exa`，chip 为只读 span。

### 35.2 全站生产 QA 复扫（`raw/prod_qa_r33.py`）

- 112 个状态：console 9 视图 × 1440/390 × light/dark、总览趋势 daily/hourly、调用构成 service/endpoint/token、
  趋势与热力图数据表展开态、命令面板、快捷键说明、设置弹窗 3 tab、请求诊断；`/mysearch` 3 tab × daily/hourly × 数据表展开态。
- axe-core：overview（数据表展开、hourly、mix token、mix endpoint）+ tavily / firecrawl / social 概览 + `/mysearch` × light/dark。
- 结果：0 溢出、0 异常文本（undefined/NaN/[object Object]）、0 pageerror、axe 0 违规；预览先跑一遍 112/112 通过，生产部署后复跑通过。

### 35.3 资源版本

- `?v=console-redesign-43`；全量 **Ran 1564 tests OK**。

## 36. 第三十四轮（2026-12-28 傍晚）：usage_logs 过滤语义收口为单一实现

### 36.1 后端

- 新增 `database._usage_filter_sql(since, service=None, exact_service=False, endpoint=None, token_ids=None, *, alias="")`：
  统一生成 `usage_logs` 的 WHERE 子句与参数（`token_ids` 优先于 `service`；`service="mysearch"` 默认不过滤、`exact_service=True` 严格过滤；
  `endpoint` 精确过滤；支持表别名 `u.`）。
- 新增 `database._previous_usage_total(conn, previous_since, since, token_ids=None)`：紧邻前窗口计数。
- 8 个查询（`get_usage_trend` / `get_usage_hourly` / `get_usage_heatmap` / `get_recent_usage_logs` / `get_usage_breakdown` /
  `get_endpoint_breakdown` / `get_token_breakdown` / `get_usage_failures`）改为复用上述 helper，删除各自重复的过滤拼接与 previous_total 查询；
  行为与对外签名不变。

### 36.2 验证

- 全量 **Ran 1564 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；无前端改动，资源版本保持 `console-redesign-43`。

## 37. 第三十五轮（2026-12-28 傍晚）：悬浮「回到顶部」按钮

### 37.1 前端

- 两个页面模板在 `#dashboard` 结束标签前加入 `<button type="button" class="back-to-top" id="back-to-top" aria-label="回到顶部" title="回到顶部" onclick="scrollToTop()"><span aria-hidden="true">↑</span></button>`
  （位于 `#dashboard` 内：未登录随 dashboard 隐藏，弹层打开随 dashboard 一起 inert）。
- `console.js` 新增 `BACK_TO_TOP_THRESHOLD = 600`、`syncBackToTop()`（`scrollY > 600` 时切 `is-visible`）、`scrollToTop()`（reduced-motion 时 `behavior: 'auto'`，否则 `smooth`）、
  `initBackToTop()`（注册 passive scroll 监听并做一次初始同步），启动时在 `setAutoRefresh(...)` 后调用。
- CSS：`.back-to-top` 固定右下（含 `env(safe-area-inset-*)` 兜底）、40px 圆钮、`z-index: 60`（低于 100+ 弹层与 999 toast）、
  默认 `opacity: 0; visibility: hidden; translateY(8px)`，`.is-visible` 显示，`:hover` 强调色、`:focus-visible` 描边；reduced-motion 走全局 `transition-duration: 0.01ms`。

### 37.2 测试与验证

- 新增 `tests/test_console_back_to_top.py`（4 项）：阈值切换（0 / 600 / 601 / 回 0）、`scrollToTop` 的 smooth/auto、`initBackToTop` 注册 passive scroll 监听并初始同步、
  模板/CSS/启动钩子断言（含按钮位于 `#dashboard` 内）。
- 全量 **Ran 1568 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；axe 0 违规（滚动后按钮可见态，console 与 `/mysearch` × light/dark）；
  Playwright 走查预览（顶部隐藏、滚动 900 显示于右下、弹层打开 dashboard/按钮 inert、点击回到 0 并隐藏、390 宽无溢出）。
- 截图：`images/console-after-back-to-top-1440.png`、`images/console-after-back-to-top-mobile-390.png`。
- 资源版本 `?v=console-redesign-44`。

## 38. 第三十六轮（2026-12-28 傍晚）：设置弹窗「重置界面偏好」

### 38.1 前端

- `_settings_modal.html` 控制台 tab 表单之后新增 `.settings-footer#settings-prefs-reset`（复用 `.settings-footer` 样式）：
  「界面偏好」说明 + 「重置界面偏好」按钮 `onclick="resetUiPreferences(this)"`。
- `console.js` 新增 `resetUiPreferences(button)`：清除 `THEME_KEY` / `TREND_DAYS_KEY` / `TREND_MODE_KEY` / `USAGE_MIX_MODE_KEY` /
  `AUTO_REFRESH_KEY` / `PALETTE_RECENT_KEY` / `ACTIVE_SERVICE_KEY`（不动密码 `STORAGE_KEY` 与其他 key）；成功后 toast「已重置界面偏好，正在重新加载…」、
  禁用按钮并 350ms 后 `window.location.reload()`；存储异常时只 toast 错误、不重载、按钮保持可用。

### 38.2 测试与验证

- 新增 `tests/test_console_ui_prefs_reset.py`（3 项）：只清界面偏好并重载（密码与无关 key 保留、350ms、toast 类型）、
  存储抛错时不重载且按钮可用、模板/函数断言（按钮位于控制台 tab 与 Tavily tab 之间、7 个 key 均在函数内）。
- 全量 **Ran 1571 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；axe 0 违规（设置弹窗控制台 tab × light/dark）；
  Playwright 走查预览（写入 5 个偏好 → 点击重置 → 重载后 days/mix/recent 为空、主题回浅色、会话保持登录、无 page error）。
- 截图：`images/console-after-prefs-reset-1440.png`。
- 资源版本 `?v=console-redesign-45`。

## 39. 第三十七轮（2026-12-28 傍晚）：收尾 QA 与全站状态

- 生产 QA（`raw/prod_qa_r37.py`，112 状态）：console 9 视图 × 1440/390 × light/dark、总览趋势 daily/hourly、调用构成 service/endpoint/token、
  趋势与热力图数据表展开、命令面板、快捷键说明、设置弹窗 3 tab（含 `#settings-prefs-reset` 按钮存在性检查）、请求诊断；
  `/mysearch` 3 tab × daily/hourly × 数据表展开；axe-core 10 组（overview 数据表展开 / hourly / mix token / mix endpoint + tavily / firecrawl / social + mysearch × light/dark）
  → 0 溢出、0 异常文本（undefined/NaN/[object Object]）、0 pageerror、axe 0 违规。
- 空库审计（`raw/empty_audit_r26.py`，临时 9875 空 DB）：空态卡片、标题 `(3) MySearch Proxy Console`、无溢出无异常，通过。
- 本轮无代码改动；资源版本保持 `?v=console-redesign-45`，全量 **Ran 1571 tests OK**。
- 本窗口（2026-12-28 16:37 起）第二十七至三十七轮汇总：延迟可见性（构成 p50 + 最近调用「偏慢」）、调用构成服务 / 端点 / Token 三维度 + 较前 7 天环比、
  `/mysearch` 上游分布卡、命令面板切换构成维度、provider / social / `/mysearch` 失败原因卡、失败 chip 服务名兜底、usage_logs 过滤语义收口、
  悬浮回到顶部按钮、设置弹窗重置界面偏好、112 状态生产 QA；生产 revision 依次 7b4e2a6 → c108bfe → 605383a → a542dba → 49071ae → d646e09 → ed53f2b → a0a6a74 → 339db7e → 9e9021b → 本轮。

## 40. 第三十八轮（2026-12-28 晚上）：命令面板「回到页面顶部」动作

### 40.1 前端

- `getCommandPaletteItems` 在「动作」组新增 `action-scroll-top`（两页通用，不按 `PAGE_KIND` 限制）：
  label「回到页面顶部」、hint「滚动到当前页面顶部」、keywords `top scroll 回到顶部 顶部 返回顶部`，run 调 `scrollToTop()`
  （复用第三十五轮的 smooth / reduced-motion 实现）。
- README 总览要点同步为当前调用构成卡（三维度 + p50 + 环比）。

### 40.2 测试与验证

- `tests/test_console_command_palette.py`：HARNESS 增加 `scrollToTop` stub；期望 id 列表加 `action-scroll-top`；断言 run 调用与 `/mysearch` 页面同样出现该动作。
- 全量 **Ran 1571 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；
  Playwright 走查预览（滚动 1200 后命令面板搜「顶部」→ 唯一项 `回到页面顶部` / `滚动到当前页面顶部`，Enter 后 scrollY 0 且面板关闭）。
- 资源版本 `?v=console-redesign-46`。

## 41. 第三十九轮（2026-12-28 晚上）：失败原因 chip 显示最近一次失败时间

### 41.1 后端

- `db.get_usage_failures` 的 reasons 每项新增 `last_at`：`strftime('%Y-%m-%dT%H:%M:%SZ', MAX(created_at))`（该组窗口内最近一次失败的 ISO UTC 时间）。

### 41.2 前端

- `renderUsageFailures` 在 `item.last_at` 存在时给 chip 加 `title="最近一次：<formatTime(last_at)>"`（本地时区；span / a / button 三种形态都带）；无 `last_at` 时不加 title。

### 41.3 测试与验证

- `tests/test_recent_usage_logs.py`：既有失败聚合测试与过滤测试的期望补 `last_at`；dashboard 失败测试改为比较去掉 `last_at` 的字段并正则校验 ISO 格式。
- `tests/test_overview_endpoint.py`：failures 期望补 `last_at`（exa 当前时间、firecrawl 两天前）。
- `tests/test_console_overview.py`：renderer 模式测试给 mysearch 项加 `last_at`，断言 `title="最近一次：12:00"` 且无 `last_at` 的 exa chip 不带 title、链接形态带 title。
- 全量 **Ran 1571 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；
  Playwright 走查预览（总览 3 个 chip title `最近一次：2026/12/27 16:42:12` 等、Tavily 工作台 2 个、`/mysearch` 链接 chip 带 title，无 page error）。
- 资源版本 `?v=console-redesign-47`。


## 42. 第四十轮（2026-12-28 晚上）：失败原因卡头显示最近一次失败时间

### 42.1 前端

- `renderUsageFailures` 卡头右侧改为 `.overview-failures-meta` 容器：保留 `共 N 次失败`（`.overview-failures-total`，danger 色），
  追加 `.overview-failures-latest`「最近一次 <本地时间>」——取所有原因中最大的 `last_at`（ISO 字符串字典序即时序），无 `last_at` 时不渲染。
  把第三十九轮的 hover-only chip title 提升为可见摘要（触摸屏无 title tooltip、扫一眼即可见）。
- CSS：`.overview-failures-meta`（flex wrap、gap 10px）、`.overview-failures-latest`（`--muted`、12px、nowrap）。

### 42.2 测试与验证

- `tests/test_console_overview.py`：该用例 harness 把 `formatTime` 桩替换为 `iso => iso.slice(11, 16)` 以断言具体时间；
  新增卡头 `最近一次 04:00`、多条取最大 `05:30`、全无 `last_at` 不渲染 `.overview-failures-latest` 三条断言。
- 全量 **Ran 1571 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；
  axe 0 违规（总览 light/dark、`/mysearch` light）；Playwright 走查预览（总览 `共 8 次失败 | 最近一次 2026/12/27 16:42:12`、
  `/mysearch` `最近一次 2026/12/26 17:26:16`、1440 与 390 均无溢出）。
- 截图：`images/console-after-failures-latest-1440.png`、`images/console-after-failures-latest-mobile-390.png`。
- 资源版本 `?v=console-redesign-48`。

## 43. 本窗口（2026-12-28 16:37–20:37）收尾汇总

- 十四轮（第二十七至四十轮）全部提交 `main`、推送并部署生产，生产 revision 依次
  `7b4e2a6 → c108bfe → 605383a → a542dba → 49071ae → d646e09 → ed53f2b → a0a6a74 → 339db7e → 9e9021b → d567dde → e221a5b → 8fa4542 → 29e2ec4`。
- 交付：延迟可见性（构成卡 p50 + 最近调用「偏慢」标记）、调用构成三维度（服务 / 端点 / Token + 环比 + p50）、
  `/mysearch` 上游分布卡、命令面板「切换构成维度」「回到页面顶部」、provider / Social / 接入台失败原因卡、
  失败原因 chip 服务名兜底与「最近一次」时间（tooltip + 卡头可见摘要）、usage_logs 过滤语义收口为单一 helper、
  悬浮回到顶部按钮、设置弹窗「重置界面偏好」、112 状态生产 QA 与空库审计。
- 最终状态：`main` = `29e2ec4`，资源版本 `?v=console-redesign-48`，全量 **Ran 1571 tests OK**，`ui_sweep.py` 150/150，
  axe 0 违规；生产 `mysearch-stack` revision `29e2ec4`、restart0，v48 生产 QA 112 状态 0 问题 0 pageerror。
- 部署事故记录：第三十七轮（~8 分钟）与第三十九轮（~12 分钟）`docker stop` 在 122 宿主 Docker daemon 停滞，脚本未中断并自行完成；
  见 `raw/deploy-d567dde.md`、`raw/deploy-8fa4542.md` 与记忆 `deploy_docker_stop_stall_20261228.md`。

## 44. 第四十三轮（2026-12-28 晚上）：调用日志弹层

### 44.1 前端

- 新模板组件 `proxy/templates/components/_usage_logs_modal.html`（`console.html` / `mysearch.html` 各 include 一次）：
  `#usage-logs` 弹层（复用 `.settings-backdrop`，`role="dialog"`），含时间范围（24 小时 / 7 天 / 30 天）、服务、结果、排序（最新优先 / 最慢优先）、
  端点或失败原因搜索框；`#usage-logs-body`（`tabindex="0" role="region" aria-label="调用日志列表"`，滚动区可聚焦）承载表格；
  底栏 `#usage-logs-summary`、`#usage-logs-export`（按当前时间范围与服务联动 days 的 CSV 链接）、上一页 / 下一页与页码。
- `console.js`：`USAGE_LOGS_PAGE_SIZE=50`、`usageLogsState`、`usageLogsGeneration`；`openUsageLogs(options)`（沿用最近调用范围：
  总览 `all`、工作台/`/mysearch` 各自范围；`/mysearch` 隐藏服务选择并固定 `service=mysearch`）、`closeUsageLogs()`、`applyUsageLogsFilters()`、
  `setUsageLogsPage(delta)`、`loadUsageLogs()`（`api('GET', '/api/usage/logs?...')`，竞态用 generation 丢弃旧响应，失败 setStatus 报错，401 走 logout）、
  `renderUsageLogs(payload)`（复用 `.recent-usage-table` 行样式，新增「服务」列：`mysearch` + `social/search` 显示 Social / X，其余按 `USAGE_MIX_META`）、
  `usageLogsQueryString()`、`usageLogsDefaultService()`、`usageLogsServiceLabel()`。
- 入口：最近调用卡头「全部日志」（空态同样显示）、失败原因卡头「失败日志」（预置 `result=failed` 并沿用当前服务范围）、
  命令面板 `action-usage-logs`（两页通用）。
- 弹层接入：`OVERLAY_PRIORITY` 在 `detail-drawer` 与 `settings-modal` 之间插入 `usage-logs`；Esc 链在 detail-drawer 之后处理。
- CSS：`.usage-logs-shell` / `.usage-logs-dialog`（宽 min(1120px, 100vw-32px)、高 min(760px, 100vh-48px)、flex 列）、筛选栏、表格列宽、
  空态 `.usage-logs-empty`、底栏 / 分页；≤720px 规则并入主 `@media (max-width: 720px)` 块（弹层铺满视口、筛选项 44px 触控、行沿用最近调用两列卡片布局，
  「服务」在第 3 行、「失败原因」在第 4 行）。

### 44.2 测试与验证

- 新增 `tests/test_console_usage_logs.py`（6 项）：打开与渲染（列、服务标签、状态、HTTP、Token 回退、汇总 / 页码 / 导出 / 状态）、
  筛选与分页与导出天数映射、`/mysearch` 隐藏服务选择并固定 scope、关闭与错误处理（含 401 不报通用错）、服务标签与默认 scope、
  模板 / 脚本 / CSS 接线（含 720px 块归属）。`test_console_recent_usage.py` 补「全部日志」入口断言；`test_console_overview.py`
  补失败卡「失败日志」按钮断言并把 chip 按钮计数限定在 `.overview-failure-chip`；palette / shortcut 测试同步 `OVERLAY_PRIORITY` 与 `action-usage-logs`。
- 全量 **Ran 1584 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；
  axe 0 违规（弹层 light/dark，`scrollable-region-focusable` 由 `#usage-logs-body` 可聚焦修复）；Playwright 走查预览：
  总览默认 95 条 / 第 1 / 2 页 / 50 行、service 过滤、failed+slowest 排序、720h → 6 页与导出 days=30、下一页 / 上一页、q=rate 搜索、
  失败卡「失败日志」→ `result=failed&service=all`、Tavily 工作台 → `service=tavily`、`/mysearch` → `service=mysearch` 且隐藏服务选择、390 宽无溢出、Esc 关闭。
- 截图：`images/console-after-usage-logs-1440.png`、`images/console-after-usage-logs-mobile-390.png`。
- 资源版本 `?v=console-redesign-49`。

## 45. 第四十四轮（2026-12-28 晚上）：调用构成与上游分布加 p95

### 45.1 后端

- `get_usage_breakdown` / `get_endpoint_breakdown` / `get_token_breakdown` 的 items 新增 `p95_ms`（与 `p50_ms` 同一批耗时用最近秩 `_percentile(..., 0.95)` 计算；`other: true` 汇总行与无耗时分组为 `None`）。

### 45.2 前端

- `renderUsageBreakdown`（服务 / 端点 / Token 三模式）与 `renderMysearchBreakdown`：行详情在 `p50` 之后追加 `p95 N ms`（仅正数显示，0 / null 省略），把延迟可见性从「中位数」扩到尾部。

### 45.3 测试与验证

- `tests/test_usage_breakdown.py`：DB 期望补 `p95_ms`（含 `p50_ms` 边界测试补 p95 断言）、渲染器补 p95 断言与 0/null 省略断言；
  `tests/test_overview_endpoint.py`、`tests/test_recent_usage_logs.py` 期望补 `p95_ms`；全量 **Ran 1584 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`、`ui_sweep.py` 150/150；
  Playwright 走查预览（构成卡与 `/mysearch` 上游分布行显示 `p95 … ms`，无 page error）。
- 资源版本 `?v=console-redesign-50`。

## 46. 第四十五轮（2026-12-28 晚上）：设置弹窗「系统与数据」

### 46.1 后端

- `server.py`：`APP_STARTED_AT = time.time()`；`_system_table_counts()`（usage_logs / tool_requests / request_attempts / tokens / api_keys 行数）、
  `_system_backups(db_path)`（数据目录 `backups/` 下按 mtime 最新的 `.db` 文件：name / size_bytes / created_at，目录不存在时 `available: false`）、
  `build_system_payload()`（`db` / `backups` / `runtime`，不含路径、凭证与请求内容）；`GET /api/system`（管理员鉴权，`asyncio.to_thread` 执行）。

### 46.2 前端

- `_settings_modal.html` 控制台 tab 在「界面偏好」之后新增「系统与数据」区：说明 + 「刷新系统信息」按钮、状态行 `#settings-system-status`、
  卡片网格 `#settings-system-grid`（复用 `.settings-summary-strip` / `summaryCard`）：数据库大小（含行数提示）、请求诊断记录、最近备份（时间 + 文件名 / 大小 / 数量）、
  运行时长（Python / 平台 / 启动时间）。
- `console.js`：`formatBytes`、`formatUptime`、`renderSystemInfo`、`loadSystemInfo`（generation 丢弃旧响应，失败 setStatus 报错，401 走 logout）；
  `openSettingsModal` 在 `loadSettings()` 之后调用 `loadSystemInfo()`。

### 46.3 测试与验证

- 新增 `tests/test_system_endpoint.py`（4 项：鉴权、payload 形状与不泄露路径 / 原始 token、backups 取最新 mtime、空 backups 目录）与
  `tests/test_console_system_info.py`（4 项：格式化、渲染与边界、加载成功 / 失败 / 401、模板与接线）；`test_console_shortcut_help.py` harness 补 `loadSystemInfo` stub。
- 全量 **Ran 1592 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；axe 0 违规（设置弹窗控制台 tab × light/dark）；
  Playwright 走查预览（设置弹窗控制台 tab 显示数据库大小、最近备份、运行时长；刷新按钮重读）。
- 资源版本 `?v=console-redesign-51`。

## 47. 第四十六轮（2026-12-28 晚上）：调用日志 Token / 端点精确过滤 + Token 详情下钻

### 47.1 后端

- `db.get_usage_logs_page` 新增 `token_id`（`u.token_id = ?`）与 `endpoint`（`u.endpoint = ?`，去空白后为空则忽略）精确过滤，可与 service / result / q / sort 组合；
  `GET /api/usage/logs` 接收并回显 `token_id`（`int | None`）与 `endpoint`。

### 47.2 前端

- `usageLogsState` 增 `tokenId` / `endpoint`；`usageLogsQueryString` 带上 `token_id` 与 `endpoint`；`openUsageLogs` 接受 `{tokenId, endpoint}`。
- 弹层筛选栏下方新增 `#usage-logs-scope`：有 tokenId / endpoint 时显示可移除 chip（`Token <名称或 #id>`、`端点 <endpoint>`，各带 `×` 按钮，`aria-label` 说明移除），
  `usageLogsTokenLabel` 从当前 service 的 tokens 或 mysearch tokens 解析名称，找不到回落 `#id`；`clearUsageLogsScope(kind)` 清对应过滤、回到第 1 页并重载。
- Token 详情抽屉「维护动作」新增「查看调用日志」按钮：`openUsageLogs({ service, tokenId })`。
- `OVERLAY_PRIORITY` 把 `usage-logs` 提到 `detail-drawer` 之前（从抽屉打开日志时日志在最上层，Esc 先关日志、抽屉仍在），Esc 链同步调整。

### 47.3 测试与验证

- `tests/test_usage_logs_page.py` 新增 DB 与端点各 1 项（token_id / endpoint 过滤、组合、空值忽略、回显）；`tests/test_console_usage_logs.py` 新增 scope 过滤用例
  （请求参数、chip 文案与移除、名称解析与 `#id` 回落、无 scope 时隐藏）；shortcut / palette / usage_logs 三处同步 `OVERLAY_PRIORITY` 字符串。
- 全量 **Ran 1595 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；
  Playwright 走查预览（Token 详情 → 查看调用日志 → chip `Token …` → 移除后恢复全部；无 page error）。
- 资源版本 `?v=console-redesign-52`。

## 48. 第四十七轮（2026-12-28 晚上）：调用构成端点 / Token 行下钻到调用日志

### 48.1 前端

- `renderUsageBreakdown` 端点模式：具名端点行（`endpoint` 非空且非 `other`）改为 `<button class="usage-mix-row is-link" onclick="openUsageLogs({ service: 'all', endpoint: … })">`
  （`JSON.stringify` + `escapeHtml` 双转义端点文本），`title="在调用日志中查看该端点"`；「其他」与未记录端点（`endpoint` 为空）保持只读 div。
- Token 模式：已绑定 Token 行（`token_id` 非空且非 `other`）改为 `openUsageLogs({ service: 'all', tokenId: … })`，`title="在调用日志中查看该 Token"`；
  「未归属 Token」与「其他」保持只读 div。服务模式行为不变（仍 `setActiveService`）。

### 48.2 测试与验证

- `tests/test_usage_breakdown.py`：端点 / Token 模式测试补断言（点击调用 `openUsageLogs`、`is-link` 计数、其他 / 未归属 / 空端点行不可点）。
- 全量 **Ran 1595 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；
  Playwright 走查预览（构成卡按端点 / 按 Token 点击行 → 调用日志带 chip、移除后恢复；无 page error）。
- 资源版本 `?v=console-redesign-53`。

## 49. 第四十八轮（2026-12-28 晚上）：CSV 导出跟随结果与搜索词过滤

### 49.1 后端

- `db.export_usage_logs(days=7, service=None, limit=50000, result=None, q=None)`：`result`（`all` / `success` / `failed`，非法值 `ValueError`）与 `q`
  （与 `get_usage_logs_page` 同一 `_usage_logs_like_pattern` 字面 LIKE，匹配 endpoint 或 failure_reason）过滤；
  `GET /api/usage/export.csv` 新增 `result` / `q` 查询参数（`result` 非法 400）。

### 49.2 前端

- `renderUsageLogs` 的导出链接改为用 `payload` 回显的 `hours` / `service` / `result` / `q` 组装（`URLSearchParams`），排序仍不参与导出；
  模板按钮 title 改为「按当前时间范围、服务、结果与搜索词导出 CSV（排序不参与导出）」。

### 49.3 测试与验证

- `tests/test_usage_export.py`：DB 与端点各新增 1 项（result / q / 组合 / 字面通配符 / 非法 result 400）；
  `tests/test_console_usage_logs.py`：导出链接断言更新（含 `result=failed&q=rate_limited` 与空 q 省略）。
- 全量 **Ran 1597 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；
  Playwright 走查预览（失败 + 关键字筛选后导出链接带 `result` 与 `q`，清空后移除）。
- 资源版本 `?v=console-redesign-54`。


## 50. 第四十九轮（2026-12-28 晚上）：生产 QA 复扫（v54）

- 脚本 `raw/prod_qa_r49.py`（由 r38 版本扩展）：在 112 状态基础上新增调用日志弹层 3 态（默认 / 端点 scope / 失败 + 最慢排序）× 1440/390 × light/dark、
  设置弹窗「系统与数据」4 卡片存在性检查，以及 usage-logs 弹层 light/dark 两组 axe。
- 结果：124 状态（原 112 + 调用日志弹层 3 态 × 1440/390 × light/dark 12 态）0 溢出、0 异常文本（undefined / NaN / [object Object]）、0 pageerror、axe 0 违规（含 usage-logs light/dark 两组）；设置弹窗「系统与数据」4 卡片在 1440/390 × light/dark 均存在。
- 本轮无代码改动；资源版本保持 `?v=console-redesign-54`。

## 51. 第五十轮（2026-12-28 晚上）：诊断结果筛选补齐 + 调用日志偏慢徽标

### 51.1 前端

- 请求诊断抽屉「逻辑请求结果」筛选从 2 项扩为全部 7 个 outcome：成功 · success / 空结果 · empty / 降级 · degraded / 不可用 · unavailable /
  失败 · error / 超时 · deadline / 取消 · cancelled（后端 `/api/diagnostics` 本就接受全部 `diagnostics.OUTCOMES`）。

### 51.2 后端 + 前端

- `db.get_usage_logs_page` 返回 `p95_ms`（当前过滤条件下全部记录、不受分页截断；无耗时数据为 None），`/api/usage/logs` 透传；
  `renderUsageLogs` 对耗时严格高于该 p95 的行在耗时格追加「偏慢」徽标（`.recent-usage-slow`，title 写明窗口 p95），与最近调用卡同款。
- 修复第四十四轮 p95 引入的 320 宽溢出：`@media (max-width: 720px)` 内 `.usage-mix-detail` 改为 `white-space: normal; line-height: 1.4`（原先 nowrap 在 320 宽撑破构成卡）。

### 51.3 测试与验证

- `tests/test_usage_logs_page.py` 新增 `test_p95_ms_covers_filtered_window`；`tests/test_console_usage_logs.py` 补偏慢徽标断言；
  `tests/test_console_diagnostics.py` 断言 7 个 outcome option。
- 全量 **Ran 1598 tests OK**；`ruff check .`、`node --check`、`check_sync.sh` 通过；`ui_sweep.py` 150/150；Playwright 走查预览（诊断筛选 7 项、日志偏慢徽标）。
- 资源版本 `?v=console-redesign-55`。

## 52. 第五十一轮（2026-12-28 晚上）：生产 QA v55 与窗口收尾

- 生产 QA（`raw/prod_qa_r51.py`，v55）：128 状态（r49 的 124 态 + 调用日志 720h 最慢排序 4 态，并断言「偏慢」徽标存在）× 1440/390 × light/dark
  → 0 溢出、0 异常文本、0 pageerror、axe 0 违规。
- 本窗口（2026-12-28 20:05–22:00）共十轮：第四十二至五十一轮全部提交 `main`、推送并部署生产，生产 revision 依次
  `1eb33ae → cf2f5f8 → df63521 → 91adb30 → 2c9403c → a15b77f → aac036a → 2c8b941 → aacb7cd`。
- 交付：调用日志分页 API + 调用日志弹层（时间 / 服务 / 结果 / 排序 / 关键字 / Token / 端点过滤 + scope chip + 导出跟随过滤）、
  Token 详情与构成卡端点 / Token 行下钻、构成卡与上游分布 p95、设置弹窗「系统与数据」（DB 大小 / 行数 / 最近备份 / 运行时长）、
  诊断 outcome 筛选补全、日志偏慢徽标、320 宽构成卡溢出修复。
- 最终状态：`main` = `aacb7cd`，资源版本 `?v=console-redesign-55`，全量 **Ran 1598 tests OK**，`ui_sweep.py` 150/150，axe 0 违规；
  生产 `mysearch-stack` revision `aacb7cd`、restart0，v55 生产 QA 128 状态 0 问题 0 pageerror。

## 53. 第五十二轮（2026-12-28 晚上）：调用日志行内端点 / Token 单元格下钻

- 前端：`renderUsageLogs` 把有值的端点与 Token 单元格渲染为 `.usage-logs-cell-link` 按钮（空端点 / 无 token_id 保持纯文本 `—`）；
  点击调用 `drillUsageLogsScope('endpoint' | 'token', value)`：原地更新 `usageLogsState`（保留另一类过滤 chip、重置到第 1 页）、
  重渲染 scope chips 并重新加载，不重复打开弹层、不抢焦点；非法值直接忽略。端点值经 `JSON.stringify` + `escapeHtml` 双转义。
- 样式：`.usage-logs-cell-link`（点状下划线暗示可点，hover 转强调色实线，`focus-visible` 品牌色 outline）。
- 测试：`tests/test_console_usage_logs.py` 新增 `test_row_cells_drill_into_scope_filters`（渲染按钮计数 / 转义 / 下钻保留另一 chip / 页码重置 / 非法值忽略），
  markup 断言补 `drillUsageLogsScope` 两处调用与 CSS 规则；全量 **Ran 1599 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`、
  `ui_sweep.py` 150/150；Playwright 走查预览（53 个可点单元格、端点点击后仅该端点行、再点 Token 双 chip 保留、390 无溢出）。
- 截图：`docs/design/images/console-after-logs-drill-1440.png`。资源版本 `?v=console-redesign-56`。

## 54. 第五十三轮（2026-12-28 晚上）：设置「系统与数据」立即备份

- 后端：`database.create_db_backup(prefix="proxy-manual")`（SQLite 在线 backup API 写入 `<db 目录>/backups/proxy-manual-<UTC YYYYmmdd-HHMMSS>.db`，
  同秒重名追加 `-2`、`-3`…，写入后 `PRAGMA integrity_check`，失败删除并抛出）；`POST /api/system/backup`（管理员鉴权，
  返回 `{"ok": true, "backup": {name, size_bytes, created_at}}`，OSError / sqlite3.Error 转 500 `创建备份失败`，不返回路径）。
- 前端：`#settings-system-info` 动作区新增「立即备份」按钮（`createSystemBackup(this)`：禁用按钮 → POST → `loadSystemInfo()` 刷新卡片 →
  状态行与 toast 显示备份文件名 → 恢复按钮；401 走登出路径，失败状态行报错）。
- 测试：`tests/test_system_endpoint.py` +3（鉴权 / 备份完整性 + `/api/system` 反映 / 同秒后缀）、`tests/test_console_system_info.py` +1
  （成功 / 失败 / 401 流程）与 markup 断言；全量 **Ran 1603 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`、`ui_sweep.py` 150/150；
  Playwright 走查预览（点击后状态行与 toast 显示文件名、卡片刷新为最新备份、按钮恢复、`/tmp/backups/` 生成对应文件）。
- 截图：`docs/design/images/console-after-manual-backup-1440.png`。资源版本 `?v=console-redesign-57`。

## 55. 第五十四轮（2026-12-28 晚上）：生产 QA v57（日志下钻与立即备份）

- 生产 QA（`raw/prod_qa_r54.py`，v57）：132 状态（r51 的 128 态 + 调用日志行内下钻 4 态 = 2 宽度 × 2 主题）
  → 0 溢出、0 异常文本、0 pageerror、axe 0 违规（axe 组新增 settings 弹窗 light/dark）。
- 新增断言：调用日志存在 `.usage-logs-cell-link`、点击端点单元格后 `#usage-logs-scope` 出现端点 chip、
  设置弹窗「立即备份」按钮存在。
- 无代码改动；资源版本保持 `?v=console-redesign-57`。

## 56. 第五十五轮（2026-12-28 晚上）：调用日志筛选重置与移动端 Token 行

- 前端：搜索行加「重置」按钮（`resetUsageLogsFilters()`）：恢复默认筛选（近 7 天、`usageLogsDefaultService()` 默认服务、
  全部结果、最新优先、第 1 页）并清除关键字、`tokenId`、`endpoint` 与 scope chips，同步各 select/输入框后重新加载。
- 移动端：720 块内 `.usage-logs-table td[data-label="Token"]` 覆盖为 `display: block; grid-column: 2; grid-row: 3`（服务居左、Token 居右），
  此前被 `.recent-usage-table td[data-label="Token"] { display: none; }` 隐藏，移动端也能看到并按 Token 下钻。
- 测试：`tests/test_console_usage_logs.py` 新增 `test_reset_filters_clears_selects_keyword_and_scope`（默认值 / DOM 同步 / scope 清空 / mysearch 固定范围），
  markup 断言补重置按钮与 720 块 Token 规则；全量 **Ran 1604 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`、`ui_sweep.py` 150/150；
  Playwright 走查预览（重置后状态与 DOM 全部归位、390 宽 Token 行与「服务」同行可点、无溢出、点 Token 出 chip）。
- 截图：`docs/design/images/console-after-logs-mobile-token-390.png`。资源版本 `?v=console-redesign-58`。

## 57. 第五十六轮（2026-12-28 晚上）：生产 QA v58 与窗口收尾

- 生产 QA（`raw/prod_qa_r56.py`，v58）：136 状态（r54 的 132 态 + 调用日志重置 4 态 = 2 宽度 × 2 主题）
  → 0 溢出、0 异常文本、0 pageerror、axe 0 违规（含 settings 弹窗 light/dark）。
- 新增断言：搜索行「重置」按钮存在、点击后 `usageLogsState` 归位（hours 168 / service all / result all / q '' /
  sort newest / endpoint '' / tokenId null）、390 宽 Token 单元格 `display` 非 `none`。
- 本窗口（2026-12-28 20:05–23:15）共十五轮：第四十二至五十六轮全部提交 `main`、推送并部署生产，生产 revision 依次
  `1eb33ae → cf2f5f8 → df63521 → 91adb30 → 2c9403c → a15b77f → aac036a → 2c8b941 → aacb7cd → fffd077 → fe2265a → 0c080f0 → 57a0cbb → a9c8631`
  （末轮 docs 部署提交见 `raw/deploy-*.md`）。
- 交付：调用日志分页 API + 调用日志弹层（时间 / 服务 / 结果 / 排序 / 关键字 / Token / 端点过滤 + scope chip + 导出跟随过滤）、
  Token 详情与构成卡端点 / Token 行下钻、日志行内端点 / Token 单元格下钻、日志筛选重置、移动端日志 Token 行、
  构成卡与上游分布 p95、设置弹窗「系统与数据」（DB 大小 / 行数 / 最近备份 / 运行时长 + 立即备份）、
  诊断 outcome 筛选补全、日志偏慢徽标、320 宽构成卡溢出修复。
- 最终状态：`main` = `a9c8631` + 本轮 docs，资源版本 `?v=console-redesign-58`，全量 **Ran 1604 tests OK**，
  `ui_sweep.py` 150/150，axe 0 违规；生产 `mysearch-stack` revision `a9c8631`、restart0，v58 生产 QA 136 状态 0 问题 0 pageerror。

## 58. 第五十七轮（2026-12-28 深夜）：调用构成卡时间范围切换（24 小时 / 7 天 / 30 天）

- 后端：`USAGE_BREAKDOWN_HOURS_MAX = 720`，`get_usage_breakdown` / `get_endpoint_breakdown` / `get_token_breakdown`
  的 hours 上限由 168 提升到 720（原 clamp 断言同步更新）；新端点 `GET /api/usage/mix?hours=`（管理员鉴权，hours 夹到 1..720、默认 168）
  返回 `{hours, breakdown, breakdown_endpoints, breakdown_tokens}`（三个字段结构同 `/api/overview` 对应字段）。
- 前端：`USAGE_MIX_HOURS_KEY = 'mysearch_proxy_mix_hours'`、`USAGE_MIX_HOURS_OPTIONS = [24, 168, 720]`、`usageMixHours`（恢复持久化，默认 168）、
  `latestUsageMix`、`usageMixGeneration`；`renderUsageBreakdown` 工具栏新增「24 小时 / 7 天 / 30 天」分段（`.usage-mix-controls` 包两组 switch，
  空态同样保留时间范围切换）；非 7 天窗口时说明文案改「下方最近调用固定展示近 7 天」；`renderUsageMixCard` / `refreshUsageMix`
  （7 天复用 `/api/overview` 不发请求；其他窗口拉 `/api/usage/mix`，generation 守卫防竞态，失败 toast 并保留旧卡）/ `setUsageMixHours`（持久化并刷新）；
  `setUsageMixMode` 改走 `renderUsageMixCard` 保持当前窗口；`renderSystemOverview` 调 `refreshUsageMix()`；`resetUiPreferences` 增清 `USAGE_MIX_HOURS_KEY`。
- 测试：新增 `tests/test_usage_mix_endpoint.py`（鉴权 / 24h·7d·30d 窗口 / 夹取）；`tests/test_usage_breakdown.py` 三个 clamp 断言 168→720 +
  Node `test_mix_hours_switch_fetches_and_rerenders`；`tests/test_console_overview.py` harness 补全局与函数；`tests/test_console_ui_prefs_reset.py` 补 key；
  全量 **Ran 1607 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`、`ui_sweep.py` 150/150；
  Playwright 走查预览（默认 7 天零请求、30 天请求并持久化、维度切换保持窗口、刷新后恢复、7 天复用 overview 不再请求、24 小时窗口正常、390 无溢出）。
- 截图：`docs/design/images/console-after-mix-hours-1440.png`。资源版本 `?v=console-redesign-59`。

## 59. 第五十八轮（2026-12-28 深夜）：`/mysearch` 上游分布卡时间范围切换

- 后端：`get_endpoint_breakdown` / `get_token_breakdown` 增 `token_ids=None`（与 `get_usage_breakdown` 同口径，空列表返回空结果，
  `previous_total` 同过滤）；`GET /api/usage/mix` 增 `scope` 参数（`""` 或 `mysearch`，其他 400；`scope=mysearch`
  按 mysearch 通用 Token 的 token_ids 过滤三个 breakdown）。
- 前端：`latestMysearchMix` / `mysearchMixGeneration`、`renderMysearchMixCard` / `refreshMysearchMix`（仅 `#breakdown-mysearch`
  存在时工作；非 7 天拉 `/api/usage/mix?hours=&scope=mysearch`，失败 toast「读取上游分布失败，请重试。」）；
  `renderMysearchBreakdown` 增「24 小时 / 7 天 / 30 天」分段（与总览构成卡共用 `usageMixHours` / `mysearch_proxy_mix_hours`）与空态切换、
  非 7 天说明文案；`setUsageMixHours` 同时刷新两张构成卡；`renderMySearchQuickstart` 改调 `refreshMysearchMix()`。
- 测试：`tests/test_usage_breakdown.py` HARNESS 拆 overview / mysearch 容器（`pageContainers`）、新增 DB
  `test_endpoint_and_token_breakdown_token_ids_filter` 与 Node `test_mysearch_mix_hours_switch_uses_scoped_endpoint`；
  `tests/test_usage_mix_endpoint.py` 增 `scope=mysearch` 与非法 scope 400 用例；全量 **Ran 1610 tests OK**；
  `ruff check .`、`node --check`、`check_sync.sh`、`ui_sweep.py` 150/150；Playwright 走查预览（/mysearch 默认 7 天零请求、
  30 天 scoped 请求并持久化、刷新恢复、7 天复用、24 小时、390 无溢出）。
- 截图：`docs/design/images/console-after-mysearch-mix-hours-1440.png`。资源版本 `?v=console-redesign-60`。

## 60. 第五十九轮（2026-12-29 凌晨）：请求诊断关键字筛选

- 后端：`get_diagnostics(..., q="")` 在最近逻辑请求列表上追加关键字过滤（`t.tool` / `t.request_id` / `t.outcome` /
  `t.failure_reason` 不区分大小写字面子串，复用 `_usage_logs_like_pattern` 转义 `%` / `_` / `\`；`recent_params`
  改为复制而非原地 extend，避免 outcome 为空时污染 `request_params` 使 summarize 绑定数出错）；返回体回显 `q`；
  `GET /api/diagnostics` 增 `q` 参数（trim 后截断 100 字符）。
- 前端：诊断抽屉 `.drawer-grid` 增「关键字（tool / request_id / 失败原因）」输入 `#diagnostics-q`（回车触发
  `loadRequestDiagnostics`）；`loadRequestDiagnostics` 读取并 trim，非空时追加 `&q=`；提示文案改为
  「结果与关键字筛选仅影响此列表，汇总和物理尝试按时间范围统计。」
- 测试：`tests/test_proxy_diagnostics.py` 新增 `test_keyword_filter_matches_tool_request_id_and_failure_reason`
  （tool / request_id / failure_reason / 大小写 / 通配符转义 / 汇总不变 / 回显）；`tests/test_console_diagnostics.py`
  新增 `test_keyword_input_reaches_server_and_open_drawer_has_field`；全量 **Ran 1612 tests OK**；
  `ruff check .`、`node --check`、`check_sync.sh`、`ui_sweep.py` 150/150；Playwright 走查预览（无关键字不带 q、
  回车带 q、空白省略、提示文案、390 无溢出）。
- 资源版本 `?v=console-redesign-61`。

## 61. 第六十轮（2026-12-29 凌晨）：刷新时同步重载打开的调用日志弹层

- 前端：`refresh()` 末尾在 `isShellVisible('usage-logs')` 为真时调用 `loadUsageLogs()`——自动刷新
  （`runAutoRefreshTick` → `forceRefreshConsole` → `refresh`）与手动刷新 / 命令面板刷新都会按当前筛选与页码重载调用日志列表；
  弹层关闭时不发请求，刷新失败（抛错）时不重载。
- 测试：`tests/test_console_overview.py` 新增 `test_refresh_reloads_open_usage_logs_overlay`（打开时重载 / 失败不重载），
  `tests/test_scoped_stats.py` 与 `tests/test_console_overview.py` 既有 refresh harness 补 `isShellVisible` / `loadUsageLogs` stub；
  全量 **Ran 1613 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`、`ui_sweep.py` 150/150；
  Playwright 走查预览（关闭时刷新不发日志请求、打开且 result=failed 时 forceRefreshConsole 触发带 result=failed 的新请求、
  弹层保持打开且行仍在、Esc 关闭后不再请求）。
- 资源版本 `?v=console-redesign-62`。

## 62. 第六十一轮（2026-12-29 凌晨）：生产 QA v62（构成时间范围与诊断关键字）

- 生产 QA（`raw/prod_qa_r61.py`，v62）：148 状态（r56 的 136 态 + 总览构成 30 天 4 态 + `/mysearch` 上游分布 30 天 4 态 +
  诊断关键字 4 态）→ 0 溢出、0 异常文本、0 pageerror、axe 0 违规（含 settings light/dark）。
- 新增断言：总览构成卡切到 30 天后标题为「近 30 天调用构成」（再切回 7 天）；`/mysearch` 上游分布卡切到 30 天后标题为
  「近 30 天上游分布」（再切回 7 天）；诊断抽屉存在 `#diagnostics-q`，填入 `search` 重载后无异常文本。
- 无代码改动；资源版本保持 `?v=console-redesign-62`。

## 63. 第六十二轮（2026-12-29 凌晨）：调用日志失败原因单元格下钻为关键字筛选

- 前端：`renderUsageLogs` 把非空失败原因单元格渲染为 `.usage-logs-cell-link` 按钮（`title="按此失败原因筛选"`，值经
  `JSON.stringify` + `escapeHtml` 双转义，空原因保持 `—`）；`drillUsageLogsScope` 新增 `kind='q'`：设置 `usageLogsState.q`、
  同步 `#usage-logs-q` 输入框、重置到第 1 页并重载（保留 Token / 端点 chip 与结果筛选，可与它们叠加；空白值忽略）。
- 测试：`tests/test_console_usage_logs.py` 下钻用例补失败原因按钮断言（可点计数 4）、`drillUsageLogsScope('q', ' rate_limited ')`
  请求含 `q=rate_limited` 且输入框同步、空白 q 忽略；markup 断言补 `drillUsageLogsScope('q', …)`；全量 **Ran 1613 tests OK**；
  `ruff check .`、`node --check`、`check_sync.sh`、`ui_sweep.py` 150/150；Playwright 走查预览（720h 失败行点击 `rate_limited`
  后 `q` 与输入框同步、请求带 `q=rate_limited&result=failed`、可见行原因一致、重置后清空）。
- 资源版本 `?v=console-redesign-63`。

## 64. 第六十三轮（2026-12-29 凌晨）：生产 QA v63（失败原因下钻）

- 生产 QA（`raw/prod_qa_r63.py`，v63）：152 状态（r61 的 148 态 + 调用日志失败原因下钻 4 态 = 2 宽度 × 2 主题）
  → 0 溢出、0 异常文本、0 pageerror、axe 0 违规。
- 新增断言：失败日志列表存在 `.usage-logs-cell-link` 失败原因按钮、点击后 `usageLogsState.q` 与 `#usage-logs-q` 同步非空。
- 无代码改动；资源版本保持 `?v=console-redesign-63`。

## 65. 第六十四轮（2026-12-29 凌晨）：调用日志「近 1 小时」范围与命令面板「打开失败日志」

- 前端：`USAGE_LOGS_HOURS_OPTIONS = [1, 24, 168, 720]`，弹层时间范围下拉新增「近 1 小时」（导出仍按 `days=1`）；
  命令面板新增 `action-usage-logs-failed`（标签「打开失败日志」，keywords 含 `failed failures 失败 错误 日志 调用日志`，
  `run: () => openUsageLogs({ result: 'failed' })`，两页通用）。
- 测试：`tests/test_console_usage_logs.py` harness 更新 options、新增 `test_one_hour_range_option`（请求 `hours=1`、导出 `days=1`）
  与模板选项断言；`tests/test_console_command_palette.py` 补 `action-usage-logs-failed` 存在 / 运行 / `/mysearch` 可用断言；
  全量 **Ran 1614 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`、`ui_sweep.py` 150/150；Playwright 走查预览
  （下拉含 4 档、选 1 小时后请求 `hours=1` 且导出 `days=1`、Meta+K 输入「失败日志」首项为「打开失败日志」、回车打开弹层且
  `result=failed`）。
- 资源版本 `?v=console-redesign-64`。

## 66. 第六十五轮（2026-12-29 凌晨）：生产 QA v64 与窗口收尾

- 生产 QA（`raw/prod_qa_r65.py`，v64）：156 状态（r63 的 152 态 + 调用日志「近 1 小时」4 态 = 2 宽度 × 2 主题）
  → 0 溢出、0 异常文本、0 pageerror、axe 0 违规（含 settings light/dark）。
- 新增断言：调用日志时间范围选项为 `1/24/168/720`；命令面板搜索「失败日志」首项为「打开失败日志」。
- 本窗口（2026-12-28 23:15–2026-12-29 02:00）共九轮：第五十七至六十五轮全部提交 `main`、推送并部署生产，生产 revision 依次
  `4c88221 → e77a310 → c346006 → 4bca61e → 2cf03d9 → 492e733 → 7262cb6 → 4d85c9b`（末轮 docs 部署提交见 `raw/deploy-*.md`）。
  其中 r57 与 r63 两次部署遇 `docker stop` 停滞约 13 分钟，脚本转后台自行完成。
- 交付：调用构成卡时间范围切换（24 小时 / 7 天 / 30 天，总览与 `/mysearch` 共用偏好，`GET /api/usage/mix` 含 `scope=mysearch`，
  三个 breakdown hours 上限 720 且端点 / Token breakdown 支持 `token_ids`）、请求诊断关键字筛选（`q`）、
  刷新（含自动刷新）时同步重载打开的调用日志弹层、失败原因单元格下钻为关键字、调用日志「近 1 小时」范围、
  命令面板「打开失败日志」。
- 最终状态：`main` = `4d85c9b` + 本轮 docs，资源版本 `?v=console-redesign-64`，全量 **Ran 1614 tests OK**，
  `ui_sweep.py` 150/150，axe 0 违规；生产 `mysearch-stack` revision `4d85c9b`、restart0，v64 生产 QA 156 状态 0 问题 0 pageerror。

## 67. 第六十六轮（2026-12-29 凌晨）：调用日志深链 `#/logs?…`

- 前端：新增 `parseLogsHash` / `buildLogsHash` / `syncLogsHash` / `restorePageHash` / `openLogsFromHash` / `applyHash` /
  `applyInitialLogsHash` 与 `USAGE_LOGS_SERVICE_VALUES`。日志弹层打开时 hash 同步为
  `#/logs?hours=&service=&result=&q=&sort=&page=&token_id=&endpoint=`（`hours`/`service`/`result` 恒写，其余仅非默认项；
  从工作台打开时 `pushState` 留一条历史、筛选 / 翻页 / 下钻 / 重置用 `replaceState`）。`loadUsageLogs` 渲染后 `syncLogsHash`；
  `openUsageLogs` 支持 `page` 且仅弹层隐藏时记录焦点；`closeUsageLogs` 调 `restorePageHash` 恢复工作台 / 接入台 hash；
  `initWorkspaceHash` 遇日志 hash 直接返回，`syncQuickstartHash` 不覆盖日志 hash（首轮渲染保护）；`popstate` / `hashchange`
  统一走 `applyHash`（日志 hash 打开弹层，工作台 hash 先关弹层再应用）；`doLogin` 与 `initConsole` 两条路径在首轮 `refresh`
  之后调 `applyInitialLogsHash`，冷加载 `#/logs?…` 直达弹层并还原筛选与页码（`/mysearch` 固定 `service=mysearch`）。
- 测试：`tests/test_console_hash_routing.py` 新增 `test_parse_and_build_logs_hash`、`test_sync_logs_hash_and_restore_page_hash`
  （隐藏不写、打开 push、筛选 replace、关闭恢复）、`test_apply_hash_routes_logs_links`（路由 / 关闭 / 初始 / mysearch 强制范围）；
  `tests/test_console_usage_logs.py` FUNCTIONS 补 `parseLogsHash` / `buildLogsHash` / `syncLogsHash` / `restorePageHash`，
  新增 `test_logs_hash_sync_and_page_option`（`page` 选项、hash 同步、重置改写、关闭恢复）；`tests/test_console_operations.py`
  的 `initConsole` 场景补 `applyInitialLogsHash` stub；全量 **Ran 1618 tests OK**；`ruff check .`、`node --check`、
  `check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 走查预览（控制台冷加载 `#/logs?hours=720&service=tavily&result=failed&q=rate`
  登录后弹层打开且筛选一致、请求带同样参数；切结果后 hash 变 `result=all`；Esc 关闭恢复 `#/overview`；命令面板打开日志后
  `go_back` 关闭弹层并恢复 `#/overview`；`/mysearch#/logs?…service=tavily` 冷加载强制 `service=mysearch` 且关闭恢复 `#/config`）。
- 资源版本 `?v=console-redesign-65`。

## 68. 第六十七轮（2026-12-29 凌晨）：生产 QA v65（调用日志深链）

- 生产 QA（`raw/prod_qa_r67.py`，v65）：176 状态（r65 的 156 态 + 调用日志深链 20 态 = 控制台 2 宽度 × 2 主题 ×
  {冷深链、关闭、后退} 12 态 + `/mysearch` 2 宽度 × 2 主题 × {冷深链、关闭} 8 态）→ 0 溢出、0 异常文本、
  0 pageerror、axe 0 违规（含 settings light/dark）。
- 新增断言：控制台冷加载 `#/logs?hours=720&service=tavily&result=failed` 后弹层可见且 `usageLogsState` 与 hash 一致
  （`#/logs?hours=720&service=tavily&result=failed`）；`closeUsageLogs()` 后 hash 恢复 `#/overview`；从工作台
  `openUsageLogs({ result: 'failed' })` 后 hash 为 `#/logs?…`，`history.back()` 后弹层关闭且 hash 回到 `#/overview`；
  `/mysearch` 冷加载 `#/logs?hours=168&result=failed&service=tavily` 后 `service` 强制为 `mysearch`、hash 为
  `#/logs?hours=168&service=mysearch&result=failed`，关闭后恢复 `#/config`。
- 无代码改动；资源版本保持 `?v=console-redesign-65`。

## 69. 第六十八轮（2026-12-29 凌晨）：调用日志「复制链接」与 Token 抽屉「查看失败日志」

- 前端：日志弹层底栏新增 `#usage-logs-copy-link`「复制链接」按钮（`copyLogsLink()`：先 `syncLogsHash()` 同步当前筛选 hash 再
  `copyCurrentViewLink()`，避免刚打开尚未加载完时复制到旧 hash）；Token 详情抽屉维护动作新增「查看失败日志」按钮
  （`openUsageLogs({ service, tokenId, result: 'failed' })`，在「查看调用日志」旁）。
- 测试：`tests/test_console_usage_logs.py` 新增 `copyLogsLink` 断言（同步 hash 后复制深链）、Token 抽屉失败日志链接与
  「查看失败日志」按钮断言、模板 `#usage-logs-copy-link` 断言；全量 **Ran 1618 tests OK**；`ruff check .`、`node --check`、
  `check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 走查预览（点「复制链接」剪贴板得到
  `#/logs?hours=168&service=all&result=failed` 且 toast「已复制当前视图链接」；Token 抽屉点「查看失败日志」后
  `usageLogsState.tokenId/result=tokenId/failed`、hash 含 `result=failed&token_id=`）。
- 资源版本 `?v=console-redesign-66`。

## 70. 第六十九轮（2026-12-29 凌晨）：调用日志失败原因精确筛选（`reason` 下拉）

- 后端：`get_usage_logs_page(..., reason=None)` 增 `failure_reason` 精确过滤（可与 service / result / token_id / endpoint / q 叠加）；
  响应新增 `reasons`：当前 `hours` / `service` / `token_id` / `endpoint` 范围内出现过的非空 `failure_reason` 及次数
  （按次数倒序、原因名升序，最多 50 个；不受 `result` / `q` / `reason` 影响，供下拉稳定展示）。
  `GET /api/usage/logs` 增 `reason` 参数并回显（空串表示不过滤）。
- 前端：弹层筛选栏「结果」后新增「失败原因」下拉 `#usage-logs-reason`（默认「全部原因」）；`usageLogsState` 增 `reason`，
  `usageLogsQueryString` 带 `reason`；`renderUsageLogsReasons(reasons)` 在每次加载后重建选项（`reason (次数)`），当前值不在
  列表中时保留一项；`applyUsageLogsFilters` 读取下拉；`resetUsageLogsFilters` 清空；深链 `parseLogsHash` / `buildLogsHash`
  支持 `reason`（`result` 之后、`q` 之前）。
- 测试：`tests/test_usage_logs_page.py` 新增 `test_reason_filter_and_reasons_list`（精确匹配 / 非子串 / 服务范围 / 忽略 result
  与 reason 的 reasons 列表）与端点 `reason` 回显 / `reasons` 断言；`tests/test_console_usage_logs.py` 新增
  `test_reason_filter_dropdown_and_hash`（请求 / 下拉选项 / 切换 / 重置 / hash）并更新 reset 状态断言；`test_console_hash_routing.py`
  补 `reason` 解析 / 构建断言；全量 **Ran 1620 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、
  `ui_sweep.py` 150/150；Playwright 走查预览（720h 失败日志下拉含 `rate_limited (1)`；选中后请求带 `reason=rate_limited`、
  hash 同步、可见行原因一致；冷深链 `#/logs?hours=720&result=failed&reason=rate_limited` 还原下拉与状态；重置清空下拉与 hash）。
- 资源版本 `?v=console-redesign-67`。

## 71. 第七十轮（2026-12-29 凌晨）：自动刷新间隔可选（30 秒 / 1 分钟 / 5 分钟）

- 前端：`AUTO_REFRESH_INTERVAL_KEY = 'mysearch_proxy_auto_refresh_interval'`、`AUTO_REFRESH_INTERVAL_OPTIONS = [30, 60, 300]`、
  `autoRefreshIntervalSeconds`（localStorage 读取，非法回退 30）替代固定 `AUTO_REFRESH_INTERVAL_MS`；`autoRefreshIntervalLabel` /
  `autoRefreshIntervalMs` / `setAutoRefreshInterval(value)`（写入偏好，开启状态下清旧计时器并按新间隔重启，toast
  「自动刷新间隔已设为每 …」，非法值忽略）；`autoRefreshButtonHtml` 在按钮旁输出 `select[data-auto-refresh-interval]`
  （title 与按钮 title 随间隔变化）；`renderAutoRefreshButtons` 同步所有下拉值；`toggleAutoRefresh` 与命令面板
  `action-auto-refresh` 标签 / 提示使用当前间隔；`resetUiPreferences` 清除间隔偏好；设置弹窗文案补「与间隔」；
  CSS `.auto-refresh-interval`（紧凑宽度 / 12px）。
- 测试：`tests/test_console_auto_refresh.py` 新增 `test_interval_change_persists_restarts_timer_and_reports_toast`，按钮 markup
  与初始化断言更新；`tests/test_console_command_palette.py` 补 `autoRefreshIntervalLabel` 与 1 分钟标签断言；
  `tests/test_console_ui_prefs_reset.py` 补间隔 key（store.size 11）；全量 **Ran 1621 tests OK**；`ruff check .`、
  `node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 走查预览（4 处 Live Status 下拉均含
  30 秒 / 1 分钟 / 5 分钟；选 1 分钟后全部下拉同步、toast、localStorage；开启后改 5 分钟 toast 与标签更新；命令面板
  「开启自动刷新（每 5 分钟）」；刷新页面后间隔持久化）。
- 资源版本 `?v=console-redesign-68`。

## 72. 第七十一轮（2026-12-29 凌晨）：生产 QA v66（复制链接 / 失败原因筛选 / Token 失败日志 / 自动刷新间隔）

- 生产 QA（`raw/prod_qa_r68.py`，v66）：184 状态（r67 的 176 态 + 失败原因下拉与选中 8 态 + Token 抽屉「查看失败日志」4 态；
  部分视口若当前默认服务无失败原因则自适应跳过下拉选中态）→ 0 溢出、0 异常文本、0 pageerror、axe 0 违规（含 settings light/dark）。
- 新增断言：4 处 `[data-auto-refresh-interval]` 下拉存在且选项 `30/60/300`；`setAutoRefreshInterval('60')` 后命令面板「自动刷新」
  首项含「每 1 分钟」（随后恢复 30）；日志底栏 `#usage-logs-copy-link` 存在；`openUsageLogs({hours:720, result:'failed'})` 后
  `#usage-logs-reason` 选项以空值开头，选首个非空原因后 `usageLogsState.reason` 与下拉值一致且可见行失败原因包含该值，重置后清空；
  Token 抽屉存在「查看失败日志」按钮，点击后 `usageLogsState.tokenId` 为该 Token 且 `result=failed`；控制台冷深链带
  `&reason=` 时（服务切为 `all` 以免与原因所在服务不匹配）还原 `reason` 与下拉值，hash 含 `reason=`。
- 无代码改动；资源版本保持 `?v=console-redesign-68`。

## 73. 第七十二轮（2026-12-29 凌晨）：「最近调用」失败原因单元格下钻调用日志

- 前端：`renderRecentUsage` 失败行的失败原因单元格渲染为 `.usage-logs-cell-link` 按钮（`title="在调用日志中按此失败原因筛选"`，
  原因值经 `JSON.stringify` + `escapeHtml` 双转义；成功行保持 `—`），点击 `openUsageLogs({ service: <卡片范围>, result: 'failed',
  reason: <原因> })`——总览卡 `service='all'`，provider / social / `/mysearch` 卡沿用各自 `exportService`；与日志弹层失败原因
  下钻、`reason` 精确筛选和深链打通。
- 测试：`tests/test_console_recent_usage.py` 补按钮存在 / 仅失败行 / `service='tavily'` 下钻参数 / 总览 `all` / mysearch 范围 /
  XSS 双转义断言；全量 **Ran 1621 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；
  Playwright 走查预览（总览卡失败行原因按钮点击后弹层打开、`usageLogsState` 为 `result=failed` + 对应 `reason` + `service=all`、
  请求带 `reason=` 与 hash 同步、关闭恢复 `#/overview`）。
- 资源版本 `?v=console-redesign-69`。

## 74. 第七十三轮（2026-12-29 凌晨）：设置「系统与数据」最近备份文件列表

- 后端：`_system_backups` 返回新增 `items`（按修改时间倒序最近 5 个 `.db` 备份，字段同 `latest`：`name` / `size_bytes` /
  `created_at`；目录不可用或空时为空数组），`latest` 即 `items[0]`；`count` 仍为目录内全部 `.db` 数量。
- 前端：`_settings_modal.html` 在 `#settings-system-grid` 下方新增 `#settings-backup-list`；`renderSystemInfo` 渲染
  「最近备份文件（最多 5 个）」列表（每行名称 + 大小 + 本地时间，`escapeHtml` 转义；无条目时清空，`:empty` 隐藏）；
  CSS `.settings-backup-list` / `.settings-backup-row`（flex-wrap 兼容窄屏）；`createSystemBackup` 成功后既有 `loadSystemInfo`
  会同时刷新列表。
- 测试：`tests/test_system_endpoint.py` 更新 payload 形状断言并新增 `test_backups_items_capped_at_five`（7 个备份取最新 5 个）；
  `tests/test_console_system_info.py` harness 增 `settings-backup-list`，断言列表内容 / 数量 / 空态清空 / 模板 id；全量
  **Ran 1622 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 走查预览
  （打开设置已有 2 个备份行；点「立即备份」后列表首位为新 `proxy-manual-…` 文件、状态行与卡片提示同步更新、列表 ≤5 行）。
- 资源版本 `?v=console-redesign-70`。

## 75. 第七十四轮（2026-12-29 凌晨）：生产 QA v67（最近调用原因下钻与备份列表）

- 生产 QA（`raw/prod_qa_r74.py`，v67）：188 状态（r68 的 184 态 + `settings-backup-list` 4 态）→ 0 溢出、0 异常文本、
  0 pageerror、axe 0 违规（含 settings light/dark）。
- 新增断言：设置「系统与数据」`#settings-backup-list` 存在、行数 ≤5、有行时标题含「最近备份文件」；所有最近调用卡
  （`[id^=recent-usage-]`）失败行必须带失败原因下钻按钮（若存在失败行则点击并断言弹层打开且 `reason` / `result=failed`
  与按钮文本一致——本轮生产近 10 条全为成功，断言通过条件分支跳过点击；真实点击路径已在 r72 预览与单测验证）。
  注：日志弹层行复用 `recent-usage-row` 类，QA 选择器限定在 `[id^=recent-usage-]` 卡内避免命中弹层端点单元格。
- 无代码改动；资源版本保持 `?v=console-redesign-70`。

## 76. 第七十五轮（2026-12-29 凌晨）：当前工作台失败原因 chip 下钻调用日志

- 前端：`renderUsageFailures` 中 `target === current`（当前工作台）或未知工作台的 chip 由只读 `<span>` 改为
  `<button type="button" class="overview-failure-chip" onclick="openUsageLogs({ service: '<logScope>', result: 'failed',
  reason: <原因> })">`（原因值 `JSON.stringify` + `escapeHtml` 双转义；空原因传 `""` 等价于不按原因过滤）；`logScope` 沿用
  `options.current`（provider 页为自身服务、Social 页为 `social`），总览中未知工作台为 `all`；总览里其他服务 chip 仍跳转
  工作台，`/mysearch` 页仍为控制台工作台链接，均不变。
- 测试：`tests/test_console_overview.py` 更新当前工作台 / 未知工作台 chip 断言（按钮数 2、`openUsageLogs` 参数、无 `last_at`
  时无 title）；全量 **Ran 1622 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；
  Playwright 走查预览（tavily 工作台点击 `rate_limited` chip → 弹层打开、`usageLogsState` 为 `service=tavily` / `result=failed` /
  `reason=rate_limited`、hash 同步、请求带 reason；Esc 关闭）。
- 资源版本 `?v=console-redesign-71`。

## 77. 第七十六轮（2026-12-29 凌晨）：生产 QA v68（当前工作台失败原因 chip 下钻）

- 生产 QA（`raw/prod_qa_r76.py`，v68）：188 状态（沿用 v67 的 188 态）→ 0 溢出、0 异常文本、0 pageerror、
  axe 0 违规（含 settings light/dark）。
- 新增断言：合成失败数据调用生产加载的 `renderUsageFailures(..., {current: 'tavily'})` 时当前工作台 chip 输出
  `onclick="openUsageLogs({ service: 'tavily', result: 'failed', reason: &quot;rate_limited&quot; })"`；控制台每个
  宽度 / 主题下，tavily / firecrawl / social 的 `#failures-*` 内所有 `openUsageLogs` chip 的 `service` 均为自身且
  `result: 'failed'`（生产近 7 天无失败卡片时为空集合通过）；其余沿用 v67（自动刷新间隔、复制链接、原因下拉与深链、
  Token 抽屉失败日志、备份列表、最近调用失败原因按钮）。
- 无代码改动；资源版本保持 `?v=console-redesign-71`。

## 78. 第七十七轮（2026-12-29 凌晨）：「最近调用」端点单元格下钻调用日志

- 前端：`renderRecentUsage` 端点单元格改为 `.usage-logs-cell-link` 按钮（`title="在调用日志中按此端点筛选"`，端点值
  `JSON.stringify` + `escapeHtml` 双转义；空端点保持 `—`），点击 `openUsageLogs({ service: <卡片 exportService>,
  endpoint: <端点> })`（总览 `all`、provider / social / `/mysearch` 沿用各自范围，不带 result 过滤）；与失败原因单元格下钻
  及日志弹层端点过滤 chip / 深链打通。
- 测试：`tests/test_console_recent_usage.py` 更新按钮计数断言（端点 2 个、失败原因 1 个）、端点下钻参数、空端点占位与 XSS
  双转义断言；全量 **Ran 1622 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；
  Playwright 走查预览（总览卡 `/api/search` 端点点击 → 弹层 `service=all` / `endpoint=/api/search` / `result=all`、hash 含
  `endpoint=%2Fapi%2Fsearch`、可见行端点全部一致、Esc 恢复 `#/overview`）。
- 资源版本 `?v=console-redesign-72`。

## 79. 第七十八轮（2026-12-29 凌晨）：生产 QA v69 与窗口收尾（01:42–05:42）

- 生产 QA（`raw/prod_qa_r78.py`，v69）：192 状态（v68 的 188 态 + 最近调用端点下钻 4 态 = 2 宽度 × 2 主题）→ 0 溢出、
  0 异常文本、0 pageerror、axe 0 违规（含 settings light/dark）。新增断言：所有最近调用卡（`[id^=recent-usage-]`）非空端点
  单元格必须有 `.usage-logs-cell-link`，其 `onclick` 含卡片服务范围（总览 `all`）与 `endpoint:`；点击首个端点链接后
  `usageLogsState.endpoint` 等于该端点、`result=all`、弹层可见，随后关闭。
- 本窗口（2026-12-29 01:42–05:42）共十二轮（r66–r77，另本轮 docs）：全部提交 `main` 并推送；生产 revision 序列
  `fac20bd → 3ded34c → 91e0c9c → 4c17d91 → 25f6abd → 9fb579a → c04aeea → 6fed156 → b549fee → 3e4d364`（r68 `0d46575`
  与 r69 合并部署；r74 docs `94b4bf6` 为 docs-only，被 r75 镜像包含，未单独替换容器；各轮见 `raw/deploy-*.md`）。
  r67、r69、r71 三次部署遇 `docker stop` 停滞约 13 分钟，脚本转后台自行完成；r72 首次 pull 6 次失败、稍后重试成功。
- 交付：
  - 调用日志深链 `#/logs?hours=&service=&result=&reason=&q=&sort=&page=&token_id=&endpoint=`（冷加载直达弹层、筛选 / 翻页 /
    下钻 / 重置同步 hash、关闭或后退恢复工作台 / 接入台 hash、`/mysearch` 强制 `service=mysearch`）；
  - 日志底栏「复制链接」`copyLogsLink()`（先同步 hash 再复制）；Token 详情抽屉「查看失败日志」；
  - 调用日志失败原因精确筛选：`GET /api/usage/logs` 新增 `reason` 与 `reasons` 列表（当前 hours/service/token_id/endpoint
    范围内非空失败原因及次数，最多 50），弹层「失败原因」下拉、重置与深链联动；
  - 自动刷新间隔可选（30 秒 / 1 分钟 / 5 分钟，Live Status 下拉 + localStorage `mysearch_proxy_auto_refresh_interval`，切换
    重启计时器，命令面板标签随间隔）；
  - 「最近调用」卡端点单元格与失败原因单元格均可下钻调用日志（沿用卡片服务范围）；当前工作台 / 未知工作台的失败原因 chip
    点击打开调用日志并预置 `result=failed` 与精确 `reason`；
  - 设置「系统与数据」新增最近 5 个备份文件列表（`/api/system` `backups.items`）。
  - 测试：全量 **Ran 1622 tests OK**；`ui_sweep.py` 150/150；生产 QA v65（176 态）、v66（184 态）、v67（188 态）、v68（188 态）、
    v69（192 态）全部 0 问题 0 pageerror、axe 0 违规。
- 最终状态：`main` = `3e4d364` + 本轮 docs，资源版本 `?v=console-redesign-72`；生产 `mysearch-stack` 运行 `:latest`
  （revision 本轮 docs 提交，见 `raw/deploy-*.md`）、restart0。

## 80. 第七十九轮（2026-12-29 凌晨）：调用日志每页条数可选（50 / 100）

- 前端：`USAGE_LOGS_PAGE_SIZE_OPTIONS = [50, 100]`；`usageLogsState` 增 `pageSize`（默认 50）；弹层底栏分页区新增「每页」
  下拉 `#usage-logs-page-size`（`onchange="applyUsageLogsFilters()"`，切换回第 1 页）；`usageLogsQueryString` 使用
  `usageLogsState.pageSize`；`openUsageLogs` 接受 `pageSize`（仅 50/100）并同步下拉；`applyUsageLogsFilters` 读取下拉；
  `resetUsageLogsFilters` 重置为 50；深链 `parseLogsHash` / `buildLogsHash` 支持 `page_size`（仅非 50 写入，`page` 之后、
  `token_id` 之前）；CSS `.usage-logs-page-size`（紧凑下拉）。
- 测试：`tests/test_console_usage_logs.py` harness 补 `USAGE_LOGS_PAGE_SIZE_OPTIONS` 与 `#usage-logs-page-size` 元素，
  `test_logs_hash_sync_and_page_option` 增 `pageSize=100` 请求 / 下拉 / hash 断言与重置回 50 断言，reset 状态与模板断言更新；
  `tests/test_console_hash_routing.py` 补 `page_size` 解析 / 构建断言；全量 **Ran 1622 tests OK**；`ruff check .`、
  `node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 走查预览（下拉含 50/100；选 100 后请求
  `page_size=100`、摘要「每页 100 条」、100 行、hash 含 `page_size=100`；冷深链 `#/logs?hours=720&result=failed&page_size=100`
  还原下拉与状态；重置回 50 且 hash 去掉 `page_size`）。
- 资源版本 `?v=console-redesign-73`。

## 81. 第八十轮（2026-12-29 凌晨）：生产 QA v70（每页条数）与窗口补充

- 生产 QA（`raw/prod_qa_r80.py`，v70）：196 状态（v69 的 192 态 + 调用日志每页 100 条 4 态 = 2 宽度 × 2 主题）→ 0 溢出、
  0 异常文本、0 pageerror、axe 0 违规（含 settings light/dark）。新增断言：`#usage-logs-page-size` 选项为 `50/100`；选 100
  后 `usageLogsState.pageSize=100`、下拉值 100、摘要含「每页 100 条」、hash 含 `page_size=100`；重置后 `pageSize=50`、
  下拉 50、hash 不含 `page_size`。
- 窗口补充：第七十九轮（`6acb6bd`，调用日志每页条数 50 / 100）在本窗口收尾后追加并部署，生产 revision 序列续为
  `a7bb641 → 6acb6bd`（窗口合计十三轮 r66–r79，另两轮收尾 docs r78/r80）；资源版本 `?v=console-redesign-73`。
- 最终状态：`main` = `6acb6bd` + 本轮 docs；全量 **Ran 1622 tests OK**；`ui_sweep.py` 150/150；生产 QA v70 196 状态
  0 问题 0 pageerror；生产 `mysearch-stack` revision 本轮 docs 提交（见 `raw/deploy-*.md`）、restart0。

## 82. 第八十一轮（2026-12-29 清晨）：CSV 导出与调用日志筛选对齐（reason / token_id / endpoint）

- 后端：`export_usage_logs(..., reason=None, token_id=None, endpoint=None)` 新增 `failure_reason` 精确过滤、Token 精确过滤与
  端点精确过滤（可与 service / result / q 组合，与 `get_usage_logs_page` 同口径）；`GET /api/usage/export.csv` 新增
  `reason` / `token_id` / `endpoint` 查询参数并透传。
- 前端：`renderUsageLogs` 更新导出链接时在 `days` / `service` / `result` / `q` 之外追加 `reason`（非空）、`token_id`
  （非空）与 `endpoint`（非空），日志弹层「导出 CSV」与当前全部筛选条件一致（排序与分页仍不参与）。
- 测试：`tests/test_usage_export.py` 新增 `test_export_reason_token_and_endpoint_filters`（精确 / 非子串 / 组合）与端点
  `reason` / `endpoint` / 未知 `token_id` 导出断言；`tests/test_console_usage_logs.py` 导出链接断言含 `reason` / `token_id` /
  `endpoint`；全量 **Ran 1623 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；
  Playwright 走查预览（`reason=rate_limited` 时导出链接带 `days=30&service=all&result=failed&reason=rate_limited`，实际 fetch
  CSV 200 且每行均含该原因；再下钻端点后链接追加 `endpoint=%2Fapi%2Fsearch`，CSV 每行同时含端点与原因）。
- 资源版本 `?v=console-redesign-74`。

## 83. 第八十二轮（2026-12-29 清晨）：Token 详情抽屉「最近调用」区块

- 前端：`openTokenDetail` 新增 `drawerSection('最近调用', '<div id="token-recent-calls">…</div>')`，打开抽屉后调用
  `loadTokenRecentCalls(token.id)` 异步读取 `GET /api/usage/logs?hours=168&service=all&token_id=<id>&sort=newest&page=1&page_size=5`；
  `renderTokenRecentCalls` 渲染最多 5 条（时间 / 端点 / 结果徽标 / 耗时 / 失败原因，空字段用 `—` / 未同步占位，空列表显示
  「近 7 天没有该 Token 的调用记录」）；`tokenRecentGeneration` 代际守卫丢弃过期响应（快速切换 Token 时只保留最新抽屉结果）；
  失败显示「读取最近调用失败，请重试。」，401 留给登出路径；CSS `.token-recent-list` / `.token-recent-row`（四列 grid +
  原因整行，端点省略号）。
- 测试：新增 `tests/test_console_token_recent.py`（3 项：渲染 / 空态 / XSS、请求路径与代际守卫 / 失败与 401、抽屉与样式接线）；
  全量 **Ran 1626 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 走查
  预览（打开 firecrawl Token #3 抽屉后请求 `token_id=3&sort=newest&page=1&page_size=5`，列表显示 5 行；切换同服务另一
  Token 后请求带新 id 且无 pageerror；390 宽无横向溢出）。
- 资源版本 `?v=console-redesign-75`。

## 84. 第八十三轮（2026-12-29 清晨）：最近调用端点 chip 点击下钻调用日志

- 前端：`renderRecentUsage` 汇总条端点 chip（`.recent-usage-endpoint`）由 `<span>` 改为
  `<button type="button" class="recent-usage-endpoint" title="在调用日志中按此端点筛选" onclick="openUsageLogs({ service:
  <exportService>, endpoint: <端点>, result: 'all' })">`（端点值 `JSON.stringify` + `escapeHtml` 双转义；总览 `all`、provider /
  social / `/mysearch` 沿用各自范围）；CSS 为按钮 chip 补 `font-family: inherit; cursor: pointer` 与 hover / focus-visible 态。
- 测试：`tests/test_console_recent_usage.py` 更新端点 chip 断言（按钮数 2、onclick 范围与参数、title、XSS 双转义）；
  全量 **Ran 1626 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 走查
  预览（总览卡 `/api/search` 端点 chip 点击 → 弹层 `service=all` / `endpoint=/api/search` / `result=all`、hash 含
  `endpoint=%2Fapi%2Fsearch`、可见行端点一致、Esc 恢复 `#/overview`）。
- 资源版本 `?v=console-redesign-76`。

## 85. 第八十四轮（2026-12-29 清晨）：日志弹层失败原因单元格改为精确 `reason` 下钻

- 前端：`renderUsageLogs` 失败原因单元格按钮改为 `drillUsageLogsScope('reason', <原因>)`（原为 `'q'` 关键字子串）；
  `drillUsageLogsScope` 移除 `q` 分支、新增 `reason` 分支：设置 `usageLogsState.reason` 并同步 `#usage-logs-reason` 下拉
  （保留其它筛选与页码重置；空白忽略）。与最近调用卡 / 失败原因 chip / 下拉 / 深链的精确原因口径一致。
- 测试：`tests/test_console_usage_logs.py` 下钻断言更新（单元格 onclick 为 `'reason'`、请求含 `reason=rate_limited`、
  `usageLogsState.reason` 与下拉同步、关键字 `q` 保持不变、无效值忽略、markup 断言）；全量 **Ran 1626 tests OK**；
  `ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 走查预览（720h 失败日志点击
  `rate_limited` 单元格 → `usageLogsState.reason` 与下拉为 `rate_limited`、`q` 与搜索框保持空、请求与 hash 含
  `reason=rate_limited`、可见行原因一致）。
- 资源版本 `?v=console-redesign-77`。

## 86. 第八十五轮（2026-12-29 清晨）：生产 QA v71（导出对齐 / Token 最近调用 / 端点 chip / 精确原因下钻）

- 生产 QA（`raw/prod_qa_r85.py`，v71）：200 状态 → 0 溢出、0 异常文本、0 pageerror、axe 0 违规（含 settings light/dark）。
  新增断言：失败原因单元格下钻后 `usageLogsState.reason` 与 `#usage-logs-reason` 下拉一致、`q` 与搜索框保持空，导出链接含
  `reason=`；Token 详情抽屉 `#token-recent-calls` 加载完成（≤5 行或空态文案，含 `token-recent-calls` 布局检查）；总览
  `#recent-usage-overview .recent-usage-endpoint` chip 的 onclick 含 `openUsageLogs({ service: 'all', endpoint:` 与
  `result: 'all'`，点击后弹层 `endpoint` 等于 chip、`result=all`，随后关闭；其余沿用 v70（每页条数、失败原因下拉与深链、
  复制链接、自动刷新间隔、备份列表、最近调用行端点/原因下钻、失败原因 chip 下钻）。
- 无代码改动；资源版本保持 `?v=console-redesign-77`。

## 87. 第八十六轮（2026-12-29 清晨）：Token 抽屉「最近调用」端点下钻调用日志

- 前端：`loadTokenRecentCalls(tokenId, service)` / `renderTokenRecentCalls(payload, tokenId, service)` 增加 Token 与服务上下文；
  每行端点渲染为 `button.usage-logs-cell-link.mono.token-recent-endpoint`（`title="在调用日志中按此端点筛选"`，端点值
  `JSON.stringify` + `escapeHtml` 双转义），点击 `openUsageLogs({ service: <抽屉服务>, tokenId, endpoint: <端点>,
  result: 'all' })`；无 Token id 时退回纯文本端点；CSS 补 `button.token-recent-endpoint` 重置与 hover / focus-visible 态。
- 测试：`tests/test_console_token_recent.py` 断言端点按钮数量 / 参数（token + service）/ XSS 双转义 / 缺失 token 占位 /
  代际守卫使用最新 token 与服务 / 接线与样式；全量 **Ran 1626 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`
  （31 文件）、`ui_sweep.py` 150/150；Playwright 走查预览（firecrawl Token #3 最近调用点 `/firecrawl/v2/search` → 弹层
  `service=firecrawl` / `tokenId=3` / `endpoint=/firecrawl/v2/search` / `result=all`，hash 含 `token_id=3&endpoint=…`，
  可见行端点一致，Esc 关闭日志后抽屉保持打开）。
- 资源版本 `?v=console-redesign-78`。

## 88. 第八十七轮（2026-12-29 清晨）：请求诊断抽屉「失败日志」直达

- 前端：`openRequestDiagnostics` 动作区新增 `#diagnostics-failed-logs`「失败日志」按钮，调用
  `openDiagnosticsFailedLogs(<logService>)`——`logService` 为当前 provider 服务，总览（`PAGE_KIND==='console'` 且
  `activeService==='overview'`）为 `all`，`/mysearch` 页为 `mysearch`；函数读取抽屉当前 `#diagnostics-hours`，若属于
  `USAGE_LOGS_HOURS_OPTIONS` 则带入 `hours`，固定 `result: 'failed'` 打开调用日志弹层。
- 测试：`tests/test_console_diagnostics.py` HARNESS 增 `USAGE_LOGS_HOURS_OPTIONS` / `openUsageLogs` 桩，新增
  `test_failed_logs_action_uses_drawer_service_and_hours`（provider / 总览 / mysearch 服务范围、小时映射、非法小时省略、
  空服务回退 `all`）；全量 **Ran 1627 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py`
  150/150；Playwright 走查预览（总览诊断切 168 小时后点「失败日志」→ 弹层 `{service:'all', result:'failed', hours:168}`
  且 hash `#/logs?hours=168&service=all&result=failed`；tavily 工作台诊断点「失败日志」→ `{service:'tavily', result:'failed',
  hours:24}`）。
- 资源版本 `?v=console-redesign-79`。

## 89. 第八十八轮（2026-12-29 清晨）：生产 QA v72（Token 最近调用端点下钻与诊断失败日志）

- 生产 QA（`raw/prod_qa_r88.py`，v72）：204 状态 → 0 溢出、0 异常文本、0 pageerror、axe 0 违规（含 settings light/dark）。
  新增断言：诊断抽屉 `#diagnostics-failed-logs` onclick 为 `openDiagnosticsFailedLogs('all')`（总览），点击后弹层
  `{service:'all', result:'failed', hours:24}` 且可见，随后关闭；Token 抽屉遍历该服务 Token 找到含最近调用的 Token（生产
  mysearch #3），`#token-recent-calls button.token-recent-endpoint` 的 onclick 含 `openUsageLogs({ service:` / `tokenId:` /
  `result: 'all'`，点击后 `usageLogsState` 为 `{tokenId, endpoint, result:'all'}`，关闭后重开抽屉继续后续断言；其余沿用
  v71（每页条数、导出 reason、精确原因下钻、失败原因 chip、最近调用端点 chip/行、备份列表、自动刷新间隔等）。
- 无代码改动；资源版本保持 `?v=console-redesign-79`。

## 90. 第八十九轮（2026-12-29 清晨）：调用日志排序新增「最早优先」（`sort=oldest`）

- 后端：`USAGE_LOGS_SORT_VALUES` 增 `"oldest"`（database 与 server 同步）；`get_usage_logs_page` 在 `oldest` 时按 `u.id ASC`
  排序（`newest` 倒序 / `slowest` 耗时倒序不变）。
- 前端：弹层「排序」下拉新增「最早优先」选项；`parseLogsHash` / `buildLogsHash` 支持 `sort=oldest`（非默认排序写入 hash）；
  `openUsageLogs` 与 `applyUsageLogsFilters` 接受 `oldest`；重置回 `newest`。
- 测试：`tests/test_usage_logs_page.py` 新增 `test_oldest_sort_orders_ids_ascending` 与端点 `sort=oldest` 断言；
  `tests/test_console_usage_logs.py` 排序切换 / hash / 重置断言；`tests/test_console_hash_routing.py` `sort=oldest` 解析 / 构建断言；
  全量 **Ran 1628 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 走查
  预览（排序下拉含 `newest/oldest/slowest`；选「最早优先」后请求 `sort=oldest`、hash 含 `sort=oldest`、首行时间与最新优先
  不同；冷深链 `#/logs?hours=720&result=failed&sort=oldest` 还原下拉与状态；重置回最新优先并去掉 hash 中 sort）。
- 资源版本 `?v=console-redesign-80`。

## 91. 第九十轮（2026-12-29 清晨）：请求诊断结果分布 / 失败原因标签点击筛选

- 前端：`renderDiagnosticDistribution(values, emptyText, options)` 支持 `kind: 'outcome' | 'reason'`，把分布项渲染为
  `button.tag.tag-button`（`title="按此结果筛选逻辑请求"` / `"按此失败原因筛选逻辑请求"`，值 `JSON.stringify` + `escapeHtml`
  双转义，onclick 分别调用 `applyDiagnosticOutcome` / `applyDiagnosticReason`）；`renderDiagnosticSummary` 的结果分布与失败原因
  传入对应 kind；`diagnosticsService` 记录最近一次 `loadRequestDiagnostics` 的 service，两个 apply 函数回填
  `#diagnostics-outcome` 下拉 / `#diagnostics-q` 输入框后以当前 service 重新加载诊断；CSS `button.tag-button`（边框 / 背景 /
  hover / focus-visible）。
- 测试：`tests/test_console_diagnostics.py` HARNESS 增 `diagnosticsService` 与 `flush`，新增
  `test_distribution_chips_apply_filters_and_reload`（按钮 onclick / title、点击回填下拉与关键字并带对应参数重载）；全量
  **Ran 1629 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 走查
  预览（当前预览库无诊断样本，使用合成 payload 验证生产加载的 `renderRequestDiagnostics` 输出 outcome / reason 按钮及 onclick）。
- 资源版本 `?v=console-redesign-81`。

## 92. 第九十一轮（2026-12-29 清晨）：生产 QA v73（诊断分布标签 / 失败日志直达 / Token 端点下钻）

- 生产 QA（`raw/prod_qa_r90.py`，v73）：208 状态 → 0 溢出、0 异常文本、0 pageerror、axe 0 违规（含 settings light/dark）。
  新增断言：诊断抽屉结果分布 `.tag-button[title="按此结果筛选逻辑请求"]` 存在时 onclick 含 `applyDiagnosticOutcome(`，点击后
  `#diagnostics-outcome` 等于该标签名；失败原因 `.tag-button[title="按此失败原因筛选逻辑请求"]` 存在时 onclick 含
  `applyDiagnosticReason(`，点击后 `#diagnostics-q` 等于该原因（当前生产样本无失败原因标签，条件分支自动跳过）；其余沿用
  v72（诊断「失败日志」、Token 最近调用端点下钻、每页条数、导出 reason、精确原因下钻、失败原因 chip、备份列表、自动刷新间隔等）。
- 无代码改动；资源版本保持 `?v=console-redesign-81`。

## 93. 第九十二轮（2026-12-29 清晨）：窗口收尾（05:04–09:04）

- 本窗口（2026-12-29 05:04–09:04）共十二轮（r81–r91，另本轮 docs）：全部提交 `main` 并推送；生产 revision 序列
  `e0857bd → d38e796 → a08a2e5 → 5171bb8 → 6b40002 → 3ac1a88 → de7b9f3 → 1560f19 → 196ea0b → a265543 → 490279c → 15a90e1`
  （各轮见 `raw/deploy-*.md`）。r82、r84、r86 三次部署遇 `docker stop` 停滞约 13 分钟，r90 约 10 分钟，脚本均转后台自行完成；
  其余部署即时完成，无 pull 重试。
- 交付：
  - CSV 导出与调用日志筛选对齐：`export_usage_logs` / `/api/usage/export.csv` 新增 `reason` / `token_id` / `endpoint`
    精确过滤，弹层导出链接同步全部筛选条件；
  - Token 详情抽屉「最近调用」区块（近 7 天最近 5 条，异步加载 + 代际守卫 + 空态 / 失败 / 401），端点单元格点击按
    Token + 端点下钻调用日志（结果不限）；
  - 最近调用卡端点 chip 点击下钻调用日志（沿用卡片服务范围，结果不限）；
  - 调用日志失败原因单元格改为精确 `reason` 下钻（同步「失败原因」下拉，关键字保持不变）；
  - 请求诊断抽屉新增「失败日志」按钮（按诊断时间范围与服务范围打开调用日志并预置 `result=failed`），结果分布 / 失败原因
    标签可点击回填结果下拉 / 关键字并重载诊断；
  - 调用日志排序新增「最早优先」（`sort=oldest`，id 正序，下拉 / 深链 / 重置联动）。
  - 测试：全量 **Ran 1629 tests OK**；`ui_sweep.py` 150/150；生产 QA v71（200 态）、v72（204 态）、v73（208 态）全部 0 问题
    0 pageerror、axe 0 违规。
- 最终状态：`main` = `15a90e1` + 本轮 docs，资源版本 `?v=console-redesign-81`；生产 `mysearch-stack` 运行 `:latest`
  （revision 本轮 docs 提交，见 `raw/deploy-*.md`）、restart0。

## 94. 第九十三轮（2026-12-29 清晨）：请求诊断时间范围新增「近 30 天」（`hours=720`）

- 后端：`/api/diagnostics` 校验窗口由 `1..168` 放宽为 `1..720`（与调用日志 `USAGE_LOGS_PAGE_HOURS_MAX=720` 对齐）；
  `get_diagnostics` 不变（按 `timedelta(hours=hours)` 计算起点）。
- 前端：诊断抽屉「时间范围」下拉新增 `<option value="720">近 30 天</option>`；「失败日志」按钮沿用该范围
  （`USAGE_LOGS_HOURS_OPTIONS` 已含 720）。
- 测试：`tests/test_proxy_diagnostics.py` 新增 `test_hours_window_accepts_30_days_and_rejects_beyond`（720 → 200 回显
  `hours=720`；721 → 400）；`tests/test_console_diagnostics.py` 断言抽屉含 30 天选项与 720 透传到失败日志；全量
  **Ran 1630 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 走查
  预览（4 个时间选项；选近 30 天请求 `hours=720` 状态「诊断已更新。」；`/api/diagnostics?hours=720` 200 / `721` 400；
  失败日志 → hash `#/logs?hours=720&service=all&result=failed`）。
- 资源版本 `?v=console-redesign-82`。

## 95. 第九十四轮（2026-12-29 清晨）：生产 QA v74（诊断近 30 天）

- 生产 QA（`raw/prod_qa_r91.py`，v74）：212 状态 → 0 溢出、0 异常文本、0 pageerror、axe 0 违规（含 settings light/dark）。
  新增断言：诊断抽屉 `#diagnostics-hours` 选项为 `["1", "24", "168", "720"]`；选择 `720` 后请求 `hours=720`、状态
  「诊断已更新。」、下拉保持 `720`（随后恢复 `24` 再走失败日志断言）；其余沿用 v73（诊断分布标签、失败日志、Token 最近调用
  端点下钻、每页条数、导出 reason、精确原因下钻、失败原因 chip、备份列表、自动刷新间隔等）。
- 无代码改动；资源版本保持 `?v=console-redesign-82`。

## 96. 窗口补充（r93–r94）

- 本窗口（2026-12-29 05:04–09:04）实际完成十三轮（r81–r93）另加收尾 docs（r92 §93 与 r94 §95）。r93 请求诊断时间范围新增
  「近 30 天」（`hours=720`：后端校验 `1..720`、前端下拉选项、失败日志透传），测试 **Ran 1630 tests OK**，部署 `9e149fa`
  （见 `raw/deploy-9e149fa.md`）；r94 生产 QA v74（212 状态 0 问题 0 pageerror）与 docs 收尾。最终生产 revision 见
  `raw/deploy-*.md`。

## 97. 第九十五轮（2026-12-29 清晨）：请求诊断显示条数可选（20 / 50 / 100）

- 前端：`loadRequestDiagnostics` 读取 `#diagnostics-limit` 并在 `[20, 50, 100]` 内取值（非法 / 缺失回退 20），请求
  `/api/diagnostics?...&limit=<n>`；`openRequestDiagnostics` 抽屉表单新增「显示条数」下拉（20 条默认 / 50 条 / 100 条，
  onchange 重载）。
- 测试：`tests/test_console_diagnostics.py` 断言抽屉含 `#diagnostics-limit` 与 100 条选项，选 50 时请求 `limit=50`，非法值回退
  `limit=20`；全量 **Ran 1630 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；
  Playwright 走查预览与生产（3 个条数选项；选 50 请求 `limit=50` 状态「诊断已更新。」；选 100 请求 `limit=100`；重开抽屉默认 20）。
- 资源版本 `?v=console-redesign-83`。

## 98. 第九十六轮（2026-12-29 清晨）：生产 QA v75（诊断显示条数）

- 生产 QA（`raw/prod_qa_r92.py`，v75）：216 状态 → 0 溢出、0 异常文本、0 pageerror、axe 0 违规（含 settings light/dark）。
  新增断言：诊断抽屉 `#diagnostics-limit` 选项为 `["20", "50", "100"]`；选择 `50` 后请求 `limit=50`、状态「诊断已更新。」、
  下拉保持 `50`（随后恢复 `20` 再走其余断言）；其余沿用 v74（诊断近 30 天、分布标签、失败日志、Token 最近调用端点下钻、每页条数、
  导出 reason、精确原因下钻、失败原因 chip、备份列表、自动刷新间隔等）。
- 无代码改动；资源版本保持 `?v=console-redesign-83`。

## 99. 窗口最终收尾（2026-12-29 05:04–09:04）

- 本窗口最终完成十四轮（r81–r95）另加收尾 docs（r92、r94、r96）。r95 请求诊断新增「显示条数」（20 / 50 / 100，默认 20，
  非法值回退 20），测试 **Ran 1630 tests OK**，部署 `772c0fc`（见 `raw/deploy-772c0fc.md`）；r96 生产 QA v75（216 状态
  0 问题 0 pageerror）与 docs 收尾。最终生产 revision 见 `raw/deploy-*.md`，资源版本 `?v=console-redesign-83`。

## 100. 第九十七轮（2026-12-29 晚）：请求诊断抽屉表单布局修复

- 背景：r95 新增「显示条数」后诊断抽屉变为 2×2 网格，关键字 `input[type="search"]` 未纳入基础输入框样式，输入框退化为
  浏览器原生小控件且标签折行；改为三列选择器 + 关键字整行。
- 前端：`openRequestDiagnostics` 表单容器改用 `drawer-grid drawer-form-grid`，关键字 label 加 `drawer-field-wide`；CSS 新增
  `.drawer-grid label`（纵向标签 / 小号大写标签字）、`.drawer-grid label select/input`（统一 38px 高、圆角、边框、背景、字体）、
  `.drawer-grid label input[type="search"]`（`appearance: none`）、`.drawer-form-grid`（3 列）与 `.drawer-field-wide`（整行）；
  720px 以下媒体查询中 `.drawer-form-grid` 单列。全局基础输入选择器未改，调用日志筛选行保持原样。
- 测试：`tests/test_console_diagnostics.py` 断言 `drawer-form-grid` / `drawer-field-wide` 与 CSS 规则（含移动端单列），新增
  `test_drawer_form_grid_styles`；全量 **Ran 1631 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、
  `ui_sweep.py` 150/150；Playwright 预览走查（桌面：3 个下拉 130px 一行、关键字整行 414px；移动 390px：单列无横向溢出；
  调用日志筛选行未受影响）。
- 资源版本 `?v=console-redesign-84`。

## 101. 第九十八轮（2026-12-29 晚）：调用日志状态行显示窗口统计（成功 / 失败 / p50 / p95）

- 后端：`get_usage_logs_page` 的总数查询改为单条聚合（`COUNT(*)`、`SUM(success = 1)`、`SUM(success = 0)`），在已排序的耗时
  数组上同时计算 p50 与 p95；返回新增 `success_count`、`failed_count`、`p50_ms`（均按当前过滤条件全部记录统计，不受分页截断；
  无耗时数据时 `p50_ms` / `p95_ms` 为 `None`）。
- 前端：`loadUsageLogs` 状态行在有记录时拼接窗口统计：`共 N 条记录 · 成功 A · 失败 B · p50 X ms · p95 Y ms。`（缺字段 / null
  时对应项省略，兼容旧 payload；无记录仍为「当前筛选没有记录。」）。
- 测试：`tests/test_usage_logs_page.py` 断言成功 / 失败计数（含 `result=failed` 过滤）、p50 / p95 不受分页截断、空结果计数为 0
  且分位为 `None`；`tests/test_console_usage_logs.py` 新增 `test_status_line_includes_window_stats`（含分位为 null 时省略）并更新
  既有 p95 状态断言；全量 **Ran 1632 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py`
  150/150；Playwright 预览走查（状态行显示「共 94 条记录 · 成功 85 · 失败 9 · p50 569 ms · p95 7,344 ms。」，筛选失败后计数随之变化）。
- 资源版本 `?v=console-redesign-85`。

## 102. 第九十九轮（2026-12-29 晚）：调用日志结果单元格点击按成功 / 失败下钻

- 前端：`drillUsageLogsScope(kind, value)` 新增 `result` 分支（只接受 `success` / `failed`，写入 `usageLogsState.result` 并同步
  `#usage-logs-result` 下拉后重载，保留 Token / 端点 / 原因过滤与关键字）；`renderUsageLogs` 结果单元格由纯文本改为
  `button.usage-logs-cell-link`（内含原有状态点与文案，`title="按此结果筛选"`，onclick 按行成功 / 失败传入对应值）。
- 测试：`tests/test_console_usage_logs.py` 断言结果单元格按钮 onclick、按钮计数 4→6、点击 `result=failed` 请求带 `result=failed`
  且保留 `reason` / `token_id`、下拉同步、非法值忽略，静态源码断言；全量 **Ran 1632 tests OK**；`ruff check .`、`node --check`、
  `check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 预览走查（点击成功行结果 → 结果下拉变 `success`、请求
  `result=success`；重置后点击失败行结果 → `failed`，请求 `result=failed`）。
- 资源版本 `?v=console-redesign-86`。

## 103. 第一百轮（2026-12-29 晚）：调用日志服务单元格点击按服务筛选

- 前端：`drillUsageLogsScope(kind, value)` 新增 `service` 分支（只接受 `USAGE_LOGS_SERVICE_VALUES` 中非 `all` 值，写入
  `usageLogsState.service` 并同步 `#usage-logs-service` 下拉后重载；`/mysearch` 页固定 mysearch 范围时忽略）；`renderUsageLogs`
  服务单元格在控制台页改为 `button.usage-logs-cell-link`（`title="按此服务筛选"`，`mysearch` + `social/search` 行映射为
  `social` 范围；`/mysearch` 页保持纯文本），其余过滤（结果 / 原因 / Token / 端点）保持不变。
- 测试：`tests/test_console_usage_logs.py` HARNESS 补 `USAGE_LOGS_SERVICE_VALUES`；断言服务列按钮与 `tavily` / `social` / `exa`
  onclick、按钮计数 6→8、`service=social` 请求与下拉同步、非法值与 mysearch 固定范围忽略，静态源码断言；全量
  **Ran 1632 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 预览走查
  （点击 Social / X 行服务 → 服务下拉变 `social`、请求 `service=social`；点击 Tavily 行 → `tavily`；`/mysearch` 页服务列为纯文本）。
- 资源版本 `?v=console-redesign-87`。

## 104. 第一百零一轮（2026-12-29 晚）：生产 QA v76（诊断表单 / 日志统计 / 结果与服务下钻）

- 生产 QA（`raw/prod_qa_r93.py`，v76）：220 状态 → 0 溢出、0 异常文本、0 pageerror、axe 0 违规（含 settings light/dark）。
  新增断言：诊断表单在 >720px 时三个下拉同一行、关键字输入框整行（≥200px），≤720px 单列堆叠；调用日志状态行匹配
  `共 N 条记录 · 成功 A · 失败 B · p50 X ms · p95 Y ms。`；点击结果单元格后 `usageLogsState.result` 与「结果」下拉同步为对应值；
  点击服务单元格后 `usageLogsState.service` 与「服务」下拉同步为对应值（含 `social/search` → `social` 映射）；`/mysearch` 日志
  弹层服务列为纯文本（0 个服务按钮）；失败原因下钻断言在窗口内无失败行时自动跳过（当前生产 168h 无失败）。其余沿用 v75。
- README API 文档同步：`/api/usage/logs` 返回补充 `success_count` / `failed_count` / `p50_ms` / `p95_ms`，`/api/system` 的
  `backups` 补充 `items`。
- 无代码改动；资源版本保持 `?v=console-redesign-87`。

## 105. 第一百零二轮（2026-12-29 晚）：「最近调用」卡结果单元格点击下钻调用日志

- 前端：`renderRecentUsage` 结果单元格由纯文本改为 `button.usage-logs-cell-link`（内含原有状态点与文案，`title="在调用日志中按此结果筛选"`，
  onclick `openUsageLogs({ service: <exportService>, result: 'success' | 'failed' })`，沿用卡片服务范围：总览 `all`、provider / Social
  各自范围、`/mysearch` 为 `mysearch`）；端点与失败原因下钻保持不变。
- 测试：`tests/test_console_recent_usage.py` 断言结果按钮标题计数 2、成功 / 失败行分别生成 `result: 'success'` / `result: 'failed'`，
  总览 `service: 'all'` 与 mysearch `service: 'mysearch'` 保持范围；全量 **Ran 1632 tests OK**；`ruff check .`、`node --check`、
  `check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 预览走查（总览卡成功行结果 → 日志弹层 `service=all`、`result=success`；
  合成失败行结果 → `service=tavily`、`result=failed`）。
- 资源版本 `?v=console-redesign-88`。

## 106. 第一百零三轮（2026-12-29 晚）：Token 抽屉「最近调用」结果与失败原因点击下钻

- 前端：`renderTokenRecentCalls` 结果单元格与失败原因单元格在存在有效 Token id 时改为 `button.usage-logs-cell-link`：结果按钮
  `title="在调用日志中按此结果筛选"`，onclick `openUsageLogs({ service, tokenId, result: 'success' | 'failed' })`；失败原因按钮
  `title="在调用日志中按此失败原因筛选"`，onclick `openUsageLogs({ service, tokenId, result: 'failed', reason: <JSON> })`
  （值双转义）；缺失 Token id 时保持纯文本；端点下钻与样式类名不变。
- 测试：`tests/test_console_token_recent.py` 断言结果按钮计数 3、成功 / 失败行 onclick、原因按钮计数 1 与 tokenId / result / reason
  参数、缺 Token id 时结果保持纯文本，静态源码断言；全量 **Ran 1632 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`
  （31 文件）、`ui_sweep.py` 150/150；Playwright 预览走查（打开 tavily #1 Token 抽屉，点成功结果 → 日志 `tokenId=1`、`result=success`；
  合成失败行点原因 → `tokenId=1`、`result=failed`、`reason=rate_limited`）。
- 资源版本 `?v=console-redesign-89`。

## 107. 第一百零四轮（2026-12-29 晚）：「最近调用」卡 Token 单元格点击下钻调用日志

- 前端：`renderRecentUsage` Token 单元格在行带有效 `token_id` 时改为 `button.usage-logs-cell-link`（`title="在调用日志中按此 Token 筛选"`，
  onclick `openUsageLogs({ service: <exportService>, tokenId })`，沿用卡片服务范围；无名称显示 `#id`，无 `token_id` 保持纯文本 `—`）。
  端点 / 结果 / 失败原因下钻不变。
- 测试：`tests/test_console_recent_usage.py` 断言 Token 按钮计数 1（带 id 行）、`tokenId: 3` onclick、`#7` 回退仍可下钻、无 id 保持
  纯文本、总览 / mysearch 范围保持；全量 **Ran 1632 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、
  `ui_sweep.py` 150/150；Playwright 预览走查（总览卡 Token 单元格点击 → 日志 `service=all`、`token_id` 与 hash 同步）。
- 资源版本 `?v=console-redesign-90`。

## 108. 第一百零五轮（2026-12-29 晚）：接入台 Provider Readiness 卡片链接到控制台工作台

- 前端：`getQuickstartProviderCards` 为每张卡片补充 `target`（Tavily → `tavily`、Exa → `exa`、Firecrawl → `firecrawl`、
  Social / X → `social`）；`renderMySearchQuickstart` 配置页把 `.quickstart-route-card` 由 `<div>` 改为
  `<a href="/#/<target>" title="前往 <label> 工作台">`，点击直达控制台对应工作台；CSS 增补 `display: block`、`color: inherit`、
  `text-decoration: none`、hover 抬升与 `focus-visible` 轮廓。
- 测试：新增 `tests/test_console_quickstart_links.py`（卡片 label→target 映射与字段保留、渲染模板与 CSS 静态断言）；
  `tests/test_provider_disabled.py` 补充每张卡片均有 target；全量 **Ran 1634 tests OK**；`ruff check .`、`node --check`、
  `check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 预览走查（`/mysearch` 配置页卡片均为链接，href 为
  `/#/tavily` 等（预览环境未启用 Exa 时 3 张）；点击 Tavily 卡片进入控制台 Tavily 工作台）。
- 资源版本 `?v=console-redesign-91`。

## 109. 第一百零六轮（2026-12-29 晚）：生产 QA v77（最近调用 / Token 抽屉下钻与接入台卡片链接）

- 生产 QA（`raw/prod_qa_r94.py`，v77）：228 状态 → 0 溢出、0 异常文本、0 pageerror、axe 0 违规（含 settings light/dark）。
  新增断言：Token 抽屉最近调用结果按钮 onclick 含 `tokenId:` / `result:`，点击后 `usageLogsState` 为对应 token 与结果；
  失败原因按钮 onclick 含 `tokenId:` / `result: 'failed'` / `reason:`，点击后状态匹配；最近调用卡结果按钮点击后 service 为卡片
  范围、result 为对应值；Token 按钮 onclick 含 `tokenId: <id>`，点击后 tokenId / service 匹配；`/mysearch` 配置页
  `.quickstart-route-card` 均为 `<a>` 且 href 以 `/#/` 开头、title 含「工作台」。其余沿用 v76。
- 无代码改动；资源版本保持 `?v=console-redesign-91`。

## 110. 窗口最终收尾（2026-12-29 19:29–23:29）

- 本窗口（2026-12-29 19:29–23:29）完成十轮（r97–r105）+ 收尾 docs（r101、r106）：r97 诊断抽屉表单布局修复、r98 调用日志状态行
  窗口统计（成功 / 失败 / p50 / p95）、r99 日志结果单元格下钻、r100 日志服务单元格下钻、r102 最近调用卡结果单元格下钻、r103 Token
  抽屉最近调用结果 / 原因下钻、r104 最近调用卡 Token 单元格下钻、r105 接入台 Provider Readiness 卡片链接到控制台工作台；
  r101 QA v76、r106 QA v77。测试 **Ran 1634 tests OK**，资源版本 `?v=console-redesign-91`，最终生产 revision 见 `raw/deploy-*.md`。

## 111. 第一百零七轮（2026-12-29 晚）：诊断抽屉当前筛选标签高亮与动态明细条数提示

- 后端：`get_diagnostics` 返回补充 `"limit"`（回显请求条数）。
- 前端：`renderDiagnosticDistribution(values, emptyText, options)` 支持 `options.active`，匹配当前筛选的标签加 `is-active` 类与
  `aria-pressed="true"`（其余 `aria-pressed="false"`）；`renderDiagnosticSummary(..., options)` 透传 `outcome` / `q`；
  `renderRequestDiagnostics` 将 `payload.outcome` / `payload.q` 传入两类汇总，并把「明细最多 20 条」改为按
  `payload.limit || 20` 动态显示；CSS `button.tag-button.is-active`（accent 边框 / 加粗）。
- 测试：`tests/test_console_diagnostics.py` 新增 `test_active_filter_chips_and_limit_hint`（激活 / 未激活标签、明细条数随 limit、
  缺省回退 20、无筛选无高亮）与 CSS 断言；`tests/test_proxy_diagnostics.py` 断言返回 `limit`；全量 **Ran 1635 tests OK**；
  `ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 预览走查（选择结果 `error` 后
  对应标签高亮、摘要显示当前 limit；切换显示条数 50 后提示变为「明细最多 50 条」）。
- 资源版本 `?v=console-redesign-92`。

## 112. 第一百零八轮（2026-12-29 晚）：生产 QA v78（诊断激活标签与动态明细条数提示）

- 生产 QA（`raw/prod_qa_r95.py`，v78）：228 状态 → 0 溢出、0 异常文本、0 pageerror、axe 0 违规（含 settings light/dark）。
  新增断言：诊断摘要提示含「明细最多 20 条」，选择显示条数 50 后变为「明细最多 50 条」；点击结果分布标签后所有同名标签带
  `is-active` 且 `aria-pressed="true"`、其余标签 `aria-pressed="false"`。其余沿用 v77。
- 无代码改动；资源版本保持 `?v=console-redesign-92`。

## 113. 窗口最终收尾（2026-12-29 19:29–23:29）

- 本窗口（2026-12-29 19:29–23:29）完成十一轮（r97–r107）+ 收尾 docs（r101、r106、r108）：r97 诊断抽屉表单布局修复、r98 调用日志
  状态行窗口统计（成功 / 失败 / p50 / p95）、r99 日志结果单元格下钻、r100 日志服务单元格下钻、r102 最近调用卡结果单元格下钻、
  r103 Token 抽屉最近调用结果 / 原因下钻、r104 最近调用卡 Token 单元格下钻、r105 接入台 Provider Readiness 卡片链接到控制台
  工作台、r107 诊断抽屉当前筛选标签高亮与动态明细条数提示；r101 QA v76、r106 QA v77、r108 QA v78。测试 **Ran 1635 tests OK**，
  资源版本 `?v=console-redesign-92`，最终生产 revision 见 `raw/deploy-*.md`。

## 114. 第一百零九轮（2026-12-29 深夜）：调用日志按 UTC 日期筛选 + 趋势图日柱子点击下钻

- 后端：`get_usage_logs_page(..., date=None)` 与 `export_usage_logs(..., date=None)` 支持 `YYYY-MM-DD`（UTC 自然日）过滤
  `[00:00, 次日 00:00)` 并覆盖 `hours` / `days` 窗口（非法格式抛 `ValueError`），`reasons` 范围同步限定；两者返回补 `date`。
  `/api/usage/logs` 与 `/api/usage/export.csv` 新增 `date` 参数（`_usage_logs_date_filter` 校验，非法返回 400），日志响应回显
  `date`，导出文件名在按日导出时为 `mysearch-usage-<scope>-<date>-<today>.csv`。
- 前端：`usageLogsState.date`；`openUsageLogs({ date })` / `parseLogsHash` / `buildLogsHash` / `usageLogsQueryString` / 导出链接
  支持 `date`（前端严格校验真实日历日，非法值忽略）；筛选栏下方新增可移除的「日期 YYYY-MM-DD ×」scope chip
  （`clearUsageLogsScope('date')`），重置清空；`renderUsageTrend` 日视图柱子加 `is-clickable` 与
  `onclick="openUsageLogs({ service: <logService>, date: <stamp> })"`（总览 `all`、工作台各自服务、MySearch `mysearch`），
  `handleTrendChartKey` 支持 Enter / 空格触发柱子 onclick，描述文案补充「点击柱子查看当日调用日志」；CSS
  `.trend-col.is-clickable { cursor: pointer; }`。
- 测试：`tests/test_usage_logs_page.py` +2（DB 日过滤 / 端点回显与 400）；`tests/test_usage_export.py` +1 与端点断言；
  `tests/test_console_hash_routing.py` 日期解析 / 构建与 Enter 激活断言；`tests/test_console_usage_logs.py` +1
  （日期 chip / query / 导出 / 移除 / 非法日期忽略）与 reset 断言；`tests/test_console_usage_trend.py` 日柱子 onclick / 可点击类
  与小时视图不可点断言；全量 **Ran 1639 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、
  `ui_sweep.py` 150/150；Playwright 预览走查（点击趋势日柱子 → 日志弹层 `date` chip、请求 `date=YYYY-MM-DD`、导出链接带 date、
  移除 chip 恢复；回车激活柱子；小时视图无 onclick）。
- 资源版本 `?v=console-redesign-93`。

## 115. 第一百一十轮（2026-12-29 深夜）：调用日志按 API Key 筛选（`key_id`）+ Key 抽屉日志直达

- 后端：`get_usage_logs_page(..., key_id=None)` 与 `export_usage_logs(..., key_id=None)` 按 `usage_logs.api_key_id` 精确过滤
  （`reasons` 范围同步计入 `key_id`）；`/api/usage/logs` 与 `/api/usage/export.csv` 新增 `key_id` 参数，日志响应回显 `key_id`。
- 前端：`usageLogsState.keyId`；`openUsageLogs({ keyId })` / `parseLogsHash` / `buildLogsHash` / `usageLogsQueryString` / 导出
  链接支持 `key_id`；筛选栏下方新增可移除的「Key #id ×」scope chip（`clearUsageLogsScope('key')`），重置清空；`openKeyDetail`
  维护动作新增「查看调用日志」（`openUsageLogs({ service, keyId })`）与「查看失败日志」（额外 `result: 'failed'`）。
- 测试：`tests/test_usage_logs_page.py` +2（DB key_id 过滤与 reasons 范围、端点回显）、`tests/test_usage_export.py` +2（DB 与端点
  key_id 过滤）、`tests/test_console_usage_logs.py` +1（Key chip / query / 导出 / 移除）与 reset 断言、
  `tests/test_console_hash_routing.py` key_id 解析 / 构建断言、`tests/test_console_operations.py` Key 抽屉按钮断言；全量
  **Ran 1644 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 预览走查
  （打开 Firecrawl Key 抽屉点「查看调用日志」→ 日志 `service=firecrawl`、`keyId` 与 chip；点「查看失败日志」→ `result=failed`；
  移除 Key chip 恢复）。
- 资源版本 `?v=console-redesign-94`。

## 116. 第一百一十一轮（2026-12-29 深夜）：Key 详情抽屉「最近调用」区块

- 前端：复用 Token 抽屉的最近调用渲染 / 加载逻辑，`renderTokenRecentCalls(payload, id, service, scope)` 与
  `loadTokenRecentCalls(id, service, scope)` 增加 `scope`（`'token'` 默认 / `'key'`）：Key 范围渲染到
  `#key-recent-calls`，请求 `/api/usage/logs?hours=168&service=all&key_id=<id>&sort=newest&page=1&page_size=5`，
  行内端点 / 结果 / 失败原因下钻按钮改用 `keyId`，空态文案为「近 7 天没有该 Key 的调用记录。」；两个抽屉共用同一
  请求代次计数器（单详情抽屉，后开者生效）；`openKeyDetail` 在「代理统计」前新增「最近调用」区块并调用
  `loadTokenRecentCalls(key.id, service, 'key')`。
- 测试：`tests/test_console_token_recent.py` 新增 Key 范围渲染（`keyId` 下钻、不出现 `tokenId`、空态文案）与
  `key_id=` 请求 / 渲染 / 失败态断言，更新源码接线断言；`tests/test_console_operations.py` Key 抽屉断言包含
  `#key-recent-calls` 且以 `[key.id, service, 'key']` 调用加载；全量 **Ran 1644 tests OK**；`ruff check .`、`node --check`、
  `check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 预览走查（Firecrawl Key #4 抽屉最近调用 5 条、端点 / 结果 /
  原因下钻带 `keyId`）。
- 资源版本 `?v=console-redesign-95`。

## 117. 第一百一十二轮（2026-12-29 深夜）：生产 QA v79（覆盖 r109–r111）

- 生产 QA 脚本 `raw/prod_qa_r96.py`（v79，248 状态 0 问题 0 pageerror）：在 v78 基础上新增
  - 趋势图日柱子点击下钻（`usageLogsState.date` / hash / chip / 导出链接）、移除日期 chip、聚焦柱子按 Enter 打开同一日日志、小时视图 0 可点击柱子；
  - 调用日志重置状态断言补充 `keyId: null` 与 `date: ''`；
  - Key 详情抽屉「最近调用」区块（`#key-recent-calls` 行数 ≤5 / 空态文案 / 不出现 `tokenId`）、端点下钻带 `keyId`、
    Key chip（`Key #id ×`）与导出 / hash `key_id`、移除 chip 清除过滤、「查看失败日志」按钮预置 `keyId` + `result=failed`；
  - 资源版本断言更新为 `v=console-redesign-95`。
- 无代码改动；资源版本保持 `?v=console-redesign-95`。

## 118. 第一百一十三轮（2026-12-29 深夜）：调用日志「日期（UTC）」原生日期输入

- 模板：`_usage_logs_modal.html` 筛选行在「时间范围」后新增 `<input type="date" id="usage-logs-date" onchange="applyUsageLogsFilters()">`（label「日期（UTC）」）。
- 前端：`usageLogsState` 初始值补齐 `keyId: null` 与 `date: ''`；`applyUsageLogsFilters` 读取日期输入（仅接受
  `YYYY-MM-DD`，否则清空），写回 `usageLogsState.date` 并调用 `renderUsageLogsScope()` 使日期 chip 与输入联动；
  `openUsageLogs` / `resetUsageLogsFilters` 同步输入值（深链日期回填 / 重置清空）；`clearUsageLogsScope('date')`
  同时清空输入框；选日期后请求 / hash / 导出链接带 `date=YYYY-MM-DD`（覆盖时间范围，后端语义不变）。
- 样式：`.usage-logs-filters input[type="date"]` 设 `color-scheme: light`，`body.theme-dark` 下为 `dark`（原生图标对比度）；
  720px 以下与下拉一致 `min-height: 44px`。
- 测试：`tests/test_console_usage_logs.py` 新增 `test_date_input_filter_apply_and_clear`（深链回填、chip 移除清空输入、
  输入应用后 query / chip / 导出 / hash、清空输入隐藏 chip、重置清空输入）与模板 `type="date"` 断言；全量
  **Ran 1645 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright
  预览走查（填入 2026-11-30 → 请求 / chip / hash / 导出带 date；移除 chip 与清空输入均恢复；重置清空；390px 宽 44px 高无溢出）。
- 资源版本 `?v=console-redesign-96`。

## 119. 第一百一十四轮（2026-12-29 深夜）：命令面板今日 / 昨日日志 + 日期筛选时置灰时间范围

- 前端：新增 `utcDateString(offsetDays)` 辅助；`getCommandPaletteItems` 增加 `action-usage-logs-today`（「打开今日调用日志」，
  hint `UTC <today>`）与 `action-usage-logs-yesterday`（「打开昨日调用日志」，hint `UTC <yesterday>`），执行
  `openUsageLogs({ date })`（控制台与 `/mysearch` 均可用）；`renderUsageLogsScope` 在存在 `date` 时禁用 `#usage-logs-hours`
  并设置 title「已按日期筛选，移除日期后恢复时间范围」，移除日期（chip / 清空输入 / 重置）后恢复。
- 模板：日志弹层描述补充「日期（UTC）」，导出链接 title 改为「按当前筛选条件导出 CSV（排序不参与导出）」。
- 样式：`.usage-logs-filters select:disabled { opacity: 0.55; cursor: not-allowed; }`。
- 测试：`tests/test_console_command_palette.py` FUNCTIONS 增 `utcDateString`，断言今日 / 昨日命令 id、hint 与 `run()` 参数；
  `tests/test_console_usage_logs.py` 日期输入测试断言 hours 下拉禁用 / title / 恢复与清空输入恢复，模板断言导出 title；全量
  **Ran 1645 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 预览走查
  （命令面板搜索今日 / 昨日 → 打开日志带 date chip、hours 置灰 opacity 0.55 与 title、清除后恢复；`/mysearch` 面板同样暴露两条命令）。
- 资源版本 `?v=console-redesign-97`。

## 120. 第一百一十五轮（2026-12-30 凌晨）：日志筛选行布局修复（搜索表单独占一行）

- 问题：加入「日期（UTC）」后 1440 宽弹层筛选行过于拥挤，搜索输入被压到 ~120px，`筛选` / `重置` 按钮文字折成两行。
- 样式：`.usage-logs-search { flex: 1 1 280px; min-width: 260px; }`（放不下时整体换行并占满整行；空间足够时与下拉
  同行且输入框可用宽度 ≥150px）；`.usage-logs-search-row .btn { flex: 0 0 auto; white-space: nowrap; }`（按钮不收缩、
  不折行）。生产数据下 1440 宽为单行（输入 183px、按钮 54×36），预览中失败原因选项较长导致下拉变宽时搜索表单整体
  换到第二行（1062px）；移动端 2 列布局不变。
- 测试：`tests/test_console_usage_logs.py` 模板 / 样式断言补充两条 CSS 规则；全量 **Ran 1645 tests OK**；
  `ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 截图核对桌面浅色 / 深色与 390px。
- 资源版本 `?v=console-redesign-98`。

## 121. 第一百一十六轮（2026-12-30 凌晨）：快捷键 `L` 打开调用日志

- 前端：全局 `keydown` 在 `?` 之后新增 `L` / `l` 处理（无修饰键、非输入控件、`dashboard` 可见且当前没有任何弹层时
  `openUsageLogs()`，控制台与 `/mysearch` 均可用；输入框 / 下拉 / 弹层打开时不触发）。
- 模板：`console.html` 与 `mysearch.html` 快捷键对照表在 `?` 行后新增 `<kbd>L</kbd> 打开调用日志`；README 快捷键说明同步。
- 测试：`tests/test_console_shortcut_help.py` 断言 `L` 分支源码（含 dashboard / 弹层守卫）与两页模板 `<kbd>L</kbd>` +
  打开调用日志；全量 **Ran 1645 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；
  Playwright 预览走查（`L` 打开日志、输入框聚焦时按 `L` 不打开、日志弹层打开时按 `L` 不重置筛选、`/mysearch` 同样可用）。
- 资源版本 `?v=console-redesign-99`。

## 122. 第一百一十七轮（2026-12-30 凌晨）：趋势数据表日期单元格下钻日志

- 前端：`renderUsageTrend` 数据表首列在日视图渲染为
  `<button class="usage-logs-cell-link trend-table-date" title="查看当日调用日志" onclick="openUsageLogs({ service: <logService>, date: <stamp> })">`，
  与柱子点击同一入口（总览 `all`、工作台各自服务、MySearch `mysearch`）；小时视图保持纯文本（无法按小时过滤日志）。
- 测试：`tests/test_console_usage_trend.py` 日视图断言 14 个 `trend-table-date` 按钮与首行完整标记、上期行完整标记，
  小时视图断言无 `trend-table-date`；全量 **Ran 1645 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、
  `ui_sweep.py` 150/150；Playwright 预览走查（总览 / Firecrawl / `/mysearch` 数据表日期点击 → 日志带对应 `date` 与
  服务范围、日期 chip 与 hash；小时视图 0 个按钮）。
- 资源版本 `?v=console-redesign-100`。

## 123. 第一百一十八轮（2026-12-30 凌晨）：生产 QA v80（覆盖 r113–r116）

- 生产 QA 脚本 `raw/prod_qa_r97.py`（v80，261 状态 0 问题 0 pageerror；运行于生产 revision `cff21fb` / 资源版本
  `console-redesign-99`）：在 v79 基础上新增
  - 趋势日柱子点击 / Enter 之后：`palette-date-logs-hints` 断言命令面板今日 / 昨日日志命令 hint 为当前 UTC 日期，
    运行今日命令打开日志带 `date=<today>`、日期输入回填、时间范围下拉禁用 + title「移除日期」；
  - 快捷键 `L` 打开日志（无弹层、无日期过滤、`service=all`），`/mysearch` 页 `L` 打开 `service=mysearch`；
  - 日志弹层日期输入（`#usage-logs-date` type=date）：填入趋势日柱子日期后 state / 输入 / chip / hash / 导出 / 小时下拉
    disabled + title + opacity < 1，清空输入恢复并隐藏 chip；
  - 重置状态断言补充 `dateInput` 为空；
  - 资源版本断言更新为 `v=console-redesign-99`。
- 无代码改动；资源版本保持 `?v=console-redesign-100`（r117 已升）。

## 124. 第一百一十九轮（2026-12-30 凌晨）：请求诊断抽屉「调用日志」直达（不限结果）

- 前端：新增 `openDiagnosticsUsageLogs(service)`（与 `openDiagnosticsFailedLogs` 同构：读取 `#diagnostics-hours`，合法则带
  `hours`，否则省略；不设 `result`，保持全部结果）；`openRequestDiagnostics` 动作区在「失败日志」前新增
  `<button id="diagnostics-all-logs" onclick="openDiagnosticsUsageLogs('<logService>')">调用日志</button>`（总览 `all`、
  工作台各自服务、`/mysearch` 为 `mysearch`）；README 同步。
- 测试：`tests/test_console_diagnostics.py` FUNCTIONS 增 `openDiagnosticsUsageLogs`，断言按钮 id / onclick（tavily / mysearch）、
  调用参数 `{service, hours}` 且无 `result`、不支持的小时省略、空服务回落 `all`；全量 **Ran 1645 tests OK**；`ruff check .`、
  `node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 预览走查（总览 / Firecrawl / `/mysearch`
  诊断抽屉点击「调用日志」→ 日志 `service` / `hours=24` / `result=all`）。
- 资源版本 `?v=console-redesign-101`。

## 125. 第一百二十轮（2026-12-30 凌晨）：生产 QA v81（覆盖 r117 / r119）

- 生产 QA 脚本 `raw/prod_qa_r98.py`（v81，269 状态 0 问题 0 pageerror；运行于生产 revision `fe9a262` / 资源版本
  `console-redesign-101`）：在 v80 基础上新增
  - 诊断抽屉「调用日志」按钮（`#diagnostics-all-logs` onclick `openDiagnosticsUsageLogs('all')`）点击后日志 `service=all`、
    `result=all`、`hours=24`；
  - 趋势数据表日期按钮（`#trend-overview .trend-table-date`，title「查看当日调用日志」）点击后日志 `date=<stamp>`、
    `service=all`、hash 带 `date=`，小时视图 0 个 `trend-table-date`；
  - 资源版本断言更新为 `v=console-redesign-101`。
- 无代码改动；资源版本保持 `?v=console-redesign-101`。

## 126. 窗口最终收尾（2026-12-29 22:45–2026-12-30 02:45）

- 本窗口共十二轮（r109–r120，含 r112 / r118 / r120 三次 QA / 收尾 docs-only 部署），revision 序列：
  `c5a2790` → `a964919` → `a0b86ca` → `8ac2498` → `47cea51` → `43baf23` → `5c04f27` → `cff21fb` → `cafb176` →
  `d201e74` → `fe9a262`（最后功能轮）→ 收尾 docs 提交（本节所在修订，部署记录见 `raw/deploy-*.md`）。
- 交付：调用日志 UTC 日期筛选（后端 `date` + 趋势日柱点击 / Enter 下钻 + 原生日期输入 + 命令面板今日 / 昨日日志 +
  日期筛选置灰时间范围）；API Key 筛选（`key_id` + Key 抽屉日志直达 + Key 抽屉「最近调用」）；日志筛选行布局修复；
  快捷键 `L` 打开日志；趋势数据表日期单元格下钻；诊断抽屉「调用日志」直达。
- 测试：1639 → 1645 tests；资源版本 `console-redesign-93` → `101`；生产 QA v79（248 状态）/ v80（261 状态）/
  v81（269 状态）均 0 问题 0 pageerror；`ui_sweep` 150/150 每轮复跑。
- 生产：部署到 122 `mysearch-stack`（`console-redesign-101`，最终 docs-only 提交见部署记录）；本窗口部署中 r114 遇宿主磁盘 IO 严重争用
  （load 20–40、io 64–90%、docker root 与数据同在 `/mnt/usb1-1` USB 盘），stop 停滞 100s、启动后 `/health` 间歇超时，
  负载回落后自行恢复 200 / 406；其余各轮 stop 1–42 秒。

## 127. 第一百二十一轮（2026-12-30 凌晨）：Token / Key 抽屉「最近调用」汇总行

- 前端：`renderTokenRecentCalls` 在有记录时于列表上方渲染 `.token-recent-summary` 汇总行：读取同一 `/api/usage/logs` 响应的
  `total` / `success_count` / `failed_count` / `p50_ms` / `p95_ms`，输出「近 7 天共 N 次」「成功 A」「失败 B」「p50 X ms」
  「p95 Y ms」（分位为 null / 缺失时省略；无记录或缺失统计时不渲染汇总行）；Token 与 Key 两种 scope 共用。
- 样式：`.token-recent-summary`（flex 换行、12px muted、`b` 用正文色加粗、下边距 8px）。
- 测试：`tests/test_console_token_recent.py` 断言汇总行内容 / 顺序 / 缺失统计与空态不渲染 / Key 范围千分位与 null p95 省略，
  样式与源码接线断言；全量 **Ran 1645 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、
  `ui_sweep.py` 150/150；Playwright 预览走查（Key / Token 抽屉汇总行与 API 统计一致）。
- 资源版本 `?v=console-redesign-102`。

## 128. 第一百二十二轮（2026-12-30 凌晨）：24 小时趋势柱 / 数据表按 UTC 小时下钻（`hour` 过滤）

- 后端：`get_usage_logs_page(..., hour=None)` 与 `export_usage_logs(..., hour=None)` 新增 `hour`（`YYYY-MM-DDTHH` UTC 小时，
  按 `[HH:00, HH+1:00)` 过滤并覆盖 `hours` / `date`，非法抛 ValueError；`reasons` 范围同步限定；响应新增 `hour`）；
  `/api/usage/logs` 与 `/api/usage/export.csv` 新增 `hour` 参数（`_usage_logs_hour_filter` 非法 400，导出文件名
  `mysearch-usage-<scope>-YYYY-MM-DD-HH-<today>.csv`，日志响应回显 `hour`）。
- 前端：`usageLogsState.hour`；`openUsageLogs({ hour })`（与 `date` 互斥，`hour` 优先）/ `parseLogsHash` / `buildLogsHash` /
  `usageLogsQueryString` / 导出链接支持 `hour`；筛选栏下方新增可移除的「小时 YYYY-MM-DDTHH UTC」chip
  （`clearUsageLogsScope('hour')`）；小时筛选时时间范围下拉与日期输入均置灰并给出 title 说明，移除后恢复；重置清空；
  `renderUsageTrend` 小时视图每项新增 `hourKey`（`hour.slice(0, 13)`），柱子与数据表时间单元格均可点击
  `openUsageLogs({ service: logService, hour: hourKey })`（title「查看该小时调用日志」），`handleTrendChartKey` Enter / 空格
  沿用 onclick；小时视图描述补充「点击柱子查看该小时调用日志」。
- 测试：`tests/test_usage_logs_page.py` +2（DB 小时过滤覆盖 date / reasons / 非法、端点回显 / 400）、
  `tests/test_usage_export.py` +1 与端点断言（DB hour 过滤、端点文件名、400）、`tests/test_console_usage_logs.py` +1
  （hour chip / query / hash / 导出 / 置灰 / 清除 / 非法小时 / 与 date 互斥）、`tests/test_console_hash_routing.py`
  hour 解析 / 构建与源码断言、`tests/test_console_usage_trend.py` 小时柱子 / 数据表下钻断言；全量 **Ran 1649 tests OK**；
  `ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 预览走查（见下）。
- 资源版本 `?v=console-redesign-103`。

## 129. 第一百二十三轮（2026-12-30 凌晨）：生产 QA v82（覆盖 r121 / r122）

- 生产 QA 脚本 `raw/prod_qa_r99.py`（v82，277 状态 0 问题 0 pageerror；运行于生产 revision `83723e8` / 资源版本
  `console-redesign-103`）：在 v81 基础上新增
  - Token / Key 抽屉「最近调用」汇总行（有记录时 `#token-recent-calls` / `#key-recent-calls` 出现 `.token-recent-summary`
    且文本匹配 `近 7 天共 N 次`；无记录时不渲染汇总行）；
  - 24 小时趋势视图：24 根柱子全部 `is-clickable`（旧断言「小时视图 0 可点击」更新为 24）且 onclick 带
    `hour: 'YYYY-MM-DDTHH'`；数据表 24 个 `trend-table-date` 按钮 title「查看该小时调用日志」；
  - 点击小时柱子 → 日志 `hour` / `date: ''` / `service: 'all'`、`小时 … UTC` chip、时间范围下拉与日期输入均禁用、hash 与导出带
    `hour=` 且无 `date=`；移除 chip 后恢复；数据表小时单元格下钻同样进入该小时。
- 无代码改动；资源版本保持 `?v=console-redesign-103`。

## 130. 第一百二十四轮（2026-12-30 凌晨）：调用日志耗时下限筛选（`min_ms`）

- 后端：`get_usage_logs_page(..., min_ms=None)` 与 `export_usage_logs(..., min_ms=None)` 新增耗时下限（毫秒）：>0 时只保留
  `latency_ms IS NOT NULL AND latency_ms >= min_ms` 的记录（无耗时记录被排除），`reasons` 范围同步限定；响应新增 `min_ms`
  （0 表示不限）；`/api/usage/logs` 与 `/api/usage/export.csv` 新增 `min_ms` 参数（负数返回 400 `unsupported min_ms`）。
- 前端：`USAGE_LOGS_MIN_MS_OPTIONS = [0, 500, 1000, 3000, 10000]`；`usageLogsState.minMs`；日志弹层筛选行「排序」后新增
  「耗时」下拉 `#usage-logs-min-ms`（全部耗时 / ≥ 500 ms / ≥ 1 秒 / ≥ 3 秒 / ≥ 10 秒）；`applyUsageLogsFilters` /
  `openUsageLogs({ minMs })` / `parseLogsHash` / `buildLogsHash` / `usageLogsQueryString` / 导出链接 / 重置 全联动
  （`min_ms` 仅 >0 写入 query / hash / 导出）；弹层描述补充「耗时下限」。
- 测试：`tests/test_usage_logs_page.py` +2（DB min_ms 排除快 / 无耗时并收窄 reasons、端点回显 / 负数 400 / 0 不限）、
  `tests/test_usage_export.py` +1 与端点断言、`tests/test_console_usage_logs.py` +1（选择 / query / hash / 导出 / 非法回退 /
  重置）与模板选项断言、`tests/test_console_hash_routing.py` min_ms 解析 / 构建断言；全量 **Ran 1653 tests OK**；
  `ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 预览走查（预览库 87 条中
  ≥1 秒 19 条：选择后请求 / chip 无 / hash / 导出 / 状态行 / 行耗时均 ≥1000 ms；重置恢复；`minMs: 3000` 深链回填；负数 400；
  390px 高度 44px 无溢出）。
- 资源版本 `?v=console-redesign-104`。

## 131. 第一百二十五轮（2026-12-30 凌晨）：命令面板「慢调用日志」与「今日失败日志」

- 前端：`getCommandPaletteItems` 在昨日日志后新增 `action-usage-logs-slow`（「打开慢调用日志」，hint「按耗时从慢到快」，
  `openUsageLogs({ sort: 'slowest' })`）与 `action-usage-logs-today-failed`（「打开今日失败日志」，hint `UTC <today>`，
  `openUsageLogs({ date: utcDateString(0), result: 'failed' })`）；控制台与 `/mysearch` 均可用。
- 测试：`tests/test_console_command_palette.py` 断言两条命令 id、hint 与 `run()` 参数；全量 **Ran 1653 tests OK**；
  `ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 预览走查（搜索 / 运行两条命令 →
  日志 `sort=slowest` / `date=<today>&result=failed`、hash 与 chip；`/mysearch` 面板同样暴露）。
- 资源版本 `?v=console-redesign-105`。

## 132. 第一百二十六轮（2026-12-30 凌晨）：生产 QA v83（覆盖 r124 / r125）

- 生产 QA 脚本 `raw/prod_qa_r100.py`（v83，289 状态 0 问题 0 pageerror；运行于生产 revision `db81b38` / 资源版本
  `console-redesign-105`）：在 v82 基础上新增
  - 命令面板「打开慢调用日志」（hint「按耗时从慢到快」→ 日志 `sort=slowest`、下拉 `slowest`、hash `sort=slowest`）与
    「打开今日失败日志」（hint `UTC <today>` → 日志 `date=<today>`、`result=failed`、下拉 `failed`、hash 同时含 `date=` 与
    `result=failed`）；
  - 调用日志耗时下限：`#usage-logs-min-ms` 选项（0 / 500 / 1000 / 3000 / 10000 对应全部耗时 / ≥ 500 ms / ≥ 1 秒 / ≥ 3 秒 /
    ≥ 10 秒），选择 ≥ 1 秒后 state / 下拉 / hash / 导出带 `min_ms=1000`，可见行耗时全部 ≥ 1000 ms；切回全部耗时清除
    `min_ms=`；重置状态断言补充 `minMs: 0` 与 `minMsInput: '0'`；
  - 资源版本断言更新为 `v=console-redesign-105`。
- 无代码改动；资源版本保持 `?v=console-redesign-105`。

## 133. 第一百二十七轮（2026-12-30 凌晨）：请求诊断 Request / Call ID 一键复制

- 前端：`renderDiagnosticRequest` 在展开详情的 `Request <id>` 行与每条运行时调用 `Call <id>` 行后新增「复制」按钮
  （`.diagnostics-copy-id`，`onclick="copyText(<JSON 字符串>, this)"`，title「复制 Request ID」/「复制 Call ID」，沿用
  `copyText` 的「已复制 / 复制失败」按钮反馈）；ID 缺失时不渲染按钮；ID 仍经 `escapeHtml(JSON.stringify(...))` 转义。
- 样式：`.diagnostics-copy-id`（左距 8px、紧凑内边距 2px 8px、11px 字号、垂直居中）。
- 测试：`tests/test_console_diagnostics.py` 断言 Request / Call 复制按钮 onclick、数量与缺失 ID 不渲染，样式断言；
  全量 **Ran 1653 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright
  预览走查（展开全部诊断请求共 38 个复制按钮；点击 Request ID 复制按钮 → 剪贴板内容一致、按钮显示「已复制」）。
- 资源版本 `?v=console-redesign-106`。

## 134. 第一百二十八轮（2026-12-30 凌晨）：24 小时趋势 tooltip 附带 UTC 小时

- 前端：`renderUsageTrend` 小时视图由 `hourKey`（`YYYY-MM-DDTHH`）推导 UTC 显示（`MM-DD HH:00`）；当本地时区显示与 UTC 不同时
  在 `data-tip` 中于本地时间后追加 `（UTC MM-DD HH:00）`，与下钻后日志弹层的小时 chip（UTC）保持一致；本地时区即 UTC 时不重复显示；
  `aria-label` 保持本地时间不变。
- 测试：`tests/test_console_usage_trend.py` 新增 `test_hourly_tooltip_includes_utc_when_local_timezone_differs`（`TZ=Asia/Shanghai`，
  断言 data-tip 含 `（UTC 12-27 05:00）`、aria-label 保持本地 `12-27 13:00`、onclick 使用 UTC hourKey、数据表显示本地时间）；
  全量 **Ran 1654 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 预览走查
  （小时柱 tooltip `12-29 06:00（UTC 12-28 22:00） · 共 2 次 …` 且 UTC 与 onclick hourKey 一致；点击仍下钻该 UTC 小时；日视图 tooltip 不含 UTC）。
- 资源版本 `?v=console-redesign-107`。

## 135. 第一百二十九轮（2026-12-30 凌晨）：调用日志 `/` 聚焦关键字搜索

- 前端：新增 `focusUsageLogsSearch()`（仅当 `getTopOpenOverlayId() === 'usage-logs'` 时聚焦并全选 `usage-logs-q`，输入缺失或上层有其他弹层时返回 false）；
  `keydown` 在 `L` 之后新增 `/` 分支（无修饰键且非可编辑目标），聚焦成功才 `preventDefault`，在输入框内输入 `/` 仍正常输入。
- 快捷键说明：`console.html` 与 `mysearch.html` 的快捷键列表新增 `/`「在调用日志中聚焦关键字搜索」；资源版本 `?v=console-redesign-108`。
- 测试：`tests/test_console_shortcut_help.py` 新增 `test_slash_focuses_usage_logs_search_only_when_logs_on_top`（关闭/顶层/命令面板遮挡/输入缺失四种状态）
  并断言 keydown 接线与两模板行；全量 **Ran 1655 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`、`ui_sweep.py` 150/150；
  Playwright 预览走查（`?` 帮助含 `/` 行；`L` 打开日志后 `/` 聚焦并全选既有值、键入写入输入框、输入框内 `/` 不被拦截；命令面板置顶时 `/` 不抢焦点；`Esc` 依次关闭面板与日志）。

## 136. 第一百三十轮（2026-12-30 凌晨）：生产 QA v84 复扫 r127–r129

- `raw/prod_qa_r101.py` 在 v83 基础上：资源版本断言 `console-redesign-108`；24 小时趋势柱子 `data-tip` 断言含
  `（UTC MM-DD HH:00）` 且与 `onclick` 的 `hourKey` 一致、日视图不含 UTC；快捷键说明含 `/` 行；诊断展开后
  `.diagnostics-copy-id` 按钮存在且标题为「复制 Request ID / 复制 Call ID」；调用日志弹层内 `/` 聚焦 `usage-logs-q`。
- 首轮发现 1 个 `diagnostics-outcome-chip-active` 失败：点击诊断结果 chip 后脚本固定等待 700ms，生产诊断重载偶发超过
  700ms，读到了重载前的旧 DOM（两个摘要区的 chip 都未激活）。改为点击后等待 `#diagnostics-content[aria-busy]` 结束再读取，
  非产品缺陷。
- 复跑结果：**289 状态 0 问题 0 pageerror**（生产 revision `2c25ca4`）。

## 137. 第一百三十一轮（2026-12-30 凌晨）：调用日志空状态「重置筛选」按钮

- 前端：`renderUsageLogs` 无行时渲染 `.usage-logs-empty` 容器（说明文案 + `onclick="resetUsageLogsFilters()"` 的「重置筛选」按钮），
  复用现有 `resetUsageLogsFilters()` 恢复默认筛选；`.usage-logs-empty` 改为纵向 flex 居中并给段落清零外边距。
- 测试：`tests/test_console_usage_logs.py` 空页断言补充 `resetUsageLogsFilters()` 按钮与「重置筛选」文案；全量 **Ran 1655 tests OK**；
  `ruff check .`、`node --check`、`check_sync.sh`（31 文件）、`ui_sweep.py` 150/150；Playwright 预览走查（无匹配筛选出现空状态
  flex 容器与 35px 高按钮，点击后筛选恢复默认、关键字输入清空并重新加载 50 行）。
- 资源版本 `?v=console-redesign-109`。

## 138. 第一百三十二轮（2026-12-30 凌晨）：`/` 快捷键扩展到请求诊断关键字

- 前端：`focusUsageLogsSearch()` 改名为 `focusOverlaySearch()`；按顶层弹层选择目标输入框（`usage-logs` → `usage-logs-q`，
  `detail-drawer` → `diagnostics-q`），Token / Key 抽屉等无 `diagnostics-q` 时返回 false；命令面板、设置弹窗等更高优先级弹层遮挡时不抢焦点。
- 快捷键说明：两模板 `/` 行改为「在调用日志或请求诊断中聚焦关键字搜索」；资源版本 `?v=console-redesign-110`。
- 测试：`tests/test_console_shortcut_help.py` 改为 `test_slash_focuses_overlay_search_only_when_overlay_on_top`（无弹层 / 日志 / 命令面板遮挡 /
  诊断抽屉 / 日志优先于抽屉 / 无关键字输入框六种状态）并更新源码接线与模板文案断言；全量 **Ran 1655 tests OK**；`ruff check .`、
  `node --check`、`check_sync.sh`、`ui_sweep.py` 150/150；Playwright 预览走查（诊断抽屉 `/` 全选 `search` 后输入替换为 `rate`、`Esc` 关闭；
  日志弹层 `/` 仍聚焦全选；`?` 帮助显示新文案）。

## 139. 第一百三十四轮（2026-12-30 凌晨）：请求诊断空结果「清除筛选」按钮

- 前端：`renderRequestDiagnostics` 最近逻辑请求为空时在提示后渲染 `onclick="resetDiagnosticFilters()"` 的「清除筛选」按钮；
  新增 `resetDiagnosticFilters()` 清空 `diagnostics-outcome` 与 `diagnostics-q` 后按当前 `diagnosticsService` 重载诊断；
  CSS 新增 `.diagnostics-clear-filters`（与 `.diagnostics-copy-id` 同款内联小按钮样式）。
- 测试：`tests/test_console_diagnostics.py` 新增 `test_empty_requests_offer_clear_filters_action`（空提示与按钮标记、清空两项筛选并
  以当前 service 重载且不带 `outcome=` / `q=`）；全量 **Ran 1656 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`、
  `ui_sweep.py` 150/150；Playwright 预览走查（无匹配关键字出现空提示与「清除筛选」，点击后两个筛选清空、按钮消失、请求列表恢复）。
- 资源版本 `?v=console-redesign-111`。

## 140. 第一百三十三轮/三十五轮（2026-12-30 凌晨）：生产 QA v85 复扫 r131–r134（受宿主 IO 争用阻塞）

- `raw/prod_qa_r102.py` 在 v84 基础上：资源版本断言 `console-redesign-111`；调用日志空状态断言 `.usage-logs-empty`
  为 flex 容器且含 `onclick="resetUsageLogsFilters()"` 的「重置筛选」按钮，点击后 `q/result/hours` 恢复默认并重新加载行；
  诊断抽屉按 `/` 聚焦 `diagnostics-q`；诊断关键字无匹配时出现 `.diagnostics-clear-filters`「清除筛选」按钮，点击清空
  outcome/q 且按钮消失；快捷键说明断言更新为「在调用日志或请求诊断中聚焦关键字搜索」。
- 脚本修复（均非产品缺陷）：更新 r132 文案断言；点击诊断 chip 后等待 `#diagnostics-content[aria-busy]` 结束替代固定 700ms；
  打开日志后等待 hash 以 `#/logs?` 开头替代固定 600ms；把等待超时提升到 30s 以应对宿主抖动。
- 结果：**未能完成绿色复跑**。2026-12-30 04:50 起生产宿主（192.168.31.122）出现持续 IO 争用：load 27→6、`/health`
  间歇 000（最长 >30s 超时）、`docker stats` 超过 60s 才返回；容器始终 `status=running restarts=0 revision=0d5888f`，
  CPU 0.57% / 内存 0.31%，其它容器与共享 USB 盘为主要负载。QA v85 分别在诊断重载等待、`/mysearch` 趋势卡等待与
  `page.goto` 30s 超时处中断。待宿主恢复后重跑 `raw/prod_qa_r102.py` 确认 297 状态。

## 141. 窗口总结（2026-12-30 02:08–06:08）：r121–r134

- 交付（revision 序列）：r121 `c9675c4` Token / Key 抽屉最近调用汇总行；r122 `83723e8` 调用日志 UTC 小时筛选与小时柱下钻；
  r123 `2f32443` QA v82 docs；r124 `87409ba` 调用日志耗时下限筛选（`min_ms`）；r125 `db81b38` 命令面板慢调用 / 今日失败日志；
  r126 `1053412` QA v83 docs；r127 `ae3f565` 诊断 Request / Call ID 复制按钮；r128 `1ae9880` 小时趋势 tooltip UTC 标注；
  r129 `2c25ca4` 调用日志 `/` 聚焦关键字搜索（r128+r129 合并部署）；r130 `2578ddb` QA v84 docs；r131 `ee7231b` 调用日志
  空状态「重置筛选」；r132 `a9283b0` `/` 扩展到请求诊断关键字；r134 `0d5888f` 请求诊断空结果「清除筛选」；r135 docs
  修正 README 日志深链参数并记录本窗口。
- 测试与 QA：全量测试 1645 → **1656 tests**；资源版本 `console-redesign-101` → `console-redesign-111`；本地每轮 `ruff`、
  `node --check`、`check_sync`、`ui_sweep` 150/150 与 Playwright 预览走查；生产 QA v82 277 / v83 289 / v84 289 状态均
  0 问题 0 pageerror；QA v85（297 状态）因 04:50 起宿主 IO 争用未完成绿色复跑（见 §140）。
- 部署：r121–r132、r134 均推送 main → CI 成功 → 备份 SQLite → 替换容器 → 生产冒烟 → 清理 rollback。多次 `docker stop`
  停滞：r125 ~7 分钟、r127 ~13 分钟、r130 ~15 分钟；04:41 起宿主 load 升至 27 后 `/health` 间歇超时，r134 部署本身
  在争用初期完成（stop 20 秒）。窗口终态生产 revision `0d5888f`（`console-redesign-111`，1656 tests）。

### 140.1 补记（2026-12-30 17:15）：QA v85 重跑通过

- 宿主恢复（load 0.76，`/health` 200 / MCP 406）后重跑 `raw/prod_qa_r102.py`：前两次失败为 QA 脚本自身等待竞态（慢调用日志
  等待 `sort=slowest` hash 与行渲染；趋势日柱下钻等待 `date=` 进入 hash 与导出链接），改为 `wait_for_function` 后
  **297 状态 0 问题 0 pageerror**（生产 revision `ca177c3`，`console-redesign-111`）。

## 142. 第一百三十八轮（2026-12-30 傍晚）：趋势摘要平均 + 总览今日卡片下钻

- 趋势摘要：`renderUsageTrend` 摘要行新增「平均 X 次/日」（小时视图为「次/小时」），`Math.round((totals / windowSize) * 10) / 10`，
  与合计 / 环比 / 成功率 / 失败 / 峰值并列。
- 总览全局摘要条：`renderGlobalSummary` 的「今日调用」与「今日成功率」从静态 `div` 改为 `button.summary-box.summary-box-action`；
  今日调用点击 `openUsageLogs({ service: 'all', date: utcDateString(0) })`；今日成功率在今日有失败时打开今日失败日志
  （`result: 'failed'`），否则打开今日全部日志；CSS 增加 hover 边框与 focus-visible 轮廓。
- 测试：`tests/test_console_usage_trend.py` 增加日 / 小时平均值断言；`tests/test_console_global_summary.py` 增加两张按钮卡片
  onclick / title 与无失败时不带 `result: 'failed'` 断言；全量 **Ran 1656 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`、
  `ui_sweep.py` 150/150；Playwright 预览走查（摘要 `平均 13 次/日`；两张按钮卡片点击打开今日日期日志，成功率卡片在有失败时带 failed）。
- 资源版本 `?v=console-redesign-112`。

## 143. 第一百三十九轮（2026-12-30 傍晚）：调用日志月份筛选（`month=`）与本月卡片下钻

- 后端：`get_usage_logs_page` / `export_usage_logs` 新增 `month=YYYY-MM`（UTC 自然月 `[月初 00:00, 次月月初 00:00)`，覆盖
  hours / days，优先级 hour > date > month，非法格式抛 ValueError；reasons 范围同步限定；返回 `month` 字段）。
  `/api/usage/logs` 与 `/api/usage/export.csv` 新增 `month`（`_usage_logs_month_filter` 非法 400 `unsupported month`；导出文件名
  `mysearch-usage-<scope>-YYYY-MM-<today>.csv`）。
- 前端：`utcMonthString()`；`usageLogsState.month`；`openUsageLogs({ month })` 校验 `YYYY-MM` 且 hour/date 优先；
  hash / query / 导出链接带 `month=`；「月份 YYYY-MM UTC」可移除 chip（`clearUsageLogsScope('month')`），月份筛选时时间范围与
  日期输入均置灰并说明原因；重置清空 month；命令面板新增 `action-usage-logs-month`「打开本月调用日志」；总览「本月调用」
  与 Exa / 默认 provider 概览「本月代理调用」卡片改为按钮（`summary-box-action` / `stat-box-action`）下钻本月日志。
- 测试：`tests/test_usage_logs_page.py` 新增 DB 月边界与优先级测试、端点 `month=` / 400 测试；`tests/test_usage_export.py`
  新增导出月测试与端点断言；`tests/test_console_usage_logs.py` 新增 `test_month_scope_chip_query_hash_and_export`；hash 路由、
  全局摘要测试补 month 断言；全量 **Ran 1660 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`、`ui_sweep.py` 150/150；
  Playwright 预览走查（总览 / Tavily 本月卡片、月份 chip 与置灰、清除恢复、命令面板、`#/logs?month=` 深链）。
- 资源版本 `?v=console-redesign-113`。

## 144. 第一百四十轮（2026-12-30 傍晚）：生产 QA v86 复扫 r138–r139

- `raw/prod_qa_r103.py` 在 v85 基础上：资源版本断言 `console-redesign-113`；趋势日 / 小时摘要断言含「平均 … 次/日 /
  次/小时」；总览全局摘要条断言 3 张 `summary-box-action` 按钮（今日调用 / 今日成功率 / 本月调用）且本月卡 onclick 含
  `month: utcMonthString()`；命令面板搜索「本月」命中「打开本月调用日志」且 hint 含 UTC；调用日志重置状态补 `month: ""`；
  新增 `openUsageLogs({ month: utcMonthString() })` 状态断言（chip「月份 YYYY-MM UTC」、hash / 导出链接带 `month=`、
  时间范围与日期输入置灰且 title 提示「移除月份」）与清除后恢复。
- 结果：**301 状态 0 问题 0 pageerror**（生产 revision `198d333`，`console-redesign-113`）。

## 145. 第一百四十一轮（2026-12-30 傍晚）：Provider 概览「今日代理调用」卡片下钻

- 前端：`renderOverview` 三个分支（Exa、Tavily 上游模式、默认本地额度模式）的「今日代理调用」卡片从 `div.stat-box`
  改为 `button.stat-box.stat-box-action`（Exa 保留 `stat-box-primary`），点击 `openUsageLogs({ service, date: utcDateString(0) })`，
  title「查看今日（UTC）代理调用日志」；与 r139 的「本月代理调用」按钮卡片成对。
- 测试：新增 `tests/test_console_provider_overview.py`（stub `renderUsageTrend` 等，断言 Exa / Firecrawl 默认 / Tavily 上游三套
  卡片的今日与本月按钮 onclick / title）；全量 **Ran 1661 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`、
  `ui_sweep.py` 150/150；Playwright 预览走查（Firecrawl / Tavily 今日卡片点击打开对应 service + 今日日期日志）。
- 资源版本 `?v=console-redesign-114`。

## 146. 第一百四十二轮（2026-12-30 傍晚）：诊断无筛选空状态不显示「清除筛选」

- 前端：`renderRequestDiagnostics` 区分无筛选与有筛选空状态——`payload.outcome || payload.q` 为空时显示「当前范围暂无记录。」
  且不渲染「清除筛选」按钮；有筛选时保留「当前筛选暂无记录。清除筛选」。修复 QA v87 发现的问题：当窗口内本就没有
  诊断记录时，空状态误显示无意义的「清除筛选」按钮。
- 测试：`tests/test_console_diagnostics.py` 增加无筛选空状态文案与不渲染 `diagnostics-clear-filters` 断言；全量
  **Ran 1661 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`、`ui_sweep.py` 150/150。
- 资源版本 `?v=console-redesign-115`。

## 147. 第一百四十三轮（2026-12-30 晚）：生产 QA v87 复扫 r141–r142

- `raw/prod_qa_r104.py` 在 v86 基础上：资源版本断言 `console-redesign-115`；console_views 循环中对 Tavily / Firecrawl 概览断言
  `#overview-<service> .stat-box-action[title="查看今日（UTC）代理调用日志"]` 为按钮且 onclick 含 `service` 与
  `date: utcDateString(0)`；小时趋势与诊断复制按钮断言在窗口内无数据时兼容空状态（小时显示「暂无调用记录」、诊断无请求时跳过
  复制按钮计数）。
- 过程中发现并修复一个真实小缺陷（r142 `ca75328`）：诊断窗口无请求且无筛选时仍显示「清除筛选」按钮；修复后无筛选空状态
  显示「当前范围暂无记录。」且不渲染按钮。
- 结果：**289 状态 0 问题 0 pageerror**（生产 revision `ca75328`，`console-redesign-115`；因生产近 24 小时无调用，小时柱
  下钻与诊断复制按钮分支按空状态跳过）。

## 148. 窗口总结（2026-12-30 17:06–21:06）：r136–r142

- 交付（revision 序列）：r136 `6ac2e04` QA v85 重跑通过文档；r137 `1f396bd` 修复 CI 依赖漂移（anyio 4.17.0 使 MCP 生命周期
  / 原生任务取消测试超时，两份 requirements 钉 `anyio>=4.5,<4.17`，容器 anyio=4.16.0）；r138 `aed1c08` 趋势摘要平均（次/日 /
  次/小时）+ 总览「今日调用」「今日成功率」按钮卡片下钻；r139 `198d333` 调用日志 / 导出 UTC 自然月筛选 `month=YYYY-MM`、
  月份 chip 与置灰、命令面板「打开本月调用日志」、总览与 provider「本月」卡片下钻；r140 `6d41cfc` QA v86 文档；r141 `2f09ddd`
  provider 概览「今日代理调用」按钮卡片（Exa / Tavily 上游 / 默认三套布局）；r142 `ca75328` 诊断无筛选空状态隐藏「清除筛选」；
  r143 docs 记录 QA v87 与本窗口总结。
- 测试与 QA：全量测试 1656 → **1661 tests**；资源版本 `console-redesign-111` → `console-redesign-115`；本地每轮 `ruff`、
  `node --check`、`check_sync`、`ui_sweep` 150/150 与 Playwright 预览走查；生产 QA v85 297 状态（17:15 宿主恢复后通过）、
  v86 301 状态、v87 289 状态均 0 问题 0 pageerror。
- 部署：每轮推送 main → CI 成功 → 备份 SQLite → 替换容器 → 生产冒烟 → 清理 rollback。stop 停滞：r137 ~4m17s、r139 ~12m35s，
  其余 2s–2m09s；r137 曾遇 CI 因 anyio 4.17 依赖漂移失败（本地精确复现并钉版本解决）。窗口终态运行时 `ca75328`
  （`console-redesign-115`，1661 tests），r143 docs-only 部署。

## 149. 第一百四十四轮（2026-12-30 晚）：调用日志 UTC 日期范围（`date_to`）

- 后端：`get_usage_logs_page` / `export_usage_logs` 新增 `date_to=YYYY-MM-DD`（可选结束日，须与 `date` 同时提供且不早于 `date`，
  否则 ValueError；与 `date` 组成闭区间 `[date 00:00, date_to 次日 00:00)`；hour 优先并清空 date/date_to；返回 `date_to`）。
  `/api/usage/logs` 与 `/api/usage/export.csv` 新增 `date_to`（`_usage_logs_date_to_filter` 非法 400 `unsupported date_to`；
  `date_to` 无 `date` 或早于 `date` 返回 400 `unsupported date range`；导出文件名 `mysearch-usage-<scope>-<起>_<止>-<today>.csv`）。
- 前端：`_usage_logs_modal.html` 新增「结束日期（UTC）」`#usage-logs-date-to`；`usageLogsState.dateTo`；`openUsageLogs({ dateTo })`
  仅在 `date` 有效且 `dateTo >= date` 时生效；`applyUsageLogsFilters` 读取并校验顺序（早于起始或缺少起始时清空结束输入）；
  chip 显示「日期 起 ~ 止 UTC」并可一次清除两个输入；hash / query / 导出链接带 `date_to=`；重置清空 dateTo；日期范围生效时
  时间范围下拉置灰，日期两个输入保持可用（hour / month 生效时两者均置灰）。
- 测试：`tests/test_usage_logs_page.py` 新增 DB 闭区间 / 顺序 / 缺失 date / 非法格式与端点 400 测试；`tests/test_usage_export.py`
  新增导出范围与端点文件名 / 400 测试；`tests/test_console_usage_logs.py` 新增 `test_date_range_chip_query_hash_and_export`；
  hash 路由测试补 `date_to` 解析 / 构建；全量 **Ran 1665 tests OK**；`ruff check .`、`node --check`、`check_sync.sh`、
  `ui_sweep.py` 150/150；Playwright 预览走查（UI 填起止日期、chip / 置灰 / hash / 导出、清除、倒序清空结束输入、深链还原）。
- 资源版本 `?v=console-redesign-116`。

## 150. 第一百四十五轮（2026-12-30 晚）：调用日志状态行补成功率

- 前端：`loadUsageLogs` 状态行在 success_count / failed_count 均为有限数且 total > 0 时追加「成功率 X%」
  （`Math.round(success_count / total * 100)`），位于成功 / 失败计数之前：
  `共 N 条记录 · 成功率 X% · 成功 A · 失败 B · p50 … · p95 …。`；无记录时仍为「当前筛选没有记录。」。
- 测试：`tests/test_console_usage_logs.py` 状态行两处断言更新；全量 **Ran 1665 tests OK**；`ruff check .`、`node --check`、
  `check_sync.sh`、`ui_sweep.py` 150/150；Playwright 预览走查（`共 76 条记录 · 成功率 88% · 成功 67 · 失败 9 · …`）。
- 资源版本 `?v=console-redesign-117`。

## 151. 第一百四十六轮（2026-12-30 晚）：生产 QA v88 复扫 r144–r145

- `raw/prod_qa_r105.py` 在 v87 基础上：资源版本断言 `console-redesign-117`；状态行正则加入「成功率 \d+%」；日期输入区新增
  范围断言（填起始 + 结束日期 → `date_to` 进入 hash / 导出、chip「日期 起 ~ 止 UTC」、时间范围置灰、两个日期输入保持可用；
  清除后两个输入清空并恢复时间范围；结束早于起始时清空结束输入）。
- 结果：**293 状态 0 问题 0 pageerror**（生产 revision `84df08a`，`console-redesign-117`）。

## 152. 第一百四十七轮（2026-12-30 深夜）：请求诊断深链（`#/diagnostics`）与复制链接

- hash 路由新增 `#/diagnostics?service=&hours=&outcome=&q=&limit=`（仅写非默认项；非法值忽略回退默认）。
  `parseDiagnosticsHash` / `buildDiagnosticsHash` / `syncDiagnosticsHash` / `clearDiagnosticsHash`；
  `applyHash`、`applyInitialLogsHash`、`initWorkspaceHash`、`syncQuickstartHash` 识别诊断深链。
- `openRequestDiagnostics(options)` 支持 `service / hours / outcome / q / limit`：从深链、浏览器前进后退或
  hash 变化打开时回填表单并加载对应筛选；`loadRequestDiagnostics` 成功后同步 hash（首次从工作台打开 push
  一条历史，筛选变更 replace）；关闭抽屉、后退或切到工作台链接时关闭抽屉并恢复工作台 / 分区 hash
  （`/mysearch` 恢复 `#/<tab>`）。
- 抽屉动作区新增「复制链接」按钮（`copyDiagnosticsLink`），复制当前诊断深链。
- 详情抽屉 `openDetailDrawer({kind})` 标记抽屉类型，`closeDetailDrawer` 仅在诊断抽屉关闭时清理诊断 hash。
- 资源版本 `console-redesign-118`；新增/更新诊断与 hash 路由测试；预览冒烟 `/tmp/win3/preview_r147.py` 全通过。

## 153. 第一百四十八轮（2026-12-30 深夜）：调用日志行内详情展开

- 调用日志每行时间单元格改为按钮（`#usage-log-toggle-<id>`，`aria-expanded` / `aria-controls`，带 ▸ 指示），
  点击通过 `toggleUsageLogDetail(id)` 展开 / 收起紧随其后的详情行（`#usage-log-detail-<id>`，初始 `hidden`）。
- 详情行（`colspan=7`）展示完整字段：日志 ID、UTC 时间、服务、端点、结果、耗时、上游状态、失败原因、
  Token（名称 + `#id`）；所有字段转义，缺失显示 `—`。移动端详情行改为块布局、网格单列。
- 资源版本 `console-redesign-119`；新增 `toggleUsageLogDetail` 行为测试、详情行字段 / 可访问性断言与 CSS 断言。

## 154. 第一百四十九轮（2026-12-30 深夜）：`month_failed` 统计修复与本月卡片失败数

- 根因：`get_token_usage_stats` 与 `get_usage_stats` 未返回 `month_failed`，而前端 Token 活跃度、运行摘要「本月 N」、
  Token 抽屉「本月成功 / 失败」与「本月总调用」都按 `month_success + month_failed` 计算，失败记录被静默漏计
  （`undefined` 当 0）；`build_mysearch_dashboard` 概览也缺少 `month_failed`。
- 修复：`get_usage_stats` 补 `month_failed` 计数；`get_token_usage_stats` SQL 增加
  `SUM(CASE WHEN success = 0 AND created_at >= ? THEN 1 ELSE 0 END) AS month_failed`（同步 CASE 参数顺序、空值字典与行映射）；
  `build_mysearch_dashboard` 概览聚合 `month_failed`。
- 前端：Exa 与默认工作台「本月代理调用」提示改为「成功 X / 失败 Y」。
- 测试：`test_proxy_usage_stats_batch` 新增 `month_failed` 单条 / 批量一致性断言并更新零值字典；
  `test_console_provider_overview` 断言本月失败提示；预览冒烟 `/tmp/win3/preview_r149.py` 验证概览提示、Token 行
  「本月 63」与抽屉「本月成功 58 · 失败 5 · 本月总调用 63」。资源版本 `console-redesign-120`。

## 155. 第一百五十轮（2026-12-31 凌晨）：概览卡片一致性（Exa 成功率下钻 + Tavily upstream 本月卡片）

- Exa 概览「今日成功率」卡片改为 `stat-box-action` 按钮：今日存在失败时打开今日（UTC）失败日志
  （`result=failed`），无失败时打开今日调用日志；标题随状态切换。
- Tavily upstream 分支补齐「本月代理调用」卡片（此前只有今日卡片），点击打开本月调用日志，提示展示
  「成功 X / 失败 Y」，与 Exa / 默认分支一致。
- 测试：`test_console_provider_overview` 断言 Exa 成功率卡片失败 / 无失败两种下钻、3 个 action 卡片，
  以及 Tavily upstream 本月卡片与提示、2 个 action 卡片。资源版本 `console-redesign-121`。

## 156. 第一百五十一轮（2026-12-31 凌晨）：全局摘要本月卡片补成功 / 失败数

- 全局摘要「本月调用」卡片提示由固定说明改为 `成功 X · 失败 Y`（汇总各工作台 `overview.month_success` /
  `month_failed`），原「不含上游后台自己的历史请求总量」说明移入卡片 `title`。
- 测试：`test_console_global_summary` 断言本月成功 / 失败汇总与 title；资源版本 `console-redesign-122`。
- 同轮修复生产 QA v89 发现的移动端问题：`.usage-logs-table tr.usage-logs-detail-row { display: block; }`
  覆盖了 `hidden` 属性的 UA 样式，导致 390px 下收起的详情行仍可见；补
  `.usage-logs-table tr.usage-logs-detail-row[hidden] { display: none; }`（720px 块内）并加 CSS 断言，
  预览冒烟验证 390px 展开 / 收起 `display: none`。


## 157. 第一百五十二轮（2026-12-31 凌晨）：生产 QA v89（覆盖 r147–r149）

- `raw/prod_qa_r106.py`：资源版本 `console-redesign-120`；新增诊断深链（直开 `#/diagnostics?...` 回填表单 / hash /
  关闭恢复工作区）、调用日志行内详情展开 / 收起、工作台概览「本月代理调用」成功 / 失败提示断言。
- 结果：305 状态，0 pageerror；2 条 issue 均为 390px 下调用日志详情行收起后仍可见（`usage-logs-detail-close`），
  已在 r151 修复（见 §156），待 QA v90 复验。

## 158. 第一百五十三轮（2026-12-31 凌晨）：调用日志行详情展示 API Key 并支持下钻

- `get_recent_usage_logs` 与 `get_usage_logs_page` 行查询补 `u.api_key_id`，行字典新增 `key_id`（与已有
  `key_id` 过滤、hash、导出参数同名，不含凭证）。
- 调用日志行内详情新增「API Key」项：有 `key_id` 时渲染为 `#id` 下钻按钮
  （`drillUsageLogsScope('key', id)`），否则 `—`；`drillUsageLogsScope` 支持 `key` 分支写入
  `usageLogsState.keyId`（非法 / 非正数忽略），沿用既有 Key 筛选 chip、hash 与导出。
- 测试：`test_usage_logs_page` 行字段集合加入 `key_id` 并断言按 Key 过滤行返回 `key_id=11`；
  `test_console_usage_logs` 断言详情 API Key 下钻按钮 / 无 Key 行省略，以及 `key` 下钻写入 scope / 导出并忽略非法 id。
  资源版本 `console-redesign-123`。

## 159. 第一百五十四轮（2026-12-31 凌晨）：调用日志详情「复制摘要」

- 调用日志行内详情底部新增「复制摘要」按钮（`copyText(...)`，复用现有复制反馈）：摘要格式
  `#id · UTC 时间 · 服务 · 端点 · 结果 · 耗时 · [HTTP 状态] · [失败原因] · [token=名称#id] · [key=#id]`
  （空字段省略），由当前行字段拼装并整体转义后写入 `onclick`。
- 测试：`test_console_usage_logs` 断言复制按钮存在与完整摘要字符串；CSS 断言 `.usage-logs-detail-actions`。
  资源版本 `console-redesign-124`。

## 160. 第一百五十五轮（2026-12-31 凌晨）：生产 QA v91（覆盖 r153）

- `raw/prod_qa_r108.py`：资源版本 `console-redesign-123`，在 `21203e7`（r153）上复扫。
- 结果：**305 状态 0 问题 0 pageerror**（诊断深链、日志行内详情展开 / 收起、详情字段、移动端隐藏、
  工作台本月提示、全局摘要本月提示全部通过）。

## 161. 第一百五十六轮（2026-12-31 凌晨）：生产 QA v92（覆盖 r154）

- `raw/prod_qa_r109.py`：资源版本 `console-redesign-124`，新增调用日志详情「复制摘要」按钮
  （`usage-logs-detail-copy`、文本 `复制摘要`、`onclick` 含 `copyText(`）断言，在 `c0e6cd7`（r154）上复扫。
- 结果：**305 状态 0 问题 0 pageerror**。

## 162. 窗口总结（2026-12-30 21:46–2026-12-31 01:46）：r144–r154

- 交付序列（均已提交 main、推送、CI 成功并部署 122 `mysearch-stack:latest`）：
  - r144 `77ff5d0` 调用日志 UTC 日期范围 `date_to`（DB / 导出 / API / UI 输入与 chip / hash / 倒序清空）。
  - r145 `84df08a` 调用日志状态行补成功率（`成功率 X%`），资源 117。
  - r146 `e3b5679` docs：QA v88（293 状态）。
  - r147 `c7a3e84` 请求诊断深链 `#/diagnostics?service=&hours=&outcome=&q=&limit=` + 抽屉「复制链接」，
    表单回填、hash 同步（打开 push / 筛选 replace）、关闭与后退恢复工作台 / 分区 hash；资源 118。
  - r148 `6221afa` 调用日志行内详情展开（时间按钮 `aria-expanded` / `aria-controls` + 详情行 + 移动端块布局），资源 119。
  - r149 `15ef8f2` `month_failed` 统计修复（`get_usage_stats` / `get_token_usage_stats` / `build_mysearch_dashboard`）
    与工作台本月卡片「成功 / 失败」提示；资源 120。
  - r150 `5da8e4e` Exa「今日成功率」失败时下钻今日失败日志；Tavily upstream 补「本月代理调用」卡片；资源 121。
  - r151 `b66b32e` 全局摘要本月卡片提示成功 / 失败（说明移入 title）；修复 QA v89 发现的 390px 下日志详情行
    收起仍可见（`[hidden]` 被 `display:block` 覆盖）；资源 122。
  - r152 docs：QA v89（`raw/prod_qa_r106.py`，305 状态，发现移动端详情行 hidden 2 条并修复）。
  - r153 `21203e7` 调用日志行补 `key_id`（`api_key_id`），行内详情显示 API Key 并支持 `drillUsageLogsScope('key', id)`
    下钻（scope chip / hash / 导出）；资源 123。
  - r154 `c0e6cd7` 调用日志行内详情「复制摘要」（`copyText`，单行摘要含 id / UTC / 服务 / 端点 / 结果 / 耗时 /
    HTTP / 失败原因 / token / key）；资源 124。
- 生产 QA：v88 293 状态 0 问题；v89 305 状态 2 问题（移动端详情行 hidden，已修）；v90 / v91 / v92 各 305 状态
  0 问题 0 pageerror。生产冒烟 `/tmp/prod_smoke_r147.py`、`r148`、`r149`、`r150`、`r151`、`r153`、`r155` 全部通过。
- 测试：本地全量 unittest 1672 项（其中 2 项为本地 venv `mcp 1.26.0` 旧依赖导致的 `test_mcp_maintenance_limits`
  既存错误，CI 按 `mcp[cli]==1.30.0` 安装并通过）；每轮 ruff 通过；预览冒烟 `/tmp/win3/preview_r147.py` …
  `preview_r155.py` 通过。最终生产 revision 为本 docs 提交（运行时与 `c0e6cd7` 一致，`console-redesign-124`）。

## 163. 第一百五十七轮（2026-12-31 凌晨）：调用日志行详情 Token 可下钻

- 行内详情「Token」项由纯文本改为下钻按钮（有 `token_id` 时 `drillUsageLogsScope('token', id)`，
  名称 + `#id` 文案不变；无 Token 仍显示 `—`），与主行 Token 单元格及 API Key 下钻一致。
- 测试：`test_console_usage_logs` 断言详情 Token 下钻与主行 / 详情合计 4 处 token 下钻、主行单元格按钮数更新为 11。
  资源版本 `console-redesign-125`。

## 164. 第一百五十八轮（2026-12-31 凌晨）：CSV 导出补 `key_id` 列

- `export_usage_logs` 行查询补 `u.api_key_id`，行字典新增 `key_id`；`/api/usage/export.csv` 表头与每行在
  `token_name` 后追加 `key_id` 列（空值留空，不含凭证；筛选参数 `key_id` 此前已存在）。
- 测试：`test_usage_export` 断言数据库导出行 `key_id`、CSV 表头 11 列、`key_id=11` 过滤导出 `key_id` 列值、
  种子行 `api_key_id=5` 导出 `5` 与缺失为空。后端变更，资源版本保持 `console-redesign-125`。

## 165. 第一百五十九轮（2026-12-31 凌晨）：`D` 快捷键打开请求诊断

- 键盘监听新增 `D` / `d` 分支：与 `L` 相同守卫（dashboard 可见、无任何弹层、非输入目标、无修饰键），
  触发 `openRequestDiagnostics()`；`?` 快捷键说明两张页面模板在 `L` 行后新增「`D` 打开请求诊断」。
- 测试：`test_console_shortcut_help` 断言键盘分支字符串与两模板 `<kbd>D</kbd>` / 打开请求诊断；资源版本
  `console-redesign-126`。

## 166. 第一百六十轮（2026-12-31 凌晨）：调用日志分页「首页 / 末页」

- `renderUsageLogs` 记录 `usageLogsPages`（模块变量），新增 `jumpUsageLogsPage('first' | 'last')`：
  `first` 跳第 1 页、`last` 跳当前总页数（非法值忽略）并调用 `loadUsageLogs()`；底栏在上一页 / 下一页两侧
  新增「首页」「末页」按钮，首尾页时对应按钮禁用；`.usage-logs-pager` 增加 `flex-wrap: wrap` 防止窄屏溢出。
- 测试：`test_console_usage_logs` 新增 `test_jump_usage_logs_page_first_and_last`，并断言首页 / 末页按钮的禁用状态
  与模板标记；资源版本 `console-redesign-127`。

## 167. 第一百六十一轮（2026-12-31 凌晨）：趋势数据表新增「成功率」列

- `renderUsageTrend` 数据表在「合计」与「上期」之间新增「成功率」列（`success / total` 四舍五入百分比，无样本显示 `—`），
  日视图与 24 小时视图共用；表头无上期时 5 列、有上期时 6 列。
- 测试：`test_console_usage_trend` 更新日 / 小时 / 上期行断言并新增空样本 `—` 断言与列数断言；资源版本
  `console-redesign-128`。

## 168. 第一百六十二轮（2026-12-31 凌晨）：请求诊断 Provider 范围选择器

- 诊断抽屉新增「Provider 范围」下拉（`#diagnostics-service`）：全部 provider（`mysearch`，后端映射全部）/ Tavily /
  Firecrawl / Exa / Social / X；`applyDiagnosticService` 同步下拉、标题（`diagnosticsTitleFor`，总览 + 全部时保持
  「全站请求诊断」）并调用 `loadRequestDiagnostics`（hash 随 `diagnosticsService` 替换）。
- 表单各控件 onchange / 回车与刷新按钮改为读取 `diagnosticsService`，避免切换 Provider 后改其他筛选被旧服务覆盖；
  `.drawer-form-grid` 改为 2 列（4 个下拉 2×2 + 关键字跨行）。
- 「调用日志」/「失败日志」按钮改为无参 onclick，点击时用 `diagnosticsLogScope()` 计算当前范围（总览全部 → `all`；
  `/mysearch` 全部 → `mysearch`；其他 Provider → 对应服务），显式传参调用保持兼容。
- 测试：`test_console_diagnostics` 新增 `test_service_selector_updates_title_hash_and_log_scope`，更新动作区 / 表单 / CSS
  断言；资源版本 `console-redesign-129`。

## 169. 第一百六十三轮（2026-12-31 凌晨）：调用日志「失败优先」排序

- 后端 `USAGE_LOGS_SORT_VALUES` 新增 `"failed"`，`get_usage_logs_page` 排序分支为
  `ORDER BY (u.success = 0) DESC, u.id DESC`（失败记录在前，组内最新在前）；导出不参与排序。
- 前端排序下拉新增「失败优先」（`value="failed"`）；`parseLogsHash` / `buildLogsHash` / `openUsageLogs` 接受并保留
  `sort=failed`。
- 测试：`test_usage_logs_page` 新增 `test_failed_sort_puts_failures_first_newest_first`；`test_console_hash_routing`
  断言解析 / 构建 `sort=failed`；`test_console_usage_logs` 新增 `test_failed_sort_option_round_trips`；资源版本
  `console-redesign-130`。

## 170. 第一百六十四轮（2026-12-31 凌晨）：诊断有结果时的「清除筛选」入口

- `renderRequestDiagnostics`：存在结果 / 关键字筛选且最近逻辑请求非空时，顶部说明行追加「清除筛选」按钮
  （`diagnostics-clear-filters`，`resetDiagnosticFilters()`）；空结果筛选状态继续由空状态提示按钮承担，
  同一视图只出现一个清除按钮；无筛选时不显示。
- 测试：`test_console_diagnostics` 新增 `test_active_filters_offer_clear_action_with_results`；资源版本
  `console-redesign-131`。

## 171. 第一百六十五轮（2026-12-31 凌晨）：Token 列表与详情展示成功率

- 新增 `formatSuccessRate(success, failed)`：无样本返回空串，否则四舍五入百分比；`renderTokenSummary` 在今日 / 本月调用数后
  追加 `· 成功率 X%`（仅当该周期有样本时），小时行不变；`openTokenDetail` 抽屉「今日成功」「本月成功」指标提示在失败数后
  追加 `· 成功率 X%`（同样仅在对应周期有样本时）。
- 测试：新增 `tests/test_console_token_summary.py` 覆盖空样本、部分样本、四舍五入与摘要渲染；资源版本
  `console-redesign-132`。

## 172. 第一百六十六轮（2026-12-31 凌晨）：API Key 列表与详情展示成功率

- `renderKeyUsageSummary` 复用 `formatSuccessRate(key.total_used, key.total_failed)`，在成功 / 失败计数旁追加
  「成功率 X%」（无样本不显示）；`openKeyDetail` 的「成功调用」指标提示追加 `· 成功率 X%`，「代理统计」网格新增
  「成功率」卡片（无样本显示 `—`，网格凑成 2×2）。
- 测试：`test_console_operations` 新增 `test_key_usage_summary_rate_and_drawer_metric_hint` 并断言 Key 行成功率；
  `COMMON_FUNCTIONS` 纳入 `formatSuccessRate`；资源版本 `console-redesign-133`。

## 173. 第一百六十七轮（2026-12-31 凌晨）：命令面板新增「失败优先日志」与「本月失败日志」

- 命令面板动作组新增 `action-usage-logs-failed-first`（标签「打开失败优先日志」，提示「失败记录在前，组内最新在前」，
  执行 `openUsageLogs({ sort: 'failed' })`）与 `action-usage-logs-month-failed`（标签「打开本月失败日志」，
  hint 为 `UTC YYYY-MM`，执行 `openUsageLogs({ month: utcMonthString(), result: 'failed' })`），与已有慢调用 / 今日失败 /
  本月调用命令对齐。
- 测试：`test_console_command_palette` 更新预期 id 列表并断言两条命令的 hint 与 `openUsageLogs` 参数；资源版本
  `console-redesign-134`。

## 174. 第一百六十八轮（2026-12-31 凌晨）：本月调用提示与 Token 抽屉统计补充成功率

- 总览全局摘要「本月调用」提示追加 `· 成功率 X%`（`formatSuccessRate(monthSuccess, monthFailed)`，无样本省略）；
  Provider 工作台（Exa / Tavily upstream / 默认分支）的「本月代理调用」提示同样在成功 / 失败数后追加成功率。
- Token 详情抽屉「代理统计」新增「今日成功率」「本月成功率」两张卡片（无样本显示 `—`），与 Key 抽屉的 2×2 统计网格对齐。
- 测试：`test_console_global_summary` 提取 `formatSuccessRate` 并断言 `成功 23 · 失败 2 · 成功率 92%`；
  `test_console_provider_overview` 断言 Exa 80% / 100%、Firecrawl 89%、Tavily upstream 83%；
  `test_console_token_summary` 新增 `test_token_drawer_shows_rate_cards_and_hints`；资源版本 `console-redesign-135`。

## 175. 第一百六十九轮（2026-12-31 凌晨）：请求诊断「复制摘要」

- 新增 `lastDiagnosticsPayload`（`loadRequestDiagnostics` 成功且 generation 匹配时保存最新 payload）、
  `diagnosticsSummaryText(payload)` 与 `copyDiagnosticsSummary(button)`：生成纯文本摘要（Provider 范围标签、时间范围与
  UTC 起点、逻辑请求 / 物理尝试的数量 · 成功 · 失败 · 降级（非 0 才显示）· p50 · p95，各自前 5 个失败原因按次数倒序），
  通过 `copyText` 写入剪贴板并反馈按钮状态；尚未加载时 `showToast` 提示「诊断数据尚未加载。」。
- 诊断抽屉动作区新增「复制摘要」按钮（`#diagnostics-copy-summary`，位于「复制链接」之后）。
- 测试：`test_console_diagnostics` 新增 `test_copy_diagnostics_summary_formats_counts_and_reasons`，覆盖摘要格式、
  xai → social / mysearch → 全部 provider 标签、降级为 0 省略、复制成功与未加载提示；资源版本 `console-redesign-136`。

## 176. 第一百七十轮（2026-12-31 凌晨）：物理尝试卡片 Request / Call ID 复制按钮

- `renderDiagnosticAttempt` 在 Request ID 与 Call ID 后各追加「复制」按钮（`diagnostics-copy-id`，
  `copyText(<JSON 字符串>, this)`，与逻辑请求详情一致）；ID 缺失时保持「未关联」且不渲染按钮。
  最近物理尝试列表与逻辑请求详情中的关联尝试卡片共用该渲染函数。
- 测试：`test_console_diagnostics` 更新复制按钮计数（逻辑请求 Request / Call + 两张尝试卡片共 6 个）并新增
  尝试 Call ID 复制与缺 ID 无按钮断言；资源版本 `console-redesign-137`。

## 177. 第一百七十一轮（2026-12-31 凌晨）：移动端顶栏品牌收紧

- `@media (max-width: 720px)` 下：`.ops-brand` 间距 12px → 8px；隐藏 `.ops-brand-copy span` kicker；
  `.ops-brand-copy h1` 去上边距、字号 16px → 15px 并 `white-space: nowrap`，消除窄屏下品牌文案折成三行的问题。
- 测试：新增 `tests/test_console_mobile_topbar.py` 断言 720px 媒体块内三条规则；资源版本 `console-redesign-138`。

## 178. 生产 QA v96 / v97（2026-12-31 凌晨）

- v96（`raw/prod_qa_r113.py`，321 状态）在 r166 `90425ad` 上执行：新增诊断 Provider 选择器（选项 / 切换标题与 hash /
  `diagnosticsLogScope`）、调用日志 `failed` 排序（选项、hash、失败行在前、导出忽略排序）、诊断清除筛选按钮（空结果与有结果
  两种路径）、Key 成功率行与抽屉、Token 摘要合成断言；结果 321 状态 0 问题 0 pageerror。
- v97（`raw/prod_qa_r114.py`，321 状态）在 r171 `4e9d25e` 上执行：资源版本改为 `console-redesign-138`，并把本月提示正则
  更新为 `成功 X · 失败 Y · 成功率 Z%`（全局摘要）与 `成功 X / 失败 Y · 成功率 Z%`（Provider）；首轮因 QA 脚本仍按旧
  文案匹配报 9 条 `summary-month-hint` / `provider-month-hint`（产品行为符合 r168 设计），更新断言后复跑 321 状态
  0 问题 0 pageerror。

## 179. 窗口总结（2026-12-31 01:11–05:11）：r158–r171

- 本窗口交付 r158–r171 共 14 轮（均 commit + push + CI 成功 + 部署 122）：
  - r158 `eed20d4` 用量 CSV 导出新增 `key_id` 列（DB `export_usage_logs` 行补 `key_id`，API 11 列）。
  - r159 `1ea8bae` 快捷键 `D` 打开请求诊断 + 帮助表行（资源 126）。
  - r160 `34de3ee` 调用日志分页首页 / 末页按钮与禁用态 + pager 换行（资源 127）。
  - r161 `9ed19a5` 用量趋势数据表「成功率」列（日 / 小时共用，空样本 `—`，资源 128）。
  - r162 `c716a10` 请求诊断 Provider 范围下拉 + 动态标题 / hash / 日志范围 + 表单 2 列（资源 129）。
  - r163 `c54df13` 调用日志「失败优先」排序 `sort=failed`（后端 + 下拉 + hash / 深链，资源 130）。
  - r164 `a5dd6bc` 诊断有结果且带筛选时顶部「清除筛选」入口（资源 131）；与 r165/r166 合并部署。
  - r165 `198c4ee` Token 列表与详情成功率（`formatSuccessRate`，资源 132）。
  - r166 `90425ad` API Key 列表与详情成功率 + 代理统计 2×2 成功率卡片（资源 133）。
  - r167 `9932b53` 命令面板「打开失败优先日志」「打开本月失败日志」（资源 134）。
  - r168 `2de6a40` 全局 / Provider 本月提示附成功率 + Token 抽屉今日 / 本月成功率卡片（资源 135）。
  - r169 `4d54b89` 请求诊断「复制摘要」按钮 + `diagnosticsSummaryText`（资源 136）。
  - r170 `60efb51` 物理尝试卡片 Request / Call ID 复制按钮（资源 137）。
  - r171 `4e9d25e` 移动端（≤720px）顶栏隐藏 kicker、标题单行 15px、品牌间距收紧（资源 138）。
- 生产部署序列：r158–r163 各自部署（`eed20d4` → `1ea8bae` → `34de3ee` → `9ed19a5` → `c716a10` → `c54df13`）；
  r164–r166 合并部署 `90425ad`（r164 CI 被并发 push 取消，r165 镜像拉取后 stop 停滞期间拉到 r166 镜像）；
  r167 `9932b53`；r168 `2de6a40`；r169 `4d54b89`；r170 `60efb51`；r171 `4e9d25e`（本窗口运行时终态）。
- 部署观察：`docker stop` 停滞 r162 ~11m07s、r167 12m44s、r169 13m29s、r171 13m03s；其余 r163/r168/r170 数十秒。
  脚本均未中途 kill，等待自行完成后跑生产冒烟并删除回滚容器。
- 验证：每轮 CI `docker-publish.yml` Verify + 三镜像成功；本地控制台测试最终 163 项；本地全量 unittest 1684 项
  （2 项 `test_mcp_maintenance_limits` 为本地 venv `mcp 1.26.0` 旧依赖既存错误，CI 按 `mcp[cli]==1.30.0` 通过）；
  预览冒烟 `preview_r158.py` … `preview_r171.py`、生产冒烟 `prod_smoke_r158.py` … `prod_smoke_r171.py` 全部通过；
  QA v94 313（r161）、v95 317（r162）、v96 321（r166 `90425ad`）、v97 321（r171 `4e9d25e`）均 0 问题 0 pageerror。
- 生产终态（本窗口）：122 `mysearch-stack` 运行 `:latest` revision `4e9d25e75a3da379b7725864930006970039aa65`
  （`console-redesign-138`，restarts=0），`/health` 200 / MCP 406 / DB integrity ok，回滚容器已删除。
- 操作教训：`docker-publish.yml` 的 `concurrency.cancel-in-progress: true` —— 上一轮 CI 结束前 push 下一轮会取消上一轮
  镜像构建；部署 stop 停滞期间不要提前 pull 下一轮镜像（脚本稍后 `docker run :latest` 会直接启动新标签）。

## 180. 第一百七十三轮（2026-12-31 凌晨）：请求诊断「物理尝试」按 Provider 分布

- 后端 `get_diagnostics` 的 `summarize(..., logical=False)` 额外查询 `GROUP BY provider, outcome`，在
  `physical_attempts.providers` 返回按次数倒序（同次数按 provider 名）的 `{count, success_count, failure_count,
  degraded_count, outcomes}`；`logical_requests` 不含该键。
- 前端 `renderDiagnosticSummary` 在存在 `summary.providers` 且为全部 Provider 范围（`options.service` 为空或
  `mysearch`）时渲染「按 Provider 分布」标签行：显示 `Provider · 次数`（有失败 / 降级时追加 `· 失败 N` / `· 降级 N`），
  `tavily` / `firecrawl` / `exa` / `social`（`xai` 归一为 `social`）为可点击按钮（`applyDiagnosticService(...)`），
  其他 Provider（如 `web`）显示为只读标签；Provider 筛选范围内不重复展示。
- `renderRequestDiagnostics` 给物理尝试汇总传入 `service`（`xai` → `social`），逻辑请求汇总保持 outcome / q。
- 测试：`test_proxy_diagnostics` 新增 `test_physical_attempts_include_provider_breakdown`（多 Provider 计数 / 排序 /
  失败数 / 过滤范围 / 逻辑汇总无 providers）；`test_console_diagnostics` 新增
  `test_physical_provider_breakdown_chips_filter_by_provider`；资源版本 `console-redesign-139`。

## 181. 第一百七十四轮（2026-12-31）：Provider 工作台补齐「今日成功率」卡片

- `renderOverview` 顶部统一计算 `todayRate = formatSuccessRate(overview.today_success, overview.today_failed)` 与
  `todayRateOnclick`（今日有失败 → 今日失败日志，否则今日调用日志）；Tavily upstream 与默认分支（Firecrawl 等）
  在「本月代理调用」后新增「今日成功率」卡片（值 `todayRate || '暂无'`，提示 `成功 X / 失败 Y`），与 Exa 既有卡片对齐。
- 测试：`test_console_provider_overview` 断言 Firecrawl 50% / Tavily upstream 100% / 空样本「暂无」、下钻目标与
  `stat-box-action` 计数（3）；资源版本 `console-redesign-140`。

## 182. 第一百七十五轮（2026-12-31）：Token / Key 详情抽屉深链

- 工作台 hash 支持资源段：`#/<service>/tokens/<id>` 与 `#/<service>/keys/<id>`（仅 tokens / keys 分区且 id 为正整数）；
  `parseWorkspaceHash` 在命中时附加 `detail: {kind, id}`，`buildWorkspaceHash(service, tab, detail)` 生成资源 hash；
  `syncWorkspaceHash` 在当前 hash 为同工作台同分区资源深链时保留资源段，避免切页签时丢失。
- `openDetailDrawer` 接收 `kind` 与 `resourceId` 并写入 `dataset`；`closeDetailDrawer(options)` 关闭 token / key 抽屉时
  调用 `clearResourceHash()` 将资源 hash 替换回分区 hash（`preserveHash` 用于浏览器导航场景）；`clearResourceHash`
  在普通分区 hash 下不动作。
- `openTokenDetail` / `openKeyDetail`：打开前 `ensureResourceWorkspace(service, tab)`（控制台工作台内切换工作台 / 分区，
  非控制台或 mysearch 不切换），打开后 `syncResourceHash(service, kind, id)`（当前为资源深链时 replace，否则 push）；
  找不到资源时提示并清除资源 hash。
- `applyHash`：从资源深链回退到普通分区 hash 时关闭 token / key 抽屉（`preserveHash`）；进入资源深链时调用
  `openWorkspaceDetail(kind, service, id)`；`applyInitialLogsHash` 在登录 / 刷新后支持打开工作台资源深链。
- 测试：`test_console_hash_routing` 新增 `parseWorkspaceHash` / `buildWorkspaceHash` 资源断言、
  `test_workspace_detail_hash_opens_and_closes_drawer`、`test_resource_hash_sync_and_clear`；token / key 既有测试 harness
  补充 `ensureResourceWorkspace` / `syncResourceHash` / `clearResourceHash` 桩；资源版本 `console-redesign-141`。

## 183. 第一百七十六轮（2026-12-31）：Token / Key 详情抽屉「复制链接」

- `openTokenDetail` 与 `openKeyDetail` 维护动作组在「复制 Token」/ 状态按钮之后新增「复制链接」按钮
  （`onclick="copyCurrentViewLink()"`）：复制当前详情深链（`#/<service>/tokens/<id>` 或 `#/<service>/keys/<id>`），
  成功提示「已复制当前视图链接」。
- 测试：`test_console_token_summary` 与 `test_console_operations` 断言抽屉动作区包含 `copyCurrentViewLink()`；
  资源版本 `console-redesign-142`。

## 184. 第一百七十七轮（2026-12-31）：`/mysearch` 通用 Token 详情深链

- 新增 `parseQuickstartDetailHash(hash)`（仅 `#/tokens/<正整数>` 返回 `{tab:'tokens', detail:{kind:'token', id}}`）与
  `buildQuickstartHash(tab, detail)`；`syncQuickstartHash` 在当前 hash 为同 tab 的 token 深链时保留 id。
- `ensureResourceWorkspace`：`/mysearch` 页 service=mysearch / tab=tokens 时切到 tokens 分区（`setQuickstartTab('tokens', false)`）；
  `syncResourceHash`：`/mysearch` 页 mysearch token 打开时 push `#/tokens/<id>`（当前已是 quickstart 深链则 replace）；
  `clearResourceHash`：`/mysearch` 页从 `#/tokens/<id>` 恢复 `#/tokens`。
- `applyHash` / `applyInitialLogsHash` 支持 `/mysearch` 的 quickstart token 深链：进入时打开 token 抽屉（`openWorkspaceDetail('token','mysearch',id)`），
  从深链退回普通分区 hash 时关闭抽屉（`preserveHash`）；`initWorkspaceHash` 通过 `parseQuickstartHash` 取到 `tokens` 并保留详情 hash。
- 测试：`test_console_hash_routing` 新增 `parseQuickstartDetailHash` / `buildQuickstartHash` 断言与
  `test_mysearch_token_detail_hash_flow`（push / replace / clear / ensure / applyHash / applyInitialLogsHash）；资源版本
  `console-redesign-143`。

## 185. 第一百七十九轮（2026-12-31）：Token / Key 列表「成功率低」排序

- 新增 `successRateRatio(success, failed)`（无样本返回 `null`，否则 success / total）。
- Token 列表排序新增 `rate`（按钮「成功率低」，title「按本月成功率从低到高（无样本排后）」）：按
  `month_success / (month_success + month_failed)` 升序，无样本排后；同率按本月样本总数降序，再按创建时间降序。
- API Key 列表排序新增 `rate`（按钮「成功率低」，title「按累计成功率从低到高（无样本排后）」）：按
  `total_used / (total_used + total_failed)` 升序，无样本排后；同率按 `total_used` 降序，再按最近使用时间降序。
- 测试：新增 `tests/test_console_rate_sort.py`（ratio 边界、Token / Key 排序顺序与并列规则、工具栏标记与 title 断言）；
  资源版本 `console-redesign-144`。

## 186. 生产 QA v98（2026-12-31 晚）

- `raw/prod_qa_r115.py`（321 状态）在 r179 `570174e`（`console-redesign-144`）执行：在 v97 基础上新增 Provider 今日成功率卡片
  （Firecrawl / Tavily）、诊断物理尝试按 Provider 分布（全部范围标签与 onclick）、Key 深链 `#/firecrawl/keys/<id>` 与
  `/mysearch` Token 深链 `#/tokens/<id>`（打开 / 关闭 / 复制链接按钮）；首轮因 r175 打开 Key 详情会切换工作台，后续日志
  深链关闭后回到 `#/firecrawl` 而非脚本旧假设 `#/overview`（8 条同类），在日志深链循环前重置到 `#/overview` 后复跑
  321 状态 0 问题 0 pageerror。

## 187. 第一百八十轮（2026-12-31）：诊断复制摘要包含 Provider 分布

- `diagnosticsSummaryText` 在物理尝试汇总行后追加 `物理尝试按 Provider：<label> <count>（失败 N）…`（仅当为全部 Provider 范围
  （`payload.service` 为空或 `mysearch`）且 `physical_attempts.providers` 非空；`xai` 归一为 `social` 后经 `getServiceDisplayLabel` 显示；失败数为 0 时省略括号；
  顺序沿用后端按次数倒序）。
- 测试：`test_console_diagnostics` 的 `test_copy_diagnostics_summary_formats_counts_and_reasons` 增加 providers 断言与
  无 providers 时省略断言；资源版本 `console-redesign-145`。

## 188. 第一百八十一轮（2026-12-31）：最近调用汇总条补充成功率

- `renderRecentUsage`（总览 / Provider / Social / `/mysearch` 最近调用卡）：窗口汇总在「成功」「失败」后追加
  `成功率 X%`（`formatSuccessRate(summary.success, summary.failed)`，无样本省略）。
- `renderTokenRecentCalls`（Token / Key 抽屉「最近调用」）：在成功 / 失败后追加 `成功率 X%`（`formatSuccessRate(payload.success_count,
  payload.failed_count)`，无样本省略）。
- 测试：`test_console_recent_usage` 断言 `成功率 <b>95%</b>` 并把 `formatSuccessRate` 加入提取函数；
  `test_console_token_recent` 断言 `成功率 <b>83%</b>` 并加入 `formatSuccessRate`；资源版本 `console-redesign-146`。

## 189. 第一百八十二轮（2026-12-31）：诊断 Provider 分布标签显示成功率

- `renderDiagnosticSummary` 的「按 Provider 分布」标签改为 `Provider · 次数 · 成功率 X%`（`formatSuccessRate(success_count,
  failure_count)`，无样本省略成功率；有降级时附 `· 降级 N`）；标签 title 显示 `成功 A · 失败 B · 降级 C · 按此 Provider 筛选诊断`
  （只读 `web` 标签同样带 title）。
- 测试：`test_console_diagnostics` 的 `test_physical_provider_breakdown_chips_filter_by_provider` 更新标签文案与 title 断言，
  FUNCTIONS 加入 `formatSuccessRate`；资源版本 `console-redesign-147`。

## 190. 第一百八十三轮（2026-12-31）：调用构成行补充成功率

- `renderUsageBreakdown`（总览按服务 / 端点 / Token）与 `renderMysearchBreakdown`（`/mysearch` 上游分布）的每行明细在
  成功 / 失败与 p50 / p95 之后追加 `成功率 X%`（`formatSuccessRate(success, failed)`，无样本省略；追加在末尾保持既有
  `成功 A · 失败 B` 前缀不变）。
- 测试：`test_usage_breakdown` 更新 3 处行尾断言并新增 `成功率 97%` / `0%` / `100%` / `83%` 断言，FUNCTIONS 加入
  `formatSuccessRate`；资源版本 `console-redesign-148`。

## 191. 第一百八十四轮（2026-12-31）：Social 状态面板去重

- `renderSocialBoard` 非完整模式删除与顶部概览卡重复的 `social-board-grid`（可调度 Key / 客户端 Token 数 / 后台状态 / 搜索转发）
  以及摘要里的 Token 来源 / 工作模式，改为 4 个不重复摘要项：当前状态 / 搜索转发 / 客户端访问 / 后台状态。
- 完整模式保留上游指标网格，摘要改为当前状态 / 客户端访问 / 管理接口（`grok2api v3` 或 `legacy v2`）/ 搜索转发，
  不再重复工作模式与 Token 来源。
- 测试：新增 `tests/test_console_social_board.py`（4 项：非完整去重、就绪与错误行、完整 v3、完整 legacy）；
  资源版本 `console-redesign-149`。

## 192. 第一百八十五轮（2026-12-31）：MySearch 接入台命令面板支持 Token 直达

- `getCommandPaletteItems` 在 `/mysearch` 页追加 `token-mysearch-<id>` 条目（分组 Token，标签
  `<名称或掩码> · MySearch`，运行 `openTokenDetail('mysearch', id)`），此前该页只能通过表格打开 Token 详情。
- 测试：`test_console_command_palette` 更新 `/mysearch` 分支断言（保留工作台切换排除，断言 `token-mysearch-3`
  存在且运行后调用 `openTokenDetail('mysearch', 3)`）；资源版本 `console-redesign-150`。

## 193. 第一百八十六轮（2026-12-31）：诊断复制摘要补充成功率

- `diagnosticsSummaryText` 的逻辑请求 / 物理尝试汇总行在成功 / 失败后追加 `成功率 X%`（`formatSuccessRate(success_count,
  failure_count)`，无样本省略）；「物理尝试按 Provider」每项改为 `Provider N（成功率 X% · 失败 M）`（无失败时省略失败数，
  无样本时省略成功率）。
- 测试：`test_console_diagnostics` 更新 3 处精确断言并新增健康 Provider 保留成功率 / 无失败后缀 / 零样本省略成功率断言；
  资源版本 `console-redesign-151`。

## 194. 第一百八十七轮（2026-12-31）：Token 池概览卡今日调用提示成功率

- `renderPoolGlance` 汇总各 Token 的 `today_success` / `today_failed`，Token 池「今日调用」卡提示改为
  `成功率 X% · 小时 H · 本月 M`（今日无样本时省略成功率，保持原 `小时 H · 本月 M`）。
- 测试：新增 `tests/test_console_pool_glance.py`（2 项：今日有样本附成功率 / 无样本省略、Key 池概览保持）；
  资源版本 `console-redesign-152`。

## 195. QA v99（2026-12-31）：生产 321 状态

- `raw/prod_qa_r116.py` 在 r186 `9db5347`（`console-redesign-151`）执行：321 状态 0 问题 0 pageerror。
  在 v98 基础上新增：诊断 Provider 标签成功率（`diagnostics-provider-chip-rate`）、诊断复制摘要成功率
  （`diagnostics-summary-rate`）、调用构成三种维度每行成功率（`usage-breakdown-row-rate`）、
  `/mysearch` 构成每行成功率（`mysearch-breakdown-row-rate`）、Social 状态面板去重（`social-board-dedup`）、
  `/mysearch` 命令面板 Token 条目（`mysearch-palette-token`）。

## 196. 第一百八十八轮（2026-12-31）：Key 池概览卡提示累计成功率

- `renderPoolGlance` 汇总各 Key 的 `total_used` / `total_failed`，Key 池「可调度 Key」卡提示改为
  `隔离 N · 总数 M · 累计成功率 X%`（无样本时省略成功率）。
- 测试：`test_console_pool_glance` 的 Key 概览用例新增累计成功率与无样本省略断言；资源版本 `console-redesign-153`。

## 197. 第一百八十九轮（2026-12-31）：调用日志关键字支持 Token 名称

- `get_usage_logs_page` / `export_usage_logs` 的 `q` 关键字在 endpoint / failure_reason 之外追加
  `COALESCE(t.name, '') LIKE ?`（`LEFT JOIN tokens t ON t.id = u.token_id`，LIKE 通配符仍按字面匹配）；
  日志弹层标签改为「搜索端点、失败原因或 Token 名称」，placeholder 增加 Token 示例。
- 测试：`test_usage_logs_page` 与 `test_usage_export` 各新增 Token 名称大小写不敏感搜索断言（41 passed）；
  资源版本 `console-redesign-154`。

## 198. QA v100（2026-12-31）：终态生产 321 状态

- `raw/prod_qa_r117.py` 在 r189 `15c3392`（`console-redesign-154`）执行：321 状态 0 问题 0 pageerror。
  在 v99 基础上新增：Firecrawl Key 池概览卡累计成功率（`key-glance-rate`）、调用日志搜索标签
  「搜索端点、失败原因或 Token 名称」与 Token 名称搜索返回行（`logs-search-label` / `logs-token-name-search`）。

## 199. 窗口总结（2026-12-31 傍晚，r173–r189）

- 窗口 17:59–20:35（Asia/Shanghai），16 轮功能（r173–r177、r179–r189）全部 commit + push + CI 成功 + 部署 122：
  r173 `5ed0958` 诊断物理尝试按 Provider 分布；r174 `39b2e6d` Provider 今日成功率卡；r175 `2c9ad8a` Token / Key
  抽屉深链；r176 `17f869f` 抽屉复制链接；r177 `65e3aa9` `/mysearch` Token 深链；r179 `570174e` Token / Key 成功率低
  排序；r180 `80db53c` 诊断摘要 Provider 行；r181 `5e863af` 最近调用汇总成功率；r182 `517b542` 诊断 Provider 标签
  成功率；r183 `a75f16b` 调用构成行成功率；r184 `da34c3f` Social 状态面板去重；r185 `3afeecd` `/mysearch` 命令
  面板 Token 直达；r186 `9db5347` 诊断复制摘要成功率；r187 `da50d66` Token 池概览卡今日调用成功率；r188 `37afdb5`
  Key 池概览卡累计成功率；r189 `15c3392` 调用日志关键字匹配 Token 名称。
- QA：v99（r186，asset 151）321 状态 0 问题；v100（r189，asset 154）321 状态 0 问题。
- 生产终态：revision `15c3392`，`console-redesign-154`，restarts=0，`/health` 200 / MCP 406 / DB integrity ok；
  备份 `backups/proxy-before-15c3392-20261231-202812.db`；rollback 已删除。stop 停滞最长 r188 4m13s，未 kill。
- 测试：控制台测试 178 项；`test_usage_logs_page.py` + `test_usage_export.py` 41 项；本地全量 unittest 1699 项
  （2 项 `test_mcp_maintenance_limits` 为本地 venv `mcp 1.26.0` 既有 env 错误，CI 用 `mcp[cli]==1.30.0` 通过）；
  每轮 CI Verify + 三镜像成功。

## 200. 第一百九十轮（2026-12-31）：调用构成新增「按 Key」维度

- 后端新增 `get_key_breakdown(hours, limit=5, token_ids=None)`（按 `usage_logs.api_key_id` 分组，LEFT JOIN
  `api_keys` 取邮箱 / service；有邮箱用邮箱、无邮箱显示 `#id`、未关联 key 归 `key=""`，其余合并 other）；
  `/api/overview` 与 `/api/usage/mix` 返回新增 `breakdown_keys`（结构同 token breakdown：`key_id / key / service /
  success / failed / total / p50_ms / p95_ms / other`、`key_count`）。
- 控制台 `renderUsageBreakdown` 新增 `keyMode`（第 4 参数 keysPayload）；维度切换加入「按 Key」并持久化到
  `mysearch_proxy_mix_mode`；按 Key 行显示邮箱 / `#id` / 未归属 Key，绑定 key_id 的行点击打开调用日志并预置
  `key_id` chip；命令面板维度循环加入「按 Key」；CSS 新增 `.usage-mix-name-key`。
- 测试：`test_usage_breakdown` 新增 DB 分组 / other / token_ids 过滤与 Key 模式渲染断言（25 项）；
  `test_overview_endpoint` / `test_usage_mix_endpoint` 更新键集合与 `breakdown_keys` 断言；`test_console_command_palette`
  更新维度循环；资源版本 `console-redesign-155`。

## 201. 第一百九十一轮（2026-12-31）：调用日志弹层增加刷新按钮

- `_usage_logs_modal.html` 底栏动作区新增 `#usage-logs-refresh`（`onclick="loadUsageLogs()"`，title
  「重新读取当前筛选条件下的调用日志」），按当前 `usageLogsState` 重新请求 `/api/usage/logs`，不重置筛选或页码。
- 测试：`test_console_usage_logs` 模板断言加入刷新按钮；资源版本 `console-redesign-156`。

## 202. 第一百九十二轮（2026-12-31）：自动刷新同步重载请求诊断

- `runAutoRefreshTick` 在 `forceRefreshConsole()` 完成后检查 `#detail-drawer` 是否打开且
  `dataset.kind === 'diagnostics'`，是则调用 `loadRequestDiagnostics(diagnosticsService)`，保持当前
  Provider / 时间 / 结果 / 关键字筛选；调用日志弹层已由 `refresh()` 在每次刷新后重载，不重复触发。
- 测试：`test_console_auto_refresh` 新增诊断抽屉自动重载 / 非诊断抽屉不刷新 / 关闭抽屉不刷新断言（7 项）；
  资源版本 `console-redesign-157`。

## 203. 第一百九十三轮（2026-12-31）：日志 Key 过滤 chip 与详情显示邮箱

- 新增 `usageLogsKeyLabel(keyId)`：按当前服务范围从 `latestServices` / `latestSocial` 的 keys 中查找
  `email`（无邮箱回退 `key_masked` / `#id`）；`renderUsageLogsScope` 的 Key chip 与日志详情行 API Key、
  复制摘要 `key=` 字段改用该标签，未加载到 Key 时保持 `#id`。
- 测试：`test_console_usage_logs` 新增邮箱标签用例并补 `latestSocial` stub（25 项）；资源版本 `console-redesign-158`。

## 204. 第一百九十四轮（2026-12-31）：调用日志关键字支持 API Key 邮箱

- `get_usage_logs_page` / `export_usage_logs` 的 `q` 追加 `COALESCE(k.email, '') LIKE ?`（补
  `LEFT JOIN api_keys k ON k.id = u.api_key_id`，与 Token 名称同一 LIKE 字面匹配规则）；日志弹层标签改为
  「搜索端点、失败原因、Token 名称或 Key 邮箱」，placeholder 增加 Key 邮箱示例。
- 测试：`test_usage_logs_page` 与 `test_usage_export` 新增 Key 邮箱大小写不敏感搜索断言（41 项）；
  资源版本 `console-redesign-159`。

## 205. 第一百九十五轮（2026-12-31）：总览增加快速跳转条

- 总览服务区顶部新增 `nav.overview-quick-nav`（工作台 / 用量趋势 / 活跃度 / 调用构成 / 最近调用 / MySearch 接入），
  按钮调用 `scrollToOverviewSection(id)` 平滑滚动到对应区块（`prefers-reduced-motion` 时自动跳转）。
- 测试：`test_console_overview` 新增滚动行为与导航标记断言（12 项）；资源版本 `console-redesign-160`。

## 206. 第一百九十六轮（2026-12-31）：工作台池状态卡可跳转对应分区

- `renderOverview`：Exa 的「Key 池状态」「Token 池状态」卡改为 `stat-box-action`（`setWorkspaceTab('exa', 'keys' / 'tokens')`）；
  Tavily upstream 的「本地回退 Key」卡改为跳转 `tavily` keys；默认分支「Key 池状态」卡改为跳转当前服务 keys。
- 测试：`test_console_provider_overview` 更新动作卡计数并新增跳转断言（1 项）；资源版本 `console-redesign-161`。

## 207. QA v101（2026-12-31）：生产 321 状态

- `raw/prod_qa_r118.py` 在 r196 `2e95039`（`console-redesign-161`）执行：321 状态 0 问题 0 pageerror。
  在 v100 基础上新增：调用日志「刷新」按钮（`usage-logs-refresh-missing`）、Key 邮箱搜索
  （`logs-key-email-search`）、调用构成第 4 维度「按 Key」（`usage-breakdown-key-mode`）、总览快速跳转条
  （`overview-quick-nav`）、Key 过滤 chip 支持邮箱显示（首轮旧断言 `Key #id` 4 条，改为接受 `Key #id` 或邮箱后复跑 0 问题）。

## 208. 窗口总结（2026-12-31 晚，r190–r196）

- 窗口 21:13–23:45（Asia/Shanghai），7 轮功能（r190–r196）全部 commit + push + CI 成功 + 部署 122：
  r190 `4f1537f` 调用构成按 Key 维度（DB `get_key_breakdown` + `/api/overview` / `/api/usage/mix` `breakdown_keys`
  + 前端第 4 维度 + 命令面板循环）；r191 `12d99c8` 日志弹层底栏刷新按钮；r192 `7b153eb` 自动刷新重载打开的
  请求诊断抽屉；r193 `20bb870` 日志 Key 过滤 chip / 详情 / 复制摘要显示 Key 邮箱；r194 `de312dd` 日志 q 支持
  Key 邮箱；r195 `d6c256b` 总览快速跳转条；r196 `2e95039` 工作台 Key / Token 池状态卡跳转对应分区。
- QA：v101（r196，asset 161）321 状态 0 问题 0 pageerror。
- 生产终态：revision `2e95039`（`console-redesign-161`，restarts=0，`/health` 200 / MCP 406 / DB integrity ok）；
  备份 `backups/proxy-before-2e95039-20261231-231747.db`；rollback 已删除；stop 停滞 r191 ~11m、r193 ~10m43s，未 kill。
- 测试：控制台测试 182 项；DB breakdown 25 项；overview/mix endpoint 5 项；logs/export 41 项；本地全量 unittest 1706 项
  （2 项 `test_mcp_maintenance_limits` 为本地 venv `mcp 1.26.0` 既有 env 错误，CI 用 `mcp[cli]==1.30.0` 通过）；
  每轮 CI Verify + 三镜像成功。

## 209. 第一百九十七轮（2026-12-31）：API Key 列表支持每页条数选择

- `KEY_PAGE_SIZE_OPTIONS = [5, 10, 20, 50, 100]`；`getKeyTableState` 增加 `pageSize`，新增
  `defaultKeyPageSize` / `getKeyPageSize(service)` / `setKeyPageSize(service, value)`；`renderKeys` 分页底栏加入
  `每页` 下拉（`#key-page-size-<service>`，切换重置到第 1 页并重渲染）；窗口 resize 仅对未显式选择每页条数的
  服务按默认值重置；CSS `.table-page-size` 复用日志分页下拉样式。
- 测试：新增 `tests/test_console_key_pagination.py`（2 项：默认值 / 显式覆盖 / 非法值忽略、标记与样式断言）；
  资源版本 `console-redesign-162`。

## 210. 第一百九十八轮（2027-01-01）：Token 改名与 Key 邮箱内联编辑

- DB 新增 `update_token_name(token_id, name)` / `update_key_email(key_id, email)`，更新后返回最新行。
- 新增 `PATCH /api/tokens/{token_id}`（`{"name": ...}`，trim，最长 120，缺失 400，不存在 404，返回
  `{"token": ...}`）与 `PATCH /api/keys/{key_id}`（`{"email": ...}`，trim，最长 200，缺失 400，不存在 404，
  返回 `{"key": ...}` 经 `mask_key_rows` 脱敏且不含明文 Key）；均需管理员鉴权并 `reset_stats_cache()`。
- 前端 Token 抽屉「备注名称」、Key 抽屉「账号邮箱」改为输入框 + 保存按钮（复用 `token-create-row` 网格样式），
  新增 `renameToken(service, id, button)` / `updateKeyEmail(service, id, button)`：客户端长度校验、`pendingMutations`
  去重、`runWithBusyButton`、`PATCH`、`refreshAfterMutation(..., {force:true})` 成功后在抽屉内重开详情以刷新标题 /
  邮箱；刷新失败不重开旧数据。
- 测试：新增 `tests/test_token_key_update_endpoints.py`（5 项：鉴权、trim/持久化/清空、400/404/非法 JSON、Key 脱敏）；
  新增 `tests/test_console_resource_edit.py`（4 项：保存/清空/重开、刷新失败不重开、长度与错误处理、pending 去重）；
  `test_console_token_summary.py` 与 `test_console_operations.py` 补抽屉输入框与转义断言；资源版本
  `console-redesign-163`。

## 211. 第一百九十九轮（2027-01-01）：API Key 多选与批量操作

- DB 新增 `toggle_keys_bulk(ids, active, service)` / `delete_keys_bulk(ids, service)`，按 `service` 限定，
  `toggle_keys_bulk(enable)` 复用单条启用语义（清空冷却、禁用原因、调度时间、`blocked_operations`），
  disable 记 `disabled_reason='manual'`；返回受影响行数。
- 新增 `POST /api/keys/bulk`（管理员鉴权）：`{service, action: enable|disable|delete, ids}`，校验 action、非空正整数
  数组（去重、最多 1000）、service；一次 `pool.invalidate` + DB 操作 + `pool.reload` + `reset_stats_cache()`，
  返回 `{ok, service, action, updated, deleted}`。
- 前端：Key 表头与每行加入选择框（`keySelections[service]` 为跨页 Set，`pruneKeySelection` 清理已不存在的 ID；
  表头复选框只控制当前页并显示 `indeterminate` 部分选中态）；新增 `key-bulk-bar-<service>` 批量操作条（已选计数、
  全选本页 / 取消本页、启用、禁用、删除、清除选择），`bulkKeyAction(service, action, button)` 复用
  `pendingMutations` / `runWithBusyButton` / `showConfirmDialog`（删除二次确认）/ `refreshAfterMutation`；
  启用 / 禁用保留选择，删除清空选择；行首复选框阻止点击冒泡，不触发详情抽屉。
- 测试：新增 `tests/test_key_bulk_endpoint.py`（5 项：鉴权、启用/禁用按 service 隔离、删除按 service 隔离、
  参数校验、ID 去重）；新增 `tests/test_console_key_bulk.py`（5 项：选择/全选/清理/批量条同步、启用保留选择与
  删除清空、取消删除保留选择、错误与重复提交、标记与样式）；`test_console_operations.py` 补复选框断言；
  资源版本 `console-redesign-164`。

## 212. 第二百轮（2027-01-01）：按当前筛选全选 API Key

- 表格上方说明行右侧增加 `全选筛选结果（N）` 按钮（`#key-select-filtered-<service>`，`toggleFilteredKeysSelection`），
  按 `getFilteredKeys` 当前筛选条件跨页加入 / 移除选中集合，不影响筛选外已选 Key；按钮文案随全部选中变为
  `取消筛选结果`，无匹配时禁用并显示 `全选筛选结果（0）`（`syncKeyFilterSelectButton` 在 `renderKeys` 正常与空状态
  分支同步）；新增 `.key-caption-row` 布局样式。
- 测试：`tests/test_console_key_bulk.py` 增加筛选全选 / 取消 / 空筛选 no-op / 按钮文案与禁用状态测试（共 6 项）；
  `test_console_operations.py` 公共函数补 `syncKeyFilterSelectButton`；资源版本 `console-redesign-165`。

## 213. 第二百零一轮（2027-01-01）：Token / Key 详情抽屉上一个 / 下一个导航

- 新增 `getTokenDetailNeighbors(service, tokenId)` / `getKeyDetailNeighbors(service, keyId)`（按当前筛选与排序
  后的列表定位当前项与相邻项，不在当前筛选结果内时返回空导航）与 `renderDrawerNeighborNav(kind, service,
  neighbors, openFn)`（渲染「← 上一个」「下一个 →」按钮与「第 N / M 个」位置文本，首尾边界按钮 disabled，
  列表仅 1 项时不渲染）；`openTokenDetail` / `openKeyDetail` 的维护动作组顶部嵌入导航，点击复用同函数切换详情
  并同步深链与最近调用。新增 `.drawer-nav-position` 样式。
- 测试：`tests/test_console_token_summary.py` 增加 Token 抽屉导航顺序 / 边界测试；`tests/test_console_operations.py`
  增加 Key 抽屉导航测试；两处 harness 补 `getFilteredTokens` / `getFilteredKeys` 与导航函数提取；资源版本
  `console-redesign-166`。

## 214. 第二百零二轮（2027-01-01）：池概览卡可点击下钻

- `renderGlanceCard(label, value, hint, action)` 支持可选动作：渲染 `is-clickable` + `role="button"` + `tabindex="0"` +
  `onclick` / Enter/Space 键盘触发 + `title`。
- Token 池「今日调用」卡点击调用 `openUsageLogs({ service, date: utcDateString(0) })` 打开该服务今日调用日志；
  Key 池「可调度 Key」/「同步异常」卡点击调用新增 `jumpToKeyTable(service, 'active' | 'error')`：设置对应筛选并
  将 Key 搜索框滚动到视口中间（尊重 `prefers-reduced-motion`）；CSS 增加 `.glance-card.is-clickable` 悬浮 /
  聚焦样式。
- 测试：`tests/test_console_pool_glance.py` 补可点击标记与动作字符串断言、新增 `jumpToKeyTable` 筛选与滚动测试
  （共 3 项）；资源版本 `console-redesign-167`。

## 215. QA v102（2027-01-01）：生产 321 状态复扫 r197–r202

- `raw/prod_qa_r119.py`（v102，基于 v101 增加 r197–r202 只读断言）：资产版本 `console-redesign-167`，
  新增 Key 每页条数默认 / 50 条切换、行选择框与批量操作条（选择不打开抽屉、清除隐藏）、按筛选全选 / 取消、
  Key 概览卡点击筛选、Key 抽屉邮箱输入与上下导航、Token 抽屉名称输入与上下导航、Token 今日调用卡打开今日日志；
  生产 321 状态 0 问题 0 pageerror。

## 216. 第二百零三轮（2027-01-01）：管理操作记录（审计抽屉）

- DB 新增 `admin_events` 表（`created_at / action / target / detail`）与 `record_admin_event` /
  `get_admin_events(limit)`；`init_db` 建表，按 id 倒序返回，limit 夹取 1–200。
- 服务端新增 `record_admin_event`（写库失败仅记 warning，不阻断管理动作）并在管理端点埋点：Token 创建 / 改名 /
  删除 / MySearch 引导签发，Key 添加 / 导入 / 邮箱 / 启停 / 批量 / 删除，Tavily / Social 设置保存（只记字段名），
  Social Key 恢复，额度同步，系统备份与管理密码修改；不记录密钥、Token 明文或设置值。
- 新增 `GET /api/admin/events?limit=50`（管理员鉴权，非法 limit 返回 400）；前端新增操作记录抽屉
  `openAdminEvents()` / `loadAdminEvents()` / `renderAdminEvents()` / `adminEventLabel` / `adminEventTone`
  （动作中文标签、危险 / 成功 / 中性标签色、转义、空状态、错误提示、刷新按钮），命令面板新增「打开操作记录」，
  设置弹窗「系统与数据」增加「操作记录」按钮；新增 `.admin-events-list` / `.admin-event-row` 样式。
- 测试：新增 `tests/test_admin_events_endpoint.py`（5 项：鉴权、Token 生命周期顺序、Key 动作且不含明文 Key、
  设置只记字段名不含密钥值、limit 校验与夹取）；新增 `tests/test_console_admin_events.py`（4 项：标签 / 色调、
  渲染转义与空状态、抽屉打开 / 加载 / 错误、标记与样式）；`test_console_command_palette.py` 补操作记录命令；
  资源版本 `console-redesign-168`。

## 217. 第二百零四轮（2027-01-01）：操作记录筛选 / 搜索与保留上限

- `record_admin_event` 写入后删除 `id < MAX(id) - 999` 的旧记录（`MAX_ADMIN_EVENTS = 1000`），避免审计表无限增长。
- 操作记录抽屉增加类别下拉（`#admin-event-filter`：全部 / Key / Token / 设置 / 系统）与搜索框
  （`#admin-events-search`，匹配动作 / 中文标签 / 目标 / 摘要），`adminEventCategory` 归类（`key.*`、`token.*`、
  `settings.*`、其余 `system`），`setAdminEventFilter` 切换后重渲染，`renderAdminEvents` 维护
  `lastAdminEvents` 并显示「显示 N / 共 M 条」计数，筛选无结果显示独立空状态；打开抽屉时重置类别筛选。
- 测试：`tests/test_admin_events_endpoint.py` 增加 1005 条写入保留最近 1000 条测试（6 项）；
  `tests/test_console_admin_events.py` 增加分类 / 筛选 / 搜索 / 计数 / 非法类别回退测试（5 项）；资源版本
  `console-redesign-169`。

## 218. 第二百零五轮（2027-01-01）：Token / Key 抽屉「最近操作」

- `get_admin_events(limit, target=None)` 支持按 `target` 精确过滤；`GET /api/admin/events` 新增可选 `target` 查询参数。
- 前端抽出 `renderAdminEventRow(event)` 供全局操作记录与实体抽屉共用；新增 `loadTargetAdminEvents(kind, service, id)`
  读取 `/api/admin/events?limit=5&target=<service>%23<id>`（`targetEventsGeneration` 防竞态），空结果显示
  「暂无该对象的操作记录」，失败显示错误提示；Token / Key 详情抽屉新增「最近操作」区块
  （`#token-recent-events` / `#key-recent-events`），打开详情时自动加载。
- 测试：`tests/test_admin_events_endpoint.py` 增加 target 过滤测试（7 项）；`tests/test_console_admin_events.py`
  增加目标事件加载 / 空结果 / 错误测试（6 项）；`test_console_token_summary.py` 与 `test_console_operations.py`
  补抽屉区块与加载 stub；资源版本 `console-redesign-170`。

## 219. 第二百零六轮（2027-01-01）：操作记录目标可点击打开详情

- 新增 `parseAuditTarget(action, target)`：解析 `service#id`（正整数），仅对 `key.*`（service 在 `SERVICE_META`）与
  `token.*`（`SERVICE_META` 或 `mysearch`）返回 `{kind, service, id}`；`openAuditEventTarget(kind, service, id)`
  调用 `openKeyDetail` / `openTokenDetail`。`renderAdminEventRow` 将可解析目标渲染为
  `button.admin-event-target-link`（`onclick="openAuditEventTarget(...)"`，title 提示打开详情），其余保持文本；
  新增 `.admin-event-target-link` 链接样式与 focus-visible 轮廓。
- 测试：`tests/test_console_admin_events.py` 增加目标解析 / 按钮渲染 / 非实体目标不渲染链接 / 点击分发测试
  （7 项）；资源版本 `console-redesign-171`。

## 220. 第二百零七轮（2027-01-01）：API Key 低额度筛选

- `getFilteredKeys` 新增 `filter === 'low'`：`getKeyRemaining(key)` 为有限值且 `<= 100`（与行警告阈值一致）；
  Key 筛选按钮组新增 `低额度`（`data-key-filter="low"`，title「剩余额度 ≤ 100」）；Key 池概览「可调度 Key」卡
  hint 追加「低额度 N」。
- 测试：`tests/test_console_operations.py` 增加低额度阈值 / 可调度保留测试与标记断言；`test_console_pool_glance.py`
  harness 补 `getKeyRemaining` 并断言 hint 低额度计数；资源版本 `console-redesign-172`。

## 221. QA v103（2027-01-01）：生产 321 状态复扫 r203–r207

- `raw/prod_qa_r120.py`（v103，基于 v102 增加 r203–r207 只读断言）：资产版本 `console-redesign-172`，
  新增低额度筛选与概览卡低额度提示、操作记录抽屉类别 / 搜索 / 计数、样例事件目标链接与筛选、Key 抽屉
  `#key-recent-events` 加载完成、设置弹窗「操作记录」按钮；生产 321 状态 0 问题 0 pageerror。

## 222. 窗口总结（2026-12-31 23:40–2027-01-01 03:40）：r197–r207

- 交付 r197–r207（均 commit + push + CI 成功 + 部署 122）：
  r197 `f4769a2` API Key 列表每页条数选择（资源 162）；
  r198 `8110da3` Token 改名 + Key 邮箱内联编辑（`PATCH /api/tokens/{id}` / `PATCH /api/keys/{id}`，资源 163）；
  r199 `82d0f85` API Key 多选与批量操作（`POST /api/keys/bulk`，资源 164）；
  r200 `b9942b8` API Key 按当前筛选跨页全选（资源 165）；
  r201 `2fb00f0` Token / Key 详情抽屉上一个 / 下一个导航（资源 166）；
  r202 `4041094` 池概览卡可点击下钻（资源 167）；
  r203 `e2e4b5c` 管理操作记录审计抽屉（`admin_events` + `GET /api/admin/events`，资源 168）；
  r204 `b5c9375` 操作记录类别筛选 / 搜索 + 保留 1000 条上限（资源 169）；
  r205 `66fb7be` Token / Key 抽屉「最近操作」（`GET /api/admin/events?target=`，资源 170）；
  r206 `c46ce78` 操作记录目标点击打开详情（资源 171）；
  r207 `8183dfe` API Key 低额度筛选（资源 172）。
- 生产终态：122 `mysearch-stack` 运行 `:latest` revision `8183dfe`（`8183dfe31a845842edd7562b9c6b7dc88f7f74fc`，
  `console-redesign-172`，restarts=0）；`/health` 200 / DB integrity ok；备份
  `backups/proxy-before-8183dfe-20270101-020426.db`；rollback 已删除。
- QA：v102（r202，asset 167）321 状态 0 问题 0 pageerror；v103（r207，asset 172）321 状态 0 问题 0 pageerror。
- 验证：每轮 CI `docker-publish.yml` Verify + 三镜像成功；本地控制台测试 207 项；新增后端端点测试
  `test_token_key_update_endpoints.py` 5 项、`test_key_bulk_endpoint.py` 5 项、`test_admin_events_endpoint.py` 7 项；
  ruff 每轮通过；全量本地 unittest 1748 项（2 项 `test_mcp_maintenance_limits` 为本地 venv `mcp 1.26.0` 既有 env 错误，CI 用 `mcp[cli]==1.30.0` 通过）；每轮预览冒烟与生产冒烟（`/tmp/prod_smoke_r197.py` … `r207.py`）
  通过。
- 部署序列：r197 `f4769a2`、r198 `8110da3`、r199 `82d0f85`、r200 `b9942b8`、r201 `2fb00f0`、r202 `4041094`、
  r203 `e2e4b5c`、r204 `b5c9375`、r205 `66fb7be`、r206 `c46ce78`、r207 `8183dfe`，各自单独部署；stop 时长
  r197 11s / r198 11s / r199 1m19s / r200 17s / r201 2m49s / r202 34s / r203 10m21s / r204 19s / r205 3m11s /
  r206 37s / r207 10m07s，均未 kill。
- 操作教训：`docker-publish.yml` `concurrency.cancel-in-progress: true`（上一轮 CI 未结束不要 push 下一轮）；
  stop 停滞期间不要提前 pull 下一轮镜像；生产冒烟修改类操作需在 finally 清理临时 Key；UI 冒烟中“保存后恢复”
  必须等待抽屉重开（DOM 元素替换）再填回，否则会被 `pendingMutations` 去重挡住；客户端注入样例事件需等
  `loadAdminEvents()` 完成后再调用 `renderAdminEvents()`，否则会被空响应覆盖；新增 `@media (max-width: 720px)`
  规则必须放进既有首个 720px 块（测试按首个块取移动端规则）。
- 真相：`docs/design/2026-12-27-console-overhaul.md` §209–§222；`.codex-tasks/20261227-design-overhaul/{PROGRESS.md,RESULTS.md,SUBTASKS.csv,raw/deploy-*.md}`。

## 223. 第二百零八轮（2027-01-01）：Key 抽屉单 Key 额度同步

- 前端新增 `syncKeyUsage(service, id, button)`：复用现有 `POST /api/usage/sync`（`{service, force: true, key_id}`），
  `pendingMutations` 防重复、`runWithBusyButton` 状态、结果 toast（成功 / 跳过 / 错误数；`supported === false` 显示
  detail）、`refreshAfterMutation` 后重开 Key 详情；`SERVICE_META[service].syncSupported === false` 时直接提示
  `quotaSource` 不请求。Key 详情维护动作组新增「同步此 Key 额度」按钮（不支持同步的服务不渲染）。
- 测试：`tests/test_console_resource_edit.py` 增加单 Key 同步请求体 / 成功 / 不支持 / 错误 / 禁用服务 / pending 去重
  测试（共 6 项）；资源版本 `console-redesign-173`。

## 224. 第二百零九轮（2027-01-01）：API Key 当前筛选导出 CSV

- 新增 `csvSafeCell`（`= + - @` 前缀加单引号防公式注入，含逗号 / 引号 / 换行时双引号转义）、`buildKeysCsv(keys)`
  （表头 14 列：id / service / email / key_masked / active / disabled_reason / remaining / total_used /
  total_failed / success_rate / last_used_at / usage_synced_at / usage_sync_error / created_at，缺 `key_masked`
  时用 `maskToken`，未知 remaining 留空）与 `exportFilteredKeys(service)`（按 `getFilteredKeys` 当前筛选导出，
  UTF-8 BOM、文件名 `mysearch-keys-<service>-<UTC 日期>.csv`、Blob 下载并 revoke、成功 / 空结果 toast）。
- Key 表格说明行右侧按钮组 `.key-caption-actions` 新增「导出 CSV」按钮；新增样式。
- 测试：新增 `tests/test_console_key_export.py`（5 项：单元格转义、CSV 表头 / 行 / 脱敏、下载文件名 / BOM / toast、
  空筛选警告、标记与样式）；资源版本 `console-redesign-174`。

## 225. 第二百一十轮（2027-01-01）：操作记录导出 CSV

- 抽出 `filterAdminEvents(events)` 供渲染与导出共用（类别 + 搜索过滤）；新增 `exportAdminEventsCsv()`：导出当前筛选后
  的操作记录为带 BOM 的 `mysearch-admin-events-<UTC 日期>.csv`（列 `id, created_at, action, label, target, detail`，
  复用 `csvSafeCell` 公式防注入与引号转义），空筛选提示「当前筛选没有可导出的操作记录」；操作记录抽屉动作栏新增
  「导出 CSV」按钮。
- 测试：`tests/test_console_admin_events.py` 增加按筛选导出 / 文件名 / BOM / 表头 / 公式转义 / 空筛选警告测试
  （8 项）；资源版本 `console-redesign-175`。

## 226. QA v104（2027-01-01）：生产 321 状态复扫 r208–r210

- `raw/prod_qa_r121.py`（v104，基于 v103 增加 r208–r210 只读断言）：资产版本 `console-redesign-175`，
  新增 Key 当前筛选 CSV 表头 / 行数（`buildKeysCsv`）、Key 抽屉「同步此 Key 额度」按钮 onclick、
  操作记录「导出 CSV」按钮与 `filterAdminEvents` 类别过滤；生产 321 状态 0 问题 0 pageerror。

## 227. 窗口续段总结（2027-01-01 02:30–03:20）：r208–r210

- 交付 r208–r210（均 commit + push + CI 成功 + 部署 122）：
  r208 `dfee670` Key 抽屉单 Key 额度同步（`syncKeyUsage`，资源 173）；
  r209 `938ddd1` API Key 当前筛选导出 CSV（`csvSafeCell` / `buildKeysCsv` / `exportFilteredKeys`，资源 174）；
  r210 `b62b40f` 操作记录导出 CSV（`filterAdminEvents` / `exportAdminEventsCsv`，资源 175）；
  收尾 docs 见最终 revision。
- 生产终态：122 `mysearch-stack` 运行 `:latest` revision `b62b40f`（`b62b40f0b509f9d04548bbfab8170dc98ddf15b6`，
  `console-redesign-175`，restarts=0）；`/health` 200 / DB integrity ok；备份
  `backups/proxy-before-b62b40f-20270101-025549.db`；rollback 已删除。
- QA：v104（r210，asset 175）321 状态 0 问题 0 pageerror；r208 后新增 UI 状态 axe 审计（Key/Token 抽屉、
  操作记录抽屉、批量条，明暗主题）0 违规。
- 验证：每轮 CI `docker-publish.yml` Verify + 三镜像成功；本地控制台测试 215 项；全量本地 unittest 1756 项
  （2 项 `test_mcp_maintenance_limits` 为本地 venv `mcp 1.26.0` 既有 env 错误，CI 用 `mcp[cli]==1.30.0` 通过）；
  ruff 每轮通过；每轮预览冒烟与生产冒烟 `/tmp/prod_smoke_r208.py` … `r210.py` 通过。
- 部署序列：r208 `dfee670`（stop 4m03s）、r209 `938ddd1`（stop 37s）、r210 `b62b40f`（stop 13m48s 未 kill）。
- 操作教训：`docker stop` 仍会不定时停滞 4–14 分钟，脚本不 kill；生产 CSV 导出冒烟用
  `page.expect_download()` 读取下载文件校验文件名 / BOM / 表头 / 行数；QA 脚本内嵌 JS 正则 / 字符串中的
  `\r\n` 需写成 `String.fromCharCode(13, 10)` 或在文件中保留双反斜杠，避免 Python 提前转义成真实换行。
- 真相：`docs/design/2026-12-27-console-overhaul.md` §209–§227；`.codex-tasks/20261227-design-overhaul/{PROGRESS.md,RESULTS.md,SUBTASKS.csv,raw/deploy-*.md}`。

## 228. 第二百一十一轮（2027-01-01）：Token 当前筛选导出 CSV

- 新增 `buildTokensCsv(service, tokens)`（表头 12 列：id / service / name / token_masked / today_success / today_failed /
  today_success_rate / month_success / month_failed / month_success_rate / hour_count / created_at；token 用 `maskToken`
  脱敏、缺 token 留空、复用 `csvSafeCell` 公式防注入）与 `exportFilteredTokens(service)`（按 `getFilteredTokens` 当前
  搜索 / 排序导出，UTF-8 BOM、文件名 `mysearch-tokens-<service>-<UTC 日期>.csv`、空筛选警告「当前筛选没有可导出的 Token」、
  成功 toast「已导出 N 个 Token」）。
- 模板：Provider 工作台 Token 池与 `/mysearch` 通用 Token 表格说明行改为 `.detail-caption.key-caption-row` + 右侧
  「导出 CSV」按钮（复用 `.key-caption-actions` 样式）。
- 顺带修复 `ui_sweep` 暴露的既有布局缺陷：721–900px（移动端断点之上、rail 仍占位）时 `.usage-mix-detail` 的
  `white-space: nowrap` 把构成行撑出卡片（768 宽 overview 溢出 ~15px）——基础规则改 `white-space: normal; line-height: 1.4`
  （宽屏仍单行，768 折行），`ui_sweep` 复跑 150/150。
- 测试：新增 `tests/test_console_token_export.py`（4 项：CSV 表头 / 行 / 脱敏 / 公式转义、下载文件名 / BOM / toast、
  空筛选警告、标记存在）；资源版本 `console-redesign-176`。

## 229. 第二百一十二轮（2027-01-01）：操作记录分页与加载更多

- 后端：`get_admin_events(limit=50, target=None, offset=0)` 支持 `OFFSET`（负数 / 非法回退 0），新增
  `count_admin_events(target=None)`；`GET /api/admin/events` 新增 `offset` 查询参数（非法整数 400、负数夹取 0），
  响应扩展为 `{"events", "limit", "offset", "total"}`（`total` 为满足 `target` 过滤的记录总数）。
- 前端：操作记录抽屉新增「每页条数」下拉（`ADMIN_EVENTS_PAGE_SIZES=[50,100,200]`、`setAdminEventsLimit`），
  `loadAdminEvents({append: true})` 以 `offset=已载入条数` 追加下一页（追加失败 toast 且保留已载入行），
  `renderAdminEvents(events, total)` 记录服务端 `total`（筛选 / 搜索重渲染不丢总数），计数行显示
  「显示 N / 共 M 条（已载入 K）」，列表底部 `.admin-events-more`「加载更多（已载入 K / 共 M）」按钮（载入完隐藏）。
- 测试：`tests/test_admin_events_endpoint.py` +2（offset 分页 / total / 非法与负数、target 下 total 只计匹配）；
  `tests/test_console_admin_events.py` +3（加载更多追加与总数、每页条数切换与回退、追加失败保留列表）；
  资源版本 `console-redesign-177`。

## 230. 第二百一十三轮（2027-01-01）：操作记录时间范围筛选

- 后端：`_admin_events_where(target, hours)` 统一拼接过滤条件；`get_admin_events` / `count_admin_events` 增 `hours`
  （`created_at >= now - hours`，UTC ISO Z）；`GET /api/admin/events` 新增 `hours` 查询参数（正整数，越界夹取 720，
  非法 / 非正 400），响应加 `"hours"`（未传为 null）。
- 前端：操作记录抽屉新增「时间范围」下拉（`ADMIN_EVENTS_HOURS_OPTIONS=[0,24,168,720]`、`setAdminEventsHours`），
  表单重排为 2×2（类别 / 时间范围 / 每页条数 / 搜索），`loadAdminEvents` 在 `hours > 0` 时附加 `&hours=`。
- 测试：`tests/test_admin_events_endpoint.py` +2（hours 过滤与 total / 夹取 / 非法、hours + offset + target 组合）；
  `tests/test_console_admin_events.py` +1（时间范围请求参数与非法回退）；资源版本 `console-redesign-178`。

## 231. 第二百一十四轮（2027-01-01）：调用日志月份（UTC）原生输入

- 调用日志弹层筛选栏新增「月份（UTC）」原生 `<input type="month" id="usage-logs-month">`（此前 `month` 只能经命令面板
  / 深链进入）：`applyUsageLogsFilters` 读取并校验 `^\d{4}-\d{2}$`（非法忽略），`openUsageLogs` / `resetUsageLogsFilters` /
  `clearUsageLogsScope('month')` 同步回填 / 清空输入；存在日期过滤时月份输入置灰（title 提示移除日期）并清空月份，
  月份生效时日期输入置灰（沿用既有互斥逻辑）；CSS 为 `input[type="month"]` 补 `color-scheme` 与移动端 44px 触控高度。
- 测试：`tests/test_console_usage_logs.py` +1（月份输入回填 / 应用 / 非法忽略 / 与日期互斥 / chip 与重置清空，26 项）；
  资源版本 `console-redesign-179`。

## 232. 第二百一十五轮（2027-01-01）：操作记录类别服务端过滤 + 移动端调用日志弹层滚动修复

- 后端：`_admin_events_where(target, hours, category)` 增加类别条件（`key.` / `token.` / `settings.` 前缀 LIKE，
  `system` 为其外全部动作，常量 `ADMIN_EVENT_CATEGORIES`）；`get_admin_events` / `count_admin_events` 增 `category`；
  `GET /api/admin/events` 新增 `category`（`all`/空为不过滤，非法值 400），响应加 `"category"`（未传为 null）。
- 前端：`setAdminEventFilter` 改为触发 `loadAdminEvents()`（按 `category=` 重新请求，计数 / total / 分页覆盖全部匹配记录），
  `filterAdminEvents` 仍作用于已载入记录（与类别条件幂等；关键字搜索仍只过滤已载入记录）。
- 修复 r214 暴露的移动端缺陷：≤720px 筛选区换行后（新增月份输入使筛选区 ~433px）调用日志弹层 `body` 被压成 0 高度、
  footer 被裁切（QA v108 在 390 宽点击日志详情超时）——移动端 `.usage-logs-dialog` 改 `overflow-y: auto`、
  `.usage-logs-body` 改 `flex: 1 0 auto; overflow: visible`（整层滚动、列表保持自然高度；桌面端保持内部滚动不变）。
- 测试：`tests/test_admin_events_endpoint.py` +1（类别过滤 / total / 分页 / 非法 400）；`tests/test_console_admin_events.py`
  过滤测试改为服务端请求断言（+ flush 辅助）、加载更多测试补类别切换；`tests/test_console_usage_logs.py` 移动端 CSS 守卫
  补弹层滚动断言；资源版本 `console-redesign-180`。

## 233. 第二百一十六轮（2027-01-01）：移动端调用日志弹层吸顶标题栏

- 承接 r215 的整层滚动：≤720px 时 `.usage-logs-head` 改 `position: sticky; top: -18px`（负边距贴齐弹层左右 / 顶部，
  `background: var(--surface-strong)` + 底边线，z-index 3），关闭按钮 `top/right: 18px`，滚动浏览日志时标题与
  「关闭」始终可达；窄屏隐藏 `.usage-logs-desc` 让出约 90px 高度（桌面端保持原样：描述可见、头部不吸顶）。
- 测试：`tests/test_console_usage_logs.py` 移动端 CSS 守卫补吸顶与描述隐藏断言；资源版本 `console-redesign-181`。

## 234. 第二百一十七轮（2027-01-01）：调用日志快捷日期（今天 / 昨天 UTC）

- `_usage_logs_modal.html` 筛选栏新增 `.usage-logs-date-shortcuts` 按钮组「今天 / 昨天」，调用
  `applyUsageLogsDateShortcut(offsetDays)`：`utcDateString(offset)` 写入 `#usage-logs-date`、清空 `#usage-logs-date-to`、
  清除 `usageLogsState.hour`（月份由 `applyUsageLogsFilters` 的日期优先规则自动清除），随后应用筛选。
- CSS：`.usage-logs-date-shortcuts` flex 底部对齐、按钮 36px（≤720px 44px 触控）。
- 测试：`tests/test_console_usage_logs.py` +1（今天 / 昨天 / 清空结束日期 / 清除小时与月份 / 非法偏移回退今天，27 项）；
  资源版本 `console-redesign-182`。

## 235. 窗口总结（2027-01-01 03:40–05:50）：r211–r217

- 交付 r211–r217（均 commit + push + CI 成功 + 部署 122）：
  r211 `49f6444` Token 当前筛选导出 CSV（Provider 工作台与 `/mysearch`，12 列脱敏 CSV；顺带修 768 宽总览「调用构成」detail
  折行溢出，`ui_sweep` 150/150，资源 176）；
  r212 `1404458` 操作记录分页与加载更多（`GET /api/admin/events` 增 `offset` 与 `total`，抽屉每页条数 50/100/200 +
  「加载更多（已载入 K / 共 M）」，资源 177）；
  r213 `6ef3e94` 操作记录时间范围筛选（`hours=` 服务端过滤 1..720、抽屉下拉、空区间提示，资源 178）；
  r214 `f671e49` 调用日志月份（UTC）原生 month 输入（与日期互斥，资源 179）；
  r215 `15ff739` 操作记录类别服务端过滤（`category=` + total 覆盖全部匹配记录，空类别提示）+
  移动端调用日志弹层整层滚动修复（≤720px 筛选区换行不再压扁 body，资源 180）；
  r216 `680dbf8` 移动端调用日志弹层吸顶标题栏（关闭按钮滚动时始终可达、窄屏隐藏长描述，资源 181）；
  r217 `4244351` 调用日志快捷日期「今天 / 昨天（UTC）」按钮（清空结束日期与小时 / 月份过滤，资源 182）。
- 生产终态（收尾 docs 前）：122 `mysearch-stack` 运行 `:latest` revision `4244351`
  （`42443513e75da39f47b7ab701b8a76505c699a8e`，`console-redesign-182`，restarts=0）；`/health` 200 / DB integrity ok；
  备份 `backups/proxy-before-4244351-20270101-053410.db`；rollback 已删除。
- QA：v105（r211，333 状态）0 问题；v106（r212）0 问题；v107（r213）0 问题；v108（r214）失败 —— 390 宽日志弹层 body 被
  新增月份输入挤压成 0 高度（产品缺陷，r215 修复）；v109（r215）失败 3 条旧断言（r203–r207 注入事件后
  `select_option("#admin-event-filter")` 期望客户端重渲染，r215 起改为服务端请求）；v110（r216，asset 181）333 状态
  0 问题 0 pageerror（含修正断言）；v111（r217，asset 182）333 状态 0 问题 0 pageerror。
- 验证：每轮 CI `docker-publish.yml` Verify + 三镜像成功；本地控制台测试 215 → 225 项；新增
  `test_console_token_export.py` 4 项，`test_admin_events_endpoint.py` 7 → 12 项，`test_console_admin_events.py` 8 → 12 项，
  `test_console_usage_logs.py` 25 → 27 项；全量本地 unittest 1756 → 1771 项全部 OK（本地 mcp 依赖已与 CI 对齐，无既有 env
  失败）；ruff 每轮通过；每轮预览冒烟（`/tmp/preview_r211.py` … `r217.py`）与生产冒烟（`/tmp/prod_smoke_r211.py` … `r217.py`）
  通过；axe 审计操作记录抽屉（1440/390 × 明暗）0 违规；弹层 320/390/768/1440 无溢出。
- 部署序列：r211 `49f6444`、r212 `1404458`、r213 `6ef3e94`、r214 `f671e49`、r215 `15ff739`、r216 `680dbf8`、
  r217 `4244351`，各自单独部署；stop 时长 r211 ~11m34s / r212 39s / r213 ~4m38s / r214 39s / r215 ~9m53s / r216 40s /
  r217 ~4m28s，均未 kill。
- 操作教训：生产 `admin_events` 为空（0 条）——相关冒烟 / QA 需按空数据分支断言（计数文本为空串、空类别 / 空时间提示、
  渲染逻辑用合成事件注入验证）；`select_option` 触发 onchange 会同步进入「正在读取」，等 `!includes('正在读取')` 即可稳定；
  r215 起类别下拉走服务端请求，对注入合成事件的客户端过滤断言需直接改 `adminEventFilter` + `renderAdminEvents(lastAdminEvents)`；
  移动端弹层（固定高度 flex 列）在筛选区换行后会压缩 body，新增筛选项后必须验证 390 宽 body 高度与首行可点。
- 真相：`docs/design/2026-12-27-console-overhaul.md` §228–§235；`.codex-tasks/20261227-design-overhaul/{PROGRESS.md,RESULTS.md,SUBTASKS.csv,raw/deploy-*.md}`。

## 236. 第二百一十八轮（2027-01-01）：死代码清理（新窗口开始）

- 删除 `console.js` 中无引用的 6 个函数：`showAlertDialog`、`scrollToCurrentPanel`、`openMySearchAccess`、
  `isSocialUpstreamManaged`、`renderSocialUpstreamKeySchedule`、`flashButtonLabel`（全仓 grep 无 JS / 模板 / 测试引用）。
- 删除 `console.css` 中无引用的类规则：`.btn-ghost`（含 `.btn-soft:hover` 合并选择器）、`.w-3` / `.h-3`、
  `.service-toggle-foot`、`.detail-panels`（含基础与两处移动端列表）、`.settings-meta-pill`、`.social-section-grid`
  （含移动端规则）、`.settings-actions`（含移动端规则）。
- 删除 `proxy/server.py` 的 `get_token_usage_scope` 与 `proxy/database.py` 的 `import_keys_from_text`（无引用）；
  顺带收敛 server.py / database.py 中多处 4 行以上连续空行（PEP8 两行）。共 -152 行。
- 行为不变：控制台 225 项、全量 unittest 1771 项、ruff、node --check、ui_sweep 150/150 通过；资源版本 `console-redesign-183`。

## 237. 第二百一十九轮（2027-01-01）：Token 列表「本月调用」排序

- `getFilteredTokens` 新增 `sort === 'month'`：按本月调用总数（`month_success + month_failed`）降序，同量按创建时间倒序；
  Provider 工作台与 `/mysearch` Token 排序控件各新增「本月调用 / 按本月调用」按钮（`data-token-sort="month"`）。
- 测试：`tests/test_console_rate_sort.py` +2（本月排序顺序、两处按钮标记，6 项）；资源版本 `console-redesign-184`。

## 238. 第二百二十轮（2027-01-01）：移动端详情抽屉吸顶标题栏

- 承接 r216 对日志弹层的处理：≤720px 时 `.detail-drawer-head` 改 `position: sticky; top: -22px`（负边距贴齐抽屉左右 /
  顶部，`background: var(--surface-strong)` + 底边线，z-index 3，`padding: 14px 22px 10px`），Token / Key / 请求诊断 /
  操作记录抽屉在滚动长内容时标题、状态副标题与「关闭」按钮始终可见；桌面端保持静态头部不变。
- 测试：新增 `tests/test_console_drawer_sticky.py`（移动端吸顶规则在首个 720 块内、桌面端不吸顶）；资源版本
  `console-redesign-185`。

## 239. 窗口续段总结（2027-01-01 06:00–07:00）：r218–r220

- 交付 r218–r220（均 commit + push + CI 成功 + 部署 122）：
  r218 `eaa16ba` 死代码清理（console.js 6 个无引用函数、console.css 8 个无引用类规则、`server.get_token_usage_scope`
  与 `database.import_keys_from_text`、收敛 4 行以上空行，共 -152 行，资源 183）；
  r219 `11e5314` Token 列表「本月调用」排序（`getFilteredTokens` `sort === 'month'`，Provider 工作台与 `/mysearch`
  排序按钮，资源 184）；
  r220 `1189b63` 移动端详情抽屉吸顶标题栏（≤720px `.detail-drawer-head` sticky，Token / Key / 诊断 / 操作记录抽屉
  滚动时标题与关闭按钮常驻；桌面端静态不变，资源 185）。
- 生产终态（收尾 docs 前）：122 `mysearch-stack` 运行 `:latest` revision `1189b63`
  （`1189b63fee41b0b02de10112c4a99f1c7051c333`，`console-redesign-185`，restarts=0）；`/health` 200 / DB integrity ok；
  备份 `backups/proxy-before-1189b63-20270101-063951.db`；rollback 已删除。
- QA：v112（r218，asset 183）333 状态 0 问题；v113（r219，asset 184）333 状态 0 问题；v114（r220，asset 185）
  333 状态 0 问题 0 pageerror（含抽屉移动端吸顶断言）。
- 验证：每轮 CI `docker-publish.yml` Verify + 三镜像成功；本地控制台测试 225 → 228 项；新增
  `tests/test_console_drawer_sticky.py` 1 项、`test_console_rate_sort.py` 4 → 6 项；全量本地 unittest 1771 → 1774 项 OK；
  ruff 每轮通过；预览冒烟 `/tmp/preview_r218.py` … `r220.py`、生产冒烟 `/tmp/prod_smoke_r218.py` … `r220.py` 通过；
  `ui_sweep` 150/150。
- 部署序列：r218 `eaa16ba`（stop ~10m13s）、r219 `11e5314`（stop 34s）、r220 `1189b63`（stop ~8m23s），均未 kill。
- 操作教训：QA / 冒烟脚本内嵌 JS 的 CSS 属性选择器优先用无引号形式 `[data-token-sort=month]`，避免 Python 字符串
  转义把 `\"` 变成语法错误；`page.evaluate` 里的引号嵌套优先单引号包裹选择器。
- 真相：`docs/design/2026-12-27-console-overhaul.md` §236–§239；`.codex-tasks/20261227-design-overhaul/{PROGRESS.md,RESULTS.md,SUBTASKS.csv,raw/deploy-*.md}`。

## 240. 第二百二十一轮（2027-01-01）：备份占用与清理旧备份

- 背景：生产 `backups/` 已有 258 个 `.db`（约 980 MB），每次部署都会再增一份，此前只能看到数量、看不到占用，也没有清理入口。
- `GET /api/system` 的 `backups` 增加 `total_bytes`（全部 `.db` 备份大小之和，目录不可用时为 0）；设置弹窗「系统与数据」的
  「最近备份」卡提示变为 `文件名 · 大小 · 共 N 个 · 合计 X`。
- 新增 `POST /api/system/backups/prune`（管理员鉴权）：JSON 体 `{"keep": 30}`，`keep` 为 1–1000 的整数（缺省 30，布尔 /
  非整数 / 越界 / 非 JSON 体返回 400）；保留 `backups/` 下按 mtime 最新的 `keep` 个 `.db`（同 mtime 按文件名倒序），删除更早的
  `.db` 及其 `-wal` / `-shm` 旁文件（其它文件不动，目录不存在时返回全 0 且不创建目录），返回
  `{"ok": true, "removed", "freed_bytes", "kept", "remaining", "failed"}` 并记录管理事件 `system.backup_prune`
  （目标 `keep=N`，摘要 `removed=… freed=… failed=…`）。
- 控制台：`database.prune_db_backups(keep)` 与端点共用排序规则；设置弹窗「系统与数据」新增「清理旧备份」按钮
  （`pruneSystemBackups`），点击先弹危险确认弹窗（`showConfirmDialog` tone=danger，说明保留最近 30 个、删除更早备份且不可恢复），
  确认后调用端点、刷新卡片与备份列表并提示「已删除 N 个旧备份，释放 X。」（无可清理时提示「没有需要清理的旧备份。」；
  有删除失败时追加「另有 M 个删除失败。」并以 error toast 提示）；`ADMIN_EVENT_LABELS` 补 `system.backup_prune` → 清理旧备份。
- 测试：`tests/test_system_endpoint.py` 7 项（total_bytes 求和、prune 需管理员、保留最新 + 旁文件清理 + 管理事件、缺省 keep=30、
  目录不存在不创建、非法 keep 400、`prune_db_backups` 校验）；`tests/test_console_system_info.py` 新增 prune 流程
  （取消不发请求 / 成功 / 无可清理 / 失败计数 / 错误与 401 / 合计提示）；`tests/test_console_admin_events.py` 补 prune 标签断言；
  资源版本 `console-redesign-186`。

## 241. 第二百二十二轮（2027-01-01）：运行版本可见（构建 revision 注入 + 系统信息显示）

- 背景：控制台「系统与数据」此前只有 Python / 平台 / 启动时间，看不到当前运行的是哪个构建；核对线上版本只能 SSH 读 OCI label。
- 构建：`Dockerfile.stack` / `proxy/Dockerfile` / `mysearch/Dockerfile` 末尾新增 `ARG GIT_REVISION=unknown` +
  `ENV MYSEARCH_REVISION=$GIT_REVISION`；`.github/workflows/docker-publish.yml` 的 Build and push 步骤新增
  `build-args: GIT_REVISION=${{ github.sha }}`（放在 labels 之后，不改变既有缓存层）。
- 后端：`build_system_payload()` 的 `runtime` 增加 `revision`（`MYSEARCH_REVISION` 去空白、截断 64 字符，未注入为空串）。
- 控制台：`renderSystemInfo` 的「运行时长」卡提示在末尾追加 ` · 版本 <前 7 位>`（`revision` 为空时不显示，`summaryCard` 统一转义）。
- 测试：`tests/test_system_endpoint.py` 新增 `test_runtime_revision_from_env`（去空白、64 字符截断、空串、未设置）；
  `tests/test_console_system_info.py` 首渲染带 revision 断言 `· 版本 d7bc00f`，无 revision 时断言不出现「版本」；
  资源版本 `console-redesign-187`。

## 242. 第二百二十三轮（2027-01-01）：重复路由装饰器与未使用兼容桩清理

- 清理：`proxy/server.py` 中 `/api/search` / `/api/extract` 各重复注册两次（4 个装饰器只留 2 个）、
  `/firecrawl/{path:path}` 的 `@app.api_route` 重复两次（只留 1 个）；同一 (method, path) 在 FastAPI 路由表里
  重复注册无功能收益，只增加路由表噪音与误导。`proxy/database.py` 删除无引用的 `check_quota` 兼容桩
  （恒返回 `(True, "")`，仓库内无任何调用方）。
- 测试：`tests/test_proxy_module_boundaries.py` 新增 `test_app_routes_have_no_duplicate_method_path_pairs`
  （遍历 `app.routes` 断言无重复 (method, path)，且 `/api/search` 仅注册一次）；无 JS / CSS / 模板改动，
  资源版本保持 `console-redesign-187`。

## 243. 第二百二十四轮（2027-01-01）：修正运行版本来源（镜像内 BUILD_REVISION 文件优先于旧容器 env）

- 缺陷（r222 上线后实测）：换容器脚本从旧容器快照 env 再 `--env-file` 传入，旧容器的 `MYSEARCH_REVISION`
  （上一版 sha）覆盖了新镜像的 `ENV`，部署 `35ca409` 后控制台仍显示「版本 07dd282」；watchtower 重建容器同样会沿用
  旧 env，env 方案在重建路径上不可靠。
- 修正：三个 Dockerfile 不再写 `ENV MYSEARCH_REVISION`，改为 `ARG GIT_REVISION` + `RUN printf '%s' "$GIT_REVISION" > /app/BUILD_REVISION`
  （文件随镜像层更新）；`server._build_revision()` 优先读 `BUILD_REVISION`（路径常量 `BUILD_REVISION_PATH`，
  即 `server.py` 上级目录），文件缺失或为空白时回退 `MYSEARCH_REVISION` 环境变量，去空白并截断 64 字符。
- 部署脚本：从旧容器快照 env 时过滤掉 `MYSEARCH_REVISION` 行（不再把旧版本号带进新容器）。
- 测试：`tests/test_system_endpoint.py` 的 `test_runtime_revision_from_env` 替换为
  `test_runtime_revision_prefers_build_file_over_env`（文件优先于过期 env、空白文件回退 env、64 字符截断、文件与 env
  都缺失为空串）；`tests/test_console_system_info.py` 不变；无 JS / CSS / 模板改动，资源版本保持 `console-redesign-187`。

## 244. 窗口总结（2027-01-01 07:00–08:20）：r221–r224

- 交付 r221–r224（均 commit + push + CI 成功 + 部署 122）：
  r221 `d7bc00f` 备份占用与清理旧备份（`/api/system` `backups.total_bytes`、「最近备份」卡「合计 X」、
  `POST /api/system/backups/prune` 保留最近 `keep` 个 `.db` 并清理更早的与 `-wal`/`-shm` 旁文件、管理事件
  `system.backup_prune`、设置弹窗「清理旧备份」危险确认流程，资源 186）；
  r222 `07dd282` 运行版本可见（Dockerfile `ARG GIT_REVISION`、CI `build-args: GIT_REVISION=${{ github.sha }}`、
  `/api/system` runtime `revision`、「运行时长」卡 `版本 <前 7 位>`，资源 187）；
  r223 `35ca409` 重复路由装饰器（`/api/search`、`/api/extract`、`/firecrawl/{path:path}` 各留 1 个）与无引用
  `database.check_quota` 兼容桩清理，新增路由唯一性回归测试（资源保持 187）；
  r224 `fdcaf01` 修正 r222 缺陷：旧容器 env 快照的 `MYSEARCH_REVISION` 覆盖新镜像 ENV（部署 35ca409 后显示「版本 07dd282」，
  watchtower 重建同样受影响）→ 改为构建时写镜像内 `/app/BUILD_REVISION` 文件，`_build_revision()` 文件优先、env 兜底，
  部署脚本快照 env 过滤 `MYSEARCH_REVISION`（资源保持 187）。
- 生产终态：122 `mysearch-stack` 运行 `:latest` revision `fdcaf01`
  （`fdcaf01999b128265f5127a33d62468fe3d1d216`，`console-redesign-187`，restarts=0）；容器 env 无 `MYSEARCH_REVISION`、
  `/app/BUILD_REVISION` = 完整 sha；`/health` 200 / MCP 406 / DB integrity ok / G2 实时搜索 ok；备份
  `backups/proxy-before-fdcaf01-20270101-080252.db`；rollback 均已删除。
- QA：v115（r221，asset 186）333 状态 0 问题；v116（r222，asset 187）333 状态 0 问题；v117（r223）未跑（被 r224 取代）；
  v118（r224）失败 4 条 `provider-month-hint`（UTC 跨月 0/0 省略成功率与旧正则冲突，非产品缺陷）；v119
  （raw/prod_qa_r136.py，asset 187）333 状态 0 问题 0 pageerror。
- 验证：每轮 CI `docker-publish.yml` Verify + 三镜像成功；本地全量 unittest 1782 → 1784 项 OK；ruff 每轮通过；
  预览冒烟 `/tmp/preview_r221.py` … `r223.py`、生产冒烟 `/tmp/prod_smoke_r221.py` … `r224.py` 通过；`ui_sweep` 150/150。
- 部署序列：r221 `d7bc00f`（stop ~1m23s）、r222 `07dd282`（stop 3s）、r223 `35ca409`（stop 24s）、r224 `fdcaf01`（stop 2s），均未 kill。
- 环境注意：本机 Chromium 自 ~08:03 起直连 `192.168.31.122` 报 `ERR_ADDRESS_UNREACHABLE`（curl 正常，
  `--no-proxy-server` 无效），r224 的生产冒烟与 QA 改走 SSH 隧道 `ssh -N -L 19874:127.0.0.1:9874 192.168.31.122`。
- 待办（未执行，需管理员决定）：生产 `backups/` 约 261 个 `.db`（约 989 MB），清理入口已上线但冒烟只验证了取消路径，
  未删除任何生产备份。
- 真相：`docs/design/2026-12-27-console-overhaul.md` §240–§244；`.codex-tasks/20261227-design-overhaul/{PROGRESS.md,RESULTS.md,SUBTASKS.csv,raw/deploy-*.md}`。

## 245. 第二百二十六轮（2027-01-01）：同步错误文案解析（JSON 错误提取可读信息）

- 背景：生产 firecrawl 477 个 Key 的 `usage_sync_error` 都是上游原始 JSON
  `{"success":false,"error":"Unauthorized: This account has been banned. …"}`，Key 详情抽屉「Key 配额」「代理统计」直接显示整段 JSON。
- 控制台新增 `formatSyncError(value)`：对以 `{` 开头的值尝试 `JSON.parse` 并提取 `error` / `message` / `detail` / `msg`
  （否则取首个字符串值）；解析失败（如上游 JSON 被 200 字符截断）时用 `/"error"\s*:\s*"([^"]+)/` 提取文案；非 JSON
  保持原文；结果超过 120 字符截断并追加 `…`；调用处仍走 `escapeHtml`。`renderKeyQuota` 的 4 个分支与 Key 抽屉
  「代理统计」的同步异常提示统一使用该函数。
- 测试：`tests/test_console_operations.py` 新增 `test_sync_error_json_is_unwrapped_for_display`（JSON 提取、截断 JSON 回退、
  非 JSON 原文、120 字符截断、抽屉 / 配额分支渲染与转义），相关用例的函数提取列表补 `formatSyncError`；资源版本
  `console-redesign-188`。

## 246. 第二百二十七轮（2027-01-01）：整池额度同步结果反馈

- 背景：Key 详情抽屉的「同步此 Key 额度」（`syncKeyUsage`）已用 toast 反馈成功 / 跳过 / 错误计数，但工作台 Live Status 的
  整池「同步额度」按钮（`syncUsage`）此前丢弃 `/api/usage/sync` 返回的 `result`，只把按钮改成「已同步」；生产 firecrawl
  477 个 Key 同步一次耗时较长且用户看不到实际同步了多少、跳过了多少、失败了多少。
- 改动：`syncUsage` 捕获响应 `result`（`requested` / `synced` / `skipped` / `errors`），成功后 toast
  `「<Provider> 额度同步完成（成功 S · 跳过 K · 错误 E · 共 N 个 Key）」`（有错误时 warn，`requested` 为 0 时省略「共 N 个 Key」）；
  `supported: false` 时提示 `detail`（缺省「<Provider> 额度同步不可用」，warn）；刷新失败仍由 `refreshAfterMutation` 单独告警。
- 测试：`tests/test_console_operations.py` 新增 `test_sync_usage_reports_result_counts_and_unsupported_detail`（计数 toast、
  有错误 warn、全部成功 success、`supported:false` detail / 缺省文案、无 `result` 字段兼容、写入失败 error 且不刷新）；
  资源版本 `console-redesign-189`。

## 247. 第二百二十八轮（2027-01-02）：MCP 工具参数说明补全（面向模型客户端的接口文档）

- 背景：`mysearch/server.py` 的六个 MCP 工具此前 `inputSchema` 只有枚举与默认值、没有任何参数 `description`，模型客户端只能靠猜
  （如 `strategy` 各档含义、`from_date` 日期格式、`max_age_seconds` 仅限显式 firecrawl、`crawl_entire_domain` 语义）。
- 改动：为 `search`（17 个参数）、`extract_url`（7）、`research`（14）、`map_site`（3）、`crawl_site`（4）的全部参数加
  `Annotated[..., Field(description=...)]` 中文说明；共享别名 `SearchModeArg` / `SearchIntentArg` / `SearchStrategyArg` 与
  `ModeField` / `IntentField` / `StrategyField` / `IncludeDomainsField` / `ExcludeDomainsField` / `AllowedXHandlesField` /
  `ExcludedXHandlesField` / `FromDateField` / `ToDateField` 提到模块级（`from __future__ import annotations` 下 FastMCP 用
  `inspect.signature(eval_str=True)` 求值，函数内局部名不可见）；`max_age_seconds` / `offset` / `max_chars` 的约束
  （`ge` / `strict`）保持不变。行为与参数校验零变化。
- 测试：`tests/test_grok_registry_and_mcp_contract.py` 新增 `test_every_tool_parameter_documents_itself`（每个工具与每个参数
  都必须有说明，`from_date` 含 `YYYY-MM-DD`，`strategy` 含 `verify`）；MCP 相关测试全部通过；`scripts/check_sync.sh`
  （openclaw 运行时 31 个文件）不受影响（`server.py` 不在打包集合内）。

## 248. 第二百二十九轮（2027-01-02）：修复 GET /api/tokens 在遗留 token service 上的 500

- 发现：对 Proxy 全部 GET 端点做非法参数模糊测试（12 个端点 × 31 种异常查询串 = 372 次请求）时，
  `GET /api/tokens`（不带 `service`）返回 500：`ValueError: unsupported service: social` —— 预览库中存在历史遗留的
  `tokens.service = 'social'` 行（当前 `create_token` 已不会产生），`list_tokens` 按 token 自身 service 分组调用
  `get_token_usage_stats(ids, service=token_service)`，而 `normalize_service` 只接受 tavily / firecrawl / exa。
- 修复：`list_tokens` 仅在 token service 属于 `SUPPORTED_SERVICES` 或 `mysearch` 时传 service 过滤；其它遗留 service
  传 `None`，只按 `token_id` 聚合（与 mysearch 通用 Token 同口径）。
- 测试：`tests/test_token_key_update_endpoints.py` 新增 `test_list_tokens_includes_legacy_service_token_without_500`
  （tavily / mysearch / 遗留 social 三种 Token 的统计与 `?service=tavily` 过滤）；修复后同一 GET 模糊测试 372 请求 0 个 5xx；
  另对 31 个写操作端点做非法 payload 模糊测试，除设计内的 503（social 模型评测需上游模式）外全部 4xx，无 5xx。
