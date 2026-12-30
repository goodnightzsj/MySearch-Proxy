"""移动端顶栏品牌样式回归：隐藏 kicker、标题单行不换行。"""

from __future__ import annotations

import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
CSS = REPO_ROOT / "proxy/static/css/console.css"


class MobileTopbarStylesTests(unittest.TestCase):
    def test_mobile_brand_hides_kicker_and_keeps_title_on_one_line(self) -> None:
        css = CSS.read_text(encoding="utf-8")
        start = css.index("@media (max-width: 720px)")
        block = css[start:]
        for token in (
            ".ops-brand {\n    min-width: 0;\n    gap: 8px;",
            ".ops-brand-copy span {\n    display: none;",
            ".ops-brand-copy h1 {\n    margin-top: 0;\n    font-size: 15px;\n    white-space: nowrap;",
        ):
            self.assertIn(token, block)


if __name__ == "__main__":
    unittest.main()
