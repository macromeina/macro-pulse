"""Sector watchlists with price, volume, relative volume, MACD, and volume-price."""

from __future__ import annotations

import asyncio

import httpx

from macro_pulse.constants import (
    CHINA_TECH_TICKER_LABELS,
    CHINA_TECH_TICKERS,
    COUNTRY_ETF_TICKER_LABELS,
    COUNTRY_ETF_TICKERS,
    CYBER_TICKER_LABELS,
    CYBER_TICKERS,
    HEALTHCARE_TICKER_LABELS,
    HEALTHCARE_TICKERS,
    REL_VOLUME_WINDOW,
    SECTOR_CHINA_TECH,
    SECTOR_COUNTRY_ETFS,
    SECTOR_CUSTOM,
    SECTOR_CYBER,
    SECTOR_DISPLAY_ORDER,
    SECTOR_HEALTHCARE,
    SECTOR_TECH,
    TECH_TICKER_LABELS,
    TECH_TICKERS,
)
from macro_pulse.http import FetchError
from macro_pulse.indicators import compute_trading_indicators
from macro_pulse.markets import resolve_watchlist
from macro_pulse.models import TechRow, TechSnapshot, WarningItem
from macro_pulse.profiles import load_company_profiles
from macro_pulse.watchlist import (
    label_for_symbol,
    normalize_preset,
    parse_custom_tickers,
    sectors_for_preset,
)
from macro_pulse.yahoo import compute_returns, compute_volume_stats, fetch_yahoo_chart

SECTOR_DEFAULTS: dict[str, tuple[list[tuple[str, str]], dict[str, str]]] = {
    SECTOR_TECH: (TECH_TICKERS, TECH_TICKER_LABELS),
    SECTOR_HEALTHCARE: (HEALTHCARE_TICKERS, HEALTHCARE_TICKER_LABELS),
    SECTOR_CYBER: (CYBER_TICKERS, CYBER_TICKER_LABELS),
    SECTOR_CHINA_TECH: (CHINA_TECH_TICKERS, CHINA_TECH_TICKER_LABELS),
    SECTOR_COUNTRY_ETFS: (COUNTRY_ETF_TICKERS, COUNTRY_ETF_TICKER_LABELS),
}


def resolve_tech_tickers(tickers: str | None) -> list[tuple[str, str]]:
    """Resolve --tech-tickers with the same replace/add rules as --tickers."""
    return resolve_watchlist(tickers, TECH_TICKERS, TECH_TICKER_LABELS)


def resolve_sector_tickers(sector: str, tickers: str | None) -> list[tuple[str, str]]:
    defaults, labels = SECTOR_DEFAULTS[sector]
    return resolve_watchlist(tickers, defaults, labels)


def group_rows_by_sector(rows: list[TechRow]) -> dict[str, list[TechRow]]:
    grouped: dict[str, list[TechRow]] = {sector: [] for sector in SECTOR_DISPLAY_ORDER}
    for row in rows:
        grouped.setdefault(row.sector, []).append(row)
    return grouped


async def load_tech(
    client: httpx.AsyncClient,
    tickers: str | None = None,
    healthcare_tickers: str | None = None,
    cyber_tickers: str | None = None,
    preset: str | None = None,
    custom_tickers: str | None = None,
    china_tickers: str | None = None,
    country_etf_tickers: str | None = None,
) -> TechSnapshot:
    resolved_preset = normalize_preset(preset)
    watchlist: list[tuple[str, str, str]] = []
    seen: set[str] = set()
    overrides = {
        SECTOR_TECH: tickers,
        SECTOR_HEALTHCARE: healthcare_tickers,
        SECTOR_CYBER: cyber_tickers,
        SECTOR_CHINA_TECH: china_tickers,
        SECTOR_COUNTRY_ETFS: country_etf_tickers,
    }
    for sector in sectors_for_preset(resolved_preset):
        for symbol, label in resolve_sector_tickers(sector, overrides[sector]):
            watchlist.append((sector, symbol, label))
            seen.add(symbol)

    custom_symbols, invalid_custom = parse_custom_tickers(custom_tickers)
    custom_warnings = [
        WarningItem(source=f"ticker:{token}", message="Invalid ticker symbol")
        for token in invalid_custom
    ]
    for symbol in custom_symbols:
        if symbol in seen:
            continue
        watchlist.append((SECTOR_CUSTOM, symbol, label_for_symbol(symbol)))
        seen.add(symbol)

    async def _one(
        sector: str, symbol: str, label: str
    ) -> tuple[TechRow, WarningItem | None]:
        try:
            series = await fetch_yahoo_chart(client, symbol)
            stats = compute_returns(series)
            volume = compute_volume_stats(series, window=REL_VOLUME_WINDOW)
            signals = compute_trading_indicators(
                series,
                stats["change_1d_pct"],
                volume["volume"],
            )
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
                macd=signals.macd,
                macd_signal=signals.macd_signal,
                macd_histogram=signals.macd_histogram,
                macd_state=signals.macd_state,
                volume_price=signals.volume_price,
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
    profiles, profile_warning = await load_company_profiles(
        client,
        [symbol for _, symbol, _ in watchlist],
        rows,
    )
    warnings = [
        *custom_warnings,
        *[warning for _, warning in results if warning is not None],
    ]
    if profile_warning is not None:
        warnings.append(profile_warning)
    return TechSnapshot(
        rows=rows,
        sectors=group_rows_by_sector(rows),
        preset=resolved_preset,
        custom_tickers=custom_symbols,
        profiles=profiles,
        warnings=warnings,
    )
