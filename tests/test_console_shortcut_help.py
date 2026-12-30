"""键盘快捷键说明（?）、设置弹窗 tab 参数与页面文案回归测试。"""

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
const overlayCalls = [];
const OVERLAY_PRIORITY = ['command-palette', 'shortcut-help', 'app-dialog', 'usage-logs', 'detail-drawer', 'settings-modal'];
function makeElement(id, {hidden = false} = {}) {
  const classes = new Set(hidden ? ['hidden'] : []);
  return {
    id,
    classList: {
      add: (...names) => names.forEach(name => classes.add(name)),
      remove: (...names) => names.forEach(name => classes.delete(name)),
      contains: name => classes.has(name),
      toggle(name, force) { if (force) classes.add(name); else classes.delete(name); },
    },
  };
}
const logSearchCalls = [];
const diagSearchCalls = [];
const elements = {
  dashboard: makeElement('dashboard'),
  'command-palette': makeElement('command-palette', {hidden: true}),
  'shortcut-help': makeElement('shortcut-help', {hidden: true}),
  'usage-logs': makeElement('usage-logs', {hidden: true}),
  'usage-logs-q': {
    focus: () => { logSearchCalls.push('focus'); },
    select: () => { logSearchCalls.push('select'); },
  },
  'detail-drawer': makeElement('detail-drawer', {hidden: true}),
  'diagnostics-q': {
    focus: () => { diagSearchCalls.push('focus'); },
    select: () => { diagSearchCalls.push('select'); },
  },
  'settings-modal': makeElement('settings-modal', {hidden: true}),
};
const document = {
  getElementById: id => elements[id] || null,
  querySelector: () => null,
};
const rememberOverlayFocus = id => { overlayCalls.push(['remember', id]); };
const restoreOverlayFocus = id => { overlayCalls.push(['restore', id]); };
const syncOverlayState = () => { overlayCalls.push(['sync']); };
const focusOverlay = id => { overlayCalls.push(['focus', id]); };
const tabCalls = [];
const setActiveSettingsTab = tab => { tabCalls.push(tab); };
let loadCalls = 0;
const loadSettings = async () => { loadCalls += 1; };
const loadSystemInfo = () => {};
"""

FUNCTIONS = (
    "isShellVisible",
    "getTopOpenOverlayId",
    "isEditableTarget",
    "openShortcutHelp",
    "closeShortcutHelp",
    "toggleShortcutHelp",
    "openSettingsModal",
    "focusOverlaySearch",
)


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ShortcutHelpTests(unittest.TestCase):
    def run_console(self, scenario: str, *, functions: tuple[str, ...] = FUNCTIONS) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        parts = [HARNESS]
        for name in dict.fromkeys(functions):
            match = re.search(rf"^(?:async )?function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            parts.append(source[start:end])
        parts.append("(async () => {\n" + scenario + "\n})().catch(error => { console.error(error); process.exitCode = 1; });")
        result = subprocess.run(["node"], input="\n".join(parts), text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_shortcut_help_open_close_toggle_and_dashboard_guard(self) -> None:
        self.run_console(r"""
assert.equal(isShellVisible('shortcut-help'), false);
openShortcutHelp();
assert.equal(isShellVisible('shortcut-help'), true);
assert.deepEqual(overlayCalls, [['remember', 'shortcut-help'], ['sync'], ['focus', 'shortcut-help']]);

overlayCalls.length = 0;
openShortcutHelp();
assert.deepEqual(overlayCalls, [], 'already-open help does not reopen');

closeShortcutHelp();
assert.equal(isShellVisible('shortcut-help'), false);
assert.deepEqual(overlayCalls, [['sync'], ['restore', 'shortcut-help']]);

toggleShortcutHelp();
assert.equal(isShellVisible('shortcut-help'), true);
toggleShortcutHelp();
assert.equal(isShellVisible('shortcut-help'), false);

elements.dashboard.classList.add('hidden');
openShortcutHelp();
assert.equal(isShellVisible('shortcut-help'), false, 'logged-out page never opens help');
""")

    def test_editable_target_detection(self) -> None:
        self.run_console(r"""
const withClosest = match => ({closest: selector => (selector.includes(match) ? {} : null)});
assert.equal(isEditableTarget(withClosest('input')), true);
assert.equal(isEditableTarget(withClosest('textarea')), true);
assert.equal(isEditableTarget(withClosest('select')), true);
assert.equal(isEditableTarget(withClosest('contenteditable')), true);
assert.equal(isEditableTarget({closest: () => null}), false);
assert.equal(isEditableTarget({}), false, 'non-element targets are not editable');
assert.equal(isEditableTarget(null), false);
""")

    def test_open_settings_modal_accepts_tab_argument(self) -> None:
        self.run_console(r"""
await openSettingsModal('tavily');
await openSettingsModal('social');
await openSettingsModal('bogus');
await openSettingsModal();
assert.deepEqual(tabCalls, ['tavily', 'social', 'console', 'console'], 'unknown or missing tab falls back to console');
assert.equal(loadCalls, 4, 'settings always reload after opening');
assert.equal(elements['settings-modal'].classList.contains('hidden'), false);
""")

    def test_overlay_priority_and_keyboard_wiring(self) -> None:
        js = CONSOLE.read_text(encoding="utf-8")
        self.assertIn(
            "const OVERLAY_PRIORITY = ['command-palette', 'shortcut-help', 'app-dialog', 'usage-logs', 'detail-drawer', 'settings-modal'];",
            js,
        )
        self.assertIn(
            "if (event.key === '?' && !event.metaKey && !event.ctrlKey && !event.altKey && !isEditableTarget(event.target)) {",
            js,
        )
        self.assertIn(
            "if ((event.key === 'l' || event.key === 'L') && !event.metaKey && !event.ctrlKey && !event.altKey && !isEditableTarget(event.target)) {",
            js,
        )
        self.assertIn("if (!isShellVisible('dashboard') || OVERLAY_PRIORITY.some((id) => isShellVisible(id))) return;", js)
        self.assertIn(
            "if ((event.key === 'd' || event.key === 'D') && !event.metaKey && !event.ctrlKey && !event.altKey && !isEditableTarget(event.target)) {",
            js,
        )
        self.assertIn("if (isShellVisible('shortcut-help')) {\n    closeShortcutHelp();", js)
        self.assertIn("id: 'action-shortcuts'", js)
        self.assertIn(
            "if (event.key === '/' && !event.metaKey && !event.ctrlKey && !event.altKey && !isEditableTarget(event.target)) {\n    if (focusOverlaySearch()) event.preventDefault();\n    return;\n  }",
            js,
        )

    def test_slash_focuses_overlay_search_only_when_overlay_on_top(self) -> None:
        self.run_console(r"""
assert.equal(focusOverlaySearch(), false, 'no overlay open is not focused');
assert.deepEqual(logSearchCalls, []);
assert.deepEqual(diagSearchCalls, []);

elements['usage-logs'].classList.remove('hidden');
assert.equal(focusOverlaySearch(), true);
assert.deepEqual(logSearchCalls, ['focus', 'select']);
assert.deepEqual(diagSearchCalls, []);

logSearchCalls.length = 0;
elements['command-palette'].classList.remove('hidden');
assert.equal(focusOverlaySearch(), false, 'palette on top blocks overlay search focus');
assert.deepEqual(logSearchCalls, []);

elements['command-palette'].classList.add('hidden');
elements['usage-logs'].classList.add('hidden');
elements['detail-drawer'].classList.remove('hidden');
assert.equal(focusOverlaySearch(), true, 'diagnostics drawer focuses diagnostics keyword');
assert.deepEqual(diagSearchCalls, ['focus', 'select']);
assert.deepEqual(logSearchCalls, []);

diagSearchCalls.length = 0;
elements['usage-logs'].classList.remove('hidden');
assert.equal(focusOverlaySearch(), true, 'usage-logs has higher priority than drawer');
assert.deepEqual(logSearchCalls, ['focus', 'select']);
assert.deepEqual(diagSearchCalls, []);

elements['usage-logs'].classList.add('hidden');
elements['diagnostics-q'] = null;
assert.equal(focusOverlaySearch(), false, 'drawer without diagnostics input is safe');

elements['usage-logs'].classList.remove('hidden');
elements['usage-logs-q'] = null;
assert.equal(focusOverlaySearch(), false, 'missing logs input is safe');
""")

    def test_templates_include_shortcut_help_dialog(self) -> None:
        for name in ("console.html", "mysearch.html"):
            with self.subTest(page=name):
                html = (TEMPLATES / name).read_text(encoding="utf-8")
                self.assertIn('id="shortcut-help" class="shortcut-help-shell hidden"', html)
                self.assertIn('role="dialog" aria-modal="true" aria-labelledby="shortcut-help-title"', html)
                self.assertIn('id="shortcut-help-title"', html)
                self.assertIn('onclick="closeShortcutHelp()"', html)
                self.assertIn('data-overlay-autofocus="true"', html)
                self.assertIn('<kbd class="palette-kbd">⌘K</kbd>', html)
                self.assertIn('<kbd>L</kbd>', html)
                self.assertIn('打开调用日志', html)
                self.assertIn('<kbd>D</kbd>', html)
                self.assertIn('打开请求诊断', html)
                self.assertIn('<kbd>/</kbd>', html)
                self.assertIn('在调用日志或请求诊断中聚焦关键字搜索', html)
                self.assertIn('class="shortcut-list"', html)

    def test_console_rail_note_renders_code_not_literal_backticks(self) -> None:
        html = (TEMPLATES / "console.html").read_text(encoding="utf-8")
        self.assertIn("<code>g2a_</code>", html)
        self.assertIn("<code>/social/search</code>", html)
        self.assertNotIn("`g2a_`", html)
        self.assertNotIn("`/social/search`", html)


if __name__ == "__main__":
    unittest.main()
