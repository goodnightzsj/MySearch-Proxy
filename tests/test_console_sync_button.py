"""Provider Live Status 同步按钮：不支持同步时隐藏而不是显示禁用按钮。"""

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
const makeButton = () => {
  const classes = new Set();
  return {
    disabled: false, textContent: '', title: '', classes,
    classList: {
      toggle(name, force) { if (force) classes.add(name); else classes.delete(name); },
      contains: name => classes.has(name),
    },
  };
};
const buttons = {tavily: makeButton(), exa: makeButton()};
const document = {
  getElementById: id => (id.startsWith('sync-btn-') ? buttons[id.slice('sync-btn-'.length)] || null : null),
};
const SERVICE_META = {
  tavily: {label: 'Tavily', syncButton: '同步 Tavily 额度', syncSupported: true, quotaSource: 'tavily quota'},
  exa: {label: 'Exa', syncButton: '同步 Exa 额度', syncSupported: false, quotaSource: 'exa quota'},
};
const getBlankServicePayload = () => ({});
const renderSyncMeta = () => {};
const renderOverview = () => {};
const renderUsageHeatmap = () => {};
const renderUsageFailures = () => {};
const renderRecentUsage = () => {};
const renderApiExample = () => {};
const renderTokens = () => {};
const renderKeys = () => {};
const renderPoolGlance = () => {};
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleSyncButtonTests(unittest.TestCase):
    def run_console(self, scenario: str) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        match = re.search(r"^function renderProviderWorkspace\(", source, re.MULTILINE)
        self.assertIsNotNone(match)
        start = match.start()
        end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
        script = HARNESS + source[start:end] + "\n" + scenario
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unsupported_sync_hides_button_and_supported_restores_it(self) -> None:
        self.run_console(r"""
renderProviderWorkspace('exa', {usage_sync: {supported: true}});
assert.equal(buttons.exa.classes.has('hidden'), true, 'exa meta disables sync even if payload claims supported');
assert.equal(buttons.exa.disabled, true);
assert.equal(buttons.exa.textContent, '');
assert.equal(buttons.exa.title, 'exa quota');

renderProviderWorkspace('tavily', {usage_sync: {supported: false, detail: '上游模式无需同步'}});
assert.equal(buttons.tavily.classes.has('hidden'), true, 'upstream mode hides sync button');
assert.equal(buttons.tavily.disabled, true);
assert.equal(buttons.tavily.title, '上游模式无需同步');

renderProviderWorkspace('tavily', {usage_sync: {supported: true}});
assert.equal(buttons.tavily.classes.has('hidden'), false, 'supported sync shows button again');
assert.equal(buttons.tavily.disabled, false);
assert.equal(buttons.tavily.textContent, '同步 Tavily 额度');
assert.equal(buttons.tavily.title, '');

renderProviderWorkspace('tavily', {});
assert.equal(buttons.tavily.classes.has('hidden'), false);
""")

    def test_markup_prehides_unsupported_and_drops_dead_label(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertNotIn("暂不支持同步", source)
        self.assertIn("btn btn-soft${meta.syncSupported === false ? ' hidden' : ''}", source)
        self.assertIn("syncButton.classList.toggle('hidden', !syncSupported);", source)


if __name__ == "__main__":
    unittest.main()
