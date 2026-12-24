"""FX formatting, Yahoo fetch handling, fallbacks, and dashboard rendering."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timezone

from typer.testing import CliRunner

from macro_pulse.calc import format_fx_price, fx_price_digits
from macro_pulse.cli import app
from macro_pulse.fx import load_fx
from macro_pulse.html import render_brief_html
from macro_pulse.http import build_async_client
from macro_pulse.models import (
    FxRow,
    FxSnapshot,
    LiquiditySnapshot,
    MorningBrief,
    YieldCurveSnapshot,
)
from macro_pulse.yahoo import parse_yahoo_chart
from tests.conftest import mock_all_upstreams, yahoo_chart_payload
from tests.test_html import _sample_brief

runner = CliRunner()


def test_fx_price_digits_and_formatting() -> None:
    assert fx_price_digits("USD/JPY") == 2
    assert fx_price_digits("USD/CNH") == 4
    assert fx_price_digits("USD/CNY") == 4
    assert fx_price_digits("EUR/USD") == 4
    assert fx_price_digits("GBP/USD") == 4
    assert format_fx_price(157.423, "USD/JPY") == "157.42"
    assert format_fx_price(1.08421, "EUR/USD") == "1.0842"
    assert format_fx_price(1.27351, "GBP/USD") == "1.2735"
    assert format_fx_price(7.28416, "USD/CNH") == "7.2842"
    assert format_fx_price(None, "USD/JPY") == "N/A"


def test_parse_yahoo_chart_reads_previous_close() -> None:
    payload = yahoo_chart_payload("CNH=X", [6.6797], price=6.6797, currency="CNH")
    payload["chart"]["result"][0]["meta"]["chartPreviousClose"] = 6.7075
    series = parse_yahoo_chart(payload, "CNH=X")
    assert series.chart_previous_close == 6.7075


def test_load_fx_reads_major_pairs(mocked_upstreams) -> None:
    async def _run():
        async with build_async_client() as client:
            return await load_fx(client)

    snapshot = asyncio.run(_run())
    by_label = {row.label: row for row in snapshot.rows}
    assert [row.label for row in snapshot.rows] == ["USD/JPY", "USD/CNH", "EUR/USD", "GBP/USD"]
    assert by_label["USD/JPY"].price == 157.42
    assert by_label["USD/JPY"].digits == 2
    assert by_label["EUR/USD"].price == 1.0842
    assert by_label["USD/JPY"].symbol == "JPY=X"
    assert by_label["GBP/USD"].symbol == "GBPUSD=X"
    assert by_label["USD/CNH"].symbol == "CNH=X"
    assert snapshot.cny_fallback_used is False
    assert snapshot.warnings == []
    assert by_label["USD/JPY"].change_1d_pct is not None
    assert by_label["USD/JPY"].change_ytd_pct is not None


def test_load_fx_falls_back_to_cny_when_cnh_fails(mocked_upstreams) -> None:
    mocked_upstreams.reset()
    mock_all_upstreams(mocked_upstreams, fail_tickers={"CNH=X"})

    async def _run():
        async with build_async_client() as client:
            return await load_fx(client)

    snapshot = asyncio.run(_run())
    cnh = next(row for row in snapshot.rows if row.pair == "USD/CNH")
    assert snapshot.cny_fallback_used is True
    assert cnh.label == "USD/CNY"
    assert cnh.symbol == "CNY=X"
    assert cnh.fallback_used is True
    assert cnh.price == 7.2510
    assert any(item.i18n_key == "warning.fx.cny_fallback" for item in snapshot.warnings)
    others = {row.label: row.price for row in snapshot.rows if row.pair != "USD/CNH"}
    assert others["USD/JPY"] == 157.42
    assert others["EUR/USD"] == 1.0842


def test_load_fx_uses_previous_close_when_cnh_history_is_thin(mocked_upstreams) -> None:
    from tests.conftest import FX_PAYLOADS

    payload = yahoo_chart_payload(
        "CNH=X",
        [6.6797],
        start=date(2026, 12, 24),
        price=6.6797,
        currency="CNH",
    )
    payload["chart"]["result"][0]["meta"]["chartPreviousClose"] = 6.7075
    original = FX_PAYLOADS["CNH=X"]
    FX_PAYLOADS["CNH=X"] = payload
    try:
        mocked_upstreams.reset()
        mock_all_upstreams(mocked_upstreams)

        async def _run():
            async with build_async_client() as client:
                return await load_fx(client)

        snapshot = asyncio.run(_run())
    finally:
        FX_PAYLOADS["CNH=X"] = original

    cnh = next(row for row in snapshot.rows if row.label == "USD/CNH")
    assert cnh.price == 6.6797
    assert cnh.change_1d_pct is not None
    assert cnh.fallback_used is False


def test_load_fx_partial_failure_keeps_other_pairs(mocked_upstreams) -> None:
    mocked_upstreams.reset()
    mock_all_upstreams(mocked_upstreams, fail_ticker="EURUSD=X")

    async def _run():
        async with build_async_client() as client:
            return await load_fx(client)

    snapshot = asyncio.run(_run())
    by_label = {row.label: row for row in snapshot.rows}
    assert by_label["EUR/USD"].price is None
    assert by_label["USD/JPY"].price == 157.42
    assert by_label["GBP/USD"].price == 1.2735
    assert any(item.source == "Yahoo:EURUSD=X" for item in snapshot.warnings)


def test_load_fx_cnh_and_cny_both_fail(mocked_upstreams) -> None:
    mocked_upstreams.reset()
    mock_all_upstreams(mocked_upstreams, fail_tickers={"CNH=X", "CNY=X"})

    async def _run():
        async with build_async_client() as client:
            return await load_fx(client)

    snapshot = asyncio.run(_run())
    cnh = next(row for row in snapshot.rows if row.pair == "USD/CNH")
    assert cnh.price is None
    assert snapshot.cny_fallback_used is False
    assert any(item.source == "Yahoo:CNH=X" for item in snapshot.warnings)
    assert next(row for row in snapshot.rows if row.label == "USD/JPY").price == 157.42


def test_html_fx_section_is_bilingual_and_formats_prices() -> None:
    html = render_brief_html(_sample_brief())
    assert 'id="fx"' in html
    assert "Major FX Pairs" in html
    assert "157.42" in html
    assert "1.0842" in html
    assert "Quote direction:" in html
    chinese = render_brief_html(_sample_brief(), lang="zh")
    assert "主要外汇货币对" in chinese
    assert "货币对" in chinese
    assert "报价方向" in chinese
    assert "157.42" in chinese


def test_html_fx_fallback_note_and_empty_state() -> None:
    brief = _sample_brief()
    brief.fx = FxSnapshot(
        rows=[
            FxRow(
                pair="USD/CNH",
                label="USD/CNY",
                symbol="CNY=X",
                requested_symbol="CNH=X",
                digits=4,
                price=7.2510,
                fallback_used=True,
            )
        ],
        cny_fallback_used=True,
    )
    html = render_brief_html(brief)
    assert "USD/CNY" in html
    assert "CNY=X" in html
    assert "showing USD/CNY from CNY=X" in html
    chinese = render_brief_html(brief, lang="zh")
    assert "CNY=X 的 USD/CNY" in chinese

    empty = MorningBrief(
        generated_at=datetime(2026, 12, 24, 10, 0, tzinfo=timezone.utc),
        timezone="America/New_York",
        yields=YieldCurveSnapshot(),
        liquidity=LiquiditySnapshot(),
        markets=_sample_brief().markets,
        fx=FxSnapshot(),
    )
    empty_html = render_brief_html(empty)
    assert "FX quotes unavailable for this build." in empty_html
    assert 'id="fx"' in empty_html


def test_dashboard_build_succeeds_when_fx_pair_fails(mocked_upstreams, tmp_path) -> None:
    mocked_upstreams.reset()
    mock_all_upstreams(mocked_upstreams, fail_ticker="GBPUSD=X")
    site = tmp_path / "site"
    result = runner.invoke(app, ["dashboard", "--output", str(site)])
    assert result.exit_code == 0, result.output
    html = (site / "index.html").read_text(encoding="utf-8")
    assert 'id="fx"' in html
    assert "USD/JPY" in html
    assert "N/A" in html
    brief_md = (site / "brief.md").read_text(encoding="utf-8")
    assert "## Major FX Pairs" in brief_md
