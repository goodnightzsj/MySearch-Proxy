"""设置弹窗「重置界面偏好」：模板契约与清除本地偏好行为回归测试。"""

from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
CONSOLE = REPO_ROOT / "proxy/static/js/console.js"
SETTINGS_MODAL = REPO_ROOT / "proxy/templates/components/_settings_modal.html"

HARNESS = r"""
const assert = require('node:assert/strict');
const THEME_KEY = 'mysearch_proxy_console_theme';
const TREND_DAYS_KEY = 'mysearch_proxy_trend_days';
const TREND_MODE_KEY = 'mysearch_proxy_trend_mode';
const USAGE_MIX_MODE_KEY = 'mysearch_proxy_mix_mode';
const USAGE_MIX_HOURS_KEY = 'mysearch_proxy_mix_hours';
const AUTO_REFRESH_KEY = 'mysearch_proxy_auto_refresh';
const AUTO_REFRESH_INTERVAL_KEY = 'mysearch_proxy_auto_refresh_interval';
const PALETTE_RECENT_KEY = 'mysearch_proxy_palette_recent';
const ACTIVE_SERVICE_KEY = 'multi_service_proxy_active_service';
const store = new Map([
  [THEME_KEY, 'dark'], [TREND_DAYS_KEY, '30'], [TREND_MODE_KEY, 'hourly'], [USAGE_MIX_MODE_KEY, 'token'], [USAGE_MIX_HOURS_KEY, '720'],
  [AUTO_REFRESH_KEY, '1'], [AUTO_REFRESH_INTERVAL_KEY, '60'], [PALETTE_RECENT_KEY, '["action-theme"]'], [ACTIVE_SERVICE_KEY, 'tavily'],
  ['multi_service_proxy_pwd', 'pwd-keep'], ['other_key', 'keep'],
]);
let failRemove = false;
const localStorage = {
  removeItem(key) {
    if (failRemove) throw new Error('storage denied');
    store.delete(key);
  },
  getItem(key) { return store.has(key) ? store.get(key) : null; },
};
const toasts = [];
const showToast = (message, type) => toasts.push({message, type});
const timeouts = [];
let reloaded = 0;
const window = {
  setTimeout: (fn, ms) => timeouts.push({fn, ms}),
  location: {reload: () => { reloaded += 1; }},
};
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleUiPrefsResetTests(unittest.TestCase):
    def run_console(self, scenario: str) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        match = re.search(r"^function resetUiPreferences\(", source, re.MULTILINE)
        self.assertIsNotNone(match)
        start = match.start()
        end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
        script = HARNESS + source[start:end] + "\n" + scenario
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_reset_clears_only_ui_preferences_and_reloads(self) -> None:
        self.run_console(r"""
const button = {disabled: false};
resetUiPreferences(button);
assert.deepEqual([...store.keys()].sort(), ['multi_service_proxy_pwd', 'other_key'], 'password and unrelated keys survive');
assert.equal(button.disabled, true);
assert.equal(toasts.length, 1);
assert.equal(toasts[0].type, 'success');
assert.ok(toasts[0].message.includes('重置界面偏好'));
assert.equal(timeouts.length, 1);
assert.equal(timeouts[0].ms, 350);
assert.equal(reloaded, 0, 'reload happens after the toast beat');
timeouts[0].fn();
assert.equal(reloaded, 1);
""")

    def test_storage_failure_keeps_button_usable_and_reports_error(self) -> None:
        self.run_console(r"""
failRemove = true;
const button = {disabled: false};
resetUiPreferences(button);
assert.equal(store.size, 11, 'nothing removed when storage throws');
assert.equal(button.disabled, false);
assert.equal(timeouts.length, 0, 'no reload on failure');
assert.equal(reloaded, 0);
assert.equal(toasts.length, 1);
assert.equal(toasts[0].type, 'error');
assert.ok(toasts[0].message.includes('storage denied'));
""")

    def test_settings_modal_markup_and_function_present(self) -> None:
        html = SETTINGS_MODAL.read_text(encoding="utf-8")
        self.assertIn('id="settings-prefs-reset"', html)
        self.assertIn('onclick="resetUiPreferences(this)"', html)
        self.assertIn("重置界面偏好", html)
        console_start = html.index('id="settings-panel-console"')
        button_pos = html.index('onclick="resetUiPreferences(this)"')
        next_panel = html.index('id="settings-panel-tavily"')
        self.assertLess(console_start, button_pos)
        self.assertLess(button_pos, next_panel, 'reset button lives in the console settings tab')
        source = CONSOLE.read_text(encoding="utf-8")
        for key in ("THEME_KEY", "TREND_DAYS_KEY", "TREND_MODE_KEY", "USAGE_MIX_MODE_KEY", "USAGE_MIX_HOURS_KEY",
                    "AUTO_REFRESH_KEY", "AUTO_REFRESH_INTERVAL_KEY", "PALETTE_RECENT_KEY", "ACTIVE_SERVICE_KEY"):
            self.assertIn(key, source[source.index("function resetUiPreferences("):source.index("async function changePwd(")])


if __name__ == "__main__":
    unittest.main()
