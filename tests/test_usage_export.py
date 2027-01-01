"""usage_logs CSV 导出（GET /api/usage/export.csv）与 db.export_usage_logs 的回归测试。"""

from __future__ import annotations

import csv
import importlib.util
import io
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


def _load_database_module(module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, PROXY_ROOT / "database.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


class ExportUsageLogsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "proxy.db"
        self._env = patch.dict(os.environ, {"MYSEARCH_PROXY_DB_PATH": str(self.db_path)})
        self._env.start()
        self.db = _load_database_module("test_database_usage_export_module")
        self.db.init_db()
        # 锚定 UTC 正午：export_usage_logs(days=N) 按 UTC 自然日截断，若用真实当前时刻，
        # UTC 零点后「1 小时前」会落到昨天，days=1 断言在每天 00:00–01:00 UTC 随机失败。
        self.now = datetime.now(timezone.utc).replace(hour=12, minute=0, second=0, microsecond=0)

    def tearDown(self) -> None:
        self._env.stop()
        self._tmpdir.cleanup()

    def _log(self, service, success, when, endpoint="/x", latency=100, token_id=None,
             failure_reason="", upstream_status=None, api_key_id=None):
        self.db.log_usage(
            token_id, api_key_id, endpoint, success, latency, service=service,
            failure_reason=failure_reason, upstream_status=upstream_status,
        )
        conn = self.db.get_conn()
        conn.execute("UPDATE usage_logs SET created_at = ? WHERE id = (SELECT MAX(id) FROM usage_logs)",
                     (when.strftime("%Y-%m-%d %H:%M:%S"),))
        conn.commit()

    def test_export_rows_newest_first_with_filters_and_no_credentials(self) -> None:
        token = self.db.create_token("nightly", service="firecrawl")
        self._log("firecrawl", 1, self.now - timedelta(hours=2), endpoint="v2/scrape", latency=120, token_id=token["id"])
        self._log("firecrawl", 0, self.now - timedelta(hours=1), endpoint="v2/search", latency=880,
                  failure_reason="upstream_error", upstream_status=502)
        self._log("mysearch", 1, self.now - timedelta(hours=1), endpoint="social/search")
        self._log("mysearch", 1, self.now - timedelta(hours=1), endpoint="/api/search")
        self._log("tavily", 1, self.now - timedelta(days=10), endpoint="search")  # 7 天窗口外

        export = self.db.export_usage_logs(days=7, service="firecrawl")
        self.assertEqual(export["days"], 7)
        self.assertEqual(export["since"], (self.now.date() - timedelta(days=6)).strftime("%Y-%m-%d"))
        rows = export["rows"]
        self.assertEqual([row["endpoint"] for row in rows], ["v2/search", "v2/scrape"])
        newest = rows[0]
        self.assertEqual(newest["success"], False)
        self.assertEqual(newest["failure_reason"], "upstream_error")
        self.assertEqual(newest["upstream_status"], 502)
        self.assertEqual(newest["latency_ms"], 880)
        self.assertRegex(newest["created_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        self.assertEqual(rows[1]["token_name"], "nightly")
        self.assertEqual(rows[1]["token_id"], token["id"])
        for row in rows:
            self.assertNotIn("token", row, "raw token value must never be exported")
            self.assertNotIn("key", row, "raw key value must never be exported")

        all_services = self.db.export_usage_logs(days=7, service=None)
        self.assertEqual(sum(1 for row in all_services["rows"] if row["service"] == "firecrawl"), 2)
        social = self.db.export_usage_logs(days=7, service="social")
        self.assertEqual([row["endpoint"] for row in social["rows"]], ["social/search"])
        self.assertEqual(self.db.export_usage_logs(days=7, service="all")["rows"], all_services["rows"])
        self.assertEqual(len(self.db.export_usage_logs(days=7, limit=1)["rows"]), 1)
        self.assertEqual(self.db.export_usage_logs(days=0)["days"], 1)
        self.assertEqual(self.db.export_usage_logs(days=500)["days"], 90)
        self.assertEqual(self.db.export_usage_logs(days=7, service="tavily")["rows"], [])

    def test_export_mysearch_scope_uses_mysearch_tokens(self) -> None:
        mcp_token = self.db.create_token("mcp-client", service="mysearch")
        tavily_token = self.db.create_token("web-app", service="tavily")
        self._log("tavily", 1, self.now - timedelta(hours=3), endpoint="search", token_id=mcp_token["id"])
        self._log("mysearch", 1, self.now - timedelta(hours=2), endpoint="social/search", token_id=mcp_token["id"])
        self._log("tavily", 1, self.now - timedelta(hours=1), endpoint="search", token_id=tavily_token["id"])
        self._log("firecrawl", 1, self.now - timedelta(hours=1), endpoint="v2/search")
        rows = self.db.export_usage_logs(days=7, service="mysearch")["rows"]
        self.assertEqual(
            [(row["service"], row["endpoint"], row["token_id"]) for row in rows],
            [("mysearch", "social/search", mcp_token["id"]), ("tavily", "search", mcp_token["id"])],
        )
        self.assertEqual(len(self.db.export_usage_logs(days=7, service="all")["rows"]), 4)

    def test_export_result_and_keyword_filters(self) -> None:
        self._log("tavily", 1, self.now - timedelta(hours=3), endpoint="/api/search", latency=120)
        self._log("tavily", 0, self.now - timedelta(hours=2), endpoint="/api/search", latency=880,
                  failure_reason="rate_limited")
        self._log("mysearch", 1, self.now - timedelta(hours=1), endpoint="social/search")
        failed = self.db.export_usage_logs(days=7, result="failed")
        self.assertEqual([row["failure_reason"] for row in failed["rows"]], ["rate_limited"])
        success = self.db.export_usage_logs(days=7, result="success")
        self.assertEqual({row["endpoint"] for row in success["rows"]}, {"/api/search", "social/search"})
        self.assertEqual(len(success["rows"]), 2)
        keyword = self.db.export_usage_logs(days=7, q="RATE")
        self.assertEqual([row["failure_reason"] for row in keyword["rows"]], ["rate_limited"])
        combined = self.db.export_usage_logs(days=7, q="social", result="success")
        self.assertEqual([row["endpoint"] for row in combined["rows"]], ["social/search"])
        self.assertEqual(self.db.export_usage_logs(days=7, q="%")["rows"], [], "LIKE wildcard is literal")
        named = self.db.create_token("Claude Code", service="tavily")
        self._log("tavily", 1, self.now - timedelta(minutes=30), endpoint="/api/extract", token_id=named["id"])
        by_token = self.db.export_usage_logs(days=7, q="claude")
        self.assertEqual([row["token_name"] for row in by_token["rows"]], ["Claude Code"], "export q matches token name")
        key = self.db.add_key("fc-key", email="ops@example.com", service="firecrawl")
        self._log("firecrawl", 1, self.now - timedelta(minutes=20), endpoint="/firecrawl/v2/search", api_key_id=key["id"])
        by_key_email = self.db.export_usage_logs(days=7, q="OPS@example")
        self.assertEqual([row["endpoint"] for row in by_key_email["rows"]], ["/firecrawl/v2/search"], "export q matches API Key email")
        with self.assertRaises(ValueError):
            self.db.export_usage_logs(days=7, result="weird")

    def test_export_reason_token_and_endpoint_filters(self) -> None:
        token = self.db.create_token("bot", service="tavily")
        self._log("tavily", 0, self.now - timedelta(hours=4), endpoint="/api/search", latency=100,
                  failure_reason="rate_limited", token_id=token["id"])
        self._log("tavily", 0, self.now - timedelta(hours=3), endpoint="/api/search", latency=100,
                  failure_reason="rate_limited")
        self._log("tavily", 0, self.now - timedelta(hours=2), endpoint="/api/extract", latency=100,
                  failure_reason="upstream_error", token_id=token["id"])
        self._log("tavily", 1, self.now - timedelta(hours=1), endpoint="/api/search", latency=100,
                  token_id=token["id"])

        by_reason = self.db.export_usage_logs(days=7, reason="rate_limited")
        self.assertEqual(len(by_reason["rows"]), 2)
        self.assertEqual({row["failure_reason"] for row in by_reason["rows"]}, {"rate_limited"})
        self.assertEqual(self.db.export_usage_logs(days=7, reason="rate")["rows"], [], "reason is an exact match")
        by_token = self.db.export_usage_logs(days=7, token_id=token["id"])
        self.assertEqual(len(by_token["rows"]), 3)
        self.assertEqual({row["token_id"] for row in by_token["rows"]}, {token["id"]})
        by_endpoint = self.db.export_usage_logs(days=7, endpoint="/api/extract")
        self.assertEqual([row["failure_reason"] for row in by_endpoint["rows"]], ["upstream_error"])
        combined = self.db.export_usage_logs(days=7, reason="rate_limited", token_id=token["id"], result="failed")
        self.assertEqual(len(combined["rows"]), 1)
        self.assertEqual(combined["rows"][0]["token_id"], token["id"])
        self.assertEqual(self.db.export_usage_logs(days=7, endpoint="/api/search", result="success")["rows"][0]["endpoint"], "/api/search")

    def test_export_key_id_filter(self) -> None:
        self._log("tavily", 1, self.now, endpoint="search", api_key_id=11)
        self._log("tavily", 0, self.now, endpoint="extract", failure_reason="rate_limited", api_key_id=22)
        exported = self.db.export_usage_logs(days=7, key_id=11)
        self.assertEqual([row["endpoint"] for row in exported["rows"]], ["search"])
        self.assertEqual(exported["rows"][0]["key_id"], 11)
        self.assertEqual(self.db.export_usage_logs(days=7, key_id=999)["rows"], [])

    def test_export_date_filter_scopes_utc_day(self) -> None:
        day = (self.now - timedelta(days=4)).date()
        date_str = day.strftime("%Y-%m-%d")
        next_day = day + timedelta(days=1)
        prev_day = day - timedelta(days=1)
        self._log("tavily", 1, datetime(day.year, day.month, day.day, 12, tzinfo=timezone.utc), endpoint="in-day")
        self._log("tavily", 1, datetime(next_day.year, next_day.month, next_day.day, 0, tzinfo=timezone.utc), endpoint="next-day")
        self._log("tavily", 1, datetime(prev_day.year, prev_day.month, prev_day.day, 23, 59, tzinfo=timezone.utc), endpoint="prev-day")
        exported = self.db.export_usage_logs(days=1, date=date_str)
        self.assertEqual(exported["date"], date_str)
        self.assertEqual([row["endpoint"] for row in exported["rows"]], ["in-day"])
        self.assertEqual(self.db.export_usage_logs(days=7)["date"], "")
        with self.assertRaises(ValueError):
            self.db.export_usage_logs(date="2026-13-40")

    def test_export_hour_filter_scopes_utc_hour(self) -> None:
        hour_dt = (self.now - timedelta(hours=4)).replace(minute=0, second=0, microsecond=0)
        hour_str = hour_dt.strftime("%Y-%m-%dT%H")
        self._log("tavily", 1, hour_dt.replace(minute=15), endpoint="in-hour")
        self._log("tavily", 1, hour_dt + timedelta(hours=1), endpoint="next-hour")
        self._log("tavily", 1, hour_dt - timedelta(minutes=1), endpoint="prev-hour")
        exported = self.db.export_usage_logs(days=1, hour=hour_str)
        self.assertEqual(exported["hour"], hour_str)
        self.assertEqual(exported["date"], "", "hour overrides date")
        self.assertEqual([row["endpoint"] for row in exported["rows"]], ["in-hour"])
        self.assertEqual(self.db.export_usage_logs(days=7)["hour"], "")
        with self.assertRaises(ValueError):
            self.db.export_usage_logs(hour="2026-13-40T25")

    def test_export_date_to_scopes_inclusive_range(self) -> None:
        day = (self.now - timedelta(days=10)).date()
        date_from = day.strftime("%Y-%m-%d")
        date_to = (day + timedelta(days=2)).strftime("%Y-%m-%d")
        self._log("tavily", 1, datetime(day.year, day.month, day.day, 0, 0, tzinfo=timezone.utc), endpoint="start-day")
        self._log("tavily", 1, datetime(day.year, day.month, day.day + 2, 23, 59, tzinfo=timezone.utc), endpoint="end-day")
        self._log("tavily", 1, datetime(day.year, day.month, day.day + 3, 0, 0, tzinfo=timezone.utc), endpoint="after-end")
        exported = self.db.export_usage_logs(days=1, date=date_from, date_to=date_to)
        self.assertEqual(exported["date_to"], date_to)
        self.assertEqual({row["endpoint"] for row in exported["rows"]}, {"start-day", "end-day"})
        with self.assertRaises(ValueError):
            self.db.export_usage_logs(date=date_to, date_to=date_from)
        with self.assertRaises(ValueError):
            self.db.export_usage_logs(date_to=date_to)

    def test_export_month_filter_scopes_utc_month(self) -> None:
        month_start = (self.now.replace(day=1, hour=0, minute=0, second=0, microsecond=0) - timedelta(days=40)).replace(day=1)
        next_month = (month_start.replace(day=28) + timedelta(days=4)).replace(day=1)
        month_str = month_start.strftime("%Y-%m")
        self._log("tavily", 1, month_start, endpoint="month-start")
        self._log("tavily", 1, next_month - timedelta(seconds=1), endpoint="month-end")
        self._log("tavily", 1, next_month, endpoint="next-month")
        self._log("tavily", 1, month_start - timedelta(seconds=1), endpoint="prev-month")
        exported = self.db.export_usage_logs(days=1, month=month_str)
        self.assertEqual(exported["month"], month_str)
        self.assertEqual(exported["date"], "")
        self.assertEqual(exported["hour"], "")
        self.assertEqual({row["endpoint"] for row in exported["rows"]}, {"month-start", "month-end"})
        self.assertEqual(self.db.export_usage_logs(days=7)["month"], "")
        with self.assertRaises(ValueError):
            self.db.export_usage_logs(month="2026-13")

    def test_export_min_ms_filter_excludes_fast_and_null_latency(self) -> None:
        self._log("tavily", 1, self.now - timedelta(hours=1), endpoint="fast", latency=120)
        self._log("tavily", 1, self.now - timedelta(hours=1), endpoint="slow", latency=1500)
        self._log("tavily", 1, self.now - timedelta(hours=1), endpoint="no-latency", latency=None)
        exported = self.db.export_usage_logs(days=1, min_ms=1000)
        self.assertEqual(exported["min_ms"], 1000)
        self.assertEqual([row["endpoint"] for row in exported["rows"]], ["slow"])
        self.assertEqual(self.db.export_usage_logs(days=1)["min_ms"], 0)
        self.assertEqual(len(self.db.export_usage_logs(days=1)["rows"]), 3)

    def test_export_days_window_includes_whole_days(self) -> None:
        self._log("tavily", 1, self.now, endpoint="search")
        self._log("tavily", 1, self.now - timedelta(days=1), endpoint="extract")
        self._log("tavily", 1, self.now - timedelta(days=2), endpoint="crawl")
        one_day = self.db.export_usage_logs(days=1)
        self.assertEqual({row["endpoint"] for row in one_day["rows"]}, {"search"})
        two_days = self.db.export_usage_logs(days=2)
        self.assertEqual({row["endpoint"] for row in two_days["rows"]}, {"search", "extract"})
        three_days = self.db.export_usage_logs(days=3)
        self.assertEqual({row["endpoint"] for row in three_days["rows"]}, {"search", "extract", "crawl"})


spec = importlib.util.spec_from_file_location("usage_export_test_server", PROXY_ROOT / "server.py")
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)


class UsageExportEndpointTests(unittest.IsolatedAsyncioTestCase):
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

    async def _get(self, path: str, headers=None):
        with patch.object(server, "get_admin_password", return_value="admin-test"):
            return await self.client.get(path, headers=headers)

    async def test_requires_admin_and_rejects_unknown_service(self) -> None:
        response = await self._get("/api/usage/export.csv")
        self.assertEqual(response.status_code, 401)
        response = await self._get("/api/usage/export.csv?service=nope", {"X-Admin-Password": "admin-test"})
        self.assertEqual(response.status_code, 400)
        response = await self._get("/api/usage/export.csv?date=2026-13-40", {"X-Admin-Password": "admin-test"})
        self.assertEqual(response.status_code, 400)
        response = await self._get("/api/usage/export.csv?hour=2026-13-40T25", {"X-Admin-Password": "admin-test"})
        self.assertEqual(response.status_code, 400)
        response = await self._get("/api/usage/export.csv?month=2026-13", {"X-Admin-Password": "admin-test"})
        self.assertEqual(response.status_code, 400)
        response = await self._get("/api/usage/export.csv?date=2026-12-22&date_to=2026-12-20", {"X-Admin-Password": "admin-test"})
        self.assertEqual(response.status_code, 400)
        response = await self._get("/api/usage/export.csv?date_to=2026-12-22", {"X-Admin-Password": "admin-test"})
        self.assertEqual(response.status_code, 400)
        response = await self._get("/api/usage/export.csv?min_ms=-5", {"X-Admin-Password": "admin-test"})
        self.assertEqual(response.status_code, 400)

    async def test_returns_csv_with_bom_headers_and_rows(self) -> None:
        conn = server.db.get_conn()
        conn.execute("INSERT INTO tokens (service, token, name) VALUES ('tavily','tok-a','=cmd|calc')")
        conn.commit()
        token_id = conn.execute("SELECT id FROM tokens").fetchone()["id"]
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            "INSERT INTO usage_logs (service, token_id, api_key_id, endpoint, success, latency_ms, created_at, failure_reason, upstream_status)"
            " VALUES ('tavily', ?, 5, 'search', 1, 120, ?, '', NULL)",
            (token_id, now),
        )
        conn.execute(
            "INSERT INTO usage_logs (service, token_id, endpoint, success, latency_ms, created_at, failure_reason, upstream_status)"
            " VALUES ('firecrawl', NULL, 'v2/search', 0, 880, ?, 'rate_limited', 429)",
            (now,),
        )
        conn.execute(
            "INSERT INTO usage_logs (service, token_id, endpoint, success, latency_ms, created_at, failure_reason, upstream_status)"
            " VALUES ('mysearch', NULL, 'social/search', 1, 50, ?, '', NULL)",
            (now,),
        )
        conn.commit()

        response = await self._get("/api/usage/export.csv?days=7&service=all", {"X-Admin-Password": "admin-test"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers["content-type"].startswith("text/csv"))
        disposition = response.headers["content-disposition"]
        self.assertIn("attachment;", disposition)
        self.assertRegex(disposition, r'filename="mysearch-usage-all-7d-\d{8}\.csv"')
        text = response.text
        self.assertTrue(text.startswith("﻿"), "UTF-8 BOM for spreadsheet tools")
        rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
        self.assertEqual(rows[0], [
            "id", "created_at", "service", "endpoint", "success", "latency_ms",
            "failure_reason", "upstream_status", "token_id", "token_name", "key_id",
        ])
        self.assertEqual(len(rows), 4)
        by_endpoint = {row[3]: row for row in rows[1:]}
        self.assertEqual(by_endpoint["search"][2], "tavily")
        self.assertEqual(by_endpoint["search"][4], "1")
        self.assertEqual(by_endpoint["search"][9], "'=cmd|calc", "formula-like token name is neutralized")
        self.assertEqual(by_endpoint["search"][10], "5", "key_id column carries api_key_id")
        self.assertEqual(by_endpoint["v2/search"][10], "", "missing api_key_id is blank")
        self.assertEqual(by_endpoint["v2/search"][4], "0")
        self.assertEqual(by_endpoint["v2/search"][6], "rate_limited")
        self.assertEqual(by_endpoint["v2/search"][7], "429")
        self.assertNotIn("tok-a", text, "raw token value must never be exported")

        scoped = await self._get("/api/usage/export.csv?days=7&service=social", {"X-Admin-Password": "admin-test"})
        self.assertEqual(scoped.status_code, 200)
        self.assertIn("mysearch-usage-social-7d-", scoped.headers["content-disposition"])
        scoped_rows = list(csv.reader(io.StringIO(scoped.text.lstrip("﻿"))))
        self.assertEqual([row[3] for row in scoped_rows[1:]], ["social/search"])

        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        by_date = await self._get(f"/api/usage/export.csv?days=7&date={today}", {"X-Admin-Password": "admin-test"})
        self.assertEqual(by_date.status_code, 200)
        self.assertIn(f"mysearch-usage-all-{today}-", by_date.headers["content-disposition"])
        by_date_rows = list(csv.reader(io.StringIO(by_date.text.lstrip("﻿"))))
        self.assertEqual(len(by_date_rows), 4)
        current_hour = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H")
        by_hour = await self._get(f"/api/usage/export.csv?days=7&hour={current_hour}", {"X-Admin-Password": "admin-test"})
        self.assertEqual(by_hour.status_code, 200)
        self.assertIn(f"mysearch-usage-all-{current_hour.replace('T', '-')}-", by_hour.headers["content-disposition"])
        by_hour_rows = list(csv.reader(io.StringIO(by_hour.text.lstrip("﻿"))))
        self.assertEqual(len(by_hour_rows), 4)
        current_month = datetime.now(timezone.utc).strftime("%Y-%m")
        by_month = await self._get(f"/api/usage/export.csv?days=7&month={current_month}", {"X-Admin-Password": "admin-test"})
        self.assertEqual(by_month.status_code, 200)
        self.assertIn(f"mysearch-usage-all-{current_month}-", by_month.headers["content-disposition"])
        by_month_rows = list(csv.reader(io.StringIO(by_month.text.lstrip("\ufeff"))))
        self.assertEqual(len(by_month_rows), 4)
        by_range = await self._get(f"/api/usage/export.csv?days=7&date={today}&date_to={today}", {"X-Admin-Password": "admin-test"})
        self.assertEqual(by_range.status_code, 200)
        self.assertIn(f"mysearch-usage-all-{today}_{today}-", by_range.headers["content-disposition"])
        by_range_rows = list(csv.reader(io.StringIO(by_range.text.lstrip("\ufeff"))))
        self.assertEqual(len(by_range_rows), 4)
        by_min_ms = await self._get("/api/usage/export.csv?days=7&min_ms=100", {"X-Admin-Password": "admin-test"})
        self.assertEqual(by_min_ms.status_code, 200)
        self.assertEqual(len(list(csv.reader(io.StringIO(by_min_ms.text.lstrip("﻿"))))), 3, "50 ms fixture row is excluded by min_ms=100")

    async def test_export_result_and_keyword_filters(self) -> None:
        conn = server.db.get_conn()
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            "INSERT INTO usage_logs (service, endpoint, success, latency_ms, created_at, failure_reason, upstream_status)"
            " VALUES ('tavily', 'search', 0, 200, ?, 'rate_limited', 429)", (now,),
        )
        conn.execute(
            "INSERT INTO usage_logs (service, endpoint, success, latency_ms, created_at, failure_reason, upstream_status)"
            " VALUES ('tavily', 'extract', 1, 100, ?, '', NULL)", (now,),
        )
        conn.commit()
        headers = {"X-Admin-Password": "admin-test"}
        bad = await self._get("/api/usage/export.csv?result=weird", headers)
        self.assertEqual(bad.status_code, 400)
        failed = await self._get("/api/usage/export.csv?days=7&result=failed", headers)
        self.assertEqual(failed.status_code, 200)
        rows = list(csv.reader(io.StringIO(failed.text.lstrip("\ufeff"))))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][3], "search")
        self.assertEqual(rows[1][6], "rate_limited")
        searched = await self._get("/api/usage/export.csv?days=7&q=extract", headers)
        rows = list(csv.reader(io.StringIO(searched.text.lstrip("\ufeff"))))
        self.assertEqual([row[3] for row in rows[1:]], ["extract"])
        by_reason = await self._get("/api/usage/export.csv?days=7&reason=rate_limited", headers)
        rows = list(csv.reader(io.StringIO(by_reason.text.lstrip("\ufeff"))))
        self.assertEqual([row[6] for row in rows[1:]], ["rate_limited"])
        by_endpoint = await self._get("/api/usage/export.csv?days=7&endpoint=extract", headers)
        rows = list(csv.reader(io.StringIO(by_endpoint.text.lstrip("\ufeff"))))
        self.assertEqual([row[3] for row in rows[1:]], ["extract"])
        by_token = await self._get("/api/usage/export.csv?days=7&token_id=999", headers)
        rows = list(csv.reader(io.StringIO(by_token.text.lstrip("\ufeff"))))
        self.assertEqual(len(rows), 1, 'unknown token_id yields header only')

    async def test_key_id_filter_limits_export_rows(self) -> None:
        conn = server.db.get_conn()
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        for endpoint, key_id in (("search", 11), ("extract", 22)):
            conn.execute(
                "INSERT INTO usage_logs (service, token_id, api_key_id, endpoint, success, latency_ms, created_at, failure_reason, upstream_status)"
                " VALUES ('tavily', NULL, ?, ?, 1, 100, ?, '', NULL)",
                (key_id, endpoint, now),
            )
        conn.commit()
        response = await self._get("/api/usage/export.csv?days=7&key_id=11", {"X-Admin-Password": "admin-test"})
        self.assertEqual(response.status_code, 200)
        rows = list(csv.reader(io.StringIO(response.text.lstrip("﻿"))))
        self.assertEqual([row[3] for row in rows[1:]], ["search"])
        self.assertEqual(rows[1][10], "11", "key_id column carries api_key_id")

    async def test_mysearch_scope_exports_only_mysearch_token_rows(self) -> None:
        conn = server.db.get_conn()
        conn.execute("INSERT INTO tokens (service, token, name) VALUES ('mysearch','tok-m','mcp')")
        conn.commit()
        token_id = conn.execute("SELECT id FROM tokens WHERE name = 'mcp'").fetchone()["id"]
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            "INSERT INTO usage_logs (service, token_id, endpoint, success, latency_ms, created_at, failure_reason, upstream_status)"
            " VALUES ('tavily', ?, 'search', 1, 120, ?, '', NULL)",
            (token_id, now),
        )
        conn.execute(
            "INSERT INTO usage_logs (service, token_id, endpoint, success, latency_ms, created_at, failure_reason, upstream_status)"
            " VALUES ('tavily', NULL, 'search', 1, 120, ?, '', NULL)",
            (now,),
        )
        conn.commit()
        response = await self._get("/api/usage/export.csv?days=7&service=mysearch", {"X-Admin-Password": "admin-test"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("mysearch-usage-mysearch-7d-", response.headers["content-disposition"])
        rows = list(csv.reader(io.StringIO(response.text.lstrip("﻿"))))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][2], "tavily")
        self.assertEqual(rows[1][8], str(token_id))


if __name__ == "__main__":
    unittest.main()
