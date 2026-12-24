"""Major FX pairs from Yahoo Finance's public chart endpoint."""

from __future__ import annotations

import asyncio

import httpx

from macro_pulse.calc import fx_price_digits
from macro_pulse.constants import (
    FX_CNH_FALLBACK_LABEL,
    FX_CNH_FALLBACK_SYMBOL,
    FX_PAIRS,
)
from macro_pulse.http import FetchError
from macro_pulse.models import FxRow, FxSnapshot, WarningItem
from macro_pulse.yahoo import ChartSeries, compute_returns, fetch_yahoo_chart, pct_change

_FETCH_ERRORS = (FetchError, ValueError, KeyError, TypeError)


def _usable_price(series: ChartSeries) -> float | None:
    if series.regular_market_price is not None:
        return series.regular_market_price
    if series.bars:
        return series.bars[-1].close
    return None


def _returns_with_previous_close(series: ChartSeries) -> dict[str, float | None]:
    stats = compute_returns(series)
    if stats["change_1d_pct"] is None and series.chart_previous_close is not None:
        stats["change_1d_pct"] = pct_change(stats["price"], series.chart_previous_close)
    return stats


def _row_from_series(
    *,
    pair: str,
    label: str,
    requested_symbol: str,
    series: ChartSeries,
    fallback_used: bool,
) -> FxRow:
    stats = _returns_with_previous_close(series)
    display_symbol = requested_symbol
    if fallback_used:
        display_symbol = FX_CNH_FALLBACK_SYMBOL
    return FxRow(
        pair=pair,
        label=label,
        symbol=display_symbol,
        requested_symbol=requested_symbol,
        digits=fx_price_digits(label),
        price=stats["price"],
        as_of=series.regular_market_time,
        change_1d_pct=stats["change_1d_pct"],
        change_5d_pct=stats["change_5d_pct"],
        change_1m_pct=stats["change_1m_pct"],
        change_ytd_pct=stats["change_ytd_pct"],
        fallback_used=fallback_used,
    )


def _empty_row(pair: str, label: str, symbol: str) -> FxRow:
    return FxRow(
        pair=pair,
        label=label,
        symbol=symbol,
        requested_symbol=symbol,
        digits=fx_price_digits(label),
    )


async def _fetch_series(
    client: httpx.AsyncClient,
    symbol: str,
) -> tuple[ChartSeries | None, str | None]:
    try:
        series = await fetch_yahoo_chart(client, symbol)
    except _FETCH_ERRORS as exc:
        return None, str(exc).splitlines()[0]
    if _usable_price(series) is None:
        return None, "No usable price in chart payload"
    return series, None


async def _load_cnh(client: httpx.AsyncClient) -> tuple[FxRow, WarningItem | None, bool]:
    requested = "CNH=X"
    series, error = await _fetch_series(client, requested)
    if series is not None:
        row = _row_from_series(
            pair="USD/CNH",
            label="USD/CNH",
            requested_symbol=requested,
            series=series,
            fallback_used=False,
        )
        warning = None
        if row.price is None:
            warning = WarningItem(
                source=f"Yahoo:{requested}",
                message="No usable price in chart payload",
            )
        return row, warning, False

    fallback, fallback_error = await _fetch_series(client, FX_CNH_FALLBACK_SYMBOL)
    if fallback is not None:
        row = _row_from_series(
            pair="USD/CNH",
            label=FX_CNH_FALLBACK_LABEL,
            requested_symbol=requested,
            series=fallback,
            fallback_used=True,
        )
        warning = WarningItem(
            source=f"Yahoo:{requested}",
            message="USD/CNH (CNH=X) was unavailable; showing USD/CNY from CNY=X instead.",
            i18n_key="warning.fx.cny_fallback",
        )
        return row, warning, True

    detail = fallback_error or error or "CNH=X and CNY=X were unavailable"
    return (
        _empty_row("USD/CNH", "USD/CNH", requested),
        WarningItem(source=f"Yahoo:{requested}", message=detail),
        False,
    )


async def _load_pair(
    client: httpx.AsyncClient,
    symbol: str,
    label: str,
) -> tuple[FxRow, WarningItem | None]:
    series, error = await _fetch_series(client, symbol)
    if series is None:
        return (
            _empty_row(label, label, symbol),
            WarningItem(source=f"Yahoo:{symbol}", message=error or "FX quote unavailable"),
        )
    row = _row_from_series(
        pair=label,
        label=label,
        requested_symbol=symbol,
        series=series,
        fallback_used=False,
    )
    if row.price is None:
        return row, WarningItem(
            source=f"Yahoo:{symbol}",
            message="No usable price in chart payload",
        )
    return row, None


async def load_fx(client: httpx.AsyncClient) -> FxSnapshot:
    """Fetch USD/JPY, USD/CNH, EUR/USD, and GBP/USD. Failures stay isolated."""

    async def _one(symbol: str, label: str) -> tuple[FxRow, WarningItem | None, bool]:
        if symbol == "CNH=X":
            return await _load_cnh(client)
        row, warning = await _load_pair(client, symbol, label)
        return row, warning, False

    results = await asyncio.gather(*[_one(symbol, label) for symbol, label, _ in FX_PAIRS])
    rows = [row for row, _, _ in results]
    warnings = [warning for _, warning, _ in results if warning is not None]
    return FxSnapshot(
        rows=rows,
        warnings=warnings,
        cny_fallback_used=any(flag for _, _, flag in results),
    )
