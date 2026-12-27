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
const root = { innerHTML: '' };
const document = { getElementById: id => (id === 'trend-tavily' ? root : null) };
const fmtNum = value => Number(value).toLocaleString('en-US');
const escapeHtml = value => String(value ?? '')
  .replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;').replaceAll("'", '&#39;');
const showTrendTip = () => {};
const hideTrendTip = () => {};
let usageTrendDays = 14;
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class UsageTrendRenderingTests(unittest.TestCase):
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

    def test_trend_renders_stacked_columns_summary_and_table(self) -> None:
        self.run_console(("formatTrendDate", "niceTrendMax", "renderUsageTrend"), r"""
const days = Array.from({length: 14}, (_, index) => {
  const date = `2026-12-${String(14 + index).padStart(2, '0')}`;
  if (index === 5) return {date, success: 9, failed: 1};
  if (index === 13) return {date, success: 4, failed: 0};
  return {date, success: 0, failed: 0};
});
renderUsageTrend('tavily', {trend: days});
const html = root.innerHTML;
assert.equal((html.match(/class="trend-col[ "]/g) || []).length, 14, 'one column per day');
assert.equal((html.match(/<tr><td>/g) || []).length, 14, 'table lists all days');
assert.ok(html.includes('14 天合计 <b>14</b> 次'), 'total');
assert.ok(html.includes('成功率 <b>93%</b>'), 'success rate');
assert.ok(html.includes('失败 <b>1</b> 次'), 'failure total');
assert.ok(html.includes('峰值 <b>10</b> 次（12-19）'), 'peak day');
assert.ok(html.includes('style="height: 100%"'), 'peak column at full height');
assert.ok(html.includes('style="height: 40%"'), 'second column at 40%');
assert.equal((html.match(/trend-seg-fail/g) || []).length, 1, 'single failure segment');
assert.equal((html.match(/trend-seg-ok/g) || []).length, 2, 'two success segments');
assert.ok(html.includes('aria-label="12-19：成功 9，失败 1"'), 'accessible column label');
assert.ok(html.includes('data-tip="2026-12-19 · 共 10 次 · 成功 9 · 失败 1"'), 'tooltip payload');
assert.ok(html.includes('role="tooltip"'), 'tooltip host');
assert.ok(html.includes('trend-swatch-ok') && html.includes('trend-swatch-fail'), 'legend');
assert.ok(html.includes('aria-label="近 14 天每日调用量柱状图"'), 'chart group label');
assert.ok(!html.includes('NaN'), 'no NaN in output');
""")

    def test_trend_empty_and_missing_states(self) -> None:
        self.run_console(("formatTrendDate", "niceTrendMax", "renderUsageTrend"), r"""
const zeros = Array.from({length: 14}, (_, index) => ({date: `2026-12-${String(14 + index).padStart(2, '0')}`, success: 0, failed: 0}));
renderUsageTrend('tavily', {trend: zeros});
assert.ok(root.innerHTML.includes('近 14 天暂无调用记录'), 'zero state message');
assert.ok(!root.innerHTML.includes('trend-col'), 'no columns when empty');
renderUsageTrend('tavily', {});
assert.equal(root.innerHTML, '', 'missing trend clears container');
renderUsageTrend('firecrawl', {trend: zeros});
assert.ok(root.innerHTML === '', 'missing container is a no-op');
""")

    def test_nice_axis_rounds_peak_to_clean_ticks(self) -> None:
        self.run_console(("niceTrendMax",), r"""
assert.equal(niceTrendMax(0), 2);
assert.equal(niceTrendMax(1), 2);
assert.equal(niceTrendMax(3), 4);
assert.equal(niceTrendMax(5), 10);
assert.equal(niceTrendMax(10), 10);
assert.equal(niceTrendMax(17), 20);
assert.equal(niceTrendMax(400), 400);
assert.equal(niceTrendMax(401), 1000);
assert.equal(niceTrendMax(1200000), 2000000);
""")

    def test_trend_axis_uses_clean_max(self) -> None:
        self.run_console(("formatTrendDate", "niceTrendMax", "renderUsageTrend"), r"""
const days = Array.from({length: 14}, (_, index) => ({date: `2026-12-${String(14 + index).padStart(2, '0')}`, success: index === 3 ? 17 : 0, failed: 0}));
renderUsageTrend('tavily', {trend: days});
assert.ok(root.innerHTML.includes('<span>20</span><span>10</span><span>0</span>'), 'y axis ticks');
assert.ok(root.innerHTML.includes('style="height: 85%"'), 'peak at 17/20');
assert.ok(root.innerHTML.includes('峰值 <b>17</b> 次（12-17）'), 'peak stays actual value');
""")

    def test_range_toggle_rerenders_visible_services(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        functions = []
        for name in ("formatTrendDate", "niceTrendMax", "renderUsageTrend", "setUsageTrendDays"):
            match = re.search(rf"^function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            functions.append(source[start:end])
        harness = r"""
const assert = require('node:assert/strict');
const containers = {'trend-tavily': {innerHTML: ''}, 'trend-firecrawl': {innerHTML: ''}};
const document = {getElementById: id => containers[id] || null};
const fmtNum = value => Number(value).toLocaleString('en-US');
const escapeHtml = value => String(value ?? '');
const localStorage = {store: {}, setItem(key, value) { this.store[key] = value; }};
const TREND_DAYS_KEY = 'mysearch_proxy_trend_days';
let usageTrendDays = 14;
const SERVICE_META = {tavily: {label: 'Tavily'}, firecrawl: {label: 'Firecrawl'}};
const makeTrend = offset => Array.from({length: 30}, (_, index) => ({date: `2026-12-${String(index + 1).padStart(2, '0')}`, success: index + 1 + offset, failed: 0}));
const latestServices = {tavily: {trend: makeTrend(0)}, firecrawl: {trend: makeTrend(1)}};
const latestMySearch = {};
"""
        scenario = r"""
renderUsageTrend('tavily', latestServices.tavily);
assert.equal((containers['trend-tavily'].innerHTML.match(/class="trend-col[ "]/g) || []).length, 14, 'default 14-day window');
setUsageTrendDays(7);
assert.equal(localStorage.store[TREND_DAYS_KEY], '7');
assert.equal(usageTrendDays, 7);
assert.equal((containers['trend-tavily'].innerHTML.match(/class="trend-col[ "]/g) || []).length, 7);
assert.ok(containers['trend-tavily'].innerHTML.includes('近 7 天用量'));
assert.ok(containers['trend-tavily'].innerHTML.includes('7 天合计'));
assert.equal((containers['trend-firecrawl'].innerHTML.match(/class="trend-col[ "]/g) || []).length, 7, 'all visible services re-render');
setUsageTrendDays(30);
assert.equal((containers['trend-tavily'].innerHTML.match(/class="trend-col[ "]/g) || []).length, 30);
assert.ok(containers['trend-tavily'].innerHTML.includes('30 天合计'));
assert.ok(containers['trend-tavily'].innerHTML.includes('aria-pressed="true" onclick="setUsageTrendDays(30)"'));
setUsageTrendDays(12);
assert.equal(usageTrendDays, 30, 'invalid range ignored');
"""
        script = harness + "\n".join(functions) + "\n" + scenario
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_trend_compares_against_previous_equal_window(self) -> None:
        self.run_console(("formatTrendDate", "niceTrendMax", "renderUsageTrend"), r"""
// 60 天：当前 14 天窗口是索引 46..59，上一等长周期是 32..45。
const build = (previousIndex, previousCount, currentIndex, currentCount) => Array.from({length: 60}, (_, index) => ({
  date: `2026-12-${String(index + 1).padStart(2, '0')}`,
  success: index === previousIndex ? previousCount : (index === currentIndex ? currentCount : 0),
  failed: 0,
}));
renderUsageTrend('tavily', {trend: build(32, 10, 46, 14)});
assert.ok(root.innerHTML.includes('14 天合计 <b>14</b> 次'));
assert.ok(root.innerHTML.includes('较前 14 天 <b>↑ 40%</b>'), 'growth against previous 14 days');

renderUsageTrend('tavily', {trend: build(33, 28, 50, 14)});
assert.ok(root.innerHTML.includes('较前 14 天 <b>↓ 50%</b>'), 'decline against previous 14 days');

renderUsageTrend('tavily', {trend: build(40, 5, 55, 5)});
assert.ok(root.innerHTML.includes('较前 14 天 <b>→ 持平</b>'), 'flat delta');

renderUsageTrend('tavily', {trend: build(40, 0, 55, 5)});
assert.ok(!root.innerHTML.includes('较前'), 'zero previous window has no baseline');

renderUsageTrend('tavily', {trend: Array.from({length: 14}, (_, index) => ({date: `2026-12-${index + 1}`, success: index === 13 ? 5 : 0, failed: 0}))});
assert.ok(!root.innerHTML.includes('较前'), 'missing previous window shows no delta');

// 切换窗口后环比按所选天数重新对齐：7 天窗口对比紧邻的前 7 天（索引 46..52 vs 53..59）。
usageTrendDays = 7;
renderUsageTrend('tavily', {trend: build(46, 4, 55, 8)});
assert.ok(root.innerHTML.includes('较前 7 天 <b>↑ 100%</b>'));
""")

    def test_social_trend_renders_and_range_toggle_rerenders_it(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertIn('id="trend-social" class="usage-trend-shell"', source)
        self.assertIn("renderUsageTrend('social', social);", source)
        self.assertIn("renderUsageTrend('social', latestSocial);", source)
        functions = []
        for name in ("formatTrendDate", "niceTrendMax", "renderUsageTrend", "setUsageTrendDays"):
            match = re.search(rf"^function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            functions.append(source[start:end])
        harness = r"""
const assert = require('node:assert/strict');
const containers = {'trend-social': {innerHTML: ''}};
const document = {getElementById: id => containers[id] || null};
const fmtNum = value => Number(value).toLocaleString('en-US');
const escapeHtml = value => String(value ?? '');
const localStorage = {store: {}, setItem(key, value) { this.store[key] = value; }};
const TREND_DAYS_KEY = 'mysearch_proxy_trend_days';
let usageTrendDays = 14;
const SERVICE_META = {tavily: {label: 'Tavily'}};
const latestServices = {};
const latestMySearch = {};
const latestSocial = {trend: Array.from({length: 30}, (_, index) => ({
  date: `2026-12-${String(index + 1).padStart(2, '0')}`, success: index === 29 ? 6 : 0, failed: 0,
}))};
"""
        scenario = r"""
renderUsageTrend('social', latestSocial);
assert.equal((containers['trend-social'].innerHTML.match(/class="trend-col[ "]/g) || []).length, 14);
assert.ok(containers['trend-social'].innerHTML.includes('14 天合计 <b>6</b> 次'));
setUsageTrendDays(7);
assert.equal((containers['trend-social'].innerHTML.match(/class="trend-col[ "]/g) || []).length, 7, 'social trend follows range toggle');
"""
        script = harness + "\n".join(functions) + "\n" + scenario
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_format_trend_date_shortens_iso_dates(self) -> None:
        self.run_console(("formatTrendDate",), r"""
assert.equal(formatTrendDate('2026-12-27'), '12-27');
assert.equal(formatTrendDate(''), '');
assert.equal(formatTrendDate(null), '');
""")


if __name__ == "__main__":
    unittest.main()
