"""Provider overview stat cards: clickable today / month drilldowns."""

from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONSOLE = ROOT / "proxy/static/js/console.js"

HARNESS = r"""
const assert = require('node:assert/strict');
const elements = {};
const document = {getElementById: id => {
  if (!elements[id]) elements[id] = {innerHTML: ''};
  return elements[id];
}};
const escapeHtml = value => String(value ?? '')
  .replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;').replaceAll("'", '&#39;');
const fmtNum = value => String(value);
const renderUsageTrend = () => {};
const getTavilyUpstreamSummary = () => null;
const animateNumericChildren = () => {};
const quotaBar = () => '';
const SERVICE_META = {
  exa: {quotaSource: 'Exa quota'},
  firecrawl: {quotaSource: 'Firecrawl quota'},
  tavily: {quotaSource: 'Tavily quota'},
};
const tavilyModeLabel = mode => mode;
const tavilyModeSourceLabel = source => source;
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ProviderOverviewCardsTests(unittest.TestCase):
    def test_today_and_month_cards_are_action_buttons(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        functions = []
        for name in ("renderOverview", "formatSuccessRate"):
            match = re.search(rf"^function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            functions.append(source[start:end])
        scenario = r"""
renderOverview('exa', {
  overview: {today_count: 3, today_success: 2, today_failed: 1, month_count: 5, month_success: 4, month_failed: 1},
  keys_active: 1, keys_total: 2, tokens: [],
});
const exa = elements['overview-exa'].innerHTML;
assert.ok(exa.includes(`<button type="button" class="stat-box stat-box-primary stat-box-action" onclick="openUsageLogs({ service: 'exa', date: utcDateString(0) })" title="查看今日（UTC）代理调用日志">`), 'exa today card drills into today logs');
assert.ok(exa.includes(`onclick="openUsageLogs({ service: 'exa', month: utcMonthString() })"`), 'exa month card drills into month logs');
assert.ok(exa.includes('成功 4 / 失败 1 · 成功率 80%'), 'exa month card hint includes month failures');
assert.ok(exa.includes(`onclick="openUsageLogs({ service: 'exa', date: utcDateString(0), result: 'failed' })" title="查看今日（UTC）失败调用日志"`), 'exa success rate card drills into today failed logs when failures exist');
assert.ok(exa.includes(`onclick="setWorkspaceTab('exa', 'keys')" title="打开 API Key 池"`), 'exa key pool card opens keys tab');
assert.ok(exa.includes(`onclick="setWorkspaceTab('exa', 'tokens')" title="打开 Token 池"`), 'exa token pool card opens tokens tab');
assert.equal((exa.match(/stat-box-action/g) || []).length, 5, 'exa today, month, rate, key and token cards are action cards');

renderOverview('exa', {
  overview: {today_count: 2, today_success: 2, today_failed: 0, month_count: 2, month_success: 2, month_failed: 0},
  keys_active: 1, keys_total: 1, tokens: [],
});
const exaClean = elements['overview-exa'].innerHTML;
assert.ok(exaClean.includes('成功 2 / 失败 0 · 成功率 100%'), 'exa clean month card hint includes full success rate');
assert.ok(exaClean.includes(`onclick="openUsageLogs({ service: 'exa', date: utcDateString(0) })" title="查看今日（UTC）代理调用日志"`), 'exa success rate card falls back to today logs without failures');

renderOverview('firecrawl', {
  overview: {today_count: 2, today_success: 1, today_failed: 1, month_count: 9, month_success: 8, month_failed: 1},
  keys_active: 1, keys_total: 1, real_quota: {total_limit: 10, total_used: 3, total_remaining: 7},
});
const fc = elements['overview-firecrawl'].innerHTML;
assert.ok(fc.includes(`onclick="openUsageLogs({ service: 'firecrawl', date: utcDateString(0) })" title="查看今日（UTC）代理调用日志"`), 'firecrawl today card drills into today logs');
assert.ok(fc.includes(`onclick="openUsageLogs({ service: 'firecrawl', month: utcMonthString() })" title="查看本月（UTC）代理调用日志"`), 'firecrawl month card drills into month logs');
assert.ok(fc.includes('成功 8 / 失败 1 · 成功率 89%'), 'firecrawl month card hint includes month failures');
assert.ok(fc.includes('<div class="label">今日成功率</div>\n      <div class="value">50%</div>'), 'firecrawl today success rate card');
assert.ok(fc.includes(`onclick="openUsageLogs({ service: 'firecrawl', date: utcDateString(0), result: 'failed' })" title="查看今日（UTC）失败调用日志"`), 'firecrawl today rate drills into failed logs when failures exist');
assert.ok(fc.includes(`onclick="setWorkspaceTab('firecrawl', 'keys')" title="打开 API Key 池"`), 'firecrawl key pool card opens keys tab');
assert.equal((fc.match(/stat-box-action/g) || []).length, 4, 'today, month, rate and key pool cards are action cards');

renderOverview('tavily', {
  routing: {effective_mode: 'upstream'},
  overview: {today_count: 4, today_success: 4, today_failed: 0, month_count: 12, month_success: 10, month_failed: 2},
  keys_active: 0, keys_total: 0,
});
const tv = elements['overview-tavily'].innerHTML;
assert.ok(tv.includes(`onclick="openUsageLogs({ service: 'tavily', date: utcDateString(0) })" title="查看今日（UTC）代理调用日志"`), 'tavily upstream today card drills into today logs');
assert.ok(tv.includes(`onclick="openUsageLogs({ service: 'tavily', month: utcMonthString() })" title="查看本月（UTC）代理调用日志"`), 'tavily upstream month card drills into month logs');
assert.ok(tv.includes('成功 10 / 失败 2 · 成功率 83%'), 'tavily upstream month card hint includes month failures');
assert.ok(tv.includes('<div class="label">今日成功率</div>\n        <div class="value">100%</div>'), 'tavily upstream today success rate card');
assert.ok(tv.includes(`onclick="openUsageLogs({ service: 'tavily', date: utcDateString(0) })" title="查看今日（UTC）代理调用日志"`), 'tavily upstream today rate falls back to today logs without failures');
assert.ok(tv.includes(`onclick="setWorkspaceTab('tavily', 'keys')" title="打开本地回退 Key 池"`), 'tavily upstream fallback key card opens keys tab');
assert.equal((tv.match(/stat-box-action/g) || []).length, 4, 'tavily upstream today, month, rate and fallback key cards are action cards');
assert.ok(!tv.includes('NaN') && !tv.includes('undefined'));

renderOverview('firecrawl', {
  overview: {today_count: 0, today_success: 0, today_failed: 0, month_count: 0, month_success: 0, month_failed: 0},
  keys_active: 1, keys_total: 1, real_quota: {total_limit: 10, total_used: 0, total_remaining: 10},
});
const fcEmpty = elements['overview-firecrawl'].innerHTML;
assert.ok(fcEmpty.includes('<div class="label">今日成功率</div>\n      <div class="value">暂无</div>'), 'empty today rate shows 暂无');
assert.ok(!fcEmpty.includes('NaN') && !fcEmpty.includes('undefined'));
"""
        script = HARNESS + "\n".join(functions) + "\n" + scenario
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
