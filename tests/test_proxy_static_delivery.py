"""控制台静态资源与响应压缩的回归测试（gzip + 版本化静态资源长期缓存）。"""

from __future__ import annotations

import importlib.util
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "proxy") not in sys.path:
    sys.path.insert(0, str(ROOT / "proxy"))
spec = importlib.util.spec_from_file_location("static_delivery_test_server", ROOT / "proxy/server.py")
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)


def _asset_version() -> str:
    template = (ROOT / "proxy/templates/console.html").read_text(encoding="utf-8")
    match = re.search(r"console-redesign-\d+", template)
    assert match is not None, "console.html must carry an asset version"
    return match.group(0)


class StaticDeliveryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"MYSEARCH_PROXY_DB_PATH": str(Path(self.directory.name) / "proxy.db")})
        self.env.start()
        server.db.close_conn()
        server.db.init_db()
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app), base_url="http://test")

    async def asyncTearDown(self):
        await self.client.aclose()
        server.db.close_conn()
        self.env.stop()
        self.directory.cleanup()

    async def test_versioned_static_asset_is_gzip_and_immutable(self):
        css = (ROOT / "proxy/static/css/console.css").read_bytes()
        response = await self.client.get(f"/static/css/console.css?v={_asset_version()}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("content-encoding"), "gzip")
        self.assertEqual(response.headers.get("cache-control"), "public, max-age=31536000, immutable")
        self.assertEqual(response.content, css)

    async def test_unversioned_static_asset_stays_revalidated(self):
        response = await self.client.get("/static/css/console.css")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("content-encoding"), "gzip")
        self.assertIsNone(response.headers.get("cache-control"))

    async def test_console_html_is_compressed_and_small_responses_are_not(self):
        html = await self.client.get("/")
        self.assertEqual(html.status_code, 200)
        self.assertEqual(html.headers.get("content-encoding"), "gzip")
        self.assertIn(_asset_version(), html.text)
        health = await self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertIsNone(health.headers.get("content-encoding"))


if __name__ == "__main__":
    unittest.main()
