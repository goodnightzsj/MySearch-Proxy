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
const root = {innerHTML: ''};
const document = {title: '', getElementById: () => root};
let PAGE_KIND = 'console';
const getOverviewSummary = () => ({danger: [{}, {}], warn: [{}]});
const fmtNum = value => String(value);
const escapeHtml = value => String(value).replace(/[&<>]/g, ch => ({'&': '&amp;', '<': '&lt;', '>': '&gt;'}[ch]));
const latestMySearch = {token_count: 2};
const getQuickstartProviderCards = () => ([
  {label: 'Tavily', tone: 'ok'},
  {label: 'Firecrawl', tone: 'danger'},
  {label: 'Social / X', tone: 'warn'},
]);
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class GlobalSummaryTests(unittest.TestCase):
    def test_summary_aggregates_operational_signals_without_duplicating_hero(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        functions = []
        for name in ("renderGlobalSummary", "updateDocumentTitleBadge", "formatSuccessRate"):
            match = re.search(rf"^function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            functions.append(source[start:end])
        scenario = r"""
const services = {
  tavily: {overview: {today_count: 10, today_success: 9, today_failed: 1, month_count: 20, month_success: 18, month_failed: 2}, keys_active: 3, keys_total: 4},
  firecrawl: {overview: {today_count: 0, today_success: 0, today_failed: 0, month_count: 5, month_success: 5, month_failed: 0}, keys_active: 1, keys_total: 2},
};
renderGlobalSummary(services, {});
const html = root.innerHTML;
assert.ok(html.includes('2 <span class="muted">/ 3</span>'), 'connected workspaces');
assert.ok(html.includes('待接通：Firecrawl'), 'pending provider label');
assert.ok(html.includes('>10<'), 'today count');
assert.ok(html.includes('成功 9 · 失败 1'), 'today split');
assert.ok(html.includes('<button type="button" class="summary-box summary-box-action" onclick="openUsageLogs({ service: \'all\', date: utcDateString(0) })" title="查看今日（UTC）调用日志">'), 'today count card drills into today logs');
assert.ok(html.includes('onclick="openUsageLogs({ service: \'all\', date: utcDateString(0), result: \'failed\' })" title="查看今日（UTC）失败调用日志"'), 'success rate card drills into today failed logs when failures exist');
assert.ok(html.includes('>90%<'), 'success rate');
assert.ok(html.includes('>25<'), 'month count');
assert.ok(html.includes('成功 23 · 失败 2 · 成功率 92%'), 'month split');
assert.ok(html.includes('title="查看本月（UTC）调用日志（不含上游后台自己的历史请求总量）"'), 'month card keeps caveat in title');
assert.ok(html.includes('<button type="button" class="summary-box summary-box-action" onclick="openUsageLogs({ service: \'all\', month: utcMonthString() })" title="查看本月（UTC）调用日志（不含上游后台自己的历史请求总量）">'), 'month count card drills into month logs');
assert.ok(html.includes('4 <span class="muted">/ 6</span>'), 'schedulable keys');
assert.ok(html.includes('>2<'), 'mysearch token count');
assert.ok(!html.includes('当前工作台'), 'hero already shows the current workspace');
assert.equal(document.title, '(3) MySearch Proxy Console', 'document title carries alert count');

updateDocumentTitleBadge(0);
assert.equal(document.title, 'MySearch Proxy Console', 'title resets without alerts');

PAGE_KIND = 'mysearch';
updateDocumentTitleBadge(2);
assert.equal(document.title, 'MySearch Proxy Console', 'mysearch page title is left alone');

renderGlobalSummary({tavily: {overview: {today_count: 0, today_success: 0, today_failed: 0, month_count: 0}, keys_active: 0, keys_total: 0}}, {});
assert.ok(!root.innerHTML.includes("result: 'failed'"), 'no failure drill without today failures');
"""
        script = HARNESS + "\n".join(functions) + "\n" + scenario
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
