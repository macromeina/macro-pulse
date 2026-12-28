"""Yield-curve history and compact sparklines."""

from __future__ import annotations

import asyncio
from datetime import date

from macro_pulse.html import render_brief_html, render_sparkline, render_yield_curve_svg
from macro_pulse.http import build_async_client
from macro_pulse.liquidity import load_liquidity
from macro_pulse.markets import load_markets
from macro_pulse.yahoo import ChartSeries, PriceBar, sparkline_closes
from macro_pulse.yields import load_yields
from tests.test_html import _sample_brief


def test_load_yields_records_week_and_month_lookbacks(mocked_upstreams) -> None:
    async def _run():
        async with build_async_client() as client:
            return await load_yields(client)

    snapshot = asyncio.run(_run())
    ten = next(row for row in snapshot.rows if row.series_id == "DGS10")
    assert ten.value == 4.25
    assert ten.value_1w is not None
    assert ten.date_1w is not None
    assert ten.date_1w < date(2026, 12, 17)
    assert ten.value_1m is not None
    assert ten.date_1m is not None
    assert ten.date_1m <= date(2026, 11, 17)


def test_load_markets_keeps_sparkline_closes(mocked_upstreams) -> None:
    async def _run():
        async with build_async_client() as client:
            return await load_markets(client)

    markets = asyncio.run(_run())
    dxy = next(row for row in markets.rows if row.label == "DXY")
    assert len(dxy.sparkline) >= 2


def test_liquidity_history_supports_sparkline(mocked_upstreams) -> None:
    async def _run():
        async with build_async_client() as client:
            return await load_liquidity(client)

    snapshot = asyncio.run(_run())
    assert len(snapshot.history_billions) >= 2
    assert len(snapshot.history_dates) == len(snapshot.history_billions)


def test_sparkline_closes_skips_nulls_and_short_series() -> None:
    series = ChartSeries(
        symbol="DX-Y.NYB",
        currency="USD",
        regular_market_price=106.4,
        regular_market_time=None,
        bars=[
            PriceBar(date=date(2026, 12, 1), close=105.0, timestamp=1),
            PriceBar(date=date(2026, 12, 2), close=106.4, timestamp=2),
        ],
    )
    assert sparkline_closes(series, 30) == [105.0, 106.4]
    short = ChartSeries(
        symbol="DX-Y.NYB",
        currency="USD",
        regular_market_price=None,
        regular_market_time=None,
        bars=[PriceBar(date=date(2026, 12, 2), close=106.4, timestamp=2)],
    )
    assert sparkline_closes(short, 30) == [106.4]
    assert render_sparkline([106.4], label="DXY", lang="en") == ""
    assert render_sparkline([], label="DXY", lang="en") == ""
    drawn = render_sparkline([105.0, 106.4], label="DXY", lang="en")
    assert '<svg class="sparkline up"' in drawn
    dated = render_sparkline(
        [105.0, 106.4],
        label="DXY",
        lang="en",
        dates=["2026-12-01", "2026-12-02"],
    )
    assert "data-spark-data" in dated
    assert "2026-12-02" in dated


def test_html_omits_sparkline_when_series_is_short() -> None:
    html = render_brief_html(_sample_brief())
    assert 'class="sparkline' in html
    assert "Market Risk Thermometer" in html
    assert "Gold & Dollar Cycle" in html or "Gold &amp; Dollar Cycle" in html
    assert "Major FX Pairs" in html

    missing = render_brief_html(_sample_brief(missing=True))
    assert '<svg class="sparkline' not in missing


def test_chinese_dashboard_labels_for_chart_overlays() -> None:
    html = render_brief_html(_sample_brief(), lang="zh")
    assert "一周前" in html
    assert "一月前" in html
    assert "市场风险温度计" in html
    assert "主要外汇货币对" in html
    assert "主要汇率" not in html


def test_yield_curve_without_history_still_draws() -> None:
    brief = _sample_brief()
    for row in brief.yields.rows:
        row.value_1w = None
        row.value_1m = None
    svg = render_yield_curve_svg(brief)
    assert "polyline" in svg
    assert "curve-1w" not in svg
