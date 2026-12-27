"""Social/X payload shaping and upstream response normalization.

Pure builders for the grok2api-compatible social path: response text/citation
extraction, search payload construction, attempt summaries and route metadata.
No module state: callers pass config/values explicitly so tests can patch the
server module without this module caching stale collaborators.
"""
from __future__ import annotations

import json
import os
import re

from mysearch.social_normalization import (
    build_social_result,
    count_social_citations,
    count_social_results,
    effective_social_fallback_threshold,
    has_social_fallback,
    is_supported_social_result_url,
    normalize_citation,
    normalize_result_item,
    normalize_social_match_url,
)
from runtime import get_setting_text

try:
    from mysearch.config import _resolve_grok_models
except ImportError:  # pragma: no cover - 极端隔离部署兜底
    _resolve_grok_models = None  # type: ignore[assignment]

def _default_social_model() -> str:
    if _resolve_grok_models is not None:
        resolved = _resolve_grok_models()
        if resolved:
            return resolved[0].id
    return "grok-4.20-0309"


def _default_social_fallback_model(primary: str) -> str:
    if _resolve_grok_models is not None:
        resolved = _resolve_grok_models()
        if len(resolved) >= 2:
            return resolved[1].id
    return "grok-4.3" if primary != "grok-4.3" else primary


_default_model = _default_social_model()
SOCIAL_GATEWAY_MODEL = os.environ.get("SOCIAL_GATEWAY_MODEL", "").strip() or _default_model
SOCIAL_GATEWAY_FALLBACK_MODEL = (
    os.environ.get("SOCIAL_GATEWAY_FALLBACK_MODEL", "").strip()
    or _default_social_fallback_model(_default_model)
)




def extract_response_text(payload):
    if isinstance(payload.get("output_text"), str) and payload.get("output_text").strip():
        return payload["output_text"].strip()

    parts = []
    for item in payload.get("output", []) or []:
        if not isinstance(item, dict):
            continue
        content = item.get("content") or []
        if isinstance(content, str) and content.strip():
            parts.append(content.strip())
            continue
        if not isinstance(content, list):
            continue
        for part in content:
            if not isinstance(part, dict):
                continue
            text = part.get("text")
            if isinstance(text, str) and text.strip():
                parts.append(text.strip())
                continue
            if isinstance(text, dict) and isinstance(text.get("value"), str) and text["value"].strip():
                parts.append(text["value"].strip())
    return "\n".join(parts).strip()


def extract_json_object(text):
    candidates = []
    stripped = text.strip()
    if stripped:
        candidates.append(stripped)

    fenced = re.findall(r"```(?:json)?\s*(.*?)```", stripped, flags=re.DOTALL | re.IGNORECASE)
    candidates.extend(item.strip() for item in fenced if item.strip())

    decoder = json.JSONDecoder()
    seen = set()
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        try:
            parsed = json.loads(candidate)
        except Exception:
            parsed = None
        if isinstance(parsed, dict):
            return parsed

        start = candidate.find("{")
        while start != -1:
            try:
                parsed, _ = decoder.raw_decode(candidate[start:])
            except Exception:
                start = candidate.find("{", start + 1)
                continue
            if isinstance(parsed, dict):
                return parsed
            start = candidate.find("{", start + 1)
    return {}


def extract_upstream_citations(payload):
    raw_citations = payload.get("citations") or []
    normalized = []
    seen = set()

    if isinstance(raw_citations, list):
        for item in raw_citations:
            citation = normalize_citation(item)
            if citation is None:
                continue
            url = citation.get("url", "")
            if url and url in seen:
                continue
            if url:
                seen.add(url)
            normalized.append(citation)

    if normalized:
        return normalized

    for output_item in payload.get("output", []) or []:
        if not isinstance(output_item, dict):
            continue
        content_items = output_item.get("content") or []
        if not isinstance(content_items, list):
            continue
        for content_item in content_items:
            if not isinstance(content_item, dict):
                continue
            for annotation in content_item.get("annotations") or []:
                citation = normalize_citation(annotation)
                if citation is None:
                    continue
                url = citation.get("url", "")
                if url and url in seen:
                    continue
                if url:
                    seen.add(url)
                normalized.append(citation)
    return normalized


def build_trusted_social_citations(payload):
    citations = []
    seen = set()
    for item in extract_upstream_citations(payload):
        url = (item.get("url") or "").strip()
        match_url = normalize_social_match_url(url)
        if not match_url or match_url in seen:
            continue
        seen.add(match_url)
        citations.append(
            {
                "title": (item.get("title") or "").strip(),
                "url": url,
                "match_url": match_url,
            }
        )
    return citations


def build_social_search_upstream_payload(body, model):
    model = (model or "").strip() or get_setting_text("social_model", SOCIAL_GATEWAY_MODEL) or SOCIAL_GATEWAY_MODEL
    query = str(body.get("query") or "").strip()
    try:
        max_results = max(1, min(int(body.get("max_results") or 5), 10))
    except (TypeError, ValueError):
        max_results = 5
    tools = [{"type": "x_search"}]
    tool = tools[0]
    if body.get("allowed_x_handles"):
        tool["allowed_x_handles"] = body["allowed_x_handles"]
    if body.get("excluded_x_handles"):
        tool["excluded_x_handles"] = body["excluded_x_handles"]
    if body.get("from_date"):
        tool["from_date"] = body["from_date"]
    if body.get("to_date"):
        tool["to_date"] = body["to_date"]
    if body.get("include_x_images"):
        tool["enable_image_understanding"] = True
    if body.get("include_x_videos"):
        tool["enable_video_understanding"] = True

    prompt = (
        "Use x_search to find relevant X posts.\n"
        f"Query: {query}\n"
        f'Return JSON only with this schema and no markdown: {{"answer": string, "results": [{{"title": string, '
        f'"url": string, "text": string, "author": string, "handle": string, "created_at": string, '
        f'"why_relevant": string}}]}}.\n'
        f"Return up to {max_results} results. Prefer direct x.com status URLs. "
        "Use empty strings for unknown fields."
    )
    return {
        "model": model,
        "input": [{"role": "user", "content": prompt}],
        "tools": tools,
        "temperature": 0,
        "store": False,
        "stream": False,
    }


def build_social_attempt_summary(
    model,
    ok,
    *,
    response=None,
    error="",
    status_code=None,
    latency_ms=None,
    failure_kind="",
    retry_after_seconds=None,
):
    attempt = {
        "model": model,
        "ok": bool(ok),
        "status_code": status_code,
        "result_count": count_social_results(response),
        "citation_count": count_social_citations(response),
    }
    if latency_ms is not None:
        attempt["latency_ms"] = latency_ms
    if failure_kind:
        attempt["failure_kind"] = failure_kind
    if retry_after_seconds is not None:
        attempt["retry_after_seconds"] = retry_after_seconds
    if error:
        attempt["error"] = error
    if response is not None:
        attempt["response"] = response
    return attempt


def build_social_route_metadata(
    selected_attempt,
    attempts,
    *,
    fallback_model,
    fallback_reason,
    fallback_min_results,
    requested_max_results,
):
    primary_model = attempts[0]["model"] if attempts else ""
    selected_model = (selected_attempt or {}).get("model") or primary_model
    route_attempts = []
    for item in attempts:
        route_item = {
            "model": item.get("model", ""),
            "ok": bool(item.get("ok")),
            "status_code": item.get("status_code"),
            "result_count": int(item.get("result_count") or 0),
            "citation_count": int(item.get("citation_count") or 0),
        }
        if item.get("latency_ms") is not None:
            route_item["latency_ms"] = item["latency_ms"]
        if item.get("failure_kind"):
            route_item["failure_kind"] = item["failure_kind"]
        if item.get("retry_after_seconds") is not None:
            route_item["retry_after_seconds"] = item["retry_after_seconds"]
        if item.get("error"):
            route_item["error"] = item["error"]
        route_attempts.append(route_item)

    fallback_attempted = len(attempts) > 1
    fallback_target = attempts[1]["model"] if fallback_attempted else (fallback_model or "").strip()
    return {
        "selected_model": selected_model,
        "attempt_count": len(attempts),
        "attempts": route_attempts,
        "fallback": {
            "configured": has_social_fallback(primary_model, fallback_model),
            "triggered": fallback_attempted,
            "used": bool(fallback_attempted and selected_model == fallback_target),
            "reason": fallback_reason or "",
            "threshold": effective_social_fallback_threshold(
                fallback_min_results,
                requested_max_results,
            ),
            "from": primary_model,
            "to": fallback_target,
            "selected_model": selected_model,
        },
    }


def attach_social_route_metadata(
    response,
    selected_attempt,
    attempts,
    *,
    fallback_model,
    fallback_reason,
    fallback_min_results,
    requested_max_results,
):
    payload = dict(response or {})
    tool_usage = dict(payload.get("tool_usage") or {})
    tool_usage["social_search_calls"] = len(attempts)
    tool_usage["model"] = (selected_attempt or {}).get("model") or tool_usage.get("model") or ""
    payload["tool_usage"] = tool_usage
    payload["route"] = build_social_route_metadata(
        selected_attempt,
        attempts,
        fallback_model=fallback_model,
        fallback_reason=fallback_reason,
        fallback_min_results=fallback_min_results,
        requested_max_results=requested_max_results,
    )
    return payload


def normalize_social_search_response(query, payload, max_results, *, model=None):
    text = extract_response_text(payload)
    structured = extract_json_object(text)
    parsed_results = structured.get("results") if isinstance(structured, dict) else []
    answer = (structured.get("answer") or "").strip() if isinstance(structured, dict) else ""
    if not answer:
        answer = text

    trusted_citations = build_trusted_social_citations(payload)
    trusted_map = {item["match_url"]: item for item in trusted_citations}
    matched_results = {}
    fallback_results = []
    seen_fallback = set()

    for item in parsed_results or []:
        normalized = normalize_result_item(item)
        if normalized is None:
            continue
        match_url = normalize_social_match_url(normalized.get("url", ""))
        if trusted_map:
            if match_url and match_url in trusted_map and match_url not in matched_results:
                matched_results[match_url] = normalized
            continue
        if not match_url or match_url in seen_fallback:
            continue
        seen_fallback.add(match_url)
        fallback_results.append(normalized)
        if len(fallback_results) >= max_results:
            break

    if trusted_citations:
        # 模型在正文里描述过的帖子优先。annotations 是上游工具结果的原始顺序
        # （实测 14 条），与模型实际挑选并写进 results[] 的子集（3 条）不同步；
        # 直接切前 max_results 条会返回一批模型从未提及的 URL，matched 取不到，
        # title/text/author 全空——这正是"看不到具体结果"的来源。
        #
        # `matched_results` 的插入顺序就是模型在 results[] 里的排序，直接复用。
        # 未匹配的 citations 随后补足，防编造语义不变：候选集仍全部来自
        # trusted_citations，模型自造的 ID 依然进不来。
        matched_citations = [
            trusted_map[key] for key in matched_results if key in trusted_map
        ]
        unmatched_citations = [
            item for item in trusted_citations if item["match_url"] not in matched_results
        ]
        ordered = (matched_citations + unmatched_citations)[:max_results]
        citations = [
            {"title": item.get("title", ""), "url": item.get("url", "")}
            for item in ordered
        ]
        results = [
            build_social_result(citation=item, matched=matched_results.get(item["match_url"]))
            for item in ordered
        ]
    else:
        results = fallback_results[:max_results]
        citations = [
            {"title": item.get("title", ""), "url": item.get("url", "")}
            for item in results
            if is_supported_social_result_url(item.get("url", ""))
        ]

    return {
        "query": query,
        "answer": answer,
        "results": results,
        "citations": citations,
        "tool_usage": {
            "social_search_calls": 1,
            "model": model or payload.get("model") or SOCIAL_GATEWAY_MODEL,
        },
    }


