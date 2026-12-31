"""Token 改名 / Key 邮箱保存的前端交互测试。"""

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
const document = {
  getElementById(id) {
    if (!nodes.has(id)) nodes.set(id, {id, value: '', disabled: false});
    return nodes.get(id);
  },
};
const pendingMutations = new Set();
const calls = {api: [], toasts: [], refresh: [], tokens: [], keys: []};
const getRefreshScopeForService = service => ({service});
const showToast = (message, type) => calls.toasts.push({message, type});
let apiHandler = async () => ({});
const api = async (method, path, body) => {
  calls.api.push({method, path, body});
  return apiHandler(method, path, body);
};
let refreshResult = true;
const refreshAfterMutation = async (message, options) => {
  calls.refresh.push({message, options});
  return refreshResult;
};
const runWithBusyButton = async (button, labels, task) => task();
const openTokenDetail = (service, id) => calls.tokens.push([service, id]);
const openKeyDetail = (service, id) => calls.keys.push([service, id]);
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleResourceEditTests(unittest.TestCase):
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

    def test_rename_token_saves_trims_and_reopens_drawer(self) -> None:
        self.run_console(("renameToken",), r"""
document.getElementById('token-name-input-5').value = '  Content Team  ';
const button = {disabled: false, isConnected: true, closest: selector => selector === '.detail-drawer' ? {} : null};
(async () => {
  await renameToken('tavily', 5, button);
  assert.deepEqual(calls.api, [{method: 'PATCH', path: '/api/tokens/5', body: {name: 'Content Team'}}]);
  assert.equal(calls.toasts.at(-1).message, 'Token 名称已更新');
  assert.equal(calls.refresh.length, 1);
  assert.deepEqual(calls.refresh[0].options, {force: true, scope: {service: 'tavily'}});
  assert.deepEqual(calls.tokens, [['tavily', 5]]);
  assert.equal(pendingMutations.size, 0);
})();
""")

    def test_rename_token_allows_clearing_and_skips_reopen_when_refresh_fails(self) -> None:
        self.run_console(("renameToken",), r"""
document.getElementById('token-name-input-6').value = '   ';
const button = {disabled: false, isConnected: true, closest: selector => selector === '.detail-drawer' ? {} : null};
(async () => {
  await renameToken('tavily', 6, button);
  assert.deepEqual(calls.api[0].body, {name: ''});
  assert.equal(calls.toasts.at(-1).message, 'Token 名称已清空');
  assert.deepEqual(calls.tokens, [['tavily', 6]]);
  refreshResult = false;
  document.getElementById('token-name-input-6').value = 'New';
  await renameToken('tavily', 6, button);
  assert.equal(calls.api.length, 2);
  assert.equal(calls.tokens.length, 1, 'failed refresh must not reopen stale drawer');
})();
""")

    def test_rename_token_rejects_too_long_and_reports_errors(self) -> None:
        self.run_console(("renameToken",), r"""
document.getElementById('token-name-input-7').value = 'x'.repeat(121);
const button = {disabled: false, isConnected: true, closest: () => ({})};
(async () => {
  await renameToken('tavily', 7, button);
  assert.equal(calls.api.length, 0);
  assert.equal(calls.toasts.at(-1).type, 'warn');
  assert.match(calls.toasts.at(-1).message, /120/);
  document.getElementById('token-name-input-7').value = 'Valid';
  apiHandler = async () => { throw new Error('boom'); };
  await renameToken('tavily', 7, button);
  assert.equal(calls.toasts.at(-1).type, 'error');
  assert.match(calls.toasts.at(-1).message, /boom/);
  assert.equal(calls.refresh.length, 0);
  assert.equal(pendingMutations.size, 0);
})();
""")

    def test_update_key_email_saves_and_validates(self) -> None:
        self.run_console(("updateKeyEmail",), r"""
document.getElementById('key-email-input-9').value = '  ops@example.com  ';
const button = {disabled: false, isConnected: true, closest: selector => selector === '.detail-drawer' ? {} : null};
(async () => {
  await updateKeyEmail('firecrawl', 9, button);
  assert.deepEqual(calls.api, [{method: 'PATCH', path: '/api/keys/9', body: {email: 'ops@example.com'}}]);
  assert.equal(calls.toasts.at(-1).message, 'Key 邮箱已更新');
  assert.deepEqual(calls.keys, [['firecrawl', 9]]);
  assert.equal(pendingMutations.size, 0);
  document.getElementById('key-email-input-9').value = 'x'.repeat(201);
  await updateKeyEmail('firecrawl', 9, button);
  assert.equal(calls.api.length, 1);
  assert.equal(calls.toasts.at(-1).type, 'warn');
  assert.match(calls.toasts.at(-1).message, /200/);
  pendingMutations.add('key:9');
  document.getElementById('key-email-input-9').value = 'a@example.com';
  await updateKeyEmail('firecrawl', 9, button);
  assert.equal(calls.api.length, 1, 'pending mutation must block duplicate save');
  pendingMutations.delete('key:9');
})();
""")
