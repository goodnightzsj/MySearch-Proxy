"""Token 改名与 Key 邮箱编辑端点：PATCH /api/tokens/{id}、PATCH /api/keys/{id}。"""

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


spec = importlib.util.spec_from_file_location("token_key_update_test_server", PROXY_ROOT / "server.py")
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)

HEADERS = {"X-Admin-Password": "admin-test"}


class TokenKeyUpdateEndpointTests(unittest.IsolatedAsyncioTestCase):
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

    async def test_list_tokens_includes_legacy_service_token_without_500(self) -> None:
        conn = server.db.get_conn()
        tavily = server.db.create_token("Team A", service="tavily")
        mysearch = server.db.create_token("Desk", service="mysearch")
        # 历史遗留的 social token 行（当前 create_token 已不产生），无 service 过滤时不应 500。
        conn.execute("INSERT INTO tokens (service, token, name) VALUES ('social', 'soc-legacy-1', 'Legacy')")
        legacy_id = conn.execute("SELECT id FROM tokens WHERE token = 'soc-legacy-1'").fetchone()["id"]
        server.db.log_usage(tavily["id"], None, "search", 1, 100, service="tavily")
        server.db.log_usage(mysearch["id"], None, "social/search", 1, 100, service="mysearch")
        server.db.log_usage(legacy_id, None, "social/search", 1, 100, service="mysearch")
        response = await self.client.get("/api/tokens", headers=HEADERS)
        self.assertEqual(response.status_code, 200, response.text)
        tokens = {row["id"]: row for row in response.json()["tokens"]}
        self.assertEqual(set(tokens), {tavily["id"], mysearch["id"], legacy_id})
        self.assertEqual(tokens[tavily["id"]]["stats"]["today_success"], 1)
        self.assertEqual(tokens[mysearch["id"]]["stats"]["today_success"], 1)
        self.assertEqual(tokens[legacy_id]["stats"]["today_success"], 1)
        filtered = await self.client.get("/api/tokens?service=tavily", headers=HEADERS)
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual([row["id"] for row in filtered.json()["tokens"]], [tavily["id"]])

    async def test_patch_endpoints_require_admin(self) -> None:
        token = server.db.create_token("A", service="tavily")
        key = server.db.add_key("fc-secret-key-1234567890", "", "firecrawl")
        token_resp = await self.client.patch(f"/api/tokens/{token['id']}", json={"name": "B"})
        key_resp = await self.client.patch(f"/api/keys/{key['id']}", json={"email": "b@example.com"})
        self.assertEqual(token_resp.status_code, 401)
        self.assertEqual(key_resp.status_code, 401)

    async def test_rename_token_trims_and_persists(self) -> None:
        token = server.db.create_token("Old", service="tavily")
        response = await self.client.patch(
            f"/api/tokens/{token['id']}", json={"name": "  Content Team  "}, headers=HEADERS
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["token"]["name"], "Content Team")
        self.assertEqual(payload["token"]["id"], token["id"])
        self.assertEqual(server.db.get_token_by_id(token["id"])["name"], "Content Team")

        cleared = await self.client.patch(f"/api/tokens/{token['id']}", json={"name": "   "}, headers=HEADERS)
        self.assertEqual(cleared.status_code, 200)
        self.assertEqual(cleared.json()["token"]["name"], "")
        self.assertEqual(server.db.get_token_by_id(token["id"])["name"], "")

    async def test_rename_token_validates_body_and_existence(self) -> None:
        token = server.db.create_token("A", service="tavily")
        missing = await self.client.patch(f"/api/tokens/{token['id']}", json={}, headers=HEADERS)
        self.assertEqual(missing.status_code, 400)
        self.assertIn("name", missing.json()["detail"])
        too_long = await self.client.patch(
            f"/api/tokens/{token['id']}", json={"name": "x" * 121}, headers=HEADERS
        )
        self.assertEqual(too_long.status_code, 400)
        self.assertIn("120", too_long.json()["detail"])
        not_found = await self.client.patch("/api/tokens/99999", json={"name": "B"}, headers=HEADERS)
        self.assertEqual(not_found.status_code, 404)
        bad_json = await self.client.patch(
            f"/api/tokens/{token['id']}", content="not-json", headers={**HEADERS, "Content-Type": "application/json"}
        )
        self.assertEqual(bad_json.status_code, 400)

    async def test_update_key_email_trims_persists_and_masks_key(self) -> None:
        key = server.db.add_key("fc-secret-key-1234567890", "", "firecrawl")
        response = await self.client.patch(
            f"/api/keys/{key['id']}", json={"email": "  ops@example.com  "}, headers=HEADERS
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["key"]["email"], "ops@example.com")
        self.assertEqual(payload["key"]["id"], key["id"])
        self.assertIn("key_masked", payload["key"])
        self.assertNotIn("key", payload["key"])
        self.assertEqual(server.db.get_key_by_id(key["id"])["email"], "ops@example.com")

        cleared = await self.client.patch(f"/api/keys/{key['id']}", json={"email": ""}, headers=HEADERS)
        self.assertEqual(cleared.status_code, 200)
        self.assertEqual(cleared.json()["key"]["email"], "")
        self.assertEqual(server.db.get_key_by_id(key["id"])["email"], "")

    async def test_update_key_email_validates_body_and_existence(self) -> None:
        key = server.db.add_key("fc-secret-key-1234567890", "", "firecrawl")
        missing = await self.client.patch(f"/api/keys/{key['id']}", json={}, headers=HEADERS)
        self.assertEqual(missing.status_code, 400)
        self.assertIn("email", missing.json()["detail"])
        too_long = await self.client.patch(
            f"/api/keys/{key['id']}", json={"email": "x" * 201}, headers=HEADERS
        )
        self.assertEqual(too_long.status_code, 400)
        self.assertIn("200", too_long.json()["detail"])
        not_found = await self.client.patch(
            "/api/keys/99999", json={"email": "a@example.com"}, headers=HEADERS
        )
        self.assertEqual(not_found.status_code, 404)


if __name__ == "__main__":
    unittest.main()
