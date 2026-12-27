"""Usage payload normalization shared by the proxy usage sync paths."""
from __future__ import annotations

from runtime import compute_remaining, parse_usage_number

def normalize_usage_payload(service, payload):
    if service == "tavily":
        key_info = payload.get("key") or {}
        account_info = payload.get("account") or {}

        key_used = parse_usage_number(key_info.get("usage"))
        key_limit = parse_usage_number(key_info.get("limit"))
        account_used = parse_usage_number(account_info.get("plan_usage"))
        account_limit = parse_usage_number(account_info.get("plan_limit"))
        account_remaining = compute_remaining(account_limit, account_used)
        paygo_used = parse_usage_number(account_info.get("paygo_usage"))
        paygo_limit = parse_usage_number(account_info.get("paygo_limit"))
        paygo_known = all(value is not None and value >= 0 for value in (paygo_used, paygo_limit))
        if paygo_known and account_remaining is not None:
            account_remaining += compute_remaining(paygo_limit, paygo_used)
            account_used += paygo_used
            account_limit += paygo_limit
        elif account_remaining == 0:
            # A depleted plan alone cannot prove the PAYG allowance is depleted.
            account_remaining = None

        return {
            "key_used": key_used,
            "key_limit": key_limit,
            "key_remaining": compute_remaining(key_limit, key_used),
            "account_plan": (account_info.get("current_plan") or "").strip(),
            "account_used": account_used,
            "account_limit": account_limit,
            "account_remaining": account_remaining,
        }

    current_raw = payload.get("current")
    current_data = (current_raw.get("data") or {}) if isinstance(current_raw, dict) else {}
    history_raw = payload.get("historical")
    history_periods = [
        item for item in ((history_raw.get("periods") or []) if isinstance(history_raw, dict) else [])
        if isinstance(item, dict)
    ]
    if history_periods:
        latest_period = max(
            history_periods,
            key=lambda item: ((item.get("endDate") or ""), (item.get("startDate") or "")),
        )
        current_period_rows = [
            item for item in history_periods
            if item.get("startDate") == latest_period.get("startDate")
            and item.get("endDate") == latest_period.get("endDate")
        ]
    else:
        current_period_rows = []

    account_remaining = parse_usage_number(current_data.get("remainingCredits"))
    plan_credits = parse_usage_number(current_data.get("planCredits"))
    account_used = sum(
        parse_usage_number(
            item.get("totalCredits")
            if item.get("totalCredits") is not None
            else item.get("creditsUsed")
        )
        or 0
        for item in current_period_rows
    )
    account_limit = None
    if account_remaining is not None:
        account_limit = account_remaining + account_used

    if plan_credits is None:
        account_plan = "Firecrawl"
    else:
        account_plan = f"Plan credits {plan_credits}"

    return {
        "key_used": None,
        "key_limit": None,
        "key_remaining": None,
        "account_plan": account_plan,
        "account_used": account_used,
        "account_limit": account_limit,
        "account_remaining": account_remaining,
    }


