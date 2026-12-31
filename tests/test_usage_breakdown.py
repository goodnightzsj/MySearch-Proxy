"""总览「近 7 天调用构成」回归测试：DB 聚合 + 控制台渲染。"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[1]
PROXY_ROOT = REPO_ROOT / "proxy"
CONSOLE = PROXY_ROOT / "static/js/console.js"
CSS = PROXY_ROOT / "static/css/console.css"


def _load_database_module(module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, PROXY_ROOT / "database.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


class UsageBreakdownDbTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "proxy.db"
        self._env = patch.dict(os.environ, {"MYSEARCH_PROXY_DB_PATH": str(self.db_path)})
        self._env.start()
        self.db = _load_database_module("test_database_usage_breakdown_module")
        self.db.init_db()
        self.now = datetime.now(timezone.utc)

    def tearDown(self) -> None:
        self._env.stop()
        self._tmpdir.cleanup()

    def _log(self, service, success, when, endpoint="/x", latency=10, token_id=None, api_key_id=None):
        conn = self.db.get_conn()
        conn.execute(
            "INSERT INTO usage_logs (service, token_id, api_key_id, endpoint, success, latency_ms, created_at)"
            " VALUES (?,?,?,?,?,?,?)",
            (service, token_id, api_key_id, endpoint, success, latency, when.strftime("%Y-%m-%d %H:%M:%S")),
        )
        conn.commit()

    def test_buckets_social_mysearch_and_fixed_order(self) -> None:
        self._log("tavily", 1, self.now)
        self._log("tavily", 0, self.now)
        self._log("firecrawl", 1, self.now)
        self._log("exa", 0, self.now)
        self._log("mysearch", 1, self.now, endpoint="social/search")
        self._log("mysearch", 1, self.now, endpoint="social/search")
        self._log("mysearch", 1, self.now, endpoint="/x")
        self._log("tavily", 1, self.now - timedelta(days=8))  # 7 天窗口外，落在前 7 天窗口
        self._log("tavily", 1, self.now - timedelta(days=15))  # 两个窗口之外
        result = self.db.get_usage_breakdown(hours=168)
        self.assertEqual(result["hours"], 168)
        self.assertEqual(result["total"], 7)
        self.assertEqual(result["previous_total"], 1)
        self.assertEqual(result["items"], [
            {"service": "tavily", "success": 1, "failed": 1, "total": 2, "p50_ms": 10, "p95_ms": 10},
            {"service": "firecrawl", "success": 1, "failed": 0, "total": 1, "p50_ms": 10, "p95_ms": 10},
            {"service": "exa", "success": 0, "failed": 1, "total": 1, "p50_ms": 10, "p95_ms": 10},
            {"service": "social", "success": 2, "failed": 0, "total": 2, "p50_ms": 10, "p95_ms": 10},
            {"service": "mysearch", "success": 1, "failed": 0, "total": 1, "p50_ms": 10, "p95_ms": 10},
        ])

    def test_breakdown_p50_is_per_bucket_median(self) -> None:
        self._log("tavily", 1, self.now, latency=100)
        self._log("tavily", 1, self.now, latency=200)
        self._log("tavily", 0, self.now, latency=900)
        self._log("firecrawl", 1, self.now, latency=None)
        items = {item["service"]: item for item in self.db.get_usage_breakdown(hours=168)["items"]}
        self.assertEqual(items["tavily"]["p50_ms"], 200)
        self.assertEqual(items["tavily"]["p95_ms"], 900)
        self.assertIsNone(items["firecrawl"]["p50_ms"], "no latency data yields null p50")
        self.assertIsNone(items["firecrawl"]["p95_ms"], "no latency data yields null p95")

    def test_endpoint_breakdown_groups_top_n_and_other(self) -> None:
        self._log("tavily", 1, self.now, endpoint="search", latency=100)
        self._log("tavily", 1, self.now, endpoint="search", latency=200)
        self._log("tavily", 0, self.now, endpoint="search", latency=300)
        self._log("firecrawl", 1, self.now, endpoint="v2/search", latency=50)
        self._log("firecrawl", 1, self.now, endpoint="v2/search", latency=70)
        self._log("firecrawl", 1, self.now, endpoint="v2/scrape", latency=10)
        self._log("exa", 1, self.now, endpoint=None, latency=20)
        result = self.db.get_endpoint_breakdown(hours=168, limit=2)
        self.assertEqual(result["hours"], 168)
        self.assertEqual(result["total"], 7)
        self.assertEqual(result["previous_total"], 0)
        self.assertEqual(result["endpoint_count"], 4)
        self.assertEqual(result["items"], [
            {"endpoint": "search", "success": 2, "failed": 1, "total": 3, "p50_ms": 200, "p95_ms": 300, "other": False},
            {"endpoint": "v2/search", "success": 2, "failed": 0, "total": 2, "p50_ms": 50, "p95_ms": 70, "other": False},
            {"endpoint": "", "success": 2, "failed": 0, "total": 2, "p50_ms": None, "p95_ms": None, "other": True},
        ])
        full = self.db.get_endpoint_breakdown(hours=168, limit=10)
        self.assertEqual([item["endpoint"] for item in full["items"]], ["search", "v2/search", "", "v2/scrape"])
        self.assertTrue(all(not item["other"] for item in full["items"]))
        self.assertEqual(full["endpoint_count"], 4)
        self.assertEqual(full["total"], 7)

    def test_endpoint_breakdown_empty_window_and_clamp(self) -> None:
        empty = self.db.get_endpoint_breakdown(hours=168)
        self.assertEqual(empty, {"hours": 168, "total": 0, "previous_total": 0, "endpoint_count": 0, "items": []})
        self.assertEqual(self.db.get_endpoint_breakdown(hours=0)["hours"], 1)
        self.assertEqual(self.db.get_endpoint_breakdown(hours=999)["hours"], 720)
        self.assertEqual(self.db.get_endpoint_breakdown(hours=168, limit=999)["items"], [])
        self._log("tavily", 1, self.now - timedelta(days=8), endpoint="old", latency=10)
        self._log("tavily", 1, self.now - timedelta(days=15), endpoint="older", latency=10)
        self.assertEqual(self.db.get_endpoint_breakdown(hours=168)["total"], 0)
        self.assertEqual(self.db.get_endpoint_breakdown(hours=168)["previous_total"], 1)

    def test_token_breakdown_groups_named_unnamed_and_other(self) -> None:
        named = self.db.create_token("docker-mysearch", service="mysearch")
        unnamed = self.db.create_token("", service="mysearch")
        extra = self.db.create_token("nightly", service="firecrawl")
        self._log("tavily", 1, self.now, latency=100, token_id=named["id"])
        self._log("tavily", 1, self.now, latency=200, token_id=named["id"])
        self._log("tavily", 0, self.now, latency=300, token_id=named["id"])
        self._log("firecrawl", 1, self.now, latency=50, token_id=unnamed["id"])
        self._log("firecrawl", 1, self.now, latency=70, token_id=unnamed["id"])
        self._log("exa", 1, self.now, latency=20)  # token_id NULL -> 未归属
        self._log("exa", 1, self.now, latency=30, token_id=999)  # 已删除 token -> #999
        self._log("firecrawl", 1, self.now, latency=40, token_id=extra["id"])
        result = self.db.get_token_breakdown(hours=168, limit=2)
        self.assertEqual(result["hours"], 168)
        self.assertEqual(result["total"], 8)
        self.assertEqual(result["previous_total"], 0)
        self.assertEqual(result["token_count"], 5)
        self.assertEqual(result["items"], [
            {"token_id": named["id"], "token": "docker-mysearch", "service": "mysearch",
             "success": 2, "failed": 1, "total": 3, "p50_ms": 200, "p95_ms": 300, "other": False},
            {"token_id": unnamed["id"], "token": f"#{unnamed['id']}", "service": "mysearch",
             "success": 2, "failed": 0, "total": 2, "p50_ms": 50, "p95_ms": 70, "other": False},
            {"token_id": None, "token": "", "service": "",
             "success": 3, "failed": 0, "total": 3, "p50_ms": None, "p95_ms": None, "other": True},
        ])
        full = self.db.get_token_breakdown(hours=168, limit=10)
        self.assertEqual([item["token"] for item in full["items"]], [
            "docker-mysearch", f"#{unnamed['id']}", "nightly", "#999", "",
        ])
        self.assertTrue(all(not item["other"] for item in full["items"]))
        self.assertEqual(full["token_count"], 5)
        self.assertEqual(full["total"], 8)

    def test_token_breakdown_empty_window_and_clamp(self) -> None:
        empty = self.db.get_token_breakdown(hours=168)
        self.assertEqual(empty, {"hours": 168, "total": 0, "previous_total": 0, "token_count": 0, "items": []})
        self.assertEqual(self.db.get_token_breakdown(hours=0)["hours"], 1)
        self.assertEqual(self.db.get_token_breakdown(hours=999)["hours"], 720)
        self.assertEqual(self.db.get_token_breakdown(hours=168, limit=999)["items"], [])
        self._log("tavily", 1, self.now - timedelta(days=8), token_id=None)
        self.assertEqual(self.db.get_token_breakdown(hours=168)["total"], 0)
        self.assertEqual(self.db.get_token_breakdown(hours=168)["previous_total"], 1)

    def test_key_breakdown_groups_email_unnamed_and_other(self) -> None:
        named = self.db.add_key("fc-key-1", email="ops@example.com", service="firecrawl")
        unnamed = self.db.add_key("fc-key-2", email="", service="firecrawl")
        extra = self.db.add_key("fc-key-3", email="nightly@example.com", service="firecrawl")
        self._log("firecrawl", 1, self.now, latency=100, api_key_id=named["id"])
        self._log("firecrawl", 1, self.now, latency=200, api_key_id=named["id"])
        self._log("firecrawl", 0, self.now, latency=300, api_key_id=named["id"])
        self._log("firecrawl", 1, self.now, latency=50, api_key_id=unnamed["id"])
        self._log("firecrawl", 1, self.now, latency=70, api_key_id=unnamed["id"])
        self._log("exa", 1, self.now, latency=20)  # api_key_id NULL -> 未归属
        self._log("exa", 1, self.now, latency=30, api_key_id=999)  # 已删除 key -> #999
        self._log("firecrawl", 1, self.now, latency=40, api_key_id=extra["id"])
        result = self.db.get_key_breakdown(hours=168, limit=2)
        self.assertEqual(result["hours"], 168)
        self.assertEqual(result["total"], 8)
        self.assertEqual(result["previous_total"], 0)
        self.assertEqual(result["key_count"], 5)
        self.assertEqual(result["items"], [
            {"key_id": named["id"], "key": "ops@example.com", "service": "firecrawl",
             "success": 2, "failed": 1, "total": 3, "p50_ms": 200, "p95_ms": 300, "other": False},
            {"key_id": unnamed["id"], "key": f"#{unnamed['id']}", "service": "firecrawl",
             "success": 2, "failed": 0, "total": 2, "p50_ms": 50, "p95_ms": 70, "other": False},
            {"key_id": None, "key": "", "service": "",
             "success": 3, "failed": 0, "total": 3, "p50_ms": None, "p95_ms": None, "other": True},
        ])
        full = self.db.get_key_breakdown(hours=168, limit=10)
        self.assertEqual([item["key"] for item in full["items"]], [
            "ops@example.com", f"#{unnamed['id']}", "nightly@example.com", "#999", "",
        ])
        self.assertTrue(all(not item["other"] for item in full["items"]))
        self.assertEqual(full["key_count"], 5)
        self.assertEqual(full["total"], 8)

    def test_key_breakdown_empty_window_clamp_and_token_filter(self) -> None:
        empty = self.db.get_key_breakdown(hours=168)
        self.assertEqual(empty, {"hours": 168, "total": 0, "previous_total": 0, "key_count": 0, "items": []})
        self.assertEqual(self.db.get_key_breakdown(hours=0)["hours"], 1)
        self.assertEqual(self.db.get_key_breakdown(hours=999)["hours"], 720)
        self.assertEqual(self.db.get_key_breakdown(hours=168, limit=999)["items"], [])
        self._log("tavily", 1, self.now - timedelta(days=8))
        self.assertEqual(self.db.get_key_breakdown(hours=168)["total"], 0)
        self.assertEqual(self.db.get_key_breakdown(hours=168)["previous_total"], 1)
        mine = self.db.create_token("mcp", service="mysearch")
        other = self.db.create_token("tav", service="tavily")
        key_a = self.db.add_key("k-a", email="a@example.com", service="tavily")
        key_b = self.db.add_key("k-b", email="b@example.com", service="tavily")
        self._log("tavily", 1, self.now, token_id=mine["id"], api_key_id=key_a["id"])
        self._log("tavily", 1, self.now, token_id=mine["id"], api_key_id=key_a["id"])
        self._log("tavily", 1, self.now, token_id=other["id"], api_key_id=key_b["id"])
        scoped = self.db.get_key_breakdown(hours=168, token_ids=[mine["id"]])
        self.assertEqual(scoped["total"], 2)
        self.assertEqual(scoped["key_count"], 1)
        self.assertEqual([item["key_id"] for item in scoped["items"]], [key_a["id"]])
        self.assertEqual(self.db.get_key_breakdown(hours=168, token_ids=[]), {
            "hours": 168, "total": 0, "previous_total": 0, "key_count": 0, "items": [],
        })

    def test_breakdown_token_ids_filter(self) -> None:
        mine = self.db.create_token("mcp", service="mysearch")
        other = self.db.create_token("tav", service="tavily")
        self._log("tavily", 1, self.now, latency=100, token_id=mine["id"])
        self._log("mysearch", 1, self.now, endpoint="social/search", latency=50, token_id=mine["id"])
        self._log("mysearch", 1, self.now, endpoint="/api/search", latency=70, token_id=mine["id"])
        self._log("tavily", 1, self.now, latency=20, token_id=other["id"])
        self._log("tavily", 1, self.now - timedelta(days=8), token_id=mine["id"])
        self._log("tavily", 1, self.now - timedelta(days=8), token_id=other["id"])
        result = self.db.get_usage_breakdown(hours=168, token_ids=[mine["id"]])
        self.assertEqual(result["total"], 3)
        self.assertEqual(result["previous_total"], 1, "previous window uses the same token filter")
        self.assertEqual(result["items"], [
            {"service": "tavily", "success": 1, "failed": 0, "total": 1, "p50_ms": 100, "p95_ms": 100},
            {"service": "social", "success": 1, "failed": 0, "total": 1, "p50_ms": 50, "p95_ms": 50},
            {"service": "mysearch", "success": 1, "failed": 0, "total": 1, "p50_ms": 70, "p95_ms": 70},
        ])
        self.assertEqual(self.db.get_usage_breakdown(hours=168, token_ids=[]), {
            "hours": 168, "total": 0, "previous_total": 0, "items": [],
        })
        self.assertEqual(self.db.get_usage_breakdown(hours=0, token_ids=[])["hours"], 1)

    def test_endpoint_and_token_breakdown_token_ids_filter(self) -> None:
        mine = self.db.create_token("mcp", service="mysearch")
        other = self.db.create_token("tav", service="tavily")
        self._log("tavily", 1, self.now, endpoint="search", latency=100, token_id=mine["id"])
        self._log("tavily", 1, self.now, endpoint="search", latency=300, token_id=mine["id"])
        self._log("mysearch", 0, self.now, endpoint="social/search", latency=50, token_id=mine["id"])
        self._log("tavily", 1, self.now, endpoint="other", latency=20, token_id=other["id"])
        self._log("tavily", 1, self.now - timedelta(days=8), endpoint="search", token_id=mine["id"])
        self._log("tavily", 1, self.now - timedelta(days=8), endpoint="search", token_id=other["id"])
        endpoints = self.db.get_endpoint_breakdown(hours=168, token_ids=[mine["id"]])
        self.assertEqual(endpoints["total"], 3)
        self.assertEqual(endpoints["previous_total"], 1, "previous window uses the same token filter")
        self.assertEqual(endpoints["endpoint_count"], 2)
        self.assertEqual([item["endpoint"] for item in endpoints["items"]], ["search", "social/search"])
        self.assertEqual(endpoints["items"][0]["p50_ms"], 100)
        self.assertEqual(self.db.get_endpoint_breakdown(hours=168, token_ids=[]), {
            "hours": 168, "total": 0, "previous_total": 0, "endpoint_count": 0, "items": [],
        })
        tokens = self.db.get_token_breakdown(hours=168, token_ids=[mine["id"]])
        self.assertEqual(tokens["total"], 3)
        self.assertEqual(tokens["previous_total"], 1)
        self.assertEqual(tokens["token_count"], 1)
        self.assertEqual([item["token_id"] for item in tokens["items"]], [mine["id"]])
        self.assertEqual(tokens["items"][0]["p50_ms"], 100)
        self.assertEqual(self.db.get_token_breakdown(hours=168, token_ids=[]), {
            "hours": 168, "total": 0, "previous_total": 0, "token_count": 0, "items": [],
        })

    def test_unknown_services_follow_known_ones_by_volume(self) -> None:
        self._log("tavily", 1, self.now)
        self._log("legacy-b", 1, self.now)
        self._log("legacy-b", 1, self.now)
        self._log("legacy-a", 1, self.now)
        self._log("legacy-a", 1, self.now)
        self._log("legacy-a", 1, self.now)
        items = self.db.get_usage_breakdown(hours=168)["items"]
        self.assertEqual([item["service"] for item in items], ["tavily", "legacy-a", "legacy-b"])
        self.assertEqual([item["total"] for item in items], [1, 3, 2])

    def test_empty_and_hours_clamped(self) -> None:
        empty = self.db.get_usage_breakdown(hours=168)
        self.assertEqual(empty, {"hours": 168, "total": 0, "previous_total": 0, "items": []})
        self.assertEqual(self.db.get_usage_breakdown(hours=0)["hours"], 1)
        self.assertEqual(self.db.get_usage_breakdown(hours=999)["hours"], 720)
        self._log("tavily", 1, self.now - timedelta(hours=3))
        self.assertEqual(self.db.get_usage_breakdown(hours=1)["total"], 0)
        self.assertEqual(self.db.get_usage_breakdown(hours=24)["total"], 1)
        # 3 小时前的记录不在 hours=2 的当前窗口 [now-2h, now]，但落在紧邻的前 2 小时窗口
        two_hours = self.db.get_usage_breakdown(hours=2)
        self.assertEqual(two_hours["total"], 0)
        self.assertEqual(two_hours["previous_total"], 1)
        self.assertEqual(self.db.get_usage_breakdown(hours=24)["previous_total"], 0)


HARNESS = r"""
const assert = require('node:assert/strict');
const root = { innerHTML: '' };
const rootMy = { innerHTML: '' };
let pageContainers = { overview: true, mysearch: false };
const document = {
  getElementById: id => (id === 'breakdown-overview' ? (pageContainers.overview ? root : null)
    : (id === 'breakdown-mysearch' ? (pageContainers.mysearch ? rootMy : null) : null)),
};
const fmtNum = value => Number(value).toLocaleString('en-US');
const escapeHtml = value => String(value ?? '')
  .replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;').replaceAll("'", '&#39;');
const WORKSPACE_META = { tavily: {}, firecrawl: {}, exa: {}, social: {} };
const USAGE_MIX_META = {
  tavily: { label: 'Tavily', target: 'tavily' },
  firecrawl: { label: 'Firecrawl', target: 'firecrawl' },
  exa: { label: 'Exa', target: 'exa' },
  social: { label: 'Social / X', target: 'social' },
  mysearch: { label: 'MySearch', target: '' },
};
const USAGE_MIX_ORDER = ['tavily', 'firecrawl', 'exa', 'social', 'mysearch'];
const USAGE_MIX_MODE_KEY = 'mysearch_proxy_mix_mode';
let usageMixMode = 'service';
const USAGE_MIX_HOURS_KEY = 'mysearch_proxy_mix_hours';
const USAGE_MIX_HOURS_OPTIONS = [24, 168, 720];
let usageMixHours = 168;
let latestUsageMix = null;
let usageMixGeneration = 0;
let latestMySearch = {};
let latestMysearchMix = null;
let mysearchMixGeneration = 0;
const localStorage = {
  data: {},
  getItem(key) { return Object.prototype.hasOwnProperty.call(this.data, key) ? this.data[key] : null; },
  setItem(key, value) { this.data[key] = String(value); },
};
const apiCalls = [];
const apiPayloads = [];
async function api(method, path) {
  apiCalls.push([method, path]);
  if (!apiPayloads.length) throw new Error('no payload queued');
  const next = apiPayloads.shift();
  if (next instanceof Error) throw next;
  return next;
}
const toasts = [];
const showToast = (message, type = 'info') => { toasts.push([message, type]); };
"""

FUNCTIONS = (
    "formatUsageWindow", "renderUsageBreakdown", "renderUsageMixCard", "refreshUsageMix",
    "renderMysearchMixCard", "refreshMysearchMix", "setUsageMixHours", "setUsageMixMode",
    "renderMysearchBreakdown", "formatSuccessRate",
)


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleUsageBreakdownTests(unittest.TestCase):
    def run_console(self, scenario: str) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        functions = []
        for name in FUNCTIONS:
            match = re.search(rf"^(?:async )?function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            functions.append(source[start:end])
        script = HARNESS + "\n".join(functions) + "\n" + scenario
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_rows_sorted_by_volume_with_share_and_links(self) -> None:
        self.run_console(r"""
renderUsageBreakdown({
  hours: 168,
  total: 95,
  items: [
    {service: 'exa', success: 8, failed: 0, total: 8},
    {service: 'tavily', success: 70, failed: 2, total: 72},
    {service: 'firecrawl', success: 15, failed: 0, total: 15},
  ],
});
const html = root.innerHTML;
assert.ok(html.includes('近 7 天调用构成'));
assert.ok(html.includes('近 7 天共 <b>95</b> 次'));
assert.ok(html.includes('有调用工作台 <b>3</b>'));
assert.ok(html.includes('成功率 <b>98%</b>'));
const tavilyAt = html.indexOf('data-service="tavily"');
const firecrawlAt = html.indexOf('data-service="firecrawl"');
const exaAt = html.indexOf('data-service="exa"');
assert.ok(tavilyAt > 0 && tavilyAt < firecrawlAt && firecrawlAt < exaAt, 'sorted by total desc');
assert.ok(html.includes('style="width: 76%"'));
assert.ok(html.includes('style="width: 16%"'));
assert.ok(html.includes('style="width: 8%"'));
assert.ok(html.includes('<b>72</b> 次 · 76%'));
assert.ok(html.includes('成功 70 · 失败 2 · 成功率 97%'));
assert.ok(html.includes('class="usage-mix-row is-link" onclick="setActiveService(\'tavily\')"'));
assert.ok(html.includes('title="打开 Tavily 工作台"'));
assert.ok(html.includes('class="usage-mix-row is-link" onclick="setActiveService(\'exa\')"'));
assert.ok(!html.includes('NaN') && !html.includes('undefined'));
""")

    def test_unknown_and_mysearch_rows_are_not_links(self) -> None:
        self.run_console(r"""
renderUsageBreakdown({
  hours: 168,
  items: [
    {service: 'mysearch', success: 3, failed: 0, total: 3},
    {service: 'legacy<svg>', success: 1, failed: 0, total: 1},
    {service: 'social', success: 2, failed: 1, total: 3},
  ],
});
const html = root.innerHTML;
assert.ok(html.includes('MySearch'));
assert.ok(html.includes('Social / X'));
assert.ok(html.includes('class="usage-mix-row is-link" onclick="setActiveService(\'social\')"'));
assert.ok(html.includes('class="usage-mix-row">'));
assert.ok(html.includes('<i class="usage-mix-dot" data-service="mysearch" aria-hidden="true"></i>MySearch'));
assert.ok(!html.includes("setActiveService('mysearch')"));
assert.ok(!html.includes("setActiveService('legacy"));
assert.ok(html.includes('legacy&lt;svg&gt;'));
assert.ok(!html.includes('legacy<svg>'));
assert.ok(html.includes('style="width: 43%"') || html.includes('style="width: 42%"'));
assert.equal((html.match(/is-link/g) || []).length, 1);
""")

    def test_min_width_zero_share_filter_and_empty_state(self) -> None:
        self.run_console(r"""
renderUsageBreakdown({
  hours: 168,
  items: [
    {service: 'tavily', success: 999, failed: 0, total: 999},
    {service: 'exa', success: 1, failed: 0, total: 1},
    {service: 'firecrawl', success: 0, failed: 0, total: 0},
  ],
});
const html = root.innerHTML;
assert.ok(html.includes('style="width: 1%"'), 'tiny nonzero share keeps a 1% floor');
assert.ok(html.includes('style="width: 100%"'));
assert.ok(!html.includes('data-service="firecrawl"'), 'zero buckets are dropped');
assert.ok(html.includes('有调用工作台 <b>2</b>'));

renderUsageBreakdown({hours: 168, total: 0, items: []});
assert.ok(root.innerHTML.includes('近 7 天暂无调用记录'));
assert.ok(!root.innerHTML.includes('usage-mix-row'));
assert.ok(root.innerHTML.includes('Usage Mix'));

renderUsageBreakdown(null);
assert.ok(root.innerHTML.includes('近 7 天暂无调用记录'));
""")

    def test_mix_rows_show_p50_only_when_positive(self) -> None:
        self.run_console(r"""
renderUsageBreakdown({hours: 168, items: [
  {service: 'tavily', success: 2, failed: 0, total: 2, p50_ms: 1174, p95_ms: 2400},
  {service: 'exa', success: 0, failed: 1, total: 1, p50_ms: 0, p95_ms: 0},
  {service: 'firecrawl', success: 1, failed: 0, total: 1, p95_ms: null},
]});
const html = root.innerHTML;
assert.ok(html.includes('成功 2 · 失败 0 · p50 1,174 ms · p95 2,400 ms · 成功率 100%'));
assert.ok(html.includes('成功 0 · 失败 1 · 成功率 0%</span>'), 'zero p50/p95 is omitted');
assert.ok(html.includes('成功 1 · 失败 0 · 成功率 100%</span>'), 'missing p50/p95 is omitted');
assert.ok(!html.includes('p50 0 ms') && !html.includes('p95 0 ms') && !html.includes('NaN') && !html.includes('undefined'));
""")

    def test_endpoint_mode_rows_and_toggle(self) -> None:
        self.run_console(r"""
const servicePayload = {hours: 168, previous_total: 0, items: [
  {service: 'tavily', success: 5, failed: 1, total: 6, p50_ms: 120},
]};
const endpointPayload = {hours: 168, previous_total: 0, endpoint_count: 3, items: [
  {endpoint: 'search', success: 4, failed: 0, total: 4, p50_ms: 110, p95_ms: 260, other: false},
  {endpoint: 'key_pool_empty', success: 0, failed: 1, total: 1, p50_ms: null, p95_ms: null, other: false},
  {endpoint: '', success: 1, failed: 0, total: 1, p50_ms: 50, p95_ms: null, other: true},
]};
let latestOverview = {breakdown: servicePayload, breakdown_endpoints: endpointPayload};
usageMixMode = 'service';
renderUsageBreakdown(servicePayload, endpointPayload);
assert.ok(root.innerHTML.includes('按服务') && root.innerHTML.includes('按端点'));
assert.ok(root.innerHTML.includes('aria-pressed="true" onclick="setUsageMixMode(\'service\')"'));
assert.ok(root.innerHTML.includes('有调用工作台 <b>1</b>'));
assert.ok(!root.innerHTML.includes('key_pool_empty'));

setUsageMixMode('endpoint');
assert.equal(usageMixMode, 'endpoint');
assert.equal(localStorage.getItem('mysearch_proxy_mix_mode'), 'endpoint');
const html = root.innerHTML;
assert.ok(html.includes('按请求端点汇总本地 usage_logs'));
assert.ok(html.includes('有调用端点 <b>3</b>'));
assert.ok(html.includes('aria-pressed="true" onclick="setUsageMixMode(\'endpoint\')"'));
assert.ok(html.includes('class="usage-mix-name usage-mix-name-endpoint" title="search">search</span>'));
assert.ok(html.includes('title="key_pool_empty">key_pool_empty</span>'));
assert.ok(html.includes('title="其他">其他</span>'));
assert.ok(html.includes('usage-mix-list is-endpoint'));
assert.ok(html.includes('onclick="openUsageLogs({ service: \'all\', endpoint: &quot;search&quot; })"'), 'endpoint row opens usage logs');
assert.equal((html.match(/usage-mix-row is-link/g) || []).length, 2, 'only named endpoint rows are clickable');
assert.ok(html.includes('<div class="usage-mix-row">'), 'other row stays a plain div');
assert.ok(!html.includes('endpoint: &quot;&quot;'), 'empty endpoint row is not clickable');
assert.ok(html.includes('成功 4 · 失败 0 · p50 110 ms · p95 260 ms'));
assert.ok(html.includes('成功 0 · 失败 1 · 成功率 0%</span>'), 'null p50 omitted');
assert.ok(html.includes('成功 1 · 失败 0 · p50 50 ms'));
assert.ok(!html.includes("setActiveService("), 'endpoint rows are not workspace links');
assert.ok(html.indexOf('title="其他"') > html.indexOf('title="search"'), 'other row sorts last');
assert.ok(!html.includes('NaN') && !html.includes('undefined'));

setUsageMixMode('nope');
assert.equal(usageMixMode, 'endpoint', 'invalid mode ignored');
setUsageMixMode('service');
assert.ok(root.innerHTML.includes('有调用工作台 <b>1</b>'));
assert.ok(localStorage.getItem('mysearch_proxy_mix_mode') === 'service');
""")

    def test_token_mode_rows_and_summary(self) -> None:
        self.run_console(r"""
const servicePayload = {hours: 168, previous_total: 0, items: [
  {service: 'tavily', success: 5, failed: 1, total: 6, p50_ms: 120},
]};
const tokenPayload = {hours: 168, previous_total: 0, token_count: 3, items: [
  {token_id: 1, token: 'docker-mysearch', service: 'mysearch', success: 5, failed: 1, total: 6, p50_ms: 120, other: false},
  {token_id: null, token: '', service: '', success: 1, failed: 0, total: 1, p50_ms: null, other: false},
  {token_id: null, token: '', service: '', success: 2, failed: 0, total: 2, p50_ms: null, other: true},
]};
let latestOverview = {breakdown: servicePayload, breakdown_endpoints: {}, breakdown_tokens: tokenPayload};
usageMixMode = 'service';
setUsageMixMode('token');
const html = root.innerHTML;
assert.ok(html.includes('按调用 Token 汇总本地 usage_logs'));
assert.ok(html.includes('有调用 Token <b>3</b>'));
assert.ok(html.includes('aria-pressed="true" onclick="setUsageMixMode(\'token\')"'));
assert.ok(html.includes('usage-mix-list is-token'));
assert.ok(html.includes('onclick="openUsageLogs({ service: \'all\', tokenId: 1 })"'), 'token row opens usage logs');
assert.equal((html.match(/usage-mix-row is-link/g) || []).length, 1, 'only bound token rows are clickable');
assert.ok(html.includes('<div class="usage-mix-row">'), 'unbound token rows stay plain divs');
assert.ok(!html.includes('tokenId: null'), 'unbound token row is not clickable');
const names = [...html.matchAll(/class="usage-mix-name usage-mix-name-token" title="(.*?)">(.*?)<\/span>/g)].map(m => [m[1], m[2]]);
assert.deepEqual(names, [
  ['docker-mysearch · mysearch', 'docker-mysearch'],
  ['未归属 Token', '未归属 Token'],
  ['其他', '其他'],
]);
assert.ok(html.includes('成功 5 · 失败 1 · p50 120 ms · 成功率 83%'));
assert.ok(!html.includes("setActiveService("), 'token rows are not workspace links');
assert.ok(!html.includes('NaN') && !html.includes('undefined'));
""")

    def test_initializer_restores_saved_mix_mode(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        match = re.search(r"let usageMixMode = \(\(\) => \{.*?\}\)\(\);", source, re.DOTALL)
        self.assertIsNotNone(match)
        script = f"""
const assert = require('node:assert/strict');
const build = getItem => new Function('localStorage', 'USAGE_MIX_MODE_KEY', {json.dumps(match.group(0))} + '\\nreturn usageMixMode;')(
  {{ getItem }}, 'mysearch_proxy_mix_mode');
assert.equal(build(() => 'token'), 'token');
assert.equal(build(() => 'key'), 'key');
assert.equal(build(() => 'endpoint'), 'endpoint');
assert.equal(build(() => 'service'), 'service');
assert.equal(build(() => 'bogus'), 'service');
assert.equal(build(() => null), 'service');
assert.equal(build(() => {{ throw new Error('denied'); }}), 'service');
"""
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_key_mode_rows_and_links(self) -> None:
        self.run_console(r"""
const servicePayload = {hours: 168, previous_total: 0, items: [
  {service: 'firecrawl', success: 5, failed: 1, total: 6, p50_ms: 120},
]};
const keyPayload = {hours: 168, previous_total: 0, key_count: 4, items: [
  {key_id: 4, key: 'ops@example.com', service: 'firecrawl', success: 4, failed: 0, total: 4, p50_ms: 110, p95_ms: 260, other: false},
  {key_id: 7, key: '#7', service: 'firecrawl', success: 0, failed: 1, total: 1, p50_ms: null, p95_ms: null, other: false},
  {key_id: null, key: '', service: '', success: 2, failed: 0, total: 2, p50_ms: null, p95_ms: null, other: false},
  {key_id: null, key: '', service: '', success: 1, failed: 0, total: 1, p50_ms: null, p95_ms: null, other: true},
]};
latestOverview = {breakdown: servicePayload, breakdown_endpoints: {}, breakdown_tokens: {}, breakdown_keys: keyPayload};
usageMixMode = 'service';
setUsageMixMode('key');
const html = root.innerHTML;
assert.ok(html.includes('按 API Key 汇总本地 usage_logs'));
assert.ok(html.includes('有调用 Key <b>4</b>'));
assert.ok(html.includes('usage-mix-list is-key'));
assert.ok(html.includes('aria-pressed="true" onclick="setUsageMixMode(\'key\')"'));
assert.ok(html.includes('onclick="openUsageLogs({ service: \'all\', keyId: 4 })"'), 'key row opens usage logs');
assert.ok(html.includes('title="在调用日志中查看该 Key"'));
assert.ok(html.includes('title="ops@example.com · firecrawl"'));
assert.ok(html.includes('未归属 Key'));
assert.equal((html.match(/usage-mix-row is-link/g) || []).length, 2, 'only bound key rows are clickable');
assert.ok(html.includes('成功 4 · 失败 0 · p50 110 ms · p95 260 ms · 成功率 100%'));
assert.ok(!html.includes('NaN') && !html.includes('undefined'));
setUsageMixMode('bogus');
assert.equal(usageMixMode, 'key', 'unsupported mode ignored');
setUsageMixMode('service');
assert.ok(root.innerHTML.includes('按上游服务汇总本地 usage_logs'));
""")

    def test_previous_period_delta(self) -> None:
        self.run_console(r"""
const items = [{service: 'tavily', success: 95, failed: 0, total: 95}];
renderUsageBreakdown({hours: 168, total: 95, previous_total: 80, items});
assert.ok(root.innerHTML.includes('较前 7 天 <b>↑ 19%</b>'));
assert.ok(root.innerHTML.includes('title="前 7 天共 80 次"'));
assert.ok(root.innerHTML.indexOf('近 7 天共 <b>95</b> 次') < root.innerHTML.indexOf('较前 7 天'));

renderUsageBreakdown({hours: 168, total: 95, previous_total: 95, items});
assert.ok(root.innerHTML.includes('较前 7 天 <b>→ 持平</b>'));

renderUsageBreakdown({hours: 168, total: 95, previous_total: 120, items});
assert.ok(root.innerHTML.includes('较前 7 天 <b>↓ 21%</b>'));

renderUsageBreakdown({hours: 168, total: 95, previous_total: 0, items});
assert.ok(!root.innerHTML.includes('较前'));
renderUsageBreakdown({hours: 168, total: 95, items});
assert.ok(!root.innerHTML.includes('较前'));
assert.ok(!root.innerHTML.includes('NaN') && !root.innerHTML.includes('undefined'));
""")

    def test_mysearch_breakdown_card(self) -> None:
        self.run_console(r"""
pageContainers = { overview: false, mysearch: true };
renderMysearchBreakdown({hours: 168, total: 3, previous_total: 4, items: [
  {service: 'tavily', success: 1, failed: 0, total: 1, p50_ms: 120, p95_ms: 380},
  {service: 'mysearch', success: 0, failed: 1, total: 1, p50_ms: 0, p95_ms: 0},
  {service: 'firecrawl', success: 1, failed: 0, total: 1, p50_ms: null, p95_ms: null},
]});
const html = rootMy.innerHTML;
assert.ok(html.includes('近 7 天上游分布'));
assert.ok(html.includes('近 7 天共 <b>3</b> 次'));
assert.ok(html.includes('较前 7 天 <b>↓ 25%</b>'));
assert.ok(html.includes('有调用上游 <b>3</b>'));
assert.ok(html.includes('成功率 <b>67%</b>'));
const names = [...html.matchAll(/<span class="usage-mix-name"><i class="usage-mix-dot" data-service="(.*?)" aria-hidden="true"><\/i>(.*?)<\/span>/g)].map(m => [m[1], m[2]]);
assert.deepEqual(names, [['tavily', 'Tavily'], ['firecrawl', 'Firecrawl'], ['mysearch', 'MySearch']]);
assert.ok(html.includes('成功 1 · 失败 0 · p50 120 ms · p95 380 ms · 成功率 100%'));
assert.ok(!html.includes('p50 0 ms') && !html.includes('p95 0 ms'));
assert.ok(!html.includes('setActiveService('), 'mysearch rows are not workspace links');
assert.ok(!html.includes('NaN') && !html.includes('undefined'));

renderMysearchBreakdown({hours: 168, items: []});
assert.ok(rootMy.innerHTML.includes('近 7 天上游分布'));
assert.ok(rootMy.innerHTML.includes('近 7 天暂无调用记录。'));
assert.ok(!rootMy.innerHTML.includes('有调用上游'));

renderMysearchBreakdown(undefined);
assert.ok(rootMy.innerHTML.includes('近 7 天暂无调用记录。'));
""")

    def test_mix_hours_switch_fetches_and_rerenders(self) -> None:
        self.run_console(r"""
const servicePayload = {hours: 168, total: 5, previous_total: 0, items: [{service: 'tavily', success: 5, failed: 0, total: 5}]};
let latestOverview = {breakdown: servicePayload, breakdown_endpoints: {hours: 168, items: []}, breakdown_tokens: {hours: 168, items: []}};
(async () => {
renderUsageMixCard();
assert.ok(root.innerHTML.includes('近 7 天调用构成'));
assert.ok(root.innerHTML.includes('aria-pressed="true" onclick="setUsageMixHours(168)"'));
assert.ok(root.innerHTML.includes('onclick="setUsageMixHours(24)"') && root.innerHTML.includes('onclick="setUsageMixHours(720)"'));
assert.ok(root.innerHTML.includes('>24 小时</button>') && root.innerHTML.includes('>7 天</button>') && root.innerHTML.includes('>30 天</button>'));
assert.ok(root.innerHTML.includes('与下方最近调用使用同一时间窗口。'));
assert.ok(root.innerHTML.includes('class="usage-mix-controls"'));

apiPayloads.push({hours: 720, breakdown: {hours: 720, total: 40, previous_total: 0, items: [{service: 'firecrawl', success: 40, failed: 0, total: 40}]},
  breakdown_endpoints: {hours: 720, previous_total: 0, endpoint_count: 1, items: [{endpoint: 'search', success: 40, failed: 0, total: 40, p50_ms: 100, p95_ms: 200, other: false}]},
  breakdown_tokens: {hours: 720, items: []}});
setUsageMixHours(720);
await new Promise(resolve => setTimeout(resolve, 0));
assert.equal(usageMixHours, 720);
assert.equal(localStorage.getItem('mysearch_proxy_mix_hours'), '720');
assert.deepEqual(apiCalls, [['GET', '/api/usage/mix?hours=720']]);
assert.ok(root.innerHTML.includes('近 30 天调用构成'));
assert.ok(root.innerHTML.includes('近 30 天共 <b>40</b> 次'));
assert.ok(root.innerHTML.includes('aria-pressed="true" onclick="setUsageMixHours(720)"'));
assert.ok(root.innerHTML.includes('下方最近调用固定展示近 7 天。'));

setUsageMixMode('endpoint');
assert.ok(root.innerHTML.includes('近 30 天调用构成'), 'mode switch keeps the selected window');
assert.ok(root.innerHTML.includes('usage-mix-list is-endpoint'));

const callsBefore = apiCalls.length;
setUsageMixHours(168);
assert.equal(apiCalls.length, callsBefore, '7-day window reuses overview payload');
assert.ok(root.innerHTML.includes('近 7 天调用构成'));
assert.equal(latestUsageMix, null);

setUsageMixHours(168);
setUsageMixHours(48);
assert.equal(usageMixHours, 168, 'duplicate or unsupported values are ignored');
assert.equal(apiCalls.length, callsBefore);

apiPayloads.push({hours: 24, breakdown: {hours: 24, total: 0, items: []}, breakdown_endpoints: {hours: 24, items: []}, breakdown_tokens: {hours: 24, items: []}});
setUsageMixHours(24);
await new Promise(resolve => setTimeout(resolve, 0));
assert.ok(root.innerHTML.includes('近 1 天暂无调用记录'));
assert.ok(root.innerHTML.includes('onclick="setUsageMixHours(168)"'), 'empty state still offers the range switch');

apiPayloads.push(new Error('boom'));
setUsageMixHours(720);
await new Promise(resolve => setTimeout(resolve, 0));
assert.deepEqual(toasts[toasts.length - 1], ['读取调用构成失败，请重试。', 'error']);
assert.ok(root.innerHTML.includes('近 1 天暂无调用记录'), 'failed fetch keeps the previous card');
})().catch(error => { console.error(error); process.exitCode = 1; });
""")

    def test_mysearch_mix_hours_switch_uses_scoped_endpoint(self) -> None:
        self.run_console(r"""
pageContainers = { overview: false, mysearch: true };
const servicePayload = {hours: 168, total: 3, previous_total: 0, items: [{service: 'tavily', success: 3, failed: 0, total: 3}]};
latestMySearch = {breakdown: servicePayload};
(async () => {
renderMysearchMixCard();
assert.ok(rootMy.innerHTML.includes('近 7 天上游分布'));
assert.ok(rootMy.innerHTML.includes('aria-pressed="true" onclick="setUsageMixHours(168)"'));
assert.ok(rootMy.innerHTML.includes('onclick="setUsageMixHours(720)"'));
assert.ok(rootMy.innerHTML.includes('与下方最近调用使用同一时间窗口。'));

apiPayloads.push({hours: 720, breakdown: {hours: 720, total: 12, previous_total: 0, items: [{service: 'tavily', success: 12, failed: 0, total: 12}]},
  breakdown_endpoints: {hours: 720, items: []}, breakdown_tokens: {hours: 720, items: []}});
setUsageMixHours(720);
await new Promise(resolve => setTimeout(resolve, 0));
assert.equal(usageMixHours, 720);
assert.deepEqual(apiCalls, [['GET', '/api/usage/mix?hours=720&scope=mysearch']], 'mysearch page only fetches the scoped mix');
assert.ok(rootMy.innerHTML.includes('近 30 天上游分布'));
assert.ok(rootMy.innerHTML.includes('近 30 天共 <b>12</b> 次'));
assert.ok(rootMy.innerHTML.includes('下方最近调用固定展示近 7 天。'));

const callsBefore = apiCalls.length;
setUsageMixHours(168);
assert.equal(apiCalls.length, callsBefore, '7-day window reuses the mysearch payload');
assert.ok(rootMy.innerHTML.includes('近 7 天上游分布'));
assert.equal(latestMysearchMix, null);

apiPayloads.push(new Error('boom'));
setUsageMixHours(24);
await new Promise(resolve => setTimeout(resolve, 0));
assert.deepEqual(toasts[toasts.length - 1], ['读取上游分布失败，请重试。', 'error']);
})().catch(error => { console.error(error); process.exitCode = 1; });
""")

    def test_markup_and_styles_present(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertIn('<div id="breakdown-overview" class="usage-mix-shell"></div>', source)
        self.assertIn('<div id="breakdown-mysearch" class="usage-mix-shell"></div>', source)
        self.assertIn("renderUsageBreakdown(latestOverview?.breakdown, latestOverview?.breakdown_endpoints, latestOverview?.breakdown_tokens, latestOverview?.breakdown_keys);", source)
        self.assertIn("refreshUsageMix();", source, "overview refresh routes the mix card through the hours-aware loader")
        self.assertIn("refreshMysearchMix();", source, "mysearch refresh routes the upstream mix card through the hours-aware loader")
        self.assertIn("renderMysearchBreakdown(latestMySearch?.breakdown);", source)
        css = CSS.read_text(encoding="utf-8")
        for token in (
            ".usage-mix-card {",
            ".usage-mix-toolbar {",
            ".usage-mix-controls {",
            ".usage-mix-track {",
            ".usage-mix-fill {",
            ".usage-mix-name-endpoint,\n.usage-mix-name-token,\n.usage-mix-name-key {",
            ".usage-mix-dot[data-service=\"tavily\"]",
            ".usage-mix-dot[data-service=\"social\"]",
            "grid-template-areas: \"name track value detail go\";",
        ):
            self.assertIn(token, css)
        media_start = css.index("@media (max-width: 720px) {")
        depth = 0
        for index in range(media_start, len(css)):
            if css[index] == "{":
                depth += 1
            elif css[index] == "}":
                depth -= 1
                if depth == 0:
                    media_720 = css[media_start:index + 1]
                    break
        else:
            raise AssertionError("unbalanced 720 media block")
        self.assertIn(".usage-mix-row {", media_720)
        self.assertIn('"name value"', media_720)
        self.assertIn('"track track"', media_720)


if __name__ == "__main__":
    unittest.main()
