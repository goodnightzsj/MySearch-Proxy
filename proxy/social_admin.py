"""Social gateway 管理后台（grok2api v3 / legacy v2）访问与 token 统计。

所有 HTTP 调用都通过显式 ``client`` 参数注入（调用方传 ``server.http_client``），
本模块只保留管理后台会话缓存这一份进程内状态。服务端保留同名薄封装以维持
既有 patch 点（``server.get_social_admin_v3_access_token`` 等）。
"""
from __future__ import annotations

import asyncio
import hashlib
import time
from datetime import datetime, timezone

from mysearch.social_normalization import (
    _safe_get,
    build_empty_social_stats,
    mask_secret,
    redact_secret_text,
    unwrap_social_tokens_payload,
)
from runtime import (
    _normalize_path,
    parse_secret_values,
    parse_usage_number,
    unique_preserve_order,
)
from social_config import (
    SOCIAL_GATEWAY_LOCAL_BASE_URL,
    SOCIAL_GATEWAY_LOCAL_RESPONSES_PATH,
    SOCIAL_GATEWAY_V3_ADMIN_PREFIX,
    resolve_social_mode,
)


social_admin_session_cache = {"fingerprint": "", "access_token": "", "expires_at": 0.0}
social_admin_session_lock = None
social_admin_session_lock_loop = None


def get_social_admin_session_lock():
    global social_admin_session_lock, social_admin_session_lock_loop
    loop = asyncio.get_running_loop()
    if social_admin_session_lock is None or social_admin_session_lock_loop is not loop:
        social_admin_session_lock = asyncio.Lock()
        social_admin_session_lock_loop = loop
    return social_admin_session_lock


def flatten_social_tokens(tokens_payload):
    flat = []
    normalized = unwrap_social_tokens_payload(tokens_payload)
    if not isinstance(normalized, dict):
        return flat

    for pool_name, items in normalized.items():
        if not isinstance(items, list):
            continue
        for item in items:
            if isinstance(item, str):
                token_value = item
                status = "active"
                quota = 0
                use_count = 0
                tags = []
            elif isinstance(item, dict):
                token_value = str(item.get("token") or "")
                status = (item.get("status") or "active").strip().lower()
                quota = parse_usage_number(item.get("quota")) or 0
                use_count = parse_usage_number(item.get("use_count")) or 0
                raw_tags = item.get("tags") or []
                tags = [str(tag).strip() for tag in raw_tags if str(tag).strip()] if isinstance(raw_tags, list) else []
            else:
                continue

            flat.append(
                {
                    "pool": str(pool_name),
                    "token_masked": mask_secret(token_value),
                    "status": status,
                    "quota": max(0, quota),
                    "use_count": max(0, use_count),
                    "tags": tags,
                }
            )
    return flat


def build_social_token_stats(tokens_payload):
    flat_tokens = flatten_social_tokens(tokens_payload)
    stats = build_empty_social_stats()
    if not flat_tokens:
        return stats

    active_tokens = [item for item in flat_tokens if item["status"] == "active"]
    cooling_tokens = [item for item in flat_tokens if item["status"] == "cooling"]
    invalid_tokens = [
        item for item in flat_tokens if item["status"] not in {"active", "cooling"}
    ]
    chat_remaining = sum(item["quota"] for item in active_tokens)
    pools = {}
    for item in flat_tokens:
        pool = pools.setdefault(
            item["pool"],
            {"pool": item["pool"], "count": 0, "active": 0, "cooling": 0, "invalid": 0},
        )
        pool["count"] += 1
        if item["status"] == "active":
            pool["active"] += 1
        elif item["status"] == "cooling":
            pool["cooling"] += 1
        else:
            pool["invalid"] += 1

    stats.update(
        {
            "token_total": len(flat_tokens),
            "token_normal": len(active_tokens),
            "token_limited": len(cooling_tokens),
            "token_invalid": len(invalid_tokens),
            "chat_remaining": chat_remaining,
            "image_remaining": chat_remaining // 2,
            "total_calls": sum(item["use_count"] for item in flat_tokens),
            "nsfw_enabled": sum("nsfw" in item["tags"] for item in flat_tokens),
            "nsfw_disabled": sum("nsfw" not in item["tags"] for item in flat_tokens),
            "pool_count": len(pools),
            "pools": sorted(pools.values(), key=lambda item: item["pool"]),
        }
    )
    return stats


def build_social_v3_account_stats(summary_payload, dashboard_payload):
    summary = summary_payload if isinstance(summary_payload, dict) else {}
    dashboard = dashboard_payload if isinstance(dashboard_payload, dict) else {}
    resources = dashboard.get("resources") if isinstance(dashboard.get("resources"), dict) else {}
    usage = dashboard.get("usage") if isinstance(dashboard.get("usage"), dict) else {}
    providers = summary.get("providers") if isinstance(summary.get("providers"), dict) else {}

    total = int(parse_usage_number(summary.get("total")) or 0)
    available = int(parse_usage_number(summary.get("available")) or 0)
    recovering = int(parse_usage_number(summary.get("recovering")) or 0)
    attention = int(parse_usage_number(summary.get("attention")) or 0)
    pools = []
    for provider_name, provider_payload in providers.items():
        if not isinstance(provider_payload, dict):
            continue
        provider_total = int(parse_usage_number(provider_payload.get("total")) or 0)
        provider_available = int(parse_usage_number(provider_payload.get("available")) or 0)
        pools.append(
            {
                "pool": str(provider_name),
                "count": provider_total,
                "active": provider_available,
                "cooling": 0,
                "invalid": max(0, provider_total - provider_available),
            }
        )

    stats = build_empty_social_stats()
    stats.update(
        {
            "schema": "grok2api_v3_accounts",
            "token_total": total,
            "token_normal": available,
            "token_limited": recovering,
            "token_invalid": attention,
            "chat_remaining": None,
            "image_remaining": None,
            "total_calls": int(parse_usage_number(resources.get("allTimeRequests")) or 0),
            "requests_24h": int(parse_usage_number(usage.get("requests")) or 0),
            "successful_requests_24h": int(
                parse_usage_number(usage.get("successfulRequests")) or 0
            ),
            "failed_requests_24h": int(parse_usage_number(usage.get("failedRequests")) or 0),
            "account_total": total,
            "account_available": available,
            "account_recovering": recovering,
            "account_attention": attention,
            "pool_count": len(pools),
            "pools": sorted(pools, key=lambda item: item["pool"]),
        }
    )
    return stats


def build_social_gateway_mode(state):
    return resolve_social_mode(state.get("mode"))


def build_social_token_source(state):
    if state["manual_gateway_token"]:
        return "manual SOCIAL_GATEWAY_TOKEN"
    if state.get("mode") == "local" and state.get("manual_local_key"):
        return "SOCIAL_GATEWAY_LOCAL_API_KEY"
    if state["admin_connected"] and state["admin_api_keys"]:
        return "grok2api app.api_key"
    if state["manual_upstream_key"]:
        return "SOCIAL_GATEWAY_UPSTREAM_API_KEY"
    return "not_configured"


async def fetch_social_admin_json(config, path, client):
    if not config["admin_app_key"]:
        raise RuntimeError("Missing SOCIAL_GATEWAY_ADMIN_APP_KEY")
    response = await client.get(
        f"{config['admin_base_url']}{path}",
        headers={"Authorization": f"Bearer {config['admin_app_key']}"},
    )
    try:
        payload = response.json()
    except Exception:
        payload = None
    if response.status_code >= 400:
        detail = ""
        if isinstance(payload, dict):
            detail = payload.get("detail") or payload.get("message") or ""
        if not detail:
            detail = response.text.strip() or f"HTTP {response.status_code}"
        detail = redact_secret_text(detail, config.get("admin_app_key"))[:240]
        raise RuntimeError(f"{path} -> {detail}")
    if not isinstance(payload, dict):
        raise RuntimeError(f"{path} -> expected JSON object")
    return payload


class SocialAdminUnauthorizedError(RuntimeError):
    pass


def _social_admin_error_detail(path, response, payload, *secrets):
    detail = ""
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict):
            detail = str(error.get("message") or error.get("code") or "")
        if not detail:
            detail = str(payload.get("detail") or payload.get("message") or "")
    if not detail:
        detail = response.text.strip() or f"HTTP {response.status_code}"
    detail = redact_secret_text(detail, *secrets)[:240]
    return f"{path} -> {detail}"


def _social_admin_session_fingerprint(config):
    raw = "\0".join(
        (
            str(config.get("admin_base_url") or ""),
            str(config.get("admin_username") or ""),
            str(config.get("admin_password") or ""),
        )
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _clear_social_admin_session(fingerprint=""):
    if fingerprint and social_admin_session_cache.get("fingerprint") != fingerprint:
        return
    social_admin_session_cache.update(
        {"fingerprint": "", "access_token": "", "expires_at": 0.0}
    )


async def get_social_admin_v3_access_token(config, client):
    if not config.get("admin_username") or not config.get("admin_password"):
        raise RuntimeError("grok2api v3 admin username and password are required")

    fingerprint = _social_admin_session_fingerprint(config)
    now = time.time()
    if (
        social_admin_session_cache.get("fingerprint") == fingerprint
        and social_admin_session_cache.get("access_token")
        and social_admin_session_cache.get("expires_at", 0) > now + 30
    ):
        return social_admin_session_cache["access_token"]

    async with get_social_admin_session_lock():
        now = time.time()
        if (
            social_admin_session_cache.get("fingerprint") == fingerprint
            and social_admin_session_cache.get("access_token")
            and social_admin_session_cache.get("expires_at", 0) > now + 30
        ):
            return social_admin_session_cache["access_token"]

        path = f"{SOCIAL_GATEWAY_V3_ADMIN_PREFIX}/auth/login"
        response = await client.post(
            f"{config['admin_base_url']}{path}",
            json={
                "username": config["admin_username"],
                "password": config["admin_password"],
            },
            headers={"Content-Type": "application/json"},
        )
        try:
            payload = response.json()
        except Exception:
            payload = None
        if response.status_code >= 400:
            raise RuntimeError(
                _social_admin_error_detail(
                    path,
                    response,
                    payload,
                    config.get("admin_username"),
                    config.get("admin_password"),
                )
            )
        data = payload.get("data") if isinstance(payload, dict) else None
        tokens = data.get("tokens") if isinstance(data, dict) else None
        access_token = tokens.get("accessToken") if isinstance(tokens, dict) else ""
        if not isinstance(access_token, str) or not access_token.strip():
            raise RuntimeError(f"{path} -> access token missing from response")

        expires_at = now + 600
        expires_text = tokens.get("accessTokenExpiresAt") if isinstance(tokens, dict) else ""
        if isinstance(expires_text, str) and expires_text.strip():
            try:
                parsed = datetime.fromisoformat(expires_text.replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
                expires_at = parsed.timestamp()
            except ValueError:
                pass
        social_admin_session_cache.update(
            {
                "fingerprint": fingerprint,
                "access_token": access_token.strip(),
                "expires_at": expires_at,
            }
        )
        return access_token.strip()


async def fetch_social_admin_v3_json(config, path, access_token, client):
    response = await client.get(
        f"{config['admin_base_url']}{path}",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    try:
        payload = response.json()
    except Exception:
        payload = None
    if response.status_code == 401:
        raise SocialAdminUnauthorizedError(
            _social_admin_error_detail(path, response, payload, access_token)
        )
    if response.status_code >= 400:
        raise RuntimeError(_social_admin_error_detail(path, response, payload, access_token))
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict):
        raise RuntimeError(f"{path} -> expected data object")
    return data


async def fetch_social_admin_v3_state(config, client):
    fingerprint = _social_admin_session_fingerprint(config)
    for attempt in range(2):
        access_token = await get_social_admin_v3_access_token(config, client)
        try:
            summary, dashboard = await asyncio.gather(
                fetch_social_admin_v3_json(
                    config,
                    f"{SOCIAL_GATEWAY_V3_ADMIN_PREFIX}/accounts/summary",
                    access_token,
                    client,
                ),
                fetch_social_admin_v3_json(
                    config,
                    f"{SOCIAL_GATEWAY_V3_ADMIN_PREFIX}/dashboard?period=24h&timezone=UTC",
                    access_token,
                    client,
                ),
            )
            return summary, dashboard
        except SocialAdminUnauthorizedError:
            _clear_social_admin_session(fingerprint)
            if attempt:
                raise
    raise RuntimeError("grok2api v3 admin authentication failed")


def build_social_admin_path_candidates(path, *, kind):
    normalized = _normalize_path(path, f"/admin/api/{kind}")
    candidates = [normalized]
    variants = {
        normalized,
        normalized.replace("/v1/admin/", "/admin/api/"),
        normalized.replace("/api/v1/admin/", "/admin/api/"),
        normalized.replace("/admin/api/", "/v1/admin/"),
        normalized.replace("/admin/api/", "/api/v1/admin/"),
        normalized.replace("/v1/admin/", "/api/v1/admin/"),
        normalized.replace("/api/v1/admin/", "/v1/admin/"),
    }
    ordered = [
        f"/admin/api/{kind}",
        f"/v1/admin/{kind}",
        f"/api/v1/admin/{kind}",
    ]
    for candidate in ordered:
        if candidate in variants and candidate not in candidates:
            candidates.append(candidate)
    for candidate in variants:
        if candidate not in candidates:
            candidates.append(candidate)
    return candidates


def extract_social_admin_api_keys(admin_config):
    app = _safe_get(admin_config, "app")
    data = _safe_get(admin_config, "data")
    config = _safe_get(admin_config, "config")
    candidates = [
        _safe_get(app, "api_key"),
        _safe_get(admin_config, "api_key"),
        _safe_get(admin_config, "app_key"),
        _safe_get(_safe_get(data, "app"), "api_key"),
        _safe_get(_safe_get(config, "app"), "api_key"),
    ]
    resolved = []
    for candidate in candidates:
        resolved.extend(parse_secret_values(candidate))
    return unique_preserve_order(resolved)


async def fetch_social_admin_json_with_fallback(config, path, *, kind, client):
    errors = []
    for candidate in build_social_admin_path_candidates(path, kind=kind):
        try:
            payload = await fetch_social_admin_json(config, candidate, client)
            return payload, candidate
        except Exception as exc:
            errors.append(str(exc))
    raise RuntimeError("; ".join(errors[:3]))


async def resolve_social_gateway_state_for_config(config, client, *, fetch_v3_state=None):
    has_admin_username = bool(config.get("admin_username"))
    has_admin_password = bool(config.get("admin_password"))
    v3_admin_configured = has_admin_username and has_admin_password
    legacy_admin_configured = bool(config.get("admin_app_key"))
    mode = resolve_social_mode(
        config.get("mode"),
        admin_username=config.get("admin_username"),
        admin_password=config.get("admin_password"),
        admin_app_key=config.get("admin_app_key"),
    )
    if v3_admin_configured:
        admin_auth_mode = "v3_credentials"
    elif has_admin_username or has_admin_password:
        admin_auth_mode = "v3_credentials_incomplete"
    elif legacy_admin_configured:
        admin_auth_mode = "legacy_app_key"
    else:
        admin_auth_mode = "not_configured"

    if mode == "local":
        active_base_url = config.get("local_base_url") or SOCIAL_GATEWAY_LOCAL_BASE_URL
        active_responses_path = _normalize_path(
            config.get("local_responses_path"),
            SOCIAL_GATEWAY_LOCAL_RESPONSES_PATH,
        )
        configured_key_value = config.get("local_api_key")
    else:
        active_base_url = config.get("upstream_base_url")
        active_responses_path = config.get("upstream_responses_path")
        configured_key_value = config.get("upstream_api_key")

    state = {
        "mode": mode,
        "mode_source": config.get("mode_source") or "configured",
        "upstream_base_url": active_base_url,
        "upstream_responses_path": active_responses_path,
        "admin_base_url": config["admin_base_url"],
        "admin_verify_path": config["admin_verify_path"],
        "admin_config_path": config["admin_config_path"],
        "admin_tokens_path": config["admin_tokens_path"],
        "admin_configured": bool(
            config["admin_base_url"] and (v3_admin_configured or legacy_admin_configured)
        ),
        "admin_connected": False,
        "admin_auth_mode": admin_auth_mode,
        "admin_api_version": "",
        "manual_local_key": bool(config.get("local_api_key")) if mode == "local" else False,
        "manual_upstream_key": bool(config.get("upstream_api_key")) if mode == "upstream" else False,
        "manual_gateway_token": bool(config["gateway_token"]),
        "upstream_api_keys": parse_secret_values(configured_key_value),
        "accepted_tokens": parse_secret_values(config["gateway_token"]),
        "admin_api_keys": [],
        "resolved_upstream_api_key": "",
        "default_client_token": "",
        "token_source": "",
        "model": config["model"],
        "fallback_model": config["fallback_model"],
        "fallback_min_results": config["fallback_min_results"],
        "cache_ttl_seconds": config["cache_ttl_seconds"],
        "stats": build_empty_social_stats(),
        "error": "",
    }

    if mode == "local":
        state["admin_configured"] = False
    elif admin_auth_mode == "v3_credentials_incomplete":
        state["error"] = "grok2api v3 admin username and password must both be configured"
    elif v3_admin_configured and config["admin_base_url"]:
        try:
            if fetch_v3_state is None:
                admin_summary, admin_dashboard = await fetch_social_admin_v3_state(config, client)
            else:
                admin_summary, admin_dashboard = await fetch_v3_state(config)
            state["admin_connected"] = True
            state["admin_api_version"] = "v3"
            state["stats"] = build_social_v3_account_stats(
                admin_summary,
                admin_dashboard,
            )
        except Exception as exc:
            state["error"] = str(exc)
    elif legacy_admin_configured and config["admin_base_url"]:
        try:
            (admin_config, resolved_config_path), (admin_tokens, resolved_tokens_path) = await asyncio.gather(
                fetch_social_admin_json_with_fallback(config, config["admin_config_path"], kind="config", client=client),
                fetch_social_admin_json_with_fallback(config, config["admin_tokens_path"], kind="tokens", client=client),
            )
            state["admin_config_path"] = resolved_config_path
            state["admin_tokens_path"] = resolved_tokens_path
            app_api_keys = extract_social_admin_api_keys(admin_config)
            state["admin_connected"] = True
            state["admin_api_version"] = "v2"
            state["admin_api_keys"] = app_api_keys
            if not state["upstream_api_keys"]:
                state["upstream_api_keys"] = app_api_keys
            if not state["accepted_tokens"]:
                state["accepted_tokens"] = app_api_keys
            state["stats"] = build_social_token_stats(admin_tokens)
        except Exception as exc:
            state["error"] = str(exc)

    if not state["accepted_tokens"] and state["upstream_api_keys"]:
        state["accepted_tokens"] = list(state["upstream_api_keys"])

    state["upstream_api_keys"] = unique_preserve_order(state["upstream_api_keys"])
    state["accepted_tokens"] = unique_preserve_order(state["accepted_tokens"])
    state["resolved_upstream_api_key"] = state["upstream_api_keys"][0] if state["upstream_api_keys"] else ""
    state["default_client_token"] = state["accepted_tokens"][0] if state["accepted_tokens"] else ""
    state["token_source"] = build_social_token_source(state)
    state["mode"] = build_social_gateway_mode(state)
    return state
