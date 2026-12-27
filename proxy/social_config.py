"""Social gateway 配置层：环境常量、运行时配置解析与候选配置构建。

配置值优先级：DB settings > 环境变量 > 内置默认。读取方只依赖 ``runtime`` 与
``database``，不反向依赖 ``server``，因此可在测试中直接 patch 本模块的常量。
"""
from __future__ import annotations

import os

from fastapi import HTTPException

import database as db
from runtime import _normalize_path, get_setting_text
from social_payloads import SOCIAL_GATEWAY_FALLBACK_MODEL, SOCIAL_GATEWAY_MODEL


def _derive_social_gateway_admin_base_url(upstream_base_url):
    if upstream_base_url.endswith("/v1"):
        return upstream_base_url[:-3]
    return upstream_base_url


SOCIAL_GATEWAY_UPSTREAM_BASE_URL = os.environ.get(
    "SOCIAL_GATEWAY_UPSTREAM_BASE_URL",
    "https://api.x.ai/v1",
).rstrip("/")
SOCIAL_GATEWAY_UPSTREAM_RESPONSES_PATH = _normalize_path(
    os.environ.get("SOCIAL_GATEWAY_UPSTREAM_RESPONSES_PATH", "/responses"),
    "/responses",
)
SOCIAL_GATEWAY_UPSTREAM_API_KEY = os.environ.get("SOCIAL_GATEWAY_UPSTREAM_API_KEY", "").strip()
SOCIAL_GATEWAY_LOCAL_BASE_URL = os.environ.get(
    "SOCIAL_GATEWAY_LOCAL_BASE_URL",
    "https://api.x.ai/v1",
).strip().rstrip("/")
SOCIAL_GATEWAY_LOCAL_RESPONSES_PATH = _normalize_path(
    os.environ.get("SOCIAL_GATEWAY_LOCAL_RESPONSES_PATH", "/responses"),
    "/responses",
)
SOCIAL_GATEWAY_LOCAL_API_KEY = os.environ.get("SOCIAL_GATEWAY_LOCAL_API_KEY", "").strip()
SOCIAL_GATEWAY_MODES = frozenset({"local", "upstream"})
try:
    SOCIAL_GATEWAY_FALLBACK_MIN_RESULTS = max(
        1,
        int(os.environ.get("SOCIAL_GATEWAY_FALLBACK_MIN_RESULTS", "3")),
    )
except (TypeError, ValueError):
    SOCIAL_GATEWAY_FALLBACK_MIN_RESULTS = 3
SOCIAL_GATEWAY_TOKEN = os.environ.get("SOCIAL_GATEWAY_TOKEN", "").strip()
SOCIAL_GATEWAY_ADMIN_BASE_URL = (
    os.environ.get("SOCIAL_GATEWAY_ADMIN_BASE_URL", "").strip().rstrip("/")
    or _derive_social_gateway_admin_base_url(SOCIAL_GATEWAY_UPSTREAM_BASE_URL)
)
SOCIAL_GATEWAY_ADMIN_VERIFY_PATH = _normalize_path(
    os.environ.get("SOCIAL_GATEWAY_ADMIN_VERIFY_PATH", "/v1/admin/verify"),
    "/v1/admin/verify",
)
SOCIAL_GATEWAY_ADMIN_CONFIG_PATH = _normalize_path(
    os.environ.get("SOCIAL_GATEWAY_ADMIN_CONFIG_PATH", "/admin/api/config"),
    "/admin/api/config",
)
SOCIAL_GATEWAY_ADMIN_TOKENS_PATH = _normalize_path(
    os.environ.get("SOCIAL_GATEWAY_ADMIN_TOKENS_PATH", "/admin/api/tokens"),
    "/admin/api/tokens",
)
SOCIAL_GATEWAY_ADMIN_APP_KEY = os.environ.get("SOCIAL_GATEWAY_ADMIN_APP_KEY", "").strip()
SOCIAL_GATEWAY_ADMIN_USERNAME = os.environ.get("SOCIAL_GATEWAY_ADMIN_USERNAME", "").strip()
SOCIAL_GATEWAY_ADMIN_PASSWORD = os.environ.get("SOCIAL_GATEWAY_ADMIN_PASSWORD", "").strip()
SOCIAL_GATEWAY_V3_ADMIN_PREFIX = "/api/admin/v1"
try:
    SOCIAL_GATEWAY_CACHE_TTL_SECONDS = max(
        5,
        int(os.environ.get("SOCIAL_GATEWAY_CACHE_TTL_SECONDS", "60")),
    )
except (TypeError, ValueError):
    SOCIAL_GATEWAY_CACHE_TTL_SECONDS = 60
try:
    SOCIAL_GATEWAY_TIMEOUT_SECONDS = max(
        30,
        int(os.environ.get("SOCIAL_GATEWAY_TIMEOUT_SECONDS", "120")),
    )
except (TypeError, ValueError):
    SOCIAL_GATEWAY_TIMEOUT_SECONDS = 120


def resolve_social_mode(
    value,
    *,
    admin_username="",
    admin_password="",
    admin_app_key="",
):
    normalized = str(value or "").strip().lower()
    if normalized in SOCIAL_GATEWAY_MODES:
        return normalized
    if admin_username or admin_password or admin_app_key:
        return "upstream"
    return "local"


def get_runtime_social_config():
    upstream_base_url = (
        get_setting_text("social_upstream_base_url", SOCIAL_GATEWAY_UPSTREAM_BASE_URL).rstrip("/")
        or SOCIAL_GATEWAY_UPSTREAM_BASE_URL
    )
    admin_base_value = get_setting_text("social_admin_base_url", "")
    admin_username = get_setting_text(
        "social_admin_username",
        SOCIAL_GATEWAY_ADMIN_USERNAME,
    )
    admin_password = get_setting_text(
        "social_admin_password",
        SOCIAL_GATEWAY_ADMIN_PASSWORD,
    )
    admin_app_key = get_setting_text(
        "social_admin_app_key",
        SOCIAL_GATEWAY_ADMIN_APP_KEY,
    )
    raw_mode = db.get_setting("social_mode")
    mode = resolve_social_mode(
        raw_mode,
        admin_username=admin_username,
        admin_password=admin_password,
        admin_app_key=admin_app_key,
    )
    mode_source = "configured" if raw_mode is not None else f"legacy_{mode}"
    legacy_upstream_api_key = get_setting_text(
        "social_upstream_api_key",
        SOCIAL_GATEWAY_UPSTREAM_API_KEY,
    )
    raw_local_api_key = db.get_setting("social_local_api_key")
    if raw_local_api_key is None:
        local_api_key = SOCIAL_GATEWAY_LOCAL_API_KEY
        if not local_api_key and mode_source == "legacy_local":
            local_api_key = legacy_upstream_api_key
    else:
        local_api_key = str(raw_local_api_key).strip()
    raw_local_base_url = db.get_setting("social_local_base_url")
    local_base_url = str(
        raw_local_base_url
        if raw_local_base_url is not None
        else (upstream_base_url if mode_source == "legacy_local" else SOCIAL_GATEWAY_LOCAL_BASE_URL)
    ).strip().rstrip("/") or SOCIAL_GATEWAY_LOCAL_BASE_URL
    raw_local_responses_path = db.get_setting("social_local_responses_path")
    local_responses_path = _normalize_path(
        raw_local_responses_path
        if raw_local_responses_path is not None
        else (
            get_setting_text(
                "social_upstream_responses_path",
                SOCIAL_GATEWAY_UPSTREAM_RESPONSES_PATH,
            )
            if mode_source == "legacy_local"
            else SOCIAL_GATEWAY_LOCAL_RESPONSES_PATH
        ),
        SOCIAL_GATEWAY_LOCAL_RESPONSES_PATH,
    )
    cache_ttl_raw = get_setting_text(
        "social_cache_ttl_seconds",
        str(SOCIAL_GATEWAY_CACHE_TTL_SECONDS),
    )
    fallback_min_results_raw = get_setting_text(
        "social_fallback_min_results",
        str(SOCIAL_GATEWAY_FALLBACK_MIN_RESULTS),
    )
    try:
        cache_ttl_seconds = max(5, int(cache_ttl_raw or SOCIAL_GATEWAY_CACHE_TTL_SECONDS))
    except (TypeError, ValueError):
        cache_ttl_seconds = SOCIAL_GATEWAY_CACHE_TTL_SECONDS
    try:
        fallback_min_results = max(
            1,
            int(fallback_min_results_raw or SOCIAL_GATEWAY_FALLBACK_MIN_RESULTS),
        )
    except (TypeError, ValueError):
        fallback_min_results = SOCIAL_GATEWAY_FALLBACK_MIN_RESULTS

    return {
        "mode": mode,
        "mode_source": mode_source,
        "local_base_url": local_base_url,
        "local_responses_path": local_responses_path,
        "local_api_key": local_api_key,
        "upstream_base_url": upstream_base_url,
        "upstream_responses_path": _normalize_path(
            get_setting_text(
                "social_upstream_responses_path",
                SOCIAL_GATEWAY_UPSTREAM_RESPONSES_PATH,
            ),
            SOCIAL_GATEWAY_UPSTREAM_RESPONSES_PATH,
        ),
        "upstream_api_key": legacy_upstream_api_key,
        "model": get_setting_text("social_model", SOCIAL_GATEWAY_MODEL) or SOCIAL_GATEWAY_MODEL,
        "fallback_model": (
            get_setting_text("social_fallback_model", SOCIAL_GATEWAY_FALLBACK_MODEL)
        ),
        "fallback_min_results": fallback_min_results,
        "gateway_token": get_setting_text("social_gateway_token", SOCIAL_GATEWAY_TOKEN),
        "admin_base_url": (
            admin_base_value.rstrip("/")
            if admin_base_value
            else _derive_social_gateway_admin_base_url(upstream_base_url)
        ),
        "admin_verify_path": _normalize_path(
            get_setting_text(
                "social_admin_verify_path",
                SOCIAL_GATEWAY_ADMIN_VERIFY_PATH,
            ),
            SOCIAL_GATEWAY_ADMIN_VERIFY_PATH,
        ),
        "admin_config_path": _normalize_path(
            get_setting_text(
                "social_admin_config_path",
                SOCIAL_GATEWAY_ADMIN_CONFIG_PATH,
            ),
            SOCIAL_GATEWAY_ADMIN_CONFIG_PATH,
        ),
        "admin_tokens_path": _normalize_path(
            get_setting_text(
                "social_admin_tokens_path",
                SOCIAL_GATEWAY_ADMIN_TOKENS_PATH,
            ),
            SOCIAL_GATEWAY_ADMIN_TOKENS_PATH,
        ),
        "admin_app_key": admin_app_key,
        "admin_username": admin_username,
        "admin_password": admin_password,
        "cache_ttl_seconds": cache_ttl_seconds,
    }










def build_candidate_social_config(body):
    config = dict(get_runtime_social_config())
    if not isinstance(body, dict):
        return config

    if "mode" in body:
        mode = str(body.get("mode") or "").strip().lower()
        if mode not in SOCIAL_GATEWAY_MODES:
            raise HTTPException(status_code=400, detail="mode must be 'local' or 'upstream'")
        config["mode"] = mode
        config["mode_source"] = "candidate"

    text_fields = {
        "local_base_url": "local_base_url",
        "local_responses_path": "local_responses_path",
        "upstream_base_url": "upstream_base_url",
        "admin_base_url": "admin_base_url",
        "admin_username": "admin_username",
        "model": "model",
        "fallback_model": "fallback_model",
    }
    path_fields = {
        "upstream_responses_path": ("upstream_responses_path", SOCIAL_GATEWAY_UPSTREAM_RESPONSES_PATH),
        "admin_verify_path": ("admin_verify_path", SOCIAL_GATEWAY_ADMIN_VERIFY_PATH),
        "admin_config_path": ("admin_config_path", SOCIAL_GATEWAY_ADMIN_CONFIG_PATH),
        "admin_tokens_path": ("admin_tokens_path", SOCIAL_GATEWAY_ADMIN_TOKENS_PATH),
    }
    secret_fields = {
        "local_api_key": "local_api_key",
        "admin_app_key": "admin_app_key",
        "admin_password": "admin_password",
        "upstream_api_key": "upstream_api_key",
        "gateway_token": "gateway_token",
    }

    for body_key, config_key in text_fields.items():
        if body_key not in body:
            continue
        value = str(body.get(body_key) or "").strip()
        if body_key.endswith("base_url"):
            value = value.rstrip("/")
        config[config_key] = value

    for body_key, (config_key, default_value) in path_fields.items():
        if body_key not in body:
            continue
        config[config_key] = _normalize_path(body.get(body_key), default_value)

    for body_key, config_key in secret_fields.items():
        if body.get(f"clear_{body_key}"):
            config[config_key] = ""
        elif body_key in body:
            config[config_key] = str(body.get(body_key) or "").strip()

    config["local_responses_path"] = _normalize_path(
        config.get("local_responses_path"),
        SOCIAL_GATEWAY_LOCAL_RESPONSES_PATH,
    )

    if "cache_ttl_seconds" in body:
        try:
            config["cache_ttl_seconds"] = max(5, int(body.get("cache_ttl_seconds") or SOCIAL_GATEWAY_CACHE_TTL_SECONDS))
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="cache_ttl_seconds must be an integer")

    if "fallback_min_results" in body:
        try:
            config["fallback_min_results"] = max(
                1,
                int(body.get("fallback_min_results") or SOCIAL_GATEWAY_FALLBACK_MIN_RESULTS),
            )
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="fallback_min_results must be an integer")

    if not config["local_base_url"]:
        config["local_base_url"] = SOCIAL_GATEWAY_LOCAL_BASE_URL
    if not config["upstream_base_url"]:
        config["upstream_base_url"] = SOCIAL_GATEWAY_UPSTREAM_BASE_URL
    if not config["admin_base_url"]:
        config["admin_base_url"] = _derive_social_gateway_admin_base_url(config["upstream_base_url"])
    if not config["model"]:
        config["model"] = SOCIAL_GATEWAY_MODEL
    if not config["fallback_model"]:
        config["fallback_model"] = SOCIAL_GATEWAY_FALLBACK_MODEL
    return config
