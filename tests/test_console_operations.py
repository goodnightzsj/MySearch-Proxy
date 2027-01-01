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
const nodes = new Map();
function node(id) {
  if (!nodes.has(id)) {
    const classes = new Set();
    nodes.set(id, {
      id, value: '', checked: false, disabled: false, textContent: '', innerHTML: '',
      dataset: {}, attributes: {}, isConnected: true, inert: false,
      classList: {
        add: (...items) => items.forEach(item => classes.add(item)),
        remove: (...items) => items.forEach(item => classes.delete(item)),
        contains: item => classes.has(item),
        toggle(item, force) {
          const add = force === undefined ? !classes.has(item) : force;
          if (add) classes.add(item); else classes.delete(item);
          return add;
        },
      },
      setAttribute(name, value) { this.attributes[name] = value; },
      removeAttribute(name) { delete this.attributes[name]; },
      closest: () => null,
      querySelector: () => null,
      querySelectorAll(selector) {
        return selector === 'fieldset'
          ? ['console', 'tavily', 'social'].map(kind => node(`settings-${kind}-fields`))
          : [];
      },
    });
  }
  return nodes.get(id);
}
const document = {getElementById: node, querySelectorAll: () => []};
const KEY_PAGE_SIZE_OPTIONS = [5, 10, 20, 50, 100];
const keySelections = {};
const timers = [];
const setTimeout = callback => timers.push(callback);
const sleep = async () => {};
const flushTimers = () => { while (timers.length) timers.shift()(); };
function deferred() {
  let resolve, reject;
  const promise = new Promise((ok, fail) => { resolve = ok; reject = fail; });
  return {promise, resolve, reject};
}
const storage = new Map();
const localStorage = {removeItem: key => storage.delete(key), setItem: (key, value) => storage.set(key, value)};
const STORAGE_KEY = 'multi_service_proxy_pwd';
const LEGACY_STORAGE_KEY = 'tavily_proxy_pwd';
let PWD = '';
let settingsLoadGeneration = 0;
let latestSettings = {};
const pendingMutations = new Set();
const BUTTON_MIN_BUSY_MS = 0;
const SERVICE_META = {tavily: {label: 'Tavily', syncSupported: true}};
const toasts = [];
const showToast = (message, type) => toasts.push({message, type});
const ensureResourceWorkspace = () => {};
const syncResourceHash = () => {};
const clearResourceHash = () => {};
let api = async () => ({});
let refresh = async () => {};
let showConfirmDialog = async () => true;
const closeDetailDrawer = () => {};
const syncOverlayState = () => {};
const restoreOverlayFocus = () => {};
const renderSettingsSummaries = () => {};
const getRefreshScopeForService = service => ({service});
const loadTargetAdminEvents = () => {};
const setQuickstartTab = () => {};
const event = button => ({preventDefault() {}, submitter: button});
"""


COMMON_FUNCTIONS = (
    "setStatus", "setDashboardError", "refreshAfterMutation", "clearSettingsProbe",
    "ensureButtonLabel", "resetButtonState", "flashButtonState", "runWithBusyButton",
    "describeConfiguredSecret", "tavilyModeLabel", "tavilyModeSourceLabel", "socialModeLabel",
    "socialAdminVersionLabel", "socialTokenSourceLabel", "setTavilyMode", "setSocialMode",
    "fmtNum", "escapeHtml", "formatTime", "formatSuccessRate", "renderSocialKeySchedule", "renderSocialSettingsMeta",
    "getSelectedKeyIds", "pruneKeySelection", "syncKeyBulkBar", "syncKeyFilterSelectButton",
    "fillTavilySettingsForm", "fillSocialSettingsForm", "fillSettingsForm",
    "collectTavilySettingsForm", "collectSocialSettingsForm",
)


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleOperationTests(unittest.TestCase):
    def run_console(self, names: tuple[str, ...], scenario: str) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        functions = []
        for name in dict.fromkeys((*COMMON_FUNCTIONS, *names)):
            match = re.search(rf"^(?:async )?function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            functions.append(source[start:end])
        script = HARNESS + "\n".join(functions) + "\n(async () => {\n" + scenario + "\n})().catch(error => { console.error(error); process.exitCode = 1; });"
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_scheduling_history_and_unknown_quota_are_not_current_health(self) -> None:
        self.run_console(("getKeyAvailability", "renderKeyHealthEvidence", "formatSyncError", "renderKeyQuota", "renderAccountQuota"), r"""
const key = {active: 1, total_used: 115, total_failed: 17, last_used_at: '2026-11-20T21:55:09Z'};
assert.equal(getKeyAvailability(key).label, '可调度');
assert.match(getKeyAvailability(key).detail, /不代表实时健康/);
assert.match(renderKeyHealthEvidence(key), /有历史成功/);
assert.doesNotMatch(renderKeyHealthEvidence(key), /最新成功|实时健康|当前健康/);
assert.match(renderKeyHealthEvidence({active: 1}), /尚无成功证据/);
assert.match(renderKeyHealthEvidence({total_failed: 2}), /仅有失败记录/);
assert.match(renderKeyQuota('tavily', key), /额度未知/);
assert.match(renderAccountQuota('tavily', key), /额度未知/);
assert.doesNotMatch(renderKeyQuota('tavily', key), /NaN|剩余 0/);
""")

    def test_key_table_summary_keeps_errors_in_detail_and_zero_distinct_from_unknown(self) -> None:
        self.run_console(("getKeyAvailability", "formatDisabledDetail", "renderKeyStatusSummary",
                          "renderKeyQuotaSummary", "renderKeyHealthEvidence", "formatSyncError", "renderKeyQuota", "renderAccountQuota", "quotaBar",
                          "drawerMetric", "drawerSection", "renderDrawerActionGroup", "getKeyDetailNeighbors", "renderDrawerNeighborNav", "openKeyDetail"), r"""
global.getFilteredKeys = (service, keys) => keys;
const key = {id: 251, key_masked: 'fc-demo***41f3', email: 'synthetic@example.invalid', active: 0,
  disabled_reason: 'quota_exhausted', disabled_detail: 'RAW_MARKER <unsafe> ' + 'quota exhausted '.repeat(100),
  usage_account_remaining: 0, usage_sync_error: 'SYNC_MARKER <unsafe>'};
for (const service of ['tavily', 'firecrawl', 'exa']) {
  const summary = renderKeyStatusSummary(service, key);
  assert.match(summary, /额度耗尽/);
  assert.match(renderKeyQuotaSummary(key), />0<.*\n/);
  assert.match(summary, /同步异常/);
  assert.doesNotMatch(summary, /RAW_MARKER|SYNC_MARKER|<unsafe>/);
  assert.ok(summary.length < 900, 'upstream diagnostic length must not grow the main row');
  const unknown = renderKeyQuotaSummary({active: 1});
  assert.match(unknown, /未知/);
  assert.doesNotMatch(unknown, /剩余 0/);
  global.getServicePayload = () => ({keys: [key]});
  global.getServiceDisplayLabel = () => service;
  let drawer;
  global.openDetailDrawer = value => { drawer = value; };
  const recentCalls = [];
  global.loadTokenRecentCalls = (...args) => { recentCalls.push(args); };
  openKeyDetail(service, key.id);
  assert.equal(drawer.title, `${service} Key #${key.id}`);
  assert.ok(drawer.bodyHtml.includes('id="key-recent-calls"'), 'key drawer embeds recent calls container');
  assert.ok(drawer.bodyHtml.includes('id="key-recent-events"'), 'key drawer embeds recent admin events container');
  assert.deepEqual(recentCalls[recentCalls.length - 1], [key.id, service, 'key'], 'key drawer loads recent calls by key scope');
  assert.ok(drawer.bodyHtml.includes(escapeHtml(key.email)));
  assert.ok(drawer.bodyHtml.includes(`id="key-email-input-${key.id}"`), 'key drawer exposes email editor');
  assert.ok(drawer.bodyHtml.includes(`value="${escapeHtml(key.email)}"`), 'key drawer email editor keeps current value');
  assert.ok(drawer.bodyHtml.includes(`onclick="updateKeyEmail('${service}', ${key.id}, this)"`), 'key drawer saves email');
  assert.ok(drawer.bodyHtml.includes('maxlength="200"'), 'key drawer bounds email length');
  assert.ok(drawer.bodyHtml.includes(escapeHtml(key.disabled_detail.trim())));
  assert.match(drawer.bodyHtml, /SYNC_MARKER &lt;unsafe&gt;/);
  assert.doesNotMatch(drawer.bodyHtml, /<unsafe>/);
  assert.ok(drawer.actionsHtml.includes(`openUsageLogs({ service: '${service}', keyId: ${key.id} })`), 'key drawer opens usage logs for that key');
  assert.ok(drawer.actionsHtml.includes(`openUsageLogs({ service: '${service}', keyId: ${key.id}, result: 'failed' })`), 'key drawer opens failed logs for that key');
  const restricted = {...key, active: 1, blocked_operations: {contents: {reason: 'team_blocked', detail: 'ENDPOINT_MARKER <unsafe>'}}, available_operations: ['search']};
  global.getServicePayload = () => ({keys: [restricted]});
  openKeyDetail(service, key.id);
  assert.match(drawer.bodyHtml, /ENDPOINT_MARKER &lt;unsafe&gt;/);
}
""")

    def test_sync_error_json_is_unwrapped_for_display(self) -> None:
        self.run_console(("getKeyAvailability", "renderKeyHealthEvidence", "formatSyncError", "renderKeyQuota", "renderAccountQuota", "quotaBar"), r"""
assert.equal(formatSyncError('{"success":false,"error":"Unauthorized: This account has been banned."}'), 'Unauthorized: This account has been banned.');
assert.equal(formatSyncError('{"message":"plain msg"}'), 'plain msg');
assert.equal(formatSyncError('{"detail":"d"}'), 'd');
assert.equal(formatSyncError('{"msg":"m"}'), 'm');
assert.equal(formatSyncError('{"error":"truncated json without closing brace'), 'truncated json without closing brace');
assert.equal(formatSyncError('plain error <unsafe>'), 'plain error <unsafe>');
assert.equal(formatSyncError(''), '');
assert.equal(formatSyncError(null), '');
assert.equal(formatSyncError(undefined), '');
const long = formatSyncError('x'.repeat(200));
assert.equal(long.length, 120);
assert.ok(long.endsWith('…'));
const key = {active: 1, usage_key_limit: 500, usage_key_used: 90, usage_key_remaining: 400,
  usage_synced_at: '2026-12-29T11:16:08Z',
  usage_sync_error: '{"success":false,"error":"Unauthorized: This account has been banned."}'};
const quota = renderKeyQuota('firecrawl', key);
assert.ok(quota.includes('最近错误: Unauthorized: This account has been banned.'), quota);
assert.ok(!quota.includes('{"success"'), quota);
assert.ok(!quota.includes('success'), 'raw JSON envelope is not shown');
const unknownKey = {active: 1, usage_sync_error: '{"success":false,"error":"Boom <unsafe>"}'};
const fallback = renderKeyQuota('tavily', unknownKey);
assert.ok(fallback.includes('同步失败：Boom &lt;unsafe&gt;'), fallback);
assert.ok(!fallback.includes('<unsafe>'), fallback);
""")

    def test_shared_key_rows_bound_email_and_preserve_actions_and_keyboard_entry(self) -> None:
        self.run_console(("getKeyAvailability", "getKeyRemaining", "getKeyRowClass", "formatDisabledDetail",
                          "renderKeyStatusSummary", "renderKeyQuotaSummary", "renderKeyUsageSummary", "renderKeyHealthEvidence", "renderKeys"), r"""
global.syncKeyToolbar = () => {};
global.getFilteredKeys = (service, keys) => keys;
global.getKeyTableState = () => ({page: 1});
global.getKeyPageSize = () => 10;
global.getServiceDisplayLabel = service => service;
const key = {id: 7, key_masked: 'fc-demo***f93b', email: 'long.<unsafe>@' + 'department'.repeat(20) + '.example.invalid',
  active: 1, usage_account_remaining: 993, total_used: 115, total_failed: 17};
for (const service of ['tavily', 'firecrawl', 'exa']) {
  renderKeys(service, [key]);
  const row = node(`keys-body-${service}`).innerHTML;
  assert.match(row, /class="key-email"/);
  assert.ok(row.includes(`title="${escapeHtml(key.email)}"`));
  assert.doesNotMatch(row, /<unsafe>/);
  assert.doesNotMatch(row, /role="button"|tabindex="0"/);
  assert.match(row, /<button class="key-detail-button" type="button" aria-label=/);
  assert.match(row, /class="key-select"/);
  assert.ok(row.includes(`onchange="toggleKeySelection('${service}', 7, this.checked)"`));
  assert.ok(row.includes('onclick="event.stopPropagation()"'), 'checkbox must not open detail drawer');
  assert.ok(row.includes(`openKeyDetail('${service}', 7)`));
  assert.ok(row.includes(`event.stopPropagation(); toggleKey('${service}', 7, 0, this)`));
  assert.match(row, />993<\/div>/);
  assert.match(row, /data-label="剩余额度" class="key-quota-cell"/);
  assert.equal((row.match(/<td /g) || []).length, 5);
  assert.match(row, /#7/);
  assert.ok(row.includes('成功率 <b>87%</b>'), 'key row shows success rate when samples exist');
  assert.doesNotMatch(row, /data-label="历史证据"/);
  renderKeys(service, [{...key, blocked_operations: {contents: {reason: 'team_blocked'}}, available_operations: ['search']}]);
  assert.match(node(`keys-body-${service}`).innerHTML, /恢复端点/);
}
""")

    def test_social_key_lists_separate_identity_status_and_recovery(self) -> None:
        self.run_console((), r"""
const keys = [
  {id: 'ready', index: 1, key_masked: 'xai-fixture***aaaa', schedulable: true},
  {id: 'cooling', index: 2, key_masked: 'xai-fixture***bbbb', schedulable: false,
    disabled_reason: 'rate_limited', schedule_until: '2999-01-01T00:00:00Z'},
  {id: 'empty', index: 3, key_masked: '<unsafe>***cccc', schedulable: false, disabled_reason: 'quota_exhausted'},
  {id: 'invalid', index: 4, key_masked: 'xai-fixture***dddd', schedulable: false, disabled_reason: 'auth_rejected'},
];
for (const mode of ['local', 'upstream']) {
  renderSocialKeySchedule(keys, mode, true);
  const html = node(`settings-social-${mode}-key-list`).innerHTML;
  assert.match(html, /key-identity-line/);
  assert.match(html, /可调度/);
  assert.match(html, /限流冷却/);
  assert.match(html, /额度耗尽/);
  assert.match(html, /凭证失效/);
  assert.match(html, /自动恢复/);
  assert.match(html, /&lt;unsafe&gt;/);
  assert.doesNotMatch(html, /<unsafe>|正常/);
  assert.equal((html.match(/<button/g) || []).length, 3);
  assert.ok(html.includes("resumeSocialUpstreamKey('cooling', this)"));
  renderSocialKeySchedule(keys, mode, false);
  const inactive = node(`settings-social-${mode}-key-list`).innerHTML;
  assert.match(inactive, /已保存，当前未启用/);
  assert.doesNotMatch(inactive, /<button/);
}
""")

    def test_key_usage_summary_rate_and_drawer_metric_hint(self) -> None:
        self.run_console(("getKeyAvailability", "formatDisabledDetail", "renderKeyUsageSummary", "renderKeyHealthEvidence", "formatSyncError", "renderKeyQuota", "renderAccountQuota", "quotaBar",
                          "drawerMetric", "drawerSection", "renderDrawerActionGroup", "getKeyDetailNeighbors", "renderDrawerNeighborNav", "openKeyDetail"), r"""
const html = renderKeyUsageSummary({total_used: 115, total_failed: 17, last_used_at: '2026-11-20T21:55:09Z'});
assert.ok(html.includes('成功率 <b>87%</b>'), html);
const empty = renderKeyUsageSummary({});
assert.ok(!empty.includes('成功率'), empty);
global.getFilteredKeys = (service, keys) => keys;
const key = {id: 9, key_masked: 'fc-demo***41f3', email: 'synthetic@example.invalid', active: 1, total_used: 58, total_failed: 5};
global.getServicePayload = () => ({keys: [key]});
global.getServiceDisplayLabel = () => 'Firecrawl';
let drawer;
global.openDetailDrawer = value => { drawer = value; };
global.loadTokenRecentCalls = () => {};
openKeyDetail('firecrawl', 9);
assert.ok(drawer.summaryHtml.includes('失败 5 · 成功率 92%'), drawer.summaryHtml);
assert.ok(drawer.actionsHtml.includes('copyCurrentViewLink()'), drawer.actionsHtml);
assert.ok(drawer.bodyHtml.includes('<span>成功率</span><strong>92%</strong>'), drawer.bodyHtml);
""")

    def test_key_drawer_navigation_buttons_follow_list_order(self) -> None:
        self.run_console(("getKeyAvailability", "formatDisabledDetail", "renderKeyHealthEvidence", "formatSyncError", "renderKeyQuota", "renderAccountQuota", "quotaBar",
                          "drawerMetric", "drawerSection", "renderDrawerActionGroup", "getKeyDetailNeighbors", "renderDrawerNeighborNav", "openKeyDetail"), r"""
global.getFilteredKeys = (service, keys) => keys;
const keys = [
  {id: 21, key_masked: 'fc-a***1', email: 'a@example.invalid', active: 1},
  {id: 22, key_masked: 'fc-b***2', email: 'b@example.invalid', active: 1},
  {id: 23, key_masked: 'fc-c***3', email: 'c@example.invalid', active: 1},
];
global.getServicePayload = () => ({keys});
global.getServiceDisplayLabel = () => 'Firecrawl';
let drawer;
global.openDetailDrawer = value => { drawer = value; };
global.loadTokenRecentCalls = () => {};
openKeyDetail('firecrawl', 22);
assert.ok(drawer.actionsHtml.includes(`onclick="openKeyDetail('firecrawl', 21)"`), drawer.actionsHtml);
assert.ok(drawer.actionsHtml.includes(`onclick="openKeyDetail('firecrawl', 23)"`), drawer.actionsHtml);
assert.ok(drawer.actionsHtml.includes('第 2 / 3 个'), drawer.actionsHtml);
openKeyDetail('firecrawl', 21);
assert.ok(drawer.actionsHtml.includes('title="已经是第一个 Key"'), drawer.actionsHtml);
openKeyDetail('firecrawl', 23);
assert.ok(drawer.actionsHtml.includes('title="已经是最后一个 Key"'), drawer.actionsHtml);
""")

    def test_quota_unknown_zero_and_stale_are_distinct(self) -> None:
        self.run_console(("renderKeyQuotaSummary",), r"""
assert.match(renderKeyQuotaSummary({}), /未知/);
assert.match(renderKeyQuotaSummary({usage_account_remaining: 0}), /已耗尽/);
assert.match(renderKeyQuotaSummary({usage_account_remaining: 993, usage_sync_stale: true,
  usage_synced_at: '2026-11-20T14:00:00Z'}), /记录已过期/);
assert.match(renderKeyQuotaSummary({usage_account_remaining: 993, usage_sync_stale: false,
  usage_synced_at: '2026-11-21T14:00:00Z'}), /最近同步/);
""")

    def test_exa_operation_limits_show_scope_and_allow_explicit_restore(self) -> None:
        self.run_console(("getKeyAvailability", "formatDisabledDetail", "renderKeyStatusSummary", "toggleKey"), r"""
const key = {id: 42, active: 1, blocked_operations: {contents: {reason: 'team_blocked', detail: '<fixture>'}}, available_operations: ['search']};
assert.equal(getKeyAvailability(key).schedulable, true);
assert.equal(getKeyAvailability(key).label, '部分端点受限');
assert.match(formatDisabledDetail(key), /contents.*TEAM_BLOCKED/);
assert.match(renderKeyStatusSummary('exa', key), /部分端点受限/);
assert.match(renderKeyStatusSummary('exa', key), /contents/);
assert.doesNotMatch(renderKeyStatusSummary('exa', key), /fixture/);
assert.match(formatDisabledDetail(key), /<fixture>/);
assert.doesNotMatch(renderKeyStatusSummary('exa', key), /<fixture>/);
key.blocked_operations.search = {reason: 'team_blocked'};
key.available_operations = [];
assert.equal(getKeyAvailability(key).schedulable, false);
assert.equal(getKeyAvailability(key).actionLabel, '恢复端点');
key.active = 0;
key.disabled_reason = 'manual';
assert.equal(getKeyAvailability(key).label, '手动禁用');
const calls = [];
api = async (...args) => { calls.push(args); return {ok: true}; };
await toggleKey('exa', 42, 1, node('restore'));
assert.deepEqual(calls, [['PUT', '/api/keys/42/toggle', {active: 1}]]);
""")

    def test_normal_key_filter_excludes_cooldown_disabled_and_partial_access(self) -> None:
        self.run_console(("getKeyAvailability", "getFilteredKeys", "parseTimeValue", "getKeyRiskScore",
                          "getKeyRemaining", "getKeyRowClass", "hasKeyIssue"), r"""
const state = {search: '', filter: 'active', sort: 'recent'};
global.getKeyTableState = () => state;
const keys = [
  {id: 1, active: 1},
  {id: 2, active: 1, schedule_until: '2999-01-01T00:00:00Z'},
  {id: 3, active: 1, blocked_operations: {contents: {reason: 'team_blocked'}}, available_operations: ['search']},
  {id: 4, active: 0, disabled_reason: 'manual'},
];
assert.deepEqual(getFilteredKeys('exa', keys).map(key => key.id), [1]);
state.filter = 'issue';
assert.deepEqual(getFilteredKeys('exa', keys).map(key => key.id), [2, 3, 4]);
state.filter = 'disabled';
assert.deepEqual(getFilteredKeys('exa', keys).map(key => key.id), [4]);
state.filter = 'all';
assert.equal(getFilteredKeys('exa', keys).length, 4);
""")

    def test_low_quota_filter_matches_remaining_threshold(self) -> None:
        self.run_console(("getKeyAvailability", "getFilteredKeys", "parseTimeValue", "getKeyRiskScore",
                          "getKeyRemaining", "getKeyRowClass", "hasKeyIssue"), r"""
const state = {search: '', filter: 'low', sort: 'risk'};
global.getKeyTableState = () => state;
const keys = [
  {id: 1, active: 1, usage_key_remaining: 0},
  {id: 2, active: 1, usage_key_remaining: 100},
  {id: 3, active: 1, usage_key_remaining: 101},
  {id: 4, active: 1},
  {id: 5, active: 1, usage_account_remaining: 50},
];
assert.deepEqual(getFilteredKeys('firecrawl', keys).map(key => key.id).sort((a, b) => a - b), [1, 2, 5]);
state.filter = 'active';
assert.ok(getFilteredKeys('firecrawl', keys).some(key => key.id === 5), 'low quota key stays schedulable');
""")

    def test_low_quota_filter_markup_present(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertIn('data-key-filter="low"', source)
        self.assertIn("setKeyFilter('${service}', 'low')", source)
        self.assertIn("title=\"剩余额度 ≤ 100\"", source)

    def test_token_rows_use_detail_button_instead_of_row_button_role(self) -> None:
        self.run_console(("renderTokens", "maskToken"), r"""
global.syncTokenToolbar = () => {};
global.getFilteredTokens = (service, tokens) => tokens;
global.getTokenRowClass = () => '';
global.renderTokenSummary = token => `<span>${token.id}</span>`;
global.getServiceDisplayLabel = service => service;
renderTokens('tavily', [{id: 3, token: 'tvly-abcdefghijklmnop', name: 'demo <bot>'}]);
const row = node('tokens-body-tavily').innerHTML;
assert.doesNotMatch(row, /role="button"|tabindex="0"/, 'row must not be a nested-interactive button');
assert.match(row, /<button class="token-detail-button" type="button" aria-label=/);
assert.ok(row.includes("openTokenDetail('tavily', 3)"));
assert.ok(row.includes("event.stopPropagation(); openTokenDetail('tavily', 3)"));
assert.ok(row.includes("event.stopPropagation(); copyTokenById('tavily', 3, this)"));
assert.ok(row.includes('tvly-****mnop'), 'masked token shown');
assert.ok(!row.includes('<bot>'));
""")

    def test_password_change_keeps_only_the_server_session(self) -> None:
        self.run_console(("changePwd", "clearStoredPasswords", "headers", "initConsole"), r"""
PWD = 'old-fixture';
storage.set(STORAGE_KEY, 'old-fixture');
storage.set(LEGACY_STORAGE_KEY, 'legacy-fixture');
node('settings-new-pwd').value = 'new-fixture';
const calls = [];
api = async (...args) => { calls.push(args); return {ok: true}; };
await changePwd(event(node('save-password')));
assert.deepEqual(calls, [['PUT', '/api/password', {password: 'new-fixture'}]]);
assert.equal(PWD, '');
assert.equal(storage.size, 0);
assert.equal(headers()['X-Admin-Password'], undefined);
assert.equal(node('settings-new-pwd').value, '');
assert.equal(node('settings-console-fields').disabled, false);
flushTimers();
node('settings-new-pwd').value = 'retry-fixture';
api = async () => { throw new Error('write unavailable'); };
await changePwd(event(node('save-password')));
assert.equal(node('settings-new-pwd').value, 'retry-fixture');
assert.match(node('settings-password-status').textContent, /保存密码失败/);
PWD = 'obsolete-fixture';
storage.set(STORAGE_KEY, 'obsolete-fixture');
global.INITIAL_AUTHENTICATED = true;
global.showDashboard = () => {};
global.applyInitialLogsHash = () => false;
await initConsole();
assert.equal(PWD, '');
assert.equal(storage.size, 0);
""")

    def test_overlay_focus_skips_controls_disabled_by_fieldset(self) -> None:
        self.run_console(("getFocusableElements",), r"""
const enabled = {matches: () => false, classList: {contains: () => false}, offsetParent: {}};
const disabled = {matches: selector => selector === ':disabled', classList: {contains: () => false}, offsetParent: {}};
assert.deepEqual(getFocusableElements({querySelectorAll: () => [enabled, disabled]}), [enabled]);
""")

    def test_settings_loading_error_retry_and_late_response(self) -> None:
        self.run_console(("loadSettings", "closeSettingsModal"), r"""
const first = deferred();
api = () => first.promise;
const oldLoad = loadSettings();
assert.equal(node('settings-tavily-fields').disabled, true);
assert.equal(node('settings-modal').attributes['aria-busy'], 'true');
closeSettingsModal();
const second = deferred();
api = () => second.promise;
const currentLoad = loadSettings();
second.resolve({tavily: {upstream_base_url: 'https://current.example'}, social: {}});
await currentLoad;
node('settings-tavily-upstream-base-url').value = 'https://new-draft.example';
first.resolve({tavily: {upstream_base_url: 'https://late.example'}, social: {}});
await oldLoad;
assert.equal(node('settings-tavily-upstream-base-url').value, 'https://new-draft.example');
assert.equal(node('settings-tavily-fields').disabled, false);
api = async () => { throw new Error('settings offline'); };
await loadSettings();
assert.equal(node('settings-social-fields').disabled, true);
assert.equal(node('settings-load-retry').classList.contains('hidden'), false);
assert.match(node('settings-load-status').textContent, /settings offline/);
api = async () => ({tavily: {}, social: {}});
await loadSettings();
assert.equal(node('settings-social-fields').disabled, false);
assert.equal(node('settings-load-retry').classList.contains('hidden'), true);
assert.equal(node('settings-modal').attributes['aria-busy'], 'false');
""")

    def test_provider_saves_and_key_recovery_preserve_other_drafts(self) -> None:
        self.run_console(("saveTavilySettings", "saveSocialSettings", "resumeSocialUpstreamKey", "closeSettingsModal"), r"""
latestSettings = {tavily: {mode: 'auto'}, social: {model: 'existing-social'}};
node('settings-social-model').value = 'unsaved-social';
node('settings-social-upstream-api-key').value = 'unsaved-fixture';
node('settings-social-clear-local-api-key').checked = true;
const save = deferred();
api = () => save.promise;
const saving = saveTavilySettings(event(node('save-tavily')));
assert.equal(node('settings-tavily-fields').disabled, true);
assert.equal(node('settings-social-fields').disabled, false);
save.resolve({tavily: {mode: 'pool'}, social: {model: 'server-social'}});
await saving;
assert.equal(node('settings-social-model').value, 'unsaved-social');
assert.equal(node('settings-social-upstream-api-key').value, 'unsaved-fixture');
assert.equal(node('settings-social-clear-local-api-key').checked, true);
assert.equal(latestSettings.social.model, 'existing-social');
node('settings-tavily-upstream-base-url').value = 'https://unsaved-tavily.example';
api = async () => ({tavily: {}, social: {model: 'saved-social'}});
await saveSocialSettings(event(node('save-social')));
assert.equal(node('settings-tavily-upstream-base-url').value, 'https://unsaved-tavily.example');
node('settings-social-model').value = 'another-draft';
node('settings-social-upstream-api-key').value = 'another-fixture';
api = async () => ({social: {active_key_scope: 'upstream', upstream_keys: [{id: 'one', index: 1, schedulable: true}]}});
await resumeSocialUpstreamKey('one', node('resume'));
assert.equal(node('settings-social-model').value, 'another-draft');
assert.equal(node('settings-social-upstream-api-key').value, 'another-fixture');
assert.match(node('settings-social-upstream-key-list').innerHTML, /可调度/);
flushTimers();
const late = deferred();
api = () => late.promise;
const lateSave = saveTavilySettings(event(node('save-tavily')));
closeSettingsModal();
node('settings-tavily-upstream-base-url').value = 'https://reopened-draft.example';
late.resolve({tavily: {upstream_base_url: 'https://previous-save.example'}});
await lateSave;
assert.equal(node('settings-tavily-upstream-base-url').value, 'https://reopened-draft.example');
""")

    def test_sync_usage_reports_result_counts_and_unsupported_detail(self) -> None:
        self.run_console(("syncUsage",), r"""
SERVICE_META.firecrawl = {label: 'Firecrawl', syncSupported: true};
const button = node('sync-button');
let refreshCalls = 0;
refresh = async () => { refreshCalls += 1; };
api = async () => ({ok: true, service: 'firecrawl', result: {requested: 477, synced: 12, skipped: 465, errors: 3}});
await syncUsage('firecrawl', true, button);
flushTimers();
assert.equal(refreshCalls, 1, 'successful write still refreshes');
assert.equal(button.disabled, false, 'button is re-enabled');
assert.deepEqual(toasts[toasts.length - 1], {message: 'Firecrawl 额度同步完成（成功 12 · 跳过 465 · 错误 3 · 共 477 个 Key）', type: 'warn'});
toasts.length = 0;
api = async () => ({ok: true, service: 'firecrawl', result: {requested: 477, synced: 477, skipped: 0, errors: 0}});
await syncUsage('firecrawl', true, button);
flushTimers();
assert.deepEqual(toasts[toasts.length - 1], {message: 'Firecrawl 额度同步完成（成功 477 · 跳过 0 · 错误 0 · 共 477 个 Key）', type: 'success'});
toasts.length = 0;
api = async () => ({ok: true, service: 'tavily', result: {requested: 60, synced: 0, skipped: 60, errors: 0, supported: false, detail: '当前走 Tavily 上游 Gateway，本地 API Key 池额度同步已停用'}});
await syncUsage('tavily', true, button);
flushTimers();
assert.deepEqual(toasts[toasts.length - 1], {message: '当前走 Tavily 上游 Gateway，本地 API Key 池额度同步已停用', type: 'warn'});
toasts.length = 0;
api = async () => ({ok: true, service: 'tavily', result: {supported: false}});
await syncUsage('tavily', true, button);
flushTimers();
assert.deepEqual(toasts[toasts.length - 1], {message: 'Tavily 额度同步不可用', type: 'warn'});
toasts.length = 0;
api = async () => ({ok: true, service: 'tavily'});
await syncUsage('tavily', true, button);
flushTimers();
assert.deepEqual(toasts[toasts.length - 1], {message: 'Tavily 额度同步完成（成功 0 · 跳过 0 · 错误 0）', type: 'success'});
toasts.length = 0;
api = async () => { throw new Error('boom'); };
await syncUsage('tavily', true, button);
flushTimers();
assert.ok(toasts.some(t => t.type === 'error' && t.message.includes('boom')), JSON.stringify(toasts));
""")

    def test_all_mutations_distinguish_write_success_from_refresh_failure(self) -> None:
        names = (
            "createToken", "createMySearchBootstrapToken", "addSingleKey", "importKeys",
            "describeKeyIngestionResult", "delToken", "delKey", "toggleKey", "syncUsage",
            "saveTavilySettings", "saveSocialSettings", "resumeSocialUpstreamKey", "refreshSocialModels",
        )
        self.run_console(names, r"""
const cases = [
  button => createToken('tavily', button),
  button => createMySearchBootstrapToken(button),
  button => addSingleKey('tavily', button),
  button => importKeys('tavily', button),
  button => delToken('tavily', 1, button),
  button => delKey('tavily', 1, button),
  button => toggleKey('tavily', 1, 1, button),
  button => syncUsage('tavily', true, button),
  button => saveTavilySettings(event(button)),
  button => saveSocialSettings(event(button)),
  button => resumeSocialUpstreamKey('one', button),
  button => refreshSocialModels(button),
];
for (const [index, action] of cases.entries()) {
  nodes.clear();
  toasts.length = 0;
  node('single-key-tavily').value = 'key-fixture';
  node('import-text-tavily').value = 'key-fixture';
  let writes = 0, reads = 0;
  api = async () => {
    writes += 1;
    return {ok: true, imported: 1, inserted: 1, tavily: {}, social: {}, probes: [{search_capable: true}]};
  };
  refresh = async () => { reads += 1; throw new Error('stats unavailable'); };
  await action(node(`action-${index}`));
  assert.equal(writes, 1, `case ${index} must write once`);
  assert.equal(reads, 1, `case ${index} must read once`);
  assert.match(node('dashboard-error-message').textContent, /但界面刷新失败.*stats unavailable/);
  assert.ok(toasts.some(toast => toast.type === 'warn'), `case ${index} refresh warning`);
  assert.ok(!toasts.some(toast => toast.type === 'error'), `case ${index} must not report write failure`);
  flushTimers();
  toasts.length = 0;
  node('single-key-tavily').value = 'retry-fixture';
  node('import-text-tavily').value = 'retry-fixture';
  writes = 0; reads = 0;
  api = async () => { writes += 1; throw new Error('write unavailable'); };
  await action(node(`action-${index}`));
  assert.equal(writes, 1);
  assert.equal(reads, 0, `case ${index} failed write must not refresh`);
  const localStatus = ['settings-tavily-status', 'settings-social-status'].map(id => node(id).textContent).join(' ');
  assert.ok(toasts.some(toast => toast.type === 'error') || localStatus.includes('write unavailable'), `case ${index} visible write failure`);
}
""")

    def test_delete_and_toggle_deduplicate_pending_actions_and_release_on_cancel(self) -> None:
        self.run_console(("delToken", "delKey", "toggleKey"), r"""
let writes = 0, confirmations = 0;
const request = deferred();
api = () => { writes += 1; return request.promise; };
const first = toggleKey('tavily', 42, 1, node('row-toggle'));
assert.equal(node('row-toggle').disabled, true);
await toggleKey('tavily', 42, 1, node('drawer-toggle'));
await delKey('tavily', 42, node('drawer-delete'));
assert.equal(writes, 1);
request.resolve({ok: true});
await first;
assert.equal(pendingMutations.size, 0);
const answer = deferred();
showConfirmDialog = () => { confirmations += 1; return answer.promise; };
const removing = delToken('tavily', 7, node('delete-token'));
await delToken('tavily', 7, node('delete-token-again'));
assert.equal(confirmations, 1);
answer.resolve(false);
await removing;
assert.equal(writes, 1);
assert.equal(pendingMutations.size, 0);
showConfirmDialog = async () => true;
api = async () => { writes += 1; throw new Error('delete rejected'); };
await delToken('tavily', 7, node('delete-token'));
assert.equal(writes, 2);
assert.equal(pendingMutations.size, 0);
assert.ok(toasts.some(toast => toast.type === 'error' && toast.message.includes('delete rejected')));
""")


if __name__ == "__main__":
    unittest.main()
