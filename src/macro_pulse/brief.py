"""Assemble the combined morning brief."""

from __future__ import annotations

import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

from macro_pulse.constants import DEFAULT_TZ
from macro_pulse.http import build_async_client
from macro_pulse.liquidity import load_liquidity
from macro_pulse.markets import load_markets
from macro_pulse.models import (
    LiquiditySnapshot,
    MarketsSnapshot,
    MorningBrief,
    WarningItem,
    YieldCurveSnapshot,
)
from macro_pulse.yields import load_yields


def resolve_timezone(tz_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Unknown timezone: {tz_name}") from exc


async def load_brief(
    *,
    tz_name: str = DEFAULT_TZ,
    tickers: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> MorningBrief:
    tz = resolve_timezone(tz_name)
    owns_client = client is None
    http = client or build_async_client()
    try:
        yields_result, liquidity_result, markets_result = await asyncio.gather(
            load_yields(http),
            load_liquidity(http),
            load_markets(http, tickers=tickers),
            return_exceptions=True,
        )
    finally:
        if owns_client:
            await http.aclose()

    warnings: list[WarningItem] = []

    if isinstance(yields_result, Exception):
        warnings.append(WarningItem(source="yields", message=str(yields_result)))
        yields_snap = YieldCurveSnapshot()
    else:
        yields_snap = yields_result

    if isinstance(liquidity_result, Exception):
        warnings.append(WarningItem(source="liquidity", message=str(liquidity_result)))
        liquidity_snap = LiquiditySnapshot()
    else:
        liquidity_snap = liquidity_result

    if isinstance(markets_result, Exception):
        warnings.append(WarningItem(source="markets", message=str(markets_result)))
        markets_snap = MarketsSnapshot()
    else:
        markets_snap = markets_result

    return MorningBrief(
        generated_at=datetime.now(tz),
        timezone=tz_name,
        yields=yields_snap,
        liquidity=liquidity_snap,
        markets=markets_snap,
        warnings=warnings,
    )


def load_brief_sync(**kwargs) -> MorningBrief:
    return asyncio.run(load_brief(**kwargs))
