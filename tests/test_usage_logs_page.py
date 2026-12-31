"""调用日志分页查询：db.get_usage_logs_page 与 GET /api/usage/logs 的回归测试。"""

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


def _load_database_module(module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, PROXY_ROOT / "database.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


class UsageLogsPageTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "proxy.db"
        self._env = patch.dict(os.environ, {"MYSEARCH_PROXY_DB_PATH": str(self.db_path)})
        self._env.start()
        self.db = _load_database_module("test_database_usage_logs_page_module")
        self.db.init_db()
        self.now = datetime.now(timezone.utc)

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
        return conn.execute("SELECT MAX(id) AS id FROM usage_logs").fetchone()["id"]

    def test_pagination_order_and_clamping(self) -> None:
        ids = [self._log("tavily", 1, self.now - timedelta(hours=hour), endpoint="search")
               for hour in (5, 4, 3, 2, 1)]
        first = self.db.get_usage_logs_page(hours=168, page_size=2)
        self.assertEqual(first["total"], 5)
        self.assertEqual(first["pages"], 3)
        self.assertEqual(first["page"], 1)
        self.assertEqual(first["hours"], 168)
        self.assertEqual([row["id"] for row in first["rows"]], [ids[4], ids[3]])
        last = self.db.get_usage_logs_page(hours=168, page_size=2, page=3)
        self.assertEqual([row["id"] for row in last["rows"]], [ids[0]])
        clamped = self.db.get_usage_logs_page(hours=168, page_size=2, page=99)
        self.assertEqual(clamped["page"], 3)
        self.assertEqual([row["id"] for row in clamped["rows"]], [ids[0]])
        low_page = self.db.get_usage_logs_page(hours=168, page_size=2, page=0)
        self.assertEqual(low_page["page"], 1)
        self.assertEqual(self.db.get_usage_logs_page(hours=168, page_size=0)["page_size"], 1)
        self.assertEqual(self.db.get_usage_logs_page(hours=168, page_size=500)["page_size"], 100)
        self.assertEqual(self.db.get_usage_logs_page(hours=0)["hours"], 1)
        self.assertEqual(self.db.get_usage_logs_page(hours=99999)["hours"], 720)
        row = first["rows"][0]
        self.assertEqual(
            set(row),
            {"id", "service", "endpoint", "success", "latency_ms", "created_at",
             "failure_reason", "upstream_status", "token_id", "key_id", "token_name"},
        )
        self.assertRegex(row["created_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

    def test_service_scope_matches_export_semantics(self) -> None:
        mcp_token = self.db.create_token("mcp-client", service="mysearch")
        tavily_token = self.db.create_token("web-app", service="tavily")
        self._log("tavily", 1, self.now - timedelta(hours=5), endpoint="search", token_id=mcp_token["id"])
        self._log("mysearch", 1, self.now - timedelta(hours=4), endpoint="social/search")
        self._log("mysearch", 0, self.now - timedelta(hours=3), endpoint="/api/search", failure_reason="upstream_error")
        self._log("firecrawl", 0, self.now - timedelta(hours=2), endpoint="v2/search", failure_reason="rate_limited")
        self._log("tavily", 1, self.now - timedelta(hours=1), endpoint="search", token_id=tavily_token["id"])

        self.assertEqual(self.db.get_usage_logs_page(service="all")["total"], 5)
        self.assertEqual(self.db.get_usage_logs_page(service=None)["total"], 5)
        counts = self.db.get_usage_logs_page(service="all")
        self.assertEqual((counts["success_count"], counts["failed_count"]), (3, 2))
        failed_only = self.db.get_usage_logs_page(service="all", result="failed")
        self.assertEqual((failed_only["success_count"], failed_only["failed_count"]), (0, 2))
        self.assertEqual(
            {row["endpoint"] for row in self.db.get_usage_logs_page(service="firecrawl")["rows"]},
            {"v2/search"},
        )
        self.assertEqual(
            [(row["service"], row["endpoint"]) for row in self.db.get_usage_logs_page(service="social")["rows"]],
            [("mysearch", "social/search")],
        )
        mysearch_rows = self.db.get_usage_logs_page(service="mysearch")["rows"]
        self.assertEqual(
            [(row["service"], row["endpoint"], row["token_id"]) for row in mysearch_rows],
            [("tavily", "search", mcp_token["id"])],
            "mysearch scope = rows whose token belongs to mysearch tokens (same as export)",
        )
        failed = self.db.get_usage_logs_page(result="failed")
        self.assertEqual({row["endpoint"] for row in failed["rows"]}, {"/api/search", "v2/search"})
        success = self.db.get_usage_logs_page(result="success")
        self.assertEqual(success["total"], 3)
        combined = self.db.get_usage_logs_page(service="firecrawl", result="success")
        self.assertEqual(combined["total"], 0)
        self.assertEqual(combined["rows"], [])
        self.assertEqual(combined["pages"], 1)
        with self.assertRaises(ValueError):
            self.db.get_usage_logs_page(service="nope")
        with self.assertRaises(ValueError):
            self.db.get_usage_logs_page(result="weird")
        with self.assertRaises(ValueError):
            self.db.get_usage_logs_page(sort="random")

    def test_keyword_search_is_literal_and_case_insensitive(self) -> None:
        self._log("tavily", 0, self.now - timedelta(hours=3), endpoint="/api/search", failure_reason="rate_limited")
        self._log("mysearch", 1, self.now - timedelta(hours=2), endpoint="social/search")
        self._log("tavily", 0, self.now - timedelta(hours=1), endpoint="/api/search", failure_reason="weird%value")
        self.assertEqual(
            [row["failure_reason"] for row in self.db.get_usage_logs_page(q="RATE")["rows"]],
            ["rate_limited"],
        )
        self.assertEqual(
            [row["endpoint"] for row in self.db.get_usage_logs_page(q="social")["rows"]],
            ["social/search"],
        )
        self.assertEqual(
            [row["failure_reason"] for row in self.db.get_usage_logs_page(q="%")["rows"]],
            ["weird%value"],
            "LIKE wildcard in user input is matched literally",
        )
        self.assertEqual(
            [row["failure_reason"] for row in self.db.get_usage_logs_page(q="_")["rows"]],
            ["rate_limited"],
            "underscore is matched literally, not as a single-char wildcard",
        )
        self.assertEqual(self.db.get_usage_logs_page(q="nomatch")["total"], 0)
        named = self.db.create_token("Claude Code", service="tavily")
        self._log("tavily", 1, self.now - timedelta(minutes=30), endpoint="/api/extract", token_id=named["id"])
        named_rows = self.db.get_usage_logs_page(q="claude code")["rows"]
        self.assertEqual([row["token_name"] for row in named_rows], ["Claude Code"], "q matches token name case-insensitively")
        self.assertEqual(self.db.get_usage_logs_page(q="claude")["total"], 1)
        self.assertEqual(self.db.get_usage_logs_page(q="extract")["total"], 1, "endpoint match still works alongside token name join")
        key = self.db.add_key("fc-key", email="ops@example.com", service="firecrawl")
        self._log("firecrawl", 1, self.now - timedelta(minutes=20), endpoint="/firecrawl/v2/search", api_key_id=key["id"])
        self.assertEqual(self.db.get_usage_logs_page(q="OPS@EXAMPLE.COM")["total"], 1, "q matches API Key email case-insensitively")
        self.assertEqual(self.db.get_usage_logs_page(q="ops@example.com")["rows"][0]["endpoint"], "/firecrawl/v2/search")

    def test_reason_filter_and_reasons_list(self) -> None:
        self._log("firecrawl", 0, self.now - timedelta(hours=5), endpoint="v2/search", failure_reason="rate_limited")
        self._log("firecrawl", 0, self.now - timedelta(hours=4), endpoint="v2/search", failure_reason="rate_limited")
        self._log("tavily", 0, self.now - timedelta(hours=3), endpoint="search", failure_reason="rate_limited")
        self._log("mysearch", 0, self.now - timedelta(hours=2), endpoint="/api/search", failure_reason="upstream_error")
        self._log("tavily", 1, self.now - timedelta(hours=1), endpoint="search")

        all_rows = self.db.get_usage_logs_page()
        self.assertEqual(
            all_rows["reasons"],
            [{"reason": "rate_limited", "count": 3}, {"reason": "upstream_error", "count": 1}],
        )
        exact = self.db.get_usage_logs_page(reason="rate_limited")
        self.assertEqual(exact["total"], 3)
        self.assertEqual({row["failure_reason"] for row in exact["rows"]}, {"rate_limited"})
        self.assertEqual(exact["reasons"], all_rows["reasons"], "reasons list ignores the active reason filter")
        self.assertEqual(self.db.get_usage_logs_page(reason="rate")["total"], 0, "reason is an exact match")
        scoped = self.db.get_usage_logs_page(service="firecrawl", reason="rate_limited")
        self.assertEqual(scoped["total"], 2)
        self.assertEqual(scoped["reasons"], [{"reason": "rate_limited", "count": 2}])
        by_result = self.db.get_usage_logs_page(result="success")
        self.assertEqual(by_result["total"], 1)
        self.assertEqual(by_result["reasons"], all_rows["reasons"], "reasons list ignores the result filter")
        combined = self.db.get_usage_logs_page(service="tavily", reason="upstream_error")
        self.assertEqual(combined["total"], 0)

    def test_oldest_sort_orders_ids_ascending(self) -> None:
        ids = [self._log("tavily", 1, self.now - timedelta(hours=hour), endpoint="search")
               for hour in (4, 3, 2, 1)]
        oldest = self.db.get_usage_logs_page(hours=168, sort="oldest")
        self.assertEqual([row["id"] for row in oldest["rows"]], ids)
        paged = self.db.get_usage_logs_page(hours=168, sort="oldest", page_size=2, page=2)
        self.assertEqual([row["id"] for row in paged["rows"]], ids[2:])

    def test_slowest_sort_puts_null_latency_last(self) -> None:
        self._log("tavily", 1, self.now - timedelta(hours=4), endpoint="a", latency=100)
        self._log("tavily", 1, self.now - timedelta(hours=3), endpoint="b", latency=900)
        self._log("tavily", 1, self.now - timedelta(hours=2), endpoint="c", latency=None)
        self._log("tavily", 1, self.now - timedelta(hours=1), endpoint="d", latency=500)
        rows = self.db.get_usage_logs_page(sort="slowest")["rows"]
        self.assertEqual([row["endpoint"] for row in rows], ["b", "d", "a", "c"])

    def test_failed_sort_puts_failures_first_newest_first(self) -> None:
        ids = [
            self._log("tavily", 1, self.now - timedelta(hours=4), endpoint="s1"),
            self._log("tavily", 0, self.now - timedelta(hours=3), endpoint="f1", failure_reason="rate_limited"),
            self._log("tavily", 1, self.now - timedelta(hours=2), endpoint="s2"),
            self._log("tavily", 0, self.now - timedelta(hours=1), endpoint="f2", failure_reason="upstream_error"),
        ]
        rows = self.db.get_usage_logs_page(sort="failed")["rows"]
        self.assertEqual([row["id"] for row in rows], [ids[3], ids[1], ids[2], ids[0]])

    def test_token_id_and_endpoint_filters(self) -> None:
        tok = self.db.create_token("bot", service="tavily")
        other = self.db.create_token("other", service="tavily")
        self._log("tavily", 1, self.now - timedelta(hours=3), endpoint="/api/search", token_id=tok["id"])
        self._log("tavily", 0, self.now - timedelta(hours=2), endpoint="/api/search", token_id=other["id"],
                  failure_reason="rate_limited")
        self._log("tavily", 1, self.now - timedelta(hours=1), endpoint="/api/extract", token_id=tok["id"])
        by_token = self.db.get_usage_logs_page(token_id=tok["id"])
        self.assertEqual(by_token["total"], 2)
        self.assertEqual({row["endpoint"] for row in by_token["rows"]}, {"/api/search", "/api/extract"})
        by_endpoint = self.db.get_usage_logs_page(endpoint="/api/search")
        self.assertEqual(by_endpoint["total"], 2)
        self.assertTrue(all(row["endpoint"] == "/api/search" for row in by_endpoint["rows"]))
        combined = self.db.get_usage_logs_page(token_id=tok["id"], endpoint="/api/search")
        self.assertEqual(combined["total"], 1)
        self.assertEqual(combined["rows"][0]["token_id"], tok["id"])
        self.assertEqual(self.db.get_usage_logs_page(token_id=9999)["total"], 0)
        self.assertEqual(self.db.get_usage_logs_page(endpoint="")["total"], 3, "blank endpoint is ignored")

    def test_key_id_filter_and_reasons_scope(self) -> None:
        when = self.now - timedelta(hours=1)
        self._log("tavily", 0, when, endpoint="search", failure_reason="rate_limited", api_key_id=11)
        self._log("tavily", 1, when, endpoint="search", api_key_id=11)
        self._log("tavily", 0, when, endpoint="extract", failure_reason="upstream_error", api_key_id=22)
        by_key = self.db.get_usage_logs_page(key_id=11)
        self.assertEqual(by_key["total"], 2)
        self.assertEqual((by_key["success_count"], by_key["failed_count"]), (1, 1))
        self.assertEqual(by_key["reasons"], [{"reason": "rate_limited", "count": 1}], "reasons scope includes key_id")
        self.assertEqual({row["key_id"] for row in by_key["rows"]}, {11}, "rows expose api_key_id as key_id")
        combined = self.db.get_usage_logs_page(key_id=11, result="failed")
        self.assertEqual(combined["total"], 1)
        self.assertEqual(self.db.get_usage_logs_page(key_id=999)["total"], 0)
        self.assertEqual(self.db.get_usage_logs_page(key_id=11, endpoint="extract")["total"], 0)

    def test_p95_ms_covers_filtered_window(self) -> None:
        for latency in (100, 200, 300, 900):
            self._log("tavily", 1, self.now - timedelta(hours=1), endpoint="search", latency=latency)
        payload = self.db.get_usage_logs_page(hours=168)
        self.assertEqual(payload["p95_ms"], 900)
        self.assertEqual(payload["p50_ms"], 200)
        self.assertEqual((payload["success_count"], payload["failed_count"]), (4, 0))
        page_one = self.db.get_usage_logs_page(hours=168, page_size=1)
        self.assertEqual((page_one["p50_ms"], page_one["p95_ms"]), (200, 900), "p50/p95 are not truncated by pagination")
        self.assertEqual((page_one["success_count"], page_one["failed_count"]), (4, 0))
        empty = self.db.get_usage_logs_page(service="firecrawl")
        self.assertEqual((empty["p50_ms"], empty["p95_ms"]), (None, None))
        self.assertEqual((empty["success_count"], empty["failed_count"]), (0, 0))

    def test_date_filter_scopes_utc_day_and_overrides_hours(self) -> None:
        day = (self.now - timedelta(days=3)).date()
        date_str = day.strftime("%Y-%m-%d")
        next_day = day + timedelta(days=1)
        self._log("tavily", 1, datetime(day.year, day.month, day.day, 12, tzinfo=timezone.utc), endpoint="in-day", latency=200)
        self._log("tavily", 0, datetime(day.year, day.month, day.day, 0, 0, tzinfo=timezone.utc), endpoint="start",
                  latency=100, failure_reason="rate_limited")
        self._log("tavily", 1, datetime(next_day.year, next_day.month, next_day.day, 0, 0, tzinfo=timezone.utc),
                  endpoint="next-day", latency=900)
        payload = self.db.get_usage_logs_page(date=date_str, hours=1)
        self.assertEqual(payload["date"], date_str)
        self.assertEqual(payload["total"], 2)
        self.assertEqual({row["endpoint"] for row in payload["rows"]}, {"in-day", "start"})
        self.assertEqual((payload["success_count"], payload["failed_count"]), (1, 1))
        self.assertEqual(payload["p95_ms"], 200)
        self.assertEqual(payload["reasons"], [{"reason": "rate_limited", "count": 1}])
        failed = self.db.get_usage_logs_page(date=date_str, result="failed")
        self.assertEqual([row["endpoint"] for row in failed["rows"]], ["start"])
        self.assertEqual(self.db.get_usage_logs_page(hours=24)["date"], "")
        with self.assertRaises(ValueError):
            self.db.get_usage_logs_page(date="2026-13-40")

    def test_hour_filter_scopes_utc_hour_and_overrides_date(self) -> None:
        hour_dt = (self.now - timedelta(hours=5)).replace(minute=0, second=0, microsecond=0)
        hour_str = hour_dt.strftime("%Y-%m-%dT%H")
        date_str = hour_dt.strftime("%Y-%m-%d")
        self._log("tavily", 1, hour_dt.replace(minute=10), endpoint="in-hour", latency=300)
        self._log("tavily", 0, hour_dt.replace(minute=59, second=59, microsecond=0), endpoint="last-second",
                  latency=100, failure_reason="rate_limited")
        self._log("tavily", 1, hour_dt + timedelta(hours=1), endpoint="next-hour", latency=900)
        self._log("tavily", 1, hour_dt - timedelta(minutes=1), endpoint="prev-hour", latency=900)
        payload = self.db.get_usage_logs_page(hour=hour_str, hours=1, date=date_str)
        self.assertEqual(payload["hour"], hour_str)
        self.assertEqual(payload["date"], "", "hour overrides date")
        self.assertEqual(payload["total"], 2)
        self.assertEqual({row["endpoint"] for row in payload["rows"]}, {"in-hour", "last-second"})
        self.assertEqual((payload["success_count"], payload["failed_count"]), (1, 1))
        self.assertEqual(payload["p95_ms"], 300)
        self.assertEqual(payload["reasons"], [{"reason": "rate_limited", "count": 1}])
        failed = self.db.get_usage_logs_page(hour=hour_str, result="failed")
        self.assertEqual([row["endpoint"] for row in failed["rows"]], ["last-second"])
        self.assertEqual(self.db.get_usage_logs_page(hours=24)["hour"], "")
        with self.assertRaises(ValueError):
            self.db.get_usage_logs_page(hour="2026-13-40T25")

    def test_date_to_filter_scopes_inclusive_utc_range(self) -> None:
        day = (self.now - timedelta(days=10)).date()
        date_from = day.strftime("%Y-%m-%d")
        date_to = (day + timedelta(days=2)).strftime("%Y-%m-%d")
        self._log("tavily", 1, datetime(day.year, day.month, day.day, 0, 0, tzinfo=timezone.utc), endpoint="start-day")
        self._log("tavily", 1, datetime(day.year, day.month, day.day + 2, 23, 59, tzinfo=timezone.utc), endpoint="end-day")
        self._log("tavily", 1, datetime(day.year, day.month, day.day + 3, 0, 0, tzinfo=timezone.utc), endpoint="after-end")
        self._log("tavily", 1, datetime(day.year, day.month, day.day - 1, 23, 59, tzinfo=timezone.utc), endpoint="before-start")
        payload = self.db.get_usage_logs_page(date=date_from, date_to=date_to, hours=1)
        self.assertEqual(payload["date"], date_from)
        self.assertEqual(payload["date_to"], date_to)
        self.assertEqual(payload["total"], 2)
        self.assertEqual({row["endpoint"] for row in payload["rows"]}, {"start-day", "end-day"})
        self.assertEqual(payload["reasons"], [])
        with self.assertRaises(ValueError):
            self.db.get_usage_logs_page(date=date_to, date_to=date_from)
        with self.assertRaises(ValueError):
            self.db.get_usage_logs_page(date_to=date_to)
        with self.assertRaises(ValueError):
            self.db.get_usage_logs_page(date=date_from, date_to="2026-13-40")
        single = self.db.get_usage_logs_page(date=date_from)
        self.assertEqual(single["date_to"], "")

    def test_month_filter_scopes_utc_month_and_lower_priority_than_date(self) -> None:
        month_start = (self.now.replace(day=1, hour=0, minute=0, second=0, microsecond=0) - timedelta(days=40)).replace(day=1)
        next_month = (month_start.replace(day=28) + timedelta(days=4)).replace(day=1)
        month_str = month_start.strftime("%Y-%m")
        self._log("tavily", 1, month_start, endpoint="month-start", latency=200)
        self._log("tavily", 0, next_month - timedelta(seconds=1), endpoint="month-end", latency=100,
                  failure_reason="rate_limited")
        self._log("tavily", 1, next_month, endpoint="next-month", latency=900)
        self._log("tavily", 1, month_start - timedelta(seconds=1), endpoint="prev-month", latency=900)
        payload = self.db.get_usage_logs_page(month=month_str, hours=1)
        self.assertEqual(payload["month"], month_str)
        self.assertEqual(payload["date"], "")
        self.assertEqual(payload["hour"], "")
        self.assertEqual(payload["total"], 2)
        self.assertEqual({row["endpoint"] for row in payload["rows"]}, {"month-start", "month-end"})
        self.assertEqual((payload["success_count"], payload["failed_count"]), (1, 1))
        self.assertEqual(payload["reasons"], [{"reason": "rate_limited", "count": 1}])
        by_date = self.db.get_usage_logs_page(month=month_str, date=month_start.strftime("%Y-%m-%d"))
        self.assertEqual(by_date["date"], month_start.strftime("%Y-%m-%d"))
        self.assertEqual(by_date["month"], "", "date overrides month")
        self.assertEqual([row["endpoint"] for row in by_date["rows"]], ["month-start"])
        by_hour = self.db.get_usage_logs_page(month=month_str, hour=month_start.strftime("%Y-%m-%dT%H"))
        self.assertEqual(by_hour["hour"], month_start.strftime("%Y-%m-%dT%H"))
        self.assertEqual(by_hour["month"], "", "hour overrides month")
        self.assertEqual([row["endpoint"] for row in by_hour["rows"]], ["month-start"])
        self.assertEqual(self.db.get_usage_logs_page(hours=24)["month"], "")
        with self.assertRaises(ValueError):
            self.db.get_usage_logs_page(month="2026-13")

    def test_min_ms_filter_excludes_fast_and_null_latency(self) -> None:
        self._log("tavily", 1, self.now - timedelta(hours=1), endpoint="fast", latency=120)
        self._log("tavily", 1, self.now - timedelta(hours=1), endpoint="slow", latency=1500)
        self._log("tavily", 0, self.now - timedelta(hours=1), endpoint="slow-fail", latency=3000, failure_reason="timeout")
        self._log("tavily", 1, self.now - timedelta(hours=1), endpoint="no-latency", latency=None)
        payload = self.db.get_usage_logs_page(min_ms=1000)
        self.assertEqual(payload["min_ms"], 1000)
        self.assertEqual(payload["total"], 2)
        self.assertEqual({row["endpoint"] for row in payload["rows"]}, {"slow", "slow-fail"})
        self.assertEqual((payload["success_count"], payload["failed_count"]), (1, 1))
        self.assertEqual(payload["reasons"], [{"reason": "timeout", "count": 1}], "reasons scope honors min_ms")
        slow = self.db.get_usage_logs_page(min_ms=1000, sort="slowest")
        self.assertEqual([row["endpoint"] for row in slow["rows"]], ["slow-fail", "slow"])
        self.assertEqual(self.db.get_usage_logs_page(min_ms=0)["min_ms"], 0)
        self.assertEqual(self.db.get_usage_logs_page()["total"], 4)

    def test_hours_window_and_empty_mysearch_scope(self) -> None:
        self._log("tavily", 1, self.now - timedelta(hours=2), endpoint="recent")
        self._log("tavily", 1, self.now - timedelta(hours=30), endpoint="old")
        self.assertEqual([row["endpoint"] for row in self.db.get_usage_logs_page(hours=24)["rows"]], ["recent"])
        self.assertEqual(self.db.get_usage_logs_page(hours=48)["total"], 2)
        empty = self.db.get_usage_logs_page(service="mysearch")
        self.assertEqual(empty["total"], 0)
        self.assertEqual(empty["rows"], [])
        self.assertEqual(empty["pages"], 1)
        self.assertEqual(empty["page"], 1)


spec = importlib.util.spec_from_file_location("usage_logs_page_test_server", PROXY_ROOT / "server.py")
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)


class UsageLogsEndpointTests(unittest.IsolatedAsyncioTestCase):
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

    async def test_requires_admin_and_validates_params(self) -> None:
        response = await self._get("/api/usage/logs")
        self.assertEqual(response.status_code, 401)
        headers = {"X-Admin-Password": "admin-test"}
        for query in ("service=nope", "result=weird", "sort=random", "date=2026-13-40", "date=not-a-date"):
            response = await self._get(f"/api/usage/logs?{query}", headers)
            self.assertEqual(response.status_code, 400, query)

    async def test_returns_page_filters_and_clamps(self) -> None:
        conn = server.db.get_conn()
        conn.execute("INSERT INTO tokens (service, token, name) VALUES ('mysearch','tok-m','mcp')")
        conn.commit()
        token_id = conn.execute("SELECT id FROM tokens WHERE name = 'mcp'").fetchone()["id"]
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        rows = [
            ("tavily", token_id, "search", 1, 120, "", None),
            ("firecrawl", None, "v2/search", 0, 880, "rate_limited", 429),
            ("mysearch", None, "social/search", 1, 50, "", None),
            ("mysearch", token_id, "/api/search", 0, 310, "upstream_error", 502),
        ]
        for service, tok, endpoint, success, latency, reason, status in rows:
            conn.execute(
                "INSERT INTO usage_logs (service, token_id, endpoint, success, latency_ms, created_at, failure_reason, upstream_status)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (service, tok, endpoint, success, latency, now, reason, status),
            )
        conn.commit()
        headers = {"X-Admin-Password": "admin-test"}

        response = await self._get("/api/usage/logs", headers)
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["total"], 4)
        self.assertEqual(payload["page"], 1)
        self.assertEqual(payload["page_size"], 50)
        self.assertEqual(payload["pages"], 1)
        self.assertEqual(payload["service"], "all")
        self.assertEqual(payload["result"], "all")
        self.assertEqual(payload["sort"], "newest")
        self.assertEqual(payload["reason"], "")
        self.assertEqual(payload["date"], "")
        self.assertEqual(
            payload["reasons"],
            [{"reason": "rate_limited", "count": 1}, {"reason": "upstream_error", "count": 1}],
        )
        self.assertEqual(
            set(payload["rows"][0]),
            {"id", "service", "endpoint", "success", "latency_ms", "created_at",
             "failure_reason", "upstream_status", "token_id", "key_id", "token_name"},
        )
        self.assertNotIn("tok-m", response.text, "raw token value must never be returned")

        oldest = (await self._get("/api/usage/logs?sort=oldest", headers)).json()
        self.assertEqual(oldest["sort"], "oldest")
        self.assertEqual(oldest["rows"][-1]["endpoint"], "/api/search", "oldest sorts ascending by id")

        failed_first = (await self._get("/api/usage/logs?sort=failed", headers)).json()
        self.assertEqual(failed_first["sort"], "failed")
        self.assertFalse(failed_first["rows"][0]["success"], "failed rows sort first")
        seen_success = False
        for row in failed_first["rows"]:
            if row["success"]:
                seen_success = True
            else:
                self.assertFalse(seen_success, "no failed row appears after a success row")

        clamped = (await self._get(
            "/api/usage/logs?hours=9999&page_size=999&page=0&service=all&result=failed&sort=slowest", headers
        )).json()
        self.assertEqual(clamped["hours"], 720)
        self.assertEqual(clamped["page_size"], 100)
        self.assertEqual(clamped["page"], 1)
        self.assertEqual(clamped["result"], "failed")
        self.assertEqual(clamped["sort"], "slowest")
        self.assertEqual([row["endpoint"] for row in clamped["rows"]], ["v2/search", "/api/search"])

        searched = (await self._get("/api/usage/logs?q=rate", headers)).json()
        self.assertEqual(searched["q"], "rate")
        self.assertEqual([row["endpoint"] for row in searched["rows"]], ["v2/search"])

        by_reason = (await self._get("/api/usage/logs?reason=upstream_error", headers)).json()
        self.assertEqual(by_reason["reason"], "upstream_error")
        self.assertEqual([row["endpoint"] for row in by_reason["rows"]], ["/api/search"])
        self.assertEqual(len(by_reason["reasons"]), 2, "reasons list stays scoped to hours/service/token/endpoint only")

        mysearch = (await self._get("/api/usage/logs?service=mysearch", headers)).json()
        self.assertEqual(mysearch["service"], "mysearch")
        self.assertEqual({row["endpoint"] for row in mysearch["rows"]}, {"search", "/api/search"})

        paged = (await self._get("/api/usage/logs?page_size=2&page=2", headers)).json()
        self.assertEqual(paged["pages"], 2)
        self.assertEqual(paged["page"], 2)
        self.assertEqual(len(paged["rows"]), 2)

        minimum = (await self._get("/api/usage/logs?hours=0", headers)).json()
        self.assertEqual(minimum["hours"], 1)

    async def test_date_filter_echoed_and_scoped(self) -> None:
        conn = server.db.get_conn()
        day = (datetime.now(timezone.utc) - timedelta(days=5)).date()
        date_str = day.strftime("%Y-%m-%d")
        next_day = day + timedelta(days=1)
        for endpoint, stamp in (
            ("in-day", day.strftime("%Y-%m-%d 08:00:00")),
            ("next-day", next_day.strftime("%Y-%m-%d 00:00:00")),
        ):
            conn.execute(
                "INSERT INTO usage_logs (service, token_id, endpoint, success, latency_ms, created_at, failure_reason, upstream_status)"
                " VALUES ('tavily', NULL, ?, 1, 100, ?, '', NULL)",
                (endpoint, stamp),
            )
        conn.commit()
        headers = {"X-Admin-Password": "admin-test"}
        payload = (await self._get(f"/api/usage/logs?date={date_str}&hours=1", headers)).json()
        self.assertEqual(payload["date"], date_str)
        self.assertEqual([row["endpoint"] for row in payload["rows"]], ["in-day"])
        bad = await self._get("/api/usage/logs?date=2026-13-40", headers)
        self.assertEqual(bad.status_code, 400)

    async def test_hour_filter_echoed_and_scoped(self) -> None:
        conn = server.db.get_conn()
        hour_dt = (datetime.now(timezone.utc) - timedelta(hours=4)).replace(minute=0, second=0, microsecond=0)
        hour_str = hour_dt.strftime("%Y-%m-%dT%H")
        for endpoint, stamp in (
            ("in-hour", hour_dt.strftime("%Y-%m-%d %H:30:00")),
            ("next-hour", (hour_dt + timedelta(hours=1)).strftime("%Y-%m-%d %H:00:00")),
        ):
            conn.execute(
                "INSERT INTO usage_logs (service, token_id, endpoint, success, latency_ms, created_at, failure_reason, upstream_status)"
                " VALUES ('tavily', NULL, ?, 1, 100, ?, '', NULL)",
                (endpoint, stamp),
            )
        conn.commit()
        headers = {"X-Admin-Password": "admin-test"}
        payload = (await self._get(f"/api/usage/logs?hour={hour_str}&hours=1", headers)).json()
        self.assertEqual(payload["hour"], hour_str)
        self.assertEqual([row["endpoint"] for row in payload["rows"]], ["in-hour"])
        bad = await self._get("/api/usage/logs?hour=2026-13-40T25", headers)
        self.assertEqual(bad.status_code, 400)

    async def test_date_to_filter_echoed_and_scoped(self) -> None:
        conn = server.db.get_conn()
        day = (datetime.now(timezone.utc) - timedelta(days=10)).date()
        date_from = day.strftime("%Y-%m-%d")
        date_to = (day + timedelta(days=2)).strftime("%Y-%m-%d")
        for endpoint, stamp in (
            ("start-day", day.strftime("%Y-%m-%d 00:00:00")),
            ("end-day", (day + timedelta(days=2)).strftime("%Y-%m-%d 23:59:59")),
            ("after-end", (day + timedelta(days=3)).strftime("%Y-%m-%d 00:00:00")),
        ):
            conn.execute(
                "INSERT INTO usage_logs (service, token_id, endpoint, success, latency_ms, created_at, failure_reason, upstream_status)"
                " VALUES ('tavily', NULL, ?, 1, 100, ?, '', NULL)",
                (endpoint, stamp),
            )
        conn.commit()
        headers = {"X-Admin-Password": "admin-test"}
        payload = (await self._get(f"/api/usage/logs?date={date_from}&date_to={date_to}&hours=1", headers)).json()
        self.assertEqual(payload["date_to"], date_to)
        self.assertEqual({row["endpoint"] for row in payload["rows"]}, {"start-day", "end-day"})
        bad_order = await self._get(f"/api/usage/logs?date={date_to}&date_to={date_from}", headers)
        self.assertEqual(bad_order.status_code, 400)
        bad_missing = await self._get(f"/api/usage/logs?date_to={date_to}", headers)
        self.assertEqual(bad_missing.status_code, 400)
        bad_format = await self._get(f"/api/usage/logs?date={date_from}&date_to=2026-13-40", headers)
        self.assertEqual(bad_format.status_code, 400)

    async def test_month_filter_echoed_and_scoped(self) -> None:
        conn = server.db.get_conn()
        month_start = (datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0) - timedelta(days=40)).replace(day=1)
        next_month = (month_start.replace(day=28) + timedelta(days=4)).replace(day=1)
        month_str = month_start.strftime("%Y-%m")
        for endpoint, stamp in (
            ("month-start", month_start.strftime("%Y-%m-%d %H:%M:%S")),
            ("next-month", next_month.strftime("%Y-%m-%d %H:%M:%S")),
        ):
            conn.execute(
                "INSERT INTO usage_logs (service, token_id, endpoint, success, latency_ms, created_at, failure_reason, upstream_status)"
                " VALUES ('tavily', NULL, ?, 1, 100, ?, '', NULL)",
                (endpoint, stamp),
            )
        conn.commit()
        headers = {"X-Admin-Password": "admin-test"}
        payload = (await self._get(f"/api/usage/logs?month={month_str}&hours=1", headers)).json()
        self.assertEqual(payload["month"], month_str)
        self.assertEqual([row["endpoint"] for row in payload["rows"]], ["month-start"])
        bad = await self._get("/api/usage/logs?month=2026-13", headers)
        self.assertEqual(bad.status_code, 400)

    async def test_min_ms_filter_echoed_and_scoped(self) -> None:
        conn = server.db.get_conn()
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        for endpoint, latency in (("fast", 120), ("slow", 2500)):
            conn.execute(
                "INSERT INTO usage_logs (service, token_id, endpoint, success, latency_ms, created_at, failure_reason, upstream_status)"
                " VALUES ('tavily', NULL, ?, 1, ?, ?, '', NULL)",
                (endpoint, latency, now),
            )
        conn.commit()
        headers = {"X-Admin-Password": "admin-test"}
        payload = (await self._get("/api/usage/logs?min_ms=1000", headers)).json()
        self.assertEqual(payload["min_ms"], 1000)
        self.assertEqual([row["endpoint"] for row in payload["rows"]], ["slow"])
        negative = await self._get("/api/usage/logs?min_ms=-1", headers)
        self.assertEqual(negative.status_code, 400)
        zero = (await self._get("/api/usage/logs?min_ms=0", headers)).json()
        self.assertEqual(zero["min_ms"], 0)
        self.assertEqual(zero["total"], 2)

    async def test_token_and_endpoint_filters_echoed(self) -> None:
        conn = server.db.get_conn()
        conn.execute("INSERT INTO tokens (service, token, name) VALUES ('tavily','tok-a','bot')")
        conn.commit()
        token_id = conn.execute("SELECT id FROM tokens WHERE name = 'bot'").fetchone()["id"]
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        for endpoint, tok in (("search", token_id), ("search", None), ("extract", token_id)):
            conn.execute(
                "INSERT INTO usage_logs (service, token_id, endpoint, success, latency_ms, created_at, failure_reason, upstream_status)"
                " VALUES ('tavily', ?, ?, 1, 100, ?, '', NULL)",
                (tok, endpoint, now),
            )
        conn.commit()
        headers = {"X-Admin-Password": "admin-test"}
        by_token = (await self._get(f"/api/usage/logs?token_id={token_id}", headers)).json()
        self.assertEqual(by_token["token_id"], token_id)
        self.assertEqual(by_token["total"], 2)
        self.assertEqual({row["endpoint"] for row in by_token["rows"]}, {"search", "extract"})
        by_endpoint = (await self._get("/api/usage/logs?endpoint=search", headers)).json()
        self.assertEqual(by_endpoint["endpoint"], "search")
        self.assertEqual(by_endpoint["total"], 2)
        combined = (await self._get(f"/api/usage/logs?token_id={token_id}&endpoint=extract", headers)).json()
        self.assertEqual(combined["total"], 1)
        default = (await self._get("/api/usage/logs", headers)).json()
        self.assertIsNone(default["token_id"])
        self.assertEqual(default["endpoint"], "")

    async def test_key_id_filter_echoed_and_scoped(self) -> None:
        conn = server.db.get_conn()
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        for endpoint, key_id in (("search", 11), ("search", 11), ("extract", 22)):
            conn.execute(
                "INSERT INTO usage_logs (service, token_id, api_key_id, endpoint, success, latency_ms, created_at, failure_reason, upstream_status)"
                " VALUES ('tavily', NULL, ?, ?, 1, 100, ?, '', NULL)",
                (key_id, endpoint, now),
            )
        conn.commit()
        headers = {"X-Admin-Password": "admin-test"}
        by_key = (await self._get("/api/usage/logs?key_id=11", headers)).json()
        self.assertEqual(by_key["key_id"], 11)
        self.assertEqual(by_key["total"], 2)
        self.assertEqual({row["endpoint"] for row in by_key["rows"]}, {"search"})
        default = (await self._get("/api/usage/logs", headers)).json()
        self.assertIsNone(default["key_id"])


if __name__ == "__main__":
    unittest.main()
