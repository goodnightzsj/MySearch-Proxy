# MySearch Proxy Console

[中文说明](./README.md) · [Back to repo](../README_EN.md)

`proxy/` is the console and gateway layer inside `MySearch Proxy`.

It is not just a key panel. It brings Tavily, Firecrawl, and Social / X into
one operational workspace so you can manage:

- upstream provider keys
- downstream access tokens
- official quota sync
- compatible gateway wiring
- the final connection pattern used by MySearch MCP and skills

![MySearch Console Hero](../docs/images/mysearch-console-hero.jpg)

## What this console solves

Most proxy panels only handle one small slice of the problem:

- they store keys but do not issue downstream tokens
- they issue tokens but do not sync upstream quotas
- they support Tavily but not Firecrawl
- they assume official APIs only and ignore compatible social gateways
- they are usable by humans, but not designed as a backend for MCP / Skills

`MySearch Proxy Console` pulls those pieces back together:

- a dedicated Tavily workspace
- a dedicated Firecrawl workspace
- a dedicated Social / X workspace
- one place to inspect key pools, token pools, real quota state, proxy stats,
  and MySearch wiring instructions

## Why it is better than a generic key panel

### 1. It separates services instead of mixing them

This is not one shared bucket for every credential.

It treats these as different operational surfaces:

- Tavily
- Firecrawl
- Social / X

That gives you:

- cleaner quota accounting
- isolated token usage
- clearer statistics
- more obvious downstream endpoints

### 2. It is built for a real MySearch runtime

This console is not a standalone dashboard experiment.

It is designed to feed:

- the `mysearch/` MCP
- the `skill/` bundle for Codex / Claude Code
- the `openclaw/` skill bundle

So it is a real backend for search agents, not only a UI for manual ops.

### 3. It can pull `grok2api` into the same control plane

If your X / Social layer comes from `grok2api`, the console can:

- log in through the v3 `/api/admin/v1/auth/login` contract
- read v3 account availability and dashboard request statistics
- keep `/admin/api/config`, `/admin/api/tokens`, and their fallback paths for v2-compatible deployments
- display v3 account state or legacy token state in the same workspace

That is much cleaner than keeping a separate social script on the side.

### 4. It still matters even without X

If you do not have `grok2api` or official `xAI` yet:

- the Tavily workspace still works
- the Firecrawl workspace still works
- MySearch still works as a unified `web + docs + extract` backend

So Social / X is an enhancement, not the only reason this console exists.

## Recommended connection pattern

The console includes request diagnostics with separate logical-tool and physical-upstream counts, failure reasons and latency. `GET /api/diagnostics` requires existing admin authentication. `POST /api/mysearch/requests` accepts terminal reports using a MySearch token; conflicting replays return 409. Missing usage is unknown, not zero. Diagnostic records have no automatic retention policy.

The diagnostics drawer offers 1-hour, 24-hour and 7-day windows, deadline/degraded filters, and the slowest recorded child phase. The API applies `outcome` before limiting recent logical requests; summary counts and physical attempts retain the complete provider/time scope. Phase durations can overlap and are not additive.

Firecrawl crawl poll `creditsUsed` is a cumulative job snapshot and is excluded from per-request usage sums. Missing separate usage remains unknown. Previously stored cumulative values are not rewritten; diagnostic totals are not billing records.

`GET /api/stats` retains its full response by default and accepts repeated `service` parameters for scoped refreshes, for example `?service=exa&service=mysearch`. `meta.exa_enabled` reports policy. Exa defaults to disabled and hidden: `POST /exa/search` and `POST /exa/contents` retain authentication and return HTTP 503 / `provider_disabled` without key selection or upstream requests. Data and historical statistics remain available. Set `MYSEARCH_EXA_ENABLED=true` in both runtime and Proxy only after checking permissions and balance.

Build the standalone Proxy from the complete repository using `docker build -f proxy/Dockerfile -t mysearch-proxy:local .`; it includes shared `mysearch/` modules. Both Compose files and CI use this context. All three images run an offline import check during the build.

The default recommended full stack is:

```text
tavily-key-generator
  -> provides Tavily / Firecrawl provider access or aggregation APIs

MySearch Proxy Console
  -> manages keys, tokens, quotas, /social/search, and grok2api wiring

MySearch MCP / Skill / OpenClaw Skill
  -> becomes the final search path used by AI agents
```

Recommended companion project:

- [skernelx/tavily-key-generator](https://github.com/skernelx/tavily-key-generator)

Why that is the default recommendation:

- Tavily / Firecrawl are cleaner when normalized at the provider layer first
- MySearch Proxy can then focus on organizing them into an agent-ready workflow

## UI preview

Active workspace view:

![MySearch Console Workspaces](../docs/images/mysearch-console-workspaces.jpg)

## What it supports

Managed key lists group identity, scheduling status, remaining quota, usage, and actions, adapting to narrow workspaces. Open a key for its full email, isolation reason, sync errors, and historical evidence. Unknown quota is distinct from zero, and schedulability does not imply live health. Tavily, Firecrawl, and explicitly enabled Exa share this layout; Social/X local keys use separate identity, status, and recovery controls in Settings.

### Tavily

Gateway endpoints:

- `POST /api/search`
- `POST /api/extract`

Console features:

- key pool
- token pool
- Tavily `/usage` quota sync
- proxy call statistics

### Firecrawl

Gateway endpoints:

- `/firecrawl/*`
- for example `POST /firecrawl/v2/scrape`

Console features:

- key pool
- token pool
- Firecrawl credit sync
- proxy call statistics

### Social / X

Gateway endpoints:

- `POST /social/search`
- `GET /social/health`

Console features:

- upstream base URL management
- gateway token management
- grok2api admin integration
- token status and quota display

## What happens when a provider is missing

### No `grok2api` or official `xAI`

The console still works.

You can still manage:

- Tavily
- Firecrawl
- the MySearch routes used for web, docs, and extraction

Only the Social / X workspace remains unconfigured.

### No Tavily

The console still works for:

- Firecrawl
- Social / X

But MySearch will lose much of its general `web / news` strength.

### No Firecrawl

The console still works for:

- Tavily
- Social / X

But MySearch becomes weaker for `docs / github / pdf / extract`.

If what you are missing is official Tavily / Firecrawl access, the default
recommendation is to connect:

- [skernelx/tavily-key-generator](https://github.com/skernelx/tavily-key-generator)

## Deployment

### 1. Docker Hub or your own image

```bash
mkdir -p mysearch-proxy-data

docker run -d \
  --name mysearch-proxy \
  --restart unless-stopped \
  -p 9874:9874 \
  -e ADMIN_PASSWORD=your-admin-password \
  -v $(pwd)/mysearch-proxy-data:/data \
  your-registry/mysearch-proxy:latest
```

Open:

```text
http://localhost:9874
```

### 2. docker compose

```bash
cd proxy
docker compose up -d
```

### 3. Run from source

```bash
cd proxy
pip install -r requirements.txt
ADMIN_PASSWORD=your-admin-password uvicorn server:app --host 0.0.0.0 --port 9874
```

## Upgrade path

If you already run an older container, keep the same data volume and replace
the image:

```bash
docker pull your-registry/mysearch-proxy:latest

docker rm -f mysearch-proxy

docker run -d \
  --name mysearch-proxy \
  --restart unless-stopped \
  -p 9874:9874 \
  -e ADMIN_PASSWORD=your-admin-password \
  -v /your/data/path:/data \
  your-registry/mysearch-proxy:latest
```

As long as the `/data` volume is preserved, your existing:

- keys
- tokens
- console password
- historical stats

remain available.

Use `/data` consistently for both the standalone `mysearch-proxy` container and the single-container `mysearch-stack`. Do not mix `/app/data` and `/app/proxy/data`, or an upgrade/recreate will appear to "lose" data while actually switching to a different empty SQLite file.

## Console refresh performance (optimized)

A few env knobs control how aggressively the dashboard re-fetches state:

```env
STATS_CACHE_TTL_SECONDS=8
DASHBOARD_AUTO_SYNC_ON_STATS=0
DASHBOARD_BACKGROUND_SYNC_ON_STATS=1
DASHBOARD_BACKGROUND_SYNC_MIN_INTERVAL_SECONDS=45
```

- `STATS_CACHE_TTL_SECONDS=8` — short cache for aggregated stats; 8s
  is the default sweet spot between freshness and SQLite load.
- `DASHBOARD_AUTO_SYNC_ON_STATS=0` — don't synchronously call upstream
  Tavily admin on every dashboard render (the old behavior blocked
  the UI for several seconds when upstream was slow).
- `DASHBOARD_BACKGROUND_SYNC_ON_STATS=1` — schedule a background
  upstream sync after each stats request instead. UI stays snappy.
- `DASHBOARD_BACKGROUND_SYNC_MIN_INTERVAL_SECONDS=45` — minimum gap
  between background syncs. Prevents thundering-herd on hot dashboards.

When troubleshooting "console shows stale numbers", first verify these
defaults are in effect; if you need stricter freshness, set
`DASHBOARD_AUTO_SYNC_ON_STATS=1` for a single hard re-fetch (accept
the UI latency).

## Configuration

Baseline console config:

```env
ADMIN_PASSWORD=<generate-a-strong-password>
# Optional registrar-only credential for POST /api/keys.
MYSEARCH_PROXY_KEY_UPLOAD_TOKEN=
# Local Social/X mode: only this local key pool is used.
SOCIAL_GATEWAY_LOCAL_BASE_URL=https://api.x.ai/v1
SOCIAL_GATEWAY_LOCAL_RESPONSES_PATH=/responses
SOCIAL_GATEWAY_LOCAL_API_KEY=
SOCIAL_GATEWAY_UPSTREAM_BASE_URL=https://api.x.ai/v1
SOCIAL_GATEWAY_UPSTREAM_RESPONSES_PATH=/responses
SOCIAL_GATEWAY_ADMIN_BASE_URL=https://media.example.com
SOCIAL_GATEWAY_ADMIN_USERNAME=
SOCIAL_GATEWAY_ADMIN_PASSWORD=
SOCIAL_GATEWAY_ADMIN_APP_KEY=
SOCIAL_GATEWAY_ADMIN_VERIFY_PATH=/v1/admin/verify
SOCIAL_GATEWAY_ADMIN_CONFIG_PATH=/admin/api/config
SOCIAL_GATEWAY_ADMIN_TOKENS_PATH=/admin/api/tokens
SOCIAL_GATEWAY_CACHE_TTL_SECONDS=60
SOCIAL_GATEWAY_UPSTREAM_API_KEY=
SOCIAL_GATEWAY_MODEL=grok-4.20-0309
SOCIAL_GATEWAY_FALLBACK_MODEL=grok-4.3
SOCIAL_GATEWAY_TOKEN=
```

Social/X uses exactly one runtime mode at a time. `local` uses the local key pool
(`SOCIAL_GATEWAY_LOCAL_BASE_URL`, `SOCIAL_GATEWAY_LOCAL_API_KEY`) and never reads
the upstream admin API. `upstream` uses the configured gateway/client key and may
read grok2api admin state; it never schedules local-mode keys. Legacy deployments
without a stored `social_mode` default to `upstream` when admin credentials exist,
otherwise to `local` while reading the old `SOCIAL_GATEWAY_UPSTREAM_API_KEY` as a
compatibility fallback.

### Optional `tavily-hikari` admin visibility

If Tavily is routed through `tavily-hikari`, the console can always read the public
`/api/summary`. That is enough for basic upstream availability and aggregate quota,
but not enough for per-key visibility.

If you also want the console to aggregate upstream key counts and quota details from
`/api/keys`, add an optional admin route with either ForwardAuth headers or a built-in
admin cookie:

```env
TAVILY_UPSTREAM_ADMIN_BASE_URL=https://tavily.example.com
TAVILY_UPSTREAM_ADMIN_HEADERS={"X-Forwarded-User":"admin@example.com","X-Forwarded-Admin":"true"}
# or
TAVILY_UPSTREAM_ADMIN_COOKIE=hikari_admin_session=...
```

Without these admin credentials, the console now stays in "public summary only"
mode instead of pretending that detailed upstream key/quota data is available.

### Recommended `grok2api` setup

For `grok2api` v3, create a client key in `/client-keys`, then configure:

```env
SOCIAL_GATEWAY_UPSTREAM_BASE_URL=https://media.example.com/v1
SOCIAL_GATEWAY_UPSTREAM_API_KEY=g2a_your_client_key
SOCIAL_GATEWAY_MODEL=grok-4.20-0309
SOCIAL_GATEWAY_FALLBACK_MODEL=grok-4.3
SOCIAL_GATEWAY_ADMIN_BASE_URL=https://media.example.com
SOCIAL_GATEWAY_ADMIN_USERNAME=admin
SOCIAL_GATEWAY_ADMIN_PASSWORD=YOUR_GROK2API_ADMIN_PASSWORD
```

The inference endpoint remains `POST /v1/responses`. The old
`/admin/api/config` and `/admin/api/tokens` auto-inheritance flow is retained
only for grok2api v2-compatible deployments; v3 uses `/api/admin/v1/*` with an
administrator session and intentionally separates that session from `g2a_`
client keys.

### Manual mode

If you do not want to connect the admin API, you can fill credentials manually:

```env
SOCIAL_GATEWAY_UPSTREAM_BASE_URL=https://media.example.com/v1
SOCIAL_GATEWAY_UPSTREAM_API_KEY=YOUR_UPSTREAM_KEY
SOCIAL_GATEWAY_TOKEN=YOUR_SOCIAL_GATEWAY_TOKEN
```

## API examples

Supported auth styles:

- `Authorization: Bearer YOUR_TOKEN`
- `api_key` inside the request body

### Tavily

```bash
curl -X POST http://localhost:9874/api/search \
  -H "Authorization: Bearer YOUR_TAVILY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query": "hello world", "max_results": 1}'
```

```bash
curl -X POST http://localhost:9874/api/extract \
  -H "Authorization: Bearer YOUR_TAVILY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"urls": ["https://example.com"]}'
```

### Firecrawl

```bash
curl -X POST http://localhost:9874/firecrawl/v2/scrape \
  -H "Authorization: Bearer YOUR_FIRECRAWL_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com", "formats": ["markdown"]}'
```

### Social / X

```bash
curl -X POST http://localhost:9874/social/search \
  -H "Authorization: Bearer YOUR_SOCIAL_GATEWAY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "what are people saying about MCP on X",
    "source": "x",
    "max_results": 3
  }'
```

Health check:

```bash
curl http://localhost:9874/social/health
```

## Quick verification

### Console

Open:

```text
http://localhost:9874
```

Then confirm:

- login works
- workspace switching works
- keys and tokens can be created and listed
- Tavily / Firecrawl quota sync is visible
- Social / X workspace shows upstream state correctly

### Admin API

```bash
curl http://localhost:9874/api/stats \
  -H "X-Admin-Password: your-admin-password"
```

```bash
curl "http://localhost:9874/api/keys?service=tavily" \
  -H "X-Admin-Password: your-admin-password"
```

The original registrar upload contract remains available at `POST /api/keys`:

```bash
curl http://localhost:9874/api/keys \
  -H "Content-Type: application/json" \
  -H "X-Key-Upload-Token: your-registrar-token" \
  -d '{"service":"firecrawl","key":"fc-...","email":"account@example.com"}'
```

Admin session/password authentication remains compatible. The scoped upload header is
accepted only when `MYSEARCH_PROXY_KEY_UPLOAD_TOKEN` is configured and cannot access
other admin endpoints. Batch clients can continue sending a newline-delimited string in
`file`. Responses retain `service`, `ok` / `imported` and additionally report `inserted`,
`reactivated`, `duplicates`, `disabled`, and `invalid`. Re-upload restores keys disabled
by the legacy consecutive-failure policy; manual, authentication, and quota disables
require an explicit `"reactivate": true`. Single-key uploads still accept legacy opaque
gateway credentials, while recognizable keys from another provider are rejected; batch
text remains provider-format filtered.

## Related docs

- Repository overview:
  [../README_EN.md](../README_EN.md)
- MySearch MCP:
  [../mysearch/README_EN.md](../mysearch/README_EN.md)
- Architecture:
  [../docs/mysearch-architecture.md](../docs/mysearch-architecture.md)
