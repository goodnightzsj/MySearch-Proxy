from __future__ import annotations

import asyncio
import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch


ROOT = Path(__file__).resolve().parents[1]
PROXY_ROOT = ROOT / "proxy"
if str(PROXY_ROOT) not in sys.path:
    sys.path.insert(0, str(PROXY_ROOT))

import forwarding  # noqa: E402
import runtime  # noqa: E402
import social_admin  # noqa: E402
import social_config  # noqa: E402
import social_payloads  # noqa: E402
import tavily_upstream  # noqa: E402
import usage_payloads  # noqa: E402

spec = importlib.util.spec_from_file_location("proxy_module_boundary_test_server", PROXY_ROOT / "server.py")
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)


class _Response:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload
        self.headers = {"content-type": "application/json"}
        self.text = ""

    def json(self):
        return self._payload


def _summary_config():
    return {
        "upstream_base_url": "http://127.0.0.1:8787/api/tavily",
        "upstream_api_key": "th-demo-token",
        "upstream_admin_base_url": "",
        "upstream_admin_headers": "",
        "upstream_admin_cookie": "",
    }


class ProxyModuleBoundaryTests(unittest.TestCase):
    def test_app_routes_have_no_duplicate_method_path_pairs(self):
        from starlette.routing import Route

        seen = set()
        duplicates = []
        for route in server.app.routes:
            if not isinstance(route, Route):
                continue
            for method in route.methods or ():
                key = (method, route.path)
                if key in seen:
                    duplicates.append(key)
                seen.add(key)
        self.assertEqual(duplicates, [])
        self.assertEqual(sum(1 for route in server.app.routes if isinstance(route, Route) and route.path == "/api/search"), 1)

    def test_server_reexports_moved_helpers_by_identity(self):
        self.assertIs(server.parse_usage_number, runtime.parse_usage_number)
        self.assertIs(server.normalize_usage_payload, usage_payloads.normalize_usage_payload)
        self.assertIs(server.normalize_social_search_response, social_payloads.normalize_social_search_response)
        self.assertIs(server.build_forward_headers, forwarding.build_forward_headers)
        self.assertIs(server.get_runtime_tavily_config, tavily_upstream.get_runtime_tavily_config)
        self.assertIs(server.get_runtime_social_config, social_config.get_runtime_social_config)
        self.assertIs(server.build_candidate_social_config, social_config.build_candidate_social_config)
        self.assertIs(server._clear_social_admin_session, social_admin._clear_social_admin_session)

    def test_tavily_upstream_summary_uses_the_injected_client(self):
        class FakeClient:
            def __init__(self):
                self.urls = []

            async def get(self, url, headers=None):
                self.urls.append(url)
                return _Response(200, {"active_keys": 2, "exhausted_keys": 1, "quarantined_keys": 0, "total_quota_remaining": 120})

        client = FakeClient()
        result = asyncio.run(tavily_upstream.fetch_tavily_upstream_summary(_summary_config(), client))
        self.assertTrue(result["available"])
        self.assertEqual(result["total_keys"], 3)
        self.assertEqual(result["total_quota_remaining"], 120)
        self.assertEqual(client.urls, ["http://127.0.0.1:8787/api/summary"])

    def test_server_wrapper_reads_the_current_http_client(self):
        class FakeClient:
            def __init__(self):
                self.urls = []

            async def get(self, url, headers=None):
                self.urls.append(url)
                return _Response(200, {"active_keys": 1})

        fake = FakeClient()
        with patch.object(server, "http_client", fake):
            result = asyncio.run(server.fetch_tavily_upstream_summary(_summary_config()))
        self.assertTrue(result["available"])
        self.assertEqual(fake.urls, ["http://127.0.0.1:8787/api/summary"])

    def test_social_admin_uses_the_injected_client(self):
        class FakeClient:
            def __init__(self):
                self.calls = []

            async def get(self, url, headers=None):
                self.calls.append((url, headers))
                return _Response(200, {"app": {"api_key": "k"}})

        client = FakeClient()
        config = {"admin_app_key": "admin-key", "admin_base_url": "http://admin.test"}
        payload = asyncio.run(social_admin.fetch_social_admin_json(config, "/admin/api/config", client))
        self.assertEqual(payload, {"app": {"api_key": "k"}})
        self.assertEqual(
            client.calls,
            [("http://admin.test/admin/api/config", {"Authorization": "Bearer admin-key"})],
        )

    def test_social_state_wrapper_reads_the_current_http_client(self):
        class FakeClient:
            def __init__(self):
                self.urls = []

            async def get(self, url, headers=None):
                self.urls.append(url)
                if url.endswith("/admin/api/config"):
                    return _Response(200, {"app": {"api_key": "upstream-key"}})
                return _Response(200, {"tokens": {"ssoBasic": [{"token": "client-token", "status": "active", "quota": 5}]}})

        fake = FakeClient()
        config = {
            "mode": "upstream",
            "mode_source": "configured",
            "local_base_url": "",
            "local_responses_path": "/responses",
            "local_api_key": "",
            "upstream_base_url": "http://upstream/v1",
            "upstream_responses_path": "/responses",
            "upstream_api_key": "",
            "admin_base_url": "http://admin.test",
            "admin_verify_path": "/v1/admin/verify",
            "admin_config_path": "/admin/api/config",
            "admin_tokens_path": "/admin/api/tokens",
            "admin_username": "",
            "admin_password": "",
            "admin_app_key": "admin-key",
            "gateway_token": "",
            "model": "grok-test",
            "fallback_model": "grok-fallback",
            "fallback_min_results": 3,
            "cache_ttl_seconds": 60,
        }
        with patch.object(server, "http_client", fake):
            state = asyncio.run(server.resolve_social_gateway_state_for_config(config))
        self.assertTrue(state["admin_connected"])
        self.assertEqual(state["resolved_upstream_api_key"], "upstream-key")
        self.assertIn("http://admin.test/admin/api/config", fake.urls)
        self.assertIn("http://admin.test/admin/api/tokens", fake.urls)

    def test_candidate_social_config_derives_admin_base_from_upstream(self):
        base = {
            "mode": "upstream",
            "mode_source": "configured",
            "local_base_url": "https://api.x.ai/v1",
            "local_responses_path": "/responses",
            "local_api_key": "",
            "upstream_base_url": "https://gateway.example/v1",
            "upstream_responses_path": "/responses",
            "upstream_api_key": "",
            "admin_base_url": "",
            "admin_verify_path": "/v1/admin/verify",
            "admin_config_path": "/admin/api/config",
            "admin_tokens_path": "/admin/api/tokens",
            "admin_app_key": "",
            "admin_username": "",
            "admin_password": "",
            "gateway_token": "",
            "model": "grok-test",
            "fallback_model": "grok-fallback",
            "fallback_min_results": 3,
            "cache_ttl_seconds": 60,
        }
        with patch.object(social_config, "get_runtime_social_config", return_value=dict(base)):
            bare = social_config.build_candidate_social_config(
                {"upstream_base_url": "https://gateway.example", "admin_base_url": ""}
            )
            versioned = social_config.build_candidate_social_config(
                {"upstream_base_url": "https://gateway.example/v1", "admin_base_url": ""}
            )
        self.assertEqual(bare["admin_base_url"], "https://gateway.example")
        self.assertEqual(versioned["admin_base_url"], "https://gateway.example")

    def test_social_model_fetch_wrapper_reads_the_current_http_client(self):
        class FakeClient:
            def __init__(self):
                self.calls = []

            async def get(self, url, headers=None, timeout=None):
                self.calls.append((url, headers, timeout))
                return _Response(200, {"data": [{"id": "grok-live"}]})

        fake = FakeClient()
        with patch.object(server, "http_client", fake):
            payload = asyncio.run(server.fetch_social_upstream_json("http://upstream", "/v1/models", "key"))
        self.assertEqual(payload, {"data": [{"id": "grok-live"}]})
        self.assertEqual(fake.calls[0][0], "http://upstream/v1/models")
        self.assertEqual(fake.calls[0][1], {"Authorization": "Bearer key"})

    def test_collect_candidates_uses_patchable_upstream_fetch(self):
        with patch.object(
            server,
            "fetch_social_upstream_json",
            AsyncMock(return_value={"data": [{"id": "grok-live"}]}),
        ), patch.object(
            server,
            "fetch_social_admin_v3_json",
            AsyncMock(return_value={"items": [], "total": 0, "pageSize": 100}),
        ):
            candidates, warnings = asyncio.run(
                server.collect_social_model_candidates({}, "http://upstream", "key", "token")
            )
        self.assertEqual(candidates, ["grok-live"])
        self.assertEqual(warnings, [])

    def test_runtime_usage_helpers_treat_missing_as_unknown(self):
        self.assertIsNone(runtime.parse_usage_number(None))
        self.assertEqual(runtime.parse_usage_number("12"), 12)
        self.assertIsNone(runtime.compute_remaining(None, 3))
        self.assertEqual(runtime.compute_remaining(10, 4), 6)
        self.assertTrue(runtime.is_usage_sync_stale({"usage_synced_at": None}))

    def test_forwarding_headers_drop_inbound_credentials(self):
        class Request:
            headers = {"Authorization": "Bearer secret", "X-Api-Key": "k", "Cookie": "c", "X-Trace": "1"}

        self.assertEqual(
            forwarding.build_forward_headers(Request(), "real-key"),
            {"X-Trace": "1", "Authorization": "Bearer real-key"},
        )

    def test_usage_payload_normalization_keeps_unknown_paygo_unknown(self):
        normalized = usage_payloads.normalize_usage_payload(
            "tavily",
            {"key": {"usage": 5, "limit": 10}, "account": {"plan_usage": 10, "plan_limit": 10}},
        )
        self.assertEqual(normalized["key_remaining"], 5)
        self.assertIsNone(normalized["account_remaining"])


if __name__ == "__main__":
    unittest.main()
