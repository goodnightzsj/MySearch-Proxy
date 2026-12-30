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
const fmtNum = value => Number(value).toLocaleString('en-US');
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class TokenSummaryRateTests(unittest.TestCase):
    def run_console(self, names: tuple[str, ...], scenario: str) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        functions = []
        for name in dict.fromkeys(names):
            match = re.search(rf"^function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            functions.append(source[start:end])
        script = HARNESS + "\n".join(functions) + "\n" + scenario
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_format_success_rate_handles_empty_and_full_samples(self) -> None:
        self.run_console(("formatSuccessRate",), r"""
assert.equal(formatSuccessRate(0, 0), '');
assert.equal(formatSuccessRate(undefined, undefined), '');
assert.equal(formatSuccessRate(1, 2), '33%');
assert.equal(formatSuccessRate(5, 0), '100%');
assert.equal(formatSuccessRate(0, 4), '0%');
assert.equal(formatSuccessRate(92, 5), '95%');
""")

    def test_token_summary_shows_month_and_today_rates(self) -> None:
        self.run_console(("formatSuccessRate", "renderTokenSummary"), r"""
const html = renderTokenSummary({stats: {
  today_success: 3, today_failed: 1,
  month_success: 58, month_failed: 5,
  hour_count: 2,
}});
assert.ok(html.includes('今日 4 · 成功率 75%'), html);
assert.ok(html.includes('本月 63 · 成功率 92%'), html);
assert.ok(html.includes('小时 2'), html);
""")

    def test_token_summary_omits_rate_without_samples(self) -> None:
        self.run_console(("formatSuccessRate", "renderTokenSummary"), r"""
const html = renderTokenSummary({stats: {hour_count: 0}});
assert.ok(html.includes('今日 0') && !html.includes('成功率'), html);
assert.ok(html.includes('本月 0') && !html.includes('成功率'), html);
const partial = renderTokenSummary({stats: {today_success: 2, today_failed: 0}});
assert.ok(partial.includes('今日 2 · 成功率 100%'), partial);
assert.ok(partial.includes('本月 0</div>'), partial);
""")
