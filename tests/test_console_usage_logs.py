"""调用日志弹层（openUsageLogs / renderUsageLogs / 筛选 / 分页）的回归测试。"""

from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
CONSOLE = REPO_ROOT / "proxy/static/js/console.js"
TEMPLATES = REPO_ROOT / "proxy/templates"
CSS = REPO_ROOT / "proxy/static/css/console.css"

HARNESS = r"""
const assert = require('node:assert/strict');
let PAGE_KIND = 'console';
const setPageKind = kind => { PAGE_KIND = kind; };
let activeService = 'overview';
const USAGE_MIX_META = {
  tavily: {label: 'Tavily', target: 'tavily'}, firecrawl: {label: 'Firecrawl', target: 'firecrawl'},
  exa: {label: 'Exa', target: 'exa'}, social: {label: 'Social / X', target: 'social'},
  mysearch: {label: 'MySearch', target: ''},
};
const USAGE_LOGS_PAGE_SIZE = 50;
const USAGE_LOGS_PAGE_SIZE_OPTIONS = [50, 100];
const USAGE_LOGS_HOURS_OPTIONS = [1, 24, 168, 720];
const USAGE_LOGS_MIN_MS_OPTIONS = [0, 500, 1000, 3000, 10000];
const USAGE_LOGS_SERVICE_VALUES = ['all', 'tavily', 'firecrawl', 'exa', 'social', 'mysearch'];
let usageLogsState = { hours: 168, service: 'all', result: 'all', reason: '', q: '', sort: 'newest', page: 1, pageSize: 50, tokenId: null, keyId: null, endpoint: '', date: '', dateTo: '', hour: '', month: '', minMs: 0 };
let usageLogsPages = 1;
let usageLogsGeneration = 0;
let latestServices = {};
let latestMySearch = {};
let latestSocial = {};
const SERVICE_META = {tavily: {}, firecrawl: {}, exa: {}};
const fmtNum = value => Number(value ?? 0).toLocaleString('en-US');
const escapeHtml = value => String(value ?? '')
  .replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;').replaceAll("'", '&#39;');
const formatTime = iso => (iso ? `T(${iso})` : '未同步');
const overlayCalls = [];
const rememberOverlayFocus = id => { overlayCalls.push(['remember', id]); };
const restoreOverlayFocus = id => { overlayCalls.push(['restore', id]); };
const syncOverlayState = () => { overlayCalls.push(['sync']); };
const focusOverlay = id => { overlayCalls.push(['focus', id]); };
const statusCalls = [];
const setStatus = (id, message, isError = false) => { statusCalls.push([id, message, isError]); };
const apiCalls = [];
const apiPayloads = [];
async function api(method, path) {
  apiCalls.push([method, path]);
  if (!apiPayloads.length) throw new Error('no payload queued');
  const next = apiPayloads.shift();
  if (next instanceof Error) throw next;
  return next;
}
const elements = {};
function makeEl(id, extra = {}) {
  const classes = new Set(extra.classes || []);
  return {
    id,
    innerHTML: '',
    textContent: '',
    value: extra.value ?? '',
    disabled: false,
    href: '',
    attrs: {},
    classList: {
      add: c => classes.add(c),
      remove: c => classes.delete(c),
      toggle: (c, force) => {
        if (force === undefined) { if (classes.has(c)) classes.delete(c); else classes.add(c); }
        else if (force) classes.add(c);
        else classes.delete(c);
      },
      contains: c => classes.has(c),
    },
    setAttribute(name, value) { this.attrs[name] = value; },
  };
}
elements['usage-logs'] = makeEl('usage-logs', {classes: ['hidden']});
elements['usage-logs-service-field'] = makeEl('usage-logs-service-field');
elements['usage-logs-scope'] = makeEl('usage-logs-scope', {classes: ['hidden']});
elements['usage-logs-hours'] = makeEl('usage-logs-hours', {value: '168'});
elements['usage-logs-date'] = makeEl('usage-logs-date', {value: ''});
elements['usage-logs-date-to'] = makeEl('usage-logs-date-to', {value: ''});
elements['usage-logs-month'] = makeEl('usage-logs-month', {value: ''});
elements['usage-logs-service'] = makeEl('usage-logs-service', {value: 'all'});
elements['usage-logs-result'] = makeEl('usage-logs-result', {value: 'all'});
elements['usage-logs-reason'] = makeEl('usage-logs-reason', {value: ''});
elements['usage-logs-sort'] = makeEl('usage-logs-sort', {value: 'newest'});
elements['usage-logs-min-ms'] = makeEl('usage-logs-min-ms', {value: '0'});
elements['usage-logs-q'] = makeEl('usage-logs-q', {value: ''});
elements['usage-logs-page-size'] = makeEl('usage-logs-page-size', {value: '50'});
elements['usage-logs-status'] = makeEl('usage-logs-status');
elements['usage-logs-body'] = makeEl('usage-logs-body');
elements['usage-logs-summary'] = makeEl('usage-logs-summary');
elements['usage-logs-page-label'] = makeEl('usage-logs-page-label');
elements['usage-logs-first'] = makeEl('usage-logs-first');
elements['usage-logs-prev'] = makeEl('usage-logs-prev');
elements['usage-logs-next'] = makeEl('usage-logs-next');
elements['usage-logs-last'] = makeEl('usage-logs-last');
elements['usage-logs-export'] = makeEl('usage-logs-export');
const document = {getElementById: id => elements[id] || null};
const flush = () => new Promise(resolve => setTimeout(resolve, 0));
const utcDateString = (offset = 0) => (offset === 0 ? '2027-01-01' : (offset === -1 ? '2026-12-31' : `d${offset}`));
"""

FUNCTIONS = (
    "usageLogsDefaultService",
    "usageLogsServiceLabel",
    "usageLogsTokenLabel",
    "usageLogsKeyLabel",
    "renderUsageLogsScope",
    "clearUsageLogsScope",
    "usageLogsQueryString",
    "openUsageLogs",
    "closeUsageLogs",
    "applyUsageLogsFilters",
    "applyUsageLogsDateShortcut",
    "setUsageLogsPage",
    "jumpUsageLogsPage",
    "loadUsageLogs",
    "renderUsageLogs",
    "toggleUsageLogDetail",
    "renderUsageLogsReasons",
    "resetUsageLogsFilters",
    "parseLogsHash",
    "buildLogsHash",
    "syncLogsHash",
    "restorePageHash",
    "copyLogsLink",
)


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleUsageLogsTests(unittest.TestCase):
    def run_console(self, scenario: str, functions: tuple[str, ...] = FUNCTIONS) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        parts = [HARNESS]
        for name in functions:
            match = re.search(rf"^(?:async )?function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            parts.append(source[start:end])
        parts.append("(async () => {\n" + scenario + "\n})().catch(error => { console.error(error); process.exitCode = 1; });")
        result = subprocess.run(["node"], input="\n".join(parts), text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_open_renders_rows_and_controls(self) -> None:
        self.run_console(r"""
apiPayloads.push({hours: 168, total: 3, page: 1, page_size: 50, pages: 1, service: 'tavily', result: 'all', q: '', sort: 'newest', p95_ms: 800,
  rows: [
    {id: 3, service: 'tavily', endpoint: '/api/search', success: false, latency_ms: 880,
     created_at: '2026-12-28T01:00:00Z', failure_reason: 'rate_limited', upstream_status: 429, token_id: 2, token_name: 'demo-bot', key_id: 7},
    {id: 2, service: 'mysearch', endpoint: 'social/search', success: true, latency_ms: 50,
     created_at: '2026-12-28T00:00:00Z', failure_reason: '', upstream_status: null, token_id: null, token_name: ''},
    {id: 1, service: 'exa', endpoint: '/exa/search', success: true, latency_ms: null,
     created_at: '2026-12-27T23:00:00Z', failure_reason: '', upstream_status: null, token_id: 9, token_name: ''},
  ]});
activeService = 'tavily';
openUsageLogs();
assert.equal(elements['usage-logs'].classList.contains('hidden'), false, 'shell becomes visible');
assert.deepEqual(overlayCalls, [['remember', 'usage-logs'], ['sync'], ['focus', 'usage-logs']]);
assert.equal(elements['usage-logs-service'].value, 'tavily', 'default service follows active workspace');
await flush();
assert.deepEqual(apiCalls, [['GET', '/api/usage/logs?hours=168&service=tavily&result=all&sort=newest&page=1&page_size=50']]);
const html = elements['usage-logs-body'].innerHTML;
assert.ok(html.includes('class="recent-usage-table usage-logs-table"'));
assert.equal((html.match(/class="recent-usage-row usage-logs-row /g) || []).length, 3, 'one row per log');
assert.ok(html.includes('recent-usage-row usage-logs-row is-fail'));
assert.ok(html.includes('>Tavily</button>') && html.includes('>Social / X</button>') && html.includes('>Exa</button>'), 'service labels are drillable buttons');
assert.ok(html.includes(`drillUsageLogsScope('service', 'tavily')`) && html.includes(`drillUsageLogsScope('service', 'social')`) && html.includes(`drillUsageLogsScope('service', 'exa')`), 'social/search rows drill into social scope');
assert.ok(html.includes('rate_limited') && html.includes('HTTP 429'));
assert.ok(html.includes('880 ms') && html.includes('50 ms') && html.includes('—'));
assert.ok(html.includes('880 ms <span class="recent-usage-slow" title="高于窗口 p95（800 ms）">偏慢</span>'), 'rows above p95 are marked slow');
assert.equal((html.match(/class="recent-usage-slow"/g) || []).length, 1, 'only rows strictly above p95 are marked');
assert.ok(html.includes('demo-bot') && html.includes('#9'), 'token name or id fallback');
assert.ok(html.includes('T(2026-12-28T01:00:00Z)'));
assert.equal((html.match(/class="usage-logs-detail-row"/g) || []).length, 3, 'one detail row per log');
assert.ok(html.includes('id="usage-log-toggle-3"') && html.includes('aria-expanded="false"') && html.includes('aria-controls="usage-log-detail-3"'), 'time cell toggles detail row');
assert.ok(html.includes('onclick="toggleUsageLogDetail(3)"') && html.includes('title="展开日志详情"'));
assert.ok(html.includes('id="usage-log-detail-3" hidden'), 'detail rows start hidden');
assert.ok(html.includes('2026-12-28T01:00:00Z') && html.includes('#3') && html.includes('demo-bot #2'), 'detail shows UTC time, id and token id');
assert.ok(html.includes('日志 ID') && html.includes('UTC 时间') && html.includes('上游状态'), 'detail exposes extra fields');
assert.ok(html.includes('API Key') && html.includes('drillUsageLogsScope(\'key\', 7)'), 'detail exposes key drill when key_id exists');
assert.ok(html.includes('drillUsageLogsScope(\'token\', 2)'), 'detail token drills into token filter');
assert.equal((html.match(/drillUsageLogsScope\('token'/g) || []).length, 4, 'main rows and detail rows both drill by token');
assert.ok(html.includes('usage-logs-detail-copy') && html.includes('复制摘要'), 'detail offers a copy summary button');
assert.ok(html.includes('onclick="copyText(&quot;#3 · 2026-12-28T01:00:00Z · Tavily · /api/search · 失败 · 880 ms · HTTP 429 · rate_limited · token=demo-bot#2 · key=#7&quot;, this)"'), 'summary text carries escaped row fields');
assert.equal((html.match(/drillUsageLogsScope\('key'/g) || []).length, 1, 'rows without key_id omit the key drill');
for (const label of ['时间', '服务', '端点', '结果', '耗时', '失败原因', 'Token']) {
  assert.ok(html.includes(`data-label="${label}"`), `label ${label}`);
}
assert.ok(!html.includes('NaN') && !html.includes('undefined'));
assert.equal(elements['usage-logs-summary'].textContent, '共 3 条 · 每页 50 条');
assert.equal(elements['usage-logs-page-label'].textContent, '第 1 / 1 页');
assert.equal(elements['usage-logs-first'].disabled, true);
assert.equal(elements['usage-logs-prev'].disabled, true);
assert.equal(elements['usage-logs-next'].disabled, true);
assert.equal(elements['usage-logs-last'].disabled, true);
assert.equal(elements['usage-logs-export'].href, '/api/usage/export.csv?days=7&service=tavily');
assert.equal(statusCalls[statusCalls.length - 1][1], '共 3 条记录 · p95 800 ms。', 'p95 is shown even when counts are absent');
assert.equal(elements['usage-logs-body'].attrs['aria-busy'], 'false');
""")

    def test_toggle_usage_log_detail_expands_and_collapses(self) -> None:
        self.run_console(r"""
const detail = makeEl('usage-log-detail-3');
detail.hidden = true;
const toggle = makeEl('usage-log-toggle-3');
elements['usage-log-detail-3'] = detail;
elements['usage-log-toggle-3'] = toggle;
toggleUsageLogDetail(3);
assert.equal(detail.hidden, false, 'first click expands');
assert.equal(toggle.attrs['aria-expanded'], 'true');
toggleUsageLogDetail(3);
assert.equal(detail.hidden, true, 'second click collapses');
assert.equal(toggle.attrs['aria-expanded'], 'false');
toggleUsageLogDetail(999);
assert.equal(toggle.attrs['aria-expanded'], 'false', 'missing rows are ignored');
""")

    def test_failed_sort_option_round_trips(self) -> None:
        self.run_console(r"""
globalThis.window = {
  location: {hash: ''},
  history: {replaceState: (state, title, url) => { window.location.hash = url; }},
};
globalThis.isShellVisible = id => id === 'usage-logs' && !elements['usage-logs'].classList.contains('hidden');
apiPayloads.push({hours: 168, total: 2, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'failed', rows: []});
openUsageLogs({sort: 'failed'});
assert.equal(usageLogsState.sort, 'failed');
assert.equal(elements['usage-logs-sort'].value, 'failed');
await flush();
assert.ok(apiCalls.at(-1)[1].includes('sort=failed'), apiCalls.at(-1)[1]);
assert.equal(window.location.hash, '#/logs?hours=168&service=all&result=all&sort=failed');
elements['usage-logs-sort'].value = 'failed';
elements['usage-logs-hours'].value = '720';
apiPayloads.push({hours: 720, total: 2, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'failed', rows: []});
applyUsageLogsFilters();
await flush();
assert.equal(usageLogsState.sort, 'failed', 'select change keeps failed sort');
assert.ok(apiCalls.at(-1)[1].includes('sort=failed'), apiCalls.at(-1)[1]);
""")

    def test_filters_pagination_and_export_mapping(self) -> None:
        self.run_console(r"""
apiPayloads.push({hours: 720, total: 120, page: 1, page_size: 50, pages: 3, service: 'all', result: 'failed', q: 'rate_limited', sort: 'slowest', rows: [
  {id: 5, service: 'firecrawl', endpoint: 'v2/search', success: false, latency_ms: 900,
   created_at: '2026-12-28T01:00:00Z', failure_reason: 'rate_limited', upstream_status: 429, token_id: null, token_name: ''},
]});
elements['usage-logs-hours'].value = '720';
elements['usage-logs-service'].value = 'all';
elements['usage-logs-result'].value = 'failed';
elements['usage-logs-sort'].value = 'slowest';
elements['usage-logs-q'].value = '  rate_limited  ';
usageLogsState.page = 4;
applyUsageLogsFilters();
await flush();
assert.deepEqual(apiCalls[apiCalls.length - 1], ['GET', '/api/usage/logs?hours=720&service=all&result=failed&q=rate_limited&sort=slowest&page=1&page_size=50'], 'filters reset page to 1');
assert.equal(elements['usage-logs-export'].href, '/api/usage/export.csv?days=30&service=all&result=failed&q=rate_limited', '720h maps to 30-day export and keeps result/q filters');
assert.equal(elements['usage-logs-page-label'].textContent, '第 1 / 3 页');
assert.equal(elements['usage-logs-first'].disabled, true);
assert.equal(elements['usage-logs-prev'].disabled, true);
assert.equal(elements['usage-logs-next'].disabled, false);
assert.equal(elements['usage-logs-last'].disabled, false);
assert.equal(elements['usage-logs-summary'].textContent, '共 120 条 · 每页 50 条');

apiPayloads.push({hours: 720, total: 120, page: 2, page_size: 50, pages: 3, service: 'all', result: 'failed', q: 'rate_limited', sort: 'slowest', rows: []});
setUsageLogsPage(1);
await flush();
assert.ok(apiCalls[apiCalls.length - 1][1].includes('page=2'));
assert.equal(elements['usage-logs-page-label'].textContent, '第 2 / 3 页');
assert.equal(elements['usage-logs-first'].disabled, false);
assert.equal(elements['usage-logs-prev'].disabled, false);
assert.equal(elements['usage-logs-last'].disabled, false);
assert.equal(elements['usage-logs-body'].innerHTML.includes('usage-logs-empty'), true, 'empty page shows empty hint');
assert.ok(elements['usage-logs-body'].innerHTML.includes('当前筛选条件下没有调用记录'));
assert.ok(elements['usage-logs-body'].innerHTML.includes('onclick="resetUsageLogsFilters()"'), 'empty page offers filter reset');
assert.ok(elements['usage-logs-body'].innerHTML.includes('重置筛选'));

apiPayloads.push({hours: 720, total: 0, page: 1, page_size: 50, pages: 1, service: 'all', result: 'failed', q: '', sort: 'newest', rows: []});
apiPayloads.push({hours: 720, total: 0, page: 1, page_size: 50, pages: 1, service: 'all', result: 'failed', q: '', sort: 'newest', rows: []});
setUsageLogsPage(-1);
setUsageLogsPage(-1);
await flush();
assert.ok(apiCalls[apiCalls.length - 1][1].includes('page=1'), 'page never drops below 1');
assert.equal(elements['usage-logs-summary'].textContent, '共 0 条 · 每页 50 条');
assert.equal(elements['usage-logs-next'].disabled, true);
assert.equal(statusCalls[statusCalls.length - 1][1], '当前筛选没有记录。');
assert.equal(elements['usage-logs-export'].href, '/api/usage/export.csv?days=30&service=all&result=failed', 'empty q drops the keyword param');

apiPayloads.push({hours: 24, total: 1, page: 1, page_size: 50, pages: 1, service: 'social', result: 'all', q: '', sort: 'newest', rows: []});
usageLogsState.hours = 24;
usageLogsState.service = 'social';
loadUsageLogs();
await flush();
assert.equal(elements['usage-logs-export'].href, '/api/usage/export.csv?days=1&service=social', '24h maps to 1-day export');
""")

    def test_key_drill_sets_key_scope_and_ignores_invalid_ids(self) -> None:
        self.run_console(r"""
apiPayloads.push({hours: 168, total: 1, key_id: 11, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
drillUsageLogsScope('key', 11);
await flush();
const request = apiCalls.at(-1)[1];
assert.ok(request.includes('key_id=11'), request);
assert.equal(usageLogsState.keyId, 11);
const scope = elements['usage-logs-scope'].innerHTML;
assert.ok(scope.includes('Key #11') && scope.includes("clearUsageLogsScope('key')"), scope);
assert.ok(elements['usage-logs-export'].href.includes('key_id=11'), elements['usage-logs-export'].href);
drillUsageLogsScope('key', 0);
drillUsageLogsScope('key', 'abc');
assert.equal(usageLogsState.keyId, 11, 'invalid key ids are ignored');
""", functions=FUNCTIONS + ("drillUsageLogsScope",))

    def test_key_scope_and_detail_use_email_label_when_loaded(self) -> None:
        self.run_console(r"""
latestServices = {firecrawl: {keys: [{id: 214, email: 'ops@example.com', key_masked: 'fc-****'}]}};
apiPayloads.push({hours: 168, total: 1, key_id: 214, page: 1, page_size: 50, pages: 1, service: 'firecrawl', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'firecrawl', keyId: 214 });
await flush();
const scope = elements['usage-logs-scope'].innerHTML;
assert.ok(scope.includes('Key ops@example.com'), scope);
assert.ok(!scope.includes('Key #214'), scope);

elements['usage-logs-body'].innerHTML = '';
apiPayloads.push({hours: 168, total: 1, page: 1, page_size: 50, pages: 1, service: 'firecrawl', result: 'all', q: '', sort: 'newest', rows: [
  {id: 5, service: 'firecrawl', endpoint: '/firecrawl/v2/search', success: true, latency_ms: 120, created_at: '2026-12-28T01:00:00Z', failure_reason: '', upstream_status: 200, token_id: null, token_name: '', key_id: 214},
]});
await loadUsageLogs();
const html = elements['usage-logs-body'].innerHTML;
assert.ok(html.includes('drillUsageLogsScope(\'key\', 214)') && html.includes('>ops@example.com</button>'), html);
assert.ok(html.includes('key=ops@example.com'), html);
""")

    def test_jump_usage_logs_page_first_and_last(self) -> None:
        self.run_console(r"""
apiPayloads.push({hours: 168, total: 120, page: 1, page_size: 50, pages: 3, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
loadUsageLogs();
await flush();
assert.equal(usageLogsPages, 3);
apiPayloads.push({hours: 168, total: 120, page: 3, page_size: 50, pages: 3, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
jumpUsageLogsPage('last');
await flush();
assert.ok(apiCalls.at(-1)[1].includes('page=3'), apiCalls.at(-1)[1]);
assert.equal(usageLogsState.page, 3);
assert.equal(elements['usage-logs-page-label'].textContent, '第 3 / 3 页');
assert.equal(elements['usage-logs-next'].disabled, true);
assert.equal(elements['usage-logs-last'].disabled, true);
assert.equal(elements['usage-logs-first'].disabled, false);
apiPayloads.push({hours: 168, total: 120, page: 1, page_size: 50, pages: 3, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
jumpUsageLogsPage('first');
await flush();
assert.ok(apiCalls.at(-1)[1].includes('page=1'), apiCalls.at(-1)[1]);
assert.equal(usageLogsState.page, 1);
assert.equal(elements['usage-logs-first'].disabled, true);
assert.equal(elements['usage-logs-last'].disabled, false);
""")

    def test_mysearch_page_hides_service_filter_and_fixes_scope(self) -> None:
        self.run_console(r"""
setPageKind('mysearch');
elements['usage-logs-service'].value = 'tavily';
apiPayloads.push({hours: 168, total: 1, page: 1, page_size: 50, pages: 1, service: 'mysearch', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs();
assert.equal(usageLogsState.service, 'mysearch', 'mysearch page forces token scope');
assert.equal(elements['usage-logs-service-field'].classList.contains('hidden'), true, 'service select hidden on mysearch page');
await flush();
assert.ok(apiCalls[apiCalls.length - 1][1].includes('service=mysearch'));

elements['usage-logs-service'].value = 'tavily';
apiPayloads.push({hours: 168, total: 0, page: 1, page_size: 50, pages: 1, service: 'mysearch', result: 'all', q: '', sort: 'newest', rows: []});
applyUsageLogsFilters();
assert.equal(usageLogsState.service, 'mysearch', 'filters keep mysearch scope regardless of select');
await flush();
assert.ok(apiCalls[apiCalls.length - 1][1].includes('service=mysearch'));
""")

    def test_key_scope_chip_query_hash_and_export(self) -> None:
        self.run_console(r"""
apiPayloads.push({hours: 168, total: 1, key_id: 11, page: 1, page_size: 50, pages: 1, service: 'tavily', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'tavily', keyId: 11 });
await flush();
assert.equal(usageLogsState.keyId, 11);
assert.ok(apiCalls.at(-1)[1].includes('key_id=11'), apiCalls.at(-1)[1]);
const scope = elements['usage-logs-scope'].innerHTML;
assert.ok(scope.includes('Key #11'), scope);
assert.ok(scope.includes("clearUsageLogsScope('key')"), scope);
assert.equal(elements['usage-logs-scope'].classList.contains('hidden'), false, 'key chip keeps scope visible');
assert.ok(elements['usage-logs-export'].href.includes('key_id=11'), elements['usage-logs-export'].href);

apiPayloads.push({hours: 168, total: 1, key_id: null, page: 1, page_size: 50, pages: 1, service: 'tavily', result: 'all', q: '', sort: 'newest', rows: []});
clearUsageLogsScope('key');
await flush();
assert.equal(usageLogsState.keyId, null);
assert.ok(!apiCalls.at(-1)[1].includes('key_id='), apiCalls.at(-1)[1]);
assert.equal(elements['usage-logs-scope'].classList.contains('hidden'), true, 'key chip removal hides empty scope');
""")

    def test_date_scope_chip_query_hash_and_export(self) -> None:
        self.run_console(r"""
apiPayloads.push({hours: 168, total: 1, date: '2026-12-28', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'all', date: '2026-12-28' });
await flush();
assert.equal(usageLogsState.date, '2026-12-28');
assert.ok(apiCalls.at(-1)[1].includes('date=2026-12-28'), apiCalls.at(-1)[1]);
const scope = elements['usage-logs-scope'].innerHTML;
assert.ok(scope.includes('日期 2026-12-28'), scope);
assert.ok(scope.includes("clearUsageLogsScope('date')"), scope);
assert.equal(elements['usage-logs-scope'].classList.contains('hidden'), false, 'date chip keeps scope visible');
assert.ok(elements['usage-logs-export'].href.includes('date=2026-12-28'), elements['usage-logs-export'].href);

apiPayloads.push({hours: 168, total: 1, date: '', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
clearUsageLogsScope('date');
await flush();
assert.equal(usageLogsState.date, '');
assert.ok(!apiCalls.at(-1)[1].includes('date='), apiCalls.at(-1)[1]);
assert.equal(elements['usage-logs-scope'].classList.contains('hidden'), true, 'date chip removal hides empty scope');

apiPayloads.push({hours: 168, total: 0, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'all', date: '2026-02-31' });
await flush();
assert.equal(usageLogsState.date, '', 'invalid calendar date is ignored');
assert.ok(!apiCalls.at(-1)[1].includes('date='), apiCalls.at(-1)[1]);
""")

    def test_date_input_filter_apply_and_clear(self) -> None:
        self.run_console(r"""
globalThis.window = {
  location: {hash: ''},
  history: {replaceState: (state, title, url) => { window.location.hash = url; }},
};
globalThis.USAGE_LOGS_SERVICE_VALUES = ['all', 'tavily', 'firecrawl', 'exa', 'social', 'mysearch'];
globalThis.isShellVisible = id => id === 'usage-logs' && !elements['usage-logs'].classList.contains('hidden');
apiPayloads.push({hours: 168, total: 1, date: '2026-12-28', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'all', date: '2026-12-28' });
await flush();
assert.equal(elements['usage-logs-date'].value, '2026-12-28', 'deep-linked date fills the date input');
assert.equal(elements['usage-logs-hours'].disabled, true, 'date filter disables the hours select');
assert.ok(elements['usage-logs-hours'].title.includes('移除日期'), 'disabled hours select explains why');
apiPayloads.push({hours: 168, total: 0, date: '', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
clearUsageLogsScope('date');
await flush();
assert.equal(elements['usage-logs-date'].value, '', 'chip removal clears the date input');
assert.equal(elements['usage-logs-hours'].disabled, false, 'removing date re-enables hours select');
assert.equal(elements['usage-logs-hours'].title, '');

elements['usage-logs-date'].value = '2026-12-20';
apiPayloads.push({hours: 168, total: 2, date: '2026-12-20', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
applyUsageLogsFilters();
await flush();
assert.equal(usageLogsState.date, '2026-12-20');
assert.ok(apiCalls.at(-1)[1].includes('date=2026-12-20'), apiCalls.at(-1)[1]);
assert.ok(elements['usage-logs-scope'].innerHTML.includes('日期 2026-12-20'), 'date chip appears from the input');
assert.ok(elements['usage-logs-export'].href.includes('date=2026-12-20'), elements['usage-logs-export'].href);
assert.ok(window.location.hash.includes('date=2026-12-20'), window.location.hash);
assert.equal(elements['usage-logs-hours'].disabled, true, 'typed date also disables hours select');

elements['usage-logs-date'].value = '';
apiPayloads.push({hours: 168, total: 0, date: '', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
applyUsageLogsFilters();
await flush();
assert.equal(usageLogsState.date, '');
assert.ok(!apiCalls.at(-1)[1].includes('date='), apiCalls.at(-1)[1]);
assert.equal(elements['usage-logs-scope'].classList.contains('hidden'), true, 'empty date input hides the chip');
assert.equal(elements['usage-logs-hours'].disabled, false, 'clearing the date input re-enables hours select');

elements['usage-logs-date'].value = '2026-12-20';
elements['usage-logs-date-to'].value = '2026-12-22';
apiPayloads.push({hours: 168, total: 0, date: '', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
resetUsageLogsFilters();
await flush();
assert.equal(elements['usage-logs-date'].value, '', 'reset clears the date input');
assert.equal(elements['usage-logs-date-to'].value, '', 'reset clears the date-to input');
""")

    def test_hour_scope_chip_query_hash_and_export(self) -> None:
        self.run_console(r"""
globalThis.window = {
  location: {hash: ''},
  history: {replaceState: (state, title, url) => { window.location.hash = url; }},
};
globalThis.USAGE_LOGS_SERVICE_VALUES = ['all', 'tavily', 'firecrawl', 'exa', 'social', 'mysearch'];
globalThis.isShellVisible = id => id === 'usage-logs' && !elements['usage-logs'].classList.contains('hidden');
apiPayloads.push({hours: 168, total: 1, hour: '2026-12-29T14', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'all', hour: '2026-12-29T14', date: '2026-12-29' });
await flush();
assert.equal(usageLogsState.hour, '2026-12-29T14');
assert.equal(usageLogsState.date, '', 'hour overrides date');
assert.ok(apiCalls.at(-1)[1].includes('hour=2026-12-29T14'), apiCalls.at(-1)[1]);
assert.ok(!apiCalls.at(-1)[1].includes('date='), apiCalls.at(-1)[1]);
const scope = elements['usage-logs-scope'].innerHTML;
assert.ok(scope.includes('小时 2026-12-29T14 UTC'), scope);
assert.ok(scope.includes("clearUsageLogsScope('hour')"), scope);
assert.equal(elements['usage-logs-scope'].classList.contains('hidden'), false, 'hour chip keeps scope visible');
assert.equal(elements['usage-logs-hours'].disabled, true, 'hour filter disables the hours select');
assert.ok(elements['usage-logs-hours'].title.includes('移除小时'), 'disabled hours select explains why');
assert.equal(elements['usage-logs-date'].disabled, true, 'hour filter disables the date input');
assert.ok(elements['usage-logs-date'].title.includes('移除小时'));
assert.ok(elements['usage-logs-export'].href.includes('hour=2026-12-29T14'), elements['usage-logs-export'].href);
assert.ok(window.location.hash.includes('hour=2026-12-29T14'), window.location.hash);
assert.ok(!window.location.hash.includes('date='), window.location.hash);

apiPayloads.push({hours: 168, total: 1, hour: '', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
clearUsageLogsScope('hour');
await flush();
assert.equal(usageLogsState.hour, '');
assert.ok(!apiCalls.at(-1)[1].includes('hour='), apiCalls.at(-1)[1]);
assert.equal(elements['usage-logs-hours'].disabled, false, 'clearing hour re-enables hours select');
assert.equal(elements['usage-logs-date'].disabled, false, 'clearing hour re-enables date input');
assert.equal(elements['usage-logs-scope'].classList.contains('hidden'), true, 'hour chip removal hides empty scope');

apiPayloads.push({hours: 168, total: 0, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'all', hour: '2026-12-29T25' });
await flush();
assert.equal(usageLogsState.hour, '', 'invalid hour is ignored');
assert.ok(!apiCalls.at(-1)[1].includes('hour='), apiCalls.at(-1)[1]);

apiPayloads.push({hours: 168, total: 0, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'all', hour: '2026-02-31T10' });
await flush();
assert.equal(usageLogsState.hour, '', 'invalid calendar hour is ignored');

apiPayloads.push({hours: 168, total: 0, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'all', date: '2026-12-28' });
await flush();
elements['usage-logs-date'].value = '2026-12-28';
apiPayloads.push({hours: 168, total: 0, date: '2026-12-28', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
applyUsageLogsFilters();
await flush();
assert.equal(usageLogsState.date, '2026-12-28');
assert.equal(usageLogsState.hour, '');
assert.equal(elements['usage-logs-date'].disabled, false, 'date mode keeps the date input enabled');
""")

    def test_date_range_chip_query_hash_and_export(self) -> None:
        self.run_console(r"""
globalThis.window = {
  location: {hash: ''},
  history: {replaceState: (state, title, url) => { window.location.hash = url; }},
};
globalThis.USAGE_LOGS_SERVICE_VALUES = ['all', 'tavily', 'firecrawl', 'exa', 'social', 'mysearch'];
globalThis.isShellVisible = id => id === 'usage-logs' && !elements['usage-logs'].classList.contains('hidden');
apiPayloads.push({hours: 168, total: 1, date: '2026-12-20', date_to: '2026-12-22', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'all', date: '2026-12-20', dateTo: '2026-12-22' });
await flush();
assert.equal(usageLogsState.date, '2026-12-20');
assert.equal(usageLogsState.dateTo, '2026-12-22');
assert.ok(apiCalls.at(-1)[1].includes('date=2026-12-20'), apiCalls.at(-1)[1]);
assert.ok(apiCalls.at(-1)[1].includes('date_to=2026-12-22'), apiCalls.at(-1)[1]);
assert.equal(elements['usage-logs-date'].value, '2026-12-20');
assert.equal(elements['usage-logs-date-to'].value, '2026-12-22');
const scope = elements['usage-logs-scope'].innerHTML;
assert.ok(scope.includes('日期 2026-12-20 ~ 2026-12-22 UTC'), scope);
assert.ok(scope.includes("clearUsageLogsScope('date')"), scope);
assert.equal(elements['usage-logs-hours'].disabled, true, 'date range disables hours select');
assert.equal(elements['usage-logs-date'].disabled, false, 'date range keeps date inputs enabled');
assert.equal(elements['usage-logs-date-to'].disabled, false, 'date range keeps date-to input enabled');
assert.ok(elements['usage-logs-export'].href.includes('date=2026-12-20'), elements['usage-logs-export'].href);
assert.ok(elements['usage-logs-export'].href.includes('date_to=2026-12-22'), elements['usage-logs-export'].href);
assert.ok(window.location.hash.includes('date=2026-12-20'), window.location.hash);
assert.ok(window.location.hash.includes('date_to=2026-12-22'), window.location.hash);

apiPayloads.push({hours: 168, total: 1, date: '', date_to: '', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
clearUsageLogsScope('date');
await flush();
assert.equal(usageLogsState.date, '');
assert.equal(usageLogsState.dateTo, '');
assert.equal(elements['usage-logs-date'].value, '');
assert.equal(elements['usage-logs-date-to'].value, '');
assert.equal(elements['usage-logs-hours'].disabled, false, 'clearing date range re-enables hours select');
assert.ok(!apiCalls.at(-1)[1].includes('date_to='), apiCalls.at(-1)[1]);
assert.equal(elements['usage-logs-scope'].classList.contains('hidden'), true, 'date range chip removal hides empty scope');

apiPayloads.push({hours: 168, total: 0, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'all', date: '2026-12-22', dateTo: '2026-12-20' });
await flush();
assert.equal(usageLogsState.date, '2026-12-22');
assert.equal(usageLogsState.dateTo, '', 'reversed range drops dateTo');
assert.ok(!apiCalls.at(-1)[1].includes('date_to='), apiCalls.at(-1)[1]);

apiPayloads.push({hours: 168, total: 0, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'all', dateTo: '2026-12-22' });
await flush();
assert.equal(usageLogsState.date, '');
assert.equal(usageLogsState.dateTo, '', 'dateTo without date is ignored');

elements['usage-logs-date'].value = '2026-12-20';
elements['usage-logs-date-to'].value = '2026-12-19';
apiPayloads.push({hours: 168, total: 0, date: '2026-12-20', date_to: '', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
applyUsageLogsFilters();
await flush();
assert.equal(usageLogsState.date, '2026-12-20');
assert.equal(usageLogsState.dateTo, '', 'apply drops end date before start date');
assert.equal(elements['usage-logs-date-to'].value, '', 'invalid end date input is cleared');
""")

    def test_month_scope_chip_query_hash_and_export(self) -> None:
        self.run_console(r"""
globalThis.window = {
  location: {hash: ''},
  history: {replaceState: (state, title, url) => { window.location.hash = url; }},
};
globalThis.USAGE_LOGS_SERVICE_VALUES = ['all', 'tavily', 'firecrawl', 'exa', 'social', 'mysearch'];
globalThis.isShellVisible = id => id === 'usage-logs' && !elements['usage-logs'].classList.contains('hidden');
apiPayloads.push({hours: 168, total: 1, month: '2026-12', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'all', month: '2026-12' });
await flush();
assert.equal(usageLogsState.month, '2026-12');
assert.equal(usageLogsState.date, '');
assert.equal(usageLogsState.hour, '');
assert.ok(apiCalls.at(-1)[1].includes('month=2026-12'), apiCalls.at(-1)[1]);
const scope = elements['usage-logs-scope'].innerHTML;
assert.ok(scope.includes('月份 2026-12 UTC'), scope);
assert.ok(scope.includes("clearUsageLogsScope('month')"), scope);
assert.equal(elements['usage-logs-scope'].classList.contains('hidden'), false, 'month chip keeps scope visible');
assert.equal(elements['usage-logs-hours'].disabled, true, 'month filter disables the hours select');
assert.ok(elements['usage-logs-hours'].title.includes('移除月份'), 'disabled hours select explains month');
assert.equal(elements['usage-logs-date'].disabled, true, 'month filter disables the date input');
assert.ok(elements['usage-logs-date'].title.includes('移除月份'));
assert.ok(elements['usage-logs-export'].href.includes('month=2026-12'), elements['usage-logs-export'].href);
assert.ok(window.location.hash.includes('month=2026-12'), window.location.hash);

apiPayloads.push({hours: 168, total: 1, month: '', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
clearUsageLogsScope('month');
await flush();
assert.equal(usageLogsState.month, '');
assert.ok(!apiCalls.at(-1)[1].includes('month='), apiCalls.at(-1)[1]);
assert.equal(elements['usage-logs-hours'].disabled, false, 'clearing month re-enables hours select');
assert.equal(elements['usage-logs-date'].disabled, false, 'clearing month re-enables date input');
assert.equal(elements['usage-logs-scope'].classList.contains('hidden'), true, 'month chip removal hides empty scope');

apiPayloads.push({hours: 168, total: 0, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'all', month: '2026-13' });
await flush();
assert.equal(usageLogsState.month, '', 'invalid month is ignored');
assert.ok(!apiCalls.at(-1)[1].includes('month='), apiCalls.at(-1)[1]);

apiPayloads.push({hours: 168, total: 0, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'all', month: '2026-1' });
await flush();
assert.equal(usageLogsState.month, '', 'non-padded month is ignored');

apiPayloads.push({hours: 168, total: 0, date: '2026-12-28', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'all', month: '2026-12', date: '2026-12-28' });
await flush();
assert.equal(usageLogsState.date, '2026-12-28');
assert.equal(usageLogsState.month, '', 'date overrides month');

apiPayloads.push({hours: 168, total: 0, hour: '2026-12-29T14', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'all', month: '2026-12', hour: '2026-12-29T14' });
await flush();
assert.equal(usageLogsState.hour, '2026-12-29T14');
assert.equal(usageLogsState.month, '', 'hour overrides month');
""")


    def test_month_input_filter_apply_and_clear(self) -> None:
        self.run_console(r"""
globalThis.window = {
  location: {hash: ''},
  history: {replaceState: (state, title, url) => { window.location.hash = url; }},
};
globalThis.USAGE_LOGS_SERVICE_VALUES = ['all', 'tavily', 'firecrawl', 'exa', 'social', 'mysearch'];
globalThis.isShellVisible = id => id === 'usage-logs' && !elements['usage-logs'].classList.contains('hidden');
apiPayloads.push({hours: 168, total: 1, month: '2026-12', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'all', month: '2026-12' });
await flush();
assert.equal(elements['usage-logs-month'].value, '2026-12', 'deep-linked month fills the month input');
assert.equal(elements['usage-logs-month'].disabled, false, 'active month input stays enabled');
assert.equal(elements['usage-logs-date'].disabled, true, 'month filter disables the date input');
assert.equal(elements['usage-logs-date-to'].disabled, true, 'month filter disables the date-to input');

apiPayloads.push({hours: 168, total: 0, month: '2026-11', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
elements['usage-logs-month'].value = '2026-11';
applyUsageLogsFilters();
await flush();
assert.equal(usageLogsState.month, '2026-11');
assert.ok(apiCalls.at(-1)[1].includes('month=2026-11'), apiCalls.at(-1)[1]);
assert.ok(elements['usage-logs-scope'].innerHTML.includes('月份 2026-11 UTC'));

apiPayloads.push({hours: 168, total: 0, month: '2026-11', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
elements['usage-logs-month'].value = '2026-1';
applyUsageLogsFilters();
await flush();
assert.equal(usageLogsState.month, '', 'non-padded month input is ignored');
assert.ok(!apiCalls.at(-1)[1].includes('month='), apiCalls.at(-1)[1]);

apiPayloads.push({hours: 168, total: 0, month: '2026-12', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
elements['usage-logs-month'].value = '2026-12';
applyUsageLogsFilters();
await flush();
assert.equal(usageLogsState.month, '2026-12');
assert.equal(elements['usage-logs-date'].disabled, true, 'month disables the date input');
apiPayloads.push({hours: 168, total: 0, month: '', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
clearUsageLogsScope('month');
await flush();
assert.equal(usageLogsState.month, '');
assert.equal(elements['usage-logs-month'].value, '', 'chip removal clears the month input');
assert.equal(elements['usage-logs-date'].disabled, false, 'clearing month re-enables the date input');
assert.equal(elements['usage-logs-month'].disabled, false, 'clearing month keeps month input enabled');

apiPayloads.push({hours: 168, total: 0, date: '2026-12-20', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
elements['usage-logs-date'].value = '2026-12-20';
elements['usage-logs-month'].value = '2026-11';
applyUsageLogsFilters();
await flush();
assert.equal(usageLogsState.date, '2026-12-20');
assert.equal(usageLogsState.month, '', 'date input overrides month');
assert.equal(elements['usage-logs-month'].value, '', 'month input is cleared when a date filter applies');
assert.equal(elements['usage-logs-month'].disabled, true, 'date filter disables the month input');
assert.ok(elements['usage-logs-month'].title.includes('移除日期'), elements['usage-logs-month'].title);
assert.ok(!apiCalls.at(-1)[1].includes('month='), apiCalls.at(-1)[1]);

elements['usage-logs-date'].value = '';
elements['usage-logs-date-to'].value = '';
elements['usage-logs-month'].value = '2026-12';
apiPayloads.push({hours: 168, total: 0, month: '2026-12', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
applyUsageLogsFilters();
await flush();
apiPayloads.push({hours: 168, total: 0, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
resetUsageLogsFilters();
await flush();
assert.equal(usageLogsState.month, '');
assert.equal(elements['usage-logs-month'].value, '', 'reset clears the month input');
""")


    def test_date_shortcut_buttons_apply_today_and_yesterday(self) -> None:
        self.run_console(r"""
globalThis.window = {
  location: {hash: ''},
  history: {replaceState: (state, title, url) => { window.location.hash = url; }},
};
globalThis.USAGE_LOGS_SERVICE_VALUES = ['all', 'tavily', 'firecrawl', 'exa', 'social', 'mysearch'];
globalThis.isShellVisible = id => id === 'usage-logs' && !elements['usage-logs'].classList.contains('hidden');
apiPayloads.push({hours: 168, total: 0, hour: '2026-12-29T14', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'all', hour: '2026-12-29T14' });
await flush();
assert.equal(usageLogsState.hour, '2026-12-29T14');
apiPayloads.push({hours: 168, total: 0, date: '2026-12-31', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
applyUsageLogsDateShortcut(-1);
await flush();
assert.equal(elements['usage-logs-date'].value, '2026-12-31', 'yesterday fills the date input');
assert.equal(usageLogsState.date, '2026-12-31');
assert.equal(usageLogsState.hour, '', 'date shortcut clears the hour scope');
assert.equal(usageLogsState.dateTo, '');
const q1 = apiCalls.at(-1)[1];
assert.ok(q1.includes('date=2026-12-31') && !q1.includes('hour='), q1);
assert.ok(!elements['usage-logs-scope'].innerHTML.includes('小时 '), 'hour chip removed');

apiPayloads.push({hours: 168, total: 0, date: '2026-12-29', date_to: '2026-12-30', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
elements['usage-logs-date'].value = '2026-12-29';
elements['usage-logs-date-to'].value = '2026-12-30';
applyUsageLogsFilters();
await flush();
assert.equal(usageLogsState.dateTo, '2026-12-30');
apiPayloads.push({hours: 168, total: 0, date: '2027-01-01', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
applyUsageLogsDateShortcut(0);
await flush();
assert.equal(elements['usage-logs-date'].value, '2027-01-01', 'today fills the date input');
assert.equal(elements['usage-logs-date-to'].value, '', 'date shortcut clears the end date');
assert.equal(usageLogsState.dateTo, '');
assert.ok(apiCalls.at(-1)[1].includes('date=2027-01-01'), apiCalls.at(-1)[1]);

apiPayloads.push({hours: 168, total: 0, month: '2026-12', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'all', month: '2026-12' });
await flush();
assert.equal(elements['usage-logs-month'].value, '2026-12');
apiPayloads.push({hours: 168, total: 0, date: '2027-01-01', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
applyUsageLogsDateShortcut(0);
await flush();
assert.equal(usageLogsState.month, '', 'date shortcut clears the month scope');
assert.equal(elements['usage-logs-month'].value, '', 'date shortcut clears the month input');
assert.equal(usageLogsState.date, '2027-01-01');

apiPayloads.push({hours: 168, total: 0, date: '2027-01-01', page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
applyUsageLogsDateShortcut('bogus');
await flush();
assert.equal(usageLogsState.date, '2027-01-01', 'invalid offset falls back to today');
""")

    def test_min_ms_filter_query_hash_and_export(self) -> None:
        self.run_console(r"""
globalThis.window = {
  location: {hash: ''},
  history: {replaceState: (state, title, url) => { window.location.hash = url; }},
};
globalThis.USAGE_LOGS_SERVICE_VALUES = ['all', 'tavily', 'firecrawl', 'exa', 'social', 'mysearch'];
globalThis.isShellVisible = id => id === 'usage-logs' && !elements['usage-logs'].classList.contains('hidden');
apiPayloads.push({hours: 168, total: 2, min_ms: 1000, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ service: 'all', minMs: 1000 });
await flush();
assert.equal(usageLogsState.minMs, 1000);
assert.equal(elements['usage-logs-min-ms'].value, '1000');
assert.ok(apiCalls.at(-1)[1].includes('min_ms=1000'), apiCalls.at(-1)[1]);
assert.ok(window.location.hash.includes('min_ms=1000'), window.location.hash);
assert.ok(elements['usage-logs-export'].href.includes('min_ms=1000'), elements['usage-logs-export'].href);

elements['usage-logs-min-ms'].value = '3000';
apiPayloads.push({hours: 168, total: 1, min_ms: 3000, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
applyUsageLogsFilters();
await flush();
assert.equal(usageLogsState.minMs, 3000);
assert.ok(apiCalls.at(-1)[1].includes('min_ms=3000'), apiCalls.at(-1)[1]);
assert.ok(elements['usage-logs-export'].href.includes('min_ms=3000'), elements['usage-logs-export'].href);

elements['usage-logs-min-ms'].value = '123';
apiPayloads.push({hours: 168, total: 2, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
applyUsageLogsFilters();
await flush();
assert.equal(usageLogsState.minMs, 0, 'unsupported threshold falls back to all');
assert.ok(!apiCalls.at(-1)[1].includes('min_ms='), apiCalls.at(-1)[1]);
assert.ok(!window.location.hash.includes('min_ms='), window.location.hash);

elements['usage-logs-min-ms'].value = '500';
apiPayloads.push({hours: 168, total: 2, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
applyUsageLogsFilters();
await flush();
apiPayloads.push({hours: 168, total: 2, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
resetUsageLogsFilters();
await flush();
assert.equal(usageLogsState.minMs, 0);
assert.equal(elements['usage-logs-min-ms'].value, '0');
assert.ok(!apiCalls.at(-1)[1].includes('min_ms='), apiCalls.at(-1)[1]);
""")

    def test_status_line_includes_window_stats(self) -> None:
        self.run_console(r"""
apiPayloads.push({hours: 168, total: 5, success_count: 4, failed_count: 1, p50_ms: 200, p95_ms: 900, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs();
await flush();
assert.equal(statusCalls[statusCalls.length - 1][1], '共 5 条记录 · 成功率 80% · 成功 4 · 失败 1 · p50 200 ms · p95 900 ms。');

apiPayloads.push({hours: 168, total: 2, success_count: 2, failed_count: 0, p50_ms: null, p95_ms: null, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
loadUsageLogs();
await flush();
assert.equal(statusCalls[statusCalls.length - 1][1], '共 2 条记录 · 成功率 100% · 成功 2 · 失败 0。', 'latency percentiles are omitted when null');
""")

    def test_close_and_error_handling(self) -> None:
        self.run_console(r"""
apiPayloads.push(new Error('boom'));
openUsageLogs({service: 'exa', result: 'failed', hours: 24, q: 'x', sort: 'slowest'});
await flush();
assert.equal(usageLogsState.hours, 24);
assert.equal(usageLogsState.result, 'failed');
assert.equal(usageLogsState.sort, 'slowest');
assert.equal(usageLogsState.q, 'x');
assert.equal(elements['usage-logs-hours'].value, '24');
assert.equal(elements['usage-logs-result'].value, 'failed');
assert.equal(elements['usage-logs-sort'].value, 'slowest');
assert.equal(elements['usage-logs-q'].value, 'x');
assert.deepEqual(statusCalls[statusCalls.length - 1].slice(0, 1), ['usage-logs-status']);
assert.equal(statusCalls[statusCalls.length - 1][2], true, 'load failure is flagged as error');
assert.equal(elements['usage-logs-body'].attrs['aria-busy'], 'false');

overlayCalls.length = 0;
closeUsageLogs();
assert.equal(elements['usage-logs'].classList.contains('hidden'), true);
assert.deepEqual(overlayCalls, [['sync'], ['restore', 'usage-logs']]);

apiPayloads.push(new Error('Unauthorized'));
openUsageLogs();
await flush();
assert.equal(statusCalls[statusCalls.length - 1][1] !== '读取调用日志失败，请重试。已有内容可能不是最新状态。', true, '401 is handled by logout path, not shown as generic error');
""")

    def test_service_labels_and_defaults(self) -> None:
        self.run_console(r"""
assert.equal(usageLogsServiceLabel('mysearch', 'social/search'), 'Social / X');
assert.equal(usageLogsServiceLabel('mysearch', '/api/search'), 'MySearch');
assert.equal(usageLogsServiceLabel('tavily', 'search'), 'Tavily');
assert.equal(usageLogsServiceLabel('firecrawl', 'v2/search'), 'Firecrawl');
assert.equal(usageLogsServiceLabel('exa', '/exa/search'), 'Exa');
assert.equal(usageLogsServiceLabel('custom', 'x'), 'custom');
assert.equal(usageLogsServiceLabel('', ''), '未知');
activeService = 'overview';
assert.equal(usageLogsDefaultService(), 'all');
activeService = 'social';
assert.equal(usageLogsDefaultService(), 'social');
activeService = 'exa';
assert.equal(usageLogsDefaultService(), 'exa');
""")

    def test_token_and_endpoint_scope_filters(self) -> None:
        self.run_console(r"""
latestServices = {tavily: {tokens: [{id: 7, name: 'demo-bot'}, {id: 8, name: ''}]}};
latestMySearch = {tokens: [{id: 3, name: 'mcp'}]};
apiPayloads.push({hours: 168, total: 1, page: 1, page_size: 50, pages: 1, service: 'tavily', result: 'all', q: '', sort: 'newest', token_id: 7, endpoint: '/api/search', rows: []});
openUsageLogs({ service: 'tavily', tokenId: 7, endpoint: '/api/search' });
await flush();
const first = apiCalls[apiCalls.length - 1][1];
assert.ok(first.includes('token_id=7') && first.includes('endpoint=%2Fapi%2Fsearch'), first);
let html = elements['usage-logs-scope'].innerHTML;
assert.ok(html.includes('Token demo-bot') && html.includes('端点 /api/search'), html);
assert.equal(elements['usage-logs-scope'].classList.contains('hidden'), false);
assert.ok(html.includes("clearUsageLogsScope('token')") && html.includes("clearUsageLogsScope('endpoint')"));

apiPayloads.push({hours: 168, total: 0, page: 1, page_size: 50, pages: 1, service: 'tavily', result: 'all', q: '', sort: 'newest', token_id: null, endpoint: '/api/search', rows: []});
clearUsageLogsScope('token');
await flush();
const afterToken = apiCalls[apiCalls.length - 1][1];
assert.ok(!afterToken.includes('token_id=') && afterToken.includes('endpoint=%2Fapi%2Fsearch'), afterToken);
assert.equal(usageLogsState.tokenId, null);
html = elements['usage-logs-scope'].innerHTML;
assert.ok(!html.includes('Token demo-bot') && html.includes('端点 /api/search'));

apiPayloads.push({hours: 168, total: 0, page: 1, page_size: 50, pages: 1, service: 'tavily', result: 'all', q: '', sort: 'newest', token_id: null, endpoint: '', rows: []});
clearUsageLogsScope('endpoint');
await flush();
assert.ok(!apiCalls[apiCalls.length - 1][1].includes('endpoint='), apiCalls[apiCalls.length - 1][1]);
assert.equal(elements['usage-logs-scope'].classList.contains('hidden'), true, 'scope row hides when empty');
assert.equal(elements['usage-logs-scope'].innerHTML, '');

apiPayloads.push({hours: 168, total: 0, page: 1, page_size: 50, pages: 1, service: 'mysearch', result: 'all', q: '', sort: 'newest', token_id: 3, endpoint: '', rows: []});
openUsageLogs({ service: 'mysearch', tokenId: 3 });
await flush();
assert.ok(elements['usage-logs-scope'].innerHTML.includes('Token mcp'), 'mysearch tokens resolve by name');

apiPayloads.push({hours: 168, total: 0, page: 1, page_size: 50, pages: 1, service: 'exa', result: 'all', q: '', sort: 'newest', token_id: 99, endpoint: '', rows: []});
openUsageLogs({ service: 'exa', tokenId: 99 });
await flush();
assert.ok(elements['usage-logs-scope'].innerHTML.includes('Token #99'), 'unknown token falls back to #id');

apiPayloads.push({hours: 168, total: 0, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs();
await flush();
assert.equal(elements['usage-logs-scope'].classList.contains('hidden'), true, 'plain open has no scope chips');
assert.ok(!apiCalls[apiCalls.length - 1][1].includes('token_id=') && !apiCalls[apiCalls.length - 1][1].includes('endpoint='));
""")

    def test_row_cells_drill_into_scope_filters(self) -> None:
        self.run_console(r"""
apiPayloads.push({hours: 168, total: 3, page: 2, page_size: 50, pages: 2, service: 'tavily', result: 'all', q: '', sort: 'newest', p95_ms: 800,
  rows: [
    {id: 3, service: 'tavily', endpoint: '/api/search', success: false, latency_ms: 100,
     created_at: '2026-12-28T01:00:00Z', failure_reason: 'rate_limited', upstream_status: 429, token_id: 2, token_name: 'demo-bot'},
    {id: 2, service: 'mysearch', endpoint: 'social/search', success: true, latency_ms: 50,
     created_at: '2026-12-28T00:00:00Z', failure_reason: '', upstream_status: null, token_id: null, token_name: ''},
  ]});
usageLogsState.page = 2;
usageLogsState.service = 'tavily';
loadUsageLogs();
await flush();
const html = elements['usage-logs-body'].innerHTML;
assert.ok(html.includes(`onclick="drillUsageLogsScope('endpoint', &quot;/api/search&quot;)"`), 'endpoint cell drills with escaped json string');
assert.ok(html.includes(`onclick="drillUsageLogsScope('token', 2)"`), 'token cell drills by id');
assert.ok(html.includes(`onclick="drillUsageLogsScope('reason', &quot;rate_limited&quot;)"`), 'failure reason cell drills into exact reason filter');
assert.ok(html.includes(`onclick="drillUsageLogsScope('result', 'failed')"`), 'failed result cell drills into failed filter');
assert.ok(html.includes(`onclick="drillUsageLogsScope('result', 'success')"`), 'success result cell drills into success filter');
assert.ok(html.includes(`onclick="drillUsageLogsScope('service', 'tavily')"`), 'service cell drills into service filter');
assert.ok(html.includes(`onclick="drillUsageLogsScope('service', 'social')"`), 'social/search row maps to social scope');
assert.equal((html.match(/class="usage-logs-cell-link/g) || []).length, 11, 'time/endpoint/token/reason/result/service cells and detail token become buttons');
assert.ok(!html.includes(`drillUsageLogsScope('token', null)`), 'rows without a token id stay plain text');
""", functions=FUNCTIONS + ("drillUsageLogsScope",))

        self.run_console(r"""
apiPayloads.push({hours: 168, total: 1, page: 1, page_size: 50, pages: 1, service: 'tavily', result: 'all', q: '', sort: 'newest', token_id: 7, rows: []});
usageLogsState = { hours: 168, service: 'tavily', result: 'all', q: '', sort: 'newest', page: 3, tokenId: 7, endpoint: '' };
drillUsageLogsScope('endpoint', '/api/search');
await flush();
const first = apiCalls[apiCalls.length - 1][1];
assert.ok(first.includes('token_id=7') && first.includes('endpoint=%2Fapi%2Fsearch') && first.includes('page=1'), first);
assert.equal(usageLogsState.page, 1, 'drill resets pagination');
let scope = elements['usage-logs-scope'].innerHTML;
assert.ok(scope.includes('端点 /api/search'));

apiPayloads.push({hours: 168, total: 1, page: 1, page_size: 50, pages: 1, service: 'tavily', result: 'all', q: '', sort: 'newest', token_id: 9, endpoint: '/api/search', rows: []});
drillUsageLogsScope('token', 9);
await flush();
const second = apiCalls[apiCalls.length - 1][1];
assert.ok(second.includes('token_id=9') && second.includes('endpoint=%2Fapi%2Fsearch'), second);
scope = elements['usage-logs-scope'].innerHTML;
assert.ok(scope.includes('Token #9') && scope.includes('端点 /api/search'), 'token drill replaces token scope and keeps endpoint');

apiPayloads.push({hours: 168, total: 1, page: 1, page_size: 50, pages: 1, service: 'tavily', result: 'all', reason: 'rate_limited', sort: 'newest', token_id: 9, endpoint: '/api/search', rows: []});
drillUsageLogsScope('reason', ' rate_limited ');
await flush();
const third = apiCalls[apiCalls.length - 1][1];
assert.ok(third.includes('token_id=9') && third.includes('endpoint=%2Fapi%2Fsearch') && third.includes('reason=rate_limited'), third);
assert.equal(usageLogsState.reason, 'rate_limited');
assert.equal(elements['usage-logs-reason'].value, 'rate_limited', 'reason select stays in sync');
assert.equal(usageLogsState.q, '', 'keyword stays untouched');

apiPayloads.push({hours: 168, total: 1, page: 1, page_size: 50, pages: 1, service: 'tavily', result: 'failed', reason: 'rate_limited', sort: 'newest', token_id: 9, endpoint: '/api/search', rows: []});
drillUsageLogsScope('result', 'failed');
await flush();
const fourth = apiCalls[apiCalls.length - 1][1];
assert.ok(fourth.includes('result=failed') && fourth.includes('reason=rate_limited') && fourth.includes('token_id=9'), fourth);
assert.equal(usageLogsState.result, 'failed');
assert.equal(elements['usage-logs-result'].value, 'failed', 'result select stays in sync');
assert.equal(elements['usage-logs-reason'].value, 'rate_limited', 'result drill keeps other filters');

apiPayloads.push({hours: 168, total: 1, page: 1, page_size: 50, pages: 1, service: 'social', result: 'failed', reason: 'rate_limited', sort: 'newest', token_id: 9, endpoint: '/api/search', rows: []});
drillUsageLogsScope('service', 'social');
await flush();
const fifth = apiCalls[apiCalls.length - 1][1];
assert.ok(fifth.includes('service=social') && fifth.includes('result=failed') && fifth.includes('token_id=9'), fifth);
assert.equal(usageLogsState.service, 'social');
assert.equal(elements['usage-logs-service'].value, 'social', 'service select stays in sync');

const callsBefore = apiCalls.length;
drillUsageLogsScope('token', 'abc');
drillUsageLogsScope('endpoint', '   ');
drillUsageLogsScope('reason', '   ');
drillUsageLogsScope('result', 'bogus');
drillUsageLogsScope('service', 'bogus');
drillUsageLogsScope('service', 'all');
drillUsageLogsScope('other', 1);
setPageKind('mysearch');
drillUsageLogsScope('service', 'tavily');
assert.equal(apiCalls.length, callsBefore, 'invalid drill values and fixed mysearch scope are ignored');
assert.equal(usageLogsState.tokenId, 9);
assert.equal(usageLogsState.endpoint, '/api/search');
assert.equal(usageLogsState.reason, 'rate_limited');
assert.equal(usageLogsState.result, 'failed');
assert.equal(usageLogsState.service, 'social');
""", functions=FUNCTIONS + ("drillUsageLogsScope",))

    def test_reset_filters_clears_selects_keyword_and_scope(self) -> None:
        self.run_console(r"""
activeService = 'tavily';
usageLogsState = { hours: 720, service: 'social', result: 'failed', q: 'rate', sort: 'slowest', page: 4, tokenId: 7, endpoint: '/api/search' };
elements['usage-logs-hours'].value = '720';
elements['usage-logs-service'].value = 'social';
elements['usage-logs-result'].value = 'failed';
elements['usage-logs-sort'].value = 'slowest';
elements['usage-logs-q'].value = 'rate';
elements['usage-logs-scope'].classList.remove('hidden');
apiPayloads.push({hours: 168, total: 0, page: 1, page_size: 50, pages: 1, service: 'tavily', result: 'all', q: '', sort: 'newest', rows: []});
resetUsageLogsFilters();
await flush();
const query = apiCalls[apiCalls.length - 1][1];
assert.equal(query, '/api/usage/logs?hours=168&service=tavily&result=all&sort=newest&page=1&page_size=50', 'reset restores defaults and clears q/token/endpoint');
assert.deepEqual(usageLogsState, { hours: 168, service: 'tavily', result: 'all', reason: '', q: '', sort: 'newest', page: 1, pageSize: 50, tokenId: null, keyId: null, endpoint: '', date: '', dateTo: '', hour: '', month: '', minMs: 0 });
assert.equal(elements['usage-logs-hours'].value, '168');
assert.equal(elements['usage-logs-service'].value, 'tavily');
assert.equal(elements['usage-logs-result'].value, 'all');
assert.equal(elements['usage-logs-sort'].value, 'newest');
assert.equal(elements['usage-logs-q'].value, '');
assert.equal(elements['usage-logs-reason'].value, '');
assert.equal(elements['usage-logs-page-size'].value, '50');
assert.equal(elements['usage-logs-scope'].classList.contains('hidden'), true, 'scope chips cleared');

setPageKind('mysearch');
activeService = 'overview';
apiPayloads.push({hours: 168, total: 0, page: 1, page_size: 50, pages: 1, service: 'mysearch', result: 'all', q: '', sort: 'newest', rows: []});
resetUsageLogsFilters();
await flush();
assert.equal(usageLogsState.service, 'mysearch', 'mysearch page resets to mysearch scope');
assert.ok(apiCalls[apiCalls.length - 1][1].includes('service=mysearch'));
""")

    def test_reason_filter_dropdown_and_hash(self) -> None:
        self.run_console(r"""
globalThis.window = {
  location: {hash: ''},
  history: {replaceState: (state, title, url) => { window.location.hash = url; }},
};
globalThis.USAGE_LOGS_SERVICE_VALUES = ['all', 'tavily', 'firecrawl', 'exa', 'social', 'mysearch'];
globalThis.isShellVisible = id => id === 'usage-logs' && !elements['usage-logs'].classList.contains('hidden');
apiPayloads.push({hours: 168, total: 7, page: 1, page_size: 50, pages: 1, service: 'all', result: 'failed', reason: 'rate_limited', q: '', sort: 'newest',
  reasons: [{reason: 'rate_limited', count: 5}, {reason: 'timeout', count: 2}], rows: []});
openUsageLogs({ result: 'failed', reason: 'rate_limited' });
await flush();
const query = apiCalls[apiCalls.length - 1][1];
assert.ok(query.includes('result=failed&reason=rate_limited'), query);
assert.equal(elements['usage-logs-reason'].value, 'rate_limited');
assert.ok(elements['usage-logs-reason'].innerHTML.includes('<option value="rate_limited">rate_limited (5)</option>'));
assert.ok(elements['usage-logs-reason'].innerHTML.includes('<option value="timeout">timeout (2)</option>'));
assert.equal(window.location.hash, '#/logs?hours=168&service=all&result=failed&reason=rate_limited');

elements['usage-logs-reason'].value = 'timeout';
apiPayloads.push({hours: 168, total: 2, page: 1, page_size: 50, pages: 1, service: 'all', result: 'failed', reason: 'timeout', q: '', sort: 'newest',
  reasons: [{reason: 'rate_limited', count: 5}, {reason: 'timeout', count: 2}], rows: []});
applyUsageLogsFilters();
await flush();
assert.equal(usageLogsState.reason, 'timeout');
assert.ok(apiCalls[apiCalls.length - 1][1].includes('reason=timeout'));

apiPayloads.push({hours: 168, total: 0, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', reasons: [], rows: []});
resetUsageLogsFilters();
await flush();
assert.equal(usageLogsState.reason, '');
assert.equal(elements['usage-logs-reason'].value, '');
""")

    def test_one_hour_range_option(self) -> None:
        self.run_console(r"""
apiPayloads.push({hours: 1, total: 0, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ hours: 1 });
await flush();
assert.equal(usageLogsState.hours, 1);
assert.equal(elements['usage-logs-hours'].value, '1');
assert.ok(apiCalls[apiCalls.length - 1][1].includes('hours=1&'), apiCalls[apiCalls.length - 1][1]);
assert.equal(elements['usage-logs-export'].href, '/api/usage/export.csv?days=1&service=all');
""")

    def test_logs_hash_sync_and_page_option(self) -> None:
        self.run_console(r"""
globalThis.window = {
  location: {hash: ''},
  history: {replaceState: (state, title, url) => { window.location.hash = url; }},
};
globalThis.USAGE_LOGS_SERVICE_VALUES = ['all', 'tavily', 'firecrawl', 'exa', 'social', 'mysearch'];
globalThis.syncWorkspaceHash = service => { window.history.replaceState(null, '', '#/' + service); };
globalThis.isShellVisible = id => id === 'usage-logs' && !elements['usage-logs'].classList.contains('hidden');
const copiedLinks = [];
globalThis.copyCurrentViewLink = async () => { copiedLinks.push(window.location.hash); };
apiPayloads.push({hours: 720, total: 120, page: 3, page_size: 50, pages: 3, service: 'tavily', result: 'failed', q: 'rate', sort: 'slowest', token_id: 7, endpoint: '/api/search', rows: []});
openUsageLogs({ hours: 720, service: 'tavily', result: 'failed', q: 'rate', sort: 'slowest', page: 3, tokenId: 7, endpoint: '/api/search' });
await flush();
assert.equal(usageLogsState.page, 3, 'deep-link page is honored');
assert.ok(apiCalls[apiCalls.length - 1][1].includes('page=3'), apiCalls[apiCalls.length - 1][1]);
assert.equal(window.location.hash, '#/logs?hours=720&service=tavily&result=failed&q=rate&sort=slowest&page=3&token_id=7&endpoint=%2Fapi%2Fsearch');
await copyLogsLink();
assert.deepEqual(copiedLinks, ['#/logs?hours=720&service=tavily&result=failed&q=rate&sort=slowest&page=3&token_id=7&endpoint=%2Fapi%2Fsearch'], 'copy link copies the synced logs deep link');

apiPayloads.push({hours: 168, total: 120, page: 1, page_size: 100, pages: 2, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
openUsageLogs({ pageSize: 100 });
await flush();
assert.equal(usageLogsState.pageSize, 100);
assert.equal(elements['usage-logs-page-size'].value, '100');
assert.ok(apiCalls[apiCalls.length - 1][1].includes('page_size=100'), apiCalls[apiCalls.length - 1][1]);
assert.equal(window.location.hash, '#/logs?hours=168&service=all&result=all&page_size=100');

apiPayloads.push({hours: 168, total: 3, page: 1, page_size: 50, pages: 1, service: 'all', result: 'failed', reason: 'rate_limited', q: '', sort: 'newest', token_id: 7, endpoint: '/api/search', rows: []});
openUsageLogs({ result: 'failed', reason: 'rate_limited', tokenId: 7, endpoint: '/api/search' });
await flush();
assert.equal(elements['usage-logs-export'].href, '/api/usage/export.csv?days=7&service=all&result=failed&reason=rate_limited&token_id=7&endpoint=%2Fapi%2Fsearch', 'export mirrors reason/token/endpoint filters');

apiPayloads.push({hours: 168, total: 3, page: 1, page_size: 50, pages: 1, service: 'all', result: 'failed', reason: 'rate_limited', q: '', sort: 'oldest', token_id: 7, endpoint: '/api/search', rows: []});
elements['usage-logs-sort'].value = 'oldest';
applyUsageLogsFilters();
await flush();
assert.equal(usageLogsState.sort, 'oldest');
assert.ok(apiCalls[apiCalls.length - 1][1].includes('sort=oldest'), apiCalls[apiCalls.length - 1][1]);
assert.equal(window.location.hash, '#/logs?hours=168&service=all&result=failed&reason=rate_limited&sort=oldest&token_id=7&endpoint=%2Fapi%2Fsearch', 'sort keeps the other active filters');

apiPayloads.push({hours: 168, total: 0, page: 1, page_size: 50, pages: 1, service: 'all', result: 'all', q: '', sort: 'newest', rows: []});
resetUsageLogsFilters();
await flush();
assert.equal(usageLogsState.sort, 'newest');
assert.equal(elements['usage-logs-sort'].value, 'newest');
assert.equal(usageLogsState.pageSize, 50);
assert.equal(elements['usage-logs-page-size'].value, '50');
assert.equal(window.location.hash, '#/logs?hours=168&service=all&result=all', 'reset rewrites the hash');

closeUsageLogs();
assert.equal(window.location.hash, '#/overview', 'closing restores the workspace hash');
""")

    def test_markup_and_template_wiring(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertIn("const OVERLAY_PRIORITY = ['command-palette', 'shortcut-help', 'app-dialog', 'usage-logs', 'detail-drawer', 'settings-modal'];", source)
        self.assertIn("if (isShellVisible('usage-logs')) {\n    closeUsageLogs();", source)
        self.assertIn("id: 'action-usage-logs'", source)
        self.assertIn("openUsageLogs({ service: '${escapeHtml(exportService)}' })", source)
        self.assertIn("openUsageLogs({ service: '${escapeHtml(logScope)}', result: 'failed' })", source)
        self.assertIn("openUsageLogs({ service: '${service}', tokenId: ${token.id} })", source, "token detail drawer links to token logs")
        self.assertIn("openUsageLogs({ service: '${service}', tokenId: ${token.id}, result: 'failed' })", source, "token detail drawer links to failed token logs")
        self.assertIn(">查看失败日志</button>", source)
        self.assertIn("drillUsageLogsScope('token', ${tokenIdValue})", source, "log row token cell drills into token scope")
        self.assertIn("drillUsageLogsScope('endpoint', ${escapeHtml(JSON.stringify(String(row.endpoint)))})", source, "log row endpoint cell drills into endpoint scope")
        self.assertIn("drillUsageLogsScope('reason', ${escapeHtml(JSON.stringify(String(row.failure_reason)))})", source, "log row failure reason cell drills into exact reason filter")
        self.assertIn("drillUsageLogsScope('result', '${ok ? 'success' : 'failed'}')", source, "log row result cell drills into result filter")
        self.assertIn("drillUsageLogsScope('service', '${escapeHtml(serviceValue)}')", source, "log row service cell drills into service filter")
        modal = (TEMPLATES / "components/_usage_logs_modal.html").read_text(encoding="utf-8")
        for needle in (
            'class="usage-logs-shell hidden" id="usage-logs"',
            'role="dialog" aria-modal="true" aria-labelledby="usage-logs-title"',
            'data-overlay-autofocus="true"',
            'onclick="closeUsageLogs()"',
            'id="usage-logs-hours"', '<option value="1">近 1 小时</option>', 'type="date" id="usage-logs-date" onchange="applyUsageLogsFilters()"', 'id="usage-logs-service"', 'id="usage-logs-result"',
            'id="usage-logs-reason" onchange="applyUsageLogsFilters()"', '<option value="">全部原因</option>',
            'id="usage-logs-sort"', '<option value="oldest">最早优先</option>', 'id="usage-logs-min-ms" onchange="applyUsageLogsFilters()"', '<option value="1000">≥ 1 秒</option>', 'id="usage-logs-q"', 'id="usage-logs-body"',
            'id="usage-logs-page-size" onchange="applyUsageLogsFilters()"', '<option value="100">100</option>',
            'id="usage-logs-first" onclick="jumpUsageLogsPage(\'first\')"', 'id="usage-logs-prev"', 'id="usage-logs-next"', 'id="usage-logs-last" onclick="jumpUsageLogsPage(\'last\')"', 'id="usage-logs-export"',
            'id="usage-logs-scope" class="usage-logs-scope hidden"',
            'id="usage-logs-body" class="usage-logs-body" tabindex="0" role="region" aria-label="调用日志列表"',
            'onchange="applyUsageLogsFilters()"', 'onclick="setUsageLogsPage(-1)"', 'onclick="setUsageLogsPage(1)"',
            'onclick="resetUsageLogsFilters()"',
            'id="usage-logs-refresh" onclick="loadUsageLogs()"',
            'id="usage-logs-copy-link" onclick="copyLogsLink()"',
            'title="按当前筛选条件导出 CSV（排序不参与导出）"',
        ):
            self.assertIn(needle, modal, needle)
        for name in ("console.html", "mysearch.html"):
            html = (TEMPLATES / name).read_text(encoding="utf-8")
            self.assertIn('components/_usage_logs_modal.html', html, name)
        css = CSS.read_text(encoding="utf-8")
        self.assertIn(".usage-logs-shell {", css)
        self.assertIn(".usage-logs-cell-link {", css)
        self.assertIn(".usage-logs-detail-row td {", css)
        self.assertIn(".usage-logs-detail-grid {", css)
        self.assertIn(".usage-logs-detail-actions {", css)
        self.assertIn(".usage-log-time-toggle[aria-expanded=\"true\"] .usage-log-caret {", css)
        self.assertIn(".usage-logs-search { flex: 1 1 280px; min-width: 260px; }", css)
        self.assertIn(".usage-logs-search-row .btn { flex: 0 0 auto; white-space: nowrap; }", css)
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
        self.assertIn(".usage-logs-table", css[media_start:index + 1], "mobile logs rules stay inside the 720px block")
        self.assertIn('.usage-logs-table td[data-label="Token"]', css[media_start:index + 1], "mobile logs show token row inside the 720px block")
        self.assertIn(".usage-logs-table tr.usage-logs-detail-row", css[media_start:index + 1], "mobile detail row rules stay inside the 720px block")
        self.assertIn(".usage-logs-table tr.usage-logs-detail-row[hidden] { display: none; }", css[media_start:index + 1], "collapsed detail rows stay hidden on mobile")
        mobile_block = css[media_start:index + 1]
        self.assertIn("overflow-y: auto;", mobile_block.split(".usage-logs-dialog {", 1)[1].split("}", 1)[0], "mobile logs dialog scrolls as a whole")
        self.assertIn("flex: 1 0 auto;", mobile_block.split(".usage-logs-body {", 1)[1].split("}", 1)[0], "mobile logs body keeps natural height")
        self.assertIn("position: sticky;", mobile_block.split(".usage-logs-head {", 1)[1].split("}", 1)[0], "mobile logs header sticks while scrolling")
        self.assertIn(".usage-logs-desc { display: none; }", mobile_block, "mobile logs hide the long description")


if __name__ == "__main__":
    unittest.main()
