"""Request/response forwarding helpers for the proxy routes.

Header allow-lists, JSON body parsing and raw response forwarding. Kept free
of module state so ``server`` remains the single place tests patch.
"""
from __future__ import annotations

import json

from fastapi.responses import Response

def build_forward_headers(request, real_key):
    skip_headers = {
        "authorization",
        "content-length",
        "transfer-encoding",
        "host",
        "x-admin-password",
        "x-api-key",
        "x-bootstrap-token",
        "cookie",
        "set-cookie",
        "x-forwarded-for",
        "x-real-ip",
        "x-forwarded-host",
        "x-forwarded-proto",
    }
    headers = {
        key: value
        for key, value in request.headers.items()
        if key.lower() not in skip_headers
    }
    headers["Authorization"] = f"Bearer {real_key}"
    return headers


def build_exa_forward_headers(request, real_key):
    # Do not forward arbitrary inbound headers to Exa. We observed intermittent
    # upstream failures when proxying edge/CDN headers verbatim.
    headers = {
        "x-api-key": real_key,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "MySearch-Proxy/1.0",
    }
    return headers


async def parse_json_body(request):
    raw_body = await request.body()
    if not raw_body:
        return raw_body, None
    content_type = request.headers.get("content-type", "").lower()
    if "application/json" not in content_type:
        return raw_body, None
    try:
        return raw_body, json.loads(raw_body.decode("utf-8"))
    except Exception:
        return raw_body, None


def forward_raw_response(resp):
    """尽量保留上游返回格式，避免把非 JSON Firecrawl 响应再包一层。"""
    content_type = resp.headers.get("content-type", "")
    return Response(
        content=resp.content,
        status_code=resp.status_code,
        media_type=content_type or None,
        headers=_upstream_retry_headers(resp),
    )


def _upstream_retry_headers(resp):
    retry_after = str(resp.headers.get("retry-after") or "").strip()
    return {"Retry-After": retry_after} if retry_after else None


