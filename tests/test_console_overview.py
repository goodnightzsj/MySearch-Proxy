from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
CONSOLE = REPO_ROOT / "proxy/static/js/console.js"

HARNESS = r"""
const assert = require('node:assert/strict');
const window = {EXA_ENABLED: true};
const storage = new Map();
const localStorage = {
  getItem: key => (storage.has(key) ? storage.get(key) : null),
  setItem: (key, value) => storage.set(key, value),
};
const ACTIVE_SERVICE_KEY = 'workspace', STORAGE_KEY = 'password', LEGACY_STORAGE_KEY = 'old-password';
let latestSettings = {};
let latestServices = {};
let latestSocial = {};
let latestMySearch = {};
let latestOverview = {};
let latestStatsMeta = {generated_at: '2026-12-27T12:00:00Z'};
const fmtNum = value => Number(value ?? 0).toLocaleString('en-US');
const escapeHtml = value => String(value ?? '')
  .replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;').replaceAll("'", '&#39;');
const formatTime = () => '12:00';
const showTrendTip = () => {};
const hideTrendTip = () => {};
let usageTrendDays = 14;
const USAGE_MIX_META = {
  tavily: {label: 'Tavily', target: 'tavily'}, firecrawl: {label: 'Firecrawl', target: 'firecrawl'},
  exa: {label: 'Exa', target: 'exa'}, social: {label: 'Social / X', target: 'social'},
  mysearch: {label: 'MySearch', target: ''},
};
const USAGE_MIX_ORDER = ['tavily', 'firecrawl', 'exa', 'social', 'mysearch'];
let usageMixMode = 'service';
const USAGE_MIX_HOURS_KEY = 'mysearch_proxy_mix_hours';
const USAGE_MIX_HOURS_OPTIONS = [24, 168, 720];
let usageMixHours = 168;
let latestUsageMix = null;
let usageMixGeneration = 0;
const TREND_DAYS_KEY = 'mysearch_proxy_trend_days';
const TREND_MODE_KEY = 'mysearch_proxy_trend_mode';
let usageTrendMode = 'daily';

const healthyServices = () => ({
  tavily: {
    routing: {mode: 'auto', effective_mode: 'upstream', mode_source: 'auto_upstream', upstream_api_key_configured: true},
    upstream_summary: {available: true, active_keys: 60, total_keys: 60, total_quota_remaining: 59952},
    keys_active: 0, keys_total: 0, tokens: [], overview: {today_count: 7}, trend: makeTrend(),
  },
  firecrawl: {
    keys_active: 3, keys_total: 3, tokens: [{}, {}], overview: {today_count: 1},
    real_quota: {total_remaining: 993}, trend: makeTrend(),
  },
  exa: {keys_active: 2, keys_total: 2, tokens: [{}], overview: {today_count: 0}, trend: makeTrend()},
});
const healthySocial = () => ({
  mode: 'upstream', accepted_token_count: 1, trend: makeTrend(),
  upstream_visibility: {
    can_proxy_search: true, upstream_api_key_count: 1, upstream_available_key_count: 1,
    accepted_token_count: 1, admin_connected: false, level: 'basic',
  },
});
const makeTrend = () => Array.from({length: 30}, (_, index) => ({
  date: `2026-12-${String(index + 1).padStart(2, '0')}`, success: index + 1, failed: 0,
}));
"""

SIGNAL_FUNCTIONS = (
    "getOverviewSummary",
    "getWorkspaceSnapshot",
    "workspaceSignal",
    "getTavilyRuntimeState",
    "getTavilyUpstreamSummary",
    "getSocialUpstreamState",
    "isSocialModelCoolingDown",
    "socialModeLabel",
    "tavilyModeLabel",
    "tavilyModeSourceLabel",
    "socialTokenSourceLabel",
)


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleOverviewTests(unittest.TestCase):
    def run_console(self, functions: tuple[str, ...], scenario: str, *, policy: bool = True, harness: str = HARNESS) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        parts = [harness]
        if policy:
            parts.append(source[source.index("const SERVICE_META ="):source.index("let latestServices =")])
        for name in functions:
            match = re.search(rf"^(?:async )?function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            parts.append(source[start:end])
        parts.append("(async () => {\n" + scenario + "\n})().catch(error => { console.error(error); process.exitCode = 1; });")
        result = subprocess.run(["node"], input="\n".join(parts), text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_overview_signal_aggregates_workspace_tones_and_totals(self) -> None:
        self.run_console(SIGNAL_FUNCTIONS, r"""
const services = healthyServices();
const social = healthySocial();
let summary = getOverviewSummary(services, social);
assert.equal(summary.total, 4);
assert.equal(summary.connected, 4);
assert.equal(summary.todayCount, 8);
assert.equal(summary.keysActive, 66);
assert.equal(summary.keysTotal, 66);
assert.equal(summary.tokensCount, 4);
let signal = workspaceSignal('overview', services, social);
assert.equal(signal.tone, 'ok');
assert.equal(signal.label, '全部正常');
assert.ok(signal.summary.includes('所有已启用工作台'));
assert.equal(signal.snapshot.primaryMetricLabel, '已接通');
assert.equal(signal.snapshot.primaryMetricValue, 4);

const withDanger = healthyServices();
withDanger.firecrawl = {keys_active: 0, keys_total: 0, tokens: [], overview: {}, real_quota: {}};
const socialMissing = {mode: 'upstream', accepted_token_count: 0, upstream_visibility: {can_proxy_search: false, level: 'none'}};
summary = getOverviewSummary(withDanger, socialMissing);
assert.deepEqual(summary.danger.map(item => item.label), ['Firecrawl', 'Social / X']);
signal = workspaceSignal('overview', withDanger, socialMissing);
assert.equal(signal.tone, 'danger');
assert.equal(signal.label, '2 项待接通');
assert.equal(signal.summary, 'Firecrawl / Social / X 尚未接通，需要先完成配置。');
assert.equal(signal.snapshot.primaryMetricValue, 2);

const withWarn = healthyServices();
withWarn.firecrawl = {keys_active: 0, keys_total: 2, tokens: [], overview: {}, real_quota: {}};
signal = workspaceSignal('overview', withWarn, social);
assert.equal(signal.tone, 'warn');
assert.equal(signal.label, '1 项需关注');
assert.ok(signal.summary.includes('Firecrawl 需要关注'));
assert.ok(signal.summary.includes('其余工作台运行正常'));
""")

    def test_render_system_overview_alerts_cards_trend_and_access(self) -> None:
        harness = HARNESS + r"""
const elements = {};
for (const id of ['overview-alerts', 'overview-failures', 'overview-grid', 'overview-live-meta', 'overview-access', 'trend-overview', 'breakdown-overview', 'recent-usage-overview']) {
  elements[id] = {innerHTML: '', textContent: ''};
}
const document = {getElementById: id => elements[id] || null};
latestOverview = {
  trend: makeTrend(),
  breakdown: {hours: 168, total: 3, items: [
    {service: 'tavily', success: 2, failed: 1, total: 3},
  ]},
  recent_usage: {
    hours: 168,
    summary: {total: 3, success: 2, failed: 1, p50_ms: 100, p95_ms: 200},
    top_endpoints: [{endpoint: '/api/search', count: 3}],
    rows: [{id: 1, service: 'tavily', endpoint: '/api/search', success: true, latency_ms: 90,
      created_at: '2026-12-27T00:00:00Z', failure_reason: '', upstream_status: null, token_id: null, token_name: ''}],
  },
};
"""
        self.run_console(
            SIGNAL_FUNCTIONS + (
                "renderSystemOverview", "renderTrendRangeButtons", "renderUsageTrend", "renderUsageHeatmap", "renderUsageBreakdown", "renderUsageMixCard", "refreshUsageMix", "formatTrendDate", "niceTrendMax",
                "renderUsageFailures", "renderRecentUsage", "formatUsageWindow", "formatSuccessRate", "getWorkspaceSparkline", "renderOverviewSparkline",
            ),
            r"""
const services = healthyServices();
services.firecrawl = {keys_active: 0, keys_total: 0, tokens: [], overview: {}, real_quota: {total_remaining: 993}, trend: makeTrend()};
const social = {mode: 'upstream', accepted_token_count: 0, trend: makeTrend(), upstream_visibility: {can_proxy_search: false, level: 'none'}};
const mysearch = {token_count: 1, overview: {today_count: 2, today_success: 2, month_count: 18}};
renderSystemOverview(services, social, mysearch);

const alerts = elements['overview-alerts'].innerHTML;
assert.equal((alerts.match(/class="overview-alert /g) || []).length, 2);
assert.ok(alerts.includes('overview-alert is-danger'));
assert.ok(alerts.includes("setActiveService('firecrawl')"));
assert.ok(alerts.includes("setActiveService('social')"));
assert.ok(alerts.includes('查看 Social / X'));
assert.ok(alerts.includes("openSettingsModal('social')"), 'social alert offers 去配置');
assert.ok(!alerts.includes("openSettingsModal('firecrawl')"), 'firecrawl has no settings tab');
assert.ok(alerts.includes('overview-alert-actions'));

const grid = elements['overview-grid'].innerHTML;
assert.equal((grid.match(/class="overview-card"/g) || []).length, 4);
assert.ok(grid.includes('data-service="tavily"') && grid.includes('data-service="exa"'));
assert.ok(grid.includes('上游活跃 Key') && grid.includes('<strong>60</strong>'));
assert.ok(grid.includes('上游剩余 59,952'));
assert.ok(grid.includes('真实剩余 993'));
assert.ok(grid.includes('活跃 Key 0 / 0'));
assert.ok(grid.includes("setActiveService('tavily')"));
assert.ok(grid.includes('进入工作台'));
assert.ok(!grid.includes('NaN') && !grid.includes('undefined'));

// 每张工作台卡片带近 14 天 sparkline（aria-label 概括总量与峰值）。
assert.equal((grid.match(/class="overview-card-spark"/g) || []).length, 4);
assert.equal((grid.match(/class="overview-spark-bar/g) || []).length, 56, '4 cards x 14 bars');
assert.ok(grid.includes('aria-label="近 14 天调用共 329 次，峰值 30 次"'));

const live = elements['overview-live-meta'].textContent;
assert.ok(live.includes('已接通 2 / 4 个工作台'));
assert.ok(live.includes('2 项需要关注'));
assert.ok(live.includes('最近刷新 12:00'));

const access = elements['overview-access'].innerHTML;
assert.ok(access.includes('通用 Token') && access.includes('今日成功率') && access.includes('100%'));
assert.ok(access.includes('本月调用') && access.includes('18'));
assert.ok(access.includes("window.location.href='/mysearch'"));

const trend = elements['trend-overview'].innerHTML;
assert.ok(trend.includes('全站近 14 天用量'));
assert.ok(trend.includes('全部工作台（含 Social）'));
assert.equal((trend.match(/class="trend-col[ "]/g) || []).length, 14);

const mix = elements['breakdown-overview'].innerHTML;
assert.ok(mix.includes('近 7 天调用构成'));
assert.ok(mix.includes('近 7 天共 <b>3</b> 次'));
assert.ok(mix.includes("setActiveService('tavily')"));

const recent = elements['recent-usage-overview'].innerHTML;
assert.ok(recent.includes('近 7 天共 <b>3</b> 次'));
assert.ok(recent.includes('p50 <b>100</b> ms') && recent.includes('p95 <b>200</b> ms'));
assert.ok(recent.includes('×3') && recent.includes('/api/search'));

renderSystemOverview(healthyServices(), healthySocial(), {token_count: 0, overview: {}});
assert.equal(elements['overview-alerts'].innerHTML, '', 'healthy workspaces render no alerts');
assert.equal(elements['overview-failures'].innerHTML, '', 'no failures hides the failure block');
assert.ok(elements['overview-live-meta'].textContent.includes('全部运行正常'));
assert.ok(elements['overview-access'].innerHTML.includes('还没有通用 Token'));
""",
            harness=harness,
        )

    def test_overview_sparkline_handles_missing_short_and_empty_trends(self) -> None:
        self.run_console(
            ("getWorkspaceSparkline", "renderOverviewSparkline"),
            r"""
assert.equal(getWorkspaceSparkline('tavily', {}, {}), null, 'missing trend yields no sparkline');
assert.equal(renderOverviewSparkline('tavily', {}, {}), '');
const short = getWorkspaceSparkline('firecrawl', {firecrawl: {trend: [{date: 'd1', success: 2, failed: 1}, {date: 'd2', success: 0, failed: 0}]}}, {});
assert.equal(short.days.length, 2);
assert.equal(short.total, 3);
assert.equal(short.peak, 3);
const shortHtml = renderOverviewSparkline('firecrawl', {firecrawl: {trend: [{date: 'd1', success: 2, failed: 1}, {date: 'd2', success: 0, failed: 0}]}}, {});
assert.ok(shortHtml.includes('aria-label="近 2 天调用共 3 次，峰值 3 次"'));
assert.ok(shortHtml.includes('style="height: 100%"'));
assert.ok(shortHtml.includes('overview-spark-bar is-zero') && shortHtml.includes('style="height: 6%"'), 'zero day keeps a baseline stub');
const zeros = renderOverviewSparkline('social', {}, {trend: Array.from({length: 14}, (_, i) => ({date: `d${i}`, success: 0, failed: 0}))});
assert.ok(zeros.includes('aria-label="近 14 天调用共 0 次"'), 'all-zero window omits peak text');
assert.ok(!zeros.includes('峰值'));
assert.ok(!zeros.includes('NaN') && !zeros.includes('undefined'));
""",
        )

    def test_overview_failures_block_renders_service_chips(self) -> None:
        harness = HARNESS + r"""
const elements = {};
for (const id of ['overview-alerts', 'overview-failures', 'overview-grid', 'overview-live-meta', 'overview-access', 'trend-overview']) {
  elements[id] = {innerHTML: '', textContent: ''};
}
const document = {getElementById: id => elements[id] || null};
latestOverview = {
  trend: makeTrend(),
  failures: {hours: 168, total: 5, reasons: [
    {service: 'exa', reason: 'key_pool_empty', count: 4},
    {service: 'mysearch', reason: '', count: 1},
  ]},
};
"""
        self.run_console(
            SIGNAL_FUNCTIONS + (
                "renderSystemOverview", "renderTrendRangeButtons", "renderUsageTrend", "renderUsageHeatmap", "renderUsageBreakdown", "renderUsageMixCard", "refreshUsageMix", "formatTrendDate", "niceTrendMax", "formatUsageWindow",
                "renderUsageFailures", "renderRecentUsage", "formatSuccessRate", "getWorkspaceSparkline", "renderOverviewSparkline",
            ),
            r"""
renderSystemOverview(healthyServices(), healthySocial(), {token_count: 1, overview: {}});
const html = elements['overview-failures'].innerHTML;
assert.ok(html.includes('近 7 天失败原因'));
assert.ok(html.includes('共 5 次失败'));
assert.equal((html.match(/class="overview-failure-chip"/g) || []).length, 2);
assert.ok(html.includes('>Exa</span>') && html.includes('key_pool_empty') && html.includes('×4'));
assert.ok(html.includes("setActiveService('exa')"));
assert.ok(html.includes('>Social / X</span>') && html.includes('unknown') && html.includes('×1'));
assert.ok(html.includes("setActiveService('social')"), 'mysearch failure chips navigate to Social');
assert.ok(!html.includes('NaN') && !html.includes('undefined'));
""",
            harness=harness,
        )

    def test_failures_renderer_modes_for_workspace_and_mysearch(self) -> None:
        harness = HARNESS.replace(
            "const formatTime = () => '12:00';",
            "const formatTime = iso => String(iso || '').slice(11, 16);",
        ) + r"""
const elements = {box: {innerHTML: ''}};
const document = {getElementById: id => elements[id] || null};
"""
        self.run_console(
            ("formatUsageWindow", "renderUsageFailures"),
            r"""
const data = {hours: 168, total: 5, reasons: [
  {service: 'exa', reason: 'key_pool_empty', count: 4},
  {service: 'mysearch', reason: '', count: 1, last_at: '2026-12-27T04:00:00Z'},
]};
renderUsageFailures('box', data, {current: 'exa'});
let html = elements.box.innerHTML;
assert.ok(html.includes('近 7 天失败原因') && html.includes('共 5 次失败'));
assert.equal((html.match(/<button [^>]*overview-failure-chip/g) || []).length, 2, 'both chips are buttons (other service navigates, current service drills into logs)');
assert.ok(html.includes('class="overview-failures-logs" onclick="openUsageLogs({ service: \'exa\', result: \'failed\' })"'), 'header links to failed logs for current workspace');
assert.ok(html.includes("setActiveService('social')"));
assert.ok(!html.includes("setActiveService('exa')"), 'current workspace chip is a plain span');
assert.ok(html.includes('>Exa</span>') && html.includes('key_pool_empty') && html.includes('×4'));
assert.ok(html.includes('title="最近一次：04:00"'), 'chip title shows last failure time when last_at is present');
assert.ok(html.includes('overview-failures-latest">最近一次 04:00'), 'card head shows latest failure time');
assert.ok(html.includes('onclick="openUsageLogs({ service: \'exa\', result: \'failed\', reason: &quot;key_pool_empty&quot; })"'), 'current workspace chip drills into failed logs for that reason');
assert.ok(html.includes('<button type="button" class="overview-failure-chip" onclick="openUsageLogs('), 'exa chip without last_at has no title attribute');

renderUsageFailures('box', {hours: 168, total: 6, reasons: [
  {service: 'exa', reason: 'key_pool_empty', count: 4, last_at: '2026-12-27T04:00:00Z'},
  {service: 'mysearch', reason: '', count: 2, last_at: '2026-12-27T05:30:00Z'},
]}, {current: 'exa'});
html = elements.box.innerHTML;
assert.ok(html.includes('overview-failures-latest">最近一次 05:30'), 'card head uses the max last_at across reasons');

renderUsageFailures('box', {hours: 168, total: 4, reasons: [
  {service: 'exa', reason: 'key_pool_empty', count: 4},
]});
assert.ok(!elements.box.innerHTML.includes('overview-failures-latest'), 'no latest meta when no reason carries last_at');

renderUsageFailures('box', data, {consoleLinks: true});
html = elements.box.innerHTML;
assert.equal((html.match(/<button [^>]*overview-failure-chip/g) || []).length, 0, 'mysearch page chips are links, not buttons');
assert.ok(html.includes('openUsageLogs({ service: \'mysearch\', result: \'failed\' })'), 'mysearch page header links to failed logs in mysearch scope');
assert.ok(html.includes('<a class="overview-failure-chip" href="/#/exa">'));
assert.ok(html.includes('<a class="overview-failure-chip" href="/#/social" title="最近一次：04:00">'), 'mysearch failure maps to social');
assert.ok(html.includes('>Social / X</span>') && html.includes('unknown'));

renderUsageFailures('box', {hours: 168, total: 0, reasons: []});
assert.equal(elements.box.innerHTML, '', 'empty reasons clears the container');
assert.ok(!html.includes('NaN') && !html.includes('undefined'));

delete WORKSPACE_META.exa;
renderUsageFailures('box', data);
html = elements.box.innerHTML;
assert.ok(html.includes('>Exa</span>'), 'label still comes from USAGE_MIX_META when exa workspace is hidden');
assert.ok(!html.includes("setActiveService('exa')"), 'hidden workspace chip does not navigate');
assert.ok(html.includes('onclick="openUsageLogs({ service: \'all\', result: \'failed\', reason: &quot;key_pool_empty&quot; })"'), 'hidden workspace chip drills into failed logs across all services');
assert.ok(html.includes("setActiveService('social')"));
assert.ok(html.includes('openUsageLogs({ service: \'all\', result: \'failed\' })'), 'overview header links to failed logs across all services');
""",
            harness=harness,
        )

    def test_range_toggle_rerenders_overview_trend(self) -> None:
        harness = HARNESS + r"""
const containers = {'trend-overview': {innerHTML: ''}, 'trend-tavily': {innerHTML: ''}};
const document = {getElementById: id => containers[id] || null};
latestOverview = {trend: makeTrend()};
latestServices = {tavily: {trend: makeTrend()}};
"""
        self.run_console(
            ("formatTrendDate", "niceTrendMax", "renderTrendRangeButtons", "renderUsageTrend", "rerenderTrendCards", "setUsageTrendDays"),
            r"""
renderUsageTrend('overview', latestOverview);
assert.equal((containers['trend-overview'].innerHTML.match(/class="trend-col[ "]/g) || []).length, 14);
setUsageTrendDays(7);
assert.equal(storage.get('mysearch_proxy_trend_days'), '7');
assert.equal((containers['trend-overview'].innerHTML.match(/class="trend-col[ "]/g) || []).length, 7);
assert.ok(containers['trend-overview'].innerHTML.includes('全站近 7 天用量'));
assert.equal((containers['trend-tavily'].innerHTML.match(/class="trend-col[ "]/g) || []).length, 7);
""",
            harness=harness,
        )

    def test_overview_is_default_landing_and_first_in_switcher(self) -> None:
        harness = HARNESS + "const root = {innerHTML: ''};\nconst document = {getElementById: () => root};\n"
        self.run_console(
            SIGNAL_FUNCTIONS + ("renderServiceSwitcher",),
            r"""
assert.equal(activeService, 'overview', 'default landing is overview');
renderServiceSwitcher(healthyServices(), healthySocial());
assert.ok(root.innerHTML.indexOf('data-service="overview"') < root.innerHTML.indexOf('data-service="tavily"'), 'overview is first');
assert.ok(root.innerHTML.includes('>总</span>'));
assert.ok(root.innerHTML.includes('已接通 <strong>4</strong>'));
assert.ok(root.innerHTML.includes('今日调用 <strong>8</strong>'));
assert.ok(root.innerHTML.includes('全部工作台汇总'));
""",
            harness=harness,
        )

    def test_stored_invalid_workspace_still_falls_back_to_tavily(self) -> None:
        harness = HARNESS.replace("const window = {EXA_ENABLED: true};", "const window = {EXA_ENABLED: false};").replace(
            "const storage = new Map();", "const storage = new Map([['workspace', 'exa']]);"
        ) + "const root = {innerHTML: ''};\nconst document = {getElementById: () => root};\n"
        self.run_console(
            SIGNAL_FUNCTIONS + ("renderServiceSwitcher",),
            r"""
assert.equal(Boolean(SERVICE_META.exa), false);
assert.equal(activeService, 'tavily', 'disabled stored provider keeps existing fallback');
renderServiceSwitcher(healthyServices(), healthySocial());
assert.ok(!root.innerHTML.includes('data-service="exa"'));
assert.ok(root.innerHTML.includes('data-service="overview"'));
""",
            harness=harness,
        )

    def test_refresh_fetches_overview_trend_and_tolerates_failure(self) -> None:
        harness = HARNESS + r"""
const requests = [];
let apiImpl;
const api = async (method, url) => { requests.push(url); return apiImpl(method, url); };
let statsRefreshGeneration = 0;
let statsMetaGeneration = 0;
let lastStatsRefreshAt = 0;
const statsSectionRequests = {};
const rendered = [];
const renderDashboardScope = scope => rendered.push(scope);
const setDashboardError = () => {};
const showToast = () => {};
const isShellVisible = () => false;
const loadUsageLogs = () => {};
"""
        self.run_console(
            ("normalizeRefreshScope", "getRefreshScopeForService", "refresh"),
            r"""
apiImpl = async (method, url) => (url.startsWith('/api/stats')
  ? {services: {tavily: {service: 'tavily'}}, social: {service: 'social'}, mysearch: {service: 'mysearch'}, meta: {generated_at: 'now'}}
  : {trend: [{date: '2026-12-27', success: 1, failed: 0, total: 1}]});
await refresh();
assert.deepEqual(requests, ['/api/stats', '/api/overview']);
assert.equal(latestOverview.trend.length, 1);
assert.equal(rendered.length, 1);

apiImpl = async (method, url) => (url.startsWith('/api/stats')
  ? {services: {tavily: {service: 'tavily'}}, meta: {generated_at: 'now'}}
  : Promise.reject(new Error('overview down')));
const before = JSON.stringify(latestOverview);
await refresh();
assert.equal(JSON.stringify(latestOverview), before, 'overview failure keeps previous trend');
assert.equal(rendered.length, 2, 'overview failure does not block refresh');

requests.length = 0;
apiImpl = async () => ({social: {service: 'social'}});
await refresh({scope: {core: false, mysearch: false, social: true, services: []}});
assert.deepEqual(requests, ['/api/stats?service=social'], 'non-core scope skips overview request');
""",
            harness=harness,
        )


    def test_refresh_reloads_open_usage_logs_overlay(self) -> None:
        harness = HARNESS + r"""
const requests = [];
let apiImpl;
const api = async (method, url) => { requests.push(url); return apiImpl(method, url); };
let statsRefreshGeneration = 0;
let statsMetaGeneration = 0;
let lastStatsRefreshAt = 0;
const statsSectionRequests = {};
const renderDashboardScope = () => {};
const setDashboardError = () => {};
const showToast = () => {};
let logsReloads = 0;
const isShellVisible = id => id === 'usage-logs';
const loadUsageLogs = () => { logsReloads += 1; };
"""
        self.run_console(
            ("normalizeRefreshScope", "getRefreshScopeForService", "refresh"),
            r"""
apiImpl = async (method, url) => (url.startsWith('/api/stats')
  ? {services: {tavily: {service: 'tavily'}}, meta: {generated_at: 'now'}}
  : {trend: []});
await refresh();
assert.equal(logsReloads, 1, 'open usage logs overlay reloads after dashboard refresh');

logsReloads = 0;
apiImpl = async () => { throw new Error('boom'); };
await assert.rejects(refresh(), /boom/);
assert.equal(logsReloads, 0, 'failed refresh does not reload the logs overlay');
""",
            harness=harness,
        )


    def test_overview_quick_nav_scrolls_to_sections(self) -> None:
        harness = HARNESS + r"""
const target = { scrolled: null, scrollIntoView: options => { target.scrolled = options; } };
const document = { getElementById: id => (id === 'trend-overview' ? target : null) };
window.matchMedia = () => ({ matches: false });
"""
        self.run_console(("scrollToOverviewSection",), r"""
scrollToOverviewSection('trend-overview');
assert.deepEqual(target.scrolled, {behavior: 'smooth', block: 'start'});
window.matchMedia = () => ({ matches: true });
scrollToOverviewSection('trend-overview');
assert.deepEqual(target.scrolled, {behavior: 'auto', block: 'start'});
target.scrolled = null;
scrollToOverviewSection('missing');
assert.equal(target.scrolled, null);
""", policy=False, harness=harness)

    def test_overview_quick_nav_markup_present(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertIn('class="mini-switch overview-quick-nav" aria-label="总览快速跳转"', source)
        for target in ("overview-grid", "trend-overview", "heatmap-overview", "breakdown-overview", "recent-usage-overview", "overview-access"):
            self.assertIn(f"scrollToOverviewSection('{target}')", source)


if __name__ == "__main__":
    unittest.main()
