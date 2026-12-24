"""Cross-asset market snapshot from Yahoo Finance."""

from __future__ import annotations

import asyncio

import httpx

from macro_pulse.constants import DEFAULT_TICKERS, FX_TICKERS, SPARKLINE_POINTS, TICKER_LABELS
from macro_pulse.http import FetchError
from macro_pulse.models import FxSnapshot, MarketRow, MarketsSnapshot, WarningItem
from macro_pulse.yahoo import compute_returns, fetch_yahoo_chart, sparkline_closes


def resolve_watchlist(
    tickers: str | None,
    defaults: list[tuple[str, str]],
    labels: dict[str, str],
) -> list[tuple[str, str]]:
    """Resolve a ticker override string against a default watchlist.

    - omitted: default list
    - `SYM,SYM`: replace the default list
    - `+SYM,+SYM`: add to the default list
    """
    resolved_defaults = list(defaults)
    if not tickers or not tickers.strip():
        return resolved_defaults

    raw_parts = [part.strip() for part in tickers.split(",") if part.strip()]
    if not raw_parts:
        return resolved_defaults

    add_mode = all(part.startswith("+") for part in raw_parts)
    symbols = [part[1:] if part.startswith("+") else part for part in raw_parts]
    resolved: list[tuple[str, str]] = []
    seen: set[str] = set()

    base = resolved_defaults if add_mode else []
    for symbol, label in base:
        resolved.append((symbol, label))
        seen.add(symbol)

    for symbol in symbols:
        if not symbol or symbol in seen:
            continue
        resolved.append((symbol, labels.get(symbol, symbol)))
        seen.add(symbol)
    return resolved


def resolve_tickers(tickers: str | None) -> list[tuple[str, str]]:
    """Resolve --tickers.

    - omitted: default MacroMeina watchlist
    - `SYM,SYM`: replace the default list
    - `+SYM,+SYM`: add to the default list
    """
    return resolve_watchlist(tickers, DEFAULT_TICKERS, TICKER_LABELS)


async def load_markets(
    client: httpx.AsyncClient,
    tickers: str | None = None,
) -> MarketsSnapshot:
    return await load_markets_for(client, resolve_tickers(tickers))


async def load_fx(client: httpx.AsyncClient) -> FxSnapshot:
    """Load major FX pairs with the same Yahoo chart path as the cross-asset snapshot."""
    snapshot = await load_markets_for(client, FX_TICKERS)
    return FxSnapshot(rows=snapshot.rows, warnings=snapshot.warnings)


async def load_markets_for(
    client: httpx.AsyncClient,
    watchlist: list[tuple[str, str]],
) -> MarketsSnapshot:
    async def _one(symbol: str, label: str) -> tuple[MarketRow, WarningItem | None]:
        try:
            series = await fetch_yahoo_chart(client, symbol)
            stats = compute_returns(series)
            row = MarketRow(
                symbol=symbol,
                label=label,
                price=stats["price"],
                currency=series.currency,
                as_of=series.regular_market_time,
                change_1d_pct=stats["change_1d_pct"],
                change_5d_pct=stats["change_5d_pct"],
                change_1m_pct=stats["change_1m_pct"],
                change_ytd_pct=stats["change_ytd_pct"],
                sparkline=sparkline_closes(series, SPARKLINE_POINTS),
            )
            if row.price is None:
                return row, WarningItem(
                    source=f"Yahoo:{symbol}",
                    message="No usable price in chart payload",
                )
            return row, None
        except (FetchError, ValueError, KeyError, TypeError) as exc:
            return (
                MarketRow(symbol=symbol, label=label),
                WarningItem(source=f"Yahoo:{symbol}", message=str(exc).splitlines()[0]),
            )

    results = await asyncio.gather(*[_one(symbol, label) for symbol, label in watchlist])
    return MarketsSnapshot(
        rows=[row for row, _ in results],
        warnings=[warning for _, warning in results if warning is not None],
    )
