"""无障碍语义标记回归（axe-core 清零后钉住的模板 / 代码块契约）。"""

from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ConsoleAccessibilityMarkupTests(unittest.TestCase):
    def test_login_pages_expose_main_landmark_and_h1(self):
        for name in ("console.html", "mysearch.html"):
            with self.subTest(page=name):
                html = (ROOT / "proxy/templates" / name).read_text(encoding="utf-8")
                self.assertIn('<main id="login-box" class="auth card', html)
                self.assertIn("<h1>登录", html)
                self.assertNotIn("<h2>登录", html)

    def test_detail_drawer_uses_div_dialog_not_aside(self):
        for name in ("console.html", "mysearch.html"):
            with self.subTest(page=name):
                html = (ROOT / "proxy/templates" / name).read_text(encoding="utf-8")
                self.assertIn('<div class="detail-drawer card" role="dialog"', html)
                self.assertNotIn('<aside class="detail-drawer', html)

    def test_mysearch_dashboard_content_is_inside_main_landmark(self):
        html = (ROOT / "proxy/templates/mysearch.html").read_text(encoding="utf-8")
        self.assertIn('<main class="container">', html)

    def test_scrollable_code_blocks_are_keyboard_focusable(self):
        js = (ROOT / "proxy/static/js/console.js").read_text(encoding="utf-8")
        for element_id in ("social-proxy-env", "social-mysearch-env", "mysearch-proxy-env", "mysearch-install-cmd"):
            self.assertIn(f'id="{element_id}" tabindex="0"', js)
        self.assertIn('id="curl-example-${service}" tabindex="0"', js)


if __name__ == "__main__":
    unittest.main()
