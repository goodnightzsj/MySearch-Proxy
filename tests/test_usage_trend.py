"""Proxy 每日用量趋势查询的回归测试。"""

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


class UsageTrendTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "proxy.db"
        self._env = patch.dict(os.environ, {"MYSEARCH_PROXY_DB_PATH": str(self.db_path)})
        self._env.start()
        self.db = _load_database_module("test_database_usage_trend_module")
        self.db.init_db()
        self.now = datetime.now(timezone.utc)

    def tearDown(self) -> None:
        self._env.stop()
        self._tmpdir.cleanup()

    def _seed(self):
        conn = self.db.get_conn()
        conn.execute("INSERT INTO tokens (service, token, name) VALUES ('tavily','tok-a','A')")
        conn.execute("INSERT INTO tokens (service, token, name) VALUES ('mysearch','tok-b','B')")
        conn.commit()
        ids = [row["id"] for row in conn.execute("SELECT id FROM tokens ORDER BY id")]

        def log(token_id, success, when, service="tavily"):
            conn.execute(
                "INSERT INTO usage_logs (service, token_id, endpoint, success, latency_ms, created_at)"
                " VALUES (?,?,?,?,?,?)",
                (service, token_id, "/x", success, 10, when.strftime("%Y-%m-%d %H:%M:%S")),
            )

        log(ids[0], 1, self.now)
        log(ids[0], 1, self.now)
        log(ids[0], 0, self.now)
        log(ids[0], 1, self.now - timedelta(days=3))
        log(ids[0], 0, self.now - timedelta(days=3))
        log(ids[0], 1, self.now - timedelta(days=20))  # 窗口外
        log(ids[1], 1, self.now, service="mysearch")
        log(ids[1], 1, self.now, service="firecrawl")
        conn.commit()
        return ids

    def test_trend_is_zero_filled_ascending_and_ends_today(self) -> None:
        self._seed()
        trend = self.db.get_usage_trend(days=14, service="tavily")
        self.assertEqual(len(trend), 14)
        dates = [item["date"] for item in trend]
        self.assertEqual(dates, sorted(dates))
        self.assertEqual(dates[-1], self.now.strftime("%Y-%m-%d"))
        self.assertEqual(dates[0], (self.now - timedelta(days=13)).strftime("%Y-%m-%d"))
        self.assertEqual(trend[-1], {"date": dates[-1], "success": 2, "failed": 1, "total": 3})
        three_days_ago = (self.now - timedelta(days=3)).strftime("%Y-%m-%d")
        self.assertEqual(trend[dates.index(three_days_ago)]["total"], 2)
        self.assertEqual(sum(item["total"] for item in trend), 5)  # 窗口外那条不计入
        self.assertEqual(sum(item["total"] for item in trend[:-1]), 2)
        for item in trend:
            self.assertEqual(item["total"], item["success"] + item["failed"])

    def test_service_filter_and_mysearch_semantics(self) -> None:
        self._seed()
        firecrawl = self.db.get_usage_trend(days=14, service="firecrawl")
        self.assertEqual(sum(item["total"] for item in firecrawl), 1)
        # mysearch 与 get_usage_stats 一致：不按 service 过滤，统计窗口内全部记录
        mysearch = self.db.get_usage_trend(days=14, service="mysearch")
        self.assertEqual(sum(item["total"] for item in mysearch), 7)

    def test_token_ids_filter_and_empty_list_returns_zeros(self) -> None:
        ids = self._seed()
        by_token = self.db.get_usage_trend(days=14, token_ids=[ids[1]])
        self.assertEqual(sum(item["total"] for item in by_token), 2)
        empty = self.db.get_usage_trend(days=14, token_ids=[])
        self.assertEqual(len(empty), 14)
        self.assertTrue(all(item["total"] == 0 for item in empty))

    def test_exact_service_filter_for_social_trend(self) -> None:
        self._seed()
        # exact_service=True 严格按 service 过滤：只统计 service='mysearch' 的记录（Social 趋势用）。
        exact = self.db.get_usage_trend(days=14, service="mysearch", exact_service=True)
        self.assertEqual(sum(item["total"] for item in exact), 1)
        self.assertEqual(exact[-1]["success"], 1)
        tavily_exact = self.db.get_usage_trend(days=14, service="tavily", exact_service=True)
        self.assertEqual(sum(item["total"] for item in tavily_exact), 5)
        with self.assertRaises(ValueError):
            self.db.get_usage_trend(days=14, service="nope", exact_service=True)

    def test_endpoint_filter_narrows_trend(self) -> None:
        conn = self.db.get_conn()
        now = self.now.strftime("%Y-%m-%d %H:%M:%S")
        for service, endpoint in (("mysearch", "social/search"), ("mysearch", "/api/search"), ("tavily", "search")):
            conn.execute(
                "INSERT INTO usage_logs (service, token_id, endpoint, success, latency_ms, created_at)"
                " VALUES (?, NULL, ?, 1, 10, ?)",
                (service, endpoint, now),
            )
        conn.commit()
        social = self.db.get_usage_trend(
            days=14, service="mysearch", exact_service=True, endpoint="social/search",
        )
        self.assertEqual(sum(item["total"] for item in social), 1)
        self.assertEqual(social[-1]["success"], 1)
        mysearch_only = self.db.get_usage_trend(days=14, service="mysearch", exact_service=True)
        self.assertEqual(sum(item["total"] for item in mysearch_only), 2)

    def test_days_are_clamped(self) -> None:
        self.assertEqual(len(self.db.get_usage_trend(days=0)), 1)
        self.assertEqual(len(self.db.get_usage_trend(days=500)), 90)


class UsageHourlyTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "proxy.db"
        self._env = patch.dict(os.environ, {"MYSEARCH_PROXY_DB_PATH": str(self.db_path)})
        self._env.start()
        self.db = _load_database_module("test_database_usage_hourly_module")
        self.db.init_db()
        self.now = datetime.now(timezone.utc)

    def tearDown(self) -> None:
        self._env.stop()
        self._tmpdir.cleanup()

    def _log(self, conn, service, success, when, token_id=None, endpoint="/x"):
        conn.execute(
            "INSERT INTO usage_logs (service, token_id, endpoint, success, latency_ms, created_at)"
            " VALUES (?,?,?,?,?,?)",
            (service, token_id, endpoint, success, 10, when.strftime("%Y-%m-%d %H:%M:%S")),
        )

    def test_hourly_is_zero_filled_ascending_and_ends_current_hour(self) -> None:
        conn = self.db.get_conn()
        current = self.now.replace(minute=0, second=0, microsecond=0)
        self._log(conn, "tavily", 1, self.now)
        self._log(conn, "tavily", 1, self.now)
        self._log(conn, "tavily", 0, self.now)
        self._log(conn, "tavily", 1, current - timedelta(hours=2))
        self._log(conn, "tavily", 0, current - timedelta(hours=2) + timedelta(minutes=5))
        self._log(conn, "tavily", 1, current - timedelta(hours=23) + timedelta(minutes=1))  # 窗口内最早一小时
        self._log(conn, "tavily", 1, current - timedelta(hours=24))  # 窗口外（早于起始小时）
        conn.commit()
        hourly = self.db.get_usage_hourly(hours=24, service="tavily")
        self.assertEqual(len(hourly), 24)
        hours = [item["hour"] for item in hourly]
        self.assertEqual(hours, sorted(hours))
        self.assertEqual(hours[-1], current.strftime("%Y-%m-%dT%H:00Z"))
        self.assertEqual(hours[0], (current - timedelta(hours=23)).strftime("%Y-%m-%dT%H:00Z"))
        self.assertEqual(hourly[-1], {"hour": hours[-1], "success": 2, "failed": 1, "total": 3})
        two_hours_ago = (current - timedelta(hours=2)).strftime("%Y-%m-%dT%H:00Z")
        self.assertEqual(
            hourly[hours.index(two_hours_ago)],
            {"hour": two_hours_ago, "success": 1, "failed": 1, "total": 2},
        )
        self.assertEqual(hourly[0]["total"], 1)
        self.assertEqual(sum(item["total"] for item in hourly), 6)  # 窗口外那条不计入
        for item in hourly:
            self.assertEqual(item["total"], item["success"] + item["failed"])

    def test_hourly_filters_match_trend_semantics(self) -> None:
        conn = self.db.get_conn()
        conn.execute("INSERT INTO tokens (service, token, name) VALUES ('tavily','tok-a','A')")
        conn.execute("INSERT INTO tokens (service, token, name) VALUES ('mysearch','tok-b','B')")
        conn.commit()
        ids = [row["id"] for row in conn.execute("SELECT id FROM tokens ORDER BY id")]
        self._log(conn, "tavily", 1, self.now, token_id=ids[0], endpoint="search")
        self._log(conn, "firecrawl", 1, self.now, token_id=ids[0], endpoint="search")
        self._log(conn, "mysearch", 1, self.now, token_id=ids[1], endpoint="social/search")
        self._log(conn, "mysearch", 1, self.now, token_id=ids[1], endpoint="/api/search")
        conn.commit()
        self.assertEqual(sum(i["total"] for i in self.db.get_usage_hourly(hours=24, service="tavily")), 1)
        # mysearch 与 get_usage_trend 一致：不按 service 过滤，统计窗口内全部记录
        self.assertEqual(sum(i["total"] for i in self.db.get_usage_hourly(hours=24, service="mysearch")), 4)
        social = self.db.get_usage_hourly(hours=24, service="mysearch", exact_service=True, endpoint="social/search")
        self.assertEqual(sum(i["total"] for i in social), 1)
        self.assertEqual(social[-1]["success"], 1)
        by_token = self.db.get_usage_hourly(hours=24, token_ids=[ids[1]])
        self.assertEqual(sum(i["total"] for i in by_token), 2)
        empty = self.db.get_usage_hourly(hours=24, token_ids=[])
        self.assertEqual(len(empty), 24)
        self.assertTrue(all(i["total"] == 0 for i in empty))
        with self.assertRaises(ValueError):
            self.db.get_usage_hourly(hours=24, service="nope", exact_service=True)

    def test_hours_are_clamped(self) -> None:
        self.assertEqual(len(self.db.get_usage_hourly(hours=0)), 1)
        self.assertEqual(len(self.db.get_usage_hourly(hours=500)), 168)

    def test_hourly_supports_48_hour_window(self) -> None:
        conn = self.db.get_conn()
        current = self.now.replace(minute=0, second=0, microsecond=0)
        self._log(conn, "tavily", 1, self.now)
        self._log(conn, "tavily", 1, current - timedelta(hours=30))
        self._log(conn, "tavily", 1, current - timedelta(hours=48))
        conn.commit()
        hourly = self.db.get_usage_hourly(hours=48, service="tavily")
        self.assertEqual(len(hourly), 48)
        self.assertEqual(hourly[0]["hour"], (current - timedelta(hours=47)).strftime("%Y-%m-%dT%H:00Z"))
        self.assertEqual(sum(item["total"] for item in hourly), 2)  # 48 小时前那条在窗口外
        thirty = (current - timedelta(hours=30)).strftime("%Y-%m-%dT%H:00Z")
        self.assertEqual(hourly[[item["hour"] for item in hourly].index(thirty)]["total"], 1)


class UsageHeatmapTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "proxy.db"
        self._env = patch.dict(os.environ, {"MYSEARCH_PROXY_DB_PATH": str(self.db_path)})
        self._env.start()
        self.db = _load_database_module("test_database_usage_heatmap_module")
        self.db.init_db()
        self.now = datetime.now(timezone.utc)

    def tearDown(self) -> None:
        self._env.stop()
        self._tmpdir.cleanup()

    def _log(self, conn, service, success, when, token_id=None, endpoint="/x"):
        conn.execute(
            "INSERT INTO usage_logs (service, token_id, endpoint, success, latency_ms, created_at)"
            " VALUES (?,?,?,?,?,?)",
            (service, token_id, endpoint, success, 10, when.strftime("%Y-%m-%d %H:%M:%S")),
        )

    def test_heatmap_is_zero_filled_168_cells_with_weekday_hour_mapping(self) -> None:
        conn = self.db.get_conn()
        recent = self.now - timedelta(hours=2)
        in_window = self.now - timedelta(days=27)
        out_window = self.now - timedelta(days=29)
        self._log(conn, "tavily", 1, recent)
        self._log(conn, "tavily", 0, recent)
        self._log(conn, "tavily", 1, in_window)
        self._log(conn, "tavily", 1, out_window)
        conn.commit()
        heatmap = self.db.get_usage_heatmap(days=28, service="tavily")
        self.assertEqual(len(heatmap), 168)
        self.assertEqual([item["weekday"] * 24 + item["hour"] for item in heatmap], list(range(168)))
        recent_slot = heatmap[recent.weekday() * 24 + recent.hour]
        self.assertEqual(recent_slot, {
            "weekday": recent.weekday(), "hour": recent.hour, "success": 1, "failed": 1, "total": 2,
        })
        self.assertEqual(heatmap[in_window.weekday() * 24 + in_window.hour]["total"], 1)
        self.assertEqual(sum(item["total"] for item in heatmap), 3)  # 29 天前那条在窗口外
        for item in heatmap:
            self.assertEqual(item["total"], item["success"] + item["failed"])

    def test_heatmap_filters_match_trend_semantics(self) -> None:
        conn = self.db.get_conn()
        conn.execute("INSERT INTO tokens (service, token, name) VALUES ('tavily','tok-a','A')")
        conn.execute("INSERT INTO tokens (service, token, name) VALUES ('mysearch','tok-b','B')")
        conn.commit()
        ids = [row["id"] for row in conn.execute("SELECT id FROM tokens ORDER BY id")]
        self._log(conn, "tavily", 1, self.now, token_id=ids[0], endpoint="search")
        self._log(conn, "firecrawl", 1, self.now, token_id=ids[0], endpoint="search")
        self._log(conn, "mysearch", 1, self.now, token_id=ids[1], endpoint="social/search")
        self._log(conn, "mysearch", 1, self.now, token_id=ids[1], endpoint="/api/search")
        conn.commit()
        self.assertEqual(sum(i["total"] for i in self.db.get_usage_heatmap(days=28, service="tavily")), 1)
        # mysearch 与 get_usage_trend 一致：不按 service 过滤，统计窗口内全部记录
        self.assertEqual(sum(i["total"] for i in self.db.get_usage_heatmap(days=28, service="mysearch")), 4)
        social = self.db.get_usage_heatmap(days=28, service="mysearch", exact_service=True, endpoint="social/search")
        self.assertEqual(sum(i["total"] for i in social), 1)
        by_token = self.db.get_usage_heatmap(days=28, token_ids=[ids[1]])
        self.assertEqual(sum(i["total"] for i in by_token), 2)
        empty = self.db.get_usage_heatmap(days=28, token_ids=[])
        self.assertEqual(len(empty), 168)
        self.assertTrue(all(i["total"] == 0 for i in empty))
        with self.assertRaises(ValueError):
            self.db.get_usage_heatmap(days=28, service="nope", exact_service=True)

    def test_days_are_clamped(self) -> None:
        self.assertEqual(len(self.db.get_usage_heatmap(days=0)), 168)
        self.assertEqual(len(self.db.get_usage_heatmap(days=500)), 168)


if __name__ == "__main__":
    unittest.main()
