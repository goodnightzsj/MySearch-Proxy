# MySearch Proxy Console

[English Guide](./README_EN.md) · [返回仓库](../README.md)

`proxy/` 是 MySearch 的控制台与代理层。

它不是单纯的 key 面板，而是整套 `proxy-first` 架构的中间层：

- 上游连 Tavily / Firecrawl / 可选 Social；Exa 默认停用
- 下游给 MySearch MCP、OpenClaw skill 和其他 Agent 发统一 token
- 页面里同时看 key 池、token 池、调用统计和额度信息

![MySearch Console Hero](../docs/images/mysearch-console-hero.jpg)

## 它解决什么问题

如果没有 Proxy，常见问题会很散：

- 每台客户端都要单独填 provider key
- OpenClaw 和本地 Codex 的配置容易分叉
- token、额度、调用统计没有统一入口
- 上游 provider 一旦换地址，所有客户端都要跟着改
- Social / X 这条链很难跟 Web / Docs 搜索放在一个控制平面里

`MySearch Proxy` 的目标就是把这些收回来。

## 支持的能力

自管 Key 列表按 Key/账号、调度状态、余额、调用统计和操作分列，窄窗口自动改为分区条目。点击 Key 可查看完整邮箱（抽屉内「账号邮箱」可直接编辑并保存，`PATCH /api/keys/{id}`）、隔离原因、同步错误和历史依据，抽屉维护动作提供「同步此 Key 额度」（`POST /api/usage/sync` 带 `key_id`，成功 / 跳过 / 错误数 toast 反馈，不支持时提示原因），抽屉内含「最近调用」区块（按 `key_id` 读取该 Key 近 7 天最近 5 条调用，端点 / 结果 / 失败原因均可点击下钻），并可用「查看调用日志」/「查看失败日志」打开调用日志预置 `key_id` 精确过滤（`/api/usage/logs` 按 `usage_logs.api_key_id` 过滤，仅记录 Key 的调用可筛出）；未知余额不等同于零，可调度不等同于实时健康。Tavily、Firecrawl 与显式启用的 Exa 共用此展示，Social/X 本地池在设置页使用独立的凭证、状态与恢复操作行。

### Tavily

代理入口：

- `POST /api/search`
- `POST /api/extract`

控制台能力：

- key 池
- 429 按 `Retry-After` 临时冷却并自动换用其他 key；额度耗尽会暂停，确认额度恢复后自动启用；鉴权失败需手工处理
- token 池
- 使用量同步
- 调用统计

补充说明：

- 如果上游是 `tavily-hikari`，控制台默认只读取公开的 `/api/summary`
- 只有补了 Hikari 的 admin 认证（ForwardAuth headers 或内建 admin cookie），控制台才会继续聚合 `/api/keys` 的 key / quota 细项
- [Tavily 官方错误响应](https://docs.tavily.com/documentation/api-reference/endpoint/search)：`401` 停用无效凭证，`432` 停用套餐额度受限 Key，`433` 停用按量付费额度受限 Key（`pay_as_you_go_limit`）。`429` 只按 `Retry-After` 冷却，未提供时沿用 60 秒默认值；`400/422/5xx` 不停用。
- 上游模式下 Key 池由 Hikari 等上游管理，MySearch 不会修改其 Key 或把额度不足误判为本地 `mysp-` Token 失效；额度失败返回上游池不可用 `503`。
- 本地额度同步同时计入套餐与 PAYG；套餐为零、PAYG 未知时不推断账户耗尽。恢复 `quota_exhausted` / `pay_as_you_go_limit` 必须取得禁用之后发起的同步结果，且 Key 与账户余额均为正；不能以缺失值当作余额充足。

### Firecrawl

代理入口：

- `POST /firecrawl/v2/search`
- `POST /firecrawl/v2/scrape`

控制台能力：

- key 池
- 429 按 `Retry-After` 临时冷却并自动换用其他 key；额度耗尽暂停后可在 credits 同步确认正余额时恢复，鉴权失败需手工处理
- token 池
- credits 同步
- 调用统计

Firecrawl 错误分类依据 [官方认证代码](https://github.com/firecrawl/firecrawl/blob/9ae2451b39dd986bddd9889d6693e8b79d273921/apps/api/src/controllers/auth.ts)、[额度与赞助验证代码](https://github.com/firecrawl/firecrawl/blob/9ae2451b39dd986bddd9889d6693e8b79d273921/apps/api/src/routes/shared.ts) 和 [请求错误码](https://github.com/firecrawl/firecrawl/blob/9ae2451b39dd986bddd9889d6693e8b79d273921/apps/api/src/lib/error.ts)：

- 验证过期 `sponsor_verification_expired`、未验证的 50 点额度用尽 `unverified_credit_limit_reached`、持有人封禁、账户封禁：停用当前 Key 并尝试其他 Key。控制台列表与详情显示原因、处理建议和脱敏上游信息；解决上游问题后需手动启用。
- 无效凭证、普通额度不足仍使用既有停用策略；普通 429 仅冷却。IP 白名单、接口/格式限制、目标网站拒绝、抓取/任务错误和临时服务故障不永久停用 Key，错误响应保留上游 code/error/message。
- 未识别的 403 不自动停用；不扫描历史日志，不新增数据库字段。额度同步错误仍单独展示，搜索/抓取请求的 Key 调度由代理池处理。只有明确 `quota_exhausted` 且有禁用时间、同步确认 credits 为正的 Key 可自动恢复；验证/封禁不可据此恢复。

### Exa

默认 `MYSEARCH_EXA_ENABLED=false`：工作台与接入卡片隐藏，两个代理入口完成既有鉴权后返回 HTTP 503 / `provider_disabled`，不选 Key、不向上游发送。Key、Token、调用与隔离历史保留，管理 API 的历史查询仍可用；`/api/stats.meta.exa_enabled` 明确报告策略。恢复前确认上游权限与余额，并在 runtime / Proxy 两端同时设置 `true`。以下调度行为仅适用于显式启用后。

代理入口：

- `POST /exa/search`
- `POST /exa/contents`（复用同一鉴权、key 轮换、错误分类和用量日志）

控制台能力：

- key 池
- 429 按 `Retry-After` 临时冷却并自动换用其他 key；额度耗尽或明确鉴权失败会停用，需手工恢复
- token 池
- 调用统计

说明：

- Exa 显式启用后在控制台里支持接入和分发
- 实时官方额度暂时无法查询，所以页面会明确标注这一点
- [Exa 官方错误码](https://exa.ai/docs/admin/error-codes) 使用 HTTP 状态与 `tag` 联合判断：`401/INVALID_API_KEY`、`402/NO_MORE_CREDITS` 停用；`402/API_KEY_BUDGET_EXCEEDED` 和 `402/TEAM_BUDGET_EXCEEDED` 分别记录 Key/团队预算耗尽原因并停用。`429/RATE_LIMIT_EXCEEDED` 临时冷却。
- `403/TEAM_BLOCKED` 表示团队撤权或端点禁止。Proxy 将本次 `search` / `contents` 隔离到该 Key 的 `blocked_operations`，随后轮转到同池其他合格 Key；其他端点仍可调度。限制在刷新和重启后保留，普通成功响应不会清除。控制台显示“部分端点受限”或“端点受限”；上游权限恢复后点击“恢复端点”，或通过既有 toggle 接口传 `active=1` 显式恢复。
- `403/FEATURE_DISABLED`、`PROHIBITED_CONTENT`、`CONTENT_FILTER_ERROR` 只影响当前功能或内容，不停用整把 Key；`X402_*`/`MPP_*` 支付错误不等同 API Key 额度耗尽。请求参数、服务过载和 `200` 响应里的单 URL 抓取失败也不永久停用。

三平台共用 `mysearch/errors.py` 的分类，Proxy 沿用 SQLite 持久化停用原因，直连 MySearch/OpenClaw 沿用进程内隔离至显式 reload。不回扫历史日志；界面显示中文原因与脱敏上游详情。手工停用、鉴权、封禁、验证和无法确认来源的历史停用不自动恢复；额度同步不得覆盖这些原因。后台仅同步启用或额度暂停项，手动强制同步仍可用于诊断；Exa 无官方额度同步，保持显式恢复。普通池刷新不废弃在途结果，显式管理重置仍保护新状态不被旧请求覆盖。

本地 Tavily/Firecrawl/Exa 共用同一调度池：必须 `active=1` 且冷却已结束，Exa 还需本次操作未被隔离。新导入或手动恢复只代表允许调度，不代表已通过最新验证；真实调用更新状态，不新增收费轮检。全池不可用时明确返回 `503`，仅限流时保留 `429/Retry-After`，不会把上游池失败变成下游 `mysp-` Token 失效。操作限制仅在 Proxy 管理的池中持久化，直连模式不会因此全局停用 Key。

`api_keys.blocked_operations` 通过既有启动迁移新增，保留历史数据。管理 API 将其返回为对象（操作名对应 `reason/detail/blocked_at`），Exa 另返回当前 `available_operations`。新代码部署需重启 Proxy；旧版本可以读取新增列，但不执行操作隔离，因此回退旧代码会失去这项保护。既有内存池按单 Proxy 进程使用，生产与 bench 的独立数据库不自动同步。

### MySearch 通用 token

控制台能力：

- 创建 `mysp-` 开头的 MySearch token
- 一次接通 Tavily / Firecrawl / Exa
- 给 `mysearch/.env` 和 OpenClaw skill 直接复用
- 记录这类 token 的调用统计

当前策略：

- 默认关闭 token 小时 / 日 / 月限流
- token 只做鉴权与统计，不做配额拦截

### Social / X

上游结构化 `429/upstream_quota_exhausted` 表示模型路由额度不足，不是 gateway client key 失效。Proxy 与 standalone 均按上游地址、响应路径和模型冷却：优先 `Retry-After`，缺省 300 秒；到期一个请求探测恢复，其余请求等待，成功后解除。同 key 的其他模型与备用模型仍可尝试，`model_recovery` 健康字段显示模型与剩余冷却时间。Proxy 使用既有 SQLite schedule 持久化此状态；standalone 仍为进程内状态。该类 HTTP 错误的 `detail` 保留 `{code, message}` 结构和 `Retry-After`，避免下游再次误隔离连接 Key；其他错误的既有格式不变。

普通 `quota_exhausted` 与鉴权隔离仍需显式恢复，升级不会把旧的无到期隔离直接解封。普通设置保存、只改模型或同值重填凭证不清空隔离；只有实际切换上游身份、替换/显式清空凭证池才重置。乱序的临时限流不能覆盖永久隔离或缩短已有冷却。超时/SOCKS/5xx 不永久停用 key。

代理入口：

- `GET /social/health`
- `POST /social/search`

控制台能力：

- 明确选择互斥的“本地模式”或“上游模式”
- 本地模式：独立 Base URL、Responses Path、本地 Social/X key 池轮询、可调度数量/隔离原因展示、单 key 立即恢复与整池替换
- 本地 Social/X 沿用 `settings` 中的隔离/冷却记录筛选可调度 Key，真实调用失败后更新并持久化；没有另建 `api_keys.active` 池。上游模式仅管理连接上游的 client key，上游账号池仍由上游管理。
- 上游模式：上游 Base URL、client key 池和 grok2api Admin 对接；不会读取本地模式 Key
- gateway token 管理
- grok2api v3 管理员会话与 v2 legacy app key 对接
- v3 账号可用性、请求统计与 v2 token 状态展示

Social/X 模式保存在 Proxy 的 `settings` 表中。旧配置没有 `social_mode` 时，有 Admin 凭证默认进入上游模式，否则按本地模式兼容读取旧的 `social_upstream_api_key`。grok2api v3 的推理与管理凭据相互独立：`g2a_` client key 调用 `POST /v1/responses`；管理员用户名/密码只用于登录 `/api/admin/v1/auth/login` 并读取 `/accounts/summary`、`/dashboard`，不能替代 client key。

### 持续评测与自动选模

上游模式复用已有后台任务：每 6 小时一轮真实搜索评测，默认每 24 小时先调用 grok2api 的 `POST /api/admin/v1/models/sync`，必须收到 SSE `complete` 才记同步成功，然后分页读取模型目录。单轮最多 8 个候选、每次 40 秒、整轮 600 秒；主备优先，其余按最久未测试顺序轮换。三个固定搜索题目按轮次轮换，同轮所有模型用同题。同步会调用 grok2api 的全账号模型发现功能，账号很多时可能触及 180 秒同步预算；超时会明确记账，不冒充同步完成。

筛选保留 Grok 文本模型及 `Console/`、`Build/`、`Web/` 路由 ID，排除图像、视频、语音、嵌入等模型。HTTP 200 不代表搜索通过：必须有命名的 X 搜索工具调用、上游结构化 citation，且至少一条与引用匹配的帖子具有非空正文，只有引用的空壳结果不合格。使用与 `/social/search` 相同的提示词和结果归一化；不改用户显式指定的请求模型，不把 Tavily 降级计为 Grok 成功。只凭这些自动证据不能证明内容事实准确或完整相关。

管理目录失败时记录 `admin_catalog_failed` 并继续读取公共目录；目录漏报不能证明配置主备已下线，主备仍参加真实探测。目录降级有明确 warning，不等于同步成功。

选模窗口为最近 14 天、每模型最多 20 次：至少 3 次成功且成功样本跨 12 小时，成功率 ≥80%，最近一次成功且不超过 12 小时，成功响应 p90 ≤40 秒。合格者先比成功率，再比 p90；替换仍合格的主模型需成功率至少提高 10 个百分点，或成功率不降且 p90 至少降低 20%。无合格候选、整轮全失败或评测期间配置变化时保留现有主备。只有一个合格者时备用留空，不悄悄恢复内置备用。当前 `probe_version=2`；旧规则样本保留为 `unscored_samples`，不能用于新规则晋级，需重新积累观察窗口。

`timeout`、`network_socks`、`network_error`、鉴权/限流、上游错误和 `search_evidence_missing` 分开记录；网络失败降低该链路实用成功率，但不宣称模型本身无搜索能力，也不修改 OpenClash 或账号状态。统计存于现有 SQLite `settings.social_model_selection_state`，容器重启后保留；不保存响应正文或凭证。Linux/macOS 数据卷文件锁防止重复评测，主备与证据用单事务发布，配置变更做并发校验。

管理员可用 `GET /api/settings/social/models` 查看同步结果、逐轮探测与排名，`POST /api/settings/social/models/refresh` 立即触发一轮“同步→评测→选择”（需要为请求留出 600 秒；不会绕过跨时间样本门槛）。`SOCIAL_MODEL_REFRESH_TTL_SECONDS=0` 关闭自动同步与自动评测；手动触发仍可用。观察结果应至少覆盖几天，12 小时只是上线门槛，不是长期统计结论。旧的 `scripts/refresh_grok_models.py --apply` 是单次应急工具，不使用跨轮门槛，不应与自动评测同时运行。

同步协议依据：[grok2api 模型页调用](https://github.com/chenyme/grok2api/blob/7c889a960e2638341b4dae9a5c81af0e0f38c87f/frontend/src/entities/model/model-api.ts)、[同步接口](https://github.com/chenyme/grok2api/blob/7c889a960e2638341b4dae9a5c81af0e0f38c87f/backend/internal/transport/http/model/handler.go)。本功能不主动修改上游模型的启用状态或路由绑定。

独立质量实验可使用 `scripts/benchmark_grok_search.py`：在已配置 Proxy 环境中传 `--cases-json` 和 `--models` 捕获真实响应，或本地传 `--replay capture.jsonl` 离线重放。每轮最多 6 个题目/模型组合，单次 40 秒，401/403/429 立即中止该轮；输出公开题目的原始成功响应，勿用私人查询。不会写选模历史或主备配置。每轮应冻结新的题集，再看响应；旧题用于回归，不作为新题。`probe_ok` 只表示基本搜索交付，过滤检查另看 `constraint_violations` 和 `constraint_unknown`：匿名引用作者及模型自报日期不是独立验证证据，畸形响应按失败记录，不中断后续回放。

## 当前推荐用法

推荐你把它当成统一入口，而不是单独使用某一个 provider 工作台。

标准链路：

```text
上游 provider
  -> MySearch Proxy
     -> 生成 mysp- token
        -> MySearch MCP / OpenClaw skill / 其他 Agent
```

客户端只需要：

```env
MYSEARCH_PROXY_BASE_URL=https://your-mysearch-proxy.example.com
MYSEARCH_PROXY_API_KEY=mysp-...
```

## 控制台刷新性能（已优化）

为避免页面每次刷新都被远程额度同步拖慢，控制台现在默认采用：

- `/api/stats` 快速返回（短缓存）；支持重复 `service` 参数，例如 `?service=exa&service=mysearch`，只构建所选分区；省略时保留全量合同
- 额度同步改为手动触发（或后台节流同步）
- 写操作后前端会强制刷新，避免读到旧缓存

关键环境变量：

```env
STATS_CACHE_TTL_SECONDS=8
DASHBOARD_AUTO_SYNC_ON_STATS=0
DASHBOARD_BACKGROUND_SYNC_ON_STATS=1
DASHBOARD_BACKGROUND_SYNC_MIN_INTERVAL_SECONDS=45
```

说明：

- 如果你更看重“每次刷新都立刻拉最新额度”，可设 `DASHBOARD_AUTO_SYNC_ON_STATS=1`。
- 默认推荐保持 `0`，然后在页面点击“同步额度”按钮做显式刷新。

## 请求诊断

顶栏“请求诊断”显示当前 provider 的逻辑工具请求、实际上游尝试、失败原因与延迟；逻辑请求结果筛选覆盖全部 outcome（success / empty / degraded / unavailable / error / deadline / cancelled）；展开请求可查看两层关联。MySearch 页显示所有 provider。逻辑请求和物理尝试分别计数，避免将重试或 key 轮换误算成多个用户请求；「物理尝试」汇总新增「按 Provider 分布」（仅在全部 Provider 范围显示：按尝试次数倒序，每项显示 Provider、次数与成功率（有降级时附降级数），title 显示成功 / 失败 / 降级明细；tavily / firecrawl / exa / social 可点击切换 Provider 范围）；未知用量明确标注，保留各 provider 原单位；展开的逻辑请求中 Request ID 与运行时调用 Call ID 旁提供「复制」按钮，物理尝试卡片中的 Request ID / Call ID 同样各带「复制」按钮（缺失 ID 时显示「未关联」且不显示按钮）。「Provider 范围」下拉可切换 全部 provider / Tavily / Firecrawl / Exa / Social / X，切换后抽屉标题、hash 与「调用日志」/「失败日志」按钮的服务范围同步更新；抽屉动作区「复制链接」复制当前诊断深链（`#/diagnostics?service=&hours=&outcome=&q=&limit=`），「调用日志」/「失败日志」按当前诊断时间范围与服务范围（总览为全部服务）打开调用日志（前者不限定结果，后者预置 `result=failed`）；「复制摘要」复制当前诊断的纯文本摘要（Provider 范围、时间窗口、逻辑请求与物理尝试的数量 / 成功 / 失败 / 成功率 / 降级 / p50 / p95、物理尝试按 Provider 分布（每项含次数、成功率，有失败时附失败数），以及各自前 5 个失败原因），数据尚未加载时提示「诊断数据尚未加载。」。「结果分布」与「失败原因」标签可点击：分别回填「逻辑请求结果」下拉或关键字输入框并重新加载诊断；最近逻辑请求为空且存在结果 / 关键字筛选时提示「当前筛选暂无记录」并提供「清除筛选」按钮（清空结果与关键字后重载）；存在结果且带结果 / 关键字筛选时顶部说明行同样提供「清除筛选」按钮；无筛选时仅提示「当前范围暂无记录」且不显示清除按钮。

Firecrawl crawl 轮询的 `creditsUsed` 为作业累计快照，不作为单次请求用量求和；没有独立用量时显示未知。旧版本已保存的累计值不自动改写，诊断汇总不能代替账单。

- `POST /api/mysearch/requests` 使用既有 `mysp-` token 上报终态；相同 token/request ID 的相同内容可重放，不同内容返回 409。
- `GET /api/diagnostics` 需要管理员认证；支持 `service`、`hours=1..720`、`limit=1..100`、`outcome` 和 `q`（最长 100 字符，不区分大小写按字面子串匹配 tool / request_id / outcome / failure_reason）。结果与关键字筛选在截取最近逻辑请求前执行，汇总和物理尝试仍按时间范围与 provider 统计。与原有 `/api/stats`、`usage_logs` 统计分开。
- 诊断表仅保存白名单字段，不保存 query、URL、正文或凭证。逻辑耗时不含上报等待；Proxy 物理尝试包含实际重试和 key 切换。历史上游未返回的费用无法补算，现有记录没有自动清理策略。

设置加载失败时保持表单禁用并可重试；写入成功但刷新失败会明确提示，不诱导重复提交。密码变更和已有服务器会话恢复后清除浏览器中的旧明文密码。

诊断抽屉可选择近 1 小时、24 小时、7 天或 30 天，筛选逻辑请求结果，按关键字（tool / request_id / 失败原因，回车生效）过滤最近逻辑请求列表，并可选择显示条数（20 / 50 / 100，默认 20；摘要提示中的「明细最多 N 条」随之更新）。「结果分布」与「失败原因」标签中与当前筛选匹配的标签高亮（`aria-pressed`）。请求摘要显示最慢已记录子阶段，排除覆盖整个请求的外层阶段；缺失或截断会明确标注，各阶段可能重叠，不能相加推算总耗时。

## 部署

### 方式 A：直接跑 Docker Hub 镜像

```bash
mkdir -p mysearch-proxy-data
export ADMIN_PASSWORD="$(openssl rand -base64 24)"

docker run -d \
  --name mysearch-proxy \
  --restart unless-stopped \
  -p 9874:9874 \
  -e ADMIN_PASSWORD="$ADMIN_PASSWORD" \
  -v $(pwd)/mysearch-proxy-data:/data \
  skernelx/mysearch-proxy:latest
```

访问：

```text
http://localhost:9874
```

### 方式 B：docker compose

```bash
cd proxy
docker compose up -d
```

需要保留完整仓库：独立 Proxy 镜像也使用 `mysearch/` 中的共享模块，Compose 会以仓库根目录作为构建上下文。手动构建同样从仓库根目录执行：

```bash
docker build -f proxy/Dockerfile -t mysearch-proxy:local .
```

### 方式 C：仓库根目录一套部署 `proxy + mysearch`

```bash
cd /path/to/MySearch-Proxy
docker compose up -d
```

这套 compose 现在会自动通过 `MYSEARCH_PROXY_BOOTSTRAP_TOKEN` 给 `mysearch` 创建或复用一个专用的 `mysp-` token，不需要再手动先创建 MySearch 通用 token 才能拉起远程 MCP。首次进入控制台后，仍然只需要补 provider 配置和 usage sync。

启动后：

- 控制台：`http://localhost:9874`
- MySearch MCP：`http://localhost:8000/mcp`

### 方式 D：单容器一体化镜像

```bash
export ADMIN_PASSWORD="$(openssl rand -base64 24)"
export MYSEARCH_PROXY_BOOTSTRAP_TOKEN="$(openssl rand -base64 32)"

docker run -d \
  --name mysearch-stack \
  --restart unless-stopped \
  -p 9874:9874 \
  -p 8000:8000 \
  -e ADMIN_PASSWORD="$ADMIN_PASSWORD" \
  -e MYSEARCH_PROXY_BOOTSTRAP_TOKEN="$MYSEARCH_PROXY_BOOTSTRAP_TOKEN" \
  -v $(pwd)/mysearch-proxy-data:/data \
  skernelx/mysearch-stack:latest
```

这个镜像会在同一个容器里同时启动 `proxy` 和 `mysearch`，并通过本地回环地址自动完成 token bootstrap。适合你更看重“部署步骤最少”而不是“服务边界最清晰”的场景。

默认情况下，`proxy` 会对外监听 `9874`，`mysearch` 会对外监听 `8000/mcp`；`mysearch` 自己仍然通过容器内 `127.0.0.1:9874` 回连 Proxy。

### 方式 E：本地源码运行

```bash
cd proxy
pip install -r requirements.txt
ADMIN_PASSWORD="$(openssl rand -base64 24)" uvicorn server:app --host 0.0.0.0 --port 9874
```

## 首次初始化建议

第一次打开页面后，按这个顺序做最稳：

1. 用 `ADMIN_PASSWORD` 登录控制台
2. 添加 Tavily / Firecrawl / Exa 的上游 key
3. 如果你要 Social / X，再补它的 upstream 配置
4. 执行一轮 usage sync
5. 创建 MySearch 通用 token
6. 把 `MYSEARCH_PROXY_BASE_URL` 和 `MYSEARCH_PROXY_API_KEY` 填给客户端

当前控制台已经带密码登录，不再适合匿名裸放在公网。

持久化目录现在统一建议挂到 `/data`。无论你跑独立 `mysearch-proxy` 还是单容器 `mysearch-stack`，都保持 `-v ...:/data`，不要再混用 `/app/data` 和 `/app/proxy/data`，否则升级重建容器时会像“数据丢失”，实际只是读到了另一份空 SQLite。

## 下游怎么接

### 给 `mysearch/` MCP

```env
MYSEARCH_PROXY_BASE_URL=https://your-mysearch-proxy.example.com
MYSEARCH_PROXY_API_KEY=mysp-...
```

### 给 OpenClaw skill

```json
{
  "skills": {
    "entries": {
      "mysearch": {
        "enabled": true,
        "env": {
          "MYSEARCH_PROXY_BASE_URL": "https://your-mysearch-proxy.example.com",
          "MYSEARCH_PROXY_API_KEY": "mysp-..."
        }
      }
    }
  }
}
```

## 页面与数据

控制台以「工作台」组织：左侧是工作台导航（总览 / Tavily / Exa / Firecrawl / Social / X），右侧一次只展开当前工作台：

- 总览：有告警时标签页标题显示 `(N) MySearch Proxy Console`；服务区顶部提供「工作台 / 用量趋势 / 活跃度 / 调用构成 / 最近调用 / MySearch 接入」快速跳转条（点击平滑滚动到对应区块，尊重 reduced-motion）；顶部全局摘要条的「今日调用」「今日成功率」「本月调用」为可点击卡片，分别打开今日（UTC）全部调用日志、今日失败日志（今日有失败时，否则全部日志）与本月（UTC）调用日志（本月卡片提示展示成功 / 失败数与成功率，不含上游后台历史总量的说明放在 title）；跨工作台状态提醒、近 7 天失败原因、各工作台卡片（含近 14 天用量 sparkline）、全站用量趋势（7 / 14 / 30 天，带上一周期环比与「上期」空心柱对照，摘要行显示合计、环比、平均（次/日 或 次/小时）、成功率、失败次数与峰值，数据表列包含 时间 / 成功 / 失败 / 合计 / 成功率（无样本显示 `—`），在有空心柱时追加「上期」列；同一开关可切「24 小时」按本地时区小时看，带「较前 24 小时」环比）、近 28 天活跃度热力图（7 天 × 24 小时、本地时区、色阶与最活跃时段，方向键可逐格查看，可展开数据表查看非零时段）、近 7 天调用构成（按服务 / 端点 / Token / API Key 排行，占比条 + 成功/失败 + 每行成功率 + p50 / p95 + 较前 7 天环比，点击服务行进入工作台；按 Key 行点击打开调用日志并预置 `key_id` 过滤 chip）、跨工作台最近调用（窗口聚合 + 最近 10 条）与 MySearch 接入条
- Provider 工作台（Tavily / Exa / Firecrawl）：概览、Token、API Key 三个分区，概览里含用量趋势（7 / 14 / 30 天或 24 小时）、近 28 天活跃度热力图、近 7 天失败原因（有失败时显示，chip 为只读标签）与最近调用（近 7 天汇总 + p50 / p95 耗时 + 最近 10 条，卡片头可直达请求诊断）；「今日代理调用」「本月代理调用」卡片可点击，分别打开该工作台今日（UTC）与本月（UTC）调用日志；「Key 池状态」/ Exa「Token 池状态」/ Tavily upstream「本地回退 Key」卡片点击切换到对应 Token / API Key 分区（「本月代理调用」提示展示本月成功 / 失败数与成功率；Tavily upstream 分支同样提供本月卡片；Firecrawl / Tavily upstream 与 Exa 均有「今日成功率」卡片（无样本显示「暂无」），在今日有失败时打开今日失败日志，否则打开今日调用日志）；Token 池概览卡「今日调用」在今日有样本时提示成功率（成功率 X% · 小时 H · 本月 M），点击打开该服务今日调用日志；Key 池概览卡「可调度 Key」在 Key 有累计样本时提示累计成功率，并提示低额度 Key 数量（剩余额度 ≤ 100），点击筛选可调度 Key 并滚动到列表，「同步异常」卡点击筛选同步异常 Key；Token 列表支持搜索与排序（失败优先 / 成功率低（按本月成功率从低到高，无样本排后）/ 活跃度 / 今日调用 / 本月调用 / 名称），表格说明行右侧「导出 CSV」把当前筛选结果导出为带 BOM 的 `mysearch-tokens-<service>-<UTC 日期>.csv`（列为 id / service / name / token_masked / today_success / today_failed / today_success_rate / month_success / month_failed / month_success_rate / hour_count / created_at，只含脱敏 Token，公式前缀单元格前置单引号；`/mysearch` 页通用 Token 同样可导出 `mysearch-tokens-mysearch-<UTC 日期>.csv`），API Key 列表支持筛选（全部 / 待处理 / 可调度 / 禁用 / 异常 / 低额度（剩余额度 ≤ 100））与排序（异常优先 / 成功率低（按累计成功率从低到高，无样本排后）/ 最近使用 / 成功调用 / 低额度优先），分页底栏支持每页 5 / 10 / 20 / 50 / 100 条（默认桌面 20、移动端 5，切换后回到第 1 页）；Key 行首与表头支持多选（跨页保留、自动清理已不存在的 Key，表头全选仅作用于当前页并显示部分选中态），选中后显示批量操作条：全选本页 / 取消本页、启用、禁用、删除（二次确认）与清除选择，表格上方「导出 CSV」把当前筛选结果导出为带 BOM 的 UTF-8 CSV（`mysearch-keys-<service>-<UTC 日期>.csv`，列为 id / service / email / key_masked / active / disabled_reason / remaining / total_used / total_failed / success_rate / last_used_at / usage_synced_at / usage_sync_error / created_at，只含脱敏 Key，公式前缀单元格前置单引号），「全选筛选结果（N）」按当前筛选条件跨页全选 / 取消（无匹配时禁用）；批量启用会清除冷却、隔离原因与端点限制，批量禁用记为 `manual`，操作后刷新列表（启用 / 禁用保留选择，删除清空选择）；Token 行显示今日 / 本月调用数（有样本时附成功率）与小时调用数，Token 详情抽屉支持直接修改「备注名称」（`PATCH /api/tokens/{id}`，最长 120 字符，保存后刷新标题），今日 / 本月成功指标提示与「代理统计」的今日 / 本月成功率卡片同样附成功率；API Key 行在成功 / 失败计数旁显示成功率，Key 详情抽屉的成功调用指标提示与「代理统计」卡片同样展示成功率（无样本时隐藏 / 显示 `—`）
- 同步错误展示：Key 详情抽屉「Key 配额」「代理统计」与 Key 行额度提示里的 `usage_sync_error` 若为 JSON（如上游 `{"success":false,"error":"Unauthorized: …"}`）会提取 `error` / `message` / `detail` / `msg`（或首个字符串值）显示，被截断的 JSON 退而提取 `"error": "…"` 文案，非 JSON 保持原文；文案超过 120 字符截断并加 `…`，统一 HTML 转义
- Social / X：状态（状态面板在非完整模式下只列当前状态 / 搜索转发 / 客户端访问 / 后台状态，不再重复顶部概览卡的工作模式、可调度 Key、客户端 Token 数与 Token 来源；完整模式下保留上游指标网格，摘要只列当前状态 / 客户端访问 / 管理接口 / 搜索转发；含 Social 用量趋势、活跃度热力图、近 7 天失败原因与最近调用）与接线两个分区
- 命令面板：`⌘K` / `Ctrl+K` 或导航栏「搜索」按钮打开，可切换工作台与分区、执行刷新 / 主题 / 趋势视图切换（按日 ↔ 24 小时）/ 调用构成维度切换（按服务 → 按端点 → 按 Token，仅控制台）/ 设置（含 Tavily / Social 独立设置入口）/ 请求诊断 / 调用日志 / 失败日志（预置 `result=failed`）/ 今日调用日志与昨日调用日志（按 UTC 日期 `date=YYYY-MM-DD`）/ 慢调用日志（`sort=slowest`）/ 失败优先日志（`sort=failed`）/ 今日失败日志（`date=<今日 UTC>&result=failed`）/ 本月调用日志（`month=<本月 UTC>`）/ 本月失败日志（`month=<本月 UTC>&result=failed`）/ 复制当前视图链接 / 回到页面顶部，并按名称直达 Token 与 API Key 详情（`/mysearch` 页可直达 MySearch Token）；空查询时最近执行过的命令（最多 5 个，localStorage `mysearch_proxy_palette_recent`）以「最近使用」分组置顶
- 快捷键说明：按 `?` 或命令面板「查看键盘快捷键」打开快捷键对照表（`Esc` 关闭）；非输入状态且无弹层时按 `L` 直接打开调用日志、按 `D` 直接打开请求诊断（`/mysearch` 同样可用）；调用日志或请求诊断弹层位于最顶层且焦点不在输入框时按 `/` 聚焦并全选关键字搜索框（请求诊断抽屉无关键字输入框时不响应）
- 移动端顶栏：窄屏（≤720px）隐藏品牌 kicker「SEARCH CONTROL PLANE」，标题「MySearch Proxy」单行显示（15px、不换行），品牌与图标按钮间距收紧，避免标题折成三行
- 回到顶部：页面滚动超过 600px 后右下角出现悬浮「↑」按钮，点击平滑回到顶部（`prefers-reduced-motion` 时瞬时）；按钮位于 `#dashboard` 内，弹层打开时随 inert 失效
- 界面偏好重置：设置弹窗「控制台」tab 底部「重置界面偏好」清除本机浏览器里的主题 / 趋势范围与视图 / 调用构成维度与时间范围 / 自动刷新与间隔 / 当前工作台 / 命令面板最近使用后重载页面，不影响密码、Token 与 Key
- 系统与数据：设置弹窗「控制台」tab 底部显示数据库大小（含 usage_logs / tokens / keys 行数）、请求诊断记录行数、最近备份（文件名 / 大小 / 时间 / 数量 / 合计占用，数据目录 `backups` 下按修改时间取最新）与运行时长（Python 版本 / 平台 / 启动时间；镜像构建时由 `GIT_REVISION` 写入镜像内 `BUILD_REVISION` 文件后附带「版本 <前 7 位>」），卡片下方列出最近 5 个备份文件（名称 / 大小 / 时间，无备份时隐藏），可点「立即备份」在线创建一份 `backups/proxy-manual-<UTC 时间>.db`（同秒重名加 `-2` 后缀，写入后做 `PRAGMA integrity_check`，完成后自动刷新卡片与备份列表并提示文件名）、「清理旧备份」（危险确认弹窗后保留最近 30 个 `.db` 备份，删除更早的备份及其 `-wal` / `-shm` 旁文件，完成后刷新卡片并提示删除数量与释放空间）或「刷新系统信息」重读；不展示文件路径、凭证与请求内容
- 失败原因卡：总览 / provider / Social / `/mysearch` 展示近 7 天失败原因聚合（服务 + 原因 + 次数）；卡头显示所有原因中最近一次失败时间（本地时区，无 `last_at` 不显示）；chip 的 title 显示该原因最近一次失败时间（本地时区），总览 chip 可点击跳转对应工作台；当前工作台（或未知工作台）的 chip 点击打开调用日志并预置当前服务范围、`result=failed` 与该原因精确 `reason`；卡头「失败日志」直接打开调用日志并预置 `result=failed`（沿用当前服务范围）
- 最近调用卡：汇总条 + 端点 chip（可点击，按该端点打开调用日志并沿用卡片服务范围，结果不限）+ 最近 10 条记录（耗时高于窗口 p95 的行带「偏慢」标记；端点单元格可点击，按该卡服务范围打开调用日志并预置精确 `endpoint` 过滤；结果单元格可点击，按该卡服务范围打开调用日志并预置 `result=success` / `failed`；Token 单元格可点击，按该卡服务范围打开调用日志并预置 `token_id` 过滤；失败行的失败原因可点击，按该卡服务范围打开调用日志并预置 `result=failed` 与精确 `reason` 过滤）；卡片头可「全部日志」（打开调用日志弹层并沿用当前服务范围）、「导出 CSV」（`/api/usage/export.csv?days=7&service=…`）或打开「请求诊断」
- 调用日志弹层（`#usage-logs`，命令面板「打开调用日志」同样可开）：分页浏览 `usage_logs` 明细（底栏「每页」可选 50 / 100 条，默认 50，切换后回到第 1 页），可筛时间范围（1 小时 / 24 小时 / 7 天 / 30 天）或直接选择「日期（UTC）」原生日期输入（`date=YYYY-MM-DD`，覆盖时间范围，立即应用并显示日期 chip，此时时间范围下拉置灰并在移除日期后恢复，清空输入或移除 chip 恢复时间范围），筛选栏「今天 / 昨天」快捷按钮一键填入对应 UTC 日期（清空结束日期，并清除小时 / 月份过滤）；「结束日期（UTC）」`date_to=YYYY-MM-DD` 与起始日期组成闭区间（需与起始日期同时有效且不早于起始日期，否则忽略并清空结束输入；范围生效时 chip 显示「日期 起 ~ 止 UTC」，导出文件名 `mysearch-usage-<scope>-<起>_<止>-<today>.csv`）、服务（与 CSV 导出同口径；`/mysearch` 固定 `service=mysearch` 并隐藏服务选择）、结果（全部 / 成功 / 失败）、失败原因（下拉，选项为当前时间 / 服务 / Token / 端点范围内出现过的非空 `failure_reason` 及次数，按次数倒序最多 50 个；选中后精确匹配该原因，可与其它筛选叠加）、排序（最新优先 / 最早优先 / 最慢优先 / 失败优先——失败记录优先、组内最新在前）、耗时下限（全部耗时 / ≥ 500 ms / ≥ 1 秒 / ≥ 3 秒 / ≥ 10 秒，`min_ms=`，只保留 `latency_ms >= min_ms` 的记录并排除无耗时记录）与端点、失败原因、Token 名称或 Key 邮箱关键字；月级筛选 `month=YYYY-MM`（UTC 自然月，优先级低于小时与日期，可用筛选栏「月份（UTC）」原生 month 输入直接选择，进入时显示「月份 YYYY-MM UTC」chip 并置灰时间范围与日期输入，移除 chip 或清空输入恢复时间范围；存在日期过滤时月份输入置灰并清空）；表格列为时间 / 服务 / 端点 / 结果 / 耗时（严格高于当前过滤窗口 p95 的行带「偏慢」标记）/ 失败原因（含 HTTP 状态）/ Token；状态行显示当前筛选窗口的总数、成功率、成功 / 失败计数与 p50 / p95 耗时（无耗时数据时省略分位项）；底栏显示总数与页码、首页 / 上一页 / 下一页 / 末页（首尾页时对应按钮置灰）、「刷新」（按当前筛选条件重新读取，不重置筛选或页码）、「复制链接」（复制当前筛选条件的日志深链，先同步 hash 再写入剪贴板），以及按当前时间范围、服务、结果、失败原因、搜索词与 Token / 端点过滤联动导出的「导出 CSV」链接（排序不参与导出；`/api/usage/export.csv?days=&service=&result=&reason=&q=&token_id=&key_id=&endpoint=&date=&date_to=&hour=&month=&min_ms=`）；Token / Key 详情抽屉内含「最近操作」区块（按 `target=<service>#<id>` 读取最近 5 条管理操作记录，复用操作记录行样式，无记录显示「暂无该对象的操作记录」），维护动作均提供按当前筛选 / 排序列表顺序的「上一个 / 下一个」切换（显示「第 N / M 个」，首尾边界禁用）与「复制链接」（复制当前详情深链 `#/<service>/tokens|keys/<id>`）与「最近调用」区块（异步读取该 Token / Key 近 7 天最近 5 条调用，上方汇总行显示近 7 天共 N 次 · 成功 A · 失败 B · 成功率 X%（无样本省略）· p50 / p95 耗时（无分位数据时省略）；列表为时间 / 端点 / 结果 / 耗时 / 失败原因，无记录时提示；端点可点击，按该 Token / Key + 端点打开调用日志，结果不限；结果可点击按该 Token / Key + 成功 / 失败打开调用日志；失败原因可点击按该 Token / Key + `result=failed` + 精确 `reason` 打开调用日志；Token 用 `token_id`，Key 用 `key_id`），并可用「查看调用日志」/「查看失败日志」打开调用日志预置 `token_id`（后者同时 `result=failed`）精确过滤并在筛选栏下方显示可移除的「Token … ×」chip（同样支持 `key_id`、`endpoint`、`date` 与 `hour` 精确过滤 chip，Key 过滤 chip 在对应 Key 已加载时显示邮箱（否则「Key #id ×」），日志详情行 API Key 同样优先显示邮箱，小时 chip 显示为「小时 YYYY-MM-DDTHH UTC」）；从趋势图日柱子进入时按 UTC 自然日 `date=YYYY-MM-DD` 过滤，从 24 小时视图柱子进入时按 UTC 小时 `hour=YYYY-MM-DDTHH` 过滤（覆盖时间范围与日期，可与其它筛选叠加，移除 chip 恢复时间范围；小时筛选时时间范围下拉与日期输入均置灰）；点击日志行的端点或 Token 单元格即按该值下钻筛选（保留另一类过滤 chip，重置到第 1 页）；点击结果单元格把「结果」下拉设为成功 / 失败并重载；点击服务单元格按该服务筛选（`social/search` 行对应 Social / X 范围；`/mysearch` 页固定范围时服务列为纯文本）；点击失败原因单元格把「失败原因」下拉设为该原因（精确匹配，同步下拉，可与 Token / 端点过滤叠加）；搜索框旁「重置」恢复默认筛选（近 7 天、当前工作台默认服务、全部结果、最新优先，并清除关键字、日期与 Token / Key / 端点 chip）；空结果状态提示放宽条件并提供「重置筛选」按钮；移动端同样显示 Token 行（服务居左、Token 居右）；窄屏下弹层整层滚动（筛选区换行时不再压缩日志列表），标题栏吸顶并保留关闭按钮，长描述文案在窄屏隐藏；详情抽屉（Token / Key / 诊断 / 操作记录）在窄屏下标题栏同样吸顶、关闭按钮滚动时始终可达
- 调用构成卡（总览）：近 7 天调用量、占比、成功/失败、每行成功率与 p50 / p95 耗时，可切换「按服务 / 按端点 / 按 Token / 按 Key」（维度存 localStorage `mysearch_proxy_mix_mode`）与时间范围「24 小时 / 7 天 / 30 天」（默认 7 天，存 `mysearch_proxy_mix_hours`；非 7 天窗口从 `/api/usage/mix?hours=` 读取）；按服务时 `social/search` 归入 Social / X、其余 `mysearch` 端点归 MySearch，点击行进入对应工作台；按端点 / 按 Token / 按 Key 时按调用量倒序取前 5 个，其余合并为「其他」（Token 用名称，无名称显示 `#id`，未关联 token 显示「未归属 Token」；Key 用邮箱，无邮箱显示 `#id`，未关联 key 显示「未归属 Key」），具名的端点 / Token / Key 行可点击打开调用日志（自动带 `endpoint` / `token_id` / `key_id` 过滤 chip）；摘要带「较前 N 天 ↑/↓ N%」环比（无上期基线不显示）；7 天窗口与最近调用同一时间窗口，其他窗口时下方最近调用仍固定近 7 天
- 自动刷新：各工作台与 `/mysearch` 的 Live Status 工具盒（或命令面板「开启自动刷新」）可切换自动刷新，按钮旁间隔下拉可选「30 秒 / 1 分钟 / 5 分钟」（默认 30 秒；开启状态下切换立即按新间隔重启计时器并提示，命令面板标签随间隔变化）；页面不可见、未登录或上次刷新未完成时跳过，偏好存 localStorage（`mysearch_proxy_auto_refresh` 与 `mysearch_proxy_auto_refresh_interval`）；不支持额度同步的 provider（Exa、Tavily 上游模式）不显示同步按钮，原因由 Live Status 文案说明；调用日志弹层打开时，每次刷新（含自动刷新）会按当前筛选与页码同步重载日志列表；请求诊断抽屉打开时自动刷新也会重载当前诊断筛选；Live Status 的整池「同步额度」按钮（`POST /api/usage/sync` 不带 `key_id`）完成后以 toast 反馈「成功 / 跳过 / 错误 / 共 N 个 Key」计数（有错误时 warn），`supported: false` 时提示 `detail` 原因
- 总览告警条：Tavily / Social 未接通时提供「去配置」直达设置弹窗对应 tab
- URL 深链：控制台地址栏 hash 与当前工作台 / 分区同步（如 `#/firecrawl/keys`、`#/social/integration`、`#/overview`），刷新、收藏或浏览器前进后退可还原；`/mysearch` 同步分区（`#/config`、`#/install`、`#/tokens`）；Token / Key 详情抽屉可深链为 `#/<service>/tokens/<id>` 或 `#/<service>/keys/<id>`（打开抽屉时推入历史，切换资源替换，关闭 / 后退恢复分区 hash；登录后直接访问该地址会切换到对应工作台分区并打开详情抽屉；命令面板打开控制台工作台的 Token / Key 也会切换到对应分区并同步深链）；`/mysearch` 页的通用 Token 详情同样可深链为 `#/tokens/<id>`（打开 / 关闭 / 后退 / 刷新还原，找不到 Token 时提示并回到 `#/tokens`）
- 调用日志深链：打开日志弹层时 hash 同步为 `#/logs?hours=&service=&result=&reason=&q=&sort=&page=&page_size=&token_id=&key_id=&endpoint=&date=&date_to=&hour=&month=&min_ms=`（`page_size` 非 50 才写入）（仅写非默认项；筛选、翻页、下钻、重置后即时更新）；登录后或刷新带该 hash 的地址会直接打开日志弹层并还原筛选与页码（`/mysearch` 固定 `service=mysearch`）；关闭弹层、浏览器后退或点击工作台 / 接入台链接时恢复对应工作台 / 分区 hash；命令面板「复制当前视图链接」在日志打开时复制的就是该日志深链
- 调用日志行内详情：点击行首时间（带 ▸ 指示与 `aria-expanded` / `aria-controls`）在下方展开该行详情行，显示日志 ID、UTC 时间、服务、端点、结果、耗时、上游状态、失败原因、Token 名称 + #id 与 API Key #id（缺失显示 `—`；Token 可点击按 `token_id` 下钻调用日志，API Key 可点击按 `key_id` 下钻调用日志）；详情底部「复制摘要」把单行摘要（`#id · UTC 时间 · 服务 · 端点 · 结果 · 耗时 · [HTTP 状态] · [失败原因] · [token=名称#id] · [key=#id]`）复制到剪贴板；再次点击收起；移动端详情网格单列显示
- 请求诊断深链：打开诊断抽屉时 hash 同步为 `#/diagnostics?service=&hours=&outcome=&q=&limit=`（仅写非默认项；筛选变更替换当前 hash，从工作台打开时推入一条历史）；登录后或刷新带该 hash 的地址直接打开抽屉并回填时间范围 / 结果 / 关键字 / 显示条数；关闭抽屉、浏览器后退或点击工作台链接时恢复对应工作台 / 分区 hash（`/mysearch` 恢复 `#/<tab>`）
- 趋势图支持键盘逐日 / 逐小时浏览：Tab 进入图表后用方向键 / Home / End 在柱间移动并显示 tooltip；日视图柱子可点击（聚焦后 Enter / 空格同样触发）打开调用日志并预置该 UTC 日期过滤（`date=YYYY-MM-DD`），24 小时视图柱子同样可点击并预置该 UTC 小时过滤（`hour=YYYY-MM-DDTHH`）（总览为 `all`，工作台为各自服务，`/mysearch` 为 `mysearch`；本地时区与 UTC 不同时小时 tooltip 附带 `（UTC MM-DD HH:00）`）；展开的「查看数据表」中日期 / 时间单元格同样可点击下钻（日视图 `date`，小时视图 `hour`）
- MySearch 接入台（`/mysearch`）：统一接入配置（Provider Readiness 卡片可点击跳转到控制台对应工作台 `/#/tavily`、`/#/exa`、`/#/firecrawl`、`/#/social`）、安装命令与通用 Token；另有按通用 Token 聚合的用量趋势、近 28 天活跃度热力图、「近 7 天上游分布」卡（按上游服务分组，含占比、成功/失败、成功率、p50 / p95 与较前 7 天环比；可切换「24 小时 / 7 天 / 30 天」，与总览构成卡共用 `mysearch_proxy_mix_hours`，非 7 天窗口从 `/api/usage/mix?hours=&scope=mysearch` 读取）、近 7 天失败原因（按通用 Token 过滤，chip 链接到对应控制台工作台）与「最近调用」卡（导出链接为 `service=mysearch`，只导出属于 mysearch 通用 Token 的记录，与卡片同口径）

这样做的目的是：

- 各服务额度不会混在一起
- token 不会串用
- 调用统计更清楚
- 下游接线一眼能看懂

界面预览：

![MySearch Console Workspaces](../docs/images/mysearch-console-workspaces.jpg)

默认数据目录：

- Docker compose
  - 宿主目录 `./data` 挂到容器内 `/data`
- `docker run` 示例
  - 宿主目录 `$(pwd)/mysearch-proxy-data` 挂到容器内 `/data`

## 认证与安全

关键环境变量：

```env
ADMIN_PASSWORD=<generate-a-strong-password>
ADMIN_SESSION_COOKIE=mysearch_proxy_session
ADMIN_SESSION_MAX_AGE=2592000
```

建议：

- 第一时间改掉默认管理员密码
- 放公网时务必配 HTTPS 反代
- 不要把生产上游 key 暴露到前端代码仓库
- 只把 `mysp-` token 发给下游客户端

## 支持的 API

管理和面板相关：

- `GET /`
- `GET /api/session`
- `POST /api/session/login`
- `POST /api/session/logout`
- `GET /api/stats`
  - 顶层键固定为 `services` / `social` / `mysearch` / `meta`；各工作台 payload 含 `trend`（60 天 UTC 日用量）、`hourly`（近 48 个 UTC 小时桶，每桶 `{hour, success, failed, total}`；前端显示最近 24 小时并用紧邻前 24 小时算「较前 24 小时」环比）、`heatmap`（近 28 天 168 格 `{weekday, hour, success, failed, total}`）与 `recent_usage`（近 7 天汇总 + 最近 10 条，不含凭证；`mysearch` 的 `recent_usage` 按通用 Token 的 `token_ids` 过滤）；`mysearch` payload 另有 `breakdown`（同 `get_usage_breakdown` 结构，按 mysearch 通用 Token 的 `token_ids` 过滤）；各 provider / `social` / `mysearch` payload 的 `overview` 与 Token `stats` 同时返回 `today_success` / `today_failed` / `today_count` / `month_success` / `month_failed` / `month_count` / `hour_count`（Token 本月合计与抽屉失败数使用 `month_failed`）；各 provider / `social` / `mysearch` payload 带 `failures`（近 7 天失败原因聚合，结构同 `/api/overview` 的 `failures`，分别按 service、social/search、mysearch 通用 Token 的 `token_ids` 过滤）。
- `GET /api/overview`
  - 总览专用：全站 `trend`（60 天，含所有 service）、`hourly`（近 48 个 UTC 小时桶，前端取最近 24 小时）、`heatmap`（近 28 天 7×24 UTC 星期×小时桶，168 项 `{weekday, hour, success, failed, total}`，前端按本地时区重排）、`breakdown`（近 7 天按上游服务分组 `{hours, total, previous_total, items: [{service, success, failed, total, p50_ms, p95_ms}]}`，`social/search` 归 `social`，已知工作台固定顺序、未知 service 按调用量倒序，`previous_total` 为紧邻前 7 天调用总数，`p50_ms` / `p95_ms` 为该分组耗时分位数；`get_usage_breakdown(hours, token_ids=None)` 支持按 Token 过滤，空列表返回空结果）、`breakdown_endpoints`（近 7 天按端点分组 `{hours, total, previous_total, endpoint_count, items: [{endpoint, success, failed, total, p50_ms, p95_ms, other}]}`，按调用量倒序取前 5，其余合并为 `other: true` 一行）、`breakdown_tokens`（近 7 天按调用 Token 分组 `{hours, total, previous_total, token_count, items: [{token_id, token, service, success, failed, total, p50_ms, p95_ms, other}]}`，无名称显示 `#id`、未关联 token 为 `token=`）、`breakdown_keys`（近 7 天按 API Key 分组 `{hours, total, previous_total, key_count, items: [{key_id, key, service, success, failed, total, p50_ms, p95_ms, other}]}`，有邮箱用邮箱、无邮箱显示 `#id`、未关联 key 为 `key=`）、跨工作台 `recent_usage`（近 7 天窗口聚合 + 最近 10 条）与近 7 天失败原因聚合 `failures`（`{hours, total, reasons: [{service, reason, count, last_at}]}`，`last_at` 为该组最近一次失败的 ISO UTC 时间）。
- `GET /api/diagnostics`
  - 当前工作台的请求诊断（逻辑请求 / 物理尝试 / 最近请求与失败原因）；可选 `q` 关键字过滤最近逻辑请求（tool / request_id / outcome / failure_reason 字面子串，回显 `q`）。
- `GET /api/usage/export.csv?days=7&service=`
  - 导出最近 `days`（1–90，UTC 日）usage_logs 明细 CSV（UTF-8 BOM，`Content-Disposition: attachment`）；`service` 取 `all`（默认）/ `tavily` / `firecrawl` / `exa` / `social`（= `mysearch` + `social/search`）/ `mysearch`（= token 属于 mysearch 通用 Token 的记录，与接入台最近调用同口径）；可选 `result`（`all` / `success` / `failed`）、`q`（按字面子串匹配 endpoint、failure_reason、Token 名称或 API Key 邮箱）、`reason`（精确匹配 failure_reason）、`token_id`（精确过滤某个 Token）、`key_id`（精确过滤某个 API Key，`usage_logs.api_key_id`）、`endpoint`（精确过滤某个端点）、`date`（`YYYY-MM-DD` UTC 自然日，只导出该日并覆盖 `days`，非法格式返回 400）、`date_to`（可选结束日 `YYYY-MM-DD`，须与 `date` 同时提供且不早于 `date`，否则返回 400，与 `date` 组成闭区间；文件名 `mysearch-usage-<scope>-<起>_<止>-<today>.csv`）、`hour`（`YYYY-MM-DDTHH` UTC 小时，只导出该小时并覆盖 `days` / `date`，非法格式返回 400；文件名 `mysearch-usage-<scope>-YYYY-MM-DD-HH-<today>.csv`）、`month`（`YYYY-MM` UTC 自然月，只导出该月并覆盖 `days`，优先级低于 `date` / `hour`，非法格式返回 400；文件名 `mysearch-usage-<scope>-YYYY-MM-<today>.csv`）与 `min_ms`（耗时下限毫秒，>0 时只导出 `latency_ms >= min_ms` 的记录，负数返回 400），均与 `/api/usage/logs` 同口径且可组合。只含 id、时间、service、endpoint、success、latency_ms、failure_reason、upstream_status、token_id、token_name、key_id（`usage_logs.api_key_id`，空值留空），不含任何凭证与请求内容；公式样式的文本单元格会前置 `'` 防注入。
- `GET /api/usage/logs?hours=168&service=all&result=all&q=&sort=newest&page=1&page_size=50&token_id=&key_id=&endpoint=&date=&hour=&min_ms=`
  - 调用日志分页查询（控制台「调用日志」弹层）：`hours` 1–720、`page_size` 1–100；`service` 与导出同口径（`all` / `tavily` / `firecrawl` / `exa` / `social` / `mysearch`）；`result` 取 `all` / `success` / `failed`；`q` 不区分大小写按字面子串匹配 endpoint、failure_reason、Token 名称或 API Key 邮箱；`sort` 取 `newest`（id 倒序）、`oldest`（id 正序）、`slowest`（latency_ms 倒序、无耗时最后）或 `failed`（失败记录优先、组内 id 倒序）；`token_id` 精确过滤某个 Token、`key_id` 精确过滤某个 API Key（`usage_logs.api_key_id`）、`endpoint` 精确过滤某个端点、`reason` 精确过滤某个 `failure_reason`、`date`（`YYYY-MM-DD` UTC 自然日）按该日 `[00:00, 次日 00:00)` 过滤并覆盖 `hours`（非法格式返回 400；`reasons` 范围同步限定）、`date_to`（可选结束日 `YYYY-MM-DD`，须与 `date` 同时提供且不早于 `date`，否则返回 400，与 `date` 组成闭区间 `[date 00:00, date_to 次日 00:00)`；`reasons` 范围同步限定）、`hour`（`YYYY-MM-DDTHH` UTC 小时）按该小时 `[HH:00, HH+1:00)` 过滤并覆盖 `hours` / `date`（非法格式返回 400；`reasons` 范围同步限定）、`month`（`YYYY-MM` UTC 自然月）按该月 `[月初 00:00, 次月月初 00:00)` 过滤并覆盖 `hours`（优先级低于 `date` / `hour`，非法格式返回 400；`reasons` 范围同步限定）、`min_ms`（耗时下限毫秒，>0 时只保留 `latency_ms >= min_ms` 的记录并计入 `reasons` 范围，负数返回 400）（以上可与其余过滤组合）；`reasons` 返回当前 `hours` / `service` / `token_id` / `endpoint` 范围内出现过的非空失败原因及次数（按次数倒序、最多 50 个，不受 `result` / `q` / `reason` 影响，供筛选下拉稳定展示）。返回 `{hours, date, date_to, hour, month, min_ms, total, success_count, failed_count, page, page_size, pages, rows, p50_ms, p95_ms, reasons, service, result, reason, q, sort, token_id, key_id, endpoint}`，`success_count` / `failed_count` / `p50_ms` / `p95_ms` 按当前过滤条件下全部记录统计（不受分页截断），`page` 越界夹到 `[1, pages]`；rows 字段与最近调用相同（`id / service / endpoint / success / latency_ms / created_at / failure_reason / upstream_status / token_id / token_name / key_id`，`key_id` 为 `usage_logs.api_key_id`），不含凭证与请求内容。
- `GET /api/usage/mix?hours=168`
  - 调用构成按时间窗口聚合（管理员鉴权；总览与 `/mysearch` 构成卡「24 小时 / 7 天 / 30 天」切换）：`hours` 夹到 1–720（默认 168）；可选 `scope=mysearch` 只统计 mysearch 通用 Token 的记录（与接入台上游分布同口径，非法 scope 返回 400）；返回 `{hours, breakdown, breakdown_endpoints, breakdown_tokens, breakdown_keys}`，字段结构同 `/api/overview` 对应字段（`get_usage_breakdown` / `get_endpoint_breakdown` / `get_token_breakdown` / `get_key_breakdown` 的 hours 上限为 720，且都支持 `token_ids` 过滤，空列表返回空结果）。
- `GET /api/settings`
- `GET /api/system`
  - 系统与数据概况（管理员鉴权）：`db`（`size_bytes` 与 `counts`: usage_logs / tool_requests / request_attempts / tokens / api_keys）、`backups`（`available`、`count`、`total_bytes`、`latest: {name, size_bytes, created_at}` 与 `items`：最近 5 个 `{name, size_bytes, created_at}`，取数据目录 `backups/` 下按 mtime 最新的 `.db`；`total_bytes` 为全部 `.db` 备份大小之和）、`runtime`（`python`、`platform`、`started_at`、`uptime_seconds`、`revision`：优先读取镜像内 `BUILD_REVISION` 文件（CI `build-arg GIT_REVISION` 在构建时写入，随镜像更新，不受重建容器沿用旧 env 影响），文件缺失或为空时回退到 `MYSEARCH_REVISION` 环境变量；去空白并截断到 64 字符，未注入时为空串）；不返回文件路径、凭证与请求内容。
- `GET /api/admin/events?limit=50`
  - 最近管理操作记录（管理员鉴权）：`limit` 1–200（默认 50，非法整数返回 400，越界夹取）；`offset`（默认 0，非法整数返回 400，负数夹取为 0）用于分页；可选 `hours`（正整数小时数，越界夹取到 720，非法 / 非正返回 400，只返回 `created_at >= now - hours` 的记录并同步过滤 `total`）；可选 `category`（`all` / `key` / `token` / `settings` / `system`，其他值返回 400；`key.*` / `token.*` / `settings.*` 按前缀过滤，`system` 为其余动作）；可选 `target`（精确匹配 `target`，如 `firecrawl#9` / `tavily#1`）；返回 `{"events": [{id, created_at, action, target, detail}], "limit", "offset", "total", "hours", "category"}`（`total` 为满足 `target` / `hours` / `category` 过滤的记录总数，`hours` 未传时为 `null`、`category` 未传时为 `null`），按 id 倒序。记录 Token 创建 / 改名 / 删除、Key 添加 / 导入 / 邮箱 / 启停 / 批量操作 / 删除、设置保存、Social Key 恢复、额度同步、备份、清理旧备份（`system.backup_prune`，目标 `keep=N`，摘要 `removed=… freed=… failed=…`）与密码修改；只存动作、目标 ID 与摘要（设置仅记字段名），不含密钥或 Token 明文。控制台可通过命令面板「打开操作记录」或设置弹窗「系统与数据」→「操作记录」打开抽屉查看，抽屉内支持按类别（全部 / Key / Token / 设置 / 系统，切换即按 `category=` 重新请求服务端，计数与分页覆盖全部匹配记录）与时间范围（全部时间 / 近 24 小时 / 近 7 天 / 近 30 天，服务端 `hours=` 过滤）筛选与按动作 / 目标 / 摘要搜索（搜索仅作用于已载入记录），每页条数可选 50 / 100 / 200（`limit` + `offset` 分页，服务端返回 `total`），列表底部「加载更多」按当前条数追加下一页（已载入不足总数时显示，筛选 / 搜索不丢总数），并显示「显示 N / 共 M 条（已载入 K）」（全部载入后为「显示 N / 共 M 条」）；「导出 CSV」把当前筛选结果导出为带 BOM 的 `mysearch-admin-events-<UTC 日期>.csv`（列 id / created_at / action / label / target / detail，公式前缀转义）；Token / Key 类事件的目标（`service#id`）可点击直接打开对应 Token / Key 详情抽屉（已删除对象会提示未找到）；审计表最多保留最近 1000 条（写入时自动清理更早记录）。
- `POST /api/system/backup`
  - 立即在线备份（管理员鉴权，SQLite backup API）：写入数据目录 `backups/proxy-manual-<UTC YYYYmmdd-HHMMSS>.db`（同秒重名追加 `-2`、`-3`…），校验 `PRAGMA integrity_check` 失败则删除并返回 500；成功返回 `{"ok": true, "backup": {name, size_bytes, created_at}}`，不返回路径。
- `POST /api/system/backups/prune`
  - 清理旧备份（管理员鉴权）：JSON 体 `{"keep": 30}`，`keep` 为 1–1000 的整数（缺省 30，布尔 / 非整数 / 越界返回 400，非 JSON 体返回 400）；保留 `backups/` 下按 mtime 最新的 `keep` 个 `.db`（同 mtime 按文件名倒序），删除更早的 `.db` 及其 `-wal` / `-shm` 旁文件（其它文件不动，目录不存在时直接返回 0 且不创建目录）；返回 `{"ok": true, "removed", "freed_bytes", "kept", "remaining", "failed"}`（`failed` 为删除失败的个数），并记录管理事件 `system.backup_prune`。
- `PUT /api/settings/social`
- `GET /api/keys`
- `PUT /api/keys/{key_id}/toggle` 的 `active=1` 同时清除冷却和操作限制；仍需管理员认证。
- `PATCH /api/keys/{key_id}`
  - 编辑 Key 账号邮箱（管理员鉴权）：请求体 `{"email": "ops@example.com"}`，去除首尾空白，最长 200 字符（超长返回 400，缺失 `email` 返回 400，Key 不存在返回 404）；响应 `{"key": ...}` 与列表同口径（含 `key_masked`、不含明文 Key）。
- `POST /api/keys`
- `POST /api/keys/bulk`
  - 批量启用 / 禁用 / 删除 Key（管理员鉴权）：请求体 `{"service": "firecrawl", "action": "enable|disable|delete", "ids": [1, 2]}`，`ids` 为非空正整数数组（去重，最多 1000 个），仅作用于指定 service 的 Key；启用语义同单条 toggle（清除冷却、禁用原因、调度时间与端点限制），禁用记为 `manual`；响应 `{"ok": true, "service", "action", "updated", "deleted"}`（`delete` 时 `deleted` 为删除数，其余 `deleted` 为 0）。
  - 兼容历史注册器请求：`{"service":"firecrawl","key":"fc-...","email":"account@example.com"}`
  - 批量导入继续使用：`{"service":"firecrawl","file":"email,password,fc-...,timestamp\\nfc-..."}`
  - 响应保留 `service`、`ok` / `imported`，并新增 `inserted`、`reactivated`、`duplicates`、`disabled`、`invalid` 等精确统计。
  - 历史失败阈值留下的无原因停用 Key 会在重传时恢复；手动、鉴权、额度/预算、验证、封禁或操作限制默认均保持，可传 `"reactivate": true` 显式恢复并清除限制。
  - 默认沿用管理员 session、`X-Admin-Password` 或管理员 Bearer；配置 `MYSEARCH_PROXY_KEY_UPLOAD_TOKEN` 后，注册器也可仅带 `X-Key-Upload-Token`，该 Token 不可用于其他管理 API。
  - 单条上传保留历史 opaque gateway credential 兼容；批量文本仍按 Provider Key 格式筛选。

注册器使用专用上传凭证时：

```bash
curl http://localhost:9874/api/keys \
  -H 'Content-Type: application/json' \
  -H 'X-Key-Upload-Token: your-registrar-token' \
  -d '{"service":"firecrawl","key":"fc-...","email":"account@example.com"}'
```

- `GET /api/tokens`
  - 列出 Token 与各 Token 统计（管理员鉴权）：可选 `service`（`tavily` / `firecrawl` / `exa` / `mysearch`，非法值返回 400）；不带 `service` 返回全部服务，历史遗留 service（如旧版 `social`）的 Token 只按 `token_id` 聚合统计（与 mysearch 同口径，不按 `usage_logs.service` 过滤），不会因不在支持列表而 500。
- `POST /api/tokens`
- `PATCH /api/tokens/{token_id}`
  - 修改 Token 备注名称（管理员鉴权）：请求体 `{"name": "内容团队"}`，去除首尾空白，最长 120 字符（超长返回 400，缺失 `name` 返回 400，Token 不存在返回 404）；空字符串可清空备注，响应 `{"token": ...}`。
- `POST /api/usage/sync`

搜索代理相关：

- `POST /api/search`
- `POST /api/extract`
- `POST /firecrawl/v2/search`
- `POST /firecrawl/v2/scrape`
- `POST /exa/search`
- `GET /social/health`
- `POST /social/search`

## 什么时候看别的文档

- 你要安装 MCP：
  看 [../mysearch/README.md](../mysearch/README.md)
- 你要给 AI 安装 skill：
  看 [../skill/README.md](../skill/README.md)
- 你要装 OpenClaw bundle：
  看 [../openclaw/README.md](../openclaw/README.md)
