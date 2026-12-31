from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path

from jinja2 import Environment, FileSystemLoader


ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "proxy/static/css/console.css"
FUNCTIONS = (
    "escapeHtml", "fmtNum", "formatTime", "formatSuccessRate", "drawerMetric", "drawerSection", "setStatus",
    "diagnosticDuration", "renderDiagnosticDistribution", "renderDiagnosticSummary",
    "renderDiagnosticUsage", "renderDiagnosticAttempt", "renderDiagnosticRequest",
    "renderRequestDiagnostics", "diagnosticsTitleFor", "diagnosticsLogScope", "applyDiagnosticService", "applyDiagnosticOutcome", "applyDiagnosticReason", "resetDiagnosticFilters", "diagnosticsSummaryText", "copyDiagnosticsSummary", "copyText", "loadRequestDiagnostics", "openDiagnosticsFailedLogs", "openDiagnosticsUsageLogs", "openRequestDiagnostics",
    "openDetailDrawer", "closeDetailDrawer",
    "parseDiagnosticsHash", "buildDiagnosticsHash", "syncDiagnosticsHash", "clearDiagnosticsHash",
    "copyDiagnosticsLink", "copyCurrentViewLink",
)


HARNESS = r"""
const assert = require('node:assert/strict');
const nodes = new Map();
function node(id) {
  if (!nodes.has(id)) {
    const classes = new Set();
    nodes.set(id, {id, innerHTML: '', textContent: '', disabled: false, attributes: {}, dataset: {},
      classList: {
        add: (...names) => names.forEach(name => classes.add(name)),
        remove: (...names) => names.forEach(name => classes.delete(name)),
        contains: name => classes.has(name),
        toggle(name, force) { if (force) classes.add(name); else classes.delete(name); },
      },
      setAttribute(name, value) { this.attributes[name] = value; },
      focus() { document.activeElement = this; },
    });
  }
  return nodes.get(id);
}
const document = {getElementById: node, activeElement: null};
const focusMemory = {};
const rememberOverlayFocus = id => { focusMemory[id] = document.activeElement; };
const restoreOverlayFocus = id => focusMemory[id]?.focus();
const syncOverlayState = () => {};
const focusOverlay = () => {};
let diagnosticsLoadGeneration = 0;
let diagnosticsService = 'mysearch';
let lastDiagnosticsPayload = null;
const flashButtonState = (el, label, tone) => { el.lastFlash = [label, tone]; };
const flush = () => new Promise(resolve => setTimeout(resolve, 0));
const USAGE_LOGS_HOURS_OPTIONS = [1, 24, 168, 720];
const usageLogCalls = [];
const openUsageLogs = options => usageLogCalls.push(options);
let PAGE_KIND = 'console';
let activeService = 'tavily';
let activeQuickstartTab = 'config';
const historyCalls = [];
const window = {
  location: {hash: '', href: 'http://127.0.0.1:9874/'},
  history: {
    pushState: (state, title, url) => { historyCalls.push(['push', url]); window.location.hash = url; window.location.href = 'http://127.0.0.1:9874/' + url; },
    replaceState: (state, title, url) => { historyCalls.push(['replace', url]); window.location.hash = url; window.location.href = 'http://127.0.0.1:9874/' + url; },
  },
};
const workspaceHashCalls = [];
const syncWorkspaceHash = (service, options) => { workspaceHashCalls.push([service, options]); };
const clipboard = [];
const writeClipboardText = async text => { clipboard.push(text); };
const toasts = [];
const showToast = (message, type) => toasts.push({message, type});
const getServiceDisplayLabel = service => service;
let api = async () => { throw new Error('API test not configured'); };
function deferred() {
  let resolve, reject;
  const promise = new Promise((ok, fail) => { resolve = ok; reject = fail; });
  return {promise, resolve, reject};
}
function summary(count, p50, p95) {
  return {count, success_count: count, failure_count: 0, degraded_count: 0,
    outcomes: {success: count}, failure_reasons: {}, p50_ms: p50, p95_ms: p95};
}
function payload() {
  return {hours: 24, service: 'mysearch', since: '2026-11-17 00:00:00',
    logical_requests: summary(1, 400, 400), physical_attempts: summary(2, 100, 300),
    recent_requests: [], recent_attempts: []};
}
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleDiagnosticTests(unittest.TestCase):
    def run_console(self, scenario: str) -> None:
        source = (ROOT / "proxy/static/js/console.js").read_text(encoding="utf-8")
        functions = []
        for name in FUNCTIONS:
            match = re.search(rf"^(?:async )?function {name}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            functions.append(source[start:end])
        script = HARNESS + "\n".join(functions) + "\n(async () => {\n" + scenario + "\n})().catch(error => { console.error(error); process.exitCode = 1; });"
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_render_separates_logical_attempts_and_usage_units_without_private_fields(self) -> None:
        self.run_console(r"""
const data = payload();
data.physical_attempts.failure_reasons = {auth_rejected: 1};
const attempt = {provider: 'exa', operation: 'search', outcome: 'success', elapsed_ms: 300,
  status_code: 200, phase: 'search', request_id: 'request-fixture', call_id: 'call-fixture',
  usage: [{name: 'cost', unit: 'usd', value: 0.000001}], query: 'PRIVATE_QUERY', key: 'PRIVATE_KEY', url: 'PRIVATE_URL'};
data.recent_requests = [{request_id: 'request-fixture', tool: 'search', outcome: 'success',
  started_at: '2026-11-17T00:00:00Z', elapsed_ms: 400, cache_hit: null,
  diagnostics: {call_count: 1, calls: [{call_id: 'runtime-call-fixture', provider: 'exa', operation: 'search', outcome: 'success', elapsed_ms: 400}], usage: [
    {provider: 'exa', name: 'cost', unit: 'usd', value: 0.000001},
    {provider: 'tavily', name: 'credits', unit: 'credits', value: 0},
  ]}, attempts: [attempt], query: 'PRIVATE_QUERY', key: 'PRIVATE_KEY', url: 'PRIVATE_URL'}];
data.recent_attempts = [attempt];
const html = renderRequestDiagnostics(data);
assert.ok(html.includes('逻辑请求') && html.includes('物理尝试'));
assert.ok(html.includes('400 ms') && html.includes('100 ms') && html.includes('300 ms'));
assert.ok(html.includes('auth_rejected') && html.includes('call-fixture'));
assert.ok(html.includes('运行时调用') && html.includes('runtime-call-fixture'));
assert.ok(html.includes('onclick="copyText(&quot;request-fixture&quot;, this)"'), 'request id has a copy button');
assert.ok(html.includes('onclick="copyText(&quot;runtime-call-fixture&quot;, this)"'), 'call id has a copy button');
assert.ok(html.includes('onclick="copyText(&quot;call-fixture&quot;, this)"'), 'attempt call id has a copy button');
assert.equal((html.match(/diagnostics-copy-id/g) || []).length, 6, 'request, runtime call and both attempt cards carry copy buttons');
const noIds = renderDiagnosticRequest({tool: 'search', outcome: 'success', elapsed_ms: 10, started_at: '2026-11-17T00:00:00Z',
  diagnostics: {calls: [{provider: 'exa', operation: 'search', outcome: 'success', elapsed_ms: 5, call_id: ''}]}, attempts: []});
assert.ok(!noIds.includes('diagnostics-copy-id'), 'missing ids omit copy buttons');
assert.ok(!renderDiagnosticAttempt({provider: 'exa', operation: 'search', outcome: 'success', elapsed_ms: 5, phase: 'search', usage: []}).includes('diagnostics-copy-id'), 'attempt without ids omits copy buttons');
assert.ok(html.includes('exa · cost：0.000001 usd'));
assert.ok(html.includes('tavily · credits：0 credits'));
assert.ok(html.includes('缓存：未知'));
for (const value of ['PRIVATE_QUERY', 'PRIVATE_KEY', 'PRIVATE_URL']) assert.ok(!html.includes(value));
assert.match(renderDiagnosticUsage([]), /用量未知/);
assert.equal(diagnosticDuration(null), '未知');
assert.equal(diagnosticDuration(0), '0 ms');
assert.match(renderDiagnosticUsage([{name: 'cost', unit: 'usd', value: null}], 'exa'), /未知 usd/);
assert.match(renderDiagnosticDistribution({'<img src=x>': 1}, ''), /&lt;img/);
assert.ok(!renderDiagnosticAttempt({...attempt, failure_reason: '<script>bad</script>'}).includes('<script>'));
""")

    def test_recent_request_attempts_are_bounded_and_explicitly_truncated(self) -> None:
        self.run_console(r"""
const attempts = Array.from({length: 21}, (_, index) => ({provider: 'exa', operation: 'search',
  outcome: 'success', elapsed_ms: index, request_id: 'request', call_id: `call-${index}-fixture`, usage: []}));
const html = renderDiagnosticRequest({tool: 'research', outcome: 'degraded', elapsed_ms: 1000,
  diagnostics: {call_count: 129, calls_truncated: 1, usage: []}, attempts});
assert.ok(html.includes('call-19-fixture'));
assert.ok(!html.includes('call-20-fixture'));
assert.ok(html.includes('仅显示前 20 条'));
assert.ok(html.includes('运行时调用明细已截断'));
""")

    def test_phase_summary_excludes_enclosing_tool_and_filter_reaches_server(self) -> None:
        self.run_console(r"""
const html = renderDiagnosticRequest({tool: 'search', diagnostics: {phases: [
  {name: 'search', elapsed_ms: 10000}, {name: 'request', elapsed_ms: 10000},
  {name: 'primary', elapsed_ms: 100}, {name: 'extract_url', elapsed_ms: 900},
] }});
assert.match(html.split('</summary>')[0], /最慢已记录阶段.*extract_url.*900 ms/);
assert.match(renderDiagnosticRequest({tool: 'search'}), /最慢已记录阶段.*未知/);
node('diagnostics-hours').value = '1';
node('diagnostics-outcome').value = 'deadline';
const calls = [];
api = async (...args) => { calls.push(args); return payload(); };
await loadRequestDiagnostics('exa');
assert.equal(calls[0][1], '/api/diagnostics?service=exa&hours=1&limit=20&outcome=deadline');
""")

    def test_keyword_input_reaches_server_and_open_drawer_has_field(self) -> None:
        self.run_console(r"""
const calls = [];
api = async (...args) => { calls.push(args); return payload(); };
node('diagnostics-hours').value = '24';
node('diagnostics-outcome').value = 'error';
node('diagnostics-q').value = '  rate_limited  ';
await loadRequestDiagnostics('exa');
assert.equal(calls[0][1], '/api/diagnostics?service=exa&hours=24&limit=20&outcome=error&q=rate_limited');
node('diagnostics-q').value = '   ';
await loadRequestDiagnostics('exa');
assert.equal(calls[1][1], '/api/diagnostics?service=exa&hours=24&limit=20&outcome=error', 'blank keyword is omitted');

await openRequestDiagnostics();
const body = node('detail-drawer-body').innerHTML;
assert.ok(body.includes('id="diagnostics-q"'), 'drawer exposes keyword input');
assert.ok(body.includes("event.key === 'Enter'"), 'Enter triggers reload');
assert.ok(body.includes('关键字（tool / request_id / 失败原因）'));
assert.ok(body.includes('id="diagnostics-limit"'), 'drawer exposes limit select');
assert.ok(body.includes('drawer-form-grid'), 'drawer uses two-column form grid');
assert.ok(body.includes('id="diagnostics-service"') && body.includes('Provider 范围'), 'drawer exposes provider scope selector');
assert.ok(body.includes('<option value="mysearch" selected>全部 provider</option>') || body.includes('<option value="tavily" selected>Tavily</option>'), 'provider scope select reflects current service');
assert.ok(body.includes('class="drawer-field-wide"'), 'keyword field spans full width');
assert.ok(body.includes('<option value="100">100 条</option>'), 'drawer exposes 100-row option');
node('diagnostics-limit').value = '50';
await loadRequestDiagnostics('exa');
assert.ok(calls.at(-1)[1].includes('limit=50'), 'limit select reaches server');
node('diagnostics-limit').value = '999';
await loadRequestDiagnostics('exa');
assert.ok(calls.at(-1)[1].includes('limit=20'), 'unsupported limit falls back to 20');
assert.ok(body.includes('<option value="720">近 30 天</option>'), 'drawer exposes 30-day range');
""")

    def test_open_reads_only_diagnostics_and_restores_focus(self) -> None:
        self.run_console(r"""
const calls = [];
api = async (...args) => { calls.push(args); return payload(); };
document.activeElement = node('diagnostics-trigger');
await openRequestDiagnostics();
assert.deepEqual(calls, [['GET', '/api/diagnostics?service=tavily&hours=24&limit=20']]);
assert.equal(document.activeElement, node('detail-drawer-title'));
assert.equal(node('detail-drawer-title').attributes.tabindex, '-1');
const drawerBody = node('detail-drawer-body').innerHTML;
for (const outcome of ['success', 'empty', 'degraded', 'unavailable', 'error', 'deadline', 'cancelled']) {
  assert.ok(drawerBody.includes(`<option value="${outcome}">`), `outcome option ${outcome}`);
}
assert.equal(node('diagnostics-refresh').disabled, false);
assert.equal(node('diagnostics-content').attributes['aria-busy'], 'false');
closeDetailDrawer();
assert.equal(document.activeElement, node('diagnostics-trigger'));
PAGE_KIND = 'mysearch';
await openRequestDiagnostics();
assert.equal(calls.at(-1)[1], '/api/diagnostics?service=mysearch&hours=24&limit=20');
""")

    def test_failed_logs_action_uses_drawer_service_and_hours(self) -> None:
        self.run_console(r"""
api = async () => payload();
node('diagnostics-hours').value = '168';
await openRequestDiagnostics();
let actions = node('detail-drawer-actions').innerHTML;
assert.ok(actions.includes('id="diagnostics-failed-logs"'));
assert.ok(actions.includes('id="diagnostics-all-logs"'), 'diagnostics drawer exposes an all-results log shortcut');
assert.ok(actions.includes("openDiagnosticsUsageLogs()"), 'all-logs action reads current drawer service');
assert.ok(actions.includes("openDiagnosticsFailedLogs()"), 'failed-logs action reads current drawer service');
openDiagnosticsUsageLogs('tavily');
assert.deepEqual(usageLogCalls.at(-1), {service: 'tavily', hours: 168}, 'all-logs action keeps hours but drops result filter');
openDiagnosticsFailedLogs('tavily');
assert.deepEqual(usageLogCalls.at(-1), {service: 'tavily', result: 'failed', hours: 168});

activeService = 'overview';
await openRequestDiagnostics();
actions = node('detail-drawer-actions').innerHTML;
assert.ok(actions.includes("openDiagnosticsFailedLogs()"), 'overview drawer failed-logs action reads current scope');
openDiagnosticsFailedLogs('all');
assert.deepEqual(usageLogCalls.at(-1), {service: 'all', result: 'failed', hours: 168});

node('diagnostics-hours').value = '720';
openDiagnosticsFailedLogs('exa');
assert.deepEqual(usageLogCalls.at(-1), {service: 'exa', result: 'failed', hours: 720});
node('diagnostics-hours').value = '999';
openDiagnosticsFailedLogs('exa');
assert.deepEqual(usageLogCalls.at(-1), {service: 'exa', result: 'failed'}, 'unsupported hours are omitted');
openDiagnosticsFailedLogs('');
assert.deepEqual(usageLogCalls.at(-1), {service: 'all', result: 'failed'});

PAGE_KIND = 'mysearch';
activeService = 'overview';
await openRequestDiagnostics();
actions = node('detail-drawer-actions').innerHTML;
assert.ok(actions.includes("openDiagnosticsFailedLogs()"), 'mysearch drawer failed-logs action reads current scope');
assert.ok(actions.includes("openDiagnosticsUsageLogs()"), 'mysearch all-logs action reads current scope');
node('diagnostics-hours').value = '999';
openDiagnosticsUsageLogs('mysearch');
assert.deepEqual(usageLogCalls.at(-1), {service: 'mysearch'}, 'unsupported hours are omitted for all-logs action');
openDiagnosticsUsageLogs('');
assert.deepEqual(usageLogCalls.at(-1), {service: 'all'});
""")

    def test_service_selector_updates_title_hash_and_log_scope(self) -> None:
        self.run_console(r"""
const calls = [];
api = async (...args) => { calls.push(args); return payload(); };
node('diagnostics-hours').value = '24';
node('diagnostics-outcome').value = '';
node('diagnostics-q').value = '';
node('diagnostics-limit').value = '20';
await openRequestDiagnostics({service: 'tavily', hours: 24});
assert.equal(node('detail-drawer-title').textContent, 'tavily 请求诊断');
assert.equal(node('detail-drawer').dataset.kind, 'diagnostics');
assert.ok(node('detail-drawer-body').innerHTML.includes('<option value="tavily" selected>Tavily</option>'));

node('diagnostics-service').value = 'firecrawl';
applyDiagnosticService('firecrawl');
await flush();
assert.equal(diagnosticsService, 'firecrawl');
assert.equal(node('detail-drawer-title').textContent, 'firecrawl 请求诊断');
assert.ok(calls.at(-1)[1].includes('service=firecrawl'), calls.at(-1)[1]);
assert.ok(window.location.hash.includes('service=firecrawl'), window.location.hash);
openDiagnosticsUsageLogs();
assert.deepEqual(usageLogCalls.at(-1), {service: 'firecrawl', hours: 24}, 'all-logs follows selected provider');
openDiagnosticsFailedLogs();
assert.deepEqual(usageLogCalls.at(-1), {service: 'firecrawl', result: 'failed', hours: 24});

activeService = 'overview';
node('diagnostics-service').value = 'mysearch';
applyDiagnosticService('mysearch');
await flush();
assert.equal(node('detail-drawer-title').textContent, '全站请求诊断', 'overview all-provider scope keeps global title');
assert.ok(calls.at(-1)[1].includes('service=mysearch'), calls.at(-1)[1]);
openDiagnosticsUsageLogs();
assert.deepEqual(usageLogCalls.at(-1), {service: 'all', hours: 24}, 'overview all-provider scope opens all-service logs');

PAGE_KIND = 'mysearch';
diagnosticsService = 'mysearch';
openDiagnosticsFailedLogs();
assert.deepEqual(usageLogCalls.at(-1), {service: 'mysearch', result: 'failed', hours: 24}, 'mysearch page all-provider scope keeps mysearch logs');
applyDiagnosticService('bogus');
await flush();
assert.equal(diagnosticsService, 'mysearch', 'unknown provider falls back to all-provider scope');
""")

    def test_physical_provider_breakdown_chips_filter_by_provider(self) -> None:
        self.run_console(r"""
const base = summary(5, 100, 300);
const withProviders = {...base, providers: {
  tavily: {count: 2, success_count: 1, failure_count: 1, degraded_count: 0, outcomes: {success: 1, error: 1}},
  firecrawl: {count: 1, success_count: 1, failure_count: 0, degraded_count: 0, outcomes: {success: 1}},
  xai: {count: 1, success_count: 0, failure_count: 0, degraded_count: 1, outcomes: {degraded: 1}},
  web: {count: 1, success_count: 1, failure_count: 0, degraded_count: 0, outcomes: {success: 1}},
}};
const html = renderDiagnosticSummary('物理尝试', withProviders, 'hint', {service: 'mysearch'});
assert.ok(html.includes('按 Provider 分布'), html);
assert.ok(html.includes('tavily · 2 · 成功率 50%'), html);
assert.ok(html.includes('firecrawl · 1 · 成功率 100%'), html);
assert.ok(html.includes('social · 1 · 降级 1'), html);
assert.ok(html.includes('title="成功 1 · 失败 1 · 降级 0 · 按此 Provider 筛选诊断"'), html);
assert.ok(html.includes('onclick="applyDiagnosticService(&quot;tavily&quot;)"'), html);
assert.ok(html.includes('onclick="applyDiagnosticService(&quot;social&quot;)"'), html);
assert.ok(html.includes('<span class="tag" title="成功 1 · 失败 0 · 降级 0 · 按此 Provider 筛选诊断">web · 1 · 成功率 100%</span>'), html);
const hidden = renderDiagnosticSummary('物理尝试', withProviders, 'hint', {service: 'tavily'});
assert.ok(!hidden.includes('按 Provider 分布'), hidden);
const noProviders = renderDiagnosticSummary('物理尝试', base, 'hint', {service: 'mysearch'});
assert.ok(!noProviders.includes('按 Provider 分布'), noProviders);
""")

    def test_distribution_chips_apply_filters_and_reload(self) -> None:
        self.run_console(r"""
const data = payload();
data.logical_requests = summary(3, 100, 200);
data.logical_requests.outcomes = {success: 2, error: 1};
data.logical_requests.failure_reasons = {rate_limited: 1};
const html = renderRequestDiagnostics(data);
assert.ok(html.includes('onclick="applyDiagnosticOutcome(&quot;error&quot;)"'), 'outcome chips drill into outcome filter');
assert.ok(html.includes('onclick="applyDiagnosticReason(&quot;rate_limited&quot;)"'), 'failure reason chips drill into keyword filter');
assert.ok(html.includes('title="按此结果筛选逻辑请求"') && html.includes('title="按此失败原因筛选逻辑请求"'));
const calls = [];
api = async (...args) => { calls.push(args); return payload(); };
node('diagnostics-outcome').value = '';
node('diagnostics-q').value = '';
await openRequestDiagnostics();
assert.equal(diagnosticsService, 'tavily');
node('diagnostics-outcome').value = '';
applyDiagnosticOutcome('error');
await flush();
assert.equal(node('diagnostics-outcome').value, 'error');
assert.ok(calls.at(-1)[1].includes('outcome=error'), calls.at(-1)[1]);
node('diagnostics-q').value = '';
applyDiagnosticReason('rate_limited');
await flush();
assert.equal(node('diagnostics-q').value, 'rate_limited');
assert.ok(calls.at(-1)[1].includes('q=rate_limited'), calls.at(-1)[1]);
""")

    def test_empty_requests_offer_clear_filters_action(self) -> None:
        self.run_console(r"""
const data = payload();
data.outcome = 'error';
data.q = 'rate_limited';
const html = renderRequestDiagnostics(data);
assert.ok(html.includes('当前筛选暂无记录。'), 'empty requests hint stays');
assert.ok(html.includes('onclick="resetDiagnosticFilters()"'), 'empty hint offers clear filters');
assert.ok(html.includes('清除筛选'));
const calls = [];
api = async (...args) => { calls.push(args); return payload(); };
node('diagnostics-outcome').value = 'error';
node('diagnostics-q').value = 'rate_limited';
diagnosticsService = 'firecrawl';
resetDiagnosticFilters();
await flush();
assert.equal(node('diagnostics-outcome').value, '', 'outcome cleared');
assert.equal(node('diagnostics-q').value, '', 'keyword cleared');
assert.ok(calls.at(-1)[1].includes('/api/diagnostics?service=firecrawl'), calls.at(-1)[1]);
assert.ok(!calls.at(-1)[1].includes('outcome=') && !calls.at(-1)[1].includes('q='), calls.at(-1)[1]);
""")

    def test_active_filters_offer_clear_action_with_results(self) -> None:
        self.run_console(r"""
const data = payload();
data.outcome = 'error';
data.q = 'rate_limited';
data.recent_requests = [{request_id: 'request-fixture', tool: 'search', outcome: 'error',
  started_at: '2026-11-17T00:00:00Z', elapsed_ms: 400, cache_hit: null,
  diagnostics: {call_count: 1, calls: [], usage: []}, attempts: []}];
const html = renderRequestDiagnostics(data);
assert.equal((html.match(/diagnostics-clear-filters/g) || []).length, 1, 'one clear button when filtered results exist');
assert.ok(html.includes('onclick="resetDiagnosticFilters()"'));
const plain = renderRequestDiagnostics(payload());
assert.ok(!plain.includes('diagnostics-clear-filters'), 'no clear button without active filters');
""")

    def test_active_filter_chips_and_limit_hint(self) -> None:
        self.run_console(r"""
const data = payload();
data.limit = 50;
data.outcome = 'error';
data.q = 'rate_limited';
data.logical_requests = summary(3, 100, 200);
data.logical_requests.outcomes = {success: 2, error: 1};
data.logical_requests.failure_reasons = {rate_limited: 1, timeout: 2};
const html = renderRequestDiagnostics(data);
assert.ok(html.includes('明细最多 50 条'), 'limit hint follows payload');
assert.ok(html.includes('class="tag tag-button is-active" aria-pressed="true" title="按此结果筛选逻辑请求" onclick="applyDiagnosticOutcome(&quot;error&quot;)"'), 'active outcome chip');
assert.ok(html.includes('class="tag tag-button" aria-pressed="false" title="按此结果筛选逻辑请求" onclick="applyDiagnosticOutcome(&quot;success&quot;)"'), 'inactive outcome chip');
assert.ok(html.includes('class="tag tag-button is-active" aria-pressed="true" title="按此失败原因筛选逻辑请求" onclick="applyDiagnosticReason(&quot;rate_limited&quot;)"'), 'active reason chip');
assert.ok(html.includes('class="tag tag-button" aria-pressed="false" title="按此失败原因筛选逻辑请求" onclick="applyDiagnosticReason(&quot;timeout&quot;)"'), 'inactive reason chip');
assert.equal((html.match(/tag-button is-active/g) || []).length, 2, 'one active chip per dimension');
const plain = renderRequestDiagnostics(payload());
assert.ok(plain.includes('明细最多 20 条'), 'missing limit falls back to 20');
assert.ok(!plain.includes('tag-button is-active'), 'no active chip without filters');
assert.ok(plain.includes('当前范围暂无记录。'), 'unfiltered empty state does not blame filters');
assert.ok(!plain.includes('diagnostics-clear-filters'), 'unfiltered empty state hides clear filters button');
""")

    def test_load_error_retry_and_old_generation_do_not_replace_new_content(self) -> None:
        self.run_console(r"""
const first = deferred();
api = () => first.promise;
const oldOpen = openRequestDiagnostics();
assert.equal(node('diagnostics-refresh').disabled, true);
closeDetailDrawer();
const second = deferred();
api = () => second.promise;
activeService = 'exa';
const currentOpen = openRequestDiagnostics();
second.resolve(payload());
await currentOpen;
const currentHtml = node('diagnostics-content').innerHTML;
const stale = payload();
stale.logical_requests = summary(999, 999, 999);
first.resolve(stale);
await oldOpen;
assert.equal(node('diagnostics-content').innerHTML, currentHtml);
api = async () => { throw new Error('https://private.example/?key=PRIVATE_KEY'); };
await loadRequestDiagnostics('exa');
assert.equal(node('diagnostics-content').innerHTML, currentHtml);
assert.match(node('diagnostics-status').textContent, /读取请求诊断失败/);
assert.ok(!node('diagnostics-status').textContent.includes('PRIVATE_KEY'));
assert.equal(node('diagnostics-refresh').disabled, false);
assert.equal(node('diagnostics-refresh').textContent, '重试读取诊断');
api = async () => payload();
await loadRequestDiagnostics('exa');
assert.equal(node('diagnostics-refresh').textContent, '刷新诊断');
const late = deferred();
api = () => late.promise;
const pending = loadRequestDiagnostics('exa');
openDetailDrawer({title: 'Token details', bodyHtml: 'token-fixture'});
late.resolve(stale);
await pending;
assert.equal(node('detail-drawer-body').innerHTML, 'token-fixture');
""")


    def test_parse_and_build_diagnostics_hash(self) -> None:
        self.run_console(r"""
assert.deepEqual(parseDiagnosticsHash('#/diagnostics'), {});
assert.deepEqual(parseDiagnosticsHash('#/diagnostics?service=exa&hours=168&outcome=error&q=rate_limited&limit=50'), {
  service: 'exa', hours: 168, outcome: 'error', q: 'rate_limited', limit: 50,
});
assert.deepEqual(parseDiagnosticsHash('#/diagnostics?service=bad&hours=48&outcome=weird&limit=999&q=%20'), {});
assert.deepEqual(parseDiagnosticsHash('#/diagnostics?hours=1&limit=20'), {hours: 1, limit: 20});
assert.equal(parseDiagnosticsHash('#/logs?service=exa'), null);
assert.equal(parseDiagnosticsHash('#/tavily'), null);
assert.equal(parseDiagnosticsHash(''), null);

diagnosticsService = 'exa';
node('diagnostics-hours').value = '168';
node('diagnostics-outcome').value = 'error';
node('diagnostics-q').value = '  rate_limited  ';
node('diagnostics-limit').value = '50';
assert.equal(buildDiagnosticsHash(), '#/diagnostics?service=exa&hours=168&outcome=error&q=rate_limited&limit=50');
node('diagnostics-hours').value = '999';
node('diagnostics-outcome').value = '';
node('diagnostics-q').value = '   ';
node('diagnostics-limit').value = '20';
assert.equal(buildDiagnosticsHash(), '#/diagnostics?service=exa&hours=24', 'defaults and invalid values are normalized');
""")

    def test_open_with_options_prefills_form_and_syncs_hash(self) -> None:
        self.run_console(r"""
const calls = [];
api = async (...args) => { calls.push(args); return payload(); };
node('diagnostics-hours').value = '168';
node('diagnostics-outcome').value = 'error';
node('diagnostics-q').value = 'rate_limited';
node('diagnostics-limit').value = '50';
await openRequestDiagnostics({service: 'exa', hours: 168, outcome: 'error', q: 'rate_limited', limit: 50});
assert.equal(calls[0][1], '/api/diagnostics?service=exa&hours=168&limit=50&outcome=error&q=rate_limited');
const body = node('detail-drawer-body').innerHTML;
assert.ok(body.includes('<option value="168" selected>近 7 天</option>'));
assert.ok(body.includes('<option value="error" selected>失败 · error</option>'));
assert.ok(body.includes('<option value="50" selected>50 条</option>'));
assert.ok(body.includes('<option value="exa" selected>Exa</option>'), 'provider scope select reflects requested service');
assert.ok(body.includes('value="rate_limited"'), 'keyword is prefilled');
assert.equal(node('detail-drawer-title').textContent, 'exa 请求诊断');
assert.equal(node('detail-drawer').dataset.kind, 'diagnostics');
assert.deepEqual(historyCalls, [['push', '#/diagnostics?service=exa&hours=168&outcome=error&q=rate_limited&limit=50']]);

historyCalls.length = 0;
node('diagnostics-hours').value = '1';
await loadRequestDiagnostics('exa');
assert.deepEqual(historyCalls, [['replace', '#/diagnostics?service=exa&hours=1&outcome=error&q=rate_limited&limit=50']], 'filter changes replace the diagnostics hash');

historyCalls.length = 0;
window.location.hash = '#/tavily/keys';
node('diagnostics-hours').value = '24';
node('diagnostics-outcome').value = '';
node('diagnostics-q').value = '';
node('diagnostics-limit').value = '20';
await openRequestDiagnostics({service: 'firecrawl', hours: 24});
assert.equal(historyCalls[0][0], 'push', 'opening from a workspace pushes a history entry');
assert.equal(historyCalls[0][1], '#/diagnostics?service=firecrawl&hours=24');
""")

    def test_copy_and_close_clear_diagnostics_hash(self) -> None:
        self.run_console(r"""
api = async () => payload();
window.location.hash = '#/tavily/keys';
await openRequestDiagnostics();
window.location.hash = '#/tavily/keys';
historyCalls.length = 0;
await copyDiagnosticsLink();
assert.deepEqual(historyCalls, [['push', '#/diagnostics?service=tavily&hours=24']]);
assert.equal(clipboard.at(-1), 'http://127.0.0.1:9874/#/diagnostics?service=tavily&hours=24');
assert.deepEqual(toasts.at(-1), {message: '已复制当前视图链接', type: 'success'});

workspaceHashCalls.length = 0;
closeDetailDrawer();
assert.deepEqual(workspaceHashCalls, [['tavily', undefined]], 'closing clears the diagnostics hash back to the workspace');
assert.equal(node('detail-drawer').dataset.kind, '');

PAGE_KIND = 'mysearch';
window.location.hash = '#/tavily/keys';
await openRequestDiagnostics();
historyCalls.length = 0;
closeDetailDrawer();
assert.deepEqual(historyCalls, [['replace', '#/config']], 'mysearch page restores its quickstart hash');
""")

    def test_copy_diagnostics_summary_formats_counts_and_reasons(self) -> None:
        self.run_console(r"""
api = async () => payload();
await openRequestDiagnostics();
assert.ok(node('detail-drawer-actions').innerHTML.includes('id="diagnostics-copy-summary"'), 'drawer exposes copy summary action');
assert.ok(node('detail-drawer-actions').innerHTML.includes('copyDiagnosticsSummary(this)'), 'copy summary passes button');
const rich = {
  hours: 168, service: 'tavily', since: '2026-11-10 00:00:00',
  logical_requests: {count: 12, success_count: 9, failure_count: 2, degraded_count: 1,
    outcomes: {success: 8, empty: 1, degraded: 1, error: 1, deadline: 1}, failure_reasons: {timeout: 2, rate_limited: 1, '': 4},
    p50_ms: 400, p95_ms: 2400},
  physical_attempts: {count: 15, success_count: 12, failure_count: 3, degraded_count: 0,
    outcomes: {}, failure_reasons: {upstream_5xx: 2, rate_limited: 1}, p50_ms: 120, p95_ms: 900},
};
assert.equal(diagnosticsSummaryText(rich), [
  '请求诊断 · tavily · 近 168 小时（UTC 自 2026-11-10 00:00:00）',
  '逻辑请求：共 12 · 成功 9 · 失败 2 · 成功率 82% · 降级 1 · p50 400 ms · p95 2,400 ms',
  '物理尝试：共 15 · 成功 12 · 失败 3 · 成功率 80% · p50 120 ms · p95 900 ms',
  '逻辑请求失败原因：timeout×2、rate_limited×1',
  '物理尝试失败原因：upstream_5xx×2、rate_limited×1',
].join('\n'));
assert.ok(diagnosticsSummaryText({...rich, service: 'xai'}).includes('请求诊断 · social ·'), 'xai maps to social label');
assert.ok(diagnosticsSummaryText({...rich, service: 'mysearch'}).includes('请求诊断 · 全部 provider ·'), 'mysearch maps to all providers');
assert.ok(!diagnosticsSummaryText({...rich, logical_requests: {...rich.logical_requests, degraded_count: 0}}).includes('降级'), 'zero degraded omitted');
const withProviders = {...rich, service: 'mysearch', physical_attempts: {...rich.physical_attempts, providers: {
  tavily: {count: 2, success_count: 1, failure_count: 1, degraded_count: 0, outcomes: {}},
  xai: {count: 1, success_count: 0, failure_count: 0, degraded_count: 1, outcomes: {}},
}}};
assert.equal(diagnosticsSummaryText(withProviders).split('\n')[3], '物理尝试按 Provider：tavily 2（成功率 50% · 失败 1）、social 1');
assert.ok(!diagnosticsSummaryText({...withProviders, service: 'tavily'}).includes('物理尝试按 Provider'), 'scoped provider omits breakdown line');
assert.ok(!diagnosticsSummaryText(rich).includes('物理尝试按 Provider'), 'no provider line without breakdown');
const withHealthyProvider = {...withProviders, physical_attempts: {...withProviders.physical_attempts, providers: {
  firecrawl: {count: 3, success_count: 3, failure_count: 0, degraded_count: 0, outcomes: {}},
  xai: {count: 1, success_count: 0, failure_count: 0, degraded_count: 1, outcomes: {}},
}}};
assert.equal(diagnosticsSummaryText(withHealthyProvider).split('\n')[3], '物理尝试按 Provider：firecrawl 3（成功率 100%）、social 1', 'healthy provider keeps rate, no failure suffix, zero-sample provider omits rate');

const button = {};
lastDiagnosticsPayload = rich;
copyDiagnosticsSummary(button);
await flush();
assert.equal(clipboard.at(-1), diagnosticsSummaryText(rich));
assert.deepEqual(button.lastFlash, ['已复制', 'success']);
lastDiagnosticsPayload = null;
toasts.length = 0;
copyDiagnosticsSummary(button);
assert.deepEqual(toasts.at(-1), {message: '诊断数据尚未加载。', type: 'warn'});
""")

    def test_drawer_form_grid_styles(self) -> None:
        css = CSS.read_text(encoding="utf-8")
        self.assertIn(".drawer-grid label {", css)
        self.assertIn(".drawer-form-grid {", css)
        self.assertIn("grid-template-columns: repeat(2, minmax(0, 1fr));", css)
        self.assertIn(".drawer-form-grid .drawer-field-wide {", css)
        self.assertIn('input[type="search"] {', css)
        self.assertIn(".drawer-form-grid {\n    grid-template-columns: 1fr;", css)
        self.assertIn("button.tag-button.is-active {", css)
        self.assertIn(".diagnostics-copy-id {", css)

    def test_both_pages_render_one_accessible_diagnostics_button(self) -> None:
        class Buttons(HTMLParser):
            def __init__(self):
                super().__init__()
                self.buttons = []

            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag == "button" and attrs.get("onclick") == "openRequestDiagnostics()":
                    self.buttons.append(attrs)

        env = Environment(loader=FileSystemLoader(ROOT / "proxy/templates"))
        for page in ("console.html", "mysearch.html"):
            with self.subTest(page=page):
                html = env.get_template(page).render(initial_authenticated=True, url_for=lambda _, path: path)
                parsed = Buttons()
                parsed.feed(html)
                self.assertEqual(len(parsed.buttons), 1)
                self.assertEqual(parsed.buttons[0]["type"], "button")
                self.assertIn("请求诊断", parsed.buttons[0]["aria-label"])


if __name__ == "__main__":
    unittest.main()
