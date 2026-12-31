"""设置弹窗「系统与数据」：formatBytes / formatUptime / renderSystemInfo / loadSystemInfo 的回归测试。"""

from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
CONSOLE = REPO_ROOT / "proxy/static/js/console.js"
SETTINGS_MODAL = REPO_ROOT / "proxy/templates/components/_settings_modal.html"

HARNESS = r"""
const assert = require('node:assert/strict');
const fmtNum = value => Number(value ?? 0).toLocaleString('en-US');
const escapeHtml = value => String(value ?? '')
  .replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;').replaceAll("'", '&#39;');
const formatTime = iso => (iso ? `T(${iso})` : '未同步');
const elements = {};
function makeEl(id) {
  const attrs = {};
  return {
    id,
    innerHTML: '',
    attrs,
    setAttribute(name, value) { attrs[name] = value; },
    getAttribute(name) { return attrs[name]; },
  };
}
elements['settings-system-grid'] = makeEl('settings-system-grid');
elements['settings-system-status'] = makeEl('settings-system-status');
elements['settings-backup-list'] = makeEl('settings-backup-list');
const document = {getElementById: id => elements[id] || null};
const statusCalls = [];
const setStatus = (id, message, isError = false) => { statusCalls.push([id, message, isError]); };
const apiCalls = [];
const apiBodies = [];
const apiPayloads = [];
async function api(method, path, body) {
  apiCalls.push([method, path]);
  apiBodies.push(body);
  if (!apiPayloads.length) throw new Error('no payload queued');
  const next = apiPayloads.shift();
  if (next instanceof Error) throw next;
  return next;
}
let systemInfoGeneration = 0;
const toastCalls = [];
const showToast = (message, type = 'info') => { toastCalls.push([message, type]); };
const SYSTEM_BACKUP_KEEP = 30;
let confirmResult = true;
const confirmCalls = [];
const showConfirmDialog = async options => { confirmCalls.push(options); return confirmResult; };
"""

FUNCTIONS = (
    "summaryCard",
    "formatBytes",
    "formatUptime",
    "renderSystemInfo",
    "loadSystemInfo",
    "createSystemBackup",
    "pruneSystemBackups",
)


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleSystemInfoTests(unittest.TestCase):
    def run_console(self, scenario: str) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        parts = [HARNESS]
        for name in FUNCTIONS:
            match = re.search(rf"^(?:async )?function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            parts.append(source[start:end])
        parts.append("(async () => {\n" + scenario + "\n})().catch(error => { console.error(error); process.exitCode = 1; });")
        result = subprocess.run(["node"], input="\n".join(parts), text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_format_helpers(self) -> None:
        self.run_console(r"""
assert.equal(formatBytes(0), '0 B');
assert.equal(formatBytes(512), '512 B');
assert.equal(formatBytes(2048), '2 KB');
assert.equal(formatBytes(4198400), '4.0 MB');
assert.equal(formatBytes(2684354560), '2.50 GB');
assert.equal(formatBytes(-1), '—');
assert.equal(formatBytes('x'), '—');
assert.equal(formatBytes(undefined), '—');
assert.equal(formatUptime(0), '0 分钟');
assert.equal(formatUptime(125), '2 分钟');
assert.equal(formatUptime(3600), '1 小时 0 分');
assert.equal(formatUptime(90000), '1 天 1 小时');
assert.equal(formatUptime(-50), '0 分钟');
assert.equal(formatUptime(undefined), '0 分钟');
""")

    def test_render_system_info_full_and_edges(self) -> None:
        self.run_console(r"""
renderSystemInfo({
  db: {size_bytes: 4198400, counts: {usage_logs: 123, tool_requests: 10, request_attempts: 20, tokens: 3, api_keys: 5}},
  backups: {available: true, count: 2, total_bytes: 2098176, latest: {name: 'proxy-before-bbb.db', size_bytes: 2097152, created_at: '2026-12-28T12:00:00Z'},
    items: [{name: 'proxy-before-bbb.db', size_bytes: 2097152, created_at: '2026-12-28T12:00:00Z'},
            {name: 'proxy-before-aaa.db', size_bytes: 1024, created_at: '2026-12-27T12:00:00Z'}]},
  runtime: {python: '3.11.9', platform: 'Linux', started_at: '2026-12-28T10:00:00Z', uptime_seconds: 7500, revision: 'd7bc00f1234567890'},
});
let html = elements['settings-system-grid'].innerHTML;
assert.ok(html.includes('数据库大小') && html.includes('4.0 MB'));
assert.ok(html.includes('usage_logs 123 行 · tokens 3 · keys 5'));
assert.ok(html.includes('请求诊断记录') && html.includes('10 次调用'));
assert.ok(html.includes('tool_requests 10 · attempts 20'));
assert.ok(html.includes('最近备份') && html.includes('T(2026-12-28T12:00:00Z)'));
assert.ok(html.includes('proxy-before-bbb.db · 2.0 MB · 共 2 个 · 合计 2.0 MB'));
assert.ok(html.includes('运行时长') && html.includes('2 小时 5 分'));
assert.ok(html.includes('Python 3.11.9 · Linux · 启动于 T(2026-12-28T10:00:00Z) · 版本 d7bc00f'));
assert.ok(!html.includes('NaN') && !html.includes('undefined'));
const list = elements['settings-backup-list'].innerHTML;
assert.ok(list.includes('最近备份文件（最多 5 个）'));
assert.ok(list.includes('proxy-before-bbb.db') && list.includes('2.0 MB') && list.includes('T(2026-12-28T12:00:00Z)'));
assert.ok(list.includes('proxy-before-aaa.db') && list.includes('1 KB') && list.includes('T(2026-12-27T12:00:00Z)'));
assert.equal((list.match(/class="settings-backup-row"/g) || []).length, 2);

renderSystemInfo({db: {}, backups: {available: false, count: 0, latest: null}, runtime: {}});
assert.equal(elements['settings-backup-list'].innerHTML, '', 'no backup list when unavailable');
html = elements['settings-system-grid'].innerHTML;
assert.ok(html.includes('目录不可用') && html.includes('没有 backups 文件夹'));
assert.ok(html.includes('—') && html.includes('0 分钟'), 'missing size renders placeholder');
assert.ok(!html.includes('undefined') && !html.includes('NaN'));

renderSystemInfo({db: {size_bytes: 10}, backups: {available: true, count: 0, latest: null, items: []}, runtime: {python: '3.12.0', platform: 'Linux'}});
assert.equal(elements['settings-backup-list'].innerHTML, '', 'empty items clears the backup list');
html = elements['settings-system-grid'].innerHTML;
assert.ok(html.includes('暂无备份') && html.includes('暂无 .db 备份'));
assert.ok(html.includes('Python 3.12.0 · Linux'));
assert.ok(!html.includes('版本'), 'no revision hint when the build did not inject one');

renderSystemInfo(null);
assert.ok(!elements['settings-system-grid'].innerHTML.includes('undefined'));
""")

    def test_load_system_info_success_and_error(self) -> None:
        self.run_console(r"""
apiPayloads.push({db: {size_bytes: 2048, counts: {}}, backups: {available: true, count: 0, latest: null},
  runtime: {python: '3.11', platform: 'Linux', started_at: '', uptime_seconds: 60}});
await loadSystemInfo();
assert.deepEqual(apiCalls, [['GET', '/api/system']]);
assert.ok(elements['settings-system-grid'].innerHTML.includes('2 KB'));
assert.equal(elements['settings-system-grid'].attrs['aria-busy'], 'false');
assert.equal(statusCalls[statusCalls.length - 1][1], '', 'success clears the status line');

apiPayloads.push(new Error('boom'));
await loadSystemInfo();
assert.equal(statusCalls[statusCalls.length - 1][2], true, 'failure is flagged as error');
assert.equal(statusCalls[statusCalls.length - 1][1], '读取系统信息失败，请重试。');
assert.equal(elements['settings-system-grid'].attrs['aria-busy'], 'false');

apiPayloads.push(new Error('Unauthorized'));
await loadSystemInfo();
assert.notEqual(statusCalls[statusCalls.length - 1][1], '读取系统信息失败，请重试。', '401 is left to the logout path');
""")

    def test_create_system_backup_flow(self) -> None:
        self.run_console(r"""
const button = {disabled: false};
apiPayloads.push({ok: true, backup: {name: 'proxy-manual-20261228-223000.db', size_bytes: 4096, created_at: '2026-12-28T22:30:00Z'}});
apiPayloads.push({db: {size_bytes: 4096, counts: {}}, backups: {available: true, count: 1, latest: {name: 'proxy-manual-20261228-223000.db', size_bytes: 4096, created_at: '2026-12-28T22:30:00Z'}},
  runtime: {python: '3.11', platform: 'Linux', started_at: '', uptime_seconds: 60}});
await createSystemBackup(button);
assert.deepEqual(apiCalls, [['POST', '/api/system/backup'], ['GET', '/api/system']]);
assert.equal(button.disabled, false, 'button is re-enabled after success');
assert.equal(statusCalls[statusCalls.length - 1][1], '已创建备份 proxy-manual-20261228-223000.db。');
assert.deepEqual(toastCalls[toastCalls.length - 1], ['已创建备份 proxy-manual-20261228-223000.db。', 'success']);
assert.ok(elements['settings-system-grid'].innerHTML.includes('proxy-manual-20261228-223000.db'), 'grid refreshes after backup');

apiPayloads.push(new Error('boom'));
await createSystemBackup(button);
assert.equal(statusCalls[statusCalls.length - 1][2], true, 'failure is flagged as error');
assert.equal(statusCalls[statusCalls.length - 1][1], '创建备份失败，请重试。');
assert.equal(button.disabled, false, 'button is re-enabled after failure');

apiPayloads.push(new Error('Unauthorized'));
await createSystemBackup(button);
assert.notEqual(statusCalls[statusCalls.length - 1][1], '创建备份失败，请重试。', '401 is left to the logout path');
assert.equal(button.disabled, false);
""")

    def test_prune_system_backups_flow(self) -> None:
        self.run_console(r"""
const button = {disabled: false};
confirmResult = false;
await pruneSystemBackups(button);
assert.equal(confirmCalls.length, 1);
assert.equal(confirmCalls[0].tone, 'danger');
assert.ok(confirmCalls[0].message.includes('保留最近 30 个'));
assert.deepEqual(apiCalls, [], 'cancel does not call the API');
assert.equal(button.disabled, false);

confirmResult = true;
apiPayloads.push({ok: true, removed: 3, freed_bytes: 3145728, kept: 30, remaining: 30, failed: 0});
apiPayloads.push({db: {size_bytes: 4096, counts: {}}, backups: {available: true, count: 30, total_bytes: 6291456, latest: {name: 'proxy-before-z.db', size_bytes: 4096, created_at: '2026-12-28T22:30:00Z'}, items: []},
  runtime: {python: '3.11', platform: 'Linux', started_at: '', uptime_seconds: 60}});
await pruneSystemBackups(button);
assert.deepEqual(apiCalls, [['POST', '/api/system/backups/prune'], ['GET', '/api/system']]);
assert.deepEqual(apiBodies, [{keep: 30}, undefined]);
assert.equal(button.disabled, false, 'button is re-enabled after success');
assert.equal(statusCalls[statusCalls.length - 1][1], '已删除 3 个旧备份，释放 3.0 MB。');
assert.deepEqual(toastCalls[toastCalls.length - 1], ['已删除 3 个旧备份，释放 3.0 MB。', 'success']);
assert.ok(elements['settings-system-grid'].innerHTML.includes('合计 6.0 MB'), 'grid refreshes with total size');

apiPayloads.push({ok: true, removed: 0, freed_bytes: 0, kept: 30, remaining: 30, failed: 0});
apiPayloads.push({db: {size_bytes: 4096, counts: {}}, backups: {available: true, count: 30, latest: null}, runtime: {python: '3.11', platform: 'Linux', started_at: '', uptime_seconds: 60}});
await pruneSystemBackups(button);
assert.equal(statusCalls[statusCalls.length - 1][1], '没有需要清理的旧备份。');
assert.deepEqual(toastCalls[toastCalls.length - 1], ['没有需要清理的旧备份。', 'success']);

apiPayloads.push({ok: true, removed: 2, freed_bytes: 2048, kept: 30, remaining: 31, failed: 1});
apiPayloads.push({db: {size_bytes: 4096, counts: {}}, backups: {available: true, count: 31, latest: null}, runtime: {python: '3.11', platform: 'Linux', started_at: '', uptime_seconds: 60}});
await pruneSystemBackups(button);
assert.equal(statusCalls[statusCalls.length - 1][1], '已删除 2 个旧备份，释放 2 KB。另有 1 个删除失败。');
assert.deepEqual(toastCalls[toastCalls.length - 1], ['已删除 2 个旧备份，释放 2 KB。另有 1 个删除失败。', 'error']);

apiPayloads.push(new Error('boom'));
await pruneSystemBackups(button);
assert.equal(statusCalls[statusCalls.length - 1][2], true, 'failure is flagged as error');
assert.equal(statusCalls[statusCalls.length - 1][1], '清理旧备份失败，请重试。');
assert.equal(button.disabled, false, 'button is re-enabled after failure');

apiPayloads.push(new Error('Unauthorized'));
await pruneSystemBackups(button);
assert.notEqual(statusCalls[statusCalls.length - 1][1], '清理旧备份失败，请重试。', '401 is left to the logout path');
assert.equal(button.disabled, false);
""")

    def test_markup_and_open_settings_wiring(self) -> None:
        modal = SETTINGS_MODAL.read_text(encoding="utf-8")
        for needle in (
            'id="settings-system-info"',
            'id="settings-system-grid"',
            'id="settings-backup-list" class="settings-backup-list" aria-label="最近备份文件"',
            'id="settings-system-status"',
            'onclick="loadSystemInfo()"',
            'onclick="createSystemBackup(this)"',
            'onclick="pruneSystemBackups(this)"',
            '立即备份',
            '清理旧备份',
            '系统与数据',
        ):
            self.assertIn(needle, modal, needle)
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertIn("  await loadSettings();\n  loadSystemInfo();\n}", source)


if __name__ == "__main__":
    unittest.main()
