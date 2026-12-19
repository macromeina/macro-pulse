"""Ticker resolution and market snapshot assembly."""

from __future__ import annotations

import asyncio

from macro_pulse.http import build_async_client
from macro_pulse.markets import load_markets, resolve_tickers


def test_resolve_tickers_default_override_and_add() -> None:
    defaults = resolve_tickers(None)
    assert [symbol for symbol, _ in defaults][0] == "DX-Y.NYB"

    overridden = resolve_tickers("AAPL,MSFT")
    assert overridden == [("AAPL", "AAPL"), ("MSFT", "MSFT")]

    added = resolve_tickers("+CL=F,+SI=F")
    symbols = [symbol for symbol, _ in added]
    assert "DX-Y.NYB" in symbols
    assert "CL=F" in symbols
    assert "SI=F" in symbols


def test_load_markets_partial_failure(mocked_upstreams) -> None:
    from tests.conftest import mock_all_upstreams

    mocked_upstreams.reset()
    mock_all_upstreams(mocked_upstreams, fail_ticker="^VIX")

    async def _run():
        async with build_async_client() as client:
            return await load_markets(client)

    snapshot = asyncio.run(_run())

    by_symbol = {row.symbol: row for row in snapshot.rows}
    assert by_symbol["^GSPC"].price == 7300.0
    assert by_symbol["^VIX"].price is None
    assert any(w.source == "Yahoo:^VIX" for w in snapshot.warnings)
    assert by_symbol["^GSPC"].change_1d_pct is not None
    assert by_symbol["^GSPC"].change_ytd_pct is not None
