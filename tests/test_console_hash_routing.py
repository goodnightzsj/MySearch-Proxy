"""URL hash 深链（工作台/分区/接入台分区）与趋势图键盘导航的回归测试。"""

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
const storage = new Map();
const localStorage = {
  getItem: key => (storage.has(key) ? storage.get(key) : null),
  setItem: (key, value) => storage.set(key, value),
};
const ACTIVE_SERVICE_KEY = 'workspace', STORAGE_KEY = 'password', LEGACY_STORAGE_KEY = 'old-password';
const historyCalls = [];
const window = {
  EXA_ENABLED: true,
  location: {hash: '', href: 'http://127.0.0.1:9874/'},
  history: {
    pushState: (state, title, url) => { historyCalls.push(['push', url]); window.location.hash = url; window.location.href = 'http://127.0.0.1:9874/' + url; },
    replaceState: (state, title, url) => { historyCalls.push(['replace', url]); window.location.hash = url; window.location.href = 'http://127.0.0.1:9874/' + url; },
  },
};
let PAGE_KIND = 'console';
let activeQuickstartTab = 'config';
const toasts = [];
const showToast = (message, type) => toasts.push({message, type});
let clipboard = [];
let clipboardError = null;
const writeClipboardText = async text => { if (clipboardError) throw clipboardError; clipboard.push(text); };
function makeClassList(initial = []) {
  const set = new Set(initial);
  return {
    add: (...names) => names.forEach(name => set.add(name)),
    remove: (...names) => names.forEach(name => set.delete(name)),
    contains: name => set.has(name),
    toggle(name, force) {
      if (force === undefined) { if (set.has(name)) set.delete(name); else set.add(name); }
      else if (force) set.add(name); else set.delete(name);
    },
  };
}
function makePanel(service, tabs) {
  const buttons = tabs.map(tab => ({
    dataset: {workspaceTab: tab},
    classList: makeClassList(tab === 'overview' ? ['is-active'] : []),
    setAttribute() {},
  }));
  const panels = tabs.map(tab => ({
    dataset: {workspacePanel: tab},
    classList: makeClassList(tab === 'overview' ? ['is-active'] : []),
    setAttribute() {},
  }));
  return {
    buttons, panels,
    scrollIntoView() {},
    querySelector(selector) {
      if (selector === '.workspace-tab.is-active') return buttons.find(button => button.classList.contains('is-active')) || null;
      const match = selector.match(/data-workspace-panel="([^"]+)"/);
      if (match) return panels.find(panel => panel.dataset.workspacePanel === match[1]) || null;
      return null;
    },
    querySelectorAll(selector) {
      if (selector === '.workspace-tab') return buttons;
      if (selector === '.workspace-tab-panel') return panels;
      return [];
    },
  };
}
const panels = {
  overview: makePanel('overview', ['overview']),
  tavily: makePanel('tavily', ['overview', 'tokens', 'keys']),
  firecrawl: makePanel('firecrawl', ['overview', 'tokens', 'keys']),
  social: makePanel('social', ['overview', 'integration']),
};
let detailShell = null;
const document = {
  getElementById(id) { return id === 'detail-drawer' ? detailShell : null; },
  querySelector(selector) {
    const match = selector.match(/\.service-panel\[data-service="([^"]+)"\]/);
    if (match) return panels[match[1]] || null;
    return null;
  },
  querySelectorAll() { return []; },
};
const calls = [];
const openWorkspaceDetail = (...args) => calls.push(['openWorkspaceDetail', ...args]);
let latestServices = {};
let latestSocial = {};
let latestMySearch = {};
const setQuickstartTab = (tab, focus) => { calls.push(['setQuickstartTab', tab, focus]); activeQuickstartTab = tab; };
const renderSystemOverview = () => {};
const applyActiveService = () => {};
const animateWorkspacePanel = () => {};
const renderHeroFocus = () => {};
const renderGlobalSummary = () => {};
const renderSettingsSummaries = () => {};
"""

FUNCTIONS = (
    "getWorkspaceTabNames",
    "parseWorkspaceHash",
    "buildWorkspaceHash",
    "getActiveWorkspaceTab",
    "syncWorkspaceHash",
    "parseQuickstartHash",
    "parseQuickstartDetailHash",
    "buildQuickstartHash",
    "syncQuickstartHash",
    "applyWorkspaceHash",
    "setWorkspaceTab",
    "setActiveService",
    "copyCurrentViewLink",
    "handleTrendChartKey",
    "parseLogsHash",
    "parseDiagnosticsHash",
    "buildLogsHash",
    "syncLogsHash",
    "restorePageHash",
    "openLogsFromHash",
    "applyHash",
    "applyInitialLogsHash",
)


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleHashRoutingTests(unittest.TestCase):
    def run_console(self, scenario: str, *, functions: tuple[str, ...] = FUNCTIONS) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        parts = [HARNESS, source[source.index("const SERVICE_META ="):source.index("let latestServices =")]]
        for name in dict.fromkeys(functions):
            match = re.search(rf"^(?:async )?function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            parts.append(source[start:end])
        parts.append("(async () => {\n" + scenario + "\n})().catch(error => { console.error(error); process.exitCode = 1; });")
        result = subprocess.run(["node"], input="\n".join(parts), text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_parse_and_build_workspace_hash(self) -> None:
        self.run_console(r"""
assert.deepEqual(parseWorkspaceHash('#/tavily/tokens'), {service: 'tavily', tab: 'tokens'});
assert.deepEqual(parseWorkspaceHash('#/tavily/keys'), {service: 'tavily', tab: 'keys'});
assert.deepEqual(parseWorkspaceHash('#/firecrawl'), {service: 'firecrawl', tab: 'overview'});
assert.deepEqual(parseWorkspaceHash('#/social/integration'), {service: 'social', tab: 'integration'});
assert.deepEqual(parseWorkspaceHash('#/social/keys'), {service: 'social', tab: 'overview'}, 'social has no keys tab');
assert.deepEqual(parseWorkspaceHash('#/social/tokens'), {service: 'social', tab: 'overview'});
assert.deepEqual(parseWorkspaceHash('#/tavily/bogus'), {service: 'tavily', tab: 'overview'}, 'unknown tab falls back');
assert.deepEqual(parseWorkspaceHash('#/tavily/tokens/extra'), {service: 'tavily', tab: 'tokens'});
assert.deepEqual(parseWorkspaceHash('#/overview/tokens'), {service: 'overview', tab: 'overview'}, 'overview has no tabs');
assert.deepEqual(parseWorkspaceHash('/tavily/tokens'), {service: 'tavily', tab: 'tokens'}, 'tolerates missing #');
assert.equal(parseWorkspaceHash('#/nope'), null);
assert.deepEqual(parseWorkspaceHash('#/exa'), {service: 'exa', tab: 'overview'}, 'enabled exa is linkable');
assert.equal(parseWorkspaceHash(''), null);
assert.equal(parseWorkspaceHash('#'), null);

assert.equal(buildWorkspaceHash('tavily', 'tokens'), '#/tavily/tokens');
assert.equal(buildWorkspaceHash('tavily', 'overview'), '#/tavily');
assert.equal(buildWorkspaceHash('tavily', 'bogus'), '#/tavily');
assert.equal(buildWorkspaceHash('overview', 'tokens'), '#/overview');
assert.equal(buildWorkspaceHash('social', 'integration'), '#/social/integration');
assert.equal(buildWorkspaceHash('social', 'tokens'), '#/social');
assert.equal(buildWorkspaceHash('nope', 'overview'), '');
assert.deepEqual(parseWorkspaceHash('#/tavily/tokens/3'), {service: 'tavily', tab: 'tokens', detail: {kind: 'token', id: 3}});
assert.deepEqual(parseWorkspaceHash('#/firecrawl/keys/11'), {service: 'firecrawl', tab: 'keys', detail: {kind: 'key', id: 11}});
assert.deepEqual(parseWorkspaceHash('#/tavily/tokens/0'), {service: 'tavily', tab: 'tokens'}, 'zero id ignored');
assert.deepEqual(parseWorkspaceHash('#/tavily/overview/3'), {service: 'tavily', tab: 'overview'}, 'detail only on tokens/keys tabs');
assert.equal(buildWorkspaceHash('tavily', 'tokens', {id: 3}), '#/tavily/tokens/3');
assert.equal(buildWorkspaceHash('firecrawl', 'keys', {id: 11}), '#/firecrawl/keys/11');
assert.equal(buildWorkspaceHash('tavily', 'tokens', {id: 0}), '#/tavily/tokens');
assert.equal(buildWorkspaceHash('social', 'integration', {id: 3}), '#/social/integration');
assert.deepEqual(getWorkspaceTabNames('tavily'), ['overview', 'tokens', 'keys']);
assert.deepEqual(getWorkspaceTabNames('social'), ['overview', 'integration']);
assert.deepEqual(getWorkspaceTabNames('overview'), ['overview']);

delete WORKSPACE_META.exa;  // 生产默认 EXA_ENABLED=false 时的状态
assert.equal(parseWorkspaceHash('#/exa'), null, 'disabled service is not a valid deep link');
assert.equal(buildWorkspaceHash('exa', 'overview'), '');
""")

    def test_workspace_detail_hash_opens_and_closes_drawer(self) -> None:
        self.run_console(r"""
let drawerOpen = true;
globalThis.isShellVisible = id => id === 'detail-drawer' && drawerOpen;
detailShell = {dataset: {kind: 'token', resourceId: '3'}};
window.location.hash = '#/tavily/tokens';
const closed = [];
globalThis.closeDetailDrawer = options => { closed.push(options); drawerOpen = false; };
calls.length = 0;
applyHash('#/tavily/tokens');
assert.deepEqual(closed, [{preserveHash: true}], 'back to plain tab closes resource drawer');
assert.deepEqual(calls, [], 'no detail opened for plain tab');
drawerOpen = false;
calls.length = 0;
applyHash('#/tavily/tokens/3');
assert.deepEqual(calls, [['openWorkspaceDetail', 'token', 'tavily', 3]]);
calls.length = 0;
window.location.hash = '#/tavily/tokens/3';
applyInitialLogsHash();
assert.deepEqual(calls, [['openWorkspaceDetail', 'token', 'tavily', 3]]);
""")

    def test_resource_hash_sync_and_clear(self) -> None:
        self.run_console(r"""
window.location.hash = '#/tavily/tokens';
historyCalls.length = 0;
syncResourceHash('tavily', 'token', 3);
assert.deepEqual(historyCalls, [['push', '#/tavily/tokens/3']]);
assert.equal(window.location.hash, '#/tavily/tokens/3');
syncResourceHash('tavily', 'token', 3);
assert.equal(historyCalls.length, 1, 'same resource hash is a no-op');
syncResourceHash('tavily', 'token', 4);
assert.deepEqual(historyCalls.at(-1), ['replace', '#/tavily/tokens/4'], 'switching resource replaces detail entry');
historyCalls.length = 0;
clearResourceHash();
assert.deepEqual(historyCalls, [['replace', '#/tavily/tokens']]);
assert.equal(window.location.hash, '#/tavily/tokens');
clearResourceHash();
assert.equal(historyCalls.length, 1, 'plain tab hash is untouched');
syncResourceHash('mysearch', 'token', 3);
assert.equal(historyCalls.length, 1, 'non-workspace service ignored');
ensureResourceWorkspace('firecrawl', 'keys');
assert.equal(activeService, 'firecrawl');
assert.equal(getActiveWorkspaceTab('firecrawl'), 'keys');
""", functions=(*FUNCTIONS, "syncResourceHash", "clearResourceHash", "ensureResourceWorkspace"))

    def test_parse_quickstart_hash(self) -> None:
        self.run_console(r"""
assert.equal(parseQuickstartHash('#/install'), 'install');
assert.equal(parseQuickstartHash('#/tokens'), 'tokens');
assert.equal(parseQuickstartHash('#/config'), 'config');
assert.equal(parseQuickstartHash('#/bogus'), '');
assert.equal(parseQuickstartHash(''), '');
assert.equal(parseQuickstartHash('#/install/extra'), 'install');
assert.equal(parseQuickstartHash('#/tokens/3'), 'tokens');
assert.deepEqual(parseQuickstartDetailHash('#/tokens/3'), {tab: 'tokens', detail: {kind: 'token', id: 3}});
assert.equal(parseQuickstartDetailHash('#/tokens'), null);
assert.equal(parseQuickstartDetailHash('#/tokens/0'), null);
assert.equal(parseQuickstartDetailHash('#/install/3'), null);
assert.equal(buildQuickstartHash('tokens', {id: 3}), '#/tokens/3');
assert.equal(buildQuickstartHash('tokens'), '#/tokens');
assert.equal(buildQuickstartHash('install', {id: 3}), '#/install');
""")

    def test_mysearch_token_detail_hash_flow(self) -> None:
        self.run_console(r"""
PAGE_KIND = 'mysearch';
globalThis.isShellVisible = () => false;
window.location.hash = '#/tokens';
historyCalls.length = 0;
syncResourceHash('mysearch', 'token', 3);
assert.deepEqual(historyCalls, [['push', '#/tokens/3']]);
syncResourceHash('mysearch', 'token', 3);
assert.equal(historyCalls.length, 1, 'same quickstart detail hash is a no-op');
syncResourceHash('mysearch', 'token', 4);
assert.deepEqual(historyCalls.at(-1), ['replace', '#/tokens/4']);
historyCalls.length = 0;
clearResourceHash();
assert.deepEqual(historyCalls, [['replace', '#/tokens']]);
assert.equal(window.location.hash, '#/tokens');
syncResourceHash('tavily', 'token', 3);
assert.equal(historyCalls.length, 1, 'non-mysearch service ignored on mysearch page');
activeQuickstartTab = 'config';
calls.length = 0;
ensureResourceWorkspace('mysearch', 'tokens');
assert.deepEqual(calls, [['setQuickstartTab', 'tokens', false]]);
assert.equal(activeQuickstartTab, 'tokens');
window.location.hash = '#/tokens/3';
calls.length = 0;
applyHash('#/tokens/3');
assert.deepEqual(calls, [['setQuickstartTab', 'tokens', false], ['openWorkspaceDetail', 'token', 'mysearch', 3]]);
calls.length = 0;
applyInitialLogsHash();
assert.deepEqual(calls, [['openWorkspaceDetail', 'token', 'mysearch', 3]]);
""", functions=(*FUNCTIONS, "syncResourceHash", "clearResourceHash", "ensureResourceWorkspace"))

    def test_parse_and_build_logs_hash(self) -> None:
        self.run_console(r"""
globalThis.USAGE_LOGS_HOURS_OPTIONS = [1, 24, 168, 720];
globalThis.USAGE_LOGS_SERVICE_VALUES = ['all', 'tavily', 'firecrawl', 'exa', 'social', 'mysearch'];
globalThis.USAGE_LOGS_PAGE_SIZE = 50;
globalThis.USAGE_LOGS_PAGE_SIZE_OPTIONS = [50, 100];
globalThis.USAGE_LOGS_MIN_MS_OPTIONS = [0, 500, 1000, 3000, 10000];
globalThis.usageLogsState = {hours: 720, service: 'tavily', result: 'failed', q: 'rate_limited', sort: 'slowest', page: 3, tokenId: 7, endpoint: '/api/search'};
assert.deepEqual(parseLogsHash('#/logs'), {});
assert.deepEqual(parseLogsHash('#/logs?hours=720&service=tavily&result=failed&q=rate_limited&sort=slowest&page=3&token_id=7&endpoint=%2Fapi%2Fsearch'), {
  hours: 720, service: 'tavily', result: 'failed', q: 'rate_limited', sort: 'slowest', page: 3, tokenId: 7, endpoint: '/api/search',
});
assert.deepEqual(parseLogsHash('#/logs?hours=48&service=nope&result=all&sort=newest&page=1&token_id=abc&q=%20'), {});
assert.deepEqual(parseLogsHash('#/logs?hours=1&service=mysearch&result=success'), {hours: 1, service: 'mysearch', result: 'success'});
assert.deepEqual(parseLogsHash('#/logs?result=failed&reason=rate_limited'), {result: 'failed', reason: 'rate_limited'});
assert.deepEqual(parseLogsHash('#/logs?reason=%20'), {});
assert.deepEqual(parseLogsHash('#/logs?page_size=100'), {pageSize: 100});
assert.deepEqual(parseLogsHash('#/logs?page_size=500'), {});
assert.deepEqual(parseLogsHash('#/logs?sort=oldest'), {sort: 'oldest'});
assert.deepEqual(parseLogsHash('#/logs?sort=failed'), {sort: 'failed'});
assert.deepEqual(parseLogsHash('#/logs?sort=weird'), {});
assert.deepEqual(parseLogsHash('#/logs?date=2026-12-28'), {date: '2026-12-28'});
assert.deepEqual(parseLogsHash('#/logs?date=2026-12-20&date_to=2026-12-22'), {date: '2026-12-20', dateTo: '2026-12-22'});
assert.deepEqual(parseLogsHash('#/logs?date=2026-12-22&date_to=2026-12-20'), {date: '2026-12-22'});
assert.deepEqual(parseLogsHash('#/logs?date_to=2026-12-22'), {});
assert.deepEqual(parseLogsHash('#/logs?date=2026-12-20&date_to=bad'), {date: '2026-12-20'});
assert.deepEqual(parseLogsHash('#/logs?key_id=11&token_id=7'), {keyId: 11, tokenId: 7});
assert.deepEqual(parseLogsHash('#/logs?key_id=abc'), {});
assert.deepEqual(parseLogsHash('#/logs?key_id=0'), {});
assert.deepEqual(parseLogsHash('#/logs?date=2026-12-28&endpoint=%2Fapi%2Fsearch'), {date: '2026-12-28', endpoint: '/api/search'});
assert.deepEqual(parseLogsHash('#/logs?date=2026-13-40'), {});
assert.deepEqual(parseLogsHash('#/logs?date=2026-02-31'), {});
assert.deepEqual(parseLogsHash('#/logs?date=not-a-date'), {});
assert.deepEqual(parseLogsHash('#/logs?hour=2026-12-29T14'), {hour: '2026-12-29T14'});
assert.deepEqual(parseLogsHash('#/logs?hour=2026-12-29T14&date=2026-12-28'), {hour: '2026-12-29T14'});
assert.deepEqual(parseLogsHash('#/logs?hour=2026-12-29T25'), {});
assert.deepEqual(parseLogsHash('#/logs?hour=2026-02-31T10'), {});
assert.deepEqual(parseLogsHash('#/logs?hour=bad'), {});
assert.deepEqual(parseLogsHash('#/logs?month=2026-12'), {month: '2026-12'});
assert.deepEqual(parseLogsHash('#/logs?month=2026-12&date=2026-12-28'), {date: '2026-12-28'});
assert.deepEqual(parseLogsHash('#/logs?month=2026-12&hour=2026-12-29T14'), {hour: '2026-12-29T14'});
assert.deepEqual(parseLogsHash('#/logs?month=2026-13'), {});
assert.deepEqual(parseLogsHash('#/logs?month=2026-1'), {});
assert.deepEqual(parseLogsHash('#/logs?min_ms=1000'), {minMs: 1000});
assert.deepEqual(parseLogsHash('#/logs?min_ms=1000&result=failed'), {minMs: 1000, result: 'failed'});
assert.deepEqual(parseLogsHash('#/logs?min_ms=123'), {});
assert.deepEqual(parseLogsHash('#/logs?min_ms=0'), {});
assert.deepEqual(parseLogsHash('#/logs?min_ms=abc'), {});
assert.equal(parseLogsHash('#/tavily'), null);
assert.equal(parseLogsHash('#/logs/extra'), null);
assert.equal(parseLogsHash(''), null);
assert.equal(buildLogsHash(), '#/logs?hours=720&service=tavily&result=failed&q=rate_limited&sort=slowest&page=3&token_id=7&endpoint=%2Fapi%2Fsearch');
globalThis.globalThis.usageLogsState = {hours: 168, service: 'all', result: 'all', q: '', sort: 'newest', page: 1, tokenId: null, endpoint: ''};
assert.equal(buildLogsHash(), '#/logs?hours=168&service=all&result=all');
globalThis.usageLogsState = {hours: 168, service: 'all', result: 'failed', reason: 'rate_limited', q: '', sort: 'newest', page: 1, tokenId: null, endpoint: ''};
assert.equal(buildLogsHash(), '#/logs?hours=168&service=all&result=failed&reason=rate_limited');
globalThis.usageLogsState = {hours: 168, service: 'all', result: 'all', q: '', sort: 'newest', page: 1, tokenId: null, endpoint: '', month: '2026-12'};
assert.equal(buildLogsHash(), '#/logs?hours=168&service=all&result=all&month=2026-12');
globalThis.usageLogsState = {hours: 168, service: 'all', result: 'all', q: '', sort: 'newest', page: 1, tokenId: null, endpoint: '', date: '2026-12-20', dateTo: '2026-12-22'};
assert.equal(buildLogsHash(), '#/logs?hours=168&service=all&result=all&date=2026-12-20&date_to=2026-12-22');
globalThis.usageLogsState = {hours: 168, service: 'all', result: 'all', q: '', sort: 'newest', page: 1, pageSize: 100, tokenId: null, endpoint: ''};
assert.equal(buildLogsHash(), '#/logs?hours=168&service=all&result=all&page_size=100');
globalThis.usageLogsState = {hours: 168, service: 'all', result: 'all', q: '', sort: 'newest', page: 1, pageSize: 50, tokenId: null, endpoint: ''};
assert.equal(buildLogsHash(), '#/logs?hours=168&service=all&result=all');
globalThis.usageLogsState = {hours: 168, service: 'all', result: 'all', q: '', sort: 'newest', page: 1, pageSize: 50, tokenId: null, endpoint: '', date: '2026-12-28'};
assert.equal(buildLogsHash(), '#/logs?hours=168&service=all&result=all&date=2026-12-28');
globalThis.usageLogsState = {hours: 168, service: 'all', result: 'all', q: '', sort: 'newest', page: 1, pageSize: 50, tokenId: null, keyId: 11, endpoint: '', date: ''};
assert.equal(buildLogsHash(), '#/logs?hours=168&service=all&result=all&key_id=11');
globalThis.usageLogsState = {hours: 168, service: 'all', result: 'all', q: '', sort: 'newest', page: 1, pageSize: 50, tokenId: null, endpoint: '', date: '', hour: '2026-12-29T14'};
assert.equal(buildLogsHash(), '#/logs?hours=168&service=all&result=all&hour=2026-12-29T14');
globalThis.usageLogsState = {hours: 168, service: 'all', result: 'all', q: '', sort: 'newest', page: 1, pageSize: 50, tokenId: null, endpoint: '', date: '', hour: '', minMs: 1000};
assert.equal(buildLogsHash(), '#/logs?hours=168&service=all&result=all&min_ms=1000');
globalThis.usageLogsState = {hours: 168, service: 'all', result: 'all', q: '', sort: 'oldest', page: 1, pageSize: 50, tokenId: null, endpoint: ''};
assert.equal(buildLogsHash(), '#/logs?hours=168&service=all&result=all&sort=oldest');
globalThis.usageLogsState = {hours: 168, service: 'all', result: 'all', q: '', sort: 'failed', page: 1, pageSize: 50, tokenId: null, endpoint: ''};
assert.equal(buildLogsHash(), '#/logs?hours=168&service=all&result=all&sort=failed');
""")

    def test_sync_logs_hash_and_restore_page_hash(self) -> None:
        self.run_console(r"""
globalThis.USAGE_LOGS_HOURS_OPTIONS = [1, 24, 168, 720];
globalThis.USAGE_LOGS_SERVICE_VALUES = ['all', 'tavily', 'firecrawl', 'exa', 'social', 'mysearch'];
globalThis.USAGE_LOGS_PAGE_SIZE = 50;
globalThis.USAGE_LOGS_PAGE_SIZE_OPTIONS = [50, 100];
globalThis.USAGE_LOGS_MIN_MS_OPTIONS = [0, 500, 1000, 3000, 10000];
globalThis.usageLogsState = {hours: 168, service: 'all', result: 'failed', q: '', sort: 'newest', page: 2, tokenId: null, endpoint: ''};
globalThis.logsVisible = false;
globalThis.isShellVisible = id => id === 'usage-logs' && logsVisible;
activeService = 'tavily';
historyCalls.length = 0;
syncLogsHash();
assert.deepEqual(historyCalls, [], 'hidden overlay never writes a logs hash');
logsVisible = true;
window.location.hash = '#/tavily/keys';
syncLogsHash();
assert.deepEqual(historyCalls, [['push', '#/logs?hours=168&service=all&result=failed&page=2']], 'opening from a workspace pushes a history entry');
historyCalls.length = 0;
usageLogsState.hours = 24;
syncLogsHash();
assert.deepEqual(historyCalls, [['replace', '#/logs?hours=24&service=all&result=failed&page=2']], 'filter changes replace the logs hash');

historyCalls.length = 0;
window.location.hash = '#/logs?hours=168&service=all&result=failed&page=2';
restorePageHash();
assert.deepEqual(historyCalls, [['replace', '#/tavily']], 'closing restores the active workspace hash');
""")

    def test_apply_hash_routes_logs_links(self) -> None:
        self.run_console(r"""
globalThis.USAGE_LOGS_HOURS_OPTIONS = [1, 24, 168, 720];
globalThis.USAGE_LOGS_SERVICE_VALUES = ['all', 'tavily', 'firecrawl', 'exa', 'social', 'mysearch'];
globalThis.USAGE_LOGS_PAGE_SIZE = 50;
globalThis.USAGE_LOGS_PAGE_SIZE_OPTIONS = [50, 100];
globalThis.USAGE_LOGS_MIN_MS_OPTIONS = [0, 500, 1000, 3000, 10000];
globalThis.logsVisible = false;
globalThis.isShellVisible = id => id === 'usage-logs' && logsVisible;
globalThis.opened = [];
globalThis.closed = [];
globalThis.openUsageLogs = options => { opened.push(options); logsVisible = true; };
globalThis.closeUsageLogs = () => { closed.push(true); logsVisible = false; };
activeService = 'overview';
assert.equal(applyHash('#/logs?hours=24&service=tavily&result=failed&q=rate&page=2'), true);
assert.deepEqual(opened, [{hours: 24, service: 'tavily', result: 'failed', q: 'rate', page: 2}]);
assert.equal(closed.length, 0);
logsVisible = true;
applyHash('#/tavily/tokens');
assert.equal(closed.length, 1, 'navigating to a workspace hash closes the logs overlay');
assert.equal(activeService, 'tavily');

opened.length = 0;
window.location.hash = '#/logs?result=failed';
assert.equal(applyInitialLogsHash(), true);
assert.deepEqual(opened, [{result: 'failed'}]);
window.location.hash = '#/tavily';
assert.equal(applyInitialLogsHash(), false, 'workspace hash is not a logs link');

PAGE_KIND = 'mysearch';
opened.length = 0;
window.location.hash = '#/logs?service=tavily&result=failed';
assert.equal(applyInitialLogsHash(), true);
assert.deepEqual(opened, [{service: 'mysearch', result: 'failed'}], 'mysearch page forces the mysearch scope');
""")

    def test_apply_hash_routes_diagnostics_links(self) -> None:
        self.run_console(r"""
globalThis.USAGE_LOGS_HOURS_OPTIONS = [1, 24, 168, 720];
globalThis.USAGE_LOGS_SERVICE_VALUES = ['all', 'tavily', 'firecrawl', 'exa', 'social', 'mysearch'];
globalThis.USAGE_LOGS_PAGE_SIZE = 50;
globalThis.USAGE_LOGS_PAGE_SIZE_OPTIONS = [50, 100];
globalThis.USAGE_LOGS_MIN_MS_OPTIONS = [0, 500, 1000, 3000, 10000];
globalThis.logsVisible = false;
globalThis.diagnosticsVisible = false;
globalThis.isShellVisible = id => (id === 'usage-logs' && logsVisible) || (id === 'detail-drawer' && diagnosticsVisible);
globalThis.openedDiagnostics = [];
globalThis.closedDiagnostics = [];
globalThis.openRequestDiagnostics = options => { openedDiagnostics.push(options); diagnosticsVisible = true; };
globalThis.closeDetailDrawer = () => { closedDiagnostics.push(true); diagnosticsVisible = false; };
detailShell = {dataset: {kind: 'diagnostics'}};

assert.deepEqual(parseDiagnosticsHash('#/diagnostics?service=exa&hours=168&outcome=error&q=rate_limited&limit=50'), {
  service: 'exa', hours: 168, outcome: 'error', q: 'rate_limited', limit: 50,
});
assert.equal(applyHash('#/diagnostics?service=exa&hours=168&outcome=error&q=rate_limited'), true);
assert.deepEqual(openedDiagnostics, [{service: 'exa', hours: 168, outcome: 'error', q: 'rate_limited'}]);
assert.equal(closedDiagnostics.length, 0);

diagnosticsVisible = true;
applyHash('#/tavily/tokens');
assert.equal(closedDiagnostics.length, 1, 'navigating to a workspace hash closes the diagnostics drawer');
assert.equal(activeService, 'tavily');

diagnosticsVisible = false;
detailShell = null;
openedDiagnostics.length = 0;
window.location.hash = '#/diagnostics?service=firecrawl&hours=1';
assert.equal(applyInitialLogsHash(), true);
assert.deepEqual(openedDiagnostics, [{service: 'firecrawl', hours: 1}]);
window.location.hash = '#/tavily';
assert.equal(applyInitialLogsHash(), false, 'workspace hash is not a diagnostics link');
""")

    def test_sync_workspace_hash_pushes_or_replaces(self) -> None:
        self.run_console(r"""
activeService = 'tavily';
window.location.hash = '';
syncWorkspaceHash('tavily');
assert.deepEqual(historyCalls, [['replace', '#/tavily']], 'default uses replaceState');

historyCalls.length = 0;
syncWorkspaceHash('tavily');
assert.deepEqual(historyCalls, [], 'same hash is a no-op');

syncWorkspaceHash('firecrawl', {push: true});
assert.deepEqual(historyCalls, [['push', '#/firecrawl']]);
assert.equal(window.location.hash, '#/firecrawl');

activeService = 'firecrawl';
historyCalls.length = 0;
setWorkspaceTab('firecrawl', 'keys');
assert.equal(getActiveWorkspaceTab('firecrawl'), 'keys');
assert.deepEqual(historyCalls, [['replace', '#/firecrawl/keys']], 'tab switch replaces the hash');

historyCalls.length = 0;
setWorkspaceTab('tavily', 'tokens');
assert.deepEqual(historyCalls, [], 'inactive service tab change does not touch the hash');

PAGE_KIND = 'mysearch';
historyCalls.length = 0;
syncWorkspaceHash('tavily', {push: true});
assert.deepEqual(historyCalls, [], 'console hash sync is a no-op on mysearch page');
""")

    def test_apply_workspace_hash_drives_service_and_tab(self) -> None:
        self.run_console(r"""
activeService = 'overview';
window.location.hash = '#/tavily/tokens';
historyCalls.length = 0;
assert.equal(applyWorkspaceHash('#/tavily/tokens'), true);
assert.equal(activeService, 'tavily');
assert.equal(getActiveWorkspaceTab('tavily'), 'tokens', 'tab applied after service');
assert.deepEqual(historyCalls, [], 'hash-driven navigation never pushes history');

assert.equal(applyWorkspaceHash('#/tavily/keys'), true);
assert.equal(activeService, 'tavily');
assert.equal(getActiveWorkspaceTab('tavily'), 'keys');

window.location.hash = '#/social/integration';
historyCalls.length = 0;
assert.equal(applyWorkspaceHash('#/social/integration'), true);
assert.equal(activeService, 'social');
assert.equal(getActiveWorkspaceTab('social'), 'integration');
assert.deepEqual(historyCalls, [], 'same hash as URL means no replaceState');

assert.equal(applyWorkspaceHash('#/nope'), false);
assert.equal(activeService, 'social', 'invalid hash leaves state untouched');

PAGE_KIND = 'mysearch';
calls.length = 0;
assert.equal(applyWorkspaceHash('#/install'), true);
assert.deepEqual(calls, [['setQuickstartTab', 'install', false]]);
calls.length = 0;
assert.equal(applyWorkspaceHash('#/bogus'), false);
assert.deepEqual(calls, []);
""")

    def test_set_active_service_hash_side_effects(self) -> None:
        self.run_console(r"""
activeService = 'overview';
window.location.hash = '#/overview';
historyCalls.length = 0;
setActiveService('firecrawl');
assert.deepEqual(historyCalls, [['push', '#/firecrawl']], 'user navigation pushes history');

historyCalls.length = 0;
setActiveService('social', {fromHash: true});
assert.deepEqual(historyCalls, [], 'hash-driven navigation does not push');
assert.equal(activeService, 'social');
""")

    def test_copy_current_view_link_reports_success_and_failure(self) -> None:
        self.run_console(r"""
window.location.href = 'http://127.0.0.1:9874/#/tavily/tokens';
await copyCurrentViewLink();
assert.deepEqual(clipboard, ['http://127.0.0.1:9874/#/tavily/tokens']);
assert.equal(toasts.length, 1);
assert.equal(toasts[0].type, 'success');

clipboardError = new Error('denied');
await copyCurrentViewLink();
assert.equal(toasts.length, 2);
assert.ok(toasts[1].message.includes('denied'));
assert.equal(toasts[1].type, 'error');
""")

    def test_trend_chart_arrow_keys_move_between_bars(self) -> None:
        self.run_console(r"""
function makeColumn(index) {
  return {index, tabIndex: index === 0 ? 0 : -1, focused: false, focus() { this.focused = true; }};
}
const columns = [0, 1, 2, 3].map(makeColumn);
const chart = {querySelectorAll: selector => (selector === '.trend-col' ? columns : [])};
columns.forEach(column => { column.closest = selector => (selector === '.trend-chart' ? chart : null); });
let prevented = 0;
const press = (target, key) => handleTrendChartKey({key, target, preventDefault: () => { prevented += 1; }});

assert.equal(press(columns[0], 'ArrowRight'), true);
assert.equal(columns[1].focused, true, 'right moves to next bar');
assert.deepEqual(columns.map(column => column.tabIndex), [-1, 0, -1, -1], 'roving tabindex follows focus');
assert.equal(press(columns[1], 'End'), true);
assert.equal(columns[3].focused, true);
assert.equal(press(columns[3], 'ArrowRight'), true);
assert.equal(columns[0].focused, true, 'wraps from last to first');
assert.equal(press(columns[0], 'ArrowLeft'), true);
assert.equal(columns[3].focused, true, 'wraps from first to last');
assert.equal(press(columns[3], 'Home'), true);
assert.equal(columns[0].focused, true);
assert.equal(press(columns[0], 'a'), false, 'other keys are ignored');
assert.equal(press({closest: () => null}, 'ArrowRight'), false, 'outside chart is ignored');
assert.equal(prevented, 5);
let activated = 0;
columns[1].onclick = () => { activated += 1; };
assert.equal(press(columns[1], 'Enter'), true, 'Enter activates clickable bars');
assert.equal(press(columns[1], ' '), true, 'Space activates clickable bars');
assert.equal(activated, 2);
assert.equal(press(columns[0], 'Enter'), false, 'bars without a click handler ignore Enter');
assert.equal(prevented, 7);
""")

    def test_trend_render_uses_roving_tabindex_and_keyboard_handler(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertIn("tabindex=\"${index === 0 ? '0' : '-1'}\" role=\"img\"", source)
        self.assertIn('onkeydown="handleTrendChartKey(event)"', source)
        self.assertIn("onclick=\"openUsageLogs({ service: '${escapeHtml(logService)}', date: '${escapeHtml(item.stamp)}' })\"", source)
        self.assertIn("onclick=\"openUsageLogs({ service: '${escapeHtml(logService)}', hour: '${escapeHtml(item.hourKey)}' })\"", source)
        self.assertIn("const logService = service === 'overview' ? 'all' : service;", source)
        self.assertIn("initWorkspaceHash();", source)
        self.assertIn("window.addEventListener('popstate', () => {", source)
        self.assertIn("window.addEventListener('hashchange', () => {", source)


if __name__ == "__main__":
    unittest.main()
