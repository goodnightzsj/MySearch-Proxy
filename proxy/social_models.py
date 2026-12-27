"""Social/X 上游模型目录与探测的 HTTP 适配器。

模型选模编排（同步目录 -> 逐个探测 -> 写回主备）留在 ``server``；这里只有四个
发 HTTP 的叶子函数。``client`` 与两个下游取数函数由调用方显式传入，``server``
保留同名薄封装，因此既有 ``patch.object(server, ...)`` 点全部继续生效。
"""
from __future__ import annotations

import asyncio
import json
import logging
import time

import httpx

from social_config import SOCIAL_GATEWAY_V3_ADMIN_PREFIX
from social_payloads import (
    build_social_search_upstream_payload,
    build_trusted_social_citations,
    normalize_social_search_response,
)

try:
    from mysearch.grok_model_refresh import (
        build_probe_payload,
        collect_candidates_from_model_list,
        collect_text_candidates,
        evaluate_search_probe,
        merge_candidates,
        MODEL_PROBE_TIMEOUT_SECONDS,
        PROBE_QUERIES,
    )
except ImportError:  # pragma: no cover - 极端隔离部署兜底
    build_probe_payload = None  # type: ignore[assignment]
    collect_candidates_from_model_list = None  # type: ignore[assignment]
    collect_text_candidates = None  # type: ignore[assignment]
    evaluate_search_probe = None  # type: ignore[assignment]
    merge_candidates = None  # type: ignore[assignment]
    MODEL_PROBE_TIMEOUT_SECONDS = 90  # type: ignore[assignment]
    PROBE_QUERIES = ()  # type: ignore[assignment]

logger = logging.getLogger(__name__)


async def fetch_social_upstream_json(root_base, path, api_key, client, timeout=30.0):
    """对上游 OpenAI 兼容端点发一次 GET，返回 JSON 或 None。"""
    try:
        response = await client.get(
            f"{root_base}{path}",
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout,
        )
    except Exception as exc:
        logger.warning("social upstream fetch %s failed: %s", path, exc)
        return None
    if response.status_code != 200:
        return None
    try:
        return response.json()
    except Exception:
        return None


async def probe_social_model(root_base, api_key, model_id, client, timeout=None, query=None):
    """用生产提示词验证搜索交付；网络故障不标记成模型不支持搜索。"""
    if build_probe_payload is None or evaluate_search_probe is None:
        return False, {"reason": "probe helpers unavailable"}
    query = query or PROBE_QUERIES[0]
    budget = timeout or MODEL_PROBE_TIMEOUT_SECONDS
    started = time.monotonic()
    evidence = {}
    try:
        response = await asyncio.wait_for(client.post(
            f"{root_base}/v1/responses",
            json=build_social_search_upstream_payload({"query": query, "max_results": 3}, model_id),
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=budget,
        ), timeout=budget)
        evidence["http_status"] = response.status_code
        if response.status_code != 200:
            detail = response.text.lower()
            if "socks" in detail:
                reason = "network_socks"
            elif response.status_code in (401, 403):
                reason = "auth_rejected"
            elif response.status_code == 429:
                # 上游模型额度耗尽（结构化 code）是**模型作用域**的，不是
                # gateway 凭证失效；必须与普通限流区分，否则整轮探测会被
                # 一个没额度的模型提前中止（见 _probe_and_refresh_social_models）。
                reason = (
                    "model_quota_exhausted"
                    if "upstream_quota_exhausted" in detail
                    else "rate_limited"
                )
            elif response.status_code == 404:
                reason = "model_not_found"
            elif response.status_code >= 500:
                reason = "upstream_error"
            else:
                reason = "http_error"
            evidence["reason"] = reason
        else:
            payload = response.json()
            if not isinstance(payload, dict):
                raise ValueError("expected response object")
            evidence.update(evaluate_search_probe(payload))
            trusted = build_trusted_social_citations(payload)
            normalized = normalize_social_search_response(query, payload, 3, model=model_id)
            evidence["result_count"] = len(normalized["results"])
            evidence["content_result_count"] = sum(bool(row["text"].strip()) for row in normalized["results"])
            evidence["status_ids"] = len(trusted)
            named_search_calls = any(
                isinstance(item, dict) and "tool_call" in str(item.get("type", ""))
                and str(item.get("name") or (item.get("function") or {}).get("name") or "")
                in {"x_search", "x_keyword_search", "x_semantic_search", "x_thread_fetch"}
                for item in payload.get("output", []) if isinstance(item, dict)
            )
            evidence["search_capable"] = bool(named_search_calls and trusted and normalized["results"])
            if not evidence["search_capable"]:
                evidence["reason"] = "search_evidence_missing"
            elif not evidence["content_result_count"]:
                evidence["search_capable"] = False
                evidence["reason"] = "search_content_missing"
    except (asyncio.TimeoutError, httpx.TimeoutException):
        evidence = {"reason": "timeout"}
    except httpx.RequestError:
        evidence = {"reason": "network_error"}
    except (ValueError, TypeError, AttributeError):
        evidence = {"reason": "invalid_response"}
    evidence["latency_ms"] = round((time.monotonic() - started) * 1000)
    return bool(evidence.get("search_capable", False)), evidence


async def sync_social_upstream_models(config, access_token, client):
    """与 grok2api 模型页同一 POST/SSE 合同；EOF、心跳、200 均不等于完成。"""
    response = await asyncio.wait_for(client.post(
        f"{config['admin_base_url']}{SOCIAL_GATEWAY_V3_ADMIN_PREFIX}/models/sync",
        headers={"Authorization": f"Bearer {access_token}", "Accept": "text/event-stream"},
        timeout=180,
    ), timeout=180)
    if response.status_code != 200 or "text/event-stream" not in response.headers.get("content-type", ""):
        raise RuntimeError(f"model sync invalid response (HTTP {response.status_code})")
    completed = None
    for block in response.text.replace("\r\n", "\n").split("\n\n"):
        event = ""
        data = []
        for line in block.splitlines():
            if line.startswith("event:"):
                event = line[6:].strip()
            elif line.startswith("data:"):
                data.append(line[5:].lstrip())
        if event == "error":
            raise RuntimeError("grok2api model sync failed")
        if event == "complete":
            value = json.loads("\n".join(data))
            count = value.get("synced") if isinstance(value, dict) else None
            if type(count) is not int or count < 0:
                raise ValueError("model sync complete missing valid synced count")
            completed = count
    if completed is None:
        raise RuntimeError("model sync stream ended without complete")
    return {"ok": True, "synced": completed}


async def collect_social_model_candidates(
    config,
    root_base,
    api_key,
    access_token,
    client,
    *,
    fetch_admin_v3_json,
    fetch_upstream_json,
):
    candidates = []
    warnings = []
    if access_token:
        # 管理接口默认只有20条；必须分页，且不把静态 available 当搜索能力。
        try:
            for page in range(1, 27):
                payload = await fetch_admin_v3_json(
                    config, f"{SOCIAL_GATEWAY_V3_ADMIN_PREFIX}/models?page={page}&pageSize=100", access_token
                )
                if not isinstance(payload.get("items"), list) or type(payload.get("total")) is not int:
                    raise ValueError("invalid model catalog page")
                candidates.extend(collect_text_candidates(payload))
                size = payload.get("pageSize", 100)
                if type(size) is not int or size < 1:
                    raise ValueError("invalid model catalog page size")
                if page * size >= payload["total"]:
                    break
            else:
                raise ValueError("model catalog exceeds 26 page limit")
        except (RuntimeError, ValueError, httpx.HTTPError) as exc:
            warnings.append(f"admin_catalog_failed:{type(exc).__name__}")
    else:
        warnings.append("admin_catalog_unavailable")
    payload = await fetch_upstream_json(root_base, "/v1/models", api_key)
    if isinstance(payload, dict) and any(isinstance(payload.get(key), list) for key in ("data", "models")):
        candidates.extend(collect_candidates_from_model_list(payload))
    else:
        warnings.append("public_catalog_unavailable")
    return merge_candidates(candidates), warnings
