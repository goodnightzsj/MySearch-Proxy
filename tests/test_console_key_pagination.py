"""Key 表每页条数选择器回归测试。"""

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
const KEY_PAGE_SIZE = 20;
const MOBILE_KEY_PAGE_SIZE = 5;
const KEY_PAGE_SIZE_OPTIONS = [5, 10, 20, 50, 100];
const tableControls = {tokens: {}, keys: {}};
let mobile = false;
const window = { matchMedia: () => ({ matches: mobile }) };
const rendered = [];
const getServicePayload = service => ({ keys: [{ id: 1, service }] });
const renderKeys = (service, keys) => rendered.push([service, keys.length]);
"""

FUNCTIONS = ("getKeyTableState", "defaultKeyPageSize", "getKeyPageSize", "setKeyPageSize")


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleKeyPaginationTests(unittest.TestCase):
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

    def test_page_size_defaults_override_and_validation(self) -> None:
        self.run_console(r"""
assert.equal(getKeyPageSize('firecrawl'), 20, 'desktop default');
mobile = true;
assert.equal(getKeyPageSize('firecrawl'), 5, 'mobile default');
mobile = false;
const state = getKeyTableState('firecrawl');
state.page = 3;
setKeyPageSize('firecrawl', '50');
assert.equal(state.pageSize, 50);
assert.equal(state.page, 1, 'changing page size resets to first page');
assert.deepEqual(rendered, [['firecrawl', 1]]);
mobile = true;
assert.equal(getKeyPageSize('firecrawl'), 50, 'explicit page size overrides mobile default');
setKeyPageSize('firecrawl', '7');
assert.equal(state.pageSize, 50, 'unsupported page size ignored');
assert.equal(rendered.length, 1, 'invalid change does not re-render');
""")

    def test_markup_and_styles_present(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertIn("const KEY_PAGE_SIZE_OPTIONS = [5, 10, 20, 50, 100];", source)
        self.assertIn("onchange=\"setKeyPageSize('${service}', this.value)\"", source)
        self.assertIn('class="table-page-size"', source)
        self.assertIn('id="key-page-size-${service}"', source)
        css = CSS.read_text(encoding="utf-8")
        self.assertIn(".usage-logs-page-size,\n.table-page-size {", css)
        self.assertIn(".usage-logs-page-size select,\n.table-page-size select {", css)


if __name__ == "__main__":
    unittest.main()
