"""操作记录抽屉前端行为测试。"""

from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
CONSOLE = REPO_ROOT / "proxy/static/js/console.js"
SETTINGS_TEMPLATE = REPO_ROOT / "proxy/templates/components/_settings_modal.html"
CSS = REPO_ROOT / "proxy/static/css/console.css"

HARNESS = r"""
const assert = require('node:assert/strict');
const nodes = new Map();
function node(id) {
  if (!nodes.has(id)) nodes.set(id, {id, innerHTML: ''});
  return nodes.get(id);
}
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
  getElementById: id => node(id),
  createElement(tag) {
    return {
      tag, href: '', download: '', appended: false, removed: false, clicked: false,
      click() { this.clicked = true; },
      remove() { this.removed = true; },
    };
  },
  body: { appendChild(element) { element.appended = true; created.push(element); } },
};
const utcDateString = () => '2027-01-01';
const escapeHtml = value => String(value ?? '')
  .replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;').replaceAll("'", '&#39;');
const formatTime = value => `time:${value}`;
const fmtNum = value => Number(value).toLocaleString('en-US');
const ADMIN_EVENTS_PAGE_SIZES = [50, 100, 200];
const ADMIN_EVENTS_HOURS_OPTIONS = [0, 24, 168, 720];
let adminEventsGeneration = 0;
let adminEventFilter = 'all';
let adminEventsLimit = 50;
let adminEventsHours = 0;
let adminEventsTotal = 0;
let lastAdminEvents = [];
let targetEventsGeneration = 0;
let drawer = null;
const openDetailDrawer = value => { drawer = value; };
const calls = [];
const toasts = [];
const showToast = (message, type) => toasts.push({message, type});
const detailCalls = [];
const openKeyDetail = (service, id) => detailCalls.push(['key', service, id]);
const openTokenDetail = (service, id) => detailCalls.push(['token', service, id]);
const SERVICE_META = {tavily: {label: 'Tavily'}, firecrawl: {label: 'Firecrawl'}, exa: {label: 'Exa'}};
let apiHandler = async () => ({events: []});
const api = async (method, path) => {
  calls.push([method, path]);
  return apiHandler(method, path);
};
const flush = () => new Promise(resolve => setTimeout(resolve, 0));
"""

FUNCTIONS = ("adminEventLabel", "adminEventTone", "adminEventCategory", "setAdminEventFilter", "parseAuditTarget", "openAuditEventTarget", "renderAdminEventRow", "filterAdminEvents", "csvSafeCell", "exportAdminEventsCsv", "renderAdminEvents", "loadAdminEvents", "setAdminEventsLimit", "setAdminEventsHours", "openAdminEvents", "loadTargetAdminEvents")


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleAdminEventsTests(unittest.TestCase):
    def run_console(self, scenario: str) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        functions = []
        labels = re.search(r"const ADMIN_EVENT_LABELS = \{.*?\n\};", source, re.DOTALL)
        self.assertIsNotNone(labels, "ADMIN_EVENT_LABELS")
        functions.append(labels.group(0))
        for name in FUNCTIONS:
            match = re.search(rf"^(?:async )?function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            functions.append(source[start:end])
        script = HARNESS + "\n".join(functions) + "\n(async () => {\n" + scenario + "\n})().catch(error => { console.error(error); process.exitCode = 1; });"
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_labels_and_tones_cover_known_and_unknown_actions(self) -> None:
        self.run_console(r"""
assert.equal(adminEventLabel('token.rename'), '修改 Token 名称');
assert.equal(adminEventLabel('custom.action'), 'custom.action');
assert.equal(adminEventLabel(''), '未知操作');
assert.equal(adminEventTone('key.delete'), 'danger');
assert.equal(adminEventTone('system.password'), 'danger');
assert.equal(adminEventTone('key.disable'), 'warn');
assert.equal(adminEventTone('key.enable'), 'ok');
assert.equal(adminEventTone('system.backup'), 'ok');
assert.equal(adminEventLabel('system.backup_prune'), '清理旧备份');
assert.equal(adminEventTone('system.backup_prune'), 'ok');
assert.equal(adminEventCategory('system.backup_prune'), 'system');
assert.equal(adminEventTone('key.email'), 'neutral');
""")

    def test_render_admin_events_escapes_values_and_handles_empty(self) -> None:
        self.run_console(r"""
renderAdminEvents([]);
assert.match(node('admin-events-list').innerHTML, /还没有管理操作记录/);
renderAdminEvents([
  {id: 2, created_at: '2027-01-01T00:00:00Z', action: 'key.bulk.delete', target: 'firecrawl', detail: 'count=3'},
  {id: 1, created_at: '2026-12-31T23:00:00Z', action: 'token.rename', target: '<script>x</script>', detail: 'name <b>"A"</b>'},
]);
const html = node('admin-events-list').innerHTML;
assert.ok(html.includes('批量删除 Key'), html);
assert.ok(html.includes('修改 Token 名称'), html);
assert.ok(html.includes('firecrawl'), html);
assert.ok(html.includes('count=3'), html);
assert.ok(html.includes('time:2027-01-01T00:00:00Z'), html);
assert.ok(html.includes('&lt;script&gt;x&lt;/script&gt;'), html);
assert.ok(html.includes('name &lt;b&gt;&quot;A&quot;&lt;/b&gt;'), html);
assert.ok(!html.includes('<script>'), html);
assert.ok(!html.includes('<b>'), html);
""")

    def test_audit_target_links_open_entity_drawers(self) -> None:
        self.run_console(r"""
assert.deepEqual(parseAuditTarget('key.email', 'firecrawl#9'), {kind: 'key', service: 'firecrawl', id: 9});
assert.deepEqual(parseAuditTarget('token.rename', 'mysearch#3'), {kind: 'token', service: 'mysearch', id: 3});
assert.equal(parseAuditTarget('key.email', 'unknown#9'), null);
assert.equal(parseAuditTarget('system.backup', 'tavily#9'), null);
assert.equal(parseAuditTarget('key.email', 'firecrawl'), null);
assert.equal(parseAuditTarget('key.email', 'firecrawl#0'), null);
const keyRow = renderAdminEventRow({created_at: '2027-01-01T00:00:00Z', action: 'key.email', target: 'firecrawl#9', detail: 'ops@example.com'});
assert.ok(keyRow.includes(`onclick="openAuditEventTarget('key', 'firecrawl', 9)"`), keyRow);
assert.ok(keyRow.includes('admin-event-target-link'), keyRow);
const tokenRow = renderAdminEventRow({created_at: '2027-01-01T00:00:00Z', action: 'token.rename', target: 'tavily#1', detail: 'A'});
assert.ok(tokenRow.includes(`onclick="openAuditEventTarget('token', 'tavily', 1)"`), tokenRow);
const systemRow = renderAdminEventRow({created_at: '2027-01-01T00:00:00Z', action: 'system.backup', target: 'proxy-before.db', detail: 'size=10'});
assert.ok(!systemRow.includes('admin-event-target-link'), systemRow);
openAuditEventTarget('key', 'firecrawl', 9);
openAuditEventTarget('token', 'tavily', 1);
assert.deepEqual(detailCalls, [['key', 'firecrawl', 9], ['token', 'tavily', 1]]);
""")

    def test_filter_and_search_narrow_events_and_update_count(self) -> None:
        self.run_console(r"""
const events = [
  {id: 3, created_at: '2027-01-01T03:00:00Z', action: 'key.email', target: 'firecrawl#9', detail: 'ops@example.com'},
  {id: 2, created_at: '2027-01-01T02:00:00Z', action: 'token.rename', target: 'tavily#1', detail: 'Content Team'},
  {id: 1, created_at: '2027-01-01T01:00:00Z', action: 'system.backup', target: 'proxy-before.db', detail: 'size=10'},
];
assert.equal(adminEventCategory('key.bulk.delete'), 'key');
assert.equal(adminEventCategory('token.create'), 'token');
assert.equal(adminEventCategory('settings.tavily'), 'settings');
assert.equal(adminEventCategory('system.backup'), 'system');
assert.equal(adminEventCategory('usage.sync'), 'system');
const byCategory = {all: events, key: [events[0]], token: [events[1]], system: [events[2]]};
apiHandler = async (method, path) => {
  const m = path.match(/category=([a-z]+)/);
  const cat = m ? m[1] : 'all';
  return {total: byCategory[cat].length, events: byCategory[cat]};
};
renderAdminEvents(events);
assert.equal(node('admin-events-count').textContent, '显示 3 / 共 3 条');
setAdminEventFilter('key');
await flush();
assert.deepEqual(calls.at(-1), ['GET', '/api/admin/events?limit=50&offset=0&category=key']);
assert.equal(node('admin-events-count').textContent, '显示 1 / 共 1 条');
assert.ok(node('admin-events-list').innerHTML.includes('firecrawl#9'));
assert.ok(!node('admin-events-list').innerHTML.includes('tavily#1'));
setAdminEventFilter('token');
await flush();
assert.ok(node('admin-events-list').innerHTML.includes('tavily#1'));
setAdminEventFilter('all');
await flush();
assert.equal(node('admin-events-count').textContent, '显示 3 / 共 3 条');
node('admin-events-search').value = 'content';
renderAdminEvents(lastAdminEvents);
assert.equal(node('admin-events-count').textContent, '显示 1 / 共 3 条');
assert.ok(node('admin-events-list').innerHTML.includes('tavily#1'));
node('admin-events-search').value = 'ops@example.com';
setAdminEventFilter('key');
await flush();
assert.ok(node('admin-events-list').innerHTML.includes('firecrawl#9'));
node('admin-events-search').value = 'no-such-event';
renderAdminEvents(lastAdminEvents);
assert.match(node('admin-events-list').innerHTML, /没有符合当前筛选条件的操作记录/);
assert.equal(node('admin-events-count').textContent, '显示 0 / 共 1 条');
node('admin-events-search').value = '';
setAdminEventFilter('bogus');
await flush();
assert.equal(adminEventFilter, 'all');
assert.equal(node('admin-events-count').textContent, '显示 3 / 共 3 条');
""")

    def test_export_admin_events_csv_respects_filters_and_handles_empty(self) -> None:
        self.run_console(r"""
lastAdminEvents = [
  {id: 2, created_at: '2027-01-01T00:00:00Z', action: 'key.email', target: 'firecrawl#9', detail: 'ops@example.com'},
  {id: 1, created_at: '2026-12-31T23:00:00Z', action: 'token.rename', target: 'tavily#1', detail: '=Team A'},
];
node('admin-events-search').value = '';
renderAdminEvents(lastAdminEvents);
setAdminEventFilter('key');
exportAdminEventsCsv();
assert.ok(capturedBlob, 'blob created');
const text = capturedBlob.parts.join('');
assert.ok(text.startsWith('﻿id,created_at,action,label,target,detail'), text.slice(0, 50));
const lines = text.trimEnd().split('\r\n');
assert.equal(lines.length, 2);
assert.ok(lines[1].includes('key.email') && lines[1].includes('修改 Key 邮箱') && lines[1].includes('ops@example.com'), lines[1]);
assert.ok(!text.includes('tavily#1'));
assert.equal(created.length, 1);
assert.equal(created[0].download, 'mysearch-admin-events-2027-01-01.csv');
assert.ok(created[0].appended && created[0].clicked && created[0].removed);
assert.deepEqual(revoked, ['blob:test-url']);
assert.deepEqual(toasts.at(-1), {message: '已导出 1 条操作记录', type: 'success'});
// formula injection protection on detail
setAdminEventFilter('token');
capturedBlob = null;
created.length = 0;
exportAdminEventsCsv();
assert.ok(capturedBlob.parts.join('').includes("'=Team A"), capturedBlob.parts.join(''));
// empty filter warns without download
node('admin-events-search').value = 'no-such-event';
capturedBlob = null;
created.length = 0;
exportAdminEventsCsv();
assert.equal(created.length, 0);
assert.equal(capturedBlob, null);
assert.deepEqual(toasts.at(-1), {message: '当前筛选没有可导出的操作记录', type: 'warn'});
""")

    def test_open_admin_events_renders_drawer_and_loads_events(self) -> None:
        self.run_console(r"""
apiHandler = async () => ({events: [{id: 1, created_at: '2027-01-01T00:00:00Z', action: 'key.email', target: 'firecrawl#9', detail: 'ops@example.com'}]});
openAdminEvents();
assert.equal(drawer.kind, 'admin-events');
assert.equal(drawer.title, '操作记录');
assert.ok(drawer.bodyHtml.includes('id="admin-events-list"'), drawer.bodyHtml);
assert.ok(drawer.bodyHtml.includes('id="admin-event-filter"'), drawer.bodyHtml);
assert.ok(drawer.bodyHtml.includes('id="admin-events-search"'), drawer.bodyHtml);
assert.equal(adminEventFilter, 'all');
assert.ok(drawer.actionsHtml.includes('onclick="loadAdminEvents()"'), drawer.actionsHtml);
assert.ok(drawer.actionsHtml.includes('onclick="exportAdminEventsCsv()"'), drawer.actionsHtml);
await loadAdminEvents();
assert.deepEqual(calls.at(-1), ['GET', '/api/admin/events?limit=50&offset=0']);
const html = node('admin-events-list').innerHTML;
assert.ok(html.includes('修改 Key 邮箱'), html);
assert.ok(html.includes('firecrawl#9'), html);
assert.ok(html.includes('ops@example.com'), html);
apiHandler = async () => { throw new Error('boom'); };
await loadAdminEvents();
assert.match(node('admin-events-list').innerHTML, /读取操作记录失败/);
apiHandler = async () => { throw new Error('Unauthorized'); };
await loadAdminEvents();
assert.match(node('admin-events-list').innerHTML, /正在读取操作记录/, 'unauthorized leaves loading hint for logout redirect');
""")

    def test_load_target_events_encodes_target_and_handles_empty_or_error(self) -> None:
        self.run_console(r"""
apiHandler = async () => ({events: [{id: 1, created_at: '2027-01-01T00:00:00Z', action: 'key.email', target: 'firecrawl#9', detail: 'ops@example.com'}]});
await loadTargetAdminEvents('key', 'firecrawl', 9);
assert.deepEqual(calls.at(-1), ['GET', '/api/admin/events?limit=5&target=firecrawl%239']);
let html = node('key-recent-events').innerHTML;
assert.ok(html.includes('修改 Key 邮箱'), html);
assert.ok(html.includes('ops@example.com'), html);
apiHandler = async () => ({events: []});
await loadTargetAdminEvents('token', 'tavily', 1);
assert.deepEqual(calls.at(-1), ['GET', '/api/admin/events?limit=5&target=tavily%231']);
assert.match(node('token-recent-events').innerHTML, /暂无该对象的操作记录/);
apiHandler = async () => { throw new Error('boom'); };
await loadTargetAdminEvents('key', 'firecrawl', 9);
assert.match(node('key-recent-events').innerHTML, /读取最近操作失败/);
""")


    def test_load_more_appends_pages_and_tracks_total(self) -> None:
        self.run_console(r"""
apiHandler = async () => ({total: 5, events: [
  {id: 5, created_at: '2027-01-01T05:00:00Z', action: 'key.email', target: 'firecrawl#9', detail: 'e5'},
  {id: 4, created_at: '2027-01-01T04:00:00Z', action: 'key.email', target: 'firecrawl#8', detail: 'e4'},
]});
await loadAdminEvents();
assert.deepEqual(calls.at(-1), ['GET', '/api/admin/events?limit=50&offset=0']);
assert.equal(node('admin-events-count').textContent, '显示 2 / 共 5 条（已载入 2）');
assert.ok(node('admin-events-list').innerHTML.includes('loadAdminEvents({append: true})'));
assert.ok(node('admin-events-list').innerHTML.includes('加载更多（已载入 2 / 共 5）'));
apiHandler = async () => ({total: 5, events: [
  {id: 3, created_at: '2027-01-01T03:00:00Z', action: 'token.rename', target: 'tavily#1', detail: 'e3'},
  {id: 2, created_at: '2027-01-01T02:00:00Z', action: 'token.rename', target: 'tavily#2', detail: 'e2'},
]});
await loadAdminEvents({append: true});
assert.deepEqual(calls.at(-1), ['GET', '/api/admin/events?limit=50&offset=2']);
assert.equal(lastAdminEvents.length, 4);
assert.equal(node('admin-events-count').textContent, '显示 4 / 共 5 条（已载入 4）');
assert.ok(node('admin-events-list').innerHTML.includes('tavily#1'));
assert.ok(node('admin-events-list').innerHTML.includes('firecrawl#9'));
apiHandler = async () => ({total: 5, events: [
  {id: 1, created_at: '2027-01-01T01:00:00Z', action: 'system.backup', target: 'proxy-before.db', detail: 'e1'},
]});
await loadAdminEvents({append: true});
assert.deepEqual(calls.at(-1), ['GET', '/api/admin/events?limit=50&offset=4']);
assert.equal(lastAdminEvents.length, 5);
assert.equal(node('admin-events-count').textContent, '显示 5 / 共 5 条');
assert.ok(!node('admin-events-list').innerHTML.includes('加载更多'));
// 筛选 / 搜索重渲染保留服务端 total；切换类别走服务端过滤
apiHandler = async (method, path) => path.includes('category=token')
  ? {total: 2, events: [
      {id: 3, created_at: '2027-01-01T03:00:00Z', action: 'token.rename', target: 'tavily#1', detail: 'e3'},
      {id: 2, created_at: '2027-01-01T02:00:00Z', action: 'token.rename', target: 'tavily#2', detail: 'e2'},
    ]}
  : {total: 5, events: []};
setAdminEventFilter('token');
await flush();
assert.deepEqual(calls.at(-1), ['GET', '/api/admin/events?limit=50&offset=0&category=token']);
assert.equal(node('admin-events-count').textContent, '显示 2 / 共 2 条');
setAdminEventFilter('all');
await flush();
""")

    def test_set_limit_reloads_first_page_and_falls_back(self) -> None:
        self.run_console(r"""
apiHandler = async () => ({total: 1, events: [
  {id: 1, created_at: '2027-01-01T00:00:00Z', action: 'key.email', target: 'firecrawl#9', detail: 'a'},
]});
await setAdminEventsLimit('100');
assert.equal(adminEventsLimit, 100);
assert.deepEqual(calls.at(-1), ['GET', '/api/admin/events?limit=100&offset=0']);
await setAdminEventsLimit('999');
assert.equal(adminEventsLimit, 50);
assert.deepEqual(calls.at(-1), ['GET', '/api/admin/events?limit=50&offset=0']);
await setAdminEventsLimit('abc');
assert.equal(adminEventsLimit, 50);
""")

    def test_append_failure_keeps_loaded_rows_and_warns(self) -> None:
        self.run_console(r"""
apiHandler = async () => ({total: 5, events: [
  {id: 5, created_at: '2027-01-01T05:00:00Z', action: 'key.email', target: 'firecrawl#9', detail: 'e5'},
]});
await loadAdminEvents();
apiHandler = async () => { throw new Error('boom'); };
await loadAdminEvents({append: true});
assert.equal(lastAdminEvents.length, 1);
assert.ok(node('admin-events-list').innerHTML.includes('firecrawl#9'));
assert.deepEqual(toasts.at(-1), {message: '加载更多操作记录失败，请重试', type: 'error'});
""")


    def test_set_hours_filters_request_and_falls_back(self) -> None:
        self.run_console(r"""
apiHandler = async () => ({total: 1, events: [
  {id: 1, created_at: '2027-01-01T00:00:00Z', action: 'key.email', target: 'firecrawl#9', detail: 'a'},
]});
await setAdminEventsHours('24');
assert.equal(adminEventsHours, 24);
assert.deepEqual(calls.at(-1), ['GET', '/api/admin/events?limit=50&offset=0&hours=24']);
await setAdminEventsHours('168');
assert.deepEqual(calls.at(-1), ['GET', '/api/admin/events?limit=50&offset=0&hours=168']);
await setAdminEventsHours('0');
assert.equal(adminEventsHours, 0);
assert.deepEqual(calls.at(-1), ['GET', '/api/admin/events?limit=50&offset=0']);
await setAdminEventsHours('999');
assert.equal(adminEventsHours, 0);
await setAdminEventsHours('bogus');
assert.equal(adminEventsHours, 0);
apiHandler = async () => ({total: 0, events: []});
await setAdminEventsHours('24');
await new Promise(resolve => setTimeout(resolve, 0));
assert.match(node('admin-events-list').innerHTML, /当前时间范围内没有操作记录/);
assert.equal(node('admin-events-count').textContent, '');
adminEventsHours = 0;
setAdminEventFilter('settings');
await flush();
assert.match(node('admin-events-list').innerHTML, /当前类别没有操作记录/);
setAdminEventFilter('all');
await flush();
assert.match(node('admin-events-list').innerHTML, /还没有管理操作记录/);
""")

    def test_markup_entries_present(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertIn("id: 'action-admin-events'", source)
        self.assertIn("openAdminEvents()", source)
        template = SETTINGS_TEMPLATE.read_text(encoding="utf-8")
        self.assertIn('onclick="openAdminEvents()"', template)
        css = CSS.read_text(encoding="utf-8")
        self.assertIn('id="token-recent-events"', source)
        self.assertIn('id="key-recent-events"', source)
        self.assertIn("loadTargetAdminEvents('token', service, token.id)", source)
        self.assertIn("loadTargetAdminEvents('key', service, key.id)", source)
        self.assertIn(".admin-events-list", css)
        self.assertIn(".admin-events-more", css)
        self.assertIn('id="admin-events-limit"', source)
        self.assertIn('id="admin-events-hours"', source)
        self.assertIn(".admin-event-target-link", css)
        self.assertIn(".admin-event-row", css)


if __name__ == "__main__":
    unittest.main()
