"""Tavily upstream / gateway adapters for the proxy control plane.

Pure URL and admin-header helpers plus the live probe and summary readers.
The HTTP client is an explicit parameter (``client``) so the caller keeps a
single patchable transport (``server.http_client``) and this module stays free
of global mutable state.
"""
from __future__ import annotations

import json
import logging
import os
from urllib.parse import urlparse, urlunparse

from fastapi import HTTPException

import diagnostics
from runtime import (
    _normalize_path,
    diagnostic_http,
    get_setting_text,
    parse_usage_number,
)

logger = logging.getLogger(__name__)

TAVILY_API_BASE = "https://api.tavily.com"
TAVILY_SEARCH_PATH = "/search"
TAVILY_EXTRACT_PATH = "/extract"
TAVILY_UPSTREAM_ADMIN_BASE_URL = os.environ.get("TAVILY_UPSTREAM_ADMIN_BASE_URL", "").strip().rstrip("/")
TAVILY_UPSTREAM_ADMIN_HEADERS = os.environ.get("TAVILY_UPSTREAM_ADMIN_HEADERS", "").strip()
TAVILY_UPSTREAM_ADMIN_COOKIE = os.environ.get("TAVILY_UPSTREAM_ADMIN_COOKIE", "").strip()


def _derive_tavily_admin_base_url(upstream_base_url):
    normalized_base = str(upstream_base_url or "").strip().rstrip("/")
    if not normalized_base:
        return ""
    parsed = urlparse(normalized_base)
    base_path = parsed.path.rstrip("/")
    if base_path.endswith("/api/tavily"):
        next_path = base_path[: -len("/api/tavily")]
    else:
        next_path = base_path
    return urlunparse((parsed.scheme, parsed.netloc, next_path, "", "", "")).rstrip("/")


def _is_hikari_access_token(value):
    return str(value or "").strip().startswith("th-")


def _build_tavily_upstream_url(base_url, path, api_key=""):
    normalized_base = str(base_url or TAVILY_API_BASE).strip().rstrip("/") or TAVILY_API_BASE
    normalized_path = _normalize_path(path, TAVILY_SEARCH_PATH)
    parsed = urlparse(normalized_base)
    base_path = parsed.path.rstrip("/")

    if normalized_path == "/api/tavily" or normalized_path.startswith("/api/tavily/"):
        return f"{normalized_base}{normalized_path}"

    if _is_hikari_access_token(api_key) and not base_path.endswith("/api/tavily"):
        return f"{normalized_base}/api/tavily{normalized_path}"

    return f"{normalized_base}{normalized_path}"


def _build_tavily_hikari_gateway_url(base_url, path):
    normalized_base = str(base_url or TAVILY_API_BASE).strip().rstrip("/") or TAVILY_API_BASE
    normalized_path = _normalize_path(path, TAVILY_SEARCH_PATH)
    parsed = urlparse(normalized_base)
    base_path = parsed.path.rstrip("/")
    if base_path.endswith("/api/tavily"):
        return f"{normalized_base}{normalized_path}"
    return f"{normalized_base}/api/tavily{normalized_path}"


def _should_retry_tavily_hikari_compat(response, current_url, effective_mode):
    if effective_mode != "upstream":
        return False
    if getattr(response, "status_code", None) != 404:
        return False
    current_path = urlparse(str(current_url or "")).path
    return "/api/tavily/" not in current_path and not current_path.endswith("/api/tavily")


async def post_tavily_with_gateway_fallback(*, base_url, path, api_key, payload, effective_mode, client):
    request_target = _build_tavily_upstream_url(base_url, path, api_key)
    operation = diagnostics.operation_for_path(path, "POST")
    response = await diagnostic_http("tavily", operation, client.post, request_target, json=payload)
    if _should_retry_tavily_hikari_compat(response, request_target, effective_mode):
        retry_target = _build_tavily_hikari_gateway_url(base_url, path)
        retry_response = await diagnostic_http("tavily", operation, client.post, retry_target, json=payload)
        return retry_response, retry_target, True
    return response, request_target, False


def _build_tavily_hikari_public_url(base_url, target_path):
    normalized_base = str(base_url or "").strip().rstrip("/")
    if not normalized_base:
        return ""
    parsed = urlparse(normalized_base)
    base_path = parsed.path.rstrip("/")
    if base_path.endswith("/api/tavily"):
        next_path = f"{base_path[:-len('/api/tavily')]}{target_path}" or target_path
    elif not base_path:
        next_path = target_path
    else:
        next_path = f"{base_path}{target_path}"
    return urlunparse((parsed.scheme, parsed.netloc, next_path, "", "", ""))


def _looks_like_tavily_hikari_gateway(config):
    base_url = str((config or {}).get("upstream_base_url") or "").strip()
    api_key = str((config or {}).get("upstream_api_key") or "").strip()
    base_path = urlparse(base_url).path.rstrip("/")
    return _is_hikari_access_token(api_key) or base_path.endswith("/api/tavily")


def parse_admin_header_mapping(value):
    if not value:
        return {}
    if isinstance(value, dict):
        return {
            str(key).strip(): str(item).strip()
            for key, item in value.items()
            if str(key).strip() and str(item).strip()
        }

    text = str(value or "").strip()
    if not text:
        return {}

    try:
        parsed = json.loads(text)
    except Exception:
        parsed = None

    if isinstance(parsed, dict):
        return {
            str(key).strip(): str(item).strip()
            for key, item in parsed.items()
            if str(key).strip() and str(item).strip()
        }

    headers = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if ":" in line:
            key, item = line.split(":", 1)
        elif "=" in line:
            key, item = line.split("=", 1)
        else:
            continue
        key = str(key).strip()
        item = str(item).strip()
        if key and item:
            headers[key] = item
    return headers


def summarize_admin_header_mapping(value):
    headers = parse_admin_header_mapping(value)
    if not headers:
        return ""
    names = list(headers.keys())
    preview = ", ".join(names[:2])
    if len(names) > 2:
        preview = f"{preview}…"
    return f"已配置 {len(names)} 个 header（{preview}）"


def unwrap_tavily_api_keys_payload(payload):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key_name in ("items", "data", "keys", "result"):
            candidate = payload.get(key_name)
            if isinstance(candidate, list):
                return candidate
    return []


def build_tavily_admin_headers(config):
    headers = parse_admin_header_mapping((config or {}).get("upstream_admin_headers"))
    cookie_value = str((config or {}).get("upstream_admin_cookie") or "").strip()
    if cookie_value and not any(str(name).lower() == "cookie" for name in headers):
        headers["Cookie"] = cookie_value
    return headers


def build_tavily_admin_keys_summary(payload):
    api_keys = unwrap_tavily_api_keys_payload(payload)
    summary = {
        "total_keys": 0,
        "active_keys": 0,
        "exhausted_keys": 0,
        "quarantined_keys": 0,
        "total_requests": 0,
        "success_count": 0,
        "error_count": 0,
        "quota_exhausted_count": 0,
        "total_quota_limit": 0,
        "total_quota_remaining": 0,
    }
    if not api_keys:
        return summary

    for item in api_keys:
        if not isinstance(item, dict):
            continue
        summary["total_keys"] += 1
        status = str(item.get("status") or "").strip().lower()
        quarantine = item.get("quarantine")
        if quarantine or status == "quarantined":
            summary["quarantined_keys"] += 1
        elif status in {"exhausted", "quota_exhausted", "limited"}:
            summary["exhausted_keys"] += 1
        elif status not in {"disabled", "deleted", "inactive", "revoked"}:
            summary["active_keys"] += 1

        summary["total_requests"] += max(0, parse_usage_number(item.get("total_requests")) or 0)
        summary["success_count"] += max(0, parse_usage_number(item.get("success_count")) or 0)
        summary["error_count"] += max(0, parse_usage_number(item.get("error_count")) or 0)
        summary["quota_exhausted_count"] += max(0, parse_usage_number(item.get("quota_exhausted_count")) or 0)
        summary["total_quota_limit"] += max(0, parse_usage_number(item.get("quota_limit")) or 0)
        summary["total_quota_remaining"] += max(0, parse_usage_number(item.get("quota_remaining")) or 0)

    return summary


async def fetch_tavily_upstream_summary(config, client):
    request_target = _build_tavily_hikari_public_url(config.get("upstream_base_url"), "/api/summary")
    explicit_admin_base = str(config.get("upstream_admin_base_url") or "").strip().rstrip("/")
    admin_base_url = explicit_admin_base or _derive_tavily_admin_base_url(config.get("upstream_base_url"))
    admin_request_target = _build_tavily_hikari_public_url(admin_base_url, "/api/keys") if admin_base_url else ""
    admin_headers = build_tavily_admin_headers(config)
    admin_attempted = bool(admin_request_target and (explicit_admin_base or admin_headers))
    payload = {
        "available": False,
        "detail": "",
        "request_target": request_target,
        "summary_source": "unavailable",
        "source_label": "未读取到上游摘要",
        "capability_level": "unavailable",
        "key_detail_supported": False,
        "admin_configured": bool(
            str(config.get("upstream_admin_base_url") or "").strip()
            or str(config.get("upstream_admin_headers") or "").strip()
            or str(config.get("upstream_admin_cookie") or "").strip()
        ),
        "admin_connected": False,
        "admin_request_target": admin_request_target,
        "admin_detail": "",
        "total_keys": 0,
        "active_keys": 0,
        "exhausted_keys": 0,
        "quarantined_keys": 0,
        "total_requests": 0,
        "success_count": 0,
        "error_count": 0,
        "quota_exhausted_count": 0,
        "total_quota_limit": 0,
        "total_quota_remaining": 0,
        "last_activity": None,
    }
    if not _looks_like_tavily_hikari_gateway(config) and not str(config.get("upstream_admin_base_url") or "").strip():
        payload["detail"] = "当前上游未显式暴露 Tavily Hikari 公共摘要接口。"
        return payload
    if not request_target:
        payload["detail"] = "当前上游地址为空，无法读取上游摘要。"
        return payload
    public_data = {}
    try:
        response = await client.get(request_target)
        data = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
        if response.status_code >= 400:
            detail = ""
            if isinstance(data, dict):
                detail = data.get("detail") or data.get("message") or ""
            payload["detail"] = detail or response.text.strip()[:200] or f"HTTP {response.status_code}"
        elif not isinstance(data, dict):
            payload["detail"] = "上游摘要返回了非 JSON 响应。"
        else:
            public_data = data
            active_keys = parse_usage_number(data.get("active_keys")) or 0
            exhausted_keys = parse_usage_number(data.get("exhausted_keys")) or 0
            quarantined_keys = parse_usage_number(data.get("quarantined_keys")) or 0
            payload.update(
                {
                    "available": True,
                    "detail": "已读取上游 Tavily Hikari 公共摘要。",
                    "summary_source": "hikari_public_summary",
                    "source_label": "Hikari 公共摘要",
                    "capability_level": "public_summary",
                    "total_keys": active_keys + exhausted_keys + quarantined_keys,
                    "active_keys": active_keys,
                    "exhausted_keys": exhausted_keys,
                    "quarantined_keys": quarantined_keys,
                    "total_requests": parse_usage_number(data.get("total_requests")) or 0,
                    "success_count": parse_usage_number(data.get("success_count")) or 0,
                    "error_count": parse_usage_number(data.get("error_count")) or 0,
                    "quota_exhausted_count": parse_usage_number(data.get("quota_exhausted_count")) or 0,
                    "total_quota_limit": parse_usage_number(data.get("total_quota_limit")) or 0,
                    "total_quota_remaining": parse_usage_number(data.get("total_quota_remaining")) or 0,
                    "last_activity": data.get("last_activity"),
                }
            )
    except Exception as exc:
        payload["detail"] = f"{type(exc).__name__}: upstream summary request failed"

    if admin_attempted:
        try:
            admin_response = await client.get(admin_request_target, headers=admin_headers)
            admin_data = (
                admin_response.json()
                if admin_response.headers.get("content-type", "").startswith("application/json")
                else {}
            )
            if admin_response.status_code >= 400:
                admin_detail = ""
                if isinstance(admin_data, dict):
                    admin_detail = admin_data.get("detail") or admin_data.get("message") or ""
                payload["admin_detail"] = admin_detail or admin_response.text.strip()[:200] or f"HTTP {admin_response.status_code}"
            else:
                admin_summary = build_tavily_admin_keys_summary(admin_data)
                payload.update(
                    {
                        "available": True,
                        "detail": "已读取上游 Tavily Hikari 管理 API。",
                        "summary_source": "hikari_admin_keys",
                        "source_label": "Hikari 管理 API",
                        "capability_level": "admin_keys",
                        "key_detail_supported": True,
                        "admin_connected": True,
                        "admin_detail": "已通过 /api/keys 聚合上游 Key 与额度。",
                        "total_keys": admin_summary["total_keys"],
                        "active_keys": admin_summary["active_keys"],
                        "exhausted_keys": admin_summary["exhausted_keys"],
                        "quarantined_keys": admin_summary["quarantined_keys"],
                        "total_requests": admin_summary["total_requests"],
                        "success_count": admin_summary["success_count"],
                        "error_count": admin_summary["error_count"],
                        "quota_exhausted_count": admin_summary["quota_exhausted_count"],
                        "total_quota_limit": admin_summary["total_quota_limit"],
                        "total_quota_remaining": admin_summary["total_quota_remaining"],
                        "last_activity": payload.get("last_activity") or public_data.get("last_activity"),
                    }
                )
        except Exception as exc:
            payload["admin_detail"] = f"{type(exc).__name__}: admin summary request failed"
    elif payload["available"]:
        payload["detail"] = "已读取上游 Tavily Hikari 公共摘要；如需 Key 级额度细项，请补充上游 Admin 认证。"

    if not payload["available"] and payload["admin_detail"]:
        payload["detail"] = payload["admin_detail"]
    return payload


def get_runtime_tavily_config():
    mode = get_setting_text("tavily_mode", "auto").lower()
    if mode not in {"auto", "pool", "upstream"}:
        mode = "auto"

    upstream_base_url = (
        get_setting_text("tavily_upstream_base_url", TAVILY_API_BASE).rstrip("/")
        or TAVILY_API_BASE
    )
    return {
        "mode": mode,
        "upstream_base_url": upstream_base_url,
        "upstream_search_path": _normalize_path(
            get_setting_text("tavily_upstream_search_path", TAVILY_SEARCH_PATH),
            TAVILY_SEARCH_PATH,
        ),
        "upstream_extract_path": _normalize_path(
            get_setting_text("tavily_upstream_extract_path", TAVILY_EXTRACT_PATH),
            TAVILY_EXTRACT_PATH,
        ),
        "upstream_api_key": get_setting_text("tavily_upstream_api_key", ""),
        "upstream_admin_base_url": get_setting_text("tavily_upstream_admin_base_url", TAVILY_UPSTREAM_ADMIN_BASE_URL).rstrip("/"),
        "upstream_admin_headers": get_setting_text("tavily_upstream_admin_headers", TAVILY_UPSTREAM_ADMIN_HEADERS),
        "upstream_admin_cookie": get_setting_text("tavily_upstream_admin_cookie", TAVILY_UPSTREAM_ADMIN_COOKIE),
    }


def resolve_tavily_runtime_mode(config, active_keys):
    configured_mode = (config.get("mode") or "auto").lower()
    active_key_count = len(active_keys or [])
    if configured_mode == "upstream":
        return {"configured_mode": configured_mode, "effective_mode": "upstream", "mode_source": "manual_upstream"}
    if configured_mode == "pool":
        return {"configured_mode": configured_mode, "effective_mode": "pool", "mode_source": "manual_pool"}
    if config.get("upstream_api_key"):
        return {"configured_mode": configured_mode, "effective_mode": "upstream", "mode_source": "auto_upstream"}
    if active_key_count > 0:
        return {"configured_mode": configured_mode, "effective_mode": "pool", "mode_source": "auto_pool"}
    return {"configured_mode": configured_mode, "effective_mode": "pool", "mode_source": "auto_pending"}


def build_tavily_routing_meta(config, active_keys):
    resolved = resolve_tavily_runtime_mode(config, active_keys)
    using_upstream = resolved["effective_mode"] == "upstream"
    if resolved["mode_source"] == "auto_upstream":
        summary = "当前 Tavily 处于自动识别模式；检测到上游凭证后，已自动切到上游 Gateway。"
    elif resolved["mode_source"] == "auto_pool":
        summary = "当前 Tavily 处于自动识别模式；检测到本地可用 Key 后，已自动切到 API Key 池。"
    elif resolved["mode_source"] == "auto_pending":
        summary = "当前 Tavily 处于自动识别模式；暂时没有检测到上游凭证或本地可用 Key。"
    elif using_upstream:
        summary = "当前 Tavily 手动固定走上游 Gateway；切回 API Key 池模式后才会重新使用这里导入的 Tavily keys。"
    else:
        summary = "当前 Tavily 手动固定走 API Key 池，请求会从已导入的 Tavily keys 中轮询。"
    return {
        "mode": config["mode"],
        "effective_mode": resolved["effective_mode"],
        "mode_source": resolved["mode_source"],
        "upstream_base_url": config["upstream_base_url"],
        "upstream_search_path": config["upstream_search_path"],
        "upstream_extract_path": config["upstream_extract_path"],
        "upstream_api_key_configured": bool(config["upstream_api_key"]),
        "local_key_count": len(active_keys),
        "summary": summary,
    }


def build_candidate_tavily_config(body):
    config = get_runtime_tavily_config()
    if not isinstance(body, dict):
        return config

    if "mode" in body:
        mode = str(body.get("mode") or "").strip().lower() or "auto"
        if mode not in {"auto", "pool", "upstream"}:
            raise HTTPException(status_code=400, detail="mode must be 'auto', 'pool' or 'upstream'")
        config["mode"] = mode

    if "upstream_base_url" in body:
        config["upstream_base_url"] = str(body.get("upstream_base_url") or "").strip().rstrip("/") or TAVILY_API_BASE
    if "upstream_search_path" in body:
        config["upstream_search_path"] = _normalize_path(body.get("upstream_search_path"), TAVILY_SEARCH_PATH)
    if "upstream_extract_path" in body:
        config["upstream_extract_path"] = _normalize_path(body.get("upstream_extract_path"), TAVILY_EXTRACT_PATH)
    if body.get("clear_upstream_api_key"):
        config["upstream_api_key"] = ""
    elif "upstream_api_key" in body:
        config["upstream_api_key"] = str(body.get("upstream_api_key") or "").strip()
    if "upstream_admin_base_url" in body:
        config["upstream_admin_base_url"] = str(body.get("upstream_admin_base_url") or "").strip().rstrip("/")
    if body.get("clear_upstream_admin_headers"):
        config["upstream_admin_headers"] = ""
    elif "upstream_admin_headers" in body:
        config["upstream_admin_headers"] = str(body.get("upstream_admin_headers") or "").strip()
    if body.get("clear_upstream_admin_cookie"):
        config["upstream_admin_cookie"] = ""
    elif "upstream_admin_cookie" in body:
        config["upstream_admin_cookie"] = str(body.get("upstream_admin_cookie") or "").strip()
    return config


async def probe_tavily_connection(config, active_keys, client):
    resolved = resolve_tavily_runtime_mode(config, active_keys)
    upstream_base_url = config["upstream_base_url"] if resolved["effective_mode"] == "upstream" else TAVILY_API_BASE
    upstream_path = config["upstream_search_path"] if resolved["effective_mode"] == "upstream" else TAVILY_SEARCH_PATH
    auth_source = "上游 Gateway token" if resolved["effective_mode"] == "upstream" else "本地 API Key 池"

    key_value = ""
    if resolved["effective_mode"] == "upstream":
        key_value = config["upstream_api_key"]
    elif active_keys:
        key_value = active_keys[0]["key"]

    test_url = _build_tavily_upstream_url(upstream_base_url, upstream_path, key_value)

    if not key_value:
        return {
            "ok": False,
            "configured_mode": resolved["configured_mode"],
            "effective_mode": resolved["effective_mode"],
            "mode_source": resolved["mode_source"],
            "local_key_count": len(active_keys),
            "summary": build_tavily_routing_meta(config, active_keys)["summary"],
            "detail": "当前没有可用的上游 key 或本地 API Key，无法执行 live probe。",
            "failure_reason": "当前没有可用的上游 key 或本地 API Key。",
            "probe_url": test_url,
            "request_target": test_url,
            "auth_source": auth_source if resolved["effective_mode"] == "upstream" else f"{auth_source}（活跃 {len(active_keys)}）",
            "status_label": "未执行 live probe",
            "recommendation": "配置上游 token，或者导入至少一个活跃的 Tavily API Key 后再测试。",
            "status_code": None,
        }

    request_body = {
        "query": "healthcheck",
        "search_depth": "basic",
        "max_results": 1,
        "api_key": key_value,
    }
    try:
        response, request_target, fallback_used = await post_tavily_with_gateway_fallback(
            base_url=upstream_base_url,
            path=upstream_path,
            api_key=key_value,
            payload=request_body,
            effective_mode=resolved["effective_mode"],
            client=client,
        )
    except Exception as exc:
        logger.exception("tavily probe failed")
        safe_reason = f"{type(exc).__name__}: connection failed"
        return {
            "ok": False,
            "configured_mode": resolved["configured_mode"],
            "effective_mode": resolved["effective_mode"],
            "mode_source": resolved["mode_source"],
            "local_key_count": len(active_keys),
            "summary": build_tavily_routing_meta(config, active_keys)["summary"],
            "detail": safe_reason,
            "failure_reason": safe_reason,
            "probe_url": test_url,
            "request_target": test_url,
            "auth_source": auth_source if resolved["effective_mode"] == "upstream" else f"{auth_source}（活跃 {len(active_keys)}）",
            "status_label": "请求未发出",
            "recommendation": "检查上游 Base URL / Search Path 是否可达，或者确认本地网络能访问 Tavily 官方接口。",
            "status_code": None,
        }

    detail = ""
    try:
        payload = response.json()
        if isinstance(payload, dict):
            detail = (
                payload.get("detail")
                or payload.get("message")
                or f"返回 {len(payload.get('results') or [])} 条结果"
            )
    except Exception:
        detail = response.text.strip()[:200]

    return {
        "ok": response.status_code < 400,
        "configured_mode": resolved["configured_mode"],
        "effective_mode": resolved["effective_mode"],
        "mode_source": resolved["mode_source"],
        "local_key_count": len(active_keys),
        "summary": build_tavily_routing_meta(config, active_keys)["summary"],
        "detail": (
            f"{detail or f'HTTP {response.status_code}'}（已自动回退到 /api/tavily 兼容路径）"
            if fallback_used and response.status_code < 400
            else detail or f"HTTP {response.status_code}"
        ),
        "failure_reason": "" if response.status_code < 400 else (detail or f"HTTP {response.status_code}"),
        "probe_url": test_url,
        "request_target": request_target,
        "auth_source": auth_source if resolved["effective_mode"] == "upstream" else f"{auth_source}（活跃 {len(active_keys)}）",
        "status_label": f"HTTP {response.status_code}",
        "recommendation": (
            "当前链路可用；如果你想固定行为，可以继续保持当前模式。"
            if response.status_code < 400
            else (
                "检查上游 token、Base URL 与 Search Path；如果上游是 Tavily Hikari，Base URL 建议填写到主机根或 /api/tavily，系统会自动兼容。"
                if resolved["effective_mode"] == "upstream"
                else "检查本地 Tavily API Key 是否仍然有效，必要时切到上游 Gateway。"
            )
        ),
        "status_code": response.status_code,
    }
