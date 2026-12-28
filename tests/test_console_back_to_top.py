"""悬浮「回到顶部」按钮：模板契约、CSS 与滚动阈值行为回归测试。"""

from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
CONSOLE = REPO_ROOT / "proxy/static/js/console.js"
CSS = REPO_ROOT / "proxy/static/css/console.css"
TEMPLATES = REPO_ROOT / "proxy/templates"

HARNESS = r"""
const assert = require('node:assert/strict');
const BACK_TO_TOP_THRESHOLD = 600;
const classes = new Set();
const button = {
  classList: {
    toggle(name, force) { if (force) classes.add(name); else classes.delete(name); },
    contains: name => classes.has(name),
  },
};
let reduceMotion = false;
const listeners = [];
const scrollCalls = [];
const window = {
  scrollY: 0,
  pageYOffset: 0,
  matchMedia: () => ({matches: reduceMotion}),
  addEventListener: (type, handler, options) => listeners.push({type, handler, options}),
  scrollTo: options => scrollCalls.push(options),
};
const document = {getElementById: id => (id === 'back-to-top' ? button : null)};
"""

FUNCTIONS = ("syncBackToTop", "scrollToTop", "initBackToTop")


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleBackToTopTests(unittest.TestCase):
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

    def test_scroll_threshold_toggles_visibility(self) -> None:
        self.run_console(r"""
syncBackToTop();
assert.equal(classes.has('is-visible'), false, 'top of page hides button');
window.scrollY = 600;
syncBackToTop();
assert.equal(classes.has('is-visible'), false, 'exactly at threshold stays hidden');
window.scrollY = 601;
syncBackToTop();
assert.equal(classes.has('is-visible'), true, 'past threshold shows button');
window.scrollY = 0;
syncBackToTop();
assert.equal(classes.has('is-visible'), false, 'back at top hides again');
""")

    def test_scroll_to_top_respects_reduced_motion(self) -> None:
        self.run_console(r"""
scrollToTop();
assert.deepEqual(scrollCalls, [{top: 0, behavior: 'smooth'}]);
reduceMotion = true;
scrollToTop();
assert.deepEqual(scrollCalls[1], {top: 0, behavior: 'auto'});
""")

    def test_init_registers_passive_scroll_listener_and_syncs_once(self) -> None:
        self.run_console(r"""
window.scrollY = 900;
initBackToTop();
assert.equal(listeners.length, 1);
assert.equal(listeners[0].type, 'scroll');
assert.equal(listeners[0].options.passive, true);
assert.equal(classes.has('is-visible'), true, 'initial sync runs on init');
listeners[0].handler();
assert.equal(classes.has('is-visible'), true);
""")

    def test_templates_css_and_boot_hook(self) -> None:
        for name in ("console.html", "mysearch.html"):
            html = (TEMPLATES / name).read_text(encoding="utf-8")
            self.assertIn('class="back-to-top" id="back-to-top"', html, name)
            self.assertIn('onclick="scrollToTop()"', html, name)
            self.assertIn('aria-label="回到顶部"', html, name)
            # 按钮放在 #dashboard 结束标签之前（弹层打开时随 dashboard 一起 inert）
            self.assertIn('<span aria-hidden="true">↑</span></button>\n</div>', html, name)
            self.assertGreater(html.index('id="back-to-top"'), html.index('<div id="dashboard"'), name)
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertIn("const BACK_TO_TOP_THRESHOLD = 600;", source)
        self.assertIn("initBackToTop();", source)
        css = CSS.read_text(encoding="utf-8")
        for token in (
            ".back-to-top {",
            ".back-to-top.is-visible {",
            ".back-to-top:focus-visible",
            "visibility: hidden;",
        ):
            self.assertIn(token, css)


if __name__ == "__main__":
    unittest.main()
