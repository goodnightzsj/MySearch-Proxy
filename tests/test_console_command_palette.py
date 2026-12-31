"""命令面板（Cmd/Ctrl+K）行为与模板契约回归测试。"""

from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
CONSOLE = REPO_ROOT / "proxy/static/js/console.js"
TEMPLATES = REPO_ROOT / "proxy/templates"

HARNESS = r"""
const assert = require('node:assert/strict');
const window = {EXA_ENABLED: true, location: {href: ''}};
const overlayCalls = [];
const toasts = [];
const showToast = (message, type) => toasts.push({message, type});
function makeElement(id, {hidden = false} = {}) {
  const classes = new Set(hidden ? ['hidden'] : []);
  return {
    id, value: '', innerHTML: '', attributes: {}, textContent: '',
    classList: {
      add: (...names) => names.forEach(name => classes.add(name)),
      remove: (...names) => names.forEach(name => classes.delete(name)),
      contains: name => classes.has(name),
      toggle(name, force) { if (force) classes.add(name); else classes.delete(name); },
    },
    setAttribute(name, value) { this.attributes[name] = value; },
    removeAttribute(name) { delete this.attributes[name]; },
    querySelector: () => null,
  };
}
const elements = {
  dashboard: makeElement('dashboard'),
  'command-palette': makeElement('command-palette', {hidden: true}),
  'command-palette-input': makeElement('command-palette-input'),
  'command-palette-list': makeElement('command-palette-list'),
};
const document = {getElementById: id => elements[id] || null, querySelectorAll: () => []};
const rememberOverlayFocus = id => { overlayCalls.push(['remember', id]); };
const restoreOverlayFocus = id => { overlayCalls.push(['restore', id]); };
const syncOverlayState = () => { overlayCalls.push(['sync']); };
const focusOverlay = id => { overlayCalls.push(['focus', id]); };
const escapeHtml = value => String(value ?? '')
  .replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;').replaceAll("'", '&#39;');
const maskToken = token => (String(token || '').length > 12 ? `${String(token).slice(0, 5)}****${String(token).slice(-4)}` : '****');
const storage = new Map();
const localStorage = {
  getItem: key => (storage.has(key) ? storage.get(key) : null),
  setItem: (key, value) => storage.set(key, value),
};
const ACTIVE_SERVICE_KEY = 'workspace', STORAGE_KEY = 'password', LEGACY_STORAGE_KEY = 'old-password';
const PALETTE_RECENT_KEY = 'mysearch_proxy_palette_recent';
const PALETTE_RECENT_LIMIT = 5;
let PAGE_KIND = 'console';
let activeTheme = 'light';
let autoRefreshIntervalSeconds = 30;
let autoRefreshEnabled = false;
let usageTrendMode = 'daily';
const setUsageTrendMode = mode => { calls.push(['setUsageTrendMode', mode]); usageTrendMode = mode; };
let usageMixMode = 'service';
const setUsageMixMode = mode => { calls.push(['setUsageMixMode', mode]); usageMixMode = mode; };
const getThemePreferenceLabel = () => '浅色模式';
let latestServices = {};
let latestSocial = {};
let latestMySearch = {};
const calls = [];
const setActiveService = service => { calls.push(['setActiveService', service]); activeService = service; };
const setWorkspaceTab = (service, tab) => { calls.push(['setWorkspaceTab', service, tab]); };
const setQuickstartTab = tab => { calls.push(['setQuickstartTab', tab]); };
const openTokenDetail = (service, id) => { calls.push(['openTokenDetail', service, id]); };
const openKeyDetail = (service, id) => { calls.push(['openKeyDetail', service, id]); };
const openRequestDiagnostics = () => { calls.push(['openRequestDiagnostics']); };
const openAdminEvents = () => { calls.push(['openAdminEvents']); };
const openUsageLogs = options => { calls.push(['openUsageLogs', options]); };
const openSettingsModal = tab => { calls.push(['openSettingsModal', tab]); };
const openShortcutHelp = () => { calls.push(['openShortcutHelp']); };
const toggleTheme = () => { calls.push(['toggleTheme']); };
const forceRefreshConsole = () => { calls.push(['forceRefreshConsole']); return Promise.resolve(true); };
const toggleAutoRefresh = () => { calls.push(['toggleAutoRefresh']); };
const scrollToTop = () => { calls.push(['scrollToTop']); };
const copyCurrentViewLink = () => { calls.push(['copyCurrentViewLink']); return Promise.resolve(); };
const copyMySearchEnv = button => { calls.push(['copyMySearchEnv', button]); return Promise.resolve(); };
"""

FUNCTIONS = (
    "isShellVisible",
    "autoRefreshIntervalLabel",
    "getServiceDisplayLabel",
    "utcDateString",
    "utcMonthString",
    "getCommandPaletteItems",
    "getRecentPaletteIds",
    "rememberPaletteItem",
    "withRecentPaletteItems",
    "filterCommandPaletteItems",
    "renderCommandPalette",
    "openCommandPalette",
    "closeCommandPalette",
    "toggleCommandPalette",
    "onCommandPaletteInput",
    "moveCommandPaletteActive",
    "handleCommandPaletteKey",
    "runCommandPaletteItem",
)

SEED = r"""
activeService = 'tavily';
latestServices = {
  tavily: {
    tokens: [
      {id: 1, name: 'alpha', token: 'tvly-1234567890abcdef'},
      {id: 2, name: '', token: 'tvly-abcdefghijklmnop'},
    ],
    keys: [
      {id: 11, email: 'ops@example.com', key_masked: 'tvly-****abcd'},
      {id: 12, email: '', key_masked: 'tvly-****wxyz'},
    ],
  },
  firecrawl: {tokens: [], keys: []},
  exa: {tokens: [], keys: []},
};
latestMySearch = {tokens: [{id: 3, name: 'mcp', token: 'ms-1234567890abcdef'}]};
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleCommandPaletteTests(unittest.TestCase):
    def run_console(self, scenario: str, *, functions: tuple[str, ...] = FUNCTIONS) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        parts = [HARNESS, source[source.index("const SERVICE_META ="):source.index("let latestServices =")]]
        for name in dict.fromkeys(functions):
            match = re.search(rf"^(?:async )?function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            parts.append(source[start:end])
        parts.append("(async () => {\n" + SEED + scenario + "\n})().catch(error => { console.error(error); process.exitCode = 1; });")
        result = subprocess.run(["node"], input="\n".join(parts), text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_items_cover_workspaces_tabs_actions_and_tokens(self) -> None:
        self.run_console(r"""
const items = getCommandPaletteItems();
const ids = items.map(item => item.id);
for (const expected of [
  'workspace-overview', 'workspace-tavily', 'workspace-exa', 'workspace-firecrawl', 'workspace-social',
  'tab-tavily-overview', 'tab-tavily-tokens', 'tab-tavily-keys',
  'action-refresh', 'action-auto-refresh', 'action-trend-mode', 'action-mix-mode', 'action-theme', 'action-scroll-top', 'action-diagnostics', 'action-admin-events', 'action-usage-logs', 'action-usage-logs-failed', 'action-usage-logs-failed-first', 'action-usage-logs-month-failed', 'action-settings', 'action-copy-link', 'action-mysearch',
  'action-settings-tavily', 'action-settings-social', 'action-shortcuts',
  'token-tavily-1', 'token-tavily-2', 'token-mysearch-3',
  'key-tavily-11', 'key-tavily-12',
]) {
  assert.ok(ids.includes(expected), `missing ${expected}`);
}
assert.ok(!ids.some(id => id.startsWith('tab-social-')), 'social tabs only when social is active');
assert.equal(ids.filter(id => id.startsWith('workspace-')).length, 5, 'one workspace item per WORKSPACE_META entry');
assert.ok(!items.some(item => item.id === 'action-console' || item.id === 'action-copy-env'), 'mysearch-only actions stay off console');

const byId = Object.fromEntries(items.map(item => [item.id, item]));
assert.equal(byId['workspace-firecrawl'].hint, '抽取与 credits');
assert.ok(byId['token-tavily-1'].label.includes('alpha') && byId['token-tavily-1'].label.includes('Tavily'));
assert.ok(byId['token-tavily-2'].label.includes('tvly-****mnop'), 'unnamed token falls back to masked value');
assert.ok(byId['key-tavily-11'].label.includes('ops@example.com') && byId['key-tavily-11'].label.includes('Tavily'));
assert.ok(byId['key-tavily-12'].label.includes('tvly-****wxyz'), 'email-less key falls back to masked key');
assert.ok(byId['action-theme'].hint.includes('浅色模式'));

calls.length = 0;
byId['action-admin-events'].run();
assert.deepEqual(calls, [['openAdminEvents']]);
calls.length = 0;
byId['workspace-firecrawl'].run();
assert.deepEqual(calls, [['setActiveService', 'firecrawl']]);
calls.length = 0;
byId['tab-tavily-keys'].run();
assert.deepEqual(calls, [['setActiveService', 'tavily'], ['setWorkspaceTab', 'tavily', 'keys']]);
calls.length = 0;
byId['token-mysearch-3'].run();
assert.deepEqual(calls, [['openTokenDetail', 'mysearch', 3]]);
calls.length = 0;
byId['key-tavily-11'].run();
assert.deepEqual(calls, [['openKeyDetail', 'tavily', 11]]);
calls.length = 0;
byId['action-copy-link'].run();
assert.deepEqual(calls, [['copyCurrentViewLink']]);
calls.length = 0;
byId['action-settings'].run();
assert.deepEqual(calls, [['openSettingsModal', undefined]]);
calls.length = 0;
byId['action-settings-tavily'].run();
assert.deepEqual(calls, [['openSettingsModal', 'tavily']]);
calls.length = 0;
byId['action-settings-social'].run();
assert.deepEqual(calls, [['openSettingsModal', 'social']]);
calls.length = 0;
byId['action-shortcuts'].run();
assert.deepEqual(calls, [['openShortcutHelp']]);
assert.equal(byId['action-auto-refresh'].label, '开启自动刷新（每 30 秒）');
calls.length = 0;
byId['action-auto-refresh'].run();
assert.deepEqual(calls, [['toggleAutoRefresh']]);
autoRefreshEnabled = true;
const autoItem = getCommandPaletteItems().find(item => item.id === 'action-auto-refresh');
assert.equal(autoItem.label, '关闭自动刷新');
assert.ok(autoItem.hint.includes('每 30 秒'));
autoRefreshEnabled = false;
autoRefreshIntervalSeconds = 60;
assert.equal(getCommandPaletteItems().find(item => item.id === 'action-auto-refresh').label, '开启自动刷新（每 1 分钟）');
autoRefreshIntervalSeconds = 30;
assert.equal(byId['action-trend-mode'].label, '切换用量趋势为 24 小时');
calls.length = 0;
byId['action-trend-mode'].run();
assert.deepEqual(calls, [['setUsageTrendMode', 'hourly']]);
assert.equal(usageTrendMode, 'hourly');
const trendItem = getCommandPaletteItems().find(item => item.id === 'action-trend-mode');
assert.equal(trendItem.label, '切换用量趋势为按日');
assert.ok(trendItem.hint.includes('7 / 14 / 30 天'));
calls.length = 0;
trendItem.run();
assert.deepEqual(calls, [['setUsageTrendMode', 'daily']]);
usageTrendMode = 'daily';
assert.equal(byId['action-mix-mode'].label, '切换调用构成为按端点');
assert.ok(byId['action-mix-mode'].hint.includes('当前：按服务'));
calls.length = 0;
byId['action-mix-mode'].run();
assert.deepEqual(calls, [['setUsageMixMode', 'endpoint']]);
assert.equal(usageMixMode, 'endpoint');
const mixItem1 = getCommandPaletteItems().find(item => item.id === 'action-mix-mode');
assert.equal(mixItem1.label, '切换调用构成为按 Token');
assert.ok(mixItem1.hint.includes('当前：按端点'));
calls.length = 0;
mixItem1.run();
assert.deepEqual(calls, [['setUsageMixMode', 'token']]);
const mixItem2 = getCommandPaletteItems().find(item => item.id === 'action-mix-mode');
assert.equal(mixItem2.label, '切换调用构成为按 Key');
assert.ok(mixItem2.hint.includes('当前：按 Token'));
calls.length = 0;
mixItem2.run();
assert.deepEqual(calls, [['setUsageMixMode', 'key']]);
const mixItem3 = getCommandPaletteItems().find(item => item.id === 'action-mix-mode');
assert.equal(mixItem3.label, '切换调用构成为按服务');
assert.ok(mixItem3.hint.includes('当前：按 Key'));
calls.length = 0;
mixItem3.run();
assert.deepEqual(calls, [['setUsageMixMode', 'service']]);
usageMixMode = 'service';
calls.length = 0;
byId['action-scroll-top'].run();
assert.deepEqual(calls, [['scrollToTop']]);
calls.length = 0;
byId['action-usage-logs'].run();
assert.deepEqual(calls, [['openUsageLogs', undefined]]);
calls.length = 0;
byId['action-usage-logs-failed'].run();
assert.deepEqual(calls, [['openUsageLogs', {result: 'failed'}]]);
const todayUtc = new Date().toISOString().slice(0, 10);
const yesterdayUtc = new Date(Date.now() - 86400000).toISOString().slice(0, 10);
assert.ok(ids.includes('action-usage-logs-today') && ids.includes('action-usage-logs-yesterday'), 'date log commands exist');
assert.equal(byId['action-usage-logs-today'].hint, `UTC ${todayUtc}`);
assert.equal(byId['action-usage-logs-yesterday'].hint, `UTC ${yesterdayUtc}`);
calls.length = 0;
byId['action-usage-logs-today'].run();
assert.deepEqual(calls, [['openUsageLogs', {date: todayUtc}]]);
calls.length = 0;
byId['action-usage-logs-yesterday'].run();
assert.deepEqual(calls, [['openUsageLogs', {date: yesterdayUtc}]]);
assert.ok(ids.includes('action-usage-logs-slow') && ids.includes('action-usage-logs-today-failed'), 'slow and today-failed log commands exist');
assert.equal(byId['action-usage-logs-slow'].hint, '按耗时从慢到快');
assert.equal(byId['action-usage-logs-today-failed'].hint, `UTC ${todayUtc}`);
calls.length = 0;
byId['action-usage-logs-slow'].run();
assert.deepEqual(calls, [['openUsageLogs', {sort: 'slowest'}]]);
calls.length = 0;
byId['action-usage-logs-today-failed'].run();
assert.deepEqual(calls, [['openUsageLogs', {date: todayUtc, result: 'failed'}]]);
const monthUtc = new Date().toISOString().slice(0, 7);
assert.ok(ids.includes('action-usage-logs-failed-first') && ids.includes('action-usage-logs-month-failed'), 'failed-first and month-failed log commands exist');
assert.equal(byId['action-usage-logs-failed-first'].hint, '失败记录在前，组内最新在前');
assert.equal(byId['action-usage-logs-month-failed'].hint, `UTC ${monthUtc}`);
calls.length = 0;
byId['action-usage-logs-failed-first'].run();
assert.deepEqual(calls, [['openUsageLogs', {sort: 'failed'}]]);
calls.length = 0;
byId['action-usage-logs-month-failed'].run();
assert.deepEqual(calls, [['openUsageLogs', {month: monthUtc, result: 'failed'}]]);
byId['action-mysearch'].run();
assert.equal(window.location.href, '/mysearch');

// Social 激活时出现 Social 分区，且不再出现 provider 分区。
activeService = 'social';
const socialIds = getCommandPaletteItems().map(item => item.id);
assert.ok(socialIds.includes('tab-social-overview') && socialIds.includes('tab-social-integration'));
assert.ok(!socialIds.some(id => id.startsWith('tab-tavily-')));
const socialTab = getCommandPaletteItems().find(item => item.id === 'tab-social-integration');
calls.length = 0;
socialTab.run();
assert.deepEqual(calls, [['setActiveService', 'social'], ['setWorkspaceTab', 'social', 'integration']]);

// 总览没有分区标签。
activeService = 'overview';
assert.ok(!getCommandPaletteItems().some(item => item.group === '当前分区'));

// MySearch 接入台页：分区 + 动作 + 本页 Token，不含工作台。
PAGE_KIND = 'mysearch';
activeService = 'tavily';
const mysearchItems = getCommandPaletteItems();
const mysearchIds = mysearchItems.map(item => item.id);
assert.deepEqual(mysearchIds.slice(0, 3), ['quickstart-config', 'quickstart-install', 'quickstart-tokens']);
assert.ok(mysearchIds.includes('action-console') && mysearchIds.includes('action-copy-env'));
assert.ok(mysearchIds.includes('action-scroll-top'), 'back-to-top action is available on mysearch too');
assert.ok(mysearchIds.includes('action-usage-logs'), 'usage logs action is available on mysearch too');
assert.ok(mysearchIds.includes('action-usage-logs-failed'), 'failed logs action is available on mysearch too');
assert.ok(!mysearchIds.includes('action-mix-mode'), 'mix dimension toggle is console-only');
assert.ok(!mysearchIds.some(id => id.startsWith('workspace-')), 'workspace switches stay console-only');
assert.ok(mysearchIds.includes('token-mysearch-3'), 'mysearch tokens are searchable from the palette');
calls.length = 0;
mysearchItems.find(item => item.id === 'quickstart-install').run();
assert.deepEqual(calls, [['setQuickstartTab', 'install']]);
mysearchItems.find(item => item.id === 'action-copy-env').run();
assert.deepEqual(calls[1], ['copyMySearchEnv', null]);
mysearchItems.find(item => item.id === 'token-mysearch-3').run();
assert.deepEqual(calls[2], ['openTokenDetail', 'mysearch', 3]);
mysearchItems.find(item => item.id === 'action-console').run();
assert.equal(window.location.href, '/');
""")

    def test_recent_commands_float_to_top_when_query_empty(self) -> None:
        self.run_console(r"""
const items = getCommandPaletteItems();
const base = filterCommandPaletteItems(items, '');
assert.equal(base[0].group, '工作台', 'no recents initially');
assert.deepEqual(getRecentPaletteIds(), []);

rememberPaletteItem('action-theme');
rememberPaletteItem('workspace-tavily');
rememberPaletteItem('action-theme');
assert.deepEqual(getRecentPaletteIds(), ['action-theme', 'workspace-tavily'], 'dedup + most recent first');
const reordered = filterCommandPaletteItems(items, '');
assert.equal(reordered[0].id, 'action-theme');
assert.equal(reordered[0].group, '最近使用');
assert.equal(reordered[1].id, 'workspace-tavily');
assert.equal(reordered[1].group, '最近使用');
assert.equal(reordered.length, items.length, 'no duplicates introduced');
assert.equal(new Set(reordered.map(item => item.id)).size, items.length);
assert.equal(reordered.find(item => item.id === 'action-theme').run, items.find(item => item.id === 'action-theme').run, 'run handler preserved');
assert.equal(reordered[2].group, items.find(item => item.id === reordered[2].id).group, 'other groups untouched');

const filtered = filterCommandPaletteItems(items, 'theme');
assert.equal(filtered.length, 1);
assert.equal(filtered[0].group, '动作', 'non-empty query keeps original groups');

for (const id of ['action-refresh', 'action-theme', 'action-diagnostics', 'action-settings', 'action-shortcuts', 'action-mysearch']) {
  rememberPaletteItem(id);
}
assert.deepEqual(getRecentPaletteIds(), ['action-mysearch', 'action-shortcuts', 'action-settings', 'action-diagnostics', 'action-theme'], 'capped at 5, oldest evicted');

localStorage.setItem(PALETTE_RECENT_KEY, JSON.stringify(['token-gone-999']));
assert.equal(filterCommandPaletteItems(items, '')[0].group, '工作台', 'stale ids skipped');
localStorage.setItem(PALETTE_RECENT_KEY, 'not-json');
assert.deepEqual(getRecentPaletteIds(), [], 'corrupt storage tolerated');

openCommandPalette();
onCommandPaletteInput('切换主题');
runCommandPaletteItem(0);
assert.deepEqual(getRecentPaletteIds(), ['action-theme'], 'running an item remembers it');
""")

    def test_filtering_matches_label_hint_group_and_keywords(self) -> None:
        self.run_console(r"""
const items = getCommandPaletteItems();
assert.equal(filterCommandPaletteItems(items, '').length, items.length);
assert.equal(filterCommandPaletteItems(items, '   ').length, items.length);
assert.equal(filterCommandPaletteItems(items, 'TAVILY')[0].id, 'workspace-tavily');
assert.ok(filterCommandPaletteItems(items, '刷新').some(item => item.id === 'action-refresh'));
assert.ok(filterCommandPaletteItems(items, 'REFRESH').some(item => item.id === 'action-refresh'), 'english keyword');
assert.deepEqual(filterCommandPaletteItems(items, 'alpha').map(item => item.id), ['token-tavily-1']);
assert.deepEqual(filterCommandPaletteItems(items, 'ops@example').map(item => item.id), ['key-tavily-11']);
assert.deepEqual(filterCommandPaletteItems(items, 'wxyz').map(item => item.id), ['key-tavily-12'], 'masked key text is searchable');
assert.ok(filterCommandPaletteItems(items, '快捷键').some(item => item.id === 'action-shortcuts'));
assert.ok(filterCommandPaletteItems(items, 'tavily 设置').some(item => item.id === 'action-settings-tavily'));
assert.deepEqual(filterCommandPaletteItems(items, 'social').map(item => item.id).slice(0, 1), ['workspace-social']);
assert.equal(filterCommandPaletteItems(items, 'zzz-no-match').length, 0);
""")

    def test_render_caps_results_marks_active_option_and_handles_empty(self) -> None:
        self.run_console(r"""
openCommandPalette();
const list = elements['command-palette-list'];
const input = elements['command-palette-input'];
assert.equal((list.innerHTML.match(/role="option"/g) || []).length, 12, 'visible list capped at 12');
assert.equal((list.innerHTML.match(/aria-selected="true"/g) || []).length, 1, 'single active option');
assert.ok(list.innerHTML.includes('class="command-option is-active"'));
assert.ok(list.innerHTML.includes('id="command-option-0"'));
assert.equal(input.attributes['aria-activedescendant'], 'command-option-0');

moveCommandPaletteActive(-1);
assert.equal(input.attributes['aria-activedescendant'], 'command-option-11', 'arrow up wraps to last');
assert.ok(list.innerHTML.includes('id="command-option-11"'));
moveCommandPaletteActive(1);
assert.equal(input.attributes['aria-activedescendant'], 'command-option-0', 'arrow down wraps back to first');

onCommandPaletteInput('alpha');
assert.equal((list.innerHTML.match(/role="option"/g) || []).length, 1);
assert.ok(list.innerHTML.includes('alpha · Tavily'));
assert.equal(input.attributes['aria-activedescendant'], 'command-option-0');

onCommandPaletteInput('zzz-no-match');
assert.equal(list.innerHTML, '<div class="command-empty">没有匹配的命令</div>');
assert.equal(input.attributes['aria-activedescendant'], undefined, 'no active descendant when empty');
""")

    def test_open_close_toggle_and_overlay_state(self) -> None:
        self.run_console(r"""
assert.equal(isShellVisible('command-palette'), false);
openCommandPalette();
assert.equal(isShellVisible('command-palette'), true);
assert.deepEqual(overlayCalls, [['remember', 'command-palette'], ['sync'], ['focus', 'command-palette']]);

overlayCalls.length = 0;
openCommandPalette();
assert.deepEqual(overlayCalls, [], 'already-open palette does not reopen');

closeCommandPalette();
assert.equal(isShellVisible('command-palette'), false);
assert.deepEqual(overlayCalls, [['sync'], ['restore', 'command-palette']]);

toggleCommandPalette();
assert.equal(isShellVisible('command-palette'), true);
toggleCommandPalette();
assert.equal(isShellVisible('command-palette'), false);

// 未登录（#dashboard 隐藏）时不打开命令面板。
elements.dashboard.classList.add('hidden');
openCommandPalette();
assert.equal(isShellVisible('command-palette'), false);

// 打开前焦点在 body 时，关闭后隐藏输入框仍持焦 → 回落到可见触发按钮。
elements.dashboard.classList.remove('hidden');
elements['command-palette'].contains = element => element === elements['command-palette-input'];
document.activeElement = elements['command-palette-input'];
let triggerFocused = false;
document.querySelector = () => ({focus: () => { triggerFocused = true; }});
openCommandPalette();
closeCommandPalette();
assert.equal(triggerFocused, true, 'focus falls back to the visible palette trigger');
""")

    def test_keyboard_navigation_runs_and_closes(self) -> None:
        self.run_console(r"""
let prevented = 0;
const key = name => ({key: name, preventDefault: () => { prevented += 1; }});

openCommandPalette();
onCommandPaletteInput('切换');
const input = elements['command-palette-input'];
input.value = '切换';
handleCommandPaletteKey(key('ArrowDown'));
assert.equal(prevented, 1);
assert.equal(input.attributes['aria-activedescendant'], 'command-option-1');
handleCommandPaletteKey(key('ArrowUp'));
assert.equal(input.attributes['aria-activedescendant'], 'command-option-0');
handleCommandPaletteKey(key('Enter'));
assert.equal(prevented, 3);
assert.equal(isShellVisible('command-palette'), false, 'enter closes the palette');
assert.deepEqual(calls, [['setActiveService', 'overview']], 'enter runs the active option');

calls.length = 0;
openCommandPalette();
onCommandPaletteInput('refresh');
input.value = 'refresh';
handleCommandPaletteKey(key('Enter'));
assert.equal(isShellVisible('command-palette'), false);
assert.deepEqual(calls, [['forceRefreshConsole']]);

openCommandPalette();
handleCommandPaletteKey(key('Escape'));
assert.equal(isShellVisible('command-palette'), false, 'escape closes the palette');
""")

    def test_run_reports_sync_and_async_failures_as_toasts(self) -> None:
        self.run_console(r"""
openCommandPalette();
commandPaletteVisible = [{run: () => { throw new Error('sync boom'); }}];
runCommandPaletteItem(0);
assert.equal(isShellVisible('command-palette'), false, 'closes before running');
assert.equal(toasts.length, 1);
assert.ok(toasts[0].message.includes('sync boom'));
assert.equal(toasts[0].type, 'error');

openCommandPalette();
commandPaletteVisible = [{run: () => Promise.reject(new Error('async boom'))}];
runCommandPaletteItem(0);
await new Promise(resolve => setTimeout(resolve, 0));
assert.equal(toasts.length, 2);
assert.ok(toasts[1].message.includes('async boom'));

openCommandPalette();
commandPaletteVisible = [];
runCommandPaletteItem(0);  // 越界索引是 no-op
assert.equal(toasts.length, 2);
""")

    def test_overlay_priority_and_shortcut_wiring(self) -> None:
        js = CONSOLE.read_text(encoding="utf-8")
        self.assertIn(
            "const OVERLAY_PRIORITY = ['command-palette', 'shortcut-help', 'app-dialog', 'usage-logs', 'detail-drawer', 'settings-modal'];",
            js,
        )
        self.assertIn("(event.metaKey || event.ctrlKey) && !event.altKey && (event.key === 'k' || event.key === 'K')", js)
        self.assertIn("if (isShellVisible('command-palette')) {\n    closeCommandPalette();", js)
        self.assertIn("node.textContent = isMacPlatform() ? '⌘K' : 'Ctrl K';", js)

    def test_templates_expose_palette_dialog_combobox_and_triggers(self) -> None:
        for name in ("console.html", "mysearch.html"):
            with self.subTest(page=name):
                html = (TEMPLATES / name).read_text(encoding="utf-8")
                self.assertIn('id="command-palette" class="command-palette-shell hidden"', html)
                self.assertIn('role="dialog" aria-modal="true" aria-label="命令面板"', html)
                self.assertIn('id="command-palette-input"', html)
                self.assertIn('role="combobox" aria-expanded="true" aria-controls="command-palette-list"', html)
                self.assertIn('aria-autocomplete="list" aria-label="搜索命令"', html)
                self.assertIn('data-overlay-autofocus="true" oninput="onCommandPaletteInput(this.value)" onkeydown="handleCommandPaletteKey(event)"', html)
                self.assertIn('id="command-palette-list" class="command-palette-list" role="listbox"', html)
                self.assertIn('onclick="openCommandPalette()"', html)
                self.assertIn('aria-keyshortcuts="Meta+K Control+K"', html)
                self.assertIn('aria-haspopup="dialog"', html)
        console = (TEMPLATES / "console.html").read_text(encoding="utf-8")
        self.assertIn('class="switcher-head-top"', console)
        self.assertIn('class="palette-trigger"', console)
        self.assertIn('class="palette-kbd"', console)
        mysearch = (TEMPLATES / "mysearch.html").read_text(encoding="utf-8")
        self.assertIn('class="user-btn palette-btn"', mysearch)


if __name__ == "__main__":
    unittest.main()
