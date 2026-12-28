"""最近调用（usage_logs）查询与 dashboard payload 的回归测试。"""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch


REPO_ROOT = Path(__file__).resolve().parents[1]
PROXY_ROOT = REPO_ROOT / "proxy"


def _load_database_module(module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, PROXY_ROOT / "database.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


class RecentUsageLogsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "proxy.db"
        self._env = patch.dict(os.environ, {"MYSEARCH_PROXY_DB_PATH": str(self.db_path)})
        self._env.start()
        self.db = _load_database_module("test_database_recent_usage_module")
        self.db.init_db()
        self.now = datetime.now(timezone.utc)

    def tearDown(self) -> None:
        self._env.stop()
        self._tmpdir.cleanup()

    def _log(self, service, success, when, endpoint="/x", latency=100, token_id=None,
             failure_reason="", upstream_status=None):
        self.db.log_usage(
            token_id, None, endpoint, success, latency, service=service,
            failure_reason=failure_reason, upstream_status=upstream_status,
        )
        # log_usage 用 CURRENT_TIMESTAMP；这里回写 created_at 以控制时间窗口。
        conn = self.db.get_conn()
        conn.execute("UPDATE usage_logs SET created_at = ? WHERE id = (SELECT MAX(id) FROM usage_logs)",
                     (when.strftime("%Y-%m-%d %H:%M:%S"),))
        conn.commit()

    def test_rows_are_newest_first_with_iso_utc_timestamps_and_token_names(self) -> None:
        token = self.db.create_token("nightly", service="firecrawl")
        self._log("firecrawl", 1, self.now - timedelta(hours=3), endpoint="v2/scrape", latency=120, token_id=token["id"])
        self._log("firecrawl", 0, self.now - timedelta(hours=1), endpoint="v2/search", latency=880,
                  failure_reason="upstream_error", upstream_status=502)
        self._log("firecrawl", 1, self.now - timedelta(days=8), endpoint="old")  # 窗口外

        result = self.db.get_recent_usage_logs(service="firecrawl", limit=10, hours=168)
        self.assertEqual(result["hours"], 168)
        rows = result["rows"]
        self.assertEqual([row["endpoint"] for row in rows], ["v2/search", "v2/scrape"])
        newest, older = rows
        self.assertEqual(newest["success"], False)
        self.assertEqual(newest["failure_reason"], "upstream_error")
        self.assertEqual(newest["upstream_status"], 502)
        self.assertIsNone(newest["token_id"])
        self.assertEqual(newest["token_name"], "")
        self.assertEqual(older["success"], True)
        self.assertEqual(older["token_name"], "nightly")
        self.assertEqual(older["latency_ms"], 120)
        expected_stamp = (self.now - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.assertEqual(newest["created_at"], expected_stamp)
        for row in rows:
            self.assertRegex(row["created_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
            self.assertNotIn("token", row, "raw token value must never be returned")
            self.assertNotIn("key", row, "raw key value must never be returned")
        self.assertEqual(result["summary"], {
            "total": 2,
            "success": 1,
            "failed": 1,
            "p50_ms": 120,
            "p95_ms": 880,
        })
        self.assertEqual(result["top_endpoints"], [
            {"endpoint": "v2/scrape", "count": 1},
            {"endpoint": "v2/search", "count": 1},
        ])

    def test_service_filter_mysearch_semantics_limit_and_window_clamps(self) -> None:
        for index in range(3):
            self._log("tavily", 1, self.now - timedelta(minutes=index + 1), endpoint=f"/api/search?{index}")
        self._log("firecrawl", 1, self.now - timedelta(minutes=10), endpoint="v2/scrape")
        self._log("tavily", 1, self.now - timedelta(hours=5), endpoint="old-tavily")
        self._log("mysearch", 1, self.now - timedelta(minutes=30), endpoint="social/search")
        self._log("mysearch", 1, self.now - timedelta(minutes=20), endpoint="/api/search")

        tavily = self.db.get_recent_usage_logs(service="tavily", limit=10, hours=168)
        self.assertEqual(len(tavily["rows"]), 4)
        self.assertTrue(all(row["service"] == "tavily" for row in tavily["rows"]))

        limited = self.db.get_recent_usage_logs(service="tavily", limit=2, hours=168)
        self.assertEqual(len(limited["rows"]), 2)
        self.assertEqual(limited["summary"]["total"], 4, "summary covers the whole window regardless of limit")
        self.assertEqual(limited["summary"]["success"], 4)
        self.assertEqual(limited["summary"]["failed"], 0)
        self.assertEqual(limited["top_endpoints"], [
            {"endpoint": "/api/search?0", "count": 1},
            {"endpoint": "/api/search?1", "count": 1},
            {"endpoint": "/api/search?2", "count": 1},
        ])

        recent = self.db.get_recent_usage_logs(service="tavily", limit=10, hours=1)
        self.assertEqual(len(recent["rows"]), 3)
        self.assertTrue(all("old-tavily" not in row["endpoint"] for row in recent["rows"]))
        self.assertEqual(recent["summary"]["total"], 3, "window hours narrows the summary too")

        # mysearch 与 get_usage_stats 一致：不按 service 过滤，返回全部 service 的记录。
        mysearch = self.db.get_recent_usage_logs(service="mysearch", limit=10, hours=168)
        self.assertEqual(len(mysearch["rows"]), 7)
        # exact_service=True 严格按 service 过滤；再给 endpoint 时按端点精确过滤。
        exact = self.db.get_recent_usage_logs(service="mysearch", limit=10, hours=168, exact_service=True)
        self.assertEqual([row["endpoint"] for row in exact["rows"]], ["/api/search", "social/search"])
        social = self.db.get_recent_usage_logs(
            service="mysearch", limit=10, hours=168, exact_service=True, endpoint="social/search",
        )
        self.assertEqual([row["endpoint"] for row in social["rows"]], ["social/search"])

        self.assertEqual(self.db.get_recent_usage_logs(hours=0)["hours"], 1)
        self.assertEqual(self.db.get_recent_usage_logs(hours=500)["hours"], 168)
        self.assertEqual(len(self.db.get_recent_usage_logs(limit=500)["rows"]), 7)

    def test_summary_percentiles_group_endpoints_and_empty_window(self) -> None:
        empty = self.db.get_recent_usage_logs(service="tavily", hours=24)
        self.assertEqual(empty["rows"], [])
        self.assertEqual(empty["summary"], {
            "total": 0, "success": 0, "failed": 0, "p50_ms": None, "p95_ms": None,
        })
        self.assertEqual(empty["top_endpoints"], [])

        for latency in (50, 100, 150, 200, 900):
            self._log("tavily", 1, self.now - timedelta(minutes=5), endpoint="/api/search", latency=latency)
        self._log("tavily", 0, self.now - timedelta(minutes=4), endpoint="/api/extract", latency=400,
                  failure_reason="upstream_error")
        result = self.db.get_recent_usage_logs(service="tavily", limit=2, hours=168)
        # 最近秩：n=6 → p50 = ceil(3)-1 = 2 → 150；p95 = ceil(5.7)-1 = 5 → 900。
        self.assertEqual(result["summary"], {
            "total": 6, "success": 5, "failed": 1, "p50_ms": 150, "p95_ms": 900,
        })
        self.assertEqual(result["top_endpoints"], [
            {"endpoint": "/api/search", "count": 5},
            {"endpoint": "/api/extract", "count": 1},
        ])
        self.assertEqual(len(result["rows"]), 2, "rows stay truncated while summary is not")

    def test_token_ids_filter_and_empty_list(self) -> None:
        token_a = self.db.create_token("mcp", service="mysearch")
        token_b = self.db.create_token("other", service="mysearch")
        self._log("mysearch", 1, self.now - timedelta(hours=2), endpoint="/api/search", latency=60, token_id=token_a["id"])
        self._log("mysearch", 0, self.now - timedelta(hours=1), endpoint="social/search", latency=90, token_id=token_a["id"])
        self._log("mysearch", 1, self.now - timedelta(hours=1), endpoint="/api/search", latency=50, token_id=token_b["id"])
        filtered = self.db.get_recent_usage_logs(token_ids=[token_a["id"]])
        self.assertEqual(len(filtered["rows"]), 2)
        self.assertEqual({row["endpoint"] for row in filtered["rows"]}, {"/api/search", "social/search"})
        self.assertEqual(filtered["summary"]["total"], 2)
        self.assertEqual(filtered["summary"]["success"], 1)
        self.assertEqual(filtered["summary"]["failed"], 1)
        self.assertEqual(filtered["top_endpoints"], [
            {"endpoint": "/api/search", "count": 1},
            {"endpoint": "social/search", "count": 1},
        ])
        empty = self.db.get_recent_usage_logs(token_ids=[])
        self.assertEqual(empty["rows"], [])
        self.assertEqual(empty["summary"], {"total": 0, "success": 0, "failed": 0, "p50_ms": None, "p95_ms": None})
        self.assertEqual(empty["top_endpoints"], [])

    def test_usage_failures_group_by_service_and_reason(self) -> None:
        self._log("exa", 0, self.now - timedelta(hours=1), failure_reason="key_pool_empty")
        self._log("exa", 0, self.now - timedelta(hours=2), failure_reason="key_pool_empty")
        self._log("tavily", 0, self.now - timedelta(hours=3), failure_reason="rate_limited")
        self._log("firecrawl", 0, self.now - timedelta(hours=4), failure_reason="")
        self._log("tavily", 1, self.now - timedelta(hours=1))  # 成功不计入
        self._log("tavily", 0, self.now - timedelta(days=10), failure_reason="old_failure")  # 7 天窗口外

        result = self.db.get_usage_failures(hours=168, limit=5)
        self.assertEqual(result["hours"], 168)
        self.assertEqual(result["total"], 4)
        iso = lambda when: when.strftime("%Y-%m-%dT%H:%M:%SZ")
        self.assertEqual(result["reasons"], [
            {"service": "exa", "reason": "key_pool_empty", "count": 2, "last_at": iso(self.now - timedelta(hours=1))},
            {"service": "firecrawl", "reason": "", "count": 1, "last_at": iso(self.now - timedelta(hours=4))},
            {"service": "tavily", "reason": "rate_limited", "count": 1, "last_at": iso(self.now - timedelta(hours=3))},
        ])
        top = self.db.get_usage_failures(hours=168, limit=2)
        self.assertEqual(len(top["reasons"]), 2)
        self.assertEqual(top["total"], 4, "total counts all failures in window regardless of limit")
        self.assertEqual(self.db.get_usage_failures(hours=0)["hours"], 1)
        self.assertEqual(self.db.get_usage_failures(hours=500)["hours"], 168)

    def test_usage_failures_filters_by_service_endpoint_and_tokens(self) -> None:
        token = self.db.create_token("mcp", service="mysearch")
        other = self.db.create_token("tav", service="tavily")
        self._log("exa", 0, self.now - timedelta(hours=1), failure_reason="key_pool_empty", token_id=token["id"])
        self._log("mysearch", 0, self.now - timedelta(hours=2), endpoint="social/search",
                  failure_reason="upstream_error", token_id=token["id"])
        self._log("mysearch", 0, self.now - timedelta(hours=3), endpoint="/api/search",
                  failure_reason="rate_limited", token_id=token["id"])
        self._log("tavily", 0, self.now - timedelta(hours=4), failure_reason="rate_limited", token_id=other["id"])
        self._log("tavily", 0, self.now - timedelta(days=10), failure_reason="old_failure", token_id=token["id"])

        iso = lambda when: when.strftime("%Y-%m-%dT%H:%M:%SZ")
        tavily_only = self.db.get_usage_failures(hours=168, service="tavily")
        self.assertEqual(tavily_only["total"], 1)
        self.assertEqual(tavily_only["reasons"], [
            {"service": "tavily", "reason": "rate_limited", "count": 1, "last_at": iso(self.now - timedelta(hours=4))},
        ])

        social_only = self.db.get_usage_failures(hours=168, service="mysearch", exact_service=True, endpoint="social/search")
        self.assertEqual(social_only["total"], 1)
        self.assertEqual(social_only["reasons"], [
            {"service": "mysearch", "reason": "upstream_error", "count": 1, "last_at": iso(self.now - timedelta(hours=2))},
        ])

        mine = self.db.get_usage_failures(hours=168, token_ids=[token["id"]])
        self.assertEqual(mine["total"], 3)
        self.assertEqual(mine["reasons"], [
            {"service": "exa", "reason": "key_pool_empty", "count": 1, "last_at": iso(self.now - timedelta(hours=1))},
            {"service": "mysearch", "reason": "rate_limited", "count": 1, "last_at": iso(self.now - timedelta(hours=3))},
            {"service": "mysearch", "reason": "upstream_error", "count": 1, "last_at": iso(self.now - timedelta(hours=2))},
        ])
        self.assertEqual(self.db.get_usage_failures(hours=168, token_ids=[]), {"hours": 168, "total": 0, "reasons": []})
        self.assertEqual(self.db.get_usage_failures(hours=0, token_ids=[])["hours"], 1)


if str(PROXY_ROOT) not in sys.path:
    sys.path.insert(0, str(PROXY_ROOT))
server_spec = importlib.util.spec_from_file_location("recent_usage_dashboard_test_server", PROXY_ROOT / "server.py")
server = importlib.util.module_from_spec(server_spec)
server_spec.loader.exec_module(server)


class DashboardRecentUsageTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"MYSEARCH_PROXY_DB_PATH": str(Path(self.directory.name) / "proxy.db")})
        self.env.start()
        server.db.close_conn()
        server.db.init_db()

    async def asyncTearDown(self):
        server.db.close_conn()
        self.env.stop()
        self.directory.cleanup()

    async def test_service_dashboard_payload_carries_recent_usage(self):
        server.db.log_usage(None, None, "v2/scrape", 1, 120, service="firecrawl")
        server.db.log_usage(None, None, "search", 1, 50, service="tavily")
        payload = await server.build_service_dashboard("firecrawl", auto_sync=False)
        recent = payload["recent_usage"]
        self.assertEqual(recent["hours"], server.RECENT_USAGE_HOURS)
        self.assertEqual(len(recent["rows"]), 1)
        self.assertEqual(recent["rows"][0]["endpoint"], "v2/scrape")
        self.assertEqual(recent["rows"][0]["service"], "firecrawl")
        self.assertEqual(recent["summary"], {
            "total": 1, "success": 1, "failed": 0, "p50_ms": 120, "p95_ms": 120,
        })
        self.assertEqual(recent["top_endpoints"], [{"endpoint": "v2/scrape", "count": 1}])
        hourly = payload["hourly"]
        self.assertEqual(len(hourly), server.USAGE_HOURLY_HOURS)
        self.assertEqual(hourly[-1]["total"], 1)
        self.assertEqual(hourly[-1]["success"], 1)
        heatmap = payload["heatmap"]
        self.assertEqual(len(heatmap), 168)
        self.assertEqual(sum(item["total"] for item in heatmap), 1)

    async def test_mysearch_dashboard_payload_carries_token_recent_usage(self):
        token = server.db.create_token("mcp", service="mysearch")
        other = server.db.create_token("tav", service="tavily")
        server.db.log_usage(token["id"], None, "/api/search", 1, 70, service="mysearch")
        server.db.log_usage(token["id"], None, "social/search", 1, 80, service="mysearch")
        server.db.log_usage(other["id"], None, "search", 1, 50, service="tavily")
        payload = await server.build_mysearch_dashboard()
        recent = payload["recent_usage"]
        self.assertEqual(recent["hours"], server.RECENT_USAGE_HOURS)
        self.assertEqual(len(recent["rows"]), 2)
        self.assertEqual({row["endpoint"] for row in recent["rows"]}, {"/api/search", "social/search"})
        self.assertEqual(recent["summary"]["total"], 2)
        self.assertEqual(recent["summary"]["success"], 2)
        self.assertEqual(len(payload["heatmap"]), 168)
        self.assertEqual(sum(item["total"] for item in payload["heatmap"]), 2)
        breakdown = payload["breakdown"]
        self.assertEqual(breakdown["hours"], server.RECENT_USAGE_HOURS)
        self.assertEqual(breakdown["total"], 2)
        self.assertEqual(breakdown["items"], [
            {"service": "social", "success": 1, "failed": 0, "total": 1, "p50_ms": 80, "p95_ms": 80},
            {"service": "mysearch", "success": 1, "failed": 0, "total": 1, "p50_ms": 70, "p95_ms": 70},
        ])

    async def test_social_dashboard_payload_carries_mysearch_recent_usage(self):
        server.db.log_usage(None, None, "social/search", 1, 90, service="mysearch")
        server.db.log_usage(None, None, "/api/search", 1, 60, service="mysearch")
        server.db.log_usage(None, None, "search", 1, 50, service="tavily")
        state = {
            "mode": "local", "mode_source": "configured", "model": "model-a", "fallback_model": "",
            "fallback_min_results": 3, "token_source": "not_configured", "upstream_base_url": "http://example.invalid",
            "upstream_responses_path": "/responses", "admin_base_url": "", "admin_configured": False,
            "admin_connected": False, "admin_auth_mode": "", "admin_api_version": "", "resolved_upstream_api_key": "",
            "accepted_tokens": [], "upstream_api_keys": [], "default_client_token": "", "stats": {}, "error": "",
        }
        visibility = {
            "upstream_available_key_count": 0, "upstream_unavailable_key_count": 0, "upstream_unavailable_reasons": [],
        }
        with patch.object(server, "resolve_social_gateway_state", AsyncMock(return_value=state)), \
                patch.object(server, "build_social_upstream_visibility", return_value=visibility):
            payload = await server.build_social_dashboard()
        recent = payload["recent_usage"]
        self.assertEqual(recent["hours"], server.RECENT_USAGE_HOURS)
        self.assertEqual([row["endpoint"] for row in recent["rows"]], ["social/search"])
        trend = payload["trend"]
        self.assertEqual(len(trend), server.USAGE_TREND_DAYS)
        # Social 趋势严格按 service=mysearch 过滤：/api/search（同为 mysearch 记录）与 tavily 都不计入。
        self.assertEqual(sum(item["total"] for item in trend), 1)
        self.assertEqual(trend[-1]["success"], 1)
        hourly = payload["hourly"]
        self.assertEqual(len(hourly), server.USAGE_HOURLY_HOURS)
        # Social 小时视图同样严格过滤：/api/search 与 tavily 都不计入。
        self.assertEqual(sum(item["total"] for item in hourly), 1)
        self.assertEqual(hourly[-1]["success"], 1)
        heatmap = payload["heatmap"]
        self.assertEqual(len(heatmap), 168)
        self.assertEqual(sum(item["total"] for item in heatmap), 1)

    async def test_dashboards_carry_filtered_failures(self):
        mysearch_token = server.db.create_token("mcp", service="mysearch")
        server.db.log_usage(mysearch_token["id"], None, "search", 0, 120, service="tavily", failure_reason="rate_limited")
        server.db.log_usage(mysearch_token["id"], None, "social/search", 0, 80, service="mysearch", failure_reason="upstream_error")
        server.db.log_usage(None, None, "key_pool_empty", 0, 0, service="exa", failure_reason="key_pool_empty")
        server.db.log_usage(None, None, "v2/search", 0, 90, service="firecrawl", failure_reason="upstream_error")

        def without_last_at(reasons):
            return [{key: value for key, value in item.items() if key != "last_at"} for item in reasons]

        firecrawl = await server.build_service_dashboard("firecrawl", auto_sync=False)
        self.assertEqual(firecrawl["failures"]["hours"], server.USAGE_FAILURE_HOURS)
        self.assertEqual(firecrawl["failures"]["total"], 1)
        self.assertEqual(without_last_at(firecrawl["failures"]["reasons"]), [
            {"service": "firecrawl", "reason": "upstream_error", "count": 1},
        ])
        self.assertRegex(firecrawl["failures"]["reasons"][0]["last_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        mysearch = await server.build_mysearch_dashboard()
        self.assertEqual(mysearch["failures"]["total"], 2)
        self.assertEqual(without_last_at(mysearch["failures"]["reasons"]), [
            {"service": "mysearch", "reason": "upstream_error", "count": 1},
            {"service": "tavily", "reason": "rate_limited", "count": 1},
        ])
        state = {
            "mode": "local", "mode_source": "configured", "model": "model-a", "fallback_model": "",
            "fallback_min_results": 3, "token_source": "not_configured", "upstream_base_url": "http://example.invalid",
            "upstream_responses_path": "/responses", "admin_base_url": "", "admin_configured": False,
            "admin_connected": False, "admin_auth_mode": "", "admin_api_version": "", "resolved_upstream_api_key": "",
            "accepted_tokens": [], "upstream_api_keys": [], "default_client_token": "", "stats": {}, "error": "",
        }
        visibility = {
            "upstream_available_key_count": 0, "upstream_unavailable_key_count": 0, "upstream_unavailable_reasons": [],
        }
        with patch.object(server, "resolve_social_gateway_state", AsyncMock(return_value=state)), \
                patch.object(server, "build_social_upstream_visibility", return_value=visibility):
            social = await server.build_social_dashboard()
        self.assertEqual(social["failures"]["total"], 1)
        self.assertEqual(without_last_at(social["failures"]["reasons"]), [
            {"service": "mysearch", "reason": "upstream_error", "count": 1},
        ])


if __name__ == "__main__":
    unittest.main()
