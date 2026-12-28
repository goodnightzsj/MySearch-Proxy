"""总览「近 28 天活跃度」热力图（星期 × 小时）回归测试。"""

from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
CONSOLE = REPO_ROOT / "proxy/static/js/console.js"
CSS = REPO_ROOT / "proxy/static/css/console.css"

HARNESS = r"""
const assert = require('node:assert/strict');
const root = { innerHTML: '' };
const document = { getElementById: id => (id === 'heatmap-overview' ? root : null) };
const fmtNum = value => Number(value).toLocaleString('en-US');
const escapeHtml = value => String(value ?? '')
  .replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;').replaceAll("'", '&#39;');
"""

FUNCTIONS = ("getLocalHeatmapCells", "renderUsageHeatmap", "handleHeatmapKey")


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleHeatmapTests(unittest.TestCase):
    def run_console(self, scenario: str) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        functions = []
        for name in FUNCTIONS:
            match = re.search(rf"^function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            functions.append(source[start:end])
        script = HARNESS + "\n".join(functions) + "\n" + scenario
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_local_cells_rotate_by_timezone(self) -> None:
        self.run_console(r"""
process.env.TZ = 'UTC';
const utc = getLocalHeatmapCells([
  {weekday: 2, hour: 5, success: 3, failed: 1},
  {weekday: 6, hour: 23, success: 1, failed: 0},
]);
assert.equal(utc.length, 168);
assert.deepEqual(utc[2 * 24 + 5], {success: 3, failed: 1, total: 4});
assert.deepEqual(utc[6 * 24 + 23], {success: 1, failed: 0, total: 1});
assert.equal(utc.reduce((sum, cell) => sum + cell.total, 0), 5);

process.env.TZ = 'Asia/Shanghai';
const shanghai = getLocalHeatmapCells([
  {weekday: 6, hour: 18, success: 2, failed: 0},  // 周日 18:00 UTC -> 周一 02:00
  {weekday: 0, hour: 23, success: 1, failed: 1},  // 周一 23:00 UTC -> 周二 07:00
  {weekday: 6, hour: 15, success: 4, failed: 0},  // 周日 15:00 UTC -> 周日 23:00
]);
assert.deepEqual(shanghai[0 * 24 + 2], {success: 2, failed: 0, total: 2});
assert.deepEqual(shanghai[1 * 24 + 7], {success: 1, failed: 1, total: 2});
assert.deepEqual(shanghai[6 * 24 + 23], {success: 4, failed: 0, total: 4});

process.env.TZ = 'Asia/Kolkata';
const kolkata = getLocalHeatmapCells([
  {weekday: 3, hour: 18, success: 1, failed: 0},  // +5:30 -> 周四 23:30，落在 23 点格
  {weekday: 3, hour: 19, success: 1, failed: 0},  // +5:30 -> 周五 00:30，落在周五 0 点格
]);
assert.equal(kolkata[3 * 24 + 23].total, 1);
assert.equal(kolkata[4 * 24 + 0].total, 1);

process.env.TZ = 'UTC';
const bad = getLocalHeatmapCells([{weekday: 9, hour: 1}, {weekday: 1, hour: 24}, null, 'x']);
assert.equal(bad.reduce((sum, cell) => sum + cell.total, 0), 0);
assert.equal(getLocalHeatmapCells(null).length, 168);
""")

    def test_heatmap_renders_168_cells_levels_summary_and_tooltips(self) -> None:
        self.run_console(r"""
process.env.TZ = 'UTC';
const cells = [];
for (let weekday = 0; weekday < 7; weekday += 1) {
  for (let hour = 0; hour < 24; hour += 1) {
    cells.push({weekday, hour, success: 0, failed: 0, total: 0});
  }
}
cells[2 * 24 + 5] = {weekday: 2, hour: 5, success: 3, failed: 1, total: 4};   // 周三 05:00 峰值 -> l4
cells[0 * 24 + 0] = {weekday: 0, hour: 0, success: 1, failed: 0, total: 1};   // 25% -> l1
cells[4 * 24 + 12] = {weekday: 4, hour: 12, success: 2, failed: 0, total: 2}; // 50% -> l2
cells[5 * 24 + 18] = {weekday: 5, hour: 18, success: 3, failed: 0, total: 3}; // 75% -> l3
renderUsageHeatmap('overview', {heatmap: cells});
const html = root.innerHTML;
assert.equal((html.match(/class="heat-cell is-l/g) || []).length, 168, '7 x 24 cells');
assert.equal((html.match(/class="heat-cell is-l0"/g) || []).length, 164);
assert.equal((html.match(/class="heat-cell is-l1"/g) || []).length, 1);
assert.equal((html.match(/class="heat-cell is-l2"/g) || []).length, 1);
assert.equal((html.match(/class="heat-cell is-l3"/g) || []).length, 1);
assert.equal((html.match(/class="heat-cell is-l4"/g) || []).length, 1);
assert.ok(html.includes('28 天合计 <b>10</b> 次'));
assert.ok(html.includes('最活跃时段 <b>周三 05:00</b>（4 次）'));
assert.ok(html.includes('aria-label="周三 05:00：共 4 次（成功 3，失败 1）"'));
assert.ok(html.includes('data-tip="周三 05:00 · 共 4 次 · 成功 3 · 失败 1"'));
assert.ok(html.includes('aria-label="近 28 天按星期与小时的调用热力图"'));
assert.ok(html.includes('onkeydown="handleHeatmapKey(event)"'));
assert.ok(html.includes('<span class="heat-day" aria-hidden="true">周一</span>'));
assert.ok(html.includes('>00:00</span>') && html.includes('>06:00</span>') && html.includes('>12:00</span>') && html.includes('>18:00</span>'));
assert.ok(html.includes('heat-legend') && html.includes('heat-swatch is-l4'));
assert.ok(html.includes('role="tooltip"'));
assert.ok(html.includes('tabindex="0"') && html.includes('tabindex="-1"'));
assert.ok(!html.includes('NaN') && !html.includes('undefined'));

renderUsageHeatmap('overview', {heatmap: cells.map(cell => ({...cell, success: 0, failed: 0, total: 0}))});
assert.ok(root.innerHTML.includes('近 28 天暂无调用记录'));
assert.ok(!root.innerHTML.includes('heat-cell'));
renderUsageHeatmap('overview', {});
assert.equal(root.innerHTML, '');
""")

    def test_heatmap_data_table_lists_nonzero_slots_in_grid_order(self) -> None:
        self.run_console(r"""
process.env.TZ = 'UTC';
const cells = [];
for (let weekday = 0; weekday < 7; weekday += 1) {
  for (let hour = 0; hour < 24; hour += 1) {
    cells.push({weekday, hour, success: 0, failed: 0, total: 0});
  }
}
cells[4 * 24 + 12] = {weekday: 4, hour: 12, success: 2, failed: 0, total: 2};
cells[0 * 24 + 0] = {weekday: 0, hour: 0, success: 1, failed: 0, total: 1};
cells[2 * 24 + 5] = {weekday: 2, hour: 5, success: 3, failed: 1, total: 4};
renderUsageHeatmap('overview', {heatmap: cells});
const html = root.innerHTML;
assert.ok(html.includes('查看数据表（3 个非零时段）'));
const table = html.slice(html.indexOf('<details'));
assert.ok(table.includes('<th scope="col">星期</th>'));
assert.ok(table.includes('<th scope="col">小时</th>'));
assert.ok(table.includes('<th scope="col">合计</th>'));
const rows = [...table.matchAll(/<tr><td>(.*?)<\/td><td>(.*?)<\/td><td>(.*?)<\/td><td>(.*?)<\/td><td>(.*?)<\/td><\/tr>/g)];
assert.equal(rows.length, 3);
assert.deepEqual(rows.map(r => r.slice(1)), [
  ['周一', '00:00', '1', '0', '1'],
  ['周三', '05:00', '3', '1', '4'],
  ['周五', '12:00', '2', '0', '2'],
]);
assert.ok(!table.includes('周二'), 'zero slots are omitted from the table');
assert.ok(!table.includes('NaN') && !table.includes('undefined'));
""")

    def test_heatmap_keyboard_navigation(self) -> None:
        self.run_console(r"""
const cells = Array.from({length: 168}, (_, index) => ({
  index,
  tabIndex: index === 0 ? 0 : -1,
  focused: false,
  focus() { this.focused = true; },
  closest(selector) { return selector === '.heat-grid' ? grid : null; },
}));
const grid = {querySelectorAll: selector => (selector === '.heat-cell' ? cells : [])};
let prevented = 0;
const press = (target, key) => handleHeatmapKey({key, target, preventDefault() { prevented += 1; }});
assert.equal(press(cells[0], 'ArrowRight'), true);
assert.equal(cells[1].tabIndex, 0);
assert.equal(cells[0].tabIndex, -1);
assert.equal(cells[1].focused, true);
press(cells[1], 'ArrowDown');
assert.equal(cells[25].tabIndex, 0);
press(cells[25], 'ArrowUp');
assert.equal(cells[1].tabIndex, 0);
press(cells[1], 'End');
assert.equal(cells[23].tabIndex, 0);
press(cells[23], 'Home');
assert.equal(cells[0].tabIndex, 0);
press(cells[0], 'ArrowLeft');
assert.equal(cells[167].tabIndex, 0);
press(cells[167], 'ArrowRight');
assert.equal(cells[0].tabIndex, 0);
press(cells[0], 'ArrowUp');
assert.equal(cells[144].tabIndex, 0);
assert.equal(prevented, 8);
assert.equal(handleHeatmapKey({key: 'a', target: cells[0], preventDefault() {}}), false);
""")

    def test_heatmap_markup_and_styles_present(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertIn('<div id="heatmap-overview" class="usage-heatmap-shell"></div>', source)
        self.assertIn('<div id="heatmap-${service}" class="usage-heatmap-shell"></div>', source)
        self.assertIn('<div id="heatmap-social" class="usage-heatmap-shell"></div>', source)
        self.assertIn('<div id="heatmap-mysearch" class="usage-heatmap-shell"></div>', source)
        self.assertIn("renderUsageHeatmap('overview', latestOverview);", source)
        self.assertIn("renderUsageHeatmap(service, payload);", source)
        self.assertIn("renderUsageHeatmap('social', social);", source)
        self.assertIn("renderUsageHeatmap('mysearch', mysearch || {});", source)
        self.assertIn('<div class="trend-table-wrap" tabindex="0" role="region" aria-label="活跃度热力图数据表">', source)
        self.assertIn('<div class="trend-table-wrap" tabindex="0" role="region" aria-label="用量趋势数据表">', source)
        self.assertIn(".usage-trend-card, .usage-heatmap-card", source)
        css = CSS.read_text(encoding="utf-8")
        for token in (
            ".usage-heatmap-card {",
            ".heat-grid {",
            ".heat-cell {",
            ".heat-cell.is-l4",
            ".heat-swatch.is-l0",
            "--heat-4: rgba(15, 125, 90, 0.92);",
            "--heat-4: rgba(47, 184, 120, 0.94);",
            "  .heat-grid {\n    grid-template-columns: 26px repeat(24, minmax(0, 1fr));",
            ".trend-table-wrap:focus-visible {",
        ):
            self.assertIn(token, css)


    def test_mobile_rules_live_in_720_media_block(self) -> None:
        css = CSS.read_text(encoding="utf-8")

        def block(start_marker: str) -> str:
            start = css.index(start_marker)
            depth = 0
            for index in range(start, len(css)):
                char = css[index]
                if char == "{":
                    depth += 1
                elif char == "}":
                    depth -= 1
                    if depth == 0:
                        return css[start:index + 1]
            raise AssertionError(f"unbalanced block for {start_marker}")

        media_720 = block("@media (max-width: 720px) {")
        container = block("@container key-list (max-width: 800px) {")
        for token in (".heat-grid {", "grid-auto-rows: 14px;", ".trend-plot {", "height: 104px;", ".usage-trend-card,"):
            self.assertIn(token, media_720)
        self.assertNotIn(".usage-trend-card", container)
        self.assertNotIn(".heat-grid", container)


if __name__ == "__main__":
    unittest.main()
