"""
多服务 API Proxy — FastAPI 主服务
"""
import asyncio
import csv
import fcntl
import hashlib
import hmac
import io
import json
import logging
import math
import os
import platform
import re
import sqlite3
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import httpx
import anyio
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.datastructures import Headers

import database as db
import diagnostics
from key_pool import classify_upstream_key_failure, pool
from mysearch.errors import classify_upstream_operation_failure
from mysearch.config import is_exa_enabled

import social_admin
import social_config  # noqa: F401 —— re-export 模块对象，供测试 patch social_config 常量
import social_models
import tavily_upstream
from forwarding import (
    _upstream_retry_headers,
    build_exa_forward_headers,
    build_forward_headers,
    forward_raw_response,
    parse_json_body,
)
from social_payloads import (
    attach_social_route_metadata,
    build_social_attempt_summary,
    build_social_search_upstream_payload,
    normalize_social_search_response,
)
from social_admin import _clear_social_admin_session
from social_config import (
    SOCIAL_GATEWAY_FALLBACK_MIN_RESULTS,
    SOCIAL_GATEWAY_LOCAL_API_KEY,
    SOCIAL_GATEWAY_TIMEOUT_SECONDS,
    build_candidate_social_config,
    get_runtime_social_config,
)
from usage_payloads import normalize_usage_payload
from runtime import (
    _diagnostic_db_call,
    compute_remaining,
    diagnostic_http as _diagnostic_http,
    get_setting_text,
    is_usage_sync_stale,
    parse_secret_values,
    parse_sync_time,
    parse_usage_number,  # noqa: F401 —— re-export，test_proxy_module_boundaries 断言
    unique_preserve_order,
)
from tavily_upstream import (
    TAVILY_API_BASE,
    build_candidate_tavily_config,
    build_tavily_routing_meta,
    get_runtime_tavily_config,
    parse_admin_header_mapping,
    resolve_tavily_runtime_mode,
    summarize_admin_header_mapping,
)

# 纯规范化函数已收敛到 mysearch/social_normalization.py —— 两侧共用单一权威实现。
# 这里是**显式**列举而非 import *：star import 会触发 ruff F403/F405，
# 且丢一个名字时只在调用点炸。显式列举下，`__all__` 与调用方任何一侧
# 漏名都会被 SharedNormalizationSingleSourceTests 或 ruff F821 当场拦下。
from mysearch.social_normalization import (  # noqa: F401  —— re-export，保留给既有调用方与测试
    SOCIAL_HOST_ALIASES,
    _parse_retry_after_header,
    _safe_get,
    _social_key_fingerprint,
    build_empty_social_stats,
    build_social_result,
    choose_preferred_social_attempt,
    count_social_citations,
    count_social_results,
    effective_social_fallback_threshold,
    extract_social_upstream_error,
    has_social_fallback,
    is_supported_social_result_url,
    looks_synthetic_social_status_id,
    mask_secret,
    normalize_citation,
    normalize_result_item,
    normalize_social_match_url,
    redact_secret_text,
    should_retry_social_with_fallback,
    social_attempt_http_exception,
    unwrap_social_tokens_payload,
)

logger = logging.getLogger(__name__)

# 模型默认值统一从 mysearch 侧的 registry 派生，避免 retired 模型再次出现时
# proxy 与 mysearch 双源漂移。运行时若用户设置了 SOCIAL_GATEWAY_MODEL /
# SOCIAL_GATEWAY_FALLBACK_MODEL，仍以显式 env 为准。
try:
    from mysearch.config import _BUILTIN_GROK_MODELS, _resolve_grok_models
except ImportError:  # pragma: no cover - 极端隔离部署兜底
    _BUILTIN_GROK_MODELS = None  # type: ignore[assignment]
    _resolve_grok_models = None  # type: ignore[assignment]

try:
    from mysearch.grok_model_refresh import (
        merge_candidates,
        choose_probe_candidates,
        select_measured_models,
        summarize_model_probes,
        update_probe_history,
        MODEL_PROBE_INTERVAL_SECONDS,
        MODEL_PROBE_LIMIT,
        MODEL_PROBE_TIMEOUT_SECONDS,
        MODEL_PROBE_VERSION,
        PROBE_QUERIES,
    )
except ImportError:  # pragma: no cover - 极端隔离部署兜底
    merge_candidates = None  # type: ignore[assignment]
    select_measured_models = None  # type: ignore[assignment]
    # 预算常量在导入块之外仍被引用（探测预算、外层 wait_for），必须给兜底值，
    # 否则隔离部署下 import 阶段就 NameError。
    MODEL_PROBE_LIMIT = 8  # type: ignore[assignment]
    MODEL_PROBE_TIMEOUT_SECONDS = 90  # type: ignore[assignment]

# 模型目录默认24h同步，真实搜索每6h评测；达到跨轮门槛后才更新主备。
# 设为0同时关闭自动同步与评测，手动管理入口仍可调用。
try:
    SOCIAL_MODEL_REFRESH_TTL_SECONDS = max(
        0, int(os.environ.get("SOCIAL_MODEL_REFRESH_TTL_SECONDS", "86400"))
    )
except (TypeError, ValueError):
    SOCIAL_MODEL_REFRESH_TTL_SECONDS = 86400

# 一轮"同步目录 + 逐个探测"的总预算。必须容得下 MODEL_PROBE_LIMIT 个候选各自
# 用满 MODEL_PROBE_TIMEOUT_SECONDS，否则末尾候选会因外层 wait_for 被整体取消，
# 连已完成的样本都写不回历史。探测循环另按剩余时间提前收尾。
SOCIAL_MODEL_REFRESH_BUDGET_SECONDS = max(
    60, MODEL_PROBE_LIMIT * MODEL_PROBE_TIMEOUT_SECONDS + 60
)


def _root_of_upstream(base_url):
    """把上游 base_url 归一为站点根，供拼接 `/v1/models`、`/api/admin/v1/...` 用。

    `social_upstream_base_url` 常带 `/v1` 后缀，而上面两类路径各自已含完整前缀；
    保留 `/v1` 再拼会得到 `/v1/v1/models` 这类双前缀地址。
    """
    normalized = str(base_url or "").strip().rstrip("/")
    for suffix in ("/v1/responses", "/v1/models", "/v1", "/responses"):
        if normalized.endswith(suffix):
            return normalized[: -len(suffix)].rstrip("/")
    return normalized


# Model catalog/probe HTTP adapters live in ``social_models``; these wrappers
# keep ``server.http_client`` / ``server.fetch_social_upstream_json`` /
# ``server.fetch_social_admin_v3_json`` patchable at call time.
async def fetch_social_upstream_json(root_base, path, api_key, timeout=30.0):
    return await social_models.fetch_social_upstream_json(
        root_base, path, api_key, http_client, timeout=timeout
    )


async def probe_social_model(root_base, api_key, model_id, timeout=None, query=None):
    return await social_models.probe_social_model(
        root_base, api_key, model_id, http_client, timeout=timeout, query=query
    )


async def sync_social_upstream_models(config, access_token):
    return await social_models.sync_social_upstream_models(config, access_token, http_client)


async def collect_social_model_candidates(config, root_base, api_key, access_token):
    return await social_models.collect_social_model_candidates(
        config,
        root_base,
        api_key,
        access_token,
        http_client,
        fetch_admin_v3_json=fetch_social_admin_v3_json,
        fetch_upstream_json=fetch_social_upstream_json,
    )


def _is_social_model_refresh_stale():
    """评测每6h一次，包括失败轮次；TTL=0同时关闭同步与评测。"""
    if SOCIAL_MODEL_REFRESH_TTL_SECONDS <= 0:
        return False
    state = get_social_model_selection_state()
    last_attempt = state.get("last_probe_attempt_at", state.get("last_probe_at"))
    if last_attempt:
        return time.time() - last_attempt >= MODEL_PROBE_INTERVAL_SECONDS
    synced_at = get_setting_text("social_model_refreshed_at", "")
    if not synced_at:
        return True
    try:
        parsed = datetime.fromisoformat(synced_at.replace("Z", "+00:00"))
    except ValueError:
        return True
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - parsed).total_seconds() >= SOCIAL_MODEL_REFRESH_TTL_SECONDS


def get_social_model_selection_state():
    raw = get_setting_text("social_model_selection_state", "")
    if not raw:
        return {}
    state = json.loads(raw)
    if not isinstance(state, dict) or state.get("version") != 1:
        raise ValueError("Invalid social model selection state; configuration preserved")
    return state


async def probe_and_refresh_social_models(force_sync=False):
    if select_measured_models is None:
        return {"ok": False, "reason": "refresh module unavailable"}
    # 原生文件锁覆盖同一数据卷的多个 worker；退出/取消/崩溃均释放，不持有 SQLite 写锁等网络。
    with open(db.get_db_path() + ".model-refresh.lock", "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {"ok": False, "reason": "refresh_already_running"}
        try:
            return await asyncio.wait_for(
                _probe_and_refresh_social_models(force_sync),
                timeout=SOCIAL_MODEL_REFRESH_BUDGET_SECONDS,
            )
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


async def _probe_and_refresh_social_models(force_sync):
    config = get_runtime_social_config()
    if config.get("mode") != "upstream":
        return {"ok": False, "reason": "model discovery requires upstream mode"}
    root_base = _root_of_upstream(config.get("upstream_base_url"))
    keys = _ordered_social_upstream_keys(parse_secret_values(config.get("upstream_api_key")))
    if not root_base or not keys:
        return {"ok": False, "reason": "social upstream not configured or keys unavailable"}
    if config.get("upstream_responses_path") != "/responses":
        return {"ok": False, "reason": "model probing requires /v1/responses"}
    expected = {key: db.get_setting(key) for key in (
        "social_mode", "social_upstream_base_url", "social_upstream_responses_path",
        "social_upstream_api_key", "social_admin_base_url", "social_admin_username",
        "social_admin_password", "social_model", "social_fallback_model",
    )}
    api_key = keys[0]
    now = time.time()
    scope = hashlib.sha256(json.dumps({key: config.get(key) for key in (
        "mode", "upstream_base_url", "upstream_responses_path", "upstream_api_key", "admin_base_url",
    )}, sort_keys=True).encode()).hexdigest()
    state = get_social_model_selection_state()
    if state.get("scope") != scope:
        state = {"version": 1, "scope": scope, "history": {}}
    # 开始即记录尝试时间；中断或总预算超时也不会每30分钟重打一轮。
    state["last_probe_attempt_at"] = now
    state["reason"] = "probe_in_progress_or_interrupted"
    if not db.set_settings({"social_model_selection_state": json.dumps(state)}, expected=expected):
        return {"ok": False, "reason": "configuration_changed_during_probe"}
    sync_due = force_sync or now - state.get("last_sync_attempt_at", 0) >= SOCIAL_MODEL_REFRESH_TTL_SECONDS
    warnings = []
    access_token = ""
    if config.get("admin_username") and config.get("admin_password"):
        try:
            access_token = await get_social_admin_v3_access_token(config)
        except (RuntimeError, httpx.HTTPError):
            warnings.append("admin_login_failed")
    if sync_due:
        state["last_sync_attempt_at"] = now
        state["sync"] = {"ok": False, "reason": "admin_not_configured"}
        if access_token:
            try:
                state["sync"] = await sync_social_upstream_models(config, access_token)
                state["last_sync_at"] = time.time()
            except (RuntimeError, ValueError, httpx.HTTPError, asyncio.TimeoutError) as exc:
                state["sync"] = {"ok": False, "reason": f"sync_failed:{type(exc).__name__}"}
    if not state.get("sync", {}).get("ok"):
        warnings.append("upstream_sync_not_successful")

    try:
        candidates, catalog_warnings = await collect_social_model_candidates(config, root_base, api_key, access_token)
        warnings.extend(catalog_warnings)
    except (RuntimeError, ValueError, httpx.HTTPError) as exc:
        candidates = []
        warnings.append(f"catalog_failed:{type(exc).__name__}")
    current, fallback = config["model"], config["fallback_model"]
    # Catalog omissions cannot prove a configured model is gone; verify it by searching.
    candidates = merge_candidates(candidates, [current, fallback])
    history = update_probe_history(state.get("history", {}), [], now)
    probes = []
    # 同轮全部候选用同一题目，轮次之间轮换，避免靠单一热门查询选模型。
    query_index = int(state.get("round", 0)) % len(PROBE_QUERIES)
    # 按剩余总预算收尾：宁可少测几个候选，也不让外层 wait_for 取消整轮，
    # 否则这一轮已经拿到的样本全部丢失。
    probe_deadline = time.monotonic() + max(
        0.0, SOCIAL_MODEL_REFRESH_BUDGET_SECONDS - (time.time() - now) - 5
    )
    for model_id in choose_probe_candidates(candidates, history, current, fallback):
        remaining = probe_deadline - time.monotonic()
        if remaining <= 0:
            warnings.append("probe_budget_exhausted")
            break
        ok, evidence = await probe_social_model(
            root_base, api_key, model_id,
            timeout=min(MODEL_PROBE_TIMEOUT_SECONDS, remaining),
            query=PROBE_QUERIES[query_index],
        )
        probes.append({"model": model_id, **evidence, "search_capable": ok,
                       "query_index": query_index, "probe_version": MODEL_PROBE_VERSION})
        # 只有**凭证级**故障才该中止整轮：auth_rejected 说明 key 不可用，后续
        # 模型必然同样失败。模型作用域的额度耗尽（model_quota_exhausted）只影响
        # 该模型，继续测其他候选；否则当前模型一旦 429，整轮探测就只剩它一个样本。
        if evidence.get("reason") in {"rate_limited", "auth_rejected"}:
            break
    finished = time.time()
    history = update_probe_history(history, probes, finished)
    ranking = summarize_model_probes(history, candidates, finished)
    primary, backup, reason = select_measured_models(ranking, current, fallback)
    if not any(probe["search_capable"] for probe in probes):
        primary, backup, reason = current, fallback, "insufficient_search_evidence"
    changed = (primary, backup) != (current, fallback)
    state.update({
        "probe_version": MODEL_PROBE_VERSION,
        "history": history, "ranking": ranking, "probes": probes, "warnings": warnings,
        "last_probe_at": finished, "round": state.get("round", 0) + 1,
        "primary": primary, "fallback": backup, "reason": reason,
    })
    # 管理员若在长探测期间改过接线或手动模型，本轮绝不覆盖；下轮按新配置重新采样。
    if get_runtime_social_config() != config:
        return {"ok": False, "reason": "configuration_changed_during_probe", "probes": probes}
    values = {"social_model_selection_state": json.dumps(state)}
    if reason != "insufficient_search_evidence":
        values.update({
            "social_model": primary, "social_fallback_model": backup,
            "social_model_refreshed_at": datetime.now(timezone.utc).isoformat(),
        })
    if not db.set_settings(values, expected=expected):
        return {"ok": False, "reason": "configuration_changed_during_probe", "probes": probes}
    if changed:
        reset_social_gateway_cache()
        reset_stats_cache()
        logger.warning("social measured models: %s -> %s (fallback %s -> %s)", current, primary, fallback, backup)
    return {"ok": bool(probes), "changed": changed, **{key: value for key, value in state.items() if key not in {"history", "scope"}}}


ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin")
ADMIN_SESSION_COOKIE = os.environ.get("ADMIN_SESSION_COOKIE", "mysearch_proxy_session")
try:
    ADMIN_SESSION_MAX_AGE = max(300, int(os.environ.get("ADMIN_SESSION_MAX_AGE", "2592000")))
except (TypeError, ValueError):
    ADMIN_SESSION_MAX_AGE = 2592000
MYSEARCH_PROXY_BOOTSTRAP_TOKEN = os.environ.get("MYSEARCH_PROXY_BOOTSTRAP_TOKEN", "").strip()
MYSEARCH_PROXY_KEY_UPLOAD_TOKEN = os.environ.get("MYSEARCH_PROXY_KEY_UPLOAD_TOKEN", "").strip()

# r6 C1 / C2: 弱默认值启动告警。默认 `admin` / `change-me` / `change-me-bootstrap-token`
# 在公网暴露的实例会被立即劫持。这里只 warn 不 fail——dev 环境仍可用，
# 生产部署看到 warn 应立即覆盖。
_KNOWN_WEAK_PASSWORDS = {"admin", "change-me", "password", "123456"}
_KNOWN_WEAK_BOOTSTRAP_TOKENS = {"change-me", "change-me-bootstrap-token", "bootstrap-token", "123456"}
_MYSEARCH_WEAK_DEFAULTS = []
if ADMIN_PASSWORD in _KNOWN_WEAK_PASSWORDS:
    _MYSEARCH_WEAK_DEFAULTS.append(f"ADMIN_PASSWORD={ADMIN_PASSWORD}（已知弱默认）")
if MYSEARCH_PROXY_BOOTSTRAP_TOKEN in _KNOWN_WEAK_BOOTSTRAP_TOKENS:
    _MYSEARCH_WEAK_DEFAULTS.append("MYSEARCH_PROXY_BOOTSTRAP_TOKEN=<weak-default>（已知弱默认）")
if MYSEARCH_PROXY_KEY_UPLOAD_TOKEN in _KNOWN_WEAK_BOOTSTRAP_TOKENS:
    _MYSEARCH_WEAK_DEFAULTS.append("MYSEARCH_PROXY_KEY_UPLOAD_TOKEN=<weak-default>（已知弱默认）")
if _MYSEARCH_WEAK_DEFAULTS:
    print(
        "\n!!! [MySearch Proxy security] 检测到弱默认凭证，公网暴露的实例会被劫持：\n  - "
        + "\n  - ".join(_MYSEARCH_WEAK_DEFAULTS)
        + "\n  生产部署请显式覆盖这些 env，dev 环境可忽略本提示。\n",
        flush=True,
    )
FIRECRAWL_API_BASE = "https://api.firecrawl.dev"
EXA_API_BASE = "https://api.exa.ai"

#: Firecrawl 的 crawl job 绑定创建它的那个 key；状态查询用别的 key 会得到
#: `404 Job not found`。不记住归属，代理就只能从池头逐个试 —— 473 个 key ×
#: ~400ms ≈ 190s，必然超时（loop56 crawl-map-02）。这里记 `job_id -> key`，
#: 状态查询优先命中；映射是**优化而非必需**，miss 时仍回退池遍历。
CRAWL_JOB_KEY_TTL_SECONDS = 3600
CRAWL_JOB_KEY_MAX_ENTRIES = 512
_crawl_job_keys: dict[str, tuple[str, float]] = {}
_crawl_job_keys_lock = threading.Lock()
#: 兼容既有测试的别名（`self.server.crawl_job_keys`）。
crawl_job_keys = _crawl_job_keys


def _remember_crawl_job_key(path: str, method: str, payload: object, upstream_key: str) -> None:
    """创建 crawl 成功后记下 job 归属；其他路径不动。"""
    if not upstream_key or not isinstance(payload, dict):
        return
    normalized = path.strip("/")
    if method.upper() != "POST" or normalized != "v2/crawl":
        return
    job_id = payload.get("id")
    if not isinstance(job_id, str) or not job_id:
        return
    now = time.monotonic()
    with _crawl_job_keys_lock:
        if len(_crawl_job_keys) >= CRAWL_JOB_KEY_MAX_ENTRIES:
            expired = [k for k, (_, exp) in _crawl_job_keys.items() if exp <= now]
            for k in expired:
                del _crawl_job_keys[k]
            while len(_crawl_job_keys) >= CRAWL_JOB_KEY_MAX_ENTRIES:
                _crawl_job_keys.pop(next(iter(_crawl_job_keys)))
        _crawl_job_keys[job_id] = (upstream_key, now + CRAWL_JOB_KEY_TTL_SECONDS)


def _preferred_crawl_job_key(job_id: str) -> str:
    """返回该 job 的属主 key；没有映射或已过期时返回空串。"""
    now = time.monotonic()
    with _crawl_job_keys_lock:
        entry = _crawl_job_keys.get(job_id)
        if entry is None:
            return ""
        key, expires_at = entry
        if expires_at <= now:
            del _crawl_job_keys[job_id]
            return ""
        return key


try:
    USAGE_SYNC_CONCURRENCY = max(1, int(os.environ.get("USAGE_SYNC_CONCURRENCY", "4")))
except (TypeError, ValueError):
    USAGE_SYNC_CONCURRENCY = 4
DASHBOARD_AUTO_SYNC_ON_STATS = os.environ.get("DASHBOARD_AUTO_SYNC_ON_STATS", "0").strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}
try:
    STATS_CACHE_TTL_SECONDS = max(0, int(os.environ.get("STATS_CACHE_TTL_SECONDS", "8")))
except (TypeError, ValueError):
    STATS_CACHE_TTL_SECONDS = 8
DASHBOARD_BACKGROUND_SYNC_ON_STATS = os.environ.get(
    "DASHBOARD_BACKGROUND_SYNC_ON_STATS",
    "1",
).strip().lower() in {"1", "true", "yes", "on"}
try:
    DASHBOARD_BACKGROUND_SYNC_MIN_INTERVAL_SECONDS = max(
        10,
        int(os.environ.get("DASHBOARD_BACKGROUND_SYNC_MIN_INTERVAL_SECONDS", "45")),
    )
except (TypeError, ValueError):
    DASHBOARD_BACKGROUND_SYNC_MIN_INTERVAL_SECONDS = 45
SERVICE_LABELS = {
    "tavily": "Tavily",
    "firecrawl": "Firecrawl",
    "exa": "Exa",
    "mysearch": "MySearch",
}
# 控制台「用量趋势」卡一次取 60 天（UTC 日）：前端按 7 / 14 / 30 天切片，
# 并拿紧邻的等长上一周期算环比（如 14 天窗口对比前 14 天）。
USAGE_TREND_DAYS = 60
# 控制台「用量趋势」卡的「24 小时」视图：一次取 48 个 UTC 小时桶，前端显示最近 24 小时，
# 并用紧邻的前 24 小时算「较前 24 小时」环比。
USAGE_HOURLY_HOURS = 48
# 控制台总览「活跃度热力图」：近 28 天的 7×24（UTC 星期 × 小时）分布，前端换算成本地时区。
USAGE_HEATMAP_DAYS = 28
# 控制台「最近调用」卡：近 7 天、最多 10 条本地 usage_logs。
RECENT_USAGE_HOURS = 168
RECENT_USAGE_LIMIT = 10
# 控制台总览「失败原因」：近 7 天失败调用按 (service, failure_reason) 取前 5。
USAGE_FAILURE_HOURS = 168
USAGE_FAILURE_LIMIT = 5
# 进程启动时间（UTC 时间戳），供 /api/system 报告运行时长。
APP_STARTED_AT = time.time()

@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    _load_social_upstream_key_schedule()
    model_refresh_task = asyncio.create_task(_social_model_refresh_loop())
    try:
        yield
    finally:
        model_refresh_task.cancel()
        try:
            await model_refresh_task
        except asyncio.CancelledError:
            pass
        await http_client.aclose()


async def _social_model_refresh_loop():
    """周期性探测上游可用模型并写回配置。

    从未刷新过则首次启动触发；每30分钟检查6h评测周期与目录同步TTL。
    任何失败都不应影响主服务，因此整轮包在 try/except 里。
    """
    # 让服务先完成启动；探测是慢操作，不该拖慢 readiness。
    await asyncio.sleep(30)
    while True:
        try:
            if _is_social_model_refresh_stale():
                result = await probe_and_refresh_social_models()
                if not result.get("ok"):
                    logger.warning("social model refresh skipped: %s", result.get("reason"))
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("social model refresh failed: %s", exc)
        # 每 30 分钟醒来检查一次 TTL；真正的刷新频率由 TTL 决定。
        await asyncio.sleep(1800)


class VersionedStaticFiles(StaticFiles):
    """带 ?v= 版本串的静态资源允许浏览器长期缓存；没有版本串时保持默认协商缓存。"""

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        if response.status_code == 200 and b"v=" in (scope.get("query_string") or b""):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


app = FastAPI(title="MySearch Proxy", lifespan=lifespan)
app.mount("/static", VersionedStaticFiles(directory=os.path.join(os.path.dirname(__file__), "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))
http_client = httpx.AsyncClient(timeout=httpx.Timeout(max(120, SOCIAL_GATEWAY_TIMEOUT_SECONDS), connect=10.0), limits=httpx.Limits(max_connections=20, max_keepalive_connections=10))


# Thin wrappers keep the historical patch points (``server.http_client`` /
# ``server._post_tavily_with_gateway_fallback``) while the implementation lives
# in ``tavily_upstream`` with an explicit transport parameter.
async def _post_tavily_with_gateway_fallback(*, base_url, path, api_key, payload, effective_mode):
    return await tavily_upstream.post_tavily_with_gateway_fallback(
        base_url=base_url,
        path=path,
        api_key=api_key,
        payload=payload,
        effective_mode=effective_mode,
        client=http_client,
    )


async def fetch_tavily_upstream_summary(config):
    return await tavily_upstream.fetch_tavily_upstream_summary(config, http_client)


async def probe_tavily_connection(config, active_keys):
    return await tavily_upstream.probe_tavily_connection(config, active_keys, http_client)


# Same pattern for the social admin cluster (``social_admin``): thin wrappers
# resolve ``server.http_client`` at call time so swapping the transport in tests
# keeps working, and the v3 state fetcher stays patchable on the server module.
async def get_social_admin_v3_access_token(config):
    return await social_admin.get_social_admin_v3_access_token(config, http_client)


async def fetch_social_admin_v3_json(config, path, access_token):
    return await social_admin.fetch_social_admin_v3_json(config, path, access_token, http_client)


async def fetch_social_admin_v3_state(config):
    return await social_admin.fetch_social_admin_v3_state(config, http_client)


async def resolve_social_gateway_state_for_config(config):
    return await social_admin.resolve_social_gateway_state_for_config(
        config,
        http_client,
        fetch_v3_state=fetch_social_admin_v3_state,
    )


social_gateway_state_cache = {"expires_at": 0.0, "value": None}
social_gateway_state_generation = 0
social_upstream_key_schedule = {}
social_upstream_key_generation = 0
social_upstream_key_cursor = 0
social_upstream_key_lock = threading.Lock()
social_gateway_state_lock = None
social_gateway_state_lock_loop = None
STATS_SECTIONS = (*db.SUPPORTED_SERVICES, "mysearch", "social")
stats_payload_cache = {}
stats_payload_generation = 0
stats_payload_locks = {}
stats_payload_lock_loop = None
background_sync_tasks = {}
background_sync_last_started = {}
background_sync_lock = None
background_sync_lock_loop = None


class DiagnosticMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        try:
            request_scope = diagnostics.scope_from_headers(Headers(scope=scope))
        except ValueError:
            response = JSONResponse(status_code=400, content={"detail": "Invalid diagnostic headers"})
            return await response(scope, receive, send)
        context = diagnostics.current_scope.set(request_scope)
        try:
            await self.app(scope, receive, send)
        finally:
            diagnostics.current_scope.reset(context)
            if request_scope.attempts:
                try:
                    # Flush after the route's finally, including cancelled physical sends.
                    with anyio.CancelScope(shield=True):
                        await anyio.to_thread.run_sync(_diagnostic_db_call, db.save_request_attempts, request_scope.attempts)
                except Exception as exc:
                    logger.warning("diagnostic_attempt_write_failed:%s", type(exc).__name__)


app.add_middleware(DiagnosticMiddleware)
# 控制台首屏约 370KB 未压缩（console.js 245KB + console.css 89KB + HTML），gzip 后约 81KB；
# 小于 1KB 的响应不压缩。proxy 无流式响应，不存在与 SSE 冲突的问题。
app.add_middleware(GZipMiddleware, minimum_size=1024)


def get_social_gateway_state_lock():
    global social_gateway_state_lock, social_gateway_state_lock_loop
    loop = asyncio.get_running_loop()
    if social_gateway_state_lock is None or social_gateway_state_lock_loop is not loop:
        social_gateway_state_lock = asyncio.Lock()
        social_gateway_state_lock_loop = loop
    return social_gateway_state_lock


def get_stats_payload_lock(sections):
    global stats_payload_lock_loop
    loop = asyncio.get_running_loop()
    if stats_payload_lock_loop is not loop:
        stats_payload_locks.clear()
        stats_payload_lock_loop = loop
    return stats_payload_locks.setdefault(sections, asyncio.Lock())


def get_background_sync_lock():
    global background_sync_lock, background_sync_lock_loop
    loop = asyncio.get_running_loop()
    if background_sync_lock is None or background_sync_lock_loop is not loop:
        background_sync_lock = asyncio.Lock()
        background_sync_lock_loop = loop
    return background_sync_lock


def get_admin_password():
    return (db.get_setting("admin_password", ADMIN_PASSWORD) or "").strip()


def build_admin_session_token(password):
    return hmac.new(
        password.encode("utf-8"),
        b"mysearch-proxy-session-v1",
        hashlib.sha256,
    ).hexdigest()


def has_valid_admin_session(request: Request):
    token = (request.cookies.get(ADMIN_SESSION_COOKIE) or "").strip()
    if not token:
        return False
    expected = build_admin_session_token(get_admin_password())
    return hmac.compare_digest(token, expected)


def apply_admin_session_cookie(response: Response, request: Request, password: str):
    response.set_cookie(
        ADMIN_SESSION_COOKIE,
        build_admin_session_token(password),
        max_age=ADMIN_SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
        path="/",
    )


def clear_admin_session_cookie(response: Response):
    response.delete_cookie(ADMIN_SESSION_COOKIE, path="/")


def get_service(service_value, default="tavily"):
    try:
        return db.normalize_service(service_value or default)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


def get_token_service(service_value, default="tavily"):
    try:
        return db.normalize_token_service(service_value or default)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


def is_key_schedulable(key):
    if not key.get("active") or not db.key_supports_operation(key):
        return False
    schedule_until = str(key.get("schedule_until") or "").strip()
    if not schedule_until:
        return True
    try:
        return datetime.fromisoformat(schedule_until) <= datetime.now(timezone.utc)
    except (TypeError, ValueError):
        return False


def reset_social_gateway_cache(*, clear_key_schedule=False):
    global social_gateway_state_generation, social_upstream_key_cursor, social_upstream_key_generation
    social_gateway_state_generation += 1
    social_gateway_state_cache["expires_at"] = 0.0
    social_gateway_state_cache["value"] = None
    if clear_key_schedule:
        with social_upstream_key_lock:
            social_upstream_key_schedule.clear()
            social_upstream_key_generation += 1
            social_upstream_key_cursor = 0
            db.set_setting("social_upstream_key_schedule", "{}")
    _clear_social_admin_session()


def reset_stats_cache():
    global stats_payload_generation
    stats_payload_generation += 1
    stats_payload_cache.clear()


def record_admin_event(action, target="", detail=""):
    try:
        db.record_admin_event(action, target, detail)
    except Exception as exc:  # 审计记录失败不应阻断管理操作
        logger.warning("record_admin_event failed: action=%s error=%s", action, exc)


# ═══ Auth helpers ═══

def verify_admin(request: Request):
    auth = request.headers.get("Authorization", "")
    password = request.headers.get("X-Admin-Password", "")
    pwd = get_admin_password()
    if not pwd:
        raise HTTPException(status_code=500, detail="Admin password not configured")
    # r6 C4: 用 hmac.compare_digest 替代 `==`，恒定时间比较，防侧信道。
    bearer_expected = f"Bearer {pwd}"
    bearer_ok = bool(auth) and hmac.compare_digest(auth, bearer_expected)
    password_ok = bool(password) and hmac.compare_digest(password, pwd)
    if bearer_ok or password_ok or has_valid_admin_session(request):
        return True
    raise HTTPException(status_code=401, detail="Unauthorized")


def verify_key_upload(request: Request):
    expected = MYSEARCH_PROXY_KEY_UPLOAD_TOKEN.strip()
    provided = request.headers.get("X-Key-Upload-Token", "").strip()
    if expected and provided and hmac.compare_digest(provided, expected):
        if expected in _KNOWN_WEAK_BOOTSTRAP_TOKENS:
            raise HTTPException(status_code=503, detail="Key upload token uses an unsafe default")
        return True
    return verify_admin(request)


def verify_mysearch_bootstrap(request: Request):
    expected = MYSEARCH_PROXY_BOOTSTRAP_TOKEN.strip()
    if not expected:
        raise HTTPException(status_code=404, detail="Bootstrap endpoint is disabled")
    if expected in _KNOWN_WEAK_BOOTSTRAP_TOKENS:
        raise HTTPException(status_code=503, detail="Bootstrap token uses an unsafe default")

    provided = request.headers.get("X-Bootstrap-Token", "").strip()
    auth = request.headers.get("Authorization", "").strip()
    if auth.startswith("Bearer "):
        provided = auth[7:].strip() or provided

    if provided and hmac.compare_digest(provided, expected):
        return True
    raise HTTPException(status_code=401, detail="Unauthorized")


def extract_token(request: Request, body: dict = None):
    """从请求中提取代理 token。"""
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:].strip()
    x_api_key = request.headers.get("x-api-key", "")
    if x_api_key.strip():
        return x_api_key.strip()
    if body and isinstance(body.get("api_key"), str) and body["api_key"]:
        return body["api_key"]
    return None


def build_social_upstream_visibility(state):
    upstream_api_keys = state.get("upstream_api_keys") or []
    available_upstream_api_keys = _available_social_upstream_keys(upstream_api_keys)
    upstream_api_key_count = len(upstream_api_keys)
    upstream_available_key_count = len(available_upstream_api_keys)
    upstream_unavailable_key_count = max(0, upstream_api_key_count - upstream_available_key_count)
    accepted_token_count = len(state.get("accepted_tokens") or [])
    recovery = _social_model_recovery(state)
    can_proxy_search = bool(
        available_upstream_api_keys and state.get("accepted_tokens")
        and not recovery["retry_after_seconds"]
    )
    if state.get("mode") == "local":
        if can_proxy_search:
            level = "basic"
            detail = "当前为本地模式，仅使用本地 Social/X Key 池，不读取上游管理后台。"
        elif upstream_api_key_count and not upstream_available_key_count:
            level = "partial"
            detail = "本地 Social/X Key 池已全部被限流或隔离，请等待冷却或手工替换。"
        elif upstream_api_key_count or accepted_token_count:
            level = "partial"
            detail = "本地模式只解析到部分鉴权信息，尚不能稳定转发搜索。"
        else:
            level = "none"
            detail = "本地模式尚未配置 Social/X Key 或客户端 token。"
    elif state.get("admin_connected"):
        level = "full"
        if state.get("admin_api_version") == "v3":
            detail = "已连接 grok2api v3 管理 API，可展示账号可用性与请求统计。"
        else:
            detail = "已通过 legacy admin 接口拉取配置与 token 池，可展示完整上游 token 统计。"
    elif can_proxy_search:
        level = "basic"
        detail = "当前只拿到了基础接线信息，可确认上游 key 与客户端 token 数量，但还没有后台 token 详情。"
    elif upstream_api_key_count and not upstream_available_key_count:
        level = "partial"
        detail = "上游 key 已全部被限流或隔离，请等待冷却或手工替换 key 池。"
    elif upstream_api_key_count or accepted_token_count:
        level = "partial"
        detail = "当前只解析到部分鉴权信息，尚不能稳定转发搜索。"
    else:
        level = "none"
        detail = "当前还没有拿到可用于上游搜索的基础鉴权信息。"
    if recovery["retry_after_seconds"]:
        detail = "上游模型额度暂不可用；冷却结束后自动探测恢复，连接 Key 未禁用。"
    return {
        "level": level,
        "detail": detail,
        "can_proxy_search": can_proxy_search,
        "model_recovery": recovery,
        "upstream_api_key_count": upstream_api_key_count,
        "upstream_available_key_count": upstream_available_key_count,
        "upstream_unavailable_key_count": upstream_unavailable_key_count,
        "upstream_unavailable_reasons": _social_upstream_key_reasons(upstream_api_keys),
        "accepted_token_count": accepted_token_count,
        "admin_connected": bool(state.get("admin_connected")),
        "token_source": state.get("token_source") or "not_configured",
    }


async def resolve_social_gateway_state(force=False):
    now = time.time()
    cached = social_gateway_state_cache.get("value")
    if not force and cached and social_gateway_state_cache.get("expires_at", 0) > now:
        return cached

    async with get_social_gateway_state_lock():
        now = time.time()
        cached = social_gateway_state_cache.get("value")
        if not force and cached and social_gateway_state_cache.get("expires_at", 0) > now:
            return cached

        while True:
            generation = social_gateway_state_generation
            config = get_runtime_social_config()
            state = await resolve_social_gateway_state_for_config(config)
            if generation != social_gateway_state_generation:
                continue
            social_gateway_state_cache["value"] = state
            social_gateway_state_cache["expires_at"] = time.time() + state["cache_ttl_seconds"]
            return state


def verify_social_gateway_token(token_value, accepted_tokens):
    if token_value:
        token_row = db.get_token_by_value(token_value)
        if token_row and token_row["service"] == "mysearch":
            diagnostics.bind_token(token_row)
            return token_row
    if not accepted_tokens:
        raise HTTPException(status_code=503, detail="Social gateway is not configured")
    if not token_value:
        raise HTTPException(status_code=401, detail="Missing API token")
    matched = False
    for expected in accepted_tokens:
        if hmac.compare_digest(token_value, expected):
            matched = True
    if not matched:
        raise HTTPException(status_code=401, detail="Invalid token")
    diagnostics.bind_token(None)
    return None


def get_token_row_or_401(token_value, service):
    if not token_value:
        raise HTTPException(status_code=401, detail="Missing API token")
    token_row = db.get_token_by_value(token_value)
    if not token_row or token_row["service"] not in {service, "mysearch"}:
        raise HTTPException(status_code=401, detail="Invalid token")
    diagnostics.bind_token(token_row)
    return token_row


async def fetch_remote_usage_tavily(key_value):
    resp = await http_client.get(
        f"{TAVILY_API_BASE}/usage",
        headers={"Authorization": f"Bearer {key_value}"},
    )
    if resp.status_code >= 400:
        detail = ""
        try:
            payload = resp.json()
            detail = payload.get("detail") or payload.get("message") or ""
        except Exception:
            detail = resp.text.strip()
        detail = redact_secret_text(detail, key_value)[:200] if detail else f"HTTP {resp.status_code}"
        raise HTTPException(status_code=resp.status_code, detail=detail)
    try:
        result = resp.json()
    except Exception:
        raise HTTPException(status_code=502, detail="Tavily usage API returned non-JSON response")
    if not isinstance(result, dict):
        raise HTTPException(status_code=502, detail="Tavily usage API returned non-dict JSON response")
    return result


async def fetch_remote_usage_firecrawl(key_value):
    headers = {"Authorization": f"Bearer {key_value}"}
    current_resp, history_resp = await asyncio.gather(
        http_client.get(f"{FIRECRAWL_API_BASE}/v2/team/credit-usage", headers=headers),
        http_client.get(
            f"{FIRECRAWL_API_BASE}/v2/team/credit-usage/historical",
            params={"byApiKey": "true"},
            headers=headers,
        ),
    )

    for resp in (current_resp, history_resp):
        if resp.status_code >= 400:
            detail = redact_secret_text(resp.text.strip(), key_value)[:200] or f"HTTP {resp.status_code}"
            raise HTTPException(status_code=resp.status_code, detail=detail)

    try:
        return {
            "current": current_resp.json(),
            "historical": history_resp.json(),
        }
    except Exception:
        raise HTTPException(status_code=502, detail="Firecrawl usage API returned non-JSON response")


async def sync_usage_for_key_row(key_row):
    service = key_row.get("service") or "tavily"
    sync_started_at = datetime.now(timezone.utc).isoformat()
    try:
        if service == "firecrawl":
            payload = await fetch_remote_usage_firecrawl(key_row["key"])
        else:
            payload = await fetch_remote_usage_tavily(key_row["key"])

        normalized = normalize_usage_payload(service, payload)
        db.update_key_remote_usage(
            key_row["id"],
            key_used=normalized["key_used"],
            key_limit=normalized["key_limit"],
            key_remaining=normalized["key_remaining"],
            account_plan=normalized["account_plan"],
            account_used=normalized["account_used"],
            account_limit=normalized["account_limit"],
            account_remaining=normalized["account_remaining"],
            sync_started_at=sync_started_at,
        )
        return {"key_id": key_row["id"], "status": "synced"}
    except HTTPException as exc:
        safe_detail = redact_secret_text(exc.detail, key_row.get("key"))[:200]
        db.update_key_remote_usage_error(key_row["id"], safe_detail)
        return {"key_id": key_row["id"], "status": "error", "detail": safe_detail}
    except Exception as exc:
        logger.warning("usage sync failed for key %s: %s", key_row["id"], exc)
        safe_detail = f"sync failed: {type(exc).__name__}"
        db.update_key_remote_usage_error(key_row["id"], safe_detail[:200])
        return {"key_id": key_row["id"], "status": "error", "detail": safe_detail}


async def sync_usage_cache(force=False, key_id=None, service=None):
    if service == "exa":
        rows = []
        if key_id is not None:
            row = db.get_key_by_id(key_id)
            if row and row["service"] == "exa":
                rows = [dict(row)]
        else:
            rows = [dict(row) for row in db.get_all_keys("exa")]
        return {
            "requested": len(rows),
            "synced": 0,
            "skipped": len(rows),
            "errors": 0,
            "supported": False,
            "detail": "Exa 当前未接入官方额度同步",
        }

    rows = []
    if key_id is not None:
        row = db.get_key_by_id(key_id)
        if row and (service is None or row["service"] == service):
            rows = [dict(row)]
    else:
        rows = [dict(row) for row in db.get_all_keys(service)]

    if rows and all((row.get("service") or "tavily") == "tavily" for row in rows):
        tavily_config = get_runtime_tavily_config()
        tavily_active_rows = [row for row in rows if row.get("active")]
        if resolve_tavily_runtime_mode(tavily_config, tavily_active_rows)["effective_mode"] == "upstream":
            return {
                "requested": len(rows),
                "synced": 0,
                "skipped": len(rows),
                "errors": 0,
                "supported": False,
                "detail": "当前走 Tavily 上游 Gateway，本地 API Key 池额度同步已停用",
            }

    if not rows:
        return {"requested": 0, "synced": 0, "skipped": 0, "errors": 0}

    to_sync = rows if force else [
        row for row in rows
        if is_usage_sync_stale(row)
        and (row.get("active") or row.get("disabled_reason") in {"quota_exhausted", "pay_as_you_go_limit"})
    ]
    if not to_sync:
        return {"requested": len(rows), "synced": 0, "skipped": len(rows), "errors": 0}

    semaphore = asyncio.Semaphore(USAGE_SYNC_CONCURRENCY)

    async def worker(row):
        async with semaphore:
            return await sync_usage_for_key_row(row)

    results = await asyncio.gather(*(worker(row) for row in to_sync))
    synced = sum(1 for item in results if item["status"] == "synced")
    errors = sum(1 for item in results if item["status"] == "error")
    if synced:
        pool.reload(service)
    return {
        "requested": len(rows),
        "synced": synced,
        "skipped": len(rows) - len(to_sync),
        "errors": errors,
    }


def build_usage_sync_meta_for_dashboard(service, active_keys):
    if service == "tavily" and resolve_tavily_runtime_mode(get_runtime_tavily_config(), active_keys)["effective_mode"] == "upstream":
        return {
            "supported": False,
            "requested": len(active_keys),
            "synced": 0,
            "skipped": len(active_keys),
            "errors": 0,
            "stale_keys": 0,
            "detail": "当前走 Tavily 上游 Gateway，本地 API Key 池额度同步已停用",
        }

    if service == "exa":
        return {
            "supported": False,
            "requested": len(active_keys),
            "synced": 0,
            "skipped": len(active_keys),
            "errors": 0,
            "stale_keys": 0,
            "detail": "Exa 实时额度暂时无法查询",
        }

    stale_keys = sum(1 for key in active_keys if is_usage_sync_stale(key))
    detail = "已启用后台同步，页面优先快速返回。"
    if stale_keys > 0:
        detail = f"检测到 {stale_keys} 个 Key 额度信息较旧，后台会按节流策略刷新。"
    return {
        "supported": True,
        "auto_sync": False,
        "requested": len(active_keys),
        "synced": 0,
        "skipped": len(active_keys),
        "errors": 0,
        "stale_keys": stale_keys,
        "detail": detail,
    }


async def schedule_background_usage_sync(service, active_keys):
    if not DASHBOARD_BACKGROUND_SYNC_ON_STATS:
        return
    if service == "tavily" and resolve_tavily_runtime_mode(get_runtime_tavily_config(), active_keys)["effective_mode"] == "upstream":
        return
    if service == "exa":
        return
    if not active_keys:
        return
    if not any(is_usage_sync_stale(key) for key in active_keys):
        return

    now = time.monotonic()
    async with get_background_sync_lock():
        running = background_sync_tasks.get(service)
        if running and not running.done():
            return
        if running and running.done():
            del background_sync_tasks[service]

        last_started = background_sync_last_started.get(service, 0.0)
        if now - last_started < DASHBOARD_BACKGROUND_SYNC_MIN_INTERVAL_SECONDS:
            return
        background_sync_last_started[service] = now

        async def _run():
            try:
                await sync_usage_cache(force=False, service=service)
            except Exception as exc:
                # 后台同步失败不影响页面主流程，下次节流窗口后再尝试。
                logger.warning("background usage sync failed for %s: %s", service, exc)
            finally:
                reset_stats_cache()

        background_sync_tasks[service] = asyncio.create_task(_run())


def build_real_quota_summary(keys):
    synced_keys = [
        key for key in keys
        if key.get("usage_key_used") is not None or key.get("usage_account_used") is not None
    ]
    total_limit = 0
    total_used = 0
    total_remaining = 0
    key_level_count = 0
    account_fallback_count = 0
    unattributed_account_keys = 0
    accounted_groups = set()
    latest_sync = None
    for key in synced_keys:
        key_limit = key.get("usage_key_limit")
        key_used = key.get("usage_key_used")
        account_limit = key.get("usage_account_limit")
        account_used = key.get("usage_account_used")

        if key_limit is not None and key_used is not None:
            total_limit += key_limit
            total_used += key_used
            key_remaining = key.get("usage_key_remaining")
            if key_remaining is None:
                key_remaining = compute_remaining(key_limit, key_used) or 0
            total_remaining += key_remaining
            key_level_count += 1
        elif account_limit is not None and account_used is not None:
            account_label = (key.get("email") or "").strip().lower()
            if account_label:
                group_id = f"account:{account_label}"
            else:
                group_id = "account:unattributed"
                unattributed_account_keys += 1
            if group_id not in accounted_groups:
                accounted_groups.add(group_id)
                total_limit += account_limit
                total_used += account_used
                acct_remaining = key.get("usage_account_remaining")
                if acct_remaining is None:
                    acct_remaining = compute_remaining(account_limit, account_used) or 0
                total_remaining += acct_remaining
                account_fallback_count += 1

        synced_at = parse_sync_time(key.get("usage_synced_at"))
        if synced_at and (latest_sync is None or synced_at > latest_sync):
            latest_sync = synced_at

    error_count = sum(1 for key in keys if (key.get("usage_sync_error") or "").strip())
    return {
        "synced_keys": len(synced_keys),
        "total_keys": len(keys),
        "total_limit": total_limit,
        "total_used": total_used,
        "total_remaining": total_remaining,
        "error_keys": error_count,
        "last_synced_at": latest_sync.isoformat() if latest_sync else "",
        "key_level_count": key_level_count,
        "account_fallback_count": account_fallback_count,
        "unattributed_account_keys": unattributed_account_keys,
        "account_identity_ambiguous": unattributed_account_keys > 1,
    }


def mask_key_rows(keys):
    # r6 C6: 之前仅追加 key_masked 字段而不删 raw key，导致 GET /api/keys 返回
    # 同时含明文 key + key_masked，admin session 一旦泄漏（如浏览器扩展窃取
    # JSON 响应、log 泄漏 Response）就直接暴露上游凭证。改为追加 + 删除原文。
    for key in keys:
        raw = key.get("key", "") or ""
        if len(raw) <= 4:
            key["key_masked"] = "***"
        elif len(raw) <= 12:
            key["key_masked"] = raw[:2] + "***" + raw[-2:]
        else:
            key["key_masked"] = raw[:8] + "***" + raw[-4:]
        # 显式删原文。如果调用方真的需要原文，请直接调 db.get_all_keys（不要经过 mask）。
        key.pop("key", None)
        key["usage_sync_stale"] = is_usage_sync_stale(key)
        key["blocked_operations"] = db.key_blocked_operations(key)
        if key.get("service") == "exa":
            key["available_operations"] = [
                operation for operation in db.EXA_OPERATIONS if db.key_supports_operation(key, operation)
            ] if is_key_schedulable(key) else []
    return keys


async def build_service_dashboard(service, auto_sync=False):
    service = get_service(service)
    overview = db.get_usage_stats(service=service)
    tokens = [dict(token) for token in db.get_all_tokens(service)]
    stats_by_token = db.get_token_usage_stats([token["id"] for token in tokens], service=service)
    for token in tokens:
        token["stats"] = stats_by_token[token["id"]]
    keys = mask_key_rows([dict(key) for key in db.get_all_keys(service)])
    active_keys = [key for key in keys if is_key_schedulable(key)]
    routing = None
    if service == "tavily":
        routing = build_tavily_routing_meta(get_runtime_tavily_config(), active_keys)
    upstream_summary = None
    if service == "tavily" and routing and routing["effective_mode"] == "upstream":
        upstream_summary = await fetch_tavily_upstream_summary(get_runtime_tavily_config())
    if auto_sync:
        sync_result = await sync_usage_cache(force=False, service=service)
    else:
        sync_result = build_usage_sync_meta_for_dashboard(service, active_keys)
        await schedule_background_usage_sync(service, active_keys)
    payload = {
        "service": service,
        "label": SERVICE_LABELS[service],
        "overview": overview,
        "trend": db.get_usage_trend(days=USAGE_TREND_DAYS, service=service),
        "hourly": db.get_usage_hourly(hours=USAGE_HOURLY_HOURS, service=service),
        "heatmap": db.get_usage_heatmap(days=USAGE_HEATMAP_DAYS, service=service),
        "recent_usage": db.get_recent_usage_logs(service=service, limit=RECENT_USAGE_LIMIT, hours=RECENT_USAGE_HOURS),
        "failures": db.get_usage_failures(hours=USAGE_FAILURE_HOURS, limit=USAGE_FAILURE_LIMIT, service=service),
        "tokens": tokens,
        "keys": keys,
        "keys_total": len(keys),
        "keys_active": len(active_keys),
        "real_quota": build_real_quota_summary(keys),
        "usage_sync": sync_result,
    }
    if routing is not None:
        payload["routing"] = routing
    if upstream_summary is not None:
        payload["upstream_summary"] = upstream_summary
    return payload


async def build_mysearch_dashboard():
    tokens = [dict(token) for token in db.get_all_tokens("mysearch")]
    stats_by_token = db.get_token_usage_stats([token["id"] for token in tokens], service="mysearch")
    for token in tokens:
        token["stats"] = stats_by_token[token["id"]]

    overview = {
        "today_count": sum(int((token.get("stats") or {}).get("today_count") or 0) for token in tokens),
        "today_success": sum(int((token.get("stats") or {}).get("today_success") or 0) for token in tokens),
        "today_failed": sum(int((token.get("stats") or {}).get("today_failed") or 0) for token in tokens),
        "month_count": sum(int((token.get("stats") or {}).get("month_count") or 0) for token in tokens),
        "month_success": sum(int((token.get("stats") or {}).get("month_success") or 0) for token in tokens),
        "month_failed": sum(int((token.get("stats") or {}).get("month_failed") or 0) for token in tokens),
    }
    token_ids = [token["id"] for token in tokens]
    return {
        "service": "mysearch",
        "label": SERVICE_LABELS["mysearch"],
        "token_prefix": db.TOKEN_PREFIX["mysearch"],
        "tokens": tokens,
        "token_count": len(tokens),
        "overview": overview,
        "trend": db.get_usage_trend(days=USAGE_TREND_DAYS, token_ids=token_ids),
        "hourly": db.get_usage_hourly(hours=USAGE_HOURLY_HOURS, token_ids=token_ids),
        "heatmap": db.get_usage_heatmap(days=USAGE_HEATMAP_DAYS, token_ids=token_ids),
        "breakdown": db.get_usage_breakdown(hours=RECENT_USAGE_HOURS, token_ids=token_ids),
        "recent_usage": db.get_recent_usage_logs(
            limit=RECENT_USAGE_LIMIT, hours=RECENT_USAGE_HOURS, token_ids=token_ids,
        ),
        "failures": db.get_usage_failures(
            hours=USAGE_FAILURE_HOURS, limit=USAGE_FAILURE_LIMIT, token_ids=token_ids,
        ),
    }


def issue_mysearch_bootstrap_token(name: str) -> tuple[dict, bool]:
    normalized_name = (name or "").strip() or "docker-mysearch"
    existing = db.get_token_by_name(normalized_name, service="mysearch")
    if existing:
        return dict(existing), False
    created = db.create_token(normalized_name, service="mysearch")
    reset_stats_cache()
    return dict(created), True


async def build_social_dashboard():
    state = await resolve_social_gateway_state(force=False)
    visibility = build_social_upstream_visibility(state)
    return {
        "service": "social",
        "label": "Social / X",
        "mode": state["mode"],
        "mode_source": state.get("mode_source") or "configured",
        "model": state["model"],
        "fallback_model": state["fallback_model"],
        "fallback_min_results": state["fallback_min_results"],
        "token_source": state["token_source"],
        "upstream_base_url": state["upstream_base_url"],
        "upstream_responses_path": state["upstream_responses_path"],
        "admin_base_url": state["admin_base_url"],
        "admin_configured": state["admin_configured"],
        "admin_connected": state["admin_connected"],
        "admin_auth_mode": state["admin_auth_mode"],
        "admin_api_version": state["admin_api_version"],
        "upstream_key_configured": bool(state["resolved_upstream_api_key"]),
        "client_auth_configured": bool(state["accepted_tokens"]),
        "accepted_token_count": len(state["accepted_tokens"]),
        "upstream_api_key_count": len(state["upstream_api_keys"]),
        "upstream_available_key_count": visibility["upstream_available_key_count"],
        "upstream_unavailable_key_count": visibility["upstream_unavailable_key_count"],
        "upstream_unavailable_reasons": visibility["upstream_unavailable_reasons"],
        "client_token_masked": mask_secret(state["default_client_token"]),
        "stats": state["stats"],
        "upstream_visibility": visibility,
        "error": state["error"],
        # Social 搜索记在 usage_logs.service="mysearch"、endpoint="social/search" 下。
        "trend": db.get_usage_trend(
            days=USAGE_TREND_DAYS, service="mysearch", exact_service=True, endpoint="social/search",
        ),
        "hourly": db.get_usage_hourly(
            hours=USAGE_HOURLY_HOURS, service="mysearch", exact_service=True, endpoint="social/search",
        ),
        "heatmap": db.get_usage_heatmap(
            days=USAGE_HEATMAP_DAYS, service="mysearch", exact_service=True, endpoint="social/search",
        ),
        "recent_usage": db.get_recent_usage_logs(
            service="mysearch", limit=RECENT_USAGE_LIMIT, hours=RECENT_USAGE_HOURS,
            exact_service=True, endpoint="social/search",
        ),
        "failures": db.get_usage_failures(
            hours=USAGE_FAILURE_HOURS, limit=USAGE_FAILURE_LIMIT,
            service="mysearch", exact_service=True, endpoint="social/search",
        ),
    }


async def build_settings_payload():
    tavily = get_runtime_tavily_config()
    tavily_active_keys = [
        dict(row) for row in db.get_all_keys("tavily") if is_key_schedulable(dict(row))
    ]
    tavily_resolved = resolve_tavily_runtime_mode(tavily, tavily_active_keys)
    config = get_runtime_social_config()
    state = await resolve_social_gateway_state(force=False)
    return {
        "tavily": {
            "mode": tavily["mode"],
            "effective_mode": tavily_resolved["effective_mode"],
            "mode_source": tavily_resolved["mode_source"],
            "upstream_base_url": tavily["upstream_base_url"],
            "upstream_search_path": tavily["upstream_search_path"],
            "upstream_extract_path": tavily["upstream_extract_path"],
            "upstream_admin_base_url": tavily["upstream_admin_base_url"],
            "upstream_api_key_configured": bool(tavily["upstream_api_key"]),
            "upstream_api_key_masked": mask_secret(tavily["upstream_api_key"]),
            "upstream_admin_headers_configured": bool(parse_admin_header_mapping(tavily["upstream_admin_headers"])),
            "upstream_admin_headers_summary": summarize_admin_header_mapping(tavily["upstream_admin_headers"]),
            "upstream_admin_cookie_configured": bool(tavily["upstream_admin_cookie"]),
            "upstream_admin_cookie_masked": mask_secret(tavily["upstream_admin_cookie"]),
            "local_key_count": len(tavily_active_keys),
        },
        "social": {
            "mode": config["mode"],
            "mode_source": config["mode_source"],
            "local_base_url": config["local_base_url"],
            "local_responses_path": config["local_responses_path"],
            "local_api_key_configured": bool(config["local_api_key"]),
            "local_api_key_masked": mask_secret(config["local_api_key"]),
            "upstream_base_url": config["upstream_base_url"],
            "upstream_responses_path": config["upstream_responses_path"],
            "admin_base_url": config["admin_base_url"],
            "admin_verify_path": config["admin_verify_path"],
            "admin_config_path": config["admin_config_path"],
            "admin_tokens_path": config["admin_tokens_path"],
            "admin_username": config["admin_username"],
            "model": config["model"],
            "fallback_model": config["fallback_model"],
            "fallback_min_results": config["fallback_min_results"],
            "cache_ttl_seconds": config["cache_ttl_seconds"],
            "admin_app_key_configured": bool(config["admin_app_key"]),
            "admin_app_key_masked": mask_secret(config["admin_app_key"]),
            "admin_password_configured": bool(config["admin_password"]),
            "admin_password_masked": mask_secret(config["admin_password"]),
            "upstream_api_key_configured": bool(config["upstream_api_key"]),
            "upstream_api_key_masked": mask_secret(config["upstream_api_key"]),
            "local_keys": _social_upstream_key_statuses(
                parse_secret_values(config["local_api_key"])
            ),
            "upstream_keys": _social_upstream_key_statuses(
                state["upstream_api_keys"]
                if state["mode"] == "upstream"
                else parse_secret_values(config["upstream_api_key"])
            ),
            "active_keys": _social_upstream_key_statuses(state["upstream_api_keys"]),
            "active_key_scope": state["mode"],
            "gateway_token_configured": bool(config["gateway_token"]),
            "gateway_token_masked": mask_secret(config["gateway_token"]),
            "token_source": state["token_source"],
            "admin_connected": state["admin_connected"],
            "admin_auth_mode": state["admin_auth_mode"],
            "admin_api_version": state["admin_api_version"],
            "error": state["error"],
        }
    }


async def build_stats_payload(auto_sync=False, sections=None):
    sections = STATS_SECTIONS if sections is None else sections
    tasks = {}
    for section in sections:
        if section == "social":
            tasks[section] = build_social_dashboard()
        elif section == "mysearch":
            tasks[section] = build_mysearch_dashboard()
        else:
            tasks[section] = build_service_dashboard(section, auto_sync=auto_sync)
    values = dict(zip(tasks, await asyncio.gather(*tasks.values())))
    payload = {}
    services = {name: values[name] for name in db.SUPPORTED_SERVICES if name in values}
    if services:
        payload["services"] = services
    for name in ("social", "mysearch"):
        if name in values:
            payload[name] = values[name]
    payload["meta"] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "stats_cache_ttl_seconds": STATS_CACHE_TTL_SECONDS,
        "dashboard_auto_sync_on_stats": DASHBOARD_AUTO_SYNC_ON_STATS,
        "exa_enabled": is_exa_enabled(),
    }
    return payload


def _load_social_upstream_key_schedule():
    global social_upstream_key_cursor, social_upstream_key_generation
    raw_value = db.get_setting("social_upstream_key_schedule", "{}") or "{}"
    try:
        payload = json.loads(raw_value)
    except (TypeError, ValueError):
        payload = {}
    restored = {}
    if isinstance(payload, dict):
        for fingerprint, state in payload.items():
            if not re.fullmatch(r"(?:model:)?[0-9a-f]{64}", str(fingerprint)) or not isinstance(state, dict):
                continue
            reason = str(state.get("reason") or "").strip()
            until = state.get("until")
            if reason not in {"rate_limited", "quota_exhausted", "auth_rejected", "upstream_quota_exhausted"}:
                continue
            if until is not None:
                try:
                    until = float(until)
                except (TypeError, ValueError):
                    continue
                if not math.isfinite(until):
                    continue
            if str(fingerprint).startswith("model:"):
                if reason != "upstream_quota_exhausted" or until is None:
                    continue
            elif reason == "upstream_quota_exhausted":
                continue
            restored[str(fingerprint)] = {"reason": reason, "until": until}
    with social_upstream_key_lock:
        social_upstream_key_schedule.clear()
        social_upstream_key_schedule.update(restored)
        social_upstream_key_generation += 1
        social_upstream_key_cursor = 0


def _persist_social_upstream_key_schedule():
    with social_upstream_key_lock:
        payload = {
            fingerprint: {
                "reason": str(state.get("reason") or "unavailable"),
                "until": state.get("until"),
            }
            for fingerprint, state in social_upstream_key_schedule.items()
        }
        db.set_setting("social_upstream_key_schedule", json.dumps(payload, sort_keys=True))


def _social_model_cooldown(state, model, *, claim=False):
    identity = json.dumps([state["upstream_base_url"], state["upstream_responses_path"], model])
    scope = "model:" + _social_key_fingerprint(identity)
    now = time.time()
    with social_upstream_key_lock:
        entry = social_upstream_key_schedule.get(scope)
        if not entry:
            return scope, 0, None
        delay = max(0, math.ceil(entry["until"] - now))
        if delay or not claim:
            return scope, delay, None
        # One due request probes recovery; peers wait while it is in flight.
        until = now + SOCIAL_GATEWAY_TIMEOUT_SECONDS + 5
        social_upstream_key_schedule[scope] = {**entry, "until": until}
    _persist_social_upstream_key_schedule()
    return scope, 0, until


def _social_model_recovery(state):
    models = unique_preserve_order([state.get("model"), state.get("fallback_model")])
    cooldowns = []
    for model in models:
        _, delay, _ = _social_model_cooldown(state, model)
        if delay:
            cooldowns.append({"model": model, "reason": "upstream_quota_exhausted", "retry_after_seconds": delay})
    return {
        "cooldowns": cooldowns,
        "retry_after_seconds": min(item["retry_after_seconds"] for item in cooldowns)
        if models and len(cooldowns) == len(models) else 0,
    }


def _available_social_upstream_keys(keys):
    now = time.time()
    available = []
    schedule_changed = False
    with social_upstream_key_lock:
        for key in unique_preserve_order(keys or []):
            fingerprint = _social_key_fingerprint(key)
            schedule = social_upstream_key_schedule.get(fingerprint)
            if schedule:
                until = schedule.get("until")
                if until is not None and float(until) <= now:
                    social_upstream_key_schedule.pop(fingerprint, None)
                    schedule = None
                    schedule_changed = True
            if schedule is None:
                available.append(key)
    if schedule_changed:
        _persist_social_upstream_key_schedule()
    return available


def _ordered_social_upstream_keys(keys):
    global social_upstream_key_cursor
    available = _available_social_upstream_keys(keys)
    if len(available) <= 1:
        return available
    with social_upstream_key_lock:
        start = social_upstream_key_cursor % len(available)
        social_upstream_key_cursor = (start + 1) % len(available)
    return available[start:] + available[:start]


def _schedule_social_upstream_key(
    key,
    failure_kind,
    retry_after_seconds=None,
    *,
    generation=None,
    model_scope=None,
):
    with social_upstream_key_lock:
        if generation is not None and generation != social_upstream_key_generation:
            return False
        fingerprint = model_scope or _social_key_fingerprint(key)
        next_state = {
            "reason": failure_kind,
            "until": (
                time.time() + db.normalize_retry_after_seconds(
                    retry_after_seconds, default=300 if model_scope else 60,
                )
                if failure_kind in {"rate_limited", "upstream_quota_exhausted"}
                else None
            ),
        }
        current = social_upstream_key_schedule.get(fingerprint)
        if current is not None and (
            current["until"] is None
            or (next_state["until"] is not None and current["until"] >= next_state["until"])
        ):
            return True
        social_upstream_key_schedule[fingerprint] = next_state
    _persist_social_upstream_key_schedule()
    return True


def _resume_social_upstream_key(key_id, keys):
    global social_upstream_key_generation
    normalized_id = str(key_id or "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{12}", normalized_id):
        return None
    matches = [
        key
        for key in unique_preserve_order(keys or [])
        if _social_key_fingerprint(key).startswith(normalized_id)
    ]
    if len(matches) != 1:
        return None
    fingerprint = _social_key_fingerprint(matches[0])
    with social_upstream_key_lock:
        resumed = social_upstream_key_schedule.pop(fingerprint, None) is not None
        if resumed:
            social_upstream_key_generation += 1
    if resumed:
        _persist_social_upstream_key_schedule()
    return resumed


def _social_upstream_key_reasons(keys):
    fingerprints = {_social_key_fingerprint(key) for key in unique_preserve_order(keys or [])}
    with social_upstream_key_lock:
        return sorted(
            {
                str(state.get("reason") or "unavailable")
                for fingerprint, state in social_upstream_key_schedule.items()
                if fingerprint in fingerprints
            }
        )


def _social_upstream_key_statuses(keys):
    configured = unique_preserve_order(keys or [])
    _available_social_upstream_keys(configured)
    with social_upstream_key_lock:
        schedule = dict(social_upstream_key_schedule)
    statuses = []
    for index, key in enumerate(configured, start=1):
        fingerprint = _social_key_fingerprint(key)
        state = schedule.get(fingerprint) or {}
        until = state.get("until")
        statuses.append(
            {
                "id": fingerprint[:12],
                "index": index,
                "key_masked": mask_secret(key),
                "schedulable": not state,
                "disabled_reason": str(state.get("reason") or ""),
                "schedule_until": (
                    datetime.fromtimestamp(float(until), timezone.utc).isoformat()
                    if until is not None
                    else ""
                ),
            }
        )
    return statuses


def _social_upstream_pool_failure(keys):
    fingerprints = {
        _social_key_fingerprint(key) for key in unique_preserve_order(keys or [])
    }
    now = time.time()
    with social_upstream_key_lock:
        states = [
            state
            for fingerprint, state in social_upstream_key_schedule.items()
            if fingerprint in fingerprints
        ]
    rate_limit_delays = [
        max(1, math.ceil(float(state["until"]) - now))
        for state in states
        if state.get("reason") == "rate_limited" and state.get("until") is not None
    ]
    if rate_limit_delays:
        return "rate_limited", min(rate_limit_delays)
    terminal_reasons = [
        str(state.get("reason") or "")
        for state in states
        if state.get("reason") in {"quota_exhausted", "auth_rejected"}
    ]
    return (terminal_reasons[0], None) if terminal_reasons else ("", None)


async def execute_social_search_attempt(query, body, state, model, max_results):
    upstream_payload = build_social_search_upstream_payload(body, model)
    configured_keys = state.get("upstream_api_keys") or [
        state.get("resolved_upstream_api_key")
    ]
    upstream_keys = _ordered_social_upstream_keys(configured_keys)
    with social_upstream_key_lock:
        schedule_generation = social_upstream_key_generation
    if not upstream_keys:
        failure_kind, retry_after_seconds = _social_upstream_pool_failure(
            configured_keys
        )
        if failure_kind == "rate_limited":
            return build_social_attempt_summary(
                model,
                False,
                error="All social upstream API keys are rate limited",
                status_code=429,
                latency_ms=0,
                failure_kind=failure_kind,
                retry_after_seconds=retry_after_seconds,
            )
        return build_social_attempt_summary(
            model,
            False,
            error="All social upstream API keys are unavailable; manual key action required",
            status_code=503,
            latency_ms=0,
            failure_kind=failure_kind,
        )

    model_scope, retry_after, probe_until = _social_model_cooldown(state, model, claim=True)
    if retry_after:
        return build_social_attempt_summary(
            model, False, error="Upstream model quota is waiting for recovery",
            status_code=429, latency_ms=0, failure_kind="upstream_quota_exhausted",
            retry_after_seconds=retry_after,
        )

    last_key_failure = None
    last_key_failure_kind = ""
    rate_limit_failure = None
    for upstream_key in upstream_keys:
        start = time.monotonic()
        try:
            response = await _diagnostic_http("xai", "social_search", http_client.post,
                f"{state['upstream_base_url']}{state['upstream_responses_path']}",
                json=upstream_payload,
                headers={"Authorization": f"Bearer {upstream_key}"},
                timeout=SOCIAL_GATEWAY_TIMEOUT_SECONDS,
            )
        except Exception:
            latency_ms = int((time.monotonic() - start) * 1000)
            logger.exception("social search upstream error")
            return build_social_attempt_summary(
                model,
                False,
                error="upstream request failed",
                status_code=502,
                latency_ms=latency_ms,
            )

        latency_ms = int((time.monotonic() - start) * 1000)
        try:
            upstream_body = response.json()
        except Exception:
            upstream_body = None

        if response.status_code >= 400:
            safe_error = extract_social_upstream_error(
                upstream_body,
                response.text.strip(),
                upstream_key,
            )
            classification_detail = redact_secret_text(
                json.dumps(upstream_body, ensure_ascii=False)
                if isinstance(upstream_body, (dict, list))
                else safe_error,
                upstream_key,
            )
            failure_kind = classify_upstream_key_failure(
                response.status_code,
                upstream_body if isinstance(upstream_body, dict) else classification_detail,
                service="xai",
            )
            retry_after_seconds = _parse_retry_after_header(
                getattr(response, "headers", None)
            )
            if failure_kind == "upstream_quota_exhausted" and retry_after_seconds is None:
                retry_after_seconds = 300
            logger.warning("social upstream error %s: %s", response.status_code, safe_error)
            attempt = build_social_attempt_summary(
                model,
                False,
                error=safe_error or f"Upstream returned {response.status_code}",
                status_code=response.status_code,
                latency_ms=latency_ms,
                failure_kind=failure_kind,
                retry_after_seconds=retry_after_seconds,
            )
            if failure_kind:
                _schedule_social_upstream_key(
                    upstream_key,
                    failure_kind,
                    retry_after_seconds=retry_after_seconds,
                    generation=schedule_generation,
                    model_scope=model_scope if failure_kind == "upstream_quota_exhausted" else None,
                )
                if failure_kind == "upstream_quota_exhausted":
                    return attempt
                last_key_failure = attempt
                last_key_failure_kind = failure_kind
                if failure_kind == "rate_limited" and (
                    rate_limit_failure is None
                    or int(attempt.get("retry_after_seconds") or 60)
                    < int(rate_limit_failure.get("retry_after_seconds") or 60)
                ):
                    rate_limit_failure = attempt
                continue
            return attempt

        if upstream_body is None:
            logger.warning("social upstream non-JSON response")
            return build_social_attempt_summary(
                model,
                False,
                error="Upstream returned non-JSON",
                status_code=502,
                latency_ms=latency_ms,
            )

        break
    else:
        if rate_limit_failure is not None:
            return rate_limit_failure
        if last_key_failure is not None:
            if last_key_failure_kind in {"auth_rejected", "quota_exhausted"}:
                last_key_failure = dict(last_key_failure)
                last_key_failure["status_code"] = 503
                last_key_failure["error"] = (
                    "Social upstream API key pool is unavailable; manual key action required"
                )
            return last_key_failure
        return build_social_attempt_summary(
            model,
            False,
            error="All social upstream API keys are unavailable; manual key action required",
            status_code=503,
            latency_ms=0,
        )

    if not isinstance(upstream_body, dict):
        return build_social_attempt_summary(
            model,
            False,
            error="Upstream returned non-dict JSON response",
            status_code=502,
            latency_ms=latency_ms,
        )

    if probe_until is not None:
        with social_upstream_key_lock:
            if (
                schedule_generation == social_upstream_key_generation
                and social_upstream_key_schedule.get(model_scope, {}).get("until") == probe_until
            ):
                social_upstream_key_schedule.pop(model_scope, None)
        _persist_social_upstream_key_schedule()

    normalized = normalize_social_search_response(
        query,
        upstream_body,
        max_results,
        model=model,
    )
    return build_social_attempt_summary(
        model,
        True,
        response=normalized,
        status_code=response.status_code,
        latency_ms=latency_ms,
    )


def _transport_failure_reason(exc: Exception) -> str:
    """网络层失败的短标签。

    只取异常类名（如 `transport:ConnectTimeout`）——`str(exc)` 里含带 key 的
    上游 URL（tavily 的 key 在 query string 里），落库即泄露。
    """
    return f"transport:{type(exc).__name__}"[:120]


def _upstream_key_failure(response, upstream_key="", *, service="", operation=None):
    detail = response.text.strip()
    try:
        payload = response.json()
    except Exception:
        payload = None
    if isinstance(payload, dict):
        detail_value = (
            payload.get("detail")
            or payload.get("error")
            or payload.get("message")
            or payload
        )
        if isinstance(detail_value, (dict, list)):
            detail = json.dumps(detail_value, ensure_ascii=False)
        elif detail_value is not None:
            detail = str(detail_value).strip()
    classification_detail = (
        json.dumps(payload, ensure_ascii=False)
        if isinstance(payload, (dict, list))
        else detail
    )
    if service in {"tavily", "firecrawl", "exa"} and isinstance(payload, dict):
        # Preserve machine code AND explanation; do not classify scraped data.
        classification_detail = {
            field: payload[field] for field in ("code", "tag", "type", "error", "message", "detail")
            if field in payload
        }
        if service in {"firecrawl", "exa"}:
            detail = json.dumps(classification_detail, ensure_ascii=False)
    detail = redact_secret_text(detail, upstream_key)[:500]
    if service not in {"tavily", "firecrawl", "exa"}:
        classification_detail = redact_secret_text(classification_detail, upstream_key)
    return (
        classify_upstream_key_failure(response.status_code, classification_detail, service=service)
        or (classify_upstream_operation_failure(response.status_code, classification_detail, service=service)
            if operation else ""),
        detail,
        _parse_retry_after_header(response.headers),
    )


def _safe_upstream_error_response(
    response,
    upstream_key="",
    *,
    gateway_pool_exhausted=False,
    service="",
    operation=None,
):
    failure_kind, detail, _ = _upstream_key_failure(response, upstream_key, service=service, operation=operation)
    status_code = response.status_code
    if gateway_pool_exhausted and failure_kind and failure_kind != "rate_limited":
        status_code = 503
        detail = "Upstream API key pool is unavailable; manual key action required"
        if failure_kind == "team_blocked":
            detail = f"Upstream {service} API key pool is unavailable for {operation}; restore endpoint access first"
    return JSONResponse(
        content={"detail": detail or f"Upstream returned {response.status_code}"},
        status_code=status_code,
        headers=_upstream_retry_headers(response),
    )


def _select_key_pool_failure(failures):
    """Prefer the credential that can recover automatically over terminal failures."""
    if not failures:
        return None
    rate_limited = [item for item in failures if item[2] == "rate_limited"]
    if rate_limited:
        selected = min(
            rate_limited,
            key=lambda item: _parse_retry_after_header(item[0].headers) or 60,
        )
        return selected[0], selected[1], False
    selected = failures[-1]
    return selected[0], selected[1], True


def _no_available_key_error(service, token_id=None, *, operation=None):
    """池中没有可用 key。

    这条路径此前不留任何 `usage_logs` 记录 —— 池空时整个服务静默 503，事后
    只能看到"没有调用"，无法与"没有流量"区分。补一条 `key_pool_empty` 记录。
    """
    retry_after = pool.get_retry_after(service, operation=operation) if operation else pool.get_retry_after(service)
    if token_id is not None:
        db.log_usage(
            token_id, None, "key_pool_empty", 0, 0, service=service,
            failure_reason="key_pool_empty",
            upstream_status=429 if retry_after else 503,
        )
    if retry_after:
        return HTTPException(
            status_code=429,
            detail=f"All {service} API keys are temporarily rate limited",
            headers={"Retry-After": str(retry_after)},
        )
    detail = f"No available {service} API keys for {operation}; manual key action required" if operation else "No available API keys"
    return HTTPException(status_code=503, detail=detail)


async def _forward_via_key_pool(
    *,
    service,
    token_row,
    operation_label,
    next_key,
    send,
    classify,
    no_key_error,
    log_label,
    report_operation=None,
    should_retry=None,
    exhausted_fallback=None,
):
    """Rotate through a service key pool until one attempt is accepted.

    Single owner for the invariants shared by the Tavily / Firecrawl / Exa
    proxy routes: every physical attempt reports to the pool and writes one
    usage log, classified failures rotate to the next key, and an exhausted
    pool replays the most recoverable failure (or ``exhausted_fallback``)
    before surfacing the 429/503 error.

    - ``next_key(attempted_ids)`` returns the next pool record or ``None``.
    - ``send(key_info)`` performs the upstream request and returns the response.
    - ``classify(response, key)`` returns ``(failure_kind, detail, retry_after)``.
    - ``should_retry(response, key)`` can force another key for non-failure responses.
    """
    key_failures = []
    attempted_key_ids = set()
    last_upstream_key = ""
    pool_exhausted = False
    while True:
        key_info = next_key(attempted_key_ids)
        if not key_info:
            selected_failure = _select_key_pool_failure(key_failures)
            if selected_failure is not None:
                resp, last_upstream_key, pool_exhausted = selected_failure
                break
            fallback = exhausted_fallback() if exhausted_fallback else None
            if fallback is not None:
                resp, last_upstream_key = fallback
                break
            raise no_key_error()
        attempted_key_ids.add(key_info["id"])
        last_upstream_key = key_info["key"]
        start = time.monotonic()
        try:
            resp = await send(key_info)
        except Exception as exc:
            latency = int((time.monotonic() - start) * 1000)
            pool.report_result(
                service,
                key_info["id"],
                False,
                generation=key_info.get("_pool_generation"),
            )
            db.log_usage(
                token_row["id"], key_info["id"], operation_label, 0, latency, service=service,
                failure_reason=_transport_failure_reason(exc),
            )
            logger.exception(f"{log_label} proxy error")
            raise HTTPException(status_code=502, detail="upstream request failed")
        latency = int((time.monotonic() - start) * 1000)
        failure_kind, failure_detail, retry_after_seconds = classify(resp, key_info["key"])
        success = resp.status_code < 400
        report_kwargs = {
            "failure_kind": failure_kind,
            "failure_detail": failure_detail,
            "retry_after_seconds": retry_after_seconds,
            "generation": key_info.get("_pool_generation"),
        }
        if report_operation is not None:
            report_kwargs["operation"] = report_operation
        pool.report_result(service, key_info["id"], success, **report_kwargs)
        db.log_usage(
            token_row["id"], key_info["id"], operation_label, int(success), latency, service=service,
            failure_reason="" if success else (failure_kind or "upstream_error"),
            upstream_status=resp.status_code if not success else None,
        )
        if failure_kind:
            key_failures.append((resp, key_info["key"], failure_kind))
            continue
        if should_retry is not None and should_retry(resp, key_info["key"]):
            continue
        break
    return resp, last_upstream_key, pool_exhausted


# ═══ Tavily 代理端点 ═══

@app.post("/api/search")
@app.post("/api/extract")
async def proxy_tavily(request: Request):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    endpoint = request.url.path.removeprefix("/api/")

    token_value = extract_token(request, body)
    token_row = get_token_row_or_401(token_value, "tavily")

    config = get_runtime_tavily_config()
    tavily_active_keys = [
        dict(row) for row in db.get_all_keys("tavily") if is_key_schedulable(dict(row))
    ]
    tavily_resolved = resolve_tavily_runtime_mode(config, tavily_active_keys)
    path_map = {
        "search": config["upstream_search_path"],
        "extract": config["upstream_extract_path"],
    }
    upstream_path = path_map.get(endpoint)
    if not upstream_path:
        raise HTTPException(status_code=400, detail=f"Unsupported Tavily endpoint: {endpoint}")

    upstream_base_url = TAVILY_API_BASE
    pool_exhausted = False
    if tavily_resolved["effective_mode"] == "upstream":
        upstream_base_url = config["upstream_base_url"]
        upstream_key = config["upstream_api_key"]
        if not upstream_key:
            raise HTTPException(status_code=503, detail="Missing Tavily upstream API key")
        upstream_body = {**body, "api_key": upstream_key}
        start = time.monotonic()
        try:
            resp, _request_target, _fallback_used = await _post_tavily_with_gateway_fallback(
                base_url=upstream_base_url,
                path=upstream_path,
                api_key=upstream_key,
                payload=upstream_body,
                effective_mode=tavily_resolved["effective_mode"],
            )
        except Exception as exc:
            latency = int((time.monotonic() - start) * 1000)
            db.log_usage(
                token_row["id"], None, endpoint, 0, latency, service="tavily",
                failure_reason=_transport_failure_reason(exc),
            )
            logger.exception("tavily upstream gateway error")
            raise HTTPException(status_code=502, detail="upstream request failed")
        latency = int((time.monotonic() - start) * 1000)
        failure_kind, _, _ = _upstream_key_failure(resp, upstream_key, service="tavily")
        db.log_usage(
            token_row["id"], None, endpoint, int(resp.status_code < 400), latency, service="tavily",
            failure_reason="" if resp.status_code < 400 else (failure_kind or "upstream_error"),
            upstream_status=resp.status_code if resp.status_code >= 400 else None,
        )
        pool_exhausted = bool(failure_kind) and failure_kind != "rate_limited"
    else:
        async def send(key_info):
            response, _request_target, _fallback_used = await _post_tavily_with_gateway_fallback(
                base_url=upstream_base_url,
                path=upstream_path,
                api_key=key_info["key"],
                payload={**body, "api_key": key_info["key"]},
                effective_mode=tavily_resolved["effective_mode"],
            )
            return response

        resp, upstream_key, pool_exhausted = await _forward_via_key_pool(
            service="tavily",
            token_row=token_row,
            operation_label=endpoint,
            next_key=lambda attempted: pool.get_next_key("tavily", exclude_ids=attempted),
            send=send,
            classify=lambda response, key: _upstream_key_failure(response, key, service="tavily"),
            no_key_error=lambda: _no_available_key_error("tavily", token_row["id"]),
            log_label="tavily",
        )

    if resp.status_code >= 400:
        return _safe_upstream_error_response(
            resp,
            upstream_key,
            gateway_pool_exhausted=pool_exhausted,
            service="tavily",
        )
    try:
        return JSONResponse(
            content=resp.json(),
            status_code=resp.status_code,
            headers=_upstream_retry_headers(resp),
        )
    except Exception:
        return Response(
            content=resp.text,
            status_code=resp.status_code,
            media_type=resp.headers.get("content-type"),
            headers=_upstream_retry_headers(resp),
        )


# ═══ Firecrawl 代理端点 ═══

@app.api_route("/firecrawl/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy_firecrawl(path: str, request: Request):
    raw_body, body_json = await parse_json_body(request)
    token_value = extract_token(request, body_json)
    token_row = get_token_row_or_401(token_value, "firecrawl")

    crawl_status_request = request.method.upper() == "GET" and bool(
        re.fullmatch(r"v2/crawl/[^/]+", path.strip("/"))
    )
    # crawl 状态查询先试创建该 job 的 key，避免从池头逐个试（473 个 key ≈ 190s）。
    preferred_key = (
        _preferred_crawl_job_key(path.strip("/").split("/", 2)[-1])
        if crawl_status_request
        else ""
    )
    preferred_pending = bool(preferred_key)
    last_scope_miss = None

    def next_key(attempted_key_ids):
        nonlocal preferred_pending
        if preferred_pending:
            preferred_pending = False
            preferred = pool.get_key_by_value("firecrawl", preferred_key)
            if preferred is not None:
                return preferred
        return pool.get_next_key("firecrawl", exclude_ids=attempted_key_ids)

    async def send(key_info):
        forward_content = raw_body
        if body_json is not None and isinstance(body_json, dict) and "api_key" in body_json:
            keyed_body = dict(body_json)
            keyed_body["api_key"] = key_info["key"]
            forward_content = json.dumps(keyed_body).encode("utf-8")
        return await _diagnostic_http(
            "firecrawl", diagnostics.operation_for_path(path, request.method), http_client.request,
            request.method,
            f"{FIRECRAWL_API_BASE}/{path}",
            params=dict(request.query_params),
            content=forward_content if request.method != "GET" else None,
            headers=build_forward_headers(request, key_info["key"]),
        )

    def should_retry(response, key):
        nonlocal last_scope_miss
        if crawl_status_request and response.status_code in {403, 404}:
            last_scope_miss = (response, key)
            return True
        return False

    resp, last_upstream_key, pool_exhausted = await _forward_via_key_pool(
        service="firecrawl",
        token_row=token_row,
        operation_label=path,
        next_key=next_key,
        send=send,
        classify=lambda response, key: _upstream_key_failure(response, key, service="firecrawl"),
        no_key_error=lambda: _no_available_key_error("firecrawl", token_row["id"]),
        log_label="firecrawl",
        should_retry=should_retry,
        exhausted_fallback=lambda: last_scope_miss,
    )

    if resp.status_code >= 400:
        return _safe_upstream_error_response(
            resp,
            last_upstream_key,
            gateway_pool_exhausted=pool_exhausted,
            service="firecrawl",
        )
    content_type = resp.headers.get("content-type", "").lower()
    if "application/json" in content_type:
        try:
            payload = resp.json()
        except Exception:
            payload = None
        if payload is not None:
            _remember_crawl_job_key(path, request.method, payload, last_upstream_key)
            return JSONResponse(
                content=payload,
                status_code=resp.status_code,
                headers=_upstream_retry_headers(resp),
            )
        return Response(
            content=resp.content,
            status_code=resp.status_code,
            media_type=content_type,
            headers=_upstream_retry_headers(resp),
        )
    return forward_raw_response(resp)


@app.post("/exa/search")
async def proxy_exa_search(request: Request):
    return await _proxy_exa(request, "search")


@app.post("/exa/contents")
async def proxy_exa_contents(request: Request):
    return await _proxy_exa(request, "contents")


async def _proxy_exa(request: Request, operation: str):
    raw_body, body_json = await parse_json_body(request)
    token_value = extract_token(request, body_json)
    token_row = get_token_row_or_401(token_value, "exa")
    if not is_exa_enabled():
        raise HTTPException(status_code=503, detail={"code": "provider_disabled", "message": "exa is disabled by configuration"})

    forward_content = raw_body
    if body_json is not None:
        if not isinstance(body_json, dict):
            raise HTTPException(status_code=400, detail="Expected JSON object body")
        sanitized_body = dict(body_json)
        sanitized_body.pop("api_key", None)
        forward_content = json.dumps(sanitized_body).encode("utf-8")

    async def send(key_info):
        return await _diagnostic_http(
            "exa", operation, http_client.post,
            f"{EXA_API_BASE}/{operation}",
            params=dict(request.query_params),
            content=forward_content,
            headers=build_exa_forward_headers(request, key_info["key"]),
        )

    resp, last_upstream_key, pool_exhausted = await _forward_via_key_pool(
        service="exa",
        token_row=token_row,
        operation_label=operation,
        next_key=lambda attempted: pool.get_next_key("exa", exclude_ids=attempted, operation=operation),
        send=send,
        classify=lambda response, key: _upstream_key_failure(response, key, service="exa", operation=operation),
        no_key_error=lambda: _no_available_key_error("exa", token_row["id"], operation=operation),
        log_label="exa",
        report_operation=operation,
    )

    if resp.status_code >= 400:
        return _safe_upstream_error_response(
            resp,
            last_upstream_key,
            gateway_pool_exhausted=pool_exhausted,
            service="exa",
            operation=operation,
        )
    content_type = resp.headers.get("content-type", "").lower()
    if "application/json" in content_type:
        try:
            return JSONResponse(
                content=resp.json(),
                status_code=resp.status_code,
                headers=_upstream_retry_headers(resp),
            )
        except Exception:
            return Response(
                content=resp.content,
                status_code=resp.status_code,
                media_type=content_type,
                headers=_upstream_retry_headers(resp),
            )
    return forward_raw_response(resp)


# ═══ Social / X 代理端点 ═══

@app.get("/social/health")
async def social_health():
    state = await resolve_social_gateway_state(force=False)
    return _build_social_health_payload(state)


def _build_social_health_payload(state):
    available_upstream_keys = _available_social_upstream_keys(state.get("upstream_api_keys") or [])
    recovery = _social_model_recovery(state)
    return {
        "ok": bool(available_upstream_keys and state["accepted_tokens"] and not recovery["retry_after_seconds"]),
        "model_recovery": recovery,
        "mode": state["mode"],
        "upstream_base_url": state["upstream_base_url"],
        "upstream_responses_path": state["upstream_responses_path"],
        "admin_base_url": state["admin_base_url"],
        "model": state["model"],
        "fallback_model": state["fallback_model"],
        "fallback_min_results": state["fallback_min_results"],
        "token_source": state["token_source"],
        "admin_configured": state["admin_configured"],
        "admin_connected": state["admin_connected"],
        "admin_auth_mode": state["admin_auth_mode"],
        "admin_api_version": state["admin_api_version"],
        "accepted_token_count": len(state["accepted_tokens"]),
        "token_configured": bool(state["accepted_tokens"]),
        "upstream_key_configured": bool(state["resolved_upstream_api_key"]),
        "upstream_key_count": len(state.get("upstream_api_keys") or []),
        "upstream_available_key_count": len(available_upstream_keys),
        "upstream_unavailable_key_count": max(
            0,
            len(state.get("upstream_api_keys") or []) - len(available_upstream_keys),
        ),
        "upstream_unavailable_reasons": _social_upstream_key_reasons(
            state.get("upstream_api_keys") or []
        ),
        "stats": state["stats"],
        "error": "Social gateway configuration requires attention" if state["error"] else "",
    }


@app.get("/health")
async def health():
    state = await resolve_social_gateway_state(force=False)
    payload = _build_social_health_payload(state)
    payload["service"] = "proxy"
    return payload


@app.post("/social/search")
async def proxy_social_search(request: Request):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Expected JSON request body")

    query = str(body.get("query") or "").strip()
    if not query:
        raise HTTPException(status_code=400, detail="Missing query")

    source = (body.get("source") or "x").strip().lower()
    if source != "x":
        raise HTTPException(status_code=400, detail="Only source=x is supported")

    state = await resolve_social_gateway_state(force=False)
    token_value = extract_token(request, body)
    social_token_row = verify_social_gateway_token(token_value, state["accepted_tokens"])
    if not state["resolved_upstream_api_key"]:
        raise HTTPException(status_code=503, detail="Missing social upstream API key")

    try:
        max_results = max(1, min(int(body.get("max_results") or 5), 10))
    except (TypeError, ValueError):
        max_results = 5
    attempts = []
    primary_model = str(body.get("model") or state["model"]).strip() or state["model"]
    primary_attempt = await execute_social_search_attempt(
        query,
        body,
        state,
        primary_model,
        max_results,
    )
    attempts.append(primary_attempt)

    fallback_model = state.get("fallback_model", "")
    fallback_min_results = state.get("fallback_min_results", SOCIAL_GATEWAY_FALLBACK_MIN_RESULTS)
    fallback_reason = ""

    if primary_attempt.get("ok"):
        selected_attempt = primary_attempt
        should_retry, fallback_reason = should_retry_social_with_fallback(
            primary_model,
            fallback_model,
            primary_attempt.get("response"),
            fallback_min_results,
            max_results,
        )
        if should_retry:
            fallback_attempt = await execute_social_search_attempt(
                query,
                body,
                state,
                fallback_model,
                max_results,
            )
            attempts.append(fallback_attempt)
            selected_attempt = choose_preferred_social_attempt(primary_attempt, fallback_attempt)

        result = attach_social_route_metadata(
            selected_attempt.get("response"),
            selected_attempt,
            attempts,
            fallback_model=fallback_model,
            fallback_reason=fallback_reason,
            fallback_min_results=fallback_min_results,
            requested_max_results=max_results,
        )
        latency_ms = selected_attempt.get("latency_ms") or 0
        db.log_usage(social_token_row["id"] if social_token_row else None, None, "social/search", 1, latency_ms, service="mysearch")
        return result

    if (
        has_social_fallback(primary_model, fallback_model)
        and primary_attempt.get("failure_kind") in {None, "", "upstream_quota_exhausted"}
    ):
        fallback_reason = "upstream_error"
        fallback_attempt = await execute_social_search_attempt(
            query,
            body,
            state,
            fallback_model,
            max_results,
        )
        attempts.append(fallback_attempt)
        if fallback_attempt.get("ok"):
            result = attach_social_route_metadata(
                fallback_attempt.get("response"),
                fallback_attempt,
                attempts,
                fallback_model=fallback_model,
                fallback_reason=fallback_reason,
                fallback_min_results=fallback_min_results,
                requested_max_results=max_results,
            )
            latency_ms = fallback_attempt.get("latency_ms") or 0
            db.log_usage(social_token_row["id"] if social_token_row else None, None, "social/search", 1, latency_ms, service="mysearch")
            return result
        fail_latency = fallback_attempt.get("latency_ms") or primary_attempt.get("latency_ms") or 0
        db.log_usage(
            social_token_row["id"] if social_token_row else None, None, "social/search", 0, fail_latency,
            service="mysearch",
            failure_reason=str(fallback_attempt.get("failure_kind") or "upstream_error")[:120],
            upstream_status=fallback_attempt.get("status_code"),
        )
        raise social_attempt_http_exception(fallback_attempt)

    fail_latency = primary_attempt.get("latency_ms") or 0
    db.log_usage(
        social_token_row["id"] if social_token_row else None, None, "social/search", 0, fail_latency,
        service="mysearch",
        failure_reason=str(primary_attempt.get("failure_kind") or "upstream_error")[:120],
        upstream_status=primary_attempt.get("status_code"),
    )
    raise social_attempt_http_exception(primary_attempt)


# ═══ 控制台 ═══

@app.post("/api/mysearch/requests")
async def report_mysearch_request(request: Request):
    token_row = await asyncio.to_thread(
        _diagnostic_db_call, get_token_row_or_401, extract_token(request), "mysearch",
    )
    try:
        raw = bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw) > 262144:
                raise ValueError("Diagnostic report too large")
        report = diagnostics.validate_report(json.loads(raw))
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid diagnostic report")
    try:
        created = await asyncio.to_thread(_diagnostic_db_call, db.save_tool_request, token_row["id"], report)
    except ValueError:
        raise HTTPException(status_code=409, detail="Diagnostic request already finalized differently")
    except Exception as exc:
        logger.warning("diagnostic_report_write_failed:%s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Diagnostic report unavailable")
    return {"ok": True, "created": created}


@app.get("/api/diagnostics")
async def request_diagnostics(request: Request):
    await asyncio.to_thread(_diagnostic_db_call, verify_admin, request)
    service = request.query_params.get("service", "").strip().lower()
    service = {"mysearch": "", "social": "xai"}.get(service, service)
    outcome = request.query_params.get("outcome", "")
    keyword = request.query_params.get("q", "").strip()[:100]
    try:
        limit = int(request.query_params.get("limit", "20"))
        hours = int(request.query_params.get("hours", "24"))
        if service not in diagnostics.PROVIDERS | {""} or outcome not in diagnostics.OUTCOMES | {""} or not 1 <= limit <= 100 or not 1 <= hours <= 720:
            raise ValueError("Invalid diagnostic window")
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid diagnostic query")
    return await asyncio.to_thread(_diagnostic_db_call, db.get_diagnostics, service, limit, hours, outcome, keyword)

@app.get("/", response_class=HTMLResponse)
async def console(request: Request):
    return templates.TemplateResponse(
        request,
        "console.html",
        {
            "base_url": str(request.base_url).rstrip("/"),
            "initial_authenticated": has_valid_admin_session(request),
            "exa_enabled": is_exa_enabled(),
        },
    )


@app.get("/mysearch", response_class=HTMLResponse)
async def mysearch_console(request: Request):
    return templates.TemplateResponse(
        request,
        "mysearch.html",
        {
            "base_url": str(request.base_url).rstrip("/"),
            "initial_authenticated": has_valid_admin_session(request),
            "exa_enabled": is_exa_enabled(),
        },
    )


# ═══ 管理 API ═══

@app.get("/api/session")
async def get_session(request: Request, _=Depends(verify_admin)):
    return {"ok": True}


@app.post("/api/session/login")
async def login_session(request: Request):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    password = str(body.get("password") or "").strip()
    valid = bool(password) and hmac.compare_digest(password, get_admin_password())
    await asyncio.sleep(1)
    if not valid:
        raise HTTPException(status_code=401, detail="Unauthorized")
    response = JSONResponse({"ok": True})
    apply_admin_session_cookie(response, request, password)
    return response


@app.post("/api/session/logout")
async def logout_session(_=Depends(verify_admin)):
    response = JSONResponse({"ok": True})
    clear_admin_session_cookie(response)
    return response

@app.get("/api/stats")
async def stats(request: Request, _=Depends(verify_admin)):
    requested = request.query_params.getlist("service")
    if any(service not in STATS_SECTIONS for service in requested):
        raise HTTPException(status_code=400, detail="Unknown stats service")
    sections = tuple(sorted(set(requested or STATS_SECTIONS)))
    force = request.query_params.get("force", "").strip().lower() in {"1", "true", "yes", "on"}
    if force or STATS_CACHE_TTL_SECONDS <= 0:
        return await build_stats_payload(auto_sync=DASHBOARD_AUTO_SYNC_ON_STATS, sections=sections)

    now = time.monotonic()
    cached = stats_payload_cache.get(sections)
    if cached is not None and now < cached["expires_at"]:
        return cached["value"]

    async with get_stats_payload_lock(sections):
        now = time.monotonic()
        cached = stats_payload_cache.get(sections)
        if cached is not None and now < cached["expires_at"]:
            return cached["value"]

        generation = stats_payload_generation
        payload = await build_stats_payload(auto_sync=DASHBOARD_AUTO_SYNC_ON_STATS, sections=sections)
        if generation == stats_payload_generation:
            stats_payload_cache[sections] = {"value": payload, "expires_at": time.monotonic() + STATS_CACHE_TTL_SECONDS}
        return payload


@app.get("/api/overview")
async def overview(_=Depends(verify_admin)):
    """全站每日 / 近 24 小时用量趋势、近 28 天活跃度热力图、近 7 天工作台 / 端点 / Token / API Key 调用构成、跨工作台最近调用与近 7 天失败原因分布（全部 service，含记在 mysearch 下的 Social 搜索）。

    独立于 /api/stats：/api/stats 的顶层键集合是既有契约（见 tests/test_scoped_stats.py）。
    """
    return {
        "trend": db.get_usage_trend(days=USAGE_TREND_DAYS),
        "hourly": db.get_usage_hourly(hours=USAGE_HOURLY_HOURS),
        "heatmap": db.get_usage_heatmap(days=USAGE_HEATMAP_DAYS),
        "breakdown": db.get_usage_breakdown(hours=RECENT_USAGE_HOURS),
        "breakdown_endpoints": db.get_endpoint_breakdown(hours=RECENT_USAGE_HOURS),
        "breakdown_tokens": db.get_token_breakdown(hours=RECENT_USAGE_HOURS),
        "breakdown_keys": db.get_key_breakdown(hours=RECENT_USAGE_HOURS),
        "recent_usage": db.get_recent_usage_logs(limit=RECENT_USAGE_LIMIT, hours=RECENT_USAGE_HOURS),
        "failures": db.get_usage_failures(hours=USAGE_FAILURE_HOURS, limit=USAGE_FAILURE_LIMIT),
    }


@app.get("/api/usage/mix")
async def usage_mix(hours: int = RECENT_USAGE_HOURS, scope: str = "", _=Depends(verify_admin)):
    """调用构成（服务 / 端点 / Token / API Key）按指定窗口聚合（总览与接入台构成卡时间范围切换；hours 夹到 1..720）。

    scope="" 统计全部 usage_logs；scope="mysearch" 只统计 mysearch 通用 Token 的记录（与接入台上游分布同口径）。
    """
    normalized_scope = (scope or "").strip().lower()
    if normalized_scope not in ("", "mysearch"):
        raise HTTPException(status_code=400, detail="unsupported scope")
    window = max(1, min(int(hours), db.USAGE_BREAKDOWN_HOURS_MAX))
    token_ids = None
    if normalized_scope == "mysearch":
        token_ids = [token["id"] for token in db.get_all_tokens("mysearch")]
    return {
        "hours": window,
        "breakdown": db.get_usage_breakdown(hours=window, token_ids=token_ids),
        "breakdown_endpoints": db.get_endpoint_breakdown(hours=window, token_ids=token_ids),
        "breakdown_tokens": db.get_token_breakdown(hours=window, token_ids=token_ids),
        "breakdown_keys": db.get_key_breakdown(hours=window, token_ids=token_ids),
    }


USAGE_EXPORT_DAYS_DEFAULT = 7
USAGE_EXPORT_MAX_ROWS = 50000
USAGE_EXPORT_SERVICES = ("", "all", "tavily", "firecrawl", "exa", "social", "mysearch")


def _csv_cell(value):
    """CSV 公式注入防护：以 = + - @ 等开头的文本单元格前加单引号。"""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return "" if value is None else value


def _usage_logs_date_filter(value: str) -> str:
    """校验调用日志 / 导出的 date 参数（UTC 自然日 YYYY-MM-DD），非法返回 400。"""
    date_filter = (value or "").strip()
    if date_filter:
        try:
            datetime.strptime(date_filter, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="unsupported date")
    return date_filter


def _usage_logs_hour_filter(value: str) -> str:
    """校验调用日志 / 导出的 hour 参数（UTC 小时 YYYY-MM-DDTHH），非法返回 400。"""
    hour_filter = (value or "").strip()
    if hour_filter:
        try:
            datetime.strptime(hour_filter, "%Y-%m-%dT%H")
        except ValueError:
            raise HTTPException(status_code=400, detail="unsupported hour")
    return hour_filter


def _usage_logs_month_filter(value: str) -> str:
    """校验调用日志 / 导出的 month 参数（UTC 自然月 YYYY-MM），非法返回 400。"""
    month_filter = (value or "").strip()
    if month_filter:
        try:
            datetime.strptime(month_filter, "%Y-%m")
        except ValueError:
            raise HTTPException(status_code=400, detail="unsupported month")
    return month_filter


def _usage_logs_date_to_filter(value: str) -> str:
    """校验调用日志 / 导出的 date_to 参数（UTC 结束日 YYYY-MM-DD），非法返回 400。"""
    date_to_filter = (value or "").strip()
    if date_to_filter:
        try:
            datetime.strptime(date_to_filter, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="unsupported date_to")
    return date_to_filter


@app.get("/api/usage/export.csv")
async def export_usage_csv(
    days: int = USAGE_EXPORT_DAYS_DEFAULT,
    service: str = "",
    result: str = "",
    q: str = "",
    reason: str = "",
    token_id: int | None = None,
    endpoint: str = "",
    date: str = "",
    date_to: str = "",
    hour: str = "",
    month: str = "",
    key_id: int | None = None,
    min_ms: int | None = None,
    _=Depends(verify_admin),
):
    """导出 usage_logs 明细 CSV（不含凭证与请求内容），供离线对账与报表使用；result / q / reason / token_id / endpoint / date / date_to / hour / month / key_id / min_ms 与调用日志同口径。"""
    normalized = (service or "").strip().lower()
    if normalized not in USAGE_EXPORT_SERVICES:
        raise HTTPException(status_code=400, detail="unsupported service")
    normalized_result = (result or "").strip().lower()
    if normalized_result not in USAGE_LOGS_RESULT_VALUES:
        raise HTTPException(status_code=400, detail="unsupported result")
    date_filter = _usage_logs_date_filter(date)
    date_to_filter = _usage_logs_date_to_filter(date_to)
    if date_to_filter and (not date_filter or date_to_filter < date_filter):
        raise HTTPException(status_code=400, detail="unsupported date range")
    hour_filter = _usage_logs_hour_filter(hour)
    month_filter = _usage_logs_month_filter(month)
    if min_ms is not None and min_ms < 0:
        raise HTTPException(status_code=400, detail="unsupported min_ms")
    min_ms_filter = min_ms if min_ms and min_ms > 0 else None
    export = db.export_usage_logs(
        days=days,
        service=normalized or None,
        limit=USAGE_EXPORT_MAX_ROWS,
        result=normalized_result or None,
        q=q,
        reason=(reason or "").strip() or None,
        token_id=token_id,
        endpoint=(endpoint or "").strip() or None,
        date=date_filter or None,
        date_to=date_to_filter or None,
        key_id=key_id,
        hour=hour_filter or None,
        min_ms=min_ms_filter,
        month=month_filter or None,
    )
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([
        "id", "created_at", "service", "endpoint", "success", "latency_ms",
        "failure_reason", "upstream_status", "token_id", "token_name", "key_id",
    ])
    for row in export["rows"]:
        writer.writerow([
            row["id"], row["created_at"], row["service"], _csv_cell(row["endpoint"]),
            1 if row["success"] else 0, row["latency_ms"], _csv_cell(row["failure_reason"]),
            row["upstream_status"], row["token_id"], _csv_cell(row["token_name"]), row["key_id"],
        ])
    scope = normalized or "all"
    if hour_filter:
        suffix = hour_filter.replace("T", "-")
    elif date_filter:
        suffix = f"{date_filter}_{date_to_filter}" if date_to_filter else date_filter
    elif month_filter:
        suffix = month_filter
    else:
        suffix = f"{export['days']}d"
    filename = f"mysearch-usage-{scope}-{suffix}-{datetime.now(timezone.utc).strftime('%Y%m%d')}.csv"
    return Response(
        content="﻿" + buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


USAGE_LOGS_HOURS_DEFAULT = 168
USAGE_LOGS_PAGE_SIZE_DEFAULT = 50
USAGE_LOGS_RESULT_VALUES = ("", "all", "success", "failed")
USAGE_LOGS_SORT_VALUES = db.USAGE_LOGS_SORT_VALUES


@app.get("/api/usage/logs")
async def usage_logs_page(
    hours: int = USAGE_LOGS_HOURS_DEFAULT,
    service: str = "",
    result: str = "",
    q: str = "",
    sort: str = "newest",
    page: int = 1,
    page_size: int = USAGE_LOGS_PAGE_SIZE_DEFAULT,
    token_id: int | None = None,
    endpoint: str = "",
    reason: str = "",
    date: str = "",
    date_to: str = "",
    hour: str = "",
    month: str = "",
    key_id: int | None = None,
    min_ms: int | None = None,
    _=Depends(verify_admin),
):
    """分页浏览 usage_logs 明细（控制台「调用日志」）；service / date / date_to / hour / month / key_id / min_ms 过滤与 CSV 导出同口径，不含凭证与请求内容。"""
    normalized = (service or "").strip().lower()
    if normalized not in USAGE_EXPORT_SERVICES:
        raise HTTPException(status_code=400, detail="unsupported service")
    normalized_result = (result or "").strip().lower()
    if normalized_result not in USAGE_LOGS_RESULT_VALUES:
        raise HTTPException(status_code=400, detail="unsupported result")
    normalized_sort = (sort or "newest").strip().lower()
    if normalized_sort not in USAGE_LOGS_SORT_VALUES:
        raise HTTPException(status_code=400, detail="unsupported sort")
    endpoint_filter = (endpoint or "").strip()
    reason_filter = (reason or "").strip()
    date_filter = _usage_logs_date_filter(date)
    date_to_filter = _usage_logs_date_to_filter(date_to)
    if date_to_filter and (not date_filter or date_to_filter < date_filter):
        raise HTTPException(status_code=400, detail="unsupported date range")
    hour_filter = _usage_logs_hour_filter(hour)
    month_filter = _usage_logs_month_filter(month)
    if min_ms is not None and min_ms < 0:
        raise HTTPException(status_code=400, detail="unsupported min_ms")
    min_ms_filter = min_ms if min_ms and min_ms > 0 else None
    payload = db.get_usage_logs_page(
        hours=max(1, min(int(hours), db.USAGE_LOGS_PAGE_HOURS_MAX)),
        service=normalized or None,
        result=normalized_result or None,
        q=q,
        sort=normalized_sort,
        page=max(1, int(page)),
        page_size=max(1, min(int(page_size), db.USAGE_LOGS_PAGE_SIZE_MAX)),
        token_id=token_id,
        endpoint=endpoint_filter or None,
        reason=reason_filter or None,
        date=date_filter or None,
        date_to=date_to_filter or None,
        key_id=key_id,
        hour=hour_filter or None,
        min_ms=min_ms_filter,
        month=month_filter or None,
    )
    payload.update({
        "service": normalized or "all",
        "result": normalized_result or "all",
        "q": (q or "").strip(),
        "sort": normalized_sort,
        "token_id": token_id,
        "endpoint": endpoint_filter,
        "reason": reason_filter,
        "date": date_filter,
        "date_to": date_to_filter,
        "hour": hour_filter,
        "month": month_filter,
        "key_id": key_id,
        "min_ms": min_ms_filter or 0,
    })
    return payload


SYSTEM_TABLES = ("usage_logs", "tool_requests", "request_attempts", "tokens", "api_keys")


def _system_table_counts():
    conn = db.get_conn()
    return {
        table: int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] or 0)
        for table in SYSTEM_TABLES
    }


def _system_backups(db_path):
    directory = os.path.join(os.path.dirname(db_path), "backups")
    if not os.path.isdir(directory):
        return {"available": False, "count": 0, "total_bytes": 0, "latest": None, "items": []}
    entries = []
    for entry in os.scandir(directory):
        try:
            if entry.is_file() and entry.name.endswith(".db"):
                stat = entry.stat()
                entries.append((stat.st_mtime, entry.name, stat.st_size))
        except OSError:
            continue
    entries.sort(key=lambda item: (item[0], item[1]), reverse=True)
    items = [
        {
            "name": name,
            "size_bytes": size,
            "created_at": datetime.fromtimestamp(mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        for mtime, name, size in entries[:5]
    ]
    return {
        "available": True,
        "count": len(entries),
        "total_bytes": sum(size for _, _, size in entries),
        "latest": items[0] if items else None,
        "items": items,
    }


BUILD_REVISION_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "BUILD_REVISION"
)


def _build_revision():
    """构建版本：优先镜像内 BUILD_REVISION 文件（随镜像更新），其次 MYSEARCH_REVISION 环境变量；去空白并截断 64 字符。"""
    try:
        with open(BUILD_REVISION_PATH, encoding="utf-8") as handle:
            value = handle.read().strip()
    except OSError:
        value = ""
    if not value:
        value = (os.environ.get("MYSEARCH_REVISION") or "").strip()
    return value[:64]


def build_system_payload():
    """系统与数据概况：DB 文件大小与各表行数、最近备份（latest + 最近 5 个 items + total_bytes）、运行时信息（含构建 revision）；不含路径、凭证与请求内容。"""
    db_path = db.get_db_path()
    size_bytes = os.path.getsize(db_path) if os.path.isfile(db_path) else 0
    return {
        "db": {"size_bytes": size_bytes, "counts": _system_table_counts()},
        "backups": _system_backups(db_path),
        "runtime": {
            "python": platform.python_version(),
            "platform": platform.system(),
            "started_at": datetime.fromtimestamp(APP_STARTED_AT, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "uptime_seconds": max(0, int(time.time() - APP_STARTED_AT)),
            "revision": _build_revision(),
        },
    }


@app.get("/api/system")
async def system_info(_=Depends(verify_admin)):
    """系统与数据概况（设置弹窗「系统与数据」），管理员鉴权；不暴露路径与凭证。"""
    return await asyncio.to_thread(build_system_payload)


@app.get("/api/admin/events")
async def list_admin_events(request: Request, _=Depends(verify_admin)):
    """最近管理操作记录（管理员鉴权）；只含动作、目标与摘要，不含密钥 / Token 明文。"""
    raw_limit = request.query_params.get("limit", "50")
    try:
        limit = int(raw_limit)
    except ValueError:
        raise HTTPException(status_code=400, detail="limit must be an integer")
    limit = max(1, min(limit, 200))
    raw_offset = request.query_params.get("offset", "0")
    try:
        offset = int(raw_offset)
    except ValueError:
        raise HTTPException(status_code=400, detail="offset must be an integer")
    offset = max(0, offset)
    raw_hours = (request.query_params.get("hours") or "").strip()
    hours = None
    if raw_hours:
        try:
            hours = int(raw_hours)
        except ValueError:
            raise HTTPException(status_code=400, detail="hours must be an integer")
        if hours <= 0:
            raise HTTPException(status_code=400, detail="hours must be positive")
        hours = min(hours, 720)
    raw_category = (request.query_params.get("category") or "").strip().lower()
    category = None if raw_category in ("", "all") else raw_category
    if category is not None and category not in db.ADMIN_EVENT_CATEGORIES:
        raise HTTPException(status_code=400, detail="category must be one of all/key/token/settings/system")
    target = (request.query_params.get("target") or "").strip() or None
    return {
        "events": db.get_admin_events(limit=limit, target=target, offset=offset, hours=hours, category=category),
        "limit": limit,
        "offset": offset,
        "total": db.count_admin_events(target=target, hours=hours, category=category),
        "hours": hours,
        "category": category,
    }


@app.post("/api/system/backup")
async def system_backup(_=Depends(verify_admin)):
    """立即创建一份 SQLite 在线备份到 backups/proxy-manual-*.db；返回备份条目（不含路径）。"""
    try:
        entry = await asyncio.to_thread(db.create_db_backup)
    except (OSError, sqlite3.Error) as exc:
        raise HTTPException(status_code=500, detail="创建备份失败") from exc
    record_admin_event("system.backup", entry.get("name", ""), f"size={entry.get('size_bytes', 0)}")
    return {"ok": True, "backup": entry}


@app.post("/api/system/backups/prune")
async def system_backups_prune(request: Request, _=Depends(verify_admin)):
    """删除 backups 目录中除最近 keep 个外的旧 .db 备份（默认保留 30 个）；返回删除统计。"""
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    keep = body.get("keep", 30)
    if isinstance(keep, bool) or not isinstance(keep, int) or keep < 1 or keep > 1000:
        raise HTTPException(status_code=400, detail="keep must be an integer between 1 and 1000")
    try:
        result = await asyncio.to_thread(db.prune_db_backups, keep)
    except (OSError, sqlite3.Error) as exc:
        raise HTTPException(status_code=500, detail="清理旧备份失败") from exc
    record_admin_event(
        "system.backup_prune",
        f"keep={keep}",
        f"removed={result['removed']} freed={result['freed_bytes']} failed={result['failed']}",
    )
    return {"ok": True, **result}


@app.get("/api/settings")
async def get_settings(request: Request, _=Depends(verify_admin)):
    return await build_settings_payload()


@app.post("/api/settings/test/tavily")
async def test_tavily_settings(request: Request, _=Depends(verify_admin)):
    try:
        body = await request.json() if request.headers.get("content-type", "").startswith("application/json") else {}
    except Exception:
        body = {}
    config = build_candidate_tavily_config(body)
    active_keys = [
        dict(row) for row in db.get_all_keys("tavily") if is_key_schedulable(dict(row))
    ]
    return await probe_tavily_connection(config, active_keys)


@app.post("/api/settings/test/social")
async def test_social_settings(request: Request, _=Depends(verify_admin)):
    try:
        body = await request.json() if request.headers.get("content-type", "").startswith("application/json") else {}
    except Exception:
        body = {}
    config = build_candidate_social_config(body)
    state = await resolve_social_gateway_state_for_config(config)
    available_upstream_keys = _available_social_upstream_keys(state["upstream_api_keys"])
    request_target = f"{state['upstream_base_url']}{state['upstream_responses_path']}"
    detail = ""
    if state["mode"] == "local" and state["resolved_upstream_api_key"]:
        detail = "本地模式已解析到可用 Key；运行时不会连接或继承上游管理后台。"
    elif state["mode"] == "local":
        detail = "本地模式尚未解析到可用 Key。"
    elif state["admin_connected"]:
        if state["admin_api_version"] == "v3":
            detail = "grok2api v3 后台已连通，并成功拉取账号与请求统计。"
        else:
            detail = "legacy v2 后台已连通，并成功拉取配置与 token 池。"
    elif state["resolved_upstream_api_key"]:
        detail = "已检测到可用上游 key，但当前未通过后台接口补充更多 token 元数据。"
    elif state["error"]:
        detail = state["error"]
    else:
        detail = "当前没有解析到可用上游 key 或客户端 token。"
    ok = bool(available_upstream_keys and state["accepted_tokens"])
    if state["mode"] == "local":
        auth_source = state["token_source"] or "本地 Key 池"
        status_label = "本地模式可用" if ok else "本地模式待配置"
        recommendation = (
            "当前仅使用本地 Social/X Key 池。"
            if ok
            else "请补充本地 Social/X Key 和客户端访问 token。"
        )
    elif state["admin_connected"]:
        auth_source = (
            "grok2api v3 管理员会话"
            if state["admin_api_version"] == "v3"
            else "grok2api v2 legacy app key"
        )
        status_label = "后台已连通"
        recommendation = "后台统计链路正常；推理仍使用独立 g2a_ client key。"
    elif ok:
        auth_source = state["token_source"] or "手动上游 key + 客户端 token"
        status_label = "已解析到可用凭证"
        recommendation = "当前已经能转发 Social / X 搜索；如果你需要更完整的 token 元数据，继续补 grok2api 后台即可。"
    else:
        auth_source = state["token_source"] or "未解析到可用鉴权"
        status_label = "诊断失败"
        recommendation = "v3 请检查后台地址、管理员用户名和密码；推理链路另行检查 g2a_ client key。"
    return {
        "ok": ok,
        "mode": state["mode"],
        "mode_source": state.get("mode_source") or "configured",
        "token_source": state["token_source"],
        "admin_connected": state["admin_connected"],
        "admin_auth_mode": state["admin_auth_mode"],
        "admin_api_version": state["admin_api_version"],
        "upstream_base_url": state["upstream_base_url"],
        "upstream_responses_path": state["upstream_responses_path"],
        "accepted_token_count": len(state["accepted_tokens"]),
        "upstream_api_key_count": len(state["upstream_api_keys"]),
        "upstream_available_key_count": len(available_upstream_keys),
        "upstream_unavailable_key_count": max(
            0,
            len(state["upstream_api_keys"]) - len(available_upstream_keys),
        ),
        "detail": detail,
        "request_target": request_target,
        "auth_source": auth_source,
        "status_label": status_label,
        "failure_reason": "" if ok else (state["error"] or detail),
        "recommendation": recommendation,
        "error": state["error"],
    }


@app.put("/api/settings/tavily")
async def update_tavily_settings(request: Request, _=Depends(verify_admin)):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Expected JSON request body")

    if "mode" in body:
        mode = str(body.get("mode") or "").strip().lower() or "auto"
        if mode not in {"auto", "pool", "upstream"}:
            raise HTTPException(status_code=400, detail="mode must be 'auto', 'pool' or 'upstream'")
        db.set_setting("tavily_mode", mode)

    text_fields = {
        "upstream_base_url": "tavily_upstream_base_url",
        "upstream_search_path": "tavily_upstream_search_path",
        "upstream_extract_path": "tavily_upstream_extract_path",
        "upstream_admin_base_url": "tavily_upstream_admin_base_url",
    }
    for field, setting_key in text_fields.items():
        if field not in body:
            continue
        value = str(body.get(field) or "").strip()
        db.set_setting(setting_key, value)

    if body.get("clear_upstream_api_key"):
        db.set_setting("tavily_upstream_api_key", "")
    elif "upstream_api_key" in body:
        value = str(body.get("upstream_api_key") or "").strip()
        if value:
            db.set_setting("tavily_upstream_api_key", value)
    if body.get("clear_upstream_admin_headers"):
        db.set_setting("tavily_upstream_admin_headers", "")
    elif "upstream_admin_headers" in body:
        value = str(body.get("upstream_admin_headers") or "").strip()
        if value:
            db.set_setting("tavily_upstream_admin_headers", value)
    if body.get("clear_upstream_admin_cookie"):
        db.set_setting("tavily_upstream_admin_cookie", "")
    elif "upstream_admin_cookie" in body:
        value = str(body.get("upstream_admin_cookie") or "").strip()
        if value:
            db.set_setting("tavily_upstream_admin_cookie", value)

    reset_stats_cache()
    record_admin_event("settings.tavily", "tavily", "fields=" + ",".join(sorted(str(key) for key in body.keys())))
    return {
        "ok": True,
        **(await build_settings_payload()),
    }


@app.get("/api/settings/social/models")
async def social_model_selection_status(_=Depends(verify_admin)):
    state = get_social_model_selection_state()
    return {
        "enabled": SOCIAL_MODEL_REFRESH_TTL_SECONDS > 0,
        "probe_interval_seconds": MODEL_PROBE_INTERVAL_SECONDS,
        "sync_interval_seconds": SOCIAL_MODEL_REFRESH_TTL_SECONDS,
        **{key: value for key, value in state.items() if key not in {"history", "scope"}},
    }


@app.post("/api/settings/social/models/refresh")
async def refresh_social_model_selection(_=Depends(verify_admin)):
    try:
        result = await probe_and_refresh_social_models(force_sync=True)
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="Model sync/probe deadline exceeded; models preserved")
    if not result["ok"]:
        status = 409 if result["reason"] in {"refresh_already_running", "configuration_changed_during_probe"} else 503
        return JSONResponse(status_code=status, content=result)
    return result


@app.put("/api/settings/social")
async def update_social_settings(request: Request, _=Depends(verify_admin)):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Expected JSON request body")

    previous = get_runtime_social_config()
    candidate = build_candidate_social_config(body)
    migrate_legacy_local_key = (
        candidate["mode"] == "local"
        and db.get_setting("social_mode") is None
        and db.get_setting("social_local_api_key") is None
        and not SOCIAL_GATEWAY_LOCAL_API_KEY
        and bool(candidate["local_api_key"])
    )

    if "mode" in body:
        db.set_setting("social_mode", candidate["mode"])

    text_fields = {
        "local_base_url": "social_local_base_url",
        "local_responses_path": "social_local_responses_path",
        "upstream_base_url": "social_upstream_base_url",
        "upstream_responses_path": "social_upstream_responses_path",
        "admin_base_url": "social_admin_base_url",
        "admin_username": "social_admin_username",
        "admin_verify_path": "social_admin_verify_path",
        "admin_config_path": "social_admin_config_path",
        "admin_tokens_path": "social_admin_tokens_path",
        "model": "social_model",
        "fallback_model": "social_fallback_model",
    }
    secret_fields = {
        "local_api_key": "social_local_api_key",
        "admin_app_key": "social_admin_app_key",
        "admin_password": "social_admin_password",
        "upstream_api_key": "social_upstream_api_key",
        "gateway_token": "social_gateway_token",
    }

    for field, setting_key in text_fields.items():
        if field not in body:
            continue
        value = str(candidate[field] or "").strip()
        db.set_setting(setting_key, value)

    if "cache_ttl_seconds" in body:
        db.set_setting("social_cache_ttl_seconds", str(candidate["cache_ttl_seconds"]))

    if "fallback_min_results" in body:
        db.set_setting(
            "social_fallback_min_results",
            str(candidate["fallback_min_results"]),
        )

    for field, setting_key in secret_fields.items():
        if body.get(f"clear_{field}"):
            db.set_setting(setting_key, "")
            continue
        if field not in body:
            continue
        value = str(candidate[field] or "").strip()
        if value:
            db.set_setting(setting_key, value)

    if (
        migrate_legacy_local_key
        and "local_api_key" not in body
        and not body.get("clear_local_api_key")
    ):
        db.set_setting("social_local_api_key", candidate["local_api_key"])

    clear_social_key_schedule = any(
        field in body and previous.get(field) != candidate.get(field)
        for field in (
            "mode", "local_base_url", "local_responses_path",
            "upstream_base_url", "upstream_responses_path",
        )
    ) or any(
        body.get(f"clear_{field}")
        or (body.get(field) and candidate.get(field) and previous.get(field) != candidate.get(field))
        for field in ("local_api_key", "upstream_api_key", "admin_app_key")
    )
    reset_social_gateway_cache(clear_key_schedule=clear_social_key_schedule)
    reset_stats_cache()
    record_admin_event("settings.social", "social", "fields=" + ",".join(sorted(str(key) for key in body.keys())))
    return {
        "ok": True,
        **(await build_settings_payload()),
    }


@app.put("/api/settings/social/keys/{key_id}/resume")
async def resume_social_upstream_key(key_id: str, _=Depends(verify_admin)):
    state = await resolve_social_gateway_state(force=True)
    resumed = _resume_social_upstream_key(key_id, state["upstream_api_keys"])
    if resumed is None:
        raise HTTPException(status_code=404, detail="Social upstream key not found")
    reset_stats_cache()
    record_admin_event("social.key.resume", "social", f"key_id={key_id}")
    return {
        "ok": True,
        "resumed": resumed,
        **(await build_settings_payload()),
    }


@app.get("/api/keys")
async def list_keys(request: Request, _=Depends(verify_admin)):
    raw_service = request.query_params.get("service")
    service = get_service(raw_service) if raw_service else None
    keys = mask_key_rows([dict(key) for key in db.get_all_keys(service)])
    return {"keys": keys}


@app.post("/api/usage/sync")
async def sync_usage(request: Request, _=Depends(verify_admin)):
    try:
        body = await request.json() if request.headers.get("content-type", "").startswith("application/json") else {}
    except Exception:
        body = {}
    service = get_service(body.get("service"), default="tavily")
    force = bool(body.get("force", True))
    key_id = body.get("key_id")
    result = await sync_usage_cache(force=force, key_id=key_id, service=service)
    reset_stats_cache()
    record_admin_event("usage.sync", service, f"force={int(bool(force))} key_id={key_id or ''}")
    keys = [dict(key) for key in db.get_all_keys(service)]
    return {
        "ok": True,
        "service": service,
        "result": result,
        "real_quota": build_real_quota_summary(keys),
    }


@app.post("/api/keys")
async def add_keys(request: Request, _=Depends(verify_key_upload)):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    service = get_service(body.get("service"), default="tavily")
    raw_reactivate = body.get("reactivate", False)
    if isinstance(raw_reactivate, bool):
        reactivate = raw_reactivate
    elif isinstance(raw_reactivate, int) and raw_reactivate in {0, 1}:
        reactivate = bool(raw_reactivate)
    elif isinstance(raw_reactivate, str) and raw_reactivate.strip().lower() in {
        "true",
        "false",
        "1",
        "0",
        "yes",
        "no",
        "on",
        "off",
    }:
        reactivate = raw_reactivate.strip().lower() in {"true", "1", "yes", "on"}
    else:
        raise HTTPException(status_code=400, detail="'reactivate' must be a boolean")
    if "file" in body:
        file_content = body["file"]
        if not isinstance(file_content, str):
            raise HTTPException(status_code=400, detail="'file' must be a string")
        result = db.ingest_keys_from_text(
            file_content,
            service=service,
            reactivate=reactivate,
        )
        if result["imported"]:
            pool.invalidate(service)
            pool.reload(service)
        reset_stats_cache()
        record_admin_event(
            "key.import",
            service,
            f"inserted={result['inserted']} reactivated={result['reactivated']} duplicates={result['duplicates']} disabled={result['disabled']} invalid={result['invalid']}",
        )
        return {"ok": True, "service": service, **result}
    if "key" in body:
        try:
            result = db.ingest_key(
                body["key"],
                body.get("email", ""),
                service=service,
                reactivate=reactivate,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        if result["inserted"] or result["reactivated"]:
            pool.invalidate(service)
            pool.reload(service)
        reset_stats_cache()
        record_admin_event("key.add", f"{service}#{result['id']}", f"status={result['status']}")
        return {
            "ok": True,
            "service": service,
            "id": result["id"],
            "status": result["status"],
            "imported": int(result["inserted"] or result["reactivated"]),
            "inserted": int(result["inserted"]),
            "reactivated": int(result["reactivated"]),
            "duplicates": int(result["status"] == "duplicate"),
            "disabled": int(result["status"] == "disabled"),
            "invalid": 0,
            "metadata_updated": int(result["metadata_updated"]),
        }
    raise HTTPException(status_code=400, detail="Provide 'key' or 'file'")


@app.post("/api/keys/bulk")
async def bulk_keys(request: Request, _=Depends(verify_admin)):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    service = get_service(body.get("service"), default="tavily")
    action = str(body.get("action") or "").strip().lower()
    if action not in {"enable", "disable", "delete"}:
        raise HTTPException(status_code=400, detail="action must be enable, disable or delete")
    raw_ids = body.get("ids")
    if not isinstance(raw_ids, list) or not raw_ids:
        raise HTTPException(status_code=400, detail="ids must be a non-empty array of key IDs")
    if len(raw_ids) > 1000:
        raise HTTPException(status_code=400, detail="Too many key IDs (max 1000)")
    ids = []
    for raw_id in raw_ids:
        if isinstance(raw_id, bool) or not isinstance(raw_id, int) or raw_id <= 0:
            raise HTTPException(status_code=400, detail="ids must be a non-empty array of key IDs")
        if raw_id not in ids:
            ids.append(raw_id)
    pool.invalidate(service)
    try:
        if action == "delete":
            changed = db.delete_keys_bulk(ids, service)
        else:
            changed = db.toggle_keys_bulk(ids, action == "enable", service)
    finally:
        pool.reload(service)
    reset_stats_cache()
    record_admin_event(f"key.bulk.{action}", service, f"count={changed}")
    return {
        "ok": True,
        "service": service,
        "action": action,
        "updated": changed,
        "deleted": changed if action == "delete" else 0,
    }


@app.delete("/api/keys/{key_id}")
async def remove_key(key_id: int, _=Depends(verify_admin)):
    key_row = db.get_key_by_id(key_id)
    if not key_row:
        raise HTTPException(status_code=404, detail="Key not found")
    pool.invalidate(key_row["service"])
    db.delete_key(key_id)
    pool.reload(key_row["service"])
    reset_stats_cache()
    record_admin_event("key.delete", f"{key_row['service']}#{key_id}")
    return {"ok": True}


@app.put("/api/keys/{key_id}/toggle")
async def toggle_key(key_id: int, request: Request, _=Depends(verify_admin)):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    key_row = db.get_key_by_id(key_id)
    if not key_row:
        raise HTTPException(status_code=404, detail="Key not found")
    raw = body.get("active", 1)
    if isinstance(raw, str):
        active = 0 if raw.strip().lower() in {"false", "0", "no", "off"} else 1
    else:
        try:
            active = 1 if int(raw) else 0
        except (TypeError, ValueError):
            active = 1
    pool.invalidate(key_row["service"])
    db.toggle_key(key_id, active)
    pool.reload(key_row["service"])
    reset_stats_cache()
    record_admin_event("key.enable" if active else "key.disable", f"{key_row['service']}#{key_id}")
    return {"ok": True}


@app.patch("/api/keys/{key_id}")
async def update_key_metadata(key_id: int, request: Request, _=Depends(verify_admin)):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    if "email" not in body:
        raise HTTPException(status_code=400, detail="Provide 'email'")
    email = str(body.get("email") or "").strip()
    if len(email) > 200:
        raise HTTPException(status_code=400, detail="Email too long (max 200)")
    key_row = db.get_key_by_id(key_id)
    if not key_row:
        raise HTTPException(status_code=404, detail="Key not found")
    updated = db.update_key_email(key_id, email)
    reset_stats_cache()
    record_admin_event("key.email", f"{key_row['service']}#{key_id}", email)
    return {"key": mask_key_rows([dict(updated)])[0]}


@app.get("/api/tokens")
async def list_tokens(request: Request, _=Depends(verify_admin)):
    raw_service = request.query_params.get("service")
    service = get_token_service(raw_service) if raw_service else None
    tokens = [dict(token) for token in db.get_all_tokens(service)]
    # 每个 token 按自身 service 统计，因此按 service 分组后各发一条聚合查询。
    stats_by_service = {}
    for token in tokens:
        stats_by_service.setdefault(token["service"], []).append(token["id"])
    token_stats = {}
    for token_service, token_ids in stats_by_service.items():
        # 历史遗留的 token service（如旧版 social）不在 usage_logs 的服务过滤集合内：
        # 这类 Token 只按 token_id 聚合（与 mysearch 通用 Token 同口径），避免 normalize_service 抛 500。
        stats_service = token_service if token_service in (*db.SUPPORTED_SERVICES, "mysearch") else None
        token_stats.update(db.get_token_usage_stats(token_ids, service=stats_service))
    for token in tokens:
        token["stats"] = token_stats[token["id"]]
    return {"tokens": tokens}


@app.post("/api/internal/mysearch/token")
async def bootstrap_mysearch_token(request: Request, _=Depends(verify_mysearch_bootstrap)):
    try:
        body = await request.json()
        if not isinstance(body, dict):
            body = {}
    except Exception:
        body = {}
    token, created = issue_mysearch_bootstrap_token(body.get("name", ""))
    if created:
        record_admin_event("token.bootstrap", f"{token['service']}#{token['id']}", token.get("name") or "")
    return {
        "ok": True,
        "created": created,
        "token": token["token"],
        "token_name": token["name"],
        "service": token["service"],
    }


@app.post("/api/tokens")
async def create_token(request: Request, _=Depends(verify_admin)):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    service = get_token_service(body.get("service"), default="tavily")
    token = db.create_token(body.get("name", ""), service=service)
    reset_stats_cache()
    record_admin_event("token.create", f"{service}#{token['id']}", token["name"] or "")
    return {"token": dict(token)}


@app.patch("/api/tokens/{token_id}")
async def update_token_metadata(token_id: int, request: Request, _=Depends(verify_admin)):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    if "name" not in body:
        raise HTTPException(status_code=400, detail="Provide 'name'")
    name = str(body.get("name") or "").strip()
    if len(name) > 120:
        raise HTTPException(status_code=400, detail="Name too long (max 120)")
    token_row = db.get_token_by_id(token_id)
    if not token_row:
        raise HTTPException(status_code=404, detail="Token not found")
    updated = db.update_token_name(token_id, name)
    reset_stats_cache()
    record_admin_event("token.rename", f"{token_row['service']}#{token_id}", name)
    return {"token": dict(updated)}


@app.delete("/api/tokens/{token_id}")
async def remove_token(token_id: int, _=Depends(verify_admin)):
    token_row = db.get_token_by_id(token_id)
    if not token_row:
        raise HTTPException(status_code=404, detail="Token not found")
    db.delete_token(token_id)
    reset_stats_cache()
    record_admin_event("token.delete", f"{token_row['service']}#{token_id}")
    return {"ok": True}


@app.put("/api/password")
async def change_password(request: Request, _=Depends(verify_admin)):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Expected JSON request body")
    new_pwd = str(body.get("password") or "").strip()
    if not new_pwd or len(new_pwd) < 4:
        raise HTTPException(status_code=400, detail="Password too short (min 4)")
    db.set_setting("admin_password", new_pwd)
    record_admin_event("system.password", "", "updated")
    response = JSONResponse({"ok": True})
    apply_admin_session_cookie(response, request, new_pwd)
    return response
