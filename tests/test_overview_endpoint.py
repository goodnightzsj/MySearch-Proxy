"""全站用量趋势端点 /api/overview 的回归测试。

全站趋势独立于 /api/stats：/api/stats 的顶层键集合是既有契约（tests/test_scoped_stats.py），
该端点必须覆盖所有 service（含记在 mysearch 下的 Social 搜索）。
"""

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
if str(ROOT / "proxy") not in sys.path:
    sys.path.insert(0, str(ROOT / "proxy"))
spec = importlib.util.spec_from_file_location("overview_endpoint_test_server", ROOT / "proxy/server.py")
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)


class OverviewEndpointTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"MYSEARCH_PROXY_DB_PATH": str(Path(self.directory.name) / "proxy.db")})
        self.env.start()
        server.db.close_conn()
        server.db.init_db()
        self.now = datetime.now(timezone.utc)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app), base_url="http://test")

    async def asyncTearDown(self):
        await self.client.aclose()
        server.db.close_conn()
        self.env.stop()
        self.directory.cleanup()

    def _seed(self):
        conn = server.db.get_conn()
        conn.execute("INSERT INTO tokens (service, token, name) VALUES ('tavily','tok-a','A')")
        conn.commit()
        token_id = conn.execute("SELECT id FROM tokens").fetchone()["id"]

        def log(service, success, when, token_id=None, reason=""):
            conn.execute(
                "INSERT INTO usage_logs (service, token_id, endpoint, success, latency_ms, created_at, failure_reason)"
                " VALUES (?,?,?,?,?,?,?)",
                (service, token_id, "/x", success, 10, when.strftime("%Y-%m-%d %H:%M:%S"), reason),
            )

        log("tavily", 1, self.now, token_id)
        log("firecrawl", 1, self.now)
        log("exa", 0, self.now, reason="key_pool_empty")
        log("exa", 0, self.now, reason="key_pool_empty")
        log("mysearch", 1, self.now)  # Social 搜索记在 mysearch 下，token_id 可为空
        log("tavily", 1, self.now - timedelta(days=5))
        log("firecrawl", 0, self.now - timedelta(days=2), reason="rate_limited")
        log("tavily", 0, self.now - timedelta(days=10), reason="upstream_error")  # 7 天失败窗外，仍在 60 天趋势内
        log("tavily", 1, self.now - timedelta(days=70))  # 趋势（60 天）与失败窗口外
        conn.commit()

    async def get_overview(self, headers=None):
        with patch.object(server, "get_admin_password", return_value="admin-test"):
            return await self.client.get("/api/overview", headers=headers)

    async def test_requires_admin(self):
        response = await self.get_overview()
        self.assertEqual(response.status_code, 401)

    async def test_returns_all_service_trend_and_failure_reasons(self):
        self._seed()
        response = await self.get_overview({"X-Admin-Password": "admin-test"})
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(set(payload), {"trend", "hourly", "heatmap", "breakdown", "breakdown_endpoints", "breakdown_tokens", "breakdown_keys", "recent_usage", "failures"})
        trend = payload["trend"]
        self.assertEqual(len(trend), server.USAGE_TREND_DAYS)
        dates = [item["date"] for item in trend]
        self.assertEqual(dates, sorted(dates))
        self.assertEqual(dates[-1], self.now.strftime("%Y-%m-%d"))
        self.assertEqual(sum(item["total"] for item in trend), 8)
        self.assertEqual(sum(item["failed"] for item in trend), 4)
        self.assertEqual(trend[-1], {"date": dates[-1], "success": 3, "failed": 2, "total": 5})
        five_days_ago = (self.now - timedelta(days=5)).strftime("%Y-%m-%d")
        self.assertEqual(trend[dates.index(five_days_ago)]["total"], 1)
        hourly = payload["hourly"]
        self.assertEqual(len(hourly), server.USAGE_HOURLY_HOURS)
        hours = [item["hour"] for item in hourly]
        self.assertEqual(hours, sorted(hours))
        self.assertEqual(hours[-1], self.now.strftime("%Y-%m-%dT%H:00Z"))
        self.assertEqual(hourly[-1], {"hour": hours[-1], "success": 3, "failed": 2, "total": 5})
        self.assertEqual(sum(item["total"] for item in hourly), 5, "only calls inside the last 24 hours")
        heatmap = payload["heatmap"]
        self.assertEqual(len(heatmap), 168)
        slot = heatmap[self.now.weekday() * 24 + self.now.hour]
        self.assertEqual(slot, {
            "weekday": self.now.weekday(), "hour": self.now.hour, "success": 3, "failed": 2, "total": 5,
        })
        self.assertEqual(sum(item["total"] for item in heatmap), 8, "excludes the 70-day-old row")
        breakdown = payload["breakdown"]
        self.assertEqual(breakdown["hours"], server.RECENT_USAGE_HOURS)
        self.assertEqual(breakdown["total"], 7, "same 7-day window as recent_usage summary")
        self.assertEqual(breakdown["previous_total"], 1, "10-day-old row falls into the previous 7-day window")
        self.assertEqual(breakdown["items"], [
            {"service": "tavily", "success": 2, "failed": 0, "total": 2, "p50_ms": 10, "p95_ms": 10},
            {"service": "firecrawl", "success": 1, "failed": 1, "total": 2, "p50_ms": 10, "p95_ms": 10},
            {"service": "exa", "success": 0, "failed": 2, "total": 2, "p50_ms": 10, "p95_ms": 10},
            {"service": "mysearch", "success": 1, "failed": 0, "total": 1, "p50_ms": 10, "p95_ms": 10},
        ])
        endpoints = payload["breakdown_endpoints"]
        self.assertEqual(endpoints["hours"], server.RECENT_USAGE_HOURS)
        self.assertEqual(endpoints["total"], 7)
        self.assertEqual(endpoints["previous_total"], 1)
        self.assertEqual(endpoints["endpoint_count"], 1)
        self.assertEqual(endpoints["items"], [
            {"endpoint": "/x", "success": 4, "failed": 3, "total": 7, "p50_ms": 10, "p95_ms": 10, "other": False},
        ])
        tokens = payload["breakdown_tokens"]
        self.assertEqual(tokens["hours"], server.RECENT_USAGE_HOURS)
        self.assertEqual(tokens["total"], 7)
        self.assertEqual(tokens["previous_total"], 1)
        self.assertEqual(tokens["token_count"], 2)
        self.assertEqual(tokens["items"], [
            {"token_id": None, "token": "", "service": "", "success": 3, "failed": 3, "total": 6, "p50_ms": 10, "p95_ms": 10, "other": False},
            {"token_id": 1, "token": "A", "service": "tavily", "success": 1, "failed": 0, "total": 1, "p50_ms": 10, "p95_ms": 10, "other": False},
        ])
        keys = payload["breakdown_keys"]
        self.assertEqual(keys["hours"], server.RECENT_USAGE_HOURS)
        self.assertEqual(keys["total"], 7)
        self.assertEqual(keys["previous_total"], 1)
        self.assertEqual(keys["key_count"], 1)
        self.assertEqual(keys["items"], [
            {"key_id": None, "key": "", "service": "", "success": 4, "failed": 3, "total": 7, "p50_ms": 10, "p95_ms": 10, "other": False},
        ])
        recent = payload["recent_usage"]
        self.assertEqual(recent["hours"], server.RECENT_USAGE_HOURS)
        self.assertEqual(len(recent["rows"]), 7, "only calls inside the 7-day window, across all services")
        self.assertEqual({row["service"] for row in recent["rows"]}, {"tavily", "firecrawl", "exa", "mysearch"})
        self.assertEqual(recent["summary"], {
            "total": 7, "success": 4, "failed": 3, "p50_ms": 10, "p95_ms": 10,
        })
        self.assertEqual(recent["top_endpoints"], [{"endpoint": "/x", "count": 7}])
        failures = payload["failures"]
        self.assertEqual(failures["hours"], server.USAGE_FAILURE_HOURS)
        self.assertEqual(failures["total"], 3)
        self.assertEqual(failures["reasons"], [
            {"service": "exa", "reason": "key_pool_empty", "count": 2,
             "last_at": self.now.strftime("%Y-%m-%dT%H:%M:%SZ")},
            {"service": "firecrawl", "reason": "rate_limited", "count": 1,
             "last_at": (self.now - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")},
        ])


if __name__ == "__main__":
    unittest.main()
