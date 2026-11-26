"""Shared daily LLM spend, grouped by UTC date."""
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

from .config import settings
from .redis_client import r

# Mock pricing in USD per 1,000 tokens.
PRICE_INPUT_PER_1K = 0.00015
PRICE_OUTPUT_PER_1K = 0.0006


def check_budget(now: datetime) -> None:
    spent = float(r.get(f"day14:cost:{now.date()}") or 0)
    if spent >= settings.daily_budget_usd:
        raise HTTPException(status_code=402, detail="Daily budget exhausted")


def record_cost(now: datetime, input_tokens: int, output_tokens: int) -> float:
    cost = (input_tokens * PRICE_INPUT_PER_1K + output_tokens * PRICE_OUTPUT_PER_1K) / 1000
    key = f"day14:cost:{now.date()}"
    expires = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    with r.pipeline() as transaction:
        transaction.incrbyfloat(key, cost)
        transaction.expireat(key, expires.astimezone(timezone.utc))
        transaction.execute()
    return cost