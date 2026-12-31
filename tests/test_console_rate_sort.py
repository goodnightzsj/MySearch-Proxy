"""Token / Key 列表「成功率低」排序：本月 / 累计成功率升序，无样本排后。"""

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
const parseTimeValue = value => (value ? Date.parse(value) : 0);
let tokenState = {search: '', sort: 'rate'};
let keyState = {search: '', sort: 'rate', filter: 'all'};
const getTokenTableState = () => tokenState;
const getKeyTableState = () => keyState;
const getTokenRiskScore = () => 0;
const getTokenActivity = () => 0;
const getKeyRiskScore = () => 0;
const getKeyRemaining = () => 0;
const getKeyAvailability = () => ({schedulable: true, restricted: false});
const hasKeyIssue = () => false;
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class RateSortTests(unittest.TestCase):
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

    def test_success_rate_ratio(self) -> None:
        self.run_console(("successRateRatio",), r"""
assert.equal(successRateRatio(0, 0), null);
assert.equal(successRateRatio(undefined, undefined), null);
assert.equal(successRateRatio(1, 1), 0.5);
assert.equal(successRateRatio(3, 1), 0.75);
assert.equal(successRateRatio(0, 4), 0);
""")

    def test_token_rate_sort_orders_lowest_month_rate_first_without_samples_last(self) -> None:
        self.run_console(("successRateRatio", "getFilteredTokens"), r"""
tokenState = {search: '', sort: 'rate'};
const tokens = [
  {id: 1, name: 'A', created_at: '2026-12-01', stats: {month_success: 90, month_failed: 10, today_success: 9, today_failed: 1}},
  {id: 2, name: 'B', created_at: '2026-12-02', stats: {month_success: 50, month_failed: 50, today_success: 5, today_failed: 5}},
  {id: 3, name: 'C', created_at: '2026-12-03', stats: {}},
  {id: 4, name: 'D', created_at: '2026-12-04', stats: {month_success: 80, month_failed: 20}},
  {id: 5, name: 'E', created_at: '2026-12-05', stats: {month_success: 100, month_failed: 100}},
  {id: 6, name: 'F', created_at: '2026-12-06', stats: {month_success: 20, month_failed: 20}},
];
assert.deepEqual(getFilteredTokens('tavily', tokens).map(t => t.id), [5, 2, 6, 4, 1, 3]);
""")

    def test_key_rate_sort_orders_lowest_lifetime_rate_first_without_samples_last(self) -> None:
        self.run_console(("successRateRatio", "getFilteredKeys"), r"""
keyState = {search: '', sort: 'rate', filter: 'all'};
const keys = [
  {id: 1, total_used: 90, total_failed: 10, last_used_at: '2026-12-01T00:00:00Z'},
  {id: 2, total_used: 10, total_failed: 90, last_used_at: '2026-12-02T00:00:00Z'},
  {id: 3, total_used: 0, total_failed: 0, last_used_at: '2026-12-03T00:00:00Z'},
  {id: 4, total_used: 1, total_failed: 1, last_used_at: '2026-12-04T00:00:00Z'},
  {id: 5, total_used: 0, total_failed: 0, last_used_at: '2026-12-05T00:00:00Z'},
  {id: 6, total_used: 50, total_failed: 50, last_used_at: '2026-12-06T00:00:00Z'},
  {id: 7, total_used: 100, total_failed: 100, last_used_at: '2026-12-07T00:00:00Z'},
];
assert.deepEqual(getFilteredKeys('tavily', keys).map(k => k.id), [2, 7, 6, 4, 1, 5, 3]);
""")


    def test_token_month_sort_orders_by_month_total_desc(self) -> None:
        self.run_console(("successRateRatio", "getFilteredTokens"), r"""
tokenState = {search: '', sort: 'month'};
const tokens = [
  {id: 1, name: 'A', created_at: '2026-12-01', stats: {month_success: 5, month_failed: 5, today_success: 99}},
  {id: 2, name: 'B', created_at: '2026-12-02', stats: {month_success: 40, month_failed: 10}},
  {id: 3, name: 'C', created_at: '2026-12-03', stats: {}},
  {id: 4, name: 'D', created_at: '2026-12-04', stats: {month_success: 12, month_failed: 0}},
  {id: 5, name: 'E', created_at: '2026-12-05', stats: {month_success: 10, month_failed: 0}},
];
assert.deepEqual(getFilteredTokens('tavily', tokens).map(t => t.id), [2, 4, 5, 1, 3]);
""")

    def test_toolbars_expose_month_sort_buttons(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertEqual(source.count('data-token-sort="month"'), 2)
        self.assertIn("setTokenSort('${service}', 'month')", source)
        self.assertIn("setTokenSort('mysearch', 'month')", source)

    def test_toolbars_expose_rate_sort_buttons(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertEqual(source.count('data-token-sort="rate"'), 2)
        self.assertEqual(source.count('data-key-sort="rate"'), 1)
        self.assertIn('title="按本月成功率从低到高（无样本排后）"', source)
        self.assertIn('title="按累计成功率从低到高（无样本排后）"', source)
        self.assertIn("setTokenSort('${service}', 'rate')", source)
        self.assertIn("setKeySort('${service}', 'rate')", source)


if __name__ == "__main__":
    unittest.main()
