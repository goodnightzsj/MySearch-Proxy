"""Token 当前筛选 CSV 导出前端测试。"""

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
const toasts = [];
const showToast = (message, type) => toasts.push({message, type});
let payload = {tokens: []};
let filteredTokens = [];
const getServicePayload = () => payload;
const getFilteredTokens = () => filteredTokens;
const utcDateString = () => '2027-01-01';
const created = [];
const revoked = [];
let capturedBlob = null;
globalThis.Blob = class TestBlob {
  constructor(parts, options) { this.parts = parts; this.options = options; }
};
const URL = {
  createObjectURL(blob) { capturedBlob = blob; return 'blob:test-url'; },
  revokeObjectURL(url) { revoked.push(url); },
};
const document = {
  createElement(tag) {
    return {
      tag, href: '', download: '', appended: false, removed: false, clicked: false,
      click() { this.clicked = true; },
      remove() { this.removed = true; },
    };
  },
  body: { appendChild(element) { element.appended = true; created.push(element); } },
};
"""

FUNCTIONS = ("csvSafeCell", "buildTokensCsv", "exportFilteredTokens", "formatSuccessRate", "maskToken")


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleTokenExportTests(unittest.TestCase):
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

    def test_build_tokens_csv_contains_header_rows_and_masked_values(self) -> None:
        self.run_console(r"""
const csv = buildTokensCsv('firecrawl', [
  {id: 4, service: 'firecrawl', name: '内容团队', token: 'fc-token-secret-123456',
   stats: {today_success: 8, today_failed: 2, month_success: 40, month_failed: 10, hour_count: 3},
   created_at: '2026-12-01 00:00:00'},
  {id: 5, service: 'firecrawl', name: '=evil', token: 'short',
   stats: {}, created_at: '2026-12-02 00:00:00'},
]);
const lines = csv.trimEnd().split('\r\n');
assert.equal(lines[0], 'id,service,name,token_masked,today_success,today_failed,today_success_rate,month_success,month_failed,month_success_rate,hour_count,created_at');
assert.equal(lines.length, 3);
assert.equal(lines[1], "4,firecrawl,内容团队,fc-to****3456,8,2,80%,40,10,80%,3,2026-12-01 00:00:00");
assert.ok(lines[2].startsWith("5,firecrawl,'=evil,****"), lines[2]);
assert.ok(lines[2].endsWith(',0,0,,0,0,,0,2026-12-02 00:00:00'), lines[2]);
assert.ok(!csv.includes('fc-token-secret-123456'), 'plaintext token must not leak into csv');
""")

    def test_export_filtered_tokens_downloads_bom_csv_and_reports_toast(self) -> None:
        self.run_console(r"""
filteredTokens = [
  {id: 1, service: 'tavily', name: 'A', token: 'tv-aaaaaaaaaaaaaaaa', stats: {today_success: 1, today_failed: 0}},
  {id: 2, service: 'tavily', name: 'B', token: 'tv-bbbbbbbbbbbbbbbb', stats: {}},
];
exportFilteredTokens('tavily');
assert.ok(capturedBlob, 'blob created');
const text = capturedBlob.parts.join('');
assert.ok(text.startsWith('﻿id,service,name,token_masked'), text.slice(0, 40));
assert.equal(capturedBlob.options.type, 'text/csv;charset=utf-8');
assert.equal(created.length, 1);
const link = created[0];
assert.equal(link.download, 'mysearch-tokens-tavily-2027-01-01.csv');
assert.ok(link.appended && link.clicked && link.removed);
assert.deepEqual(revoked, ['blob:test-url']);
assert.deepEqual(toasts.at(-1), {message: '已导出 2 个 Token', type: 'success'});
""")

    def test_export_filtered_tokens_warns_when_filter_is_empty(self) -> None:
        self.run_console(r"""
filteredTokens = [];
exportFilteredTokens('tavily');
assert.equal(created.length, 0);
assert.equal(capturedBlob, null);
assert.deepEqual(toasts.at(-1), {message: '当前筛选没有可导出的 Token', type: 'warn'});
""")

    def test_markup_present(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertIn("onclick=\"exportFilteredTokens('${service}')\"", source)
        self.assertIn("onclick=\"exportFilteredTokens('mysearch')\"", source)
        self.assertIn("function buildTokensCsv(", source)
        self.assertIn("function exportFilteredTokens(", source)
        self.assertIn('<div class="detail-caption key-caption-row">', source)


if __name__ == "__main__":
    unittest.main()
