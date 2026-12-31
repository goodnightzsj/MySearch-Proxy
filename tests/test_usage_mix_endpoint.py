"""调用构成按时间窗口查询：GET /api/usage/mix 的回归测试。"""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import httpx


ROOT = Path(__file__).resolve().parents[1]
PROXY_ROOT = ROOT / "proxy"
if str(PROXY_ROOT) not in sys.path:
    sys.path.insert(0, str(PROXY_ROOT))


spec = importlib.util.spec_from_file_location("usage_mix_endpoint_test_server", PROXY_ROOT / "server.py")
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)


class UsageMixEndpointTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.db_path = Path(self.directory.name) / "proxy.db"
        self.env = patch.dict(os.environ, {"MYSEARCH_PROXY_DB_PATH": str(self.db_path)})
        self.env.start()
        server.db.close_conn()
        server.db.init_db()
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app), base_url="http://test")
        self.now = datetime.now(timezone.utc)

    async def asyncTearDown(self):
        await self.client.aclose()
        server.db.close_conn()
        self.env.stop()
        self.directory.cleanup()

    async def _get(self, path, headers=None):
        with patch.object(server, "get_admin_password", return_value="admin-test"):
            return await self.client.get(path, headers=headers)

    def _log(self, service, endpoint, success, when, latency=100, token_id=None):
        conn = server.db.get_conn()
        conn.execute(
            "INSERT INTO usage_logs (service, token_id, endpoint, success, latency_ms, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (service, token_id, endpoint, success, latency, when.strftime("%Y-%m-%d %H:%M:%S")),
        )
        conn.commit()

    async def test_requires_admin(self) -> None:
        response = await self._get("/api/usage/mix")
        self.assertEqual(response.status_code, 401)

    async def test_returns_breakdowns_for_requested_window_and_clamps(self) -> None:
        conn = server.db.get_conn()
        conn.execute("INSERT INTO tokens (service, token, name) VALUES ('tavily','tok-a','bot')")
        conn.commit()
        token_id = conn.execute("SELECT id FROM tokens WHERE name = 'bot'").fetchone()["id"]
        self._log("tavily", "search", 1, self.now - timedelta(hours=2), latency=120, token_id=token_id)
        self._log("mysearch", "social/search", 0, self.now - timedelta(hours=48), latency=300)
        self._log("firecrawl", "v2/search", 1, self.now - timedelta(days=10), latency=800)
        headers = {"X-Admin-Password": "admin-test"}

        response = await self._get("/api/usage/mix?hours=24", headers)
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(set(payload), {"hours", "breakdown", "breakdown_endpoints", "breakdown_tokens", "breakdown_keys"})
        self.assertEqual(payload["hours"], 24)
        self.assertEqual(payload["breakdown"]["hours"], 24)
        self.assertEqual(payload["breakdown"]["total"], 1)
        self.assertEqual(payload["breakdown_endpoints"]["total"], 1)
        self.assertEqual(payload["breakdown_tokens"]["total"], 1)
        self.assertEqual(payload["breakdown_tokens"]["items"][0]["token"], "bot")
        self.assertEqual(payload["breakdown_keys"]["total"], 1)
        self.assertEqual(payload["breakdown_keys"]["items"][0]["key"], "")

        week = (await self._get("/api/usage/mix", headers)).json()
        self.assertEqual(week["hours"], 168)
        self.assertEqual(week["breakdown"]["total"], 2)
        self.assertEqual([item["service"] for item in week["breakdown"]["items"]], ["tavily", "social"])
        self.assertEqual(week["breakdown_endpoints"]["endpoint_count"], 2)

        month = (await self._get("/api/usage/mix?hours=720", headers)).json()
        self.assertEqual(month["hours"], 720)
        self.assertEqual(month["breakdown"]["total"], 3)

        clamped_high = (await self._get("/api/usage/mix?hours=999", headers)).json()
        self.assertEqual(clamped_high["hours"], 720)
        self.assertEqual(clamped_high["breakdown"]["total"], 3)
        clamped_low = (await self._get("/api/usage/mix?hours=0", headers)).json()
        self.assertEqual(clamped_low["hours"], 1)
        self.assertEqual(clamped_low["breakdown"]["total"], 0, "2-hour-old row falls outside the 1-hour window")

    async def test_scope_mysearch_filters_by_mysearch_tokens_and_rejects_unknown_scope(self) -> None:
        conn = server.db.get_conn()
        conn.execute("INSERT INTO tokens (service, token, name) VALUES ('mysearch','tok-m','mcp')")
        conn.execute("INSERT INTO tokens (service, token, name) VALUES ('tavily','tok-t','bot')")
        conn.commit()
        my_id = conn.execute("SELECT id FROM tokens WHERE name = 'mcp'").fetchone()["id"]
        other_id = conn.execute("SELECT id FROM tokens WHERE name = 'bot'").fetchone()["id"]
        self._log("tavily", "search", 1, self.now - timedelta(hours=2), latency=120, token_id=my_id)
        self._log("mysearch", "social/search", 1, self.now - timedelta(hours=2), latency=50, token_id=my_id)
        self._log("tavily", "search", 1, self.now - timedelta(hours=2), latency=80, token_id=other_id)
        self._log("tavily", "search", 1, self.now - timedelta(days=10), latency=90, token_id=my_id)
        headers = {"X-Admin-Password": "admin-test"}
        scoped = (await self._get("/api/usage/mix?hours=720&scope=mysearch", headers)).json()
        self.assertEqual(scoped["hours"], 720)
        self.assertEqual(scoped["breakdown"]["total"], 3)
        self.assertEqual({item["service"] for item in scoped["breakdown"]["items"]}, {"tavily", "social"})
        self.assertEqual(scoped["breakdown_endpoints"]["endpoint_count"], 2)
        self.assertEqual(scoped["breakdown_tokens"]["token_count"], 1)
        self.assertEqual(scoped["breakdown_tokens"]["items"][0]["token_id"], my_id)
        self.assertEqual(scoped["breakdown_keys"]["total"], 3)
        self.assertEqual(scoped["breakdown_keys"]["key_count"], 1)
        unscoped = (await self._get("/api/usage/mix?hours=720", headers)).json()
        self.assertEqual(unscoped["breakdown"]["total"], 4)
        self.assertEqual(unscoped["breakdown_tokens"]["token_count"], 2)
        bad = await self._get("/api/usage/mix?scope=nope", headers)
        self.assertEqual(bad.status_code, 400)


if __name__ == "__main__":
    unittest.main()
