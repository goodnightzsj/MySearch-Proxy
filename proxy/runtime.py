"""Shared runtime primitives for the proxy control plane.

Pure helpers, settings access and the diagnostic HTTP hook live here so that
feature modules (Tavily upstream, console, ...) can depend on them without
importing ``server``. Everything here is stateless or operates on the shared
``db`` module, so tests that patch ``server.db`` / ``server.http_client`` keep
working when callers pass those collaborators explicitly.
"""
from __future__ import annotations

import logging
import os
import re
import time
from datetime import datetime, timezone

import database as db
import diagnostics
from mysearch.diagnostics import extract_usage, upstream_request_id
from mysearch.errors import classify_upstream_key_failure, classify_upstream_operation_failure

logger = logging.getLogger(__name__)

try:
    USAGE_SYNC_TTL_SECONDS = max(0, int(os.environ.get("USAGE_SYNC_TTL_SECONDS", "300")))
except (TypeError, ValueError):
    USAGE_SYNC_TTL_SECONDS = 300


def _normalize_path(value, default):
    normalized = (value or "").strip() or default
    if not normalized.startswith("/"):
        return f"/{normalized}"
    return normalized


def get_setting_text(key, default=""):
    value = db.get_setting(key, default)
    if value is None:
        return str(default or "").strip()
    return str(value).strip()


def unique_preserve_order(items):
    result = []
    seen = set()
    for item in items:
        value = (item or "").strip()
        if not value or value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result


def parse_secret_values(value):
    if not value:
        return []
    if isinstance(value, str):
        return unique_preserve_order(re.split(r"[\n,]", value))
    if isinstance(value, (list, tuple, set)):
        return unique_preserve_order(str(item) for item in value)
    return []


def parse_usage_number(value):
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return None


def compute_remaining(limit_value, used_value):
    if limit_value is None or used_value is None:
        return None
    return max(0, limit_value - used_value)


def parse_sync_time(value):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def is_usage_sync_stale(key_row, ttl_seconds=USAGE_SYNC_TTL_SECONDS):
    synced_at = parse_sync_time(key_row.get("usage_synced_at"))
    if not synced_at:
        return True
    return (datetime.now(timezone.utc) - synced_at).total_seconds() >= ttl_seconds


def _diagnostic_db_call(function, *args):
    try:
        return function(*args)
    finally:
        db.close_conn()


async def diagnostic_http(provider, operation, send, *args, **kwargs):
    scope = diagnostics.current_scope.get()
    if scope is None or not scope.authorized:
        return await send(*args, **kwargs)
    started = time.monotonic()
    row = {
        "token_id": scope.token_id, "request_id": scope.request_id, "call_id": scope.call_id,
        "provider": provider, "operation": operation, "phase": scope.phase,
        "started_at": datetime.now(timezone.utc).isoformat(), "status_code": None,
        "outcome": "error", "failure_reason": "", "upstream_request_id": "", "usage": [],
    }
    try:
        response = await send(*args, **kwargs)
    except BaseException as exc:
        row["failure_reason"] = type(exc).__name__
        raise
    else:
        row["status_code"] = response.status_code
        row["outcome"] = "success" if response.status_code < 400 else "error"
        row["failure_reason"] = "" if response.status_code < 400 else "http_error"
        try:
            try:
                payload = response.json()
            except (ValueError, TypeError):
                payload = None
            row["usage"] = extract_usage(payload, operation=operation)
            row["upstream_request_id"] = upstream_request_id(payload)
            if response.status_code >= 400:
                row["failure_reason"] = (
                    classify_upstream_key_failure(response.status_code, payload, service=provider)
                    or classify_upstream_operation_failure(response.status_code, payload, service=provider)
                    or "http_error"
                )
        except Exception as exc:
            logger.warning("diagnostic_response_metadata_failed:%s", type(exc).__name__)
        return response
    finally:
        row["elapsed_ms"] = max(0, round((time.monotonic() - started) * 1000))
        scope.attempts.append(row)
