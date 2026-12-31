"""Token / Key 池概览卡回归测试：Token 今日调用卡在今日有样本时附成功率。"""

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
const nodes = {
  'token-glance-tavily': { innerHTML: '' },
  'key-glance-tavily': { innerHTML: '' },
};
const document = { getElementById: id => nodes[id] || null };
const fmtNum = value => Number(value).toLocaleString('en-US');
const escapeHtml = value => String(value ?? '')
  .replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;').replaceAll("'", '&#39;');
const getServiceDisplayLabel = service => (service === 'tavily' ? 'Tavily' : service);
const getKeyAvailability = key => ({schedulable: key.state === 'active'});
const window = { matchMedia: () => ({ matches: false }) };
"""

FUNCTIONS = ("renderPoolGlance", "renderGlanceCard", "formatSuccessRate", "jumpToKeyTable", "getKeyRemaining")


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsolePoolGlanceTests(unittest.TestCase):
    def run_console(self, scenario: str) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        functions = []
        for name in FUNCTIONS:
            match = re.search(rf"^(?:async )?function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            functions.append(source[start:end])
        script = HARNESS + "\n".join(functions) + "\n" + scenario
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_token_glance_today_rate_only_with_samples(self) -> None:
        self.run_console(r"""
renderPoolGlance('tavily', {tokens: [
  {stats: {today_success: 3, today_failed: 1, month_success: 58, month_failed: 5, hour_count: 2}},
  {stats: {today_success: 1, today_failed: 0, month_success: 2, month_failed: 0, hour_count: 1}},
], keys: []});
const html = nodes['token-glance-tavily'].innerHTML;
assert.ok(html.includes('成功率 80% · 小时 3 · 本月 65'));
assert.ok(html.includes('<div class="value">5</div>'));
assert.ok(!html.includes('NaN') && !html.includes('undefined'));
assert.ok(html.includes('class="glance-card is-clickable" role="button" tabindex="0"'), html);
assert.ok(html.includes("openUsageLogs({ service: 'tavily', date: utcDateString(0) })"), html);
assert.ok(html.includes('title="查看今日调用日志"'), html);
assert.equal((html.match(/is-clickable/g) || []).length, 1, 'only today card is clickable');

renderPoolGlance('tavily', {tokens: [
  {stats: {today_success: 0, today_failed: 0, month_success: 122, month_failed: 11, hour_count: 0}},
], keys: []});
const empty = nodes['token-glance-tavily'].innerHTML;
assert.ok(empty.includes('小时 0 · 本月 133'), 'no today samples omits rate');
assert.ok(!empty.includes('成功率'), 'no today samples omits rate label');
""")

    def test_jump_to_key_table_applies_filter_and_scrolls(self) -> None:
        self.run_console(r"""
const filters = [];
const scrolls = [];
const setKeyFilter = (service, filter) => filters.push([service, filter]);
nodes['key-search-tavily'] = { scrollIntoView: options => scrolls.push(options) };
jumpToKeyTable('tavily', 'active');
assert.deepEqual(filters, [['tavily', 'active']]);
assert.deepEqual(scrolls, [{behavior: 'smooth', block: 'center'}]);
""")

    def test_key_glance_still_renders_availability(self) -> None:
        self.run_console(r"""
renderPoolGlance('tavily', {tokens: [], keys: [
  {state: 'active', total_used: 18, total_failed: 2, usage_synced_at: '2026-12-31 00:00:00', usage_sync_error: ''},
  {state: 'quarantined', total_used: 0, total_failed: 0, usage_synced_at: '', usage_sync_error: 'boom'},
]});
const html = nodes['key-glance-tavily'].innerHTML;
assert.ok(html.includes('可调度 Key'));
assert.ok(html.includes('隔离 1 · 总数 2 · 累计成功率 90% · 低额度 0'));
assert.ok(html.includes('同步异常'));
assert.ok(!html.includes('undefined'));
assert.ok(html.includes("jumpToKeyTable('tavily', 'active')"), html);
assert.ok(html.includes("jumpToKeyTable('tavily', 'error')"), html);
assert.equal((html.match(/is-clickable/g) || []).length, 2, 'schedulable and error cards are clickable');

renderPoolGlance('tavily', {tokens: [], keys: [
  {state: 'active', total_used: 0, total_failed: 0, usage_synced_at: '', usage_sync_error: ''},
]});
const empty = nodes['key-glance-tavily'].innerHTML;
assert.ok(empty.includes('隔离 0 · 总数 1') && !empty.includes('累计成功率'), 'no key samples omits rate');
""")
