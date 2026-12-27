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
const containers = {'recent-usage-tavily': {innerHTML: ''}};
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
        self.run_console(("formatUsageWindow", "renderRecentUsage"), r"""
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
assert.ok(html.includes('demo-bot'));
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
assert.ok(xss.includes('#7'), 'falls back to token id when name is empty');
assert.ok(xss.includes('未同步'), 'invalid time uses placeholder');
assert.ok(xss.includes('—'), 'missing latency uses placeholder');

renderRecentUsage('tavily', {hours: 168, rows: [
  {id: 4, endpoint: '/x', success: true, latency_ms: 5, created_at: '2026-12-22T00:00:00Z',
   failure_reason: '', upstream_status: null, token_id: 9, token_name: '<b>x</b>'},
]});
const escaped = containers['recent-usage-tavily'].innerHTML;
assert.ok(!escaped.includes('<b>x</b>') && escaped.includes('&lt;b&gt;x&lt;/b&gt;'));
""")

    def test_empty_and_missing_states(self) -> None:
        self.run_console(("formatUsageWindow", "renderRecentUsage"), r"""
renderRecentUsage('tavily', {hours: 24, rows: []});
assert.ok(containers['recent-usage-tavily'].innerHTML.includes('近 1 天内没有本地 usage_logs 记录'));
assert.ok(!containers['recent-usage-tavily'].innerHTML.includes('recent-usage-table'));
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
        for selector in (".recent-usage-table thead", ".overview-alert", ".overview-access-stats"):
            self.assertIn(selector, block)


if __name__ == "__main__":
    unittest.main()
