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
const TREND_MODE_KEY = 'mysearch_proxy_trend_mode';
let usageTrendDays = 14;
let usageTrendMode = 'daily';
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
        self.run_console(("formatTrendDate", "niceTrendMax", "renderTrendRangeButtons", "renderUsageTrend"), r"""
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
assert.ok(html.includes('平均 <b>1</b> 次/日'), 'average per day');
assert.ok(html.includes('style="height: 100%"'), 'peak column at full height');
assert.ok(html.includes('style="height: 40%"'), 'second column at 40%');
assert.equal((html.match(/trend-seg-fail/g) || []).length, 1, 'single failure segment');
assert.equal((html.match(/trend-seg-ok/g) || []).length, 2, 'two success segments');
assert.ok(html.includes('aria-label="12-19：成功 9，失败 1"'), 'accessible column label');
assert.ok(html.includes('data-tip="2026-12-19 · 共 10 次 · 成功 9 · 失败 1"'), 'tooltip payload');
assert.ok(html.includes('role="tooltip"'), 'tooltip host');
assert.ok(html.includes('trend-swatch-ok') && html.includes('trend-swatch-fail'), 'legend');
assert.ok(html.includes('aria-label="近 14 天每日调用量柱状图"'), 'chart group label');
assert.equal((html.match(/is-clickable/g) || []).length, 14, 'daily columns are clickable');
assert.ok(html.includes(`onclick="openUsageLogs({ service: 'tavily', date: '2026-12-19' })"`), 'clicking a day opens usage logs scoped to that date');
assert.equal((html.match(/class="usage-logs-cell-link trend-table-date"/g) || []).length, 14, 'daily table date cells are clickable');
assert.ok(html.includes(`<tr><td><button type="button" class="usage-logs-cell-link trend-table-date" title="查看当日调用日志" onclick="openUsageLogs({ service: 'tavily', date: '2026-12-19' })">2026-12-19</button></td><td>9</td><td>1</td><td>10</td><td>90%</td></tr>`), 'daily table date cell drills into that date');
assert.ok(html.includes('<td>0</td><td>0</td><td>0</td><td>—</td></tr>'), 'empty day rate is an em dash');
assert.ok(!html.includes('NaN'), 'no NaN in output');
""")

    def test_hourly_tooltip_includes_utc_when_local_timezone_differs(self) -> None:
        self.run_console(("formatTrendDate", "niceTrendMax", "formatTrendHour", "formatTrendHourStamp", "renderTrendRangeButtons", "renderUsageTrend"), r"""
process.env.TZ = 'Asia/Shanghai';
usageTrendMode = 'hourly';
const hours = Array.from({length: 24}, (_, index) => {
  const hour = `2026-12-27T${String(index).padStart(2, '0')}:00Z`;
  if (index === 5) return {hour, success: 8, failed: 2, total: 10};
  return {hour, success: 0, failed: 0, total: 0};
});
renderUsageTrend('tavily', {hourly: hours});
const html = root.innerHTML;
assert.ok(html.includes('data-tip="12-27 13:00（UTC 12-27 05:00） · 共 10 次 · 成功 8 · 失败 2"'), 'hourly tooltip shows UTC when local differs');
assert.ok(html.includes('aria-label="12-27 13:00：成功 8，失败 2"'), 'local aria label unchanged');
assert.ok(html.includes(`onclick="openUsageLogs({ service: 'tavily', hour: '2026-12-27T05' })"`), 'drill uses UTC hour key');
assert.ok(html.includes('12-27 13:00</button>'), 'table shows local hour text');
""")

    def test_trend_empty_and_missing_states(self) -> None:
        self.run_console(("formatTrendDate", "niceTrendMax", "renderTrendRangeButtons", "renderUsageTrend"), r"""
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
        self.run_console(("formatTrendDate", "niceTrendMax", "renderTrendRangeButtons", "renderUsageTrend"), r"""
const days = Array.from({length: 14}, (_, index) => ({date: `2026-12-${String(14 + index).padStart(2, '0')}`, success: index === 3 ? 17 : 0, failed: 0}));
renderUsageTrend('tavily', {trend: days});
assert.ok(root.innerHTML.includes('<span>20</span><span>10</span><span>0</span>'), 'y axis ticks');
assert.ok(root.innerHTML.includes('style="height: 85%"'), 'peak at 17/20');
assert.ok(root.innerHTML.includes('峰值 <b>17</b> 次（12-17）'), 'peak stays actual value');
""")

    def test_range_toggle_rerenders_visible_services(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        functions = []
        for name in ("formatTrendDate", "niceTrendMax", "renderTrendRangeButtons", "renderUsageTrend", "rerenderTrendCards", "setUsageTrendDays"):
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
const TREND_MODE_KEY = 'mysearch_proxy_trend_mode';
let usageTrendDays = 14;
let usageTrendMode = 'daily';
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
        self.run_console(("formatTrendDate", "niceTrendMax", "renderTrendRangeButtons", "renderUsageTrend"), r"""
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
        for name in ("formatTrendDate", "niceTrendMax", "renderTrendRangeButtons", "renderUsageTrend", "rerenderTrendCards", "setUsageTrendDays"):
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
const TREND_MODE_KEY = 'mysearch_proxy_trend_mode';
let usageTrendDays = 14;
let usageTrendMode = 'daily';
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

    def test_hourly_mode_renders_local_columns_and_switches_between_views(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        functions = []
        names = (
            "formatTrendDate", "niceTrendMax", "formatTrendHour", "formatTrendHourStamp",
            "renderTrendRangeButtons", "renderUsageTrend", "rerenderTrendCards",
            "setUsageTrendDays", "setUsageTrendMode",
        )
        for name in names:
            match = re.search(rf"^function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            functions.append(source[start:end])
        harness = r"""
const assert = require('node:assert/strict');
process.env.TZ = 'UTC';
const containers = {'trend-tavily': {innerHTML: ''}, 'trend-overview': {innerHTML: ''}};
const document = {getElementById: id => containers[id] || null};
const fmtNum = value => Number(value).toLocaleString('en-US');
const escapeHtml = value => String(value ?? '');
const localStorage = {store: {}, setItem(key, value) { this.store[key] = value; }};
const TREND_DAYS_KEY = 'mysearch_proxy_trend_days';
const TREND_MODE_KEY = 'mysearch_proxy_trend_mode';
let usageTrendDays = 14;
let usageTrendMode = 'daily';
const SERVICE_META = {tavily: {label: 'Tavily'}};
const makeHourly = () => Array.from({length: 24}, (_, index) => {
  const hour = `2026-12-27T${String(index).padStart(2, '0')}:00Z`;
  if (index === 5) return {hour, success: 8, failed: 2, total: 10};
  if (index === 23) return {hour, success: 3, failed: 0, total: 3};
  return {hour, success: 0, failed: 0, total: 0};
});
const makeTrend = () => Array.from({length: 14}, (_, index) => ({
  date: `2026-12-${String(14 + index).padStart(2, '0')}`, success: index === 13 ? 4 : 0, failed: 0,
}));
const latestServices = {tavily: {trend: makeTrend(), hourly: makeHourly()}};
const latestOverview = {trend: makeTrend(), hourly: makeHourly()};
"""
        scenario = r"""
renderUsageTrend('tavily', latestServices.tavily);
assert.ok(containers['trend-tavily'].innerHTML.includes('14 天合计'));
assert.ok(containers['trend-tavily'].innerHTML.includes('aria-pressed="false" onclick="setUsageTrendMode(\'hourly\')">24 小时'));

setUsageTrendMode('hourly');
assert.equal(usageTrendMode, 'hourly');
assert.equal(localStorage.store[TREND_MODE_KEY], 'hourly');
const hourly = containers['trend-tavily'].innerHTML;
assert.equal((hourly.match(/class="trend-col[ "]/g) || []).length, 24, '24 hourly columns');
assert.ok(hourly.includes('近 24 小时用量'));
assert.ok(hourly.includes('24 小时合计 <b>13</b> 次'));
assert.ok(hourly.includes('成功率 <b>85%</b>'));
assert.ok(hourly.includes('失败 <b>2</b> 次'));
assert.ok(hourly.includes('峰值 <b>10</b> 次（12-27 05:00）'));
assert.ok(hourly.includes('平均 <b>0.5</b> 次/小时'), 'average per hour');
assert.ok(hourly.includes('aria-label="近 24 小时每小时调用量柱状图"'));
assert.ok(hourly.includes('aria-label="12-27 05:00：成功 8，失败 2"'));
assert.ok(hourly.includes('data-tip="12-27 05:00 · 共 10 次 · 成功 8 · 失败 2"'));
assert.ok(hourly.includes('<th scope="col">时间</th>'));
assert.ok(hourly.includes('<tr><td><button type="button" class="usage-logs-cell-link trend-table-date" title="查看该小时调用日志" onclick="openUsageLogs({ service: \'tavily\', hour: \'2026-12-27T05\' })">12-27 05:00</button></td><td>8</td><td>2</td><td>10</td><td>80%</td></tr>'));
assert.ok(!hourly.includes('较前'), 'hourly view has no day-over-day delta');
assert.ok(hourly.includes('aria-pressed="true" onclick="setUsageTrendMode(\'hourly\')"'));
assert.ok(hourly.includes('aria-pressed="false" onclick="setUsageTrendDays(14)"'));
assert.ok(hourly.includes('<span>00:00</span><span>12:00</span><span>23:00</span>'), 'local hour axis labels');
assert.equal((hourly.match(/is-clickable/g) || []).length, 24, 'hourly columns are clickable');
assert.ok(hourly.includes(`onclick="openUsageLogs({ service: 'tavily', hour: '2026-12-27T05' })"`), 'hourly bars drill into that UTC hour logs');
assert.equal((hourly.match(/class="usage-logs-cell-link trend-table-date"/g) || []).length, 24, 'hourly table dates are clickable');
assert.ok(!hourly.includes('NaN') && !hourly.includes('undefined'));
assert.ok(containers['trend-overview'].innerHTML.includes('全站近 24 小时用量'), 'all visible cards follow mode');
assert.ok(containers['trend-overview'].innerHTML.includes(`onclick="openUsageLogs({ service: 'all', hour: '2026-12-27T05' })"`), 'overview hourly bars open all-service logs');
assert.ok(containers['trend-overview'].innerHTML.includes('24 小时合计 <b>13</b> 次'));

setUsageTrendDays(7);
assert.equal(usageTrendMode, 'daily');
assert.equal(localStorage.store[TREND_MODE_KEY], 'daily');
assert.equal(localStorage.store[TREND_DAYS_KEY], '7');
assert.equal((containers['trend-tavily'].innerHTML.match(/class="trend-col[ "]/g) || []).length, 7);
assert.ok(containers['trend-tavily'].innerHTML.includes('近 7 天用量'));
assert.ok(containers['trend-overview'].innerHTML.includes("openUsageLogs({ service: 'all', date: '2026-12-27' })"), 'overview daily bars open all-service logs');

setUsageTrendMode('hourly');
setUsageTrendMode('weekly');
assert.equal(usageTrendMode, 'hourly', 'invalid mode ignored');

renderUsageTrend('tavily', {hourly: makeHourly().map(({hour}) => ({hour, success: 0, failed: 0, total: 0}))});
const empty = containers['trend-tavily'].innerHTML;
assert.ok(empty.includes('近 24 小时暂无调用记录'));
assert.ok(!empty.includes('trend-col'), 'no columns when hourly window is empty');
assert.ok(empty.includes('onclick="setUsageTrendMode(\'hourly\')"'), 'empty state keeps view switch');
assert.ok(empty.includes('onclick="setUsageTrendDays(7)"'), 'empty state keeps range switch');

renderUsageTrend('tavily', {trend: makeTrend()});
assert.equal(containers['trend-tavily'].innerHTML, '', 'missing hourly payload clears container in hourly mode');
"""
        script = harness + "\n".join(functions) + "\n" + scenario
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_hourly_view_compares_last_24h_with_previous_24h(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        functions = []
        names = (
            "formatTrendDate", "niceTrendMax", "formatTrendHour", "formatTrendHourStamp",
            "renderTrendRangeButtons", "renderUsageTrend", "rerenderTrendCards",
            "setUsageTrendDays", "setUsageTrendMode",
        )
        for name in names:
            match = re.search(rf"^function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            functions.append(source[start:end])
        harness = r"""
const assert = require('node:assert/strict');
process.env.TZ = 'UTC';
const root = { innerHTML: '' };
const document = { getElementById: id => (id === 'trend-tavily' ? root : null) };
const fmtNum = value => Number(value).toLocaleString('en-US');
const escapeHtml = value => String(value ?? '');
const localStorage = { store: {}, setItem(key, value) { this.store[key] = value; } };
const TREND_DAYS_KEY = 'mysearch_proxy_trend_days';
const TREND_MODE_KEY = 'mysearch_proxy_trend_mode';
let usageTrendDays = 14;
let usageTrendMode = 'hourly';
const makeHours = (previousTotal, currentTotal) => Array.from({length: 48}, (_, index) => {
  const hour = new Date(Date.UTC(2026, 11, 26, 0) + index * 3600 * 1000).toISOString().replace('.000Z', 'Z');
  const total = index < 24 ? (index === 23 ? previousTotal : 0) : (index === 47 ? currentTotal : 0);
  return {hour, success: total, failed: 0, total};
});
"""
        scenario = r"""
renderUsageTrend('tavily', {hourly: makeHours(10, 15)});
assert.equal((root.innerHTML.match(/class="trend-col[ "]/g) || []).length, 24, 'shows only the latest 24 hours');
assert.ok(root.innerHTML.includes('24 小时合计 <b>15</b> 次'));
assert.ok(root.innerHTML.includes('较前 24 小时 <b>↑ 50%</b>'), 'growth against previous 24 hours');
assert.ok(root.innerHTML.includes('近 24 小时用量'));

renderUsageTrend('tavily', {hourly: makeHours(28, 14)});
assert.ok(root.innerHTML.includes('较前 24 小时 <b>↓ 50%</b>'), 'decline against previous 24 hours');

renderUsageTrend('tavily', {hourly: makeHours(5, 5)});
assert.ok(root.innerHTML.includes('较前 24 小时 <b>→ 持平</b>'), 'flat delta');

renderUsageTrend('tavily', {hourly: makeHours(0, 5)});
assert.ok(!root.innerHTML.includes('较前'), 'zero previous 24 hours has no baseline');
assert.ok(root.innerHTML.includes('24 小时合计 <b>5</b> 次'));

// 只有 24 小时（旧后端 / 测试数据）时不显示环比。
renderUsageTrend('tavily', {hourly: makeHours(10, 15).slice(-24)});
assert.ok(!root.innerHTML.includes('较前'), '24-hour payload has no previous window');
"""
        script = harness + "\n".join(functions) + "\n" + scenario
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_previous_period_ghost_bars_and_tooltips(self) -> None:
        self.run_console((
            "formatTrendDate", "niceTrendMax", "formatTrendHour", "formatTrendHourStamp",
            "renderTrendRangeButtons", "renderUsageTrend",
        ), r"""
// 60 天：当前 14 天窗口索引 46..59，上一周期索引 32..45。
const build = (previousIndex, previousCount, currentIndex, currentCount) => Array.from({length: 60}, (_, index) => ({
  date: `2026-12-${String(index + 1).padStart(2, '0')}`,
  success: index === previousIndex ? previousCount : (index === currentIndex ? currentCount : 0),
  failed: 0,
}));
renderUsageTrend('tavily', {trend: build(32, 10, 46, 14)});
const html = root.innerHTML;
assert.ok(html.includes('class="trend-columns has-prev"'), 'columns narrowed for ghost comparison');
assert.equal((html.match(/class="trend-ghost"/g) || []).length, 1, 'one ghost bar for the previous-period day');
assert.ok(html.includes('class="trend-ghost" style="height: 50%"'), 'ghost height against shared axis (10/20)');
assert.ok(html.includes('trend-swatch-prev'), 'legend includes previous-period swatch');
assert.ok(html.includes('</i>上期</span>'));
assert.ok(html.includes('空心柱为上一周期同日调用量'));
assert.ok(html.includes('aria-label="12-47：成功 14，失败 0，上期同日 10 次"'), 'aria label carries previous value');
assert.ok(html.includes('data-tip="2026-12-47 · 共 14 次 · 成功 14 · 失败 0 · 上期同日 10 次"'), 'tooltip carries previous value');
assert.ok(html.includes('<span>20</span><span>10</span><span>0</span>'), 'axis covers previous peak too');
assert.ok(html.includes('style="height: 70%"'), 'current bar at 14/20');
assert.ok(html.includes('<th scope="col">上期</th>'), 'data table gains previous column');
assert.ok(html.includes(`<tr><td><button type="button" class="usage-logs-cell-link trend-table-date" title="查看当日调用日志" onclick="openUsageLogs({ service: 'tavily', date: '2026-12-47' })">2026-12-47</button></td><td>14</td><td>0</td><td>14</td><td>100%</td><td>10</td></tr>`), 'table row carries previous value');

// 上期为 0 时不画空心柱、不加图例、不出现在 tooltip。
renderUsageTrend('tavily', {trend: build(40, 0, 55, 5)});
const empty = root.innerHTML;
assert.ok(!empty.includes('trend-ghost'));
assert.ok(!empty.includes('has-prev'));
assert.ok(!empty.includes('trend-swatch-prev'));
assert.ok(!empty.includes('上期'));
assert.equal((empty.match(/<th scope="col">/g) || []).length, 5, 'table keeps 5 columns without previous period');

// 上一周期峰值高于当前时，坐标轴以两者最大值取整。
renderUsageTrend('tavily', {trend: build(33, 28, 50, 14)});
assert.ok(root.innerHTML.includes('class="trend-ghost" style="height: 70%"'), 'ghost 28/40');
assert.ok(root.innerHTML.includes('<span>40</span><span>20</span><span>0</span>'), 'axis max from previous peak');

// 24 小时视图同样画上期（前 24 小时同时段）空心柱。
usageTrendMode = 'hourly';
const makeHours = (previousTotal, currentTotal) => Array.from({length: 48}, (_, index) => {
  const hour = new Date(Date.UTC(2026, 11, 26, 0) + index * 3600 * 1000).toISOString().replace('.000Z', 'Z');
  const total = index < 24 ? (index === 23 ? previousTotal : 0) : (index === 47 ? currentTotal : 0);
  return {hour, success: total, failed: 0, total};
});
renderUsageTrend('tavily', {hourly: makeHours(10, 15)});
const hourly = root.innerHTML;
assert.ok(hourly.includes('class="trend-columns has-prev"'));
assert.ok(hourly.includes('class="trend-ghost" style="height: 50%"'));
assert.ok(hourly.includes('上期同小时 10 次'));
assert.ok(hourly.includes('空心柱为前 24 小时同时段调用量'));
assert.equal((hourly.match(/<th scope="col">/g) || []).length, 6, 'hourly table also carries previous column');
usageTrendMode = 'daily';
""")

    def test_trend_hour_labels_convert_to_local_timezone(self) -> None:
        self.run_console(("formatTrendHour", "formatTrendHourStamp"), r"""
process.env.TZ = 'Asia/Shanghai';
assert.equal(formatTrendHour('2026-12-27T18:00Z'), '02:00');
assert.equal(formatTrendHourStamp('2026-12-27T18:00Z'), '12-28 02:00');
process.env.TZ = 'UTC';
assert.equal(formatTrendHour('2026-12-27T18:00Z'), '18:00');
assert.equal(formatTrendHourStamp('2026-12-27T18:00Z'), '12-27 18:00');
assert.equal(formatTrendHour('not-a-date'), '');
assert.equal(formatTrendHourStamp(''), '');
""")

    def test_format_trend_date_shortens_iso_dates(self) -> None:
        self.run_console(("formatTrendDate",), r"""
assert.equal(formatTrendDate('2026-12-27'), '12-27');
assert.equal(formatTrendDate(''), '');
assert.equal(formatTrendDate(null), '');
""")


if __name__ == "__main__":
    unittest.main()
