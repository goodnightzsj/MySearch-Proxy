"""管理操作记录端点：GET /api/admin/events 与各管理动作的记录。"""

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


spec = importlib.util.spec_from_file_location("admin_events_test_server", PROXY_ROOT / "server.py")
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)

HEADERS = {"X-Admin-Password": "admin-test"}


class AdminEventsEndpointTests(unittest.IsolatedAsyncioTestCase):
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

    async def test_requires_admin(self) -> None:
        response = await self.client.get("/api/admin/events")
        self.assertEqual(response.status_code, 401)

    async def test_token_lifecycle_is_recorded_newest_first(self) -> None:
        created = await self.client.post("/api/tokens", json={"service": "tavily", "name": "Team A"}, headers=HEADERS)
        token_id = created.json()["token"]["id"]
        await self.client.patch(f"/api/tokens/{token_id}", json={"name": "Team B"}, headers=HEADERS)
        await self.client.delete(f"/api/tokens/{token_id}", headers=HEADERS)
        response = await self.client.get("/api/admin/events", headers=HEADERS)
        self.assertEqual(response.status_code, 200)
        events = response.json()["events"]
        self.assertEqual([event["action"] for event in events[:3]], ["token.delete", "token.rename", "token.create"])
        self.assertEqual(events[1]["target"], f"tavily#{token_id}")
        self.assertEqual(events[1]["detail"], "Team B")
        self.assertEqual(events[2]["detail"], "Team A")
        self.assertRegex(events[0]["created_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

    async def test_key_actions_are_recorded_without_raw_key(self) -> None:
        raw_key = "fc-audit-secret-key-1234567890"
        added = await self.client.post("/api/keys", json={"service": "firecrawl", "key": raw_key}, headers=HEADERS)
        key_id = added.json()["id"]
        await self.client.patch(
            f"/api/keys/{key_id}", json={"email": "ops@example.com"}, headers=HEADERS
        )
        await self.client.put(f"/api/keys/{key_id}/toggle", json={"active": 0}, headers=HEADERS)
        await self.client.post(
            "/api/keys/bulk",
            json={"service": "firecrawl", "action": "enable", "ids": [key_id]},
            headers=HEADERS,
        )
        response = await self.client.get("/api/admin/events", headers=HEADERS)
        events = response.json()["events"]
        self.assertEqual(
            [event["action"] for event in events[:4]],
            ["key.bulk.enable", "key.disable", "key.email", "key.add"],
        )
        self.assertEqual(events[2]["detail"], "ops@example.com")
        self.assertEqual(events[0]["target"], "firecrawl")
        self.assertEqual(events[0]["detail"], "count=1")
        self.assertNotIn(raw_key, response.text, "raw API key must never be stored in audit events")

    async def test_settings_event_records_field_names_not_secret_values(self) -> None:
        secret_value = "tvly-super-secret-value-123"
        response = await self.client.put(
            "/api/settings/tavily",
            json={"mode": "auto", "upstream_api_key": secret_value},
            headers=HEADERS,
        )
        self.assertEqual(response.status_code, 200)
        events = (await self.client.get("/api/admin/events", headers=HEADERS)).json()["events"]
        self.assertEqual(events[0]["action"], "settings.tavily")
        self.assertIn("mode", events[0]["detail"])
        self.assertIn("upstream_api_key", events[0]["detail"])
        self.assertNotIn(secret_value, events[0]["detail"])

    async def test_target_filter_returns_only_matching_events(self) -> None:
        server.db.record_admin_event("key.email", "firecrawl#9", "a@example.com")
        server.db.record_admin_event("key.email", "firecrawl#10", "b@example.com")
        server.db.record_admin_event("key.disable", "firecrawl#9", "")
        all_events = (await self.client.get("/api/admin/events", headers=HEADERS)).json()["events"]
        self.assertEqual(len(all_events), 3)
        filtered = await self.client.get("/api/admin/events", params={"target": "firecrawl#9"}, headers=HEADERS)
        self.assertEqual(filtered.status_code, 200)
        events = filtered.json()["events"]
        self.assertEqual([event["action"] for event in events], ["key.disable", "key.email"])
        self.assertTrue(all(event["target"] == "firecrawl#9" for event in events))
        none = await self.client.get("/api/admin/events", params={"target": "firecrawl#999"}, headers=HEADERS)
        self.assertEqual(none.json()["events"], [])

    async def test_retention_keeps_latest_events(self) -> None:
        for index in range(1005):
            server.db.record_admin_event("test.retention", f"t{index}", "")
        conn = server.db.get_conn()
        count = conn.execute("SELECT count(*) FROM admin_events").fetchone()[0]
        self.assertEqual(count, 1000)
        oldest = conn.execute("SELECT target FROM admin_events ORDER BY id ASC LIMIT 1").fetchone()[0]
        self.assertEqual(oldest, "t5")

    async def test_limit_validation_and_clamp(self) -> None:
        for index in range(3):
            server.db.record_admin_event("test.event", f"t{index}", f"d{index}")
        bad = await self.client.get("/api/admin/events?limit=abc", headers=HEADERS)
        self.assertEqual(bad.status_code, 400)
        one = await self.client.get("/api/admin/events?limit=1", headers=HEADERS)
        self.assertEqual(one.status_code, 200)
        self.assertEqual(one.json()["limit"], 1)
        self.assertEqual(len(one.json()["events"]), 1)
        low = await self.client.get("/api/admin/events?limit=0", headers=HEADERS)
        self.assertEqual(low.json()["limit"], 1)
        high = await self.client.get("/api/admin/events?limit=999", headers=HEADERS)
        self.assertEqual(high.json()["limit"], 200)

    async def test_offset_pagination_and_total(self) -> None:
        for index in range(5):
            server.db.record_admin_event("test.event", f"t{index}", f"d{index}")
        first = (await self.client.get("/api/admin/events?limit=2", headers=HEADERS)).json()
        self.assertEqual([event["detail"] for event in first["events"]], ["d4", "d3"])
        self.assertEqual(first["offset"], 0)
        self.assertEqual(first["total"], 5)
        second = (await self.client.get("/api/admin/events?limit=2&offset=2", headers=HEADERS)).json()
        self.assertEqual([event["detail"] for event in second["events"]], ["d2", "d1"])
        self.assertEqual(second["offset"], 2)
        self.assertEqual(second["total"], 5)
        last = (await self.client.get("/api/admin/events?limit=2&offset=4", headers=HEADERS)).json()
        self.assertEqual([event["detail"] for event in last["events"]], ["d0"])
        beyond = (await self.client.get("/api/admin/events?limit=2&offset=10", headers=HEADERS)).json()
        self.assertEqual(beyond["events"], [])
        self.assertEqual(beyond["total"], 5)
        negative = await self.client.get("/api/admin/events?offset=-3", headers=HEADERS)
        self.assertEqual(negative.status_code, 200)
        self.assertEqual(negative.json()["offset"], 0)
        bad = await self.client.get("/api/admin/events?offset=abc", headers=HEADERS)
        self.assertEqual(bad.status_code, 400)

    async def test_offset_with_target_counts_only_matching_events(self) -> None:
        for index in range(4):
            server.db.record_admin_event("key.email", "firecrawl#9", f"match{index}")
        server.db.record_admin_event("key.email", "firecrawl#10", "other")
        page = (await self.client.get("/api/admin/events?limit=2&offset=1&target=firecrawl%239", headers=HEADERS)).json()
        self.assertEqual(page["total"], 4)
        self.assertEqual([event["detail"] for event in page["events"]], ["match2", "match1"])
        self.assertTrue(all(event["target"] == "firecrawl#9" for event in page["events"]))

    async def test_hours_filter_limits_events_and_total(self) -> None:
        for index in range(3):
            server.db.record_admin_event("test.hours", f"t{index}", f"d{index}")
        conn = server.db.get_conn()
        conn.execute(
            "UPDATE admin_events SET created_at = ? WHERE detail = 'd2'",
            ("2020-01-01T00:00:00Z",),
        )
        conn.execute(
            "UPDATE admin_events SET created_at = ? WHERE detail = 'd1'",
            (server.db.datetime.now(server.db.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),),
        )
        conn.commit()
        recent = (await self.client.get("/api/admin/events?hours=24", headers=HEADERS)).json()
        self.assertEqual([event["detail"] for event in recent["events"]], ["d1", "d0"])
        self.assertEqual(recent["total"], 2)
        self.assertEqual(recent["hours"], 24)
        all_time = (await self.client.get("/api/admin/events", headers=HEADERS)).json()
        self.assertEqual(len(all_time["events"]), 3)
        self.assertEqual(all_time["total"], 3)
        self.assertIsNone(all_time["hours"])
        clamped = (await self.client.get("/api/admin/events?hours=99999", headers=HEADERS)).json()
        self.assertEqual(clamped["hours"], 720)
        self.assertEqual(len(clamped["events"]), 2)
        for bad in ("abc", "0", "-5"):
            response = await self.client.get(f"/api/admin/events?hours={bad}", headers=HEADERS)
            self.assertEqual(response.status_code, 400, bad)

    async def test_hours_with_offset_and_target(self) -> None:
        for index in range(3):
            server.db.record_admin_event("key.email", "firecrawl#9", f"m{index}")
        conn = server.db.get_conn()
        conn.execute("UPDATE admin_events SET created_at = '2020-01-01T00:00:00Z' WHERE detail = 'm0'")
        conn.commit()
        page = (
            await self.client.get(
                "/api/admin/events?limit=1&offset=1&hours=24&target=firecrawl%239",
                headers=HEADERS,
            )
        ).json()
        self.assertEqual(page["total"], 2)
        self.assertEqual([event["detail"] for event in page["events"]], ["m1"])

    async def test_category_filter_and_total(self) -> None:
        server.db.record_admin_event("key.email", "firecrawl#9", "a")
        server.db.record_admin_event("key.delete", "firecrawl#9", "")
        server.db.record_admin_event("token.rename", "tavily#1", "B")
        server.db.record_admin_event("settings.tavily", "", "mode")
        server.db.record_admin_event("system.backup", "x.db", "size=1")
        server.db.record_admin_event("usage.sync", "", "ok")
        key_only = (await self.client.get("/api/admin/events?category=key", headers=HEADERS)).json()
        self.assertEqual([event["action"] for event in key_only["events"]], ["key.delete", "key.email"])
        self.assertEqual(key_only["total"], 2)
        self.assertEqual(key_only["category"], "key")
        token_only = (await self.client.get("/api/admin/events?category=token", headers=HEADERS)).json()
        self.assertEqual([event["action"] for event in token_only["events"]], ["token.rename"])
        self.assertEqual(token_only["total"], 1)
        settings_only = (await self.client.get("/api/admin/events?category=settings", headers=HEADERS)).json()
        self.assertEqual([event["action"] for event in settings_only["events"]], ["settings.tavily"])
        system_only = (await self.client.get("/api/admin/events?category=system", headers=HEADERS)).json()
        self.assertEqual([event["action"] for event in system_only["events"]], ["usage.sync", "system.backup"])
        self.assertEqual(system_only["total"], 2)
        all_events = (await self.client.get("/api/admin/events?category=all", headers=HEADERS)).json()
        self.assertEqual(all_events["total"], 6)
        self.assertIsNone(all_events["category"])
        page = (await self.client.get("/api/admin/events?category=key&limit=1&offset=1", headers=HEADERS)).json()
        self.assertEqual([event["action"] for event in page["events"]], ["key.email"])
        self.assertEqual(page["total"], 2)
        bad = await self.client.get("/api/admin/events?category=bogus", headers=HEADERS)
        self.assertEqual(bad.status_code, 400)


if __name__ == "__main__":
    unittest.main()
