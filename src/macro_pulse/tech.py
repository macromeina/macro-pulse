"""Sector watchlists with price, volume, and 20-day relative volume."""

from __future__ import annotations

import asyncio

import httpx

from macro_pulse.constants import (
    CYBER_TICKER_LABELS,
    CYBER_TICKERS,
    HEALTHCARE_TICKER_LABELS,
    HEALTHCARE_TICKERS,
    REL_VOLUME_WINDOW,
    SECTOR_CYBER,
    SECTOR_HEALTHCARE,
    SECTOR_ORDER,
    SECTOR_TECH,
    TECH_TICKER_LABELS,
    TECH_TICKERS,
)
from macro_pulse.http import FetchError
from macro_pulse.markets import resolve_watchlist
from macro_pulse.models import TechRow, TechSnapshot, WarningItem
from macro_pulse.yahoo import compute_returns, compute_volume_stats, fetch_yahoo_chart

SECTOR_DEFAULTS: dict[str, tuple[list[tuple[str, str]], dict[str, str]]] = {
    SECTOR_TECH: (TECH_TICKERS, TECH_TICKER_LABELS),
    SECTOR_HEALTHCARE: (HEALTHCARE_TICKERS, HEALTHCARE_TICKER_LABELS),
    SECTOR_CYBER: (CYBER_TICKERS, CYBER_TICKER_LABELS),
}


def resolve_tech_tickers(tickers: str | None) -> list[tuple[str, str]]:
    """Resolve --tech-tickers with the same replace/add rules as --tickers."""
    return resolve_watchlist(tickers, TECH_TICKERS, TECH_TICKER_LABELS)


def resolve_sector_tickers(sector: str, tickers: str | None) -> list[tuple[str, str]]:
    defaults, labels = SECTOR_DEFAULTS[sector]
    return resolve_watchlist(tickers, defaults, labels)


def group_rows_by_sector(rows: list[TechRow]) -> dict[str, list[TechRow]]:
    grouped: dict[str, list[TechRow]] = {sector: [] for sector in SECTOR_ORDER}
    for row in rows:
        grouped.setdefault(row.sector, []).append(row)
    return grouped


async def load_tech(
    client: httpx.AsyncClient,
    tickers: str | None = None,
    healthcare_tickers: str | None = None,
    cyber_tickers: str | None = None,
) -> TechSnapshot:
    watchlist: list[tuple[str, str, str]] = []
    overrides = {
        SECTOR_TECH: tickers,
        SECTOR_HEALTHCARE: healthcare_tickers,
        SECTOR_CYBER: cyber_tickers,
    }
    for sector in SECTOR_ORDER:
        for symbol, label in resolve_sector_tickers(sector, overrides[sector]):
            watchlist.append((sector, symbol, label))

    async def _one(
        sector: str, symbol: str, label: str
    ) -> tuple[TechRow, WarningItem | None]:
        try:
            series = await fetch_yahoo_chart(client, symbol)
            stats = compute_returns(series)
            volume = compute_volume_stats(series, window=REL_VOLUME_WINDOW)
            row = TechRow(
                symbol=symbol,
                label=label,
                sector=sector,
                price=stats["price"],
                currency=series.currency,
                as_of=series.regular_market_time,
                change_1d_pct=stats["change_1d_pct"],
                change_5d_pct=stats["change_5d_pct"],
                change_1m_pct=stats["change_1m_pct"],
                change_ytd_pct=stats["change_ytd_pct"],
                volume=volume["volume"],
                avg_volume_20d=volume["avg_volume_20d"],
                rel_volume=volume["rel_volume"],
            )
            if row.price is None:
                return row, WarningItem(
                    source=f"Yahoo:{symbol}",
                    message="No usable price in chart payload",
                )
            return row, None
        except (FetchError, ValueError, KeyError, TypeError) as exc:
            return (
                TechRow(symbol=symbol, label=label, sector=sector),
                WarningItem(source=f"Yahoo:{symbol}", message=str(exc).splitlines()[0]),
            )

    results = await asyncio.gather(
        *[_one(sector, symbol, label) for sector, symbol, label in watchlist]
    )
    rows = [row for row, _ in results]
    return TechSnapshot(
        rows=rows,
        sectors=group_rows_by_sector(rows),
        warnings=[warning for _, warning in results if warning is not None],
    )
