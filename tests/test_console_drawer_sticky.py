"""移动端详情抽屉吸顶标题栏 CSS 回归。"""

from __future__ import annotations

import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
CSS = REPO_ROOT / "proxy/static/css/console.css"


class MobileDrawerStickyHeaderTests(unittest.TestCase):
    def test_mobile_drawer_header_is_sticky_inside_720_block(self) -> None:
        css = CSS.read_text(encoding="utf-8")
        start = css.index("@media (max-width: 720px)")
        block = css[start:]
        head = block.split(".detail-drawer-head {", 1)[1].split("}", 1)[0]
        for token in ("position: sticky;", "top: -22px;", "margin: -22px -22px 0;", "background: var(--surface-strong);"):
            self.assertIn(token, head, token)
        # 桌面端头部保持静态（不吸顶）
        base = css[:start]
        self.assertNotIn("position: sticky;\n    top: -22px;", base)


if __name__ == "__main__":
    unittest.main()
