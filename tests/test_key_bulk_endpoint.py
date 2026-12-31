"""批量 API Key 操作端点：POST /api/keys/bulk。"""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx


ROOT = Path(__file__).resolve().parents[1]
PROXY_ROOT = ROOT / "proxy"
if str(PROXY_ROOT) not in sys.path:
    sys.path.insert(0, str(PROXY_ROOT))


spec = importlib.util.spec_from_file_location("key_bulk_test_server", PROXY_ROOT / "server.py")
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)

HEADERS = {"X-Admin-Password": "admin-test"}


class KeyBulkEndpointTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.db_path = Path(self.directory.name) / "proxy.db"
        self.env = patch.dict(os.environ, {"MYSEARCH_PROXY_DB_PATH": str(self.db_path)})
        self.env.start()
        server.db.close_conn()
        server.db.init_db()
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app), base_url="http://test")
        self.password = patch.object(server, "get_admin_password", return_value="admin-test")
        self.password.start()

    async def asyncTearDown(self):
        self.password.stop()
        await self.client.aclose()
        server.db.close_conn()
        self.env.stop()
        self.directory.cleanup()

    async def test_bulk_endpoint_requires_admin(self) -> None:
        response = await self.client.post(
            "/api/keys/bulk", json={"service": "firecrawl", "action": "disable", "ids": [1]}
        )
        self.assertEqual(response.status_code, 401)

    async def test_bulk_enable_and_disable_are_scoped_to_service(self) -> None:
        first = server.db.add_key("fc-bulk-key-1111111111", "", "firecrawl")
        second = server.db.add_key("fc-bulk-key-2222222222", "", "firecrawl")
        other = server.db.add_key("tvly-bulk-key-333333", "", "tavily")
        conn = server.db.get_conn()
        conn.execute(
            "UPDATE api_keys SET active = 0, disabled_reason = 'quota_exhausted', disabled_detail = 'x', "
            "blocked_operations = '{\"contents\":{\"reason\":\"team_blocked\"}}' WHERE id IN (?, ?, ?)",
            (first["id"], second["id"], other["id"]),
        )
        conn.commit()

        enable_resp = await self.client.post(
            "/api/keys/bulk",
            json={"service": "firecrawl", "action": "enable", "ids": [first["id"], second["id"], other["id"]]},
            headers=HEADERS,
        )
        self.assertEqual(enable_resp.status_code, 200)
        self.assertEqual(enable_resp.json()["updated"], 2)
        self.assertEqual(server.db.get_key_by_id(first["id"])["active"], 1)
        self.assertEqual(server.db.get_key_by_id(first["id"])["disabled_reason"], "")
        self.assertEqual(server.db.get_key_by_id(first["id"])["blocked_operations"], "{}")
        self.assertEqual(server.db.get_key_by_id(other["id"])["active"], 0, "other service untouched")

        disable_resp = await self.client.post(
            "/api/keys/bulk",
            json={"service": "firecrawl", "action": "disable", "ids": [first["id"], second["id"]]},
            headers=HEADERS,
        )
        self.assertEqual(disable_resp.status_code, 200)
        self.assertEqual(disable_resp.json()["updated"], 2)
        disabled = server.db.get_key_by_id(first["id"])
        self.assertEqual(disabled["active"], 0)
        self.assertEqual(disabled["disabled_reason"], "manual")
        self.assertTrue(disabled["disabled_at"])

    async def test_bulk_delete_is_scoped_to_service(self) -> None:
        first = server.db.add_key("fc-bulk-key-4444444444", "", "firecrawl")
        second = server.db.add_key("fc-bulk-key-5555555555", "", "firecrawl")
        other = server.db.add_key("tvly-bulk-key-666666", "", "tavily")
        response = await self.client.post(
            "/api/keys/bulk",
            json={"service": "firecrawl", "action": "delete", "ids": [first["id"], other["id"]]},
            headers=HEADERS,
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["deleted"], 1)
        self.assertEqual(payload["updated"], 1)
        self.assertIsNone(server.db.get_key_by_id(first["id"]))
        self.assertIsNotNone(server.db.get_key_by_id(second["id"]))
        self.assertIsNotNone(server.db.get_key_by_id(other["id"]), "other service untouched")

    async def test_bulk_validation(self) -> None:
        key = server.db.add_key("fc-bulk-key-7777777777", "", "firecrawl")
        cases = [
            {"service": "firecrawl", "action": "nope", "ids": [key["id"]]},
            {"service": "firecrawl", "action": "enable", "ids": []},
            {"service": "firecrawl", "action": "enable", "ids": "1"},
            {"service": "firecrawl", "action": "enable", "ids": [True]},
            {"service": "firecrawl", "action": "enable", "ids": ["1"]},
            {"service": "firecrawl", "action": "enable", "ids": [0]},
            {"service": "firecrawl", "action": "enable", "ids": list(range(1, 1002))},
            {"service": "unknown", "action": "enable", "ids": [key["id"]]},
        ]
        for body in cases:
            response = await self.client.post("/api/keys/bulk", json=body, headers=HEADERS)
            self.assertEqual(response.status_code, 400, body)
        bad_json = await self.client.post(
            "/api/keys/bulk", content="not-json", headers={**HEADERS, "Content-Type": "application/json"}
        )
        self.assertEqual(bad_json.status_code, 400)
        not_object = await self.client.post("/api/keys/bulk", json=[1], headers=HEADERS)
        self.assertEqual(not_object.status_code, 400)

    async def test_bulk_deduplicates_ids(self) -> None:
        key = server.db.add_key("fc-bulk-key-8888888888", "", "firecrawl")
        response = await self.client.post(
            "/api/keys/bulk",
            json={"service": "firecrawl", "action": "disable", "ids": [key["id"], key["id"]]},
            headers=HEADERS,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["updated"], 1)


if __name__ == "__main__":
    unittest.main()
