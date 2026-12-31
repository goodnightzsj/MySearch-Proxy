"""控制台自动刷新（Live Status 开关 + 命令面板动作）回归测试。"""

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
const storage = new Map();
const localStorage = {
  getItem: key => (storage.has(key) ? storage.get(key) : null),
  setItem: (key, value) => storage.set(key, value),
};
const AUTO_REFRESH_KEY = 'mysearch_proxy_auto_refresh';
const AUTO_REFRESH_INTERVAL_KEY = 'mysearch_proxy_auto_refresh_interval';
const AUTO_REFRESH_INTERVAL_OPTIONS = [30, 60, 300];
let autoRefreshIntervalSeconds = 30;
let autoRefreshEnabled = false;
let autoRefreshTimerId = 0;
let autoRefreshInFlight = false;
const toasts = [];
const showToast = (message, type) => toasts.push({message, type});
let refreshCalls = 0;
const refreshResolvers = [];
const forceRefreshConsole = () => { refreshCalls += 1; return new Promise(resolve => refreshResolvers.push(resolve)); };
let dashboardVisible = true;
const extraShells = {};
const isShellVisible = id => (id === 'dashboard' ? dashboardVisible : Boolean(extraShells[id]));
const detailDrawer = { dataset: { kind: '' } };
const modalCalls = [];
const loadRequestDiagnostics = async service => { modalCalls.push(['diagnostics', service]); };
let diagnosticsService = 'mysearch';
const buttons = [];
function makeToggleButton() {
  const classes = new Set();
  const label = { textContent: '自动刷新' };
  const button = {
    attributes: {},
    setAttribute(name, value) { this.attributes[name] = value; },
    classList: {
      toggle(name, force) { if (force) classes.add(name); else classes.delete(name); },
      contains: name => classes.has(name),
    },
    querySelector: selector => (selector === '[data-auto-refresh-label]' ? label : null),
    label,
  };
  buttons.push(button);
  return button;
}
const document = {
  hidden: false,
  getElementById: id => (id === 'detail-drawer' ? detailDrawer : null),
  querySelectorAll: selector => (selector === '[data-auto-refresh-toggle]' ? buttons : []),
};
const intervals = [];
let nextTimerId = 0;
const window = {
  setInterval: (fn, ms) => {
    nextTimerId += 1;
    intervals.push({ id: nextTimerId, fn, ms, cleared: false });
    return nextTimerId;
  },
  clearInterval: (id) => {
    const item = intervals.find(entry => entry.id === id);
    if (item) item.cleared = true;
  },
};
const flush = () => new Promise(resolve => setImmediate(resolve));
"""

FUNCTIONS = (
    "autoRefreshIntervalLabel",
    "autoRefreshIntervalMs",
    "autoRefreshButtonHtml",
    "renderAutoRefreshButtons",
    "runAutoRefreshTick",
    "setAutoRefresh",
    "setAutoRefreshInterval",
    "toggleAutoRefresh",
)


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleAutoRefreshTests(unittest.TestCase):
    def run_console(self, scenario: str) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        functions = []
        for name in FUNCTIONS:
            match = re.search(rf"^function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            functions.append(source[start:end])
        script = HARNESS + "\n".join(functions) + "\n(async () => {\n" + scenario + "\n})().catch(error => { console.error(error); process.exitCode = 1; });"
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_button_markup_reflects_enabled_state(self) -> None:
        self.run_console(r"""
const off = autoRefreshButtonHtml();
assert.ok(off.includes('data-auto-refresh-toggle'));
assert.ok(off.includes('onclick="toggleAutoRefresh()"'));
assert.ok(off.includes('aria-pressed="false"'));
assert.ok(off.includes('>自动刷新</span>'));
assert.ok(!off.includes('is-active'));
autoRefreshEnabled = true;
const on = autoRefreshButtonHtml();
assert.ok(on.includes('aria-pressed="true"'));
assert.ok(on.includes('auto-refresh-toggle is-active'));
assert.ok(on.includes('>自动刷新中</span>'));
assert.ok(off.includes('data-auto-refresh-interval'));
assert.ok(off.includes('aria-label="自动刷新间隔"'));
assert.ok(off.includes('<option value="30" selected>30 秒</option>'));
assert.ok(off.includes('<option value="60">1 分钟</option>'));
assert.ok(off.includes('<option value="300">5 分钟</option>'));
assert.ok(off.includes('title="每 30 秒自动刷新一次；页面不可见时暂停"'));
autoRefreshIntervalSeconds = 60;
const custom = autoRefreshButtonHtml();
assert.ok(custom.includes('<option value="60" selected>1 分钟</option>'));
assert.ok(custom.includes('title="每 1 分钟自动刷新一次；页面不可见时暂停"'));
""")

    def test_interval_change_persists_restarts_timer_and_reports_toast(self) -> None:
        self.run_console(r"""
setAutoRefresh(true);
assert.equal(intervals.length, 1);
assert.equal(intervals[0].ms, 30000);
setAutoRefreshInterval('60');
assert.equal(autoRefreshIntervalSeconds, 60);
assert.equal(storage.get(AUTO_REFRESH_INTERVAL_KEY), '60');
assert.equal(intervals[0].cleared, true, 'old timer cleared');
assert.equal(intervals.length, 2);
assert.equal(intervals[1].ms, 60000, 'new timer uses selected interval');
assert.deepEqual(toasts[toasts.length - 1], {message: '自动刷新间隔已设为每 1 分钟', type: 'success'});
setAutoRefreshInterval('999');
assert.equal(autoRefreshIntervalSeconds, 60, 'unsupported interval ignored');
setAutoRefresh(false);
setAutoRefreshInterval('300');
assert.equal(intervals.length, 2, 'disabled auto-refresh does not start a timer');
assert.equal(autoRefreshIntervalLabel(), '5 分钟');
setAutoRefresh(true);
assert.equal(intervals[intervals.length - 1].ms, 300000);
""")

    def test_set_auto_refresh_persists_and_manages_single_timer(self) -> None:
        self.run_console(r"""
const first = makeToggleButton();
const second = makeToggleButton();
setAutoRefresh(true);
assert.equal(autoRefreshEnabled, true);
assert.equal(storage.get(AUTO_REFRESH_KEY), '1');
assert.equal(intervals.length, 1);
assert.equal(intervals[0].ms, 30000);
assert.equal(autoRefreshTimerId, 1);
for (const button of [first, second]) {
  assert.equal(button.attributes['aria-pressed'], 'true');
  assert.equal(button.classList.contains('is-active'), true);
  assert.equal(button.label.textContent, '自动刷新中');
}
setAutoRefresh(true);
assert.equal(intervals.length, 1, 'already-running timer is not duplicated');
setAutoRefresh(false);
assert.equal(autoRefreshEnabled, false);
assert.equal(storage.get(AUTO_REFRESH_KEY), '0');
assert.equal(intervals[0].cleared, true);
assert.equal(autoRefreshTimerId, 0);
for (const button of [first, second]) {
  assert.equal(button.attributes['aria-pressed'], 'false');
  assert.equal(button.classList.contains('is-active'), false);
  assert.equal(button.label.textContent, '自动刷新');
}
""")

    def test_toggle_flips_state_and_reports_toast(self) -> None:
        self.run_console(r"""
toggleAutoRefresh();
assert.equal(autoRefreshEnabled, true);
assert.equal(intervals.length, 1);
assert.deepEqual(toasts, [{message: '已开启自动刷新（每 30 秒）', type: 'success'}]);
toggleAutoRefresh();
assert.equal(autoRefreshEnabled, false);
assert.equal(intervals[0].cleared, true);
assert.deepEqual(toasts[1], {message: '已关闭自动刷新', type: 'success'});
""")

    def test_tick_refreshes_only_when_enabled_visible_and_idle(self) -> None:
        self.run_console(r"""
makeToggleButton();
setAutoRefresh(true);
const tick = intervals[0].fn;
tick();
assert.equal(refreshCalls, 1, 'enabled + visible triggers force refresh');
tick();
assert.equal(refreshCalls, 1, 'in-flight tick is skipped');
refreshResolvers.shift()(true);
await flush();
tick();
assert.equal(refreshCalls, 2, 'next tick runs after previous refresh settles');
refreshResolvers.shift()(true);
await flush();

document.hidden = true;
tick();
assert.equal(refreshCalls, 2, 'hidden document skips');
document.hidden = false;

dashboardVisible = false;
tick();
assert.equal(refreshCalls, 2, 'login screen skips');
dashboardVisible = true;

setAutoRefresh(false);
tick();
assert.equal(refreshCalls, 2, 'disabled skips');
""")

    def test_tick_refreshes_open_diagnostics_drawer(self) -> None:
        self.run_console(r"""
setAutoRefresh(true);
const tick = intervals[0].fn;
extraShells['detail-drawer'] = true;
detailDrawer.dataset.kind = 'diagnostics';
diagnosticsService = 'tavily';
tick();
refreshResolvers.shift()(true);
await flush();
assert.deepEqual(modalCalls, [['diagnostics', 'tavily']]);
modalCalls.length = 0;

detailDrawer.dataset.kind = 'token';
tick();
refreshResolvers.shift()(true);
await flush();
assert.deepEqual(modalCalls, [], 'non-diagnostics drawer is not refreshed');

extraShells['detail-drawer'] = false;
tick();
refreshResolvers.shift()(true);
await flush();
assert.deepEqual(modalCalls, [], 'closed drawer is not refreshed');
""")

    def test_markup_styles_and_init_wiring_present(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertEqual(source.count("${autoRefreshButtonHtml()}"), 4, "overview / provider / social / mysearch Live Status boxes")
        self.assertIn("const AUTO_REFRESH_KEY = 'mysearch_proxy_auto_refresh';", source)
        self.assertIn("const AUTO_REFRESH_INTERVAL_KEY = 'mysearch_proxy_auto_refresh_interval';", source)
        self.assertIn("const AUTO_REFRESH_INTERVAL_OPTIONS = [30, 60, 300];", source)
        self.assertIn('data-auto-refresh-interval', source)
        self.assertIn('onchange="setAutoRefreshInterval(this.value)"', source)
        self.assertIn("renderServiceShells();\nsetAutoRefresh(autoRefreshEnabled);", source)
        css = CSS.read_text(encoding="utf-8")
        self.assertIn(".service-tool-actions {", css)
        self.assertIn(".auto-refresh-toggle.is-active {", css)
        self.assertIn(".auto-refresh-toggle.is-active::before {", css)
        self.assertIn(".auto-refresh-interval {", css)


if __name__ == "__main__":
    unittest.main()
