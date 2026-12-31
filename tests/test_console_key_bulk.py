"""API Key 批量选择与批量操作前端测试。"""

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
const keySelections = {};
const pendingMutations = new Set();
const nodes = new Map();
function node(id) {
  if (!nodes.has(id)) {
    const classes = new Set();
    nodes.set(id, {
      id, textContent: '', checked: false, indeterminate: false,
      classList: {
        toggle(name, force) {
          const add = force === undefined ? !classes.has(name) : force;
          if (add) classes.add(name); else classes.delete(name);
          return add;
        },
        contains: name => classes.has(name),
      },
    });
  }
  return nodes.get(id);
}
let visibleInputs = [];
const document = {
  getElementById: node,
  querySelectorAll: selector => selector.includes('input.key-select') ? visibleInputs : [],
};
const fmtNum = value => Number(value).toLocaleString('en-US');
const calls = {rendered: [], api: [], toasts: [], refresh: [], confirm: []};
const getServicePayload = () => ({keys: [{id: 1}, {id: 2}, {id: 3}]});
let filteredKeys = [];
const getFilteredKeys = (service, keys) => filteredKeys;
const renderKeys = (service, keys) => calls.rendered.push([service, keys.length]);
const getRefreshScopeForService = service => ({service});
const showToast = (message, type) => calls.toasts.push({message, type});
let confirmResult = true;
const showConfirmDialog = async options => { calls.confirm.push(options); return confirmResult; };
let apiHandler = async () => ({updated: 2, deleted: 1});
const api = async (method, path, body) => {
  calls.api.push({method, path, body});
  return apiHandler(method, path, body);
};
const runWithBusyButton = async (button, labels, task) => task();
const refreshAfterMutation = async (message, options) => {
  calls.refresh.push({message, options});
  return true;
};
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleKeyBulkTests(unittest.TestCase):
    def run_console(self, names: tuple[str, ...], scenario: str) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        functions = []
        for name in dict.fromkeys(names):
            match = re.search(rf"^(?:async )?function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            functions.append(source[start:end])
        script = HARNESS + "\n".join(functions) + "\n(async () => {\n" + scenario + "\n})().catch(error => { console.error(error); process.exitCode = 1; });"
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_selection_helpers_toggle_page_and_prune(self) -> None:
        self.run_console(("getSelectedKeyIds", "pruneKeySelection", "syncKeyBulkBar",
                          "toggleKeySelection", "setVisibleKeysSelected",
                          "toggleVisibleKeysSelection", "clearKeySelection"), r"""
toggleKeySelection('firecrawl', 1, true);
assert.deepEqual([...getSelectedKeyIds('firecrawl')], [1]);
assert.equal(calls.rendered.at(-1)[0], 'firecrawl');
visibleInputs = [
  {dataset: {keyId: '1'}, checked: true},
  {dataset: {keyId: '2'}, checked: false},
];
setVisibleKeysSelected('firecrawl', true);
assert.deepEqual([...getSelectedKeyIds('firecrawl')].sort(), [1, 2]);
visibleInputs = [
  {dataset: {keyId: '1'}, checked: true},
  {dataset: {keyId: '2'}, checked: true},
];
toggleVisibleKeysSelection('firecrawl');
assert.deepEqual([...getSelectedKeyIds('firecrawl')], []);
setVisibleKeysSelected('firecrawl', true);
pruneKeySelection('firecrawl', [{id: 2}]);
assert.deepEqual([...getSelectedKeyIds('firecrawl')], [2]);
syncKeyBulkBar('firecrawl', {selectedCount: 2, selectedOnPage: 1, allVisibleSelected: false, hasVisible: true});
assert.equal(node('key-bulk-count-firecrawl').textContent, '已选 2 个 Key');
assert.equal(node('key-bulk-page-firecrawl').textContent, '全选本页');
assert.equal(node('key-select-all-firecrawl').checked, false);
assert.equal(node('key-select-all-firecrawl').indeterminate, true);
assert.equal(node('key-bulk-bar-firecrawl').classList.contains('hidden'), false);
syncKeyBulkBar('firecrawl', {selectedCount: 2, selectedOnPage: 2, allVisibleSelected: true, hasVisible: true});
assert.equal(node('key-bulk-page-firecrawl').textContent, '取消本页');
assert.equal(node('key-select-all-firecrawl').checked, true);
assert.equal(node('key-select-all-firecrawl').indeterminate, false);
clearKeySelection('firecrawl');
assert.equal(getSelectedKeyIds('firecrawl').size, 0);
syncKeyBulkBar('firecrawl', {selectedCount: 0, selectedOnPage: 0, allVisibleSelected: false, hasVisible: true});
assert.equal(node('key-bulk-bar-firecrawl').classList.contains('hidden'), true);
""")

    def test_filtered_selection_toggles_only_filtered_and_syncs_button(self) -> None:
        self.run_console(("getSelectedKeyIds", "toggleFilteredKeysSelection", "syncKeyFilterSelectButton"), r"""
getSelectedKeyIds('firecrawl').add(3);
getSelectedKeyIds('firecrawl').add(1);
filteredKeys = [{id: 1}, {id: 2}];
toggleFilteredKeysSelection('firecrawl');
assert.deepEqual([...getSelectedKeyIds('firecrawl')].sort(), [1, 2, 3]);
toggleFilteredKeysSelection('firecrawl');
assert.deepEqual([...getSelectedKeyIds('firecrawl')], [3], 'toggle off removes only filtered keys');
filteredKeys = [];
const before = calls.rendered.length;
toggleFilteredKeysSelection('firecrawl');
assert.equal(calls.rendered.length, before, 'empty filter is a no-op');
syncKeyFilterSelectButton('firecrawl', [{id: 1}, {id: 2}], getSelectedKeyIds('firecrawl'));
assert.equal(node('key-select-filtered-firecrawl').textContent, '全选筛选结果（2）');
assert.equal(node('key-select-filtered-firecrawl').disabled, false);
getSelectedKeyIds('firecrawl').add(1);
getSelectedKeyIds('firecrawl').add(2);
syncKeyFilterSelectButton('firecrawl', [{id: 1}, {id: 2}], getSelectedKeyIds('firecrawl'));
assert.equal(node('key-select-filtered-firecrawl').textContent, '取消筛选结果');
syncKeyFilterSelectButton('firecrawl', [], getSelectedKeyIds('firecrawl'));
assert.equal(node('key-select-filtered-firecrawl').disabled, true);
""")

    def test_bulk_key_action_enable_keeps_selection_and_delete_clears(self) -> None:
        self.run_console(("getSelectedKeyIds", "bulkKeyAction"), r"""
getSelectedKeyIds('firecrawl').add(11);
getSelectedKeyIds('firecrawl').add(12);
const button = {disabled: false};
(async () => {
  await bulkKeyAction('firecrawl', 'enable', button);
  assert.deepEqual(calls.api, [{method: 'POST', path: '/api/keys/bulk', body: {service: 'firecrawl', action: 'enable', ids: [11, 12]}}]);
  assert.equal(calls.toasts.at(-1).message, '已启用 2 个 API Key');
  assert.equal(calls.refresh.length, 1);
  assert.deepEqual([...getSelectedKeyIds('firecrawl')].sort(), [11, 12]);
  assert.equal(pendingMutations.size, 0);

  await bulkKeyAction('firecrawl', 'delete', button);
  assert.equal(calls.confirm.length, 1);
  assert.match(calls.confirm[0].title, /批量删除 2 个/);
  assert.equal(calls.api.length, 2);
  assert.equal(calls.toasts.at(-1).message, '已删除 1 个 API Key');
  assert.equal(getSelectedKeyIds('firecrawl').size, 0);
})();
""")

    def test_bulk_delete_cancel_keeps_selection_and_pending_cleared(self) -> None:
        self.run_console(("getSelectedKeyIds", "bulkKeyAction"), r"""
getSelectedKeyIds('tavily').add(7);
confirmResult = false;
const button = {disabled: false};
(async () => {
  await bulkKeyAction('tavily', 'delete', button);
  assert.equal(calls.confirm.length, 1);
  assert.equal(calls.api.length, 0);
  assert.deepEqual([...getSelectedKeyIds('tavily')], [7]);
  assert.equal(pendingMutations.size, 0);
})();
""")

    def test_bulk_action_error_and_duplicate_pending(self) -> None:
        self.run_console(("getSelectedKeyIds", "bulkKeyAction"), r"""
getSelectedKeyIds('exa').add(5);
apiHandler = async () => { throw new Error('boom'); };
const button = {disabled: false};
(async () => {
  await bulkKeyAction('exa', 'disable', button);
  assert.equal(calls.toasts.at(-1).type, 'error');
  assert.match(calls.toasts.at(-1).message, /boom/);
  assert.equal(calls.refresh.length, 0);
  assert.equal(pendingMutations.size, 0);
  pendingMutations.add('keys-bulk:exa');
  const before = calls.api.length;
  await bulkKeyAction('exa', 'enable', button);
  assert.equal(calls.api.length, before, 'pending mutation must block duplicate bulk action');
  pendingMutations.delete('keys-bulk:exa');
  getSelectedKeyIds('exa').clear();
  await bulkKeyAction('exa', 'enable', button);
  assert.equal(calls.api.length, before, 'empty selection does nothing');
})();
""")

    def test_markup_and_styles_present(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertIn('id="key-bulk-bar-${service}"', source)
        self.assertIn('id="key-select-all-${service}"', source)
        self.assertIn('class="key-select"', source)
        self.assertIn('id="key-select-filtered-${service}"', source)
        self.assertIn("toggleFilteredKeysSelection('${service}')", source)
        self.assertIn("bulkKeyAction('${service}', 'enable', this)", source)
        self.assertIn("bulkKeyAction('${service}', 'disable', this)", source)
        self.assertIn("bulkKeyAction('${service}', 'delete', this)", source)
        self.assertIn("toggleKeySelection('${service}', ${key.id}, this.checked)", source)
        css = CSS.read_text(encoding="utf-8")
        for selector in (".key-bulk-bar", ".key-bulk-actions", ".key-select-all-label", ".key-identity-row", ".key-identity-main", ".key-caption-row"):
            self.assertIn(selector, css)


if __name__ == "__main__":
    unittest.main()
