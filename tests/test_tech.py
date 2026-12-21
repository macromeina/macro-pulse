"""Tech watchlist resolution, volume math, and CLI output."""

from __future__ import annotations

import asyncio
import json
from datetime import date

from typer.testing import CliRunner

from macro_pulse.calc import (
    format_listing_price,
    format_rel_volume,
    format_volume,
    resolve_currency,
)
from macro_pulse.cli import app
from macro_pulse.http import build_async_client
from macro_pulse.tech import load_tech, resolve_tech_tickers
from macro_pulse.yahoo import ChartSeries, PriceBar, compute_volume_stats, parse_yahoo_chart
from tests.conftest import mock_all_upstreams, yahoo_chart_payload

runner = CliRunner()


def test_resolve_tech_tickers_default_replace_and_add() -> None:
    defaults = resolve_tech_tickers(None)
    assert [symbol for symbol, _ in defaults][:3] == ["NVDA", "AAPL", "MSFT"]
    assert len(defaults) == 14
    assert ("9984.T", "SoftBank Group") in defaults
    assert ("000660.KS", "SK Hynix") in defaults

    replaced = resolve_tech_tickers("NVDA,AMD")
    assert replaced == [("NVDA", "NVIDIA"), ("AMD", "AMD")]

    added = resolve_tech_tickers("+SNOW")
    assert added[-1] == ("SNOW", "SNOW")
    assert added[0][0] == "NVDA"


def test_resolve_currency_and_listing_price() -> None:
    assert resolve_currency("9984.T", None) == "JPY"
    assert resolve_currency("000660.KS", None) == "KRW"
    assert resolve_currency("NVDA", None) == "USD"
    assert resolve_currency("NVDA", "usd") == "USD"
    assert format_listing_price(9420.4, "JPY", "9984.T") == "¥9,420 JPY"
    assert format_listing_price(185000.0, "KRW", "000660.KS") == "₩185,000 KRW"
    assert format_listing_price(120.5, "USD", "NVDA") == "120.50"
    assert format_listing_price(None, "JPY", "9984.T") == "N/A"


def test_format_volume_and_rel_volume() -> None:
    assert format_volume(182_400_000) == "182.4M"
    assert format_volume(2_000_000_000) == "2.0B"
    assert format_volume(None) == "N/A"
    assert format_rel_volume(1.42) == "1.42x"
    assert format_rel_volume(None) == "N/A"


def test_parse_yahoo_chart_reads_volume() -> None:
    payload = yahoo_chart_payload(
        "NVDA",
        [100.0, 101.0],
        volumes=[10_000_000.0, 182_400_000.0],
        market_volume=182_400_000.0,
    )
    series = parse_yahoo_chart(payload, "NVDA")
    assert [bar.volume for bar in series.bars] == [10_000_000.0, 182_400_000.0]
    assert series.regular_market_volume == 182_400_000.0


def test_compute_volume_stats_rel_volume() -> None:
    bars = [
        PriceBar(date=date(2026, 11, 1), close=100.0, timestamp=i, volume=100.0) for i in range(20)
    ]
    bars[-1] = PriceBar(
        date=date(2026, 11, 20),
        close=101.0,
        timestamp=20,
        volume=142.0,
    )
    series = ChartSeries(
        symbol="NVDA",
        currency="USD",
        regular_market_price=101.0,
        regular_market_time=None,
        bars=bars,
        regular_market_volume=142.0,
    )
    stats = compute_volume_stats(series)
    assert stats["volume"] == 142.0
    assert stats["avg_volume_20d"] == (19 * 100.0 + 142.0) / 20
    assert stats["rel_volume"] == round(142.0 / stats["avg_volume_20d"], 4)


def test_cli_tech_formats(mocked_upstreams) -> None:
    table = runner.invoke(app, ["tech", "--format", "table"])
    assert table.exit_code == 0, table.output
    assert "NVDA" in table.output
    assert "1.2M" in table.output
    assert "x" in table.output

    markdown = runner.invoke(app, ["tech", "--format", "markdown"])
    assert markdown.exit_code == 0, markdown.output
    assert "## Sector Watchlists" in markdown.output
    assert "### Tech & AI Watchlist" in markdown.output
    assert "### Healthcare Leaders (Top 3)" in markdown.output
    assert "### Cybersecurity Leaders (Top 3)" in markdown.output
    assert "182.4M" in markdown.output
    assert "LLY" in markdown.output
    assert "PANW" in markdown.output
    assert "9984.T" in markdown.output
    assert "¥9,420 JPY" in markdown.output
    assert "₩185,000 KRW" in markdown.output

    payload = runner.invoke(app, ["tech", "--format", "json", "--tech-tickers", "NVDA"])
    data = json.loads(payload.output)
    assert [row["symbol"] for row in data["sectors"]["tech"]] == ["NVDA"]
    assert data["rows"][0]["rel_volume"] > 1.3
    assert [row["symbol"] for row in data["sectors"]["healthcare"]] == ["LLY", "UNH", "JNJ"]


def test_load_tech_keeps_other_rows_when_one_symbol_fails(mocked_upstreams) -> None:
    mocked_upstreams.reset()
    mock_all_upstreams(mocked_upstreams, fail_ticker="AMD")

    async def _run():
        async with build_async_client() as client:
            return await load_tech(client, tickers="NVDA,AMD")

    snapshot = asyncio.run(_run())
    by_symbol = {row.symbol: row for row in snapshot.rows}
    assert by_symbol["NVDA"].price is not None
    assert by_symbol["AMD"].price is None
    assert any(item.source == "Yahoo:AMD" for item in snapshot.warnings)
