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
const containers = {
  'recent-usage-tavily': {innerHTML: ''},
  'recent-usage-social': {innerHTML: ''},
  'recent-usage-overview': {innerHTML: ''},
  'recent-usage-mysearch': {innerHTML: ''},
};
const document = {getElementById: id => containers[id] || null};
const fmtNum = value => Number(value ?? 0).toLocaleString('en-US');
const escapeHtml = value => String(value ?? '')
  .replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;').replaceAll("'", '&#39;');
const formatTime = iso => (iso ? `T(${iso})` : '未同步');
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleRecentUsageTests(unittest.TestCase):
    def run_console(self, names: tuple[str, ...], scenario: str) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        functions = []
        for name in names:
            match = re.search(rf"^function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            functions.append(source[start:end])
        script = HARNESS + "\n".join(functions) + "\n(async () => {\n" + scenario + "\n})().catch(error => { console.error(error); process.exitCode = 1; });"
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_renders_rows_with_status_latency_reason_and_token(self) -> None:
        self.run_console(("formatUsageWindow", "renderRecentUsage", "formatSuccessRate"), r"""
renderRecentUsage('tavily', {hours: 168, rows: [
  {id: 2, service: 'tavily', endpoint: '/api/search', success: false, latency_ms: 880,
   created_at: '2026-12-22T00:22:14Z', failure_reason: 'upstream_error', upstream_status: 502,
   token_id: 3, token_name: 'demo-bot'},
  {id: 1, service: 'tavily', endpoint: '/api/search', success: true, latency_ms: 376,
   created_at: '2026-12-21T17:20:50Z', failure_reason: '', upstream_status: null,
   token_id: null, token_name: ''},
]});
const html = containers['recent-usage-tavily'].innerHTML;
assert.ok(html.includes('近 7 天内最近 2 条本地 usage_logs 记录'));
assert.equal((html.match(/class="recent-usage-row /g) || []).length, 2, 'one row per usage log');
assert.ok(html.includes('recent-usage-row is-fail'));
assert.ok(html.includes('recent-usage-row is-ok'));
assert.ok(html.includes('recent-usage-status is-fail">失败'));
assert.ok(html.includes('recent-usage-status is-ok">成功'));
assert.ok(html.includes('880 ms') && html.includes('376 ms'));
assert.ok(html.includes('upstream_error') && html.includes('HTTP 502'));
assert.ok(html.includes('class="usage-logs-cell-link"'), 'failure reason drills into usage logs');
assert.ok(html.includes("openUsageLogs({ service: 'tavily', result: 'failed', reason: &quot;upstream_error&quot; })"), 'reason drill keeps card service scope');
assert.equal((html.match(/title="在调用日志中按此失败原因筛选"/g) || []).length, 1, 'only failed rows get a reason drill button');
assert.equal((html.match(/title="在调用日志中按此端点筛选"/g) || []).length, 2, 'every row endpoint drills into usage logs');
assert.ok(html.includes("openUsageLogs({ service: 'tavily', endpoint: &quot;/api/search&quot; })"), 'endpoint drill keeps card service scope');
assert.equal((html.match(/title="在调用日志中按此结果筛选"/g) || []).length, 2, 'every row result drills into usage logs');
assert.ok(html.includes("openUsageLogs({ service: 'tavily', result: 'failed' })"), 'failed row result opens failed logs in card scope');
assert.ok(html.includes("openUsageLogs({ service: 'tavily', result: 'success' })"), 'success row result opens success logs in card scope');
assert.equal((html.match(/title="在调用日志中按此 Token 筛选"/g) || []).length, 1, 'rows with token id drill by token');
assert.ok(html.includes("openUsageLogs({ service: 'tavily', tokenId: 3 })"), 'token drill keeps card service scope');
assert.ok(html.includes('demo-bot'));
assert.ok(html.includes('onclick="openRequestDiagnostics()"'), 'header links to request diagnostics');
assert.ok(html.includes("openUsageLogs({ service: 'tavily' })"), 'header opens usage logs in current scope');
assert.ok(html.includes('全部日志'));
assert.ok(html.includes('href="/api/usage/export.csv?days=7&service=tavily"'), 'header links to CSV export');
assert.ok(html.includes('下载') || html.includes('download'), 'export link downloads the file');
assert.ok(html.includes('导出 CSV'));
assert.ok(html.includes('T(2026-12-22T00:22:14Z)'));
for (const label of ['时间', '端点', '结果', '耗时', '失败原因', 'Token']) {
  assert.ok(html.includes(`data-label="${label}"`), `mobile label ${label}`);
}
assert.ok(!html.includes('NaN') && !html.includes('undefined'));

renderRecentUsage('tavily', {hours: 168, rows: [
  {id: 3, endpoint: '<img src=x>', success: false, latency_ms: null, created_at: '',
   failure_reason: '<script>bad</script>', upstream_status: 500, token_id: 7, token_name: ''},
]});
const xss = containers['recent-usage-tavily'].innerHTML;
assert.ok(!xss.includes('<script>') && !xss.includes('<img src=x>'));
assert.ok(xss.includes('&lt;script&gt;bad&lt;/script&gt;'));
assert.ok(!xss.includes('reason: "<script>') && xss.includes('reason: &quot;&lt;script&gt;bad&lt;/script&gt;&quot;'), 'reason value is JSON+HTML escaped');
renderRecentUsage('overview', {hours: 168, rows: [
  {id: 5, endpoint: '/api/search', success: false, latency_ms: 10, created_at: '2026-12-22T00:00:00Z',
   failure_reason: 'rate_limited', upstream_status: 429, token_id: null, token_name: ''},
]});
assert.ok(containers['recent-usage-overview'].innerHTML.includes("openUsageLogs({ service: 'all', result: 'failed', reason: &quot;rate_limited&quot; })"), 'overview card drills with all services');
assert.ok(containers['recent-usage-overview'].innerHTML.includes("openUsageLogs({ service: 'all', result: 'failed' })"), 'overview result drill keeps all services');
assert.ok(!containers['recent-usage-overview'].innerHTML.includes('title="在调用日志中按此 Token 筛选"'), 'missing token id stays plain text');
renderRecentUsage('mysearch', {hours: 168, rows: [
  {id: 6, endpoint: '/api/search', success: false, latency_ms: 10, created_at: '2026-12-22T00:00:00Z',
   failure_reason: 'quota_exhausted', upstream_status: 429, token_id: 2, token_name: 'mcp'},
]});
assert.ok(containers['recent-usage-mysearch'].innerHTML.includes("openUsageLogs({ service: 'mysearch', result: 'failed', reason: &quot;quota_exhausted&quot; })"), 'mysearch card drills with mysearch scope');
assert.ok(containers['recent-usage-mysearch'].innerHTML.includes("openUsageLogs({ service: 'mysearch', result: 'failed' })"), 'mysearch result drill keeps mysearch scope');
assert.ok(containers['recent-usage-mysearch'].innerHTML.includes("openUsageLogs({ service: 'mysearch', tokenId: 2 })"), 'mysearch token drill keeps mysearch scope');
assert.ok(xss.includes('#7'), 'falls back to token id when name is empty');
assert.ok(xss.includes("openUsageLogs({ service: 'tavily', tokenId: 7 })"), 'token id fallback still drills');
assert.ok(xss.includes('未同步'), 'invalid time uses placeholder');
assert.ok(xss.includes('—'), 'missing latency uses placeholder');

renderRecentUsage('tavily', {hours: 168, rows: [
  {id: 4, endpoint: '/x', success: true, latency_ms: 5, created_at: '2026-12-22T00:00:00Z',
   failure_reason: '', upstream_status: null, token_id: 9, token_name: '<b>x</b>'},
  {id: 5, endpoint: '', success: true, latency_ms: 5, created_at: '2026-12-22T00:00:00Z',
   failure_reason: '', upstream_status: null, token_id: null, token_name: ''},
]});
const escaped = containers['recent-usage-tavily'].innerHTML;
assert.ok(!escaped.includes('<b>x</b>') && escaped.includes('&lt;b&gt;x&lt;/b&gt;'));
assert.equal((escaped.match(/title="在调用日志中按此端点筛选"/g) || []).length, 1, 'missing endpoint stays a placeholder');
assert.ok(escaped.includes("openUsageLogs({ service: 'tavily', endpoint: &quot;/x&quot; })"));
assert.equal((escaped.match(/title="在调用日志中按此 Token 筛选"/g) || []).length, 1, 'row without token id keeps token placeholder');
""")

    def test_summary_strip_and_endpoint_chips(self) -> None:
        self.run_console(("formatUsageWindow", "renderRecentUsage", "formatSuccessRate"), r"""
renderRecentUsage('tavily', {hours: 168,
  summary: {total: 263, success: 250, failed: 13, p50_ms: 420, p95_ms: 1850},
  top_endpoints: [{endpoint: '/api/search', count: 250}, {endpoint: '<b>x</b>', count: 3}],
  rows: [{id: 1, endpoint: '/api/search', success: true, latency_ms: 376,
    created_at: '2026-12-21T17:20:50Z', failure_reason: '', upstream_status: null, token_id: null, token_name: ''}],
});
const html = containers['recent-usage-tavily'].innerHTML;
assert.ok(html.includes('近 7 天共 <b>263</b> 次'));
assert.ok(html.includes('成功 <b>250</b>'));
assert.ok(html.includes('失败 <b>13</b>'));
assert.ok(html.includes('成功率 <b>95%</b>'));
assert.ok(html.includes('p50 <b>420</b> ms'));
assert.ok(html.includes('p95 <b>1,850</b> ms'));
assert.ok(html.includes('class="recent-usage-summary"'));
assert.ok(html.includes('recent-usage-endpoint'));
assert.equal((html.match(/<button type="button" class="recent-usage-endpoint"/g) || []).length, 2, 'endpoint chips are log drill buttons');
assert.ok(html.includes("openUsageLogs({ service: 'tavily', endpoint: &quot;/api/search&quot;, result: 'all' })"), 'endpoint chip keeps card service scope');
assert.ok(html.includes('title="在调用日志中按此端点筛选"'));
assert.ok(html.includes('×250') && html.includes('×3'));
assert.ok(!html.includes('<b>x</b>') && html.includes('&lt;b&gt;x&lt;/b&gt;'), 'endpoint labels are escaped');
assert.ok(html.includes('endpoint: &quot;&lt;b&gt;x&lt;/b&gt;&quot;'), 'endpoint chip value is JSON+HTML escaped');
assert.ok(!html.includes('NaN') && !html.includes('undefined'));

renderRecentUsage('tavily', {hours: 168,
  summary: {total: 1, success: 1, failed: 0, p50_ms: null, p95_ms: null},
  top_endpoints: [],
  rows: [{id: 2, endpoint: '/api/search', success: true, latency_ms: null,
    created_at: '2026-12-21T17:20:50Z', failure_reason: '', upstream_status: null, token_id: null, token_name: ''}],
});
const noLatency = containers['recent-usage-tavily'].innerHTML;
assert.ok(noLatency.includes('近 7 天共 <b>1</b> 次'));
assert.ok(!noLatency.includes('p50') && !noLatency.includes('p95'), 'null percentiles are omitted');
assert.ok(!noLatency.includes('recent-usage-endpoints'), 'no endpoint chips when list is empty');

renderRecentUsage('tavily', {hours: 168, rows: [{id: 3, endpoint: '/x', success: true, latency_ms: 5,
  created_at: '2026-12-21T17:20:50Z', failure_reason: '', upstream_status: null, token_id: null, token_name: ''}]});
assert.ok(!containers['recent-usage-tavily'].innerHTML.includes('recent-usage-summary'), 'missing summary renders no strip');
""")

    def test_slow_rows_marked_above_p95(self) -> None:
        self.run_console(("formatUsageWindow", "renderRecentUsage", "formatSuccessRate"), r"""
renderRecentUsage('tavily', {hours: 168,
  summary: {total: 10, success: 9, failed: 1, p50_ms: 200, p95_ms: 900},
  rows: [
    {id: 2, endpoint: '/api/search', success: true, latency_ms: 1200,
     created_at: '2026-12-22T00:00:00Z', failure_reason: '', upstream_status: null, token_id: null, token_name: ''},
    {id: 1, endpoint: '/api/search', success: true, latency_ms: 900,
     created_at: '2026-12-22T00:00:00Z', failure_reason: '', upstream_status: null, token_id: null, token_name: ''},
  ]});
const html = containers['recent-usage-tavily'].innerHTML;
assert.equal((html.match(/class="recent-usage-slow"/g) || []).length, 1, 'only strictly above p95 is marked');
assert.ok(html.includes('1,200 ms <span class="recent-usage-slow" title="高于窗口 p95（900 ms）">偏慢</span>'));
assert.ok(!html.includes('NaN') && !html.includes('undefined'));

renderRecentUsage('tavily', {hours: 168,
  summary: {total: 1, success: 1, failed: 0, p50_ms: 0, p95_ms: 0},
  rows: [{id: 3, endpoint: '/x', success: true, latency_ms: 50,
    created_at: '2026-12-22T00:00:00Z', failure_reason: '', upstream_status: null, token_id: null, token_name: ''}]});
assert.ok(!containers['recent-usage-tavily'].innerHTML.includes('recent-usage-slow'), 'zero p95 marks nothing');

renderRecentUsage('tavily', {hours: 168, rows: [{id: 4, endpoint: '/x', success: true, latency_ms: 50,
  created_at: '2026-12-22T00:00:00Z', failure_reason: '', upstream_status: null, token_id: null, token_name: ''}]});
assert.ok(!containers['recent-usage-tavily'].innerHTML.includes('recent-usage-slow'), 'missing summary marks nothing');
""")

    def test_empty_and_missing_states(self) -> None:
        self.run_console(("formatUsageWindow", "renderRecentUsage", "formatSuccessRate"), r"""
renderRecentUsage('tavily', {hours: 24, rows: []});
assert.ok(containers['recent-usage-tavily'].innerHTML.includes('近 1 天内没有本地 usage_logs 记录'));
assert.ok(!containers['recent-usage-tavily'].innerHTML.includes('recent-usage-table'));
assert.ok(containers['recent-usage-tavily'].innerHTML.includes('onclick="openRequestDiagnostics()"'), 'empty state still links to diagnostics');
assert.ok(containers['recent-usage-tavily'].innerHTML.includes("openUsageLogs({ service: 'tavily' })"), 'empty state still opens usage logs');
assert.ok(containers['recent-usage-tavily'].innerHTML.includes('/api/usage/export.csv?days=7&service=tavily'), 'empty state still offers export');

renderRecentUsage('social', {hours: 168, rows: []});
assert.ok(containers['recent-usage-social'].innerHTML.includes('service=social'), 'social exports its own scope');
renderRecentUsage('overview', {hours: 168, rows: []});
assert.ok(containers['recent-usage-overview'].innerHTML.includes('/api/usage/export.csv?days=7&service=all'), 'overview export maps to all');
renderRecentUsage('mysearch', {hours: 168, rows: []});
assert.ok(containers['recent-usage-mysearch'].innerHTML.includes('/api/usage/export.csv?days=7&service=mysearch'), 'mysearch export keeps its token scope');
assert.ok(containers['recent-usage-overview'].innerHTML.includes('service=all'), 'overview exports all services');
renderRecentUsage('tavily', {});
assert.ok(containers['recent-usage-tavily'].innerHTML.includes('近 7 天内没有本地 usage_logs 记录'));
renderRecentUsage('firecrawl', {rows: []});  // 容器不存在时不报错
""")

    def test_window_label_formatting(self) -> None:
        self.run_console(("formatUsageWindow",), r"""
assert.equal(formatUsageWindow(168), '7 天');
assert.equal(formatUsageWindow(24), '1 天');
assert.equal(formatUsageWindow(48), '2 天');
assert.equal(formatUsageWindow(6), '6 小时');
assert.equal(formatUsageWindow(1), '1 小时');
assert.equal(formatUsageWindow(0), '1 小时');
assert.equal(formatUsageWindow(undefined), '1 小时');
assert.equal(formatUsageWindow(36), '36 小时');
""")

    def test_mysearch_quickstart_wires_recent_usage_container(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertIn('<div id="recent-usage-mysearch" class="recent-usage-shell"></div>', source)
        self.assertIn("renderRecentUsage('mysearch', mysearch?.recent_usage);", source)
        self.assertIn("const exportService = service === 'overview' ? 'all' : service;", source)

    def test_social_workspace_wires_recent_usage_container(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertIn('id="recent-usage-social"', source)
        self.assertIn("renderRecentUsage('social', social?.recent_usage)", source)

    def test_mobile_rules_live_in_the_720_media_block(self) -> None:
        # 移动端覆盖必须落在 @media (max-width: 720px) 内；放进 @container 块里会静默失效。
        css = (REPO_ROOT / "proxy/static/css/console.css").read_text(encoding="utf-8")
        media_start = css.index("@media (max-width: 720px) {")
        depth, index = 0, media_start
        while index < len(css):
            if css[index] == "{":
                depth += 1
            elif css[index] == "}":
                depth -= 1
                if depth == 0:
                    break
            index += 1
        block = css[media_start:index + 1]
        for selector in (".recent-usage-table thead", ".overview-alert", ".overview-access-stats", ".command-palette-foot", ".shortcut-help-shell"):
            self.assertIn(selector, block)
        self.assertNotIn("hero-focus-stamp {\n    display: none", block, '移动端保留刷新按钮')
        self.assertIn(".ops-current .hero-focus-stamp", block)
        self.assertIn(".recent-usage-head {", css)


if __name__ == "__main__":
    unittest.main()
