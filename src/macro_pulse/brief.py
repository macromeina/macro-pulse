"""Assemble the combined morning brief."""

from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

from macro_pulse.ai_prices import load_ai_prices, unavailable_prices
from macro_pulse.calendar import load_calendar
from macro_pulse.constants import DEFAULT_CALENDAR_DAYS, DEFAULT_TZ
from macro_pulse.fx import load_fx
from macro_pulse.gold_cycle import load_gold_cycle, unavailable_gold_cycle
from macro_pulse.highlights import compute_highlights
from macro_pulse.http import build_async_client
from macro_pulse.liquidity import load_liquidity
from macro_pulse.markets import load_markets
from macro_pulse.models import (
    CalendarSnapshot,
    FxSnapshot,
    LiquiditySnapshot,
    MarketsSnapshot,
    MorningBrief,
    NewsSnapshot,
    TechSnapshot,
    WarningItem,
    YieldCurveSnapshot,
)
from macro_pulse.news import load_news
from macro_pulse.polymarket import load_polymarket, unavailable_polymarket
from macro_pulse.risk import load_risk_thermometer, unavailable_risk
from macro_pulse.tech import load_tech
from macro_pulse.watchlist import normalize_preset
from macro_pulse.yahoo import YahooChartCache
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
    tech_tickers: str | None = None,
    healthcare_tickers: str | None = None,
    cyber_tickers: str | None = None,
    china_tickers: str | None = None,
    country_etf_tickers: str | None = None,
    preset: str | None = None,
    custom_tickers: str | None = None,
    calendar_days: int = DEFAULT_CALENDAR_DAYS,
    earnings_csv: Path | None = None,
    client: httpx.AsyncClient | None = None,
) -> MorningBrief:
    resolved_preset = normalize_preset(preset)
    tz = resolve_timezone(tz_name)
    owns_client = client is None
    http = client or build_async_client()
    generated = datetime.now(tz)
    yahoo_cache = YahooChartCache()
    try:
        (
            yields_result,
            liquidity_result,
            markets_result,
            fx_result,
            tech_result,
            calendar_result,
            ai_result,
            news_result,
            risk_result,
            gold_cycle_result,
            polymarket_result,
        ) = await asyncio.gather(
            load_yields(http),
            load_liquidity(http),
            load_markets(http, tickers=tickers, cache=yahoo_cache),
            load_fx(http),
            load_tech(
                http,
                tickers=tech_tickers,
                healthcare_tickers=healthcare_tickers,
                cyber_tickers=cyber_tickers,
                china_tickers=china_tickers,
                country_etf_tickers=country_etf_tickers,
                preset=resolved_preset,
                custom_tickers=custom_tickers,
            ),
            load_calendar(
                http,
                tz_name=tz_name,
                days=calendar_days,
                earnings_csv=earnings_csv,
                now=generated,
            ),
            load_ai_prices(http, fetched_at=generated),
            load_news(http, now=generated, tz_name=tz_name),
            load_risk_thermometer(http),
            load_gold_cycle(http, cache=yahoo_cache),
            load_polymarket(http, fetched_at=generated, now=generated),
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

    if isinstance(fx_result, Exception):
        warnings.append(WarningItem(source="fx", message=str(fx_result)))
        fx_snap = FxSnapshot()
    else:
        fx_snap = fx_result

    if isinstance(tech_result, Exception):
        warnings.append(WarningItem(source="tech", message=str(tech_result)))
        tech_snap = TechSnapshot()
    else:
        tech_snap = tech_result

    if isinstance(calendar_result, Exception):
        warnings.append(WarningItem(source="calendar", message=str(calendar_result)))
        today = generated.date()
        calendar_snap = CalendarSnapshot(
            generated_at=generated,
            timezone=tz_name,
            start=today,
            end=today,
        )
    else:
        calendar_snap = calendar_result

    if isinstance(ai_result, Exception):
        ai_snap = unavailable_prices(failed=True)
    else:
        ai_snap = ai_result

    if isinstance(news_result, Exception):
        news_snap = NewsSnapshot(
            incomplete=True,
            warnings=[
                WarningItem(
                    source="news",
                    message="Today's top stories could not be loaded.",
                    i18n_key="news.unavailable",
                )
            ],
        )
    else:
        news_snap = news_result

    if isinstance(risk_result, Exception):
        risk_snap = unavailable_risk(failed=True)
    else:
        risk_snap = risk_result

    if isinstance(gold_cycle_result, Exception):
        gold_cycle_snap = unavailable_gold_cycle(failed=True)
    else:
        gold_cycle_snap = gold_cycle_result

    if isinstance(polymarket_result, Exception):
        polymarket_snap = unavailable_polymarket(failed=True)
    else:
        polymarket_snap = polymarket_result

    brief = MorningBrief(
        generated_at=generated,
        timezone=tz_name,
        yields=yields_snap,
        liquidity=liquidity_snap,
        markets=markets_snap,
        fx=fx_snap,
        tech=tech_snap,
        calendar=calendar_snap,
        ai_prices=ai_snap,
        news=news_snap,
        risk=risk_snap,
        gold_cycle=gold_cycle_snap,
        polymarket=polymarket_snap,
        warnings=warnings,
    )
    brief.highlights = compute_highlights(brief)
    return brief


def load_brief_sync(**kwargs) -> MorningBrief:
    return asyncio.run(load_brief(**kwargs))
