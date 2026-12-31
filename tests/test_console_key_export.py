"""API Key 当前筛选 CSV 导出前端测试。"""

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
const toasts = [];
const showToast = (message, type) => toasts.push({message, type});
let payload = {keys: []};
let filteredKeys = [];
const getServicePayload = () => payload;
const getFilteredKeys = () => filteredKeys;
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

FUNCTIONS = ("csvSafeCell", "buildKeysCsv", "exportFilteredKeys", "getKeyRemaining", "formatSuccessRate", "maskToken")


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleKeyExportTests(unittest.TestCase):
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

    def test_csv_cell_escapes_formula_quotes_and_newlines(self) -> None:
        self.run_console(r"""
assert.equal(csvSafeCell('plain'), 'plain');
assert.equal(csvSafeCell('=cmd'), "'=cmd");
assert.equal(csvSafeCell('+1'), "'+1");
assert.equal(csvSafeCell('-1'), "'-1");
assert.equal(csvSafeCell('@x'), "'@x");
assert.equal(csvSafeCell('a,b'), '"a,b"');
assert.equal(csvSafeCell('a"b'), '"a""b"');
assert.equal(csvSafeCell('a\nb'), '"a\nb"');
assert.equal(csvSafeCell(null), '');
""")

    def test_build_keys_csv_contains_header_rows_and_masked_values(self) -> None:
        self.run_console(r"""
const csv = buildKeysCsv([
  {id: 9, service: 'firecrawl', email: 'ops@example.com', key_masked: 'fc-secret***abcd', active: 1,
   disabled_reason: '', usage_key_remaining: 100, total_used: 18, total_failed: 2,
   last_used_at: '2026-12-31T00:00:00Z', usage_synced_at: '2026-12-31T01:00:00Z',
   usage_sync_error: '', created_at: '2026-12-01 00:00:00'},
  {id: 10, service: 'firecrawl', email: '=evil@example.com', key: 'raw-secret-key-123456', active: 0,
   disabled_reason: 'manual', total_used: 0, total_failed: 0},
]);
const lines = csv.trimEnd().split('\r\n');
assert.equal(lines[0], 'id,service,email,key_masked,active,disabled_reason,remaining,total_used,total_failed,success_rate,last_used_at,usage_synced_at,usage_sync_error,created_at');
assert.equal(lines.length, 3);
assert.equal(lines[1], "9,firecrawl,ops@example.com,fc-secret***abcd,1,,100,18,2,90%,2026-12-31T00:00:00Z,2026-12-31T01:00:00Z,,2026-12-01 00:00:00");
assert.ok(lines[2].includes("'=evil@example.com"), lines[2]);
assert.ok(lines[2].includes('raw-s****3456'), 'masked fallback uses maskToken when key_masked missing');
assert.ok(!lines[2].includes('raw-secret-key-123456'), lines[2]);
""")

    def test_export_filtered_keys_downloads_bom_csv_and_reports_toast(self) -> None:
        self.run_console(r"""
filteredKeys = [
  {id: 1, service: 'firecrawl', email: 'a@example.com', key_masked: 'fc-a***1', active: 1, total_used: 1, total_failed: 0},
  {id: 2, service: 'firecrawl', email: 'b@example.com', key_masked: 'fc-b***2', active: 1, total_used: 0, total_failed: 0},
];
exportFilteredKeys('firecrawl');
assert.ok(capturedBlob, 'blob created');
const text = capturedBlob.parts.join('');
assert.ok(text.startsWith('﻿id,service,email,key_masked'), text.slice(0, 40));
assert.equal(capturedBlob.options.type, 'text/csv;charset=utf-8');
assert.equal(created.length, 1);
const link = created[0];
assert.equal(link.download, 'mysearch-keys-firecrawl-2027-01-01.csv');
assert.ok(link.appended && link.clicked && link.removed);
assert.deepEqual(revoked, ['blob:test-url']);
assert.deepEqual(toasts.at(-1), {message: '已导出 2 个 Key', type: 'success'});
""")

    def test_export_filtered_keys_warns_when_filter_is_empty(self) -> None:
        self.run_console(r"""
filteredKeys = [];
exportFilteredKeys('firecrawl');
assert.equal(created.length, 0);
assert.equal(capturedBlob, null);
assert.deepEqual(toasts.at(-1), {message: '当前筛选没有可导出的 Key', type: 'warn'});
""")

    def test_markup_and_styles_present(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertIn("onclick=\"exportFilteredKeys('${service}')\"", source)
        self.assertIn('class="key-caption-actions"', source)
        self.assertIn("function buildKeysCsv(", source)
        css = CSS.read_text(encoding="utf-8")
        self.assertIn(".key-caption-actions", css)


if __name__ == "__main__":
    unittest.main()
