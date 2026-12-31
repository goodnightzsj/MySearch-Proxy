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
const ensureResourceWorkspace = () => {};
const syncResourceHash = () => {};
const clearResourceHash = () => {};
const getFilteredTokens = (service, tokens) => tokens;
const loadTargetAdminEvents = () => {};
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

    def test_token_drawer_exposes_name_editor_with_escaped_value(self) -> None:
        self.run_console(("formatSuccessRate", "getTokenDetailNeighbors", "renderDrawerNeighborNav", "openTokenDetail"), r"""
const escapeHtml = value => String(value ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
let payload = {tokens: [{id: 3, name: 'Team <A> "ops"', token: 'tvly-abc', stats: {}}]};
const getServicePayload = () => payload;
const getServiceDisplayLabel = () => 'Tavily';
let drawer;
const openDetailDrawer = value => { drawer = value; };
const loadTokenRecentCalls = () => {};
const maskToken = value => value;
const renderTokenQuota = () => '';
const drawerMetric = (label, value, hint = '') => `${label}:${value}:${hint}`;
const drawerSection = (title, body) => `<section>${title}:${body}</section>`;
const renderDrawerActionGroup = (title, body) => `<group>${title}:${body}</group>`;
openTokenDetail('tavily', 3);
assert.ok(drawer.bodyHtml.includes('id="token-name-input-3"'), drawer.bodyHtml);
assert.ok(drawer.bodyHtml.includes('value="Team &lt;A&gt; &quot;ops&quot;"'), drawer.bodyHtml);
assert.ok(drawer.bodyHtml.includes('maxlength="120"'), drawer.bodyHtml);
assert.ok(drawer.bodyHtml.includes(`onclick="renameToken('tavily', 3, this)"`), drawer.bodyHtml);
""")

    def test_token_drawer_navigation_buttons_follow_list_order(self) -> None:
        self.run_console(("formatSuccessRate", "getTokenDetailNeighbors", "renderDrawerNeighborNav", "openTokenDetail"), r"""
const escapeHtml = value => String(value ?? '');
const tokens = [
  {id: 11, name: 'A', token: 'tvly-a', stats: {}},
  {id: 12, name: 'B', token: 'tvly-b', stats: {}},
  {id: 13, name: 'C', token: 'tvly-c', stats: {}},
];
const getServicePayload = () => ({tokens});
const getServiceDisplayLabel = () => 'Tavily';
let drawer;
const openDetailDrawer = value => { drawer = value; };
const loadTokenRecentCalls = () => {};
const maskToken = value => value;
const renderTokenQuota = () => '';
const drawerMetric = (label, value, hint = '') => `${label}:${value}:${hint}`;
const drawerSection = (title, body) => `<section>${title}:${body}</section>`;
const renderDrawerActionGroup = (title, body) => `<group>${title}:${body}</group>`;
openTokenDetail('tavily', 12);
assert.ok(drawer.actionsHtml.includes(`onclick="openTokenDetail('tavily', 11)"`), drawer.actionsHtml);
assert.ok(drawer.actionsHtml.includes(`onclick="openTokenDetail('tavily', 13)"`), drawer.actionsHtml);
assert.ok(drawer.actionsHtml.includes('第 2 / 3 个'), drawer.actionsHtml);
openTokenDetail('tavily', 11);
assert.ok(drawer.actionsHtml.includes('title="已经是第一个 Token"'), drawer.actionsHtml);
assert.ok(!drawer.actionsHtml.includes(`onclick="openTokenDetail('tavily', 10)"`));
openTokenDetail('tavily', 13);
assert.ok(drawer.actionsHtml.includes('title="已经是最后一个 Token"'), drawer.actionsHtml);
""")

    def test_token_drawer_shows_rate_cards_and_hints(self) -> None:
        self.run_console(("formatSuccessRate", "getTokenDetailNeighbors", "renderDrawerNeighborNav", "openTokenDetail"), r"""
const escapeHtml = value => String(value ?? '');
let payload = {tokens: [{id: 1, name: 'T', token: 'tvly-abc', stats: {today_success: 3, today_failed: 1, month_success: 58, month_failed: 5, hour_count: 2}}]};
const getServicePayload = () => payload;
const getServiceDisplayLabel = () => 'Tavily';
let drawer;
const openDetailDrawer = value => { drawer = value; };
const loadTokenRecentCalls = () => {};
const maskToken = value => value;
const renderTokenQuota = () => '';
const drawerMetric = (label, value, hint = '') => `${label}:${value}:${hint}`;
const drawerSection = (title, body) => `<section>${title}:${body}</section>`;
const renderDrawerActionGroup = (title, body) => `<group>${title}:${body}</group>`;
openTokenDetail('tavily', 1);
assert.ok(drawer.summaryHtml.includes('今日成功:3:失败 1 · 成功率 75%'), drawer.summaryHtml);
assert.ok(drawer.summaryHtml.includes('本月成功:58:失败 5 · 成功率 92%'), drawer.summaryHtml);
assert.ok(drawer.bodyHtml.includes('<span>今日成功率</span><strong>75%</strong>'), drawer.bodyHtml);
assert.ok(drawer.actionsHtml.includes('copyCurrentViewLink()'), drawer.actionsHtml);
assert.ok(drawer.bodyHtml.includes('id="token-recent-events"'), drawer.bodyHtml);
assert.ok(drawer.bodyHtml.includes('<span>本月成功率</span><strong>92%</strong>'), drawer.bodyHtml);
payload = {tokens: [{id: 2, name: 'E', token: 'tvly-def', stats: {}}]};
openTokenDetail('tavily', 2);
assert.ok(drawer.bodyHtml.includes('<span>今日成功率</span><strong>—</strong>'), drawer.bodyHtml);
assert.ok(drawer.bodyHtml.includes('<span>本月成功率</span><strong>—</strong>'), drawer.bodyHtml);
assert.ok(drawer.summaryHtml.includes('今日成功:0:失败 0'), drawer.summaryHtml);
""")
