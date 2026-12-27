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
let lastStatsRefreshAt = 0;
let refreshCalls = [];
let refreshResult = Promise.resolve();
let dashboardError = '';
const refresh = (options) => { refreshCalls.push(options); return refreshResult; };
const setDashboardError = (value) => { dashboardError = value; };
let loginShown = false;
const showLogin = () => { loginShown = true; };
const toasts = [];
const showToast = (message, type) => toasts.push({message, type});
let shellVisible = true;
const isShellVisible = () => shellVisible;
const document = {hidden: false};
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleRefreshControlTests(unittest.TestCase):
    def run_console(self, names: tuple[str, ...], scenario: str) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        functions = []
        for name in names:
            match = re.search(rf"^async function {re.escape(name)}\(|^function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            functions.append(source[start:end])
        script = HARNESS + "\n".join(functions) + "\n(async () => {\n" + scenario + "\n})().catch(error => { console.error(error); process.exitCode = 1; });"
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_refresh_button_sets_busy_state_and_forces_refresh(self) -> None:
        self.run_console(("forceRefreshConsole", "refreshFromStamp"), r"""
let resolveRefresh;
refreshResult = new Promise((resolve) => { resolveRefresh = resolve; });
const button = {disabled: false, textContent: '最近刷新 12:00'};
const pending = refreshFromStamp(button);
assert.equal(button.disabled, true, 'disabled while refreshing');
assert.equal(button.textContent, '刷新中…', 'busy label');
resolveRefresh();
await pending;
assert.equal(button.disabled, false, 're-enabled after refresh');
assert.deepEqual(refreshCalls, [{force: true}], 'forces refresh');
assert.equal(dashboardError, '', 'clears dashboard error on success');
""")

    def test_refresh_button_restores_text_and_toasts_on_failure(self) -> None:
        self.run_console(("forceRefreshConsole", "refreshFromStamp"), r"""
refreshResult = Promise.reject(new Error('boom'));
const button = {disabled: false, textContent: '最近刷新 12:00'};
await refreshFromStamp(button);
assert.equal(button.disabled, false);
assert.equal(button.textContent, '最近刷新 12:00', 'previous text restored');
assert.equal(toasts.length, 1);
assert.ok(toasts[0].message.includes('boom'));
assert.equal(toasts[0].type, 'error');
""")

    def test_refresh_button_shows_login_on_unauthorized(self) -> None:
        self.run_console(("forceRefreshConsole", "refreshFromStamp"), r"""
refreshResult = Promise.reject(new Error('Unauthorized'));
const button = {disabled: false, textContent: '最近刷新 12:00'};
await refreshFromStamp(button);
assert.equal(loginShown, true);
assert.equal(toasts.length, 0, 'no toast on unauthorized');
""")

    def test_force_refresh_console_reports_success_and_failure(self) -> None:
        self.run_console(("forceRefreshConsole",), r"""
refreshResult = Promise.resolve();
assert.equal(await forceRefreshConsole(), true);
assert.deepEqual(refreshCalls, [{force: true}]);
refreshResult = Promise.reject(new Error('boom'));
assert.equal(await forceRefreshConsole(), false);
assert.equal(toasts.length, 1, 'failure toasts once');
assert.ok(toasts[0].message.includes('boom'));
""")

    def test_return_to_tab_refreshes_only_when_stale_and_visible(self) -> None:
        self.run_console(("maybeRefreshOnReturn",), r"""
refreshResult = Promise.resolve();
lastStatsRefreshAt = Date.now();
maybeRefreshOnReturn();
assert.equal(refreshCalls.length, 0, 'fresh data is not refetched');
lastStatsRefreshAt = Date.now() - 60000;
shellVisible = false;
maybeRefreshOnReturn();
assert.equal(refreshCalls.length, 0, 'hidden dashboard is not refetched');
shellVisible = true;
document.hidden = true;
maybeRefreshOnReturn();
assert.equal(refreshCalls.length, 0, 'hidden tab is not refetched');
document.hidden = false;
maybeRefreshOnReturn();
assert.equal(refreshCalls.length, 1, 'stale visible dashboard refreshes once');
lastStatsRefreshAt = 0;
maybeRefreshOnReturn();
assert.equal(refreshCalls.length, 1, 'never-refreshed dashboard is not refetched');
""")


if __name__ == "__main__":
    unittest.main()
