"""最近调用（usage_logs）查询与 dashboard payload 的回归测试。"""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch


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

    def test_service_filter_mysearch_semantics_limit_and_window_clamps(self) -> None:
        for index in range(3):
            self._log("tavily", 1, self.now - timedelta(minutes=index + 1), endpoint=f"/api/search?{index}")
        self._log("firecrawl", 1, self.now - timedelta(minutes=10), endpoint="v2/scrape")
        self._log("tavily", 1, self.now - timedelta(hours=5), endpoint="old-tavily")

        tavily = self.db.get_recent_usage_logs(service="tavily", limit=10, hours=168)
        self.assertEqual(len(tavily["rows"]), 4)
        self.assertTrue(all(row["service"] == "tavily" for row in tavily["rows"]))

        limited = self.db.get_recent_usage_logs(service="tavily", limit=2, hours=168)
        self.assertEqual(len(limited["rows"]), 2)

        recent = self.db.get_recent_usage_logs(service="tavily", limit=10, hours=1)
        self.assertEqual(len(recent["rows"]), 3)
        self.assertTrue(all("old-tavily" not in row["endpoint"] for row in recent["rows"]))

        # mysearch 与 get_usage_stats 一致：不按 service 过滤，返回全部 service 的记录。
        mysearch = self.db.get_recent_usage_logs(service="mysearch", limit=10, hours=168)
        self.assertEqual(len(mysearch["rows"]), 5)

        self.assertEqual(self.db.get_recent_usage_logs(hours=0)["hours"], 1)
        self.assertEqual(self.db.get_recent_usage_logs(hours=500)["hours"], 168)
        self.assertEqual(len(self.db.get_recent_usage_logs(limit=500)["rows"]), 5)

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
        self.assertEqual(result["reasons"], [
            {"service": "exa", "reason": "key_pool_empty", "count": 2},
            {"service": "firecrawl", "reason": "", "count": 1},
            {"service": "tavily", "reason": "rate_limited", "count": 1},
        ])
        top = self.db.get_usage_failures(hours=168, limit=2)
        self.assertEqual(len(top["reasons"]), 2)
        self.assertEqual(top["total"], 4, "total counts all failures in window regardless of limit")
        self.assertEqual(self.db.get_usage_failures(hours=0)["hours"], 1)
        self.assertEqual(self.db.get_usage_failures(hours=500)["hours"], 168)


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


if __name__ == "__main__":
    unittest.main()
