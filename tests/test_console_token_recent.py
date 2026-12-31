"""Token 详情抽屉「最近调用」列表（renderTokenRecentCalls / loadTokenRecentCalls）回归测试。"""

from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
CONSOLE = REPO_ROOT / "proxy/static/js/console.js"
CSS = REPO_ROOT / "proxy/static/css/console.css"

HARNESS = r"""
const assert = require('node:assert/strict');
const elements = {};
function makeEl(id) {
  return {id, innerHTML: '', textContent: ''};
}
elements['token-recent-calls'] = makeEl('token-recent-calls');
elements['key-recent-calls'] = makeEl('key-recent-calls');
const document = {getElementById: id => elements[id] || null};
const fmtNum = value => Number(value ?? 0).toLocaleString('en-US');
const escapeHtml = value => String(value ?? '')
  .replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;').replaceAll("'", '&#39;');
const formatTime = iso => (iso ? `T(${iso})` : '未同步');
const apiCalls = [];
const apiPayloads = [];
async function api(method, path) {
  apiCalls.push([method, path]);
  if (!apiPayloads.length) throw new Error('no payload queued');
  const next = apiPayloads.shift();
  if (next instanceof Error) throw next;
  return next;
}
let tokenRecentGeneration = 0;
const flush = () => new Promise(resolve => setTimeout(resolve, 0));
"""

FUNCTIONS = ("renderTokenRecentCalls", "loadTokenRecentCalls", "formatSuccessRate")


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleTokenRecentCallsTests(unittest.TestCase):
    def run_console(self, scenario: str) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        parts = [HARNESS]
        for name in FUNCTIONS:
            match = re.search(rf"^(?:async )?function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            parts.append(source[start:end])
        parts.append("(async () => {\n" + scenario + "\n})().catch(error => { console.error(error); process.exitCode = 1; });")
        result = subprocess.run(["node"], input="\n".join(parts), text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_render_rows_and_empty_state(self) -> None:
        self.run_console(r"""
renderTokenRecentCalls({rows: [
  {id: 2, endpoint: '/api/search', success: false, latency_ms: 880, created_at: '2026-12-29T01:00:00Z', failure_reason: 'rate_limited'},
  {id: 1, endpoint: '/api/extract', success: true, latency_ms: 120, created_at: '2026-12-29T00:00:00Z', failure_reason: ''},
  {id: 3, endpoint: '<img src=x>', success: true, latency_ms: null, created_at: '', failure_reason: ''},
], total: 12, success_count: 10, failed_count: 2, p50_ms: 120, p95_ms: 880}, 7, 'tavily');
const html = elements['token-recent-calls'].innerHTML;
assert.ok(html.includes('token-recent-list'));
assert.equal((html.match(/class="token-recent-summary"/g) || []).length, 1, 'summary line renders above the recent list');
assert.ok(html.includes('近 7 天共 <b>12</b> 次'), 'summary carries 7-day total');
assert.ok(html.includes('成功 <b>10</b>') && html.includes('失败 <b>2</b>'), 'summary carries success/failed counts');
assert.ok(html.includes('成功率 <b>83%</b>'), 'summary carries success rate');
assert.ok(html.includes('p50 <b>120</b> ms') && html.includes('p95 <b>880</b> ms'), 'summary carries percentiles');
assert.ok(html.indexOf('token-recent-summary') < html.indexOf('token-recent-list'), 'summary appears before the row list');
assert.equal((html.match(/class="token-recent-row"/g) || []).length, 3);
assert.ok(html.includes('rate_limited') && html.includes('880 ms'));
assert.equal((html.match(/title="在调用日志中按此端点筛选"/g) || []).length, 3, 'endpoint cells drill into logs');
assert.ok(html.includes("openUsageLogs({ service: 'tavily', tokenId: 7, endpoint: &quot;/api/search&quot;, result: 'all' })"), 'endpoint drill keeps token and service scope');
assert.equal((html.match(/title="在调用日志中按此结果筛选"/g) || []).length, 3, 'result cells drill into logs');
assert.ok(html.includes("openUsageLogs({ service: 'tavily', tokenId: 7, result: 'failed' })"), 'failed result drill keeps token scope');
assert.ok(html.includes("openUsageLogs({ service: 'tavily', tokenId: 7, result: 'success' })"), 'success result drill keeps token scope');
assert.equal((html.match(/title="在调用日志中按此失败原因筛选"/g) || []).length, 1, 'only failed rows get a reason drill');
assert.ok(html.includes("openUsageLogs({ service: 'tavily', tokenId: 7, result: 'failed', reason: &quot;rate_limited&quot; })"), 'reason drill keeps token scope and failed result');
assert.ok(html.includes('endpoint: &quot;&lt;img src=x&gt;&quot;'), 'endpoint value is JSON+HTML escaped');
assert.ok(html.includes('recent-usage-status is-fail">失败'));
assert.ok(html.includes('recent-usage-status is-ok">成功'));
assert.ok(html.includes('T(2026-12-29T01:00:00Z)'));
assert.ok(html.includes('—'), 'missing latency uses placeholder');
assert.ok(html.includes('未同步'), 'missing time uses placeholder');
assert.ok(!html.includes('<img src=x>') && html.includes('&lt;img src=x&gt;'));
assert.ok(!html.includes('NaN') && !html.includes('undefined'));
assert.equal((html.match(/token-recent-reason/g) || []).length, 1, 'only failed rows render a reason line');

renderTokenRecentCalls({rows: [{id: 4, endpoint: '/x', success: true, latency_ms: 5, created_at: '', failure_reason: ''}]}, null, 'tavily');
assert.ok(elements['token-recent-calls'].innerHTML.includes('token-recent-endpoint">/x</span>'), 'missing token id falls back to plain endpoint text');
assert.ok(!elements['token-recent-calls'].innerHTML.includes('在调用日志中按此结果筛选'), 'missing token id keeps result as plain text');
assert.ok(!elements['token-recent-calls'].innerHTML.includes('token-recent-summary'), 'missing stats omits the summary line');
renderTokenRecentCalls({rows: [], total: 0, success_count: 0, failed_count: 0});
assert.ok(elements['token-recent-calls'].innerHTML.includes('近 7 天没有该 Token 的调用记录'));
assert.ok(!elements['token-recent-calls'].innerHTML.includes('token-recent-summary'), 'empty state omits the summary line');
renderTokenRecentCalls(null);
assert.ok(elements['token-recent-calls'].innerHTML.includes('近 7 天没有该 Token 的调用记录'));

renderTokenRecentCalls({rows: [
  {id: 9, endpoint: '/api/scrape', success: false, latency_ms: 2100, created_at: '2026-12-29T02:00:00Z', failure_reason: 'timeout'},
], total: 1, success_count: 0, failed_count: 1, p50_ms: 2100, p95_ms: null}, 214, 'firecrawl', 'key');
const keyHtml = elements['key-recent-calls'].innerHTML;
assert.ok(keyHtml.includes('近 7 天共 <b>1</b> 次'), 'key summary carries 7-day total');
assert.ok(keyHtml.includes('p50 <b>2,100</b> ms'), 'key summary formats percentiles');
assert.ok(!keyHtml.includes('p95 <b>'), 'null p95 is omitted from the key summary');
assert.ok(keyHtml.includes("openUsageLogs({ service: 'firecrawl', keyId: 214, endpoint: &quot;/api/scrape&quot;, result: 'all' })"), 'key endpoint drill uses keyId');
assert.ok(keyHtml.includes("openUsageLogs({ service: 'firecrawl', keyId: 214, result: 'failed' })"), 'key failed drill uses keyId');
assert.ok(keyHtml.includes("openUsageLogs({ service: 'firecrawl', keyId: 214, result: 'failed', reason: &quot;timeout&quot; })"), 'key reason drill uses keyId');
assert.ok(!keyHtml.includes('tokenId'), 'key recent rows never emit tokenId');
assert.ok(!elements['token-recent-calls'].innerHTML.includes('keyId: 214'), 'token container untouched by key render');
renderTokenRecentCalls({rows: []}, 214, 'firecrawl', 'key');
assert.ok(elements['key-recent-calls'].innerHTML.includes('近 7 天没有该 Key 的调用记录'));
""")

    def test_load_fetches_token_scope_and_guards_stale_generation(self) -> None:
        self.run_console(r"""
apiPayloads.push({rows: [{id: 1, endpoint: '/old', success: true, latency_ms: 10, created_at: '', failure_reason: ''}]});
apiPayloads.push({rows: [{id: 2, endpoint: '/new', success: true, latency_ms: 20, created_at: '', failure_reason: ''}]});
const first = loadTokenRecentCalls(7, 'tavily');
const second = loadTokenRecentCalls(9, 'firecrawl');
await Promise.all([first, second]);
assert.deepEqual(apiCalls[0], ['GET', '/api/usage/logs?hours=168&service=all&token_id=7&sort=newest&page=1&page_size=5']);
assert.deepEqual(apiCalls[1], ['GET', '/api/usage/logs?hours=168&service=all&token_id=9&sort=newest&page=1&page_size=5']);
const html = elements['token-recent-calls'].innerHTML;
assert.ok(html.includes('/new'), 'latest drawer request wins');
assert.ok(!html.includes('/old'), 'stale response is discarded');
apiPayloads.push({rows: [{id: 3, endpoint: '/x', success: true, latency_ms: 5, created_at: '', failure_reason: ''}]});
await loadTokenRecentCalls(11, 'exa');
assert.ok(elements['token-recent-calls'].innerHTML.includes("openUsageLogs({ service: 'exa', tokenId: 11, endpoint: &quot;/x&quot;, result: 'all' })"), 'drill uses latest token and service');

apiPayloads.push(new Error('boom'));
await loadTokenRecentCalls(12, 'tavily');
assert.ok(elements['token-recent-calls'].innerHTML.includes('读取最近调用失败，请重试。'));

apiPayloads.push(new Error('Unauthorized'));
await loadTokenRecentCalls(13, 'tavily');
assert.ok(elements['token-recent-calls'].innerHTML.includes('正在读取最近调用'), '401 leaves the loading hint for the logout path');

apiPayloads.push({rows: [{id: 4, endpoint: '/v1/scrape', success: true, latency_ms: 30, created_at: '', failure_reason: ''}]});
await loadTokenRecentCalls(214, 'firecrawl', 'key');
assert.deepEqual(apiCalls[apiCalls.length - 1], ['GET', '/api/usage/logs?hours=168&service=all&key_id=214&sort=newest&page=1&page_size=5']);
assert.ok(elements['key-recent-calls'].innerHTML.includes("openUsageLogs({ service: 'firecrawl', keyId: 214, endpoint: &quot;/v1/scrape&quot;, result: 'all' })"), 'key scope fetch renders into key container with keyId drill');
assert.ok(elements['key-recent-calls'].innerHTML.includes('/v1/scrape'));

apiPayloads.push(new Error('boom'));
await loadTokenRecentCalls(215, 'firecrawl', 'key');
assert.ok(elements['key-recent-calls'].innerHTML.includes('读取最近调用失败，请重试。'));
""")

    def test_drawer_wiring_and_styles(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertIn('drawerSection(\'最近调用\', `<div id="token-recent-calls" class="token-recent-calls">', source)
        self.assertIn("loadTokenRecentCalls(token.id, service);", source)
        self.assertIn('drawerSection(\'最近调用\', `<div id="key-recent-calls" class="token-recent-calls">', source)
        self.assertIn("loadTokenRecentCalls(key.id, service, 'key');", source)
        self.assertIn('title="在调用日志中按此结果筛选"', source)
        self.assertIn('title="在调用日志中按此失败原因筛选"', source)
        self.assertIn("${scopeField}: ${tokenIdValue}, result: 'failed', reason: ${escapeHtml(JSON.stringify(String(row.failure_reason)))}", source)
        self.assertIn("const scopeQuery = `${isKey ? 'key_id' : 'token_id'}=${encodeURIComponent(tokenId)}`;", source)
        self.assertIn("/api/usage/logs?hours=168&service=all&${scopeQuery}&sort=newest&page=1&page_size=5", source)
        css = CSS.read_text(encoding="utf-8")
        self.assertIn('近 7 天共 <b>${fmtNum(total)}</b> 次', source)
        self.assertIn(".token-recent-summary {", css)
        self.assertIn(".token-recent-list {", css)
        self.assertIn(".token-recent-row {", css)
        self.assertIn(".token-recent-reason {", css)
        self.assertIn("button.token-recent-endpoint {", css)


if __name__ == "__main__":
    unittest.main()
