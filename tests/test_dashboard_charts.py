"""Yield-curve history, sparklines, FX pairs, and the risk thermometer."""

from __future__ import annotations

import asyncio
from datetime import date

from macro_pulse.html import render_brief_html, render_sparkline, render_yield_curve_svg
from macro_pulse.http import build_async_client
from macro_pulse.liquidity import load_liquidity
from macro_pulse.markets import load_fx, load_markets
from macro_pulse.models import (
    LiquidityDelta,
    LiquiditySnapshot,
    MarketRow,
    MarketsSnapshot,
    MorningBrief,
    YieldCurveSnapshot,
    YieldRow,
)
from macro_pulse.risk import compute_risk, risk_level, vix_score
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


def test_load_markets_and_fx_keep_sparkline_closes(mocked_upstreams) -> None:
    async def _run():
        async with build_async_client() as client:
            markets = await load_markets(client)
            fx = await load_fx(client)
            return markets, fx

    markets, fx = asyncio.run(_run())
    dxy = next(row for row in markets.rows if row.label == "DXY")
    assert len(dxy.sparkline) >= 2
    assert [row.label for row in fx.rows] == [
        "EUR/USD",
        "USD/JPY",
        "GBP/USD",
        "USD/CNH",
        "AUD/USD",
        "USD/CAD",
    ]
    euro = next(row for row in fx.rows if row.label == "EUR/USD")
    assert euro.price == 1.0842
    assert len(euro.sparkline) >= 2


def test_liquidity_history_supports_sparkline(mocked_upstreams) -> None:
    async def _run():
        async with build_async_client() as client:
            return await load_liquidity(client)

    snapshot = asyncio.run(_run())
    assert len(snapshot.history_billions) >= 2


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


def test_html_omits_sparkline_when_series_is_short() -> None:
    html = render_brief_html(_sample_brief())
    assert "Major FX Pairs" in html
    assert "Market Risk Thermometer" in html
    assert "EUR/USD" in html
    assert "USD/JPY" in html
    assert 'class="sparkline' in html
    # USD/JPY sample has a one-point series, so that row has no sparkline SVG.
    yen_row = html.split("USDJPY=X", 1)[0].rsplit("<tr>", 1)[-1]
    assert "sparkline" not in yen_row

    missing = render_brief_html(_sample_brief(missing=True))
    assert "Risk thermometer unavailable" in missing
    assert '<svg class="sparkline' not in missing


def test_chinese_dashboard_labels_for_new_sections() -> None:
    html = render_brief_html(_sample_brief(), lang="zh")
    assert "主要汇率" in html
    assert "市场风险温度计" in html
    assert "一周前" in html
    assert "一月前" in html
    assert "欧元/美元" in html
    assert "平静" in html


def test_risk_thermometer_omits_missing_inputs() -> None:
    brief = MorningBrief(
        generated_at=_sample_brief().generated_at,
        timezone="America/New_York",
        yields=YieldCurveSnapshot(
            rows=[YieldRow(series_id="DGS10", label="10Y", value=4.25)],
            spread_10y2y=0.17,
        ),
        liquidity=LiquiditySnapshot(
            deltas=[LiquidityDelta(window="1w", change_billions=12.0)]
        ),
        markets=MarketsSnapshot(
            rows=[
                MarketRow(symbol="^VIX", label="VIX", price=14.8),
                MarketRow(symbol="^GSPC", label="S&P 500", change_5d_pct=1.2),
                MarketRow(symbol="DX-Y.NYB", label="DXY", change_5d_pct=0.1),
            ]
        ),
    )
    snap = compute_risk(brief)
    assert snap.score is not None
    assert snap.level == "Calm"
    assert vix_score(None) is None
    assert risk_level(80) == "Stress"

    thin = MorningBrief(
        generated_at=brief.generated_at,
        timezone="America/New_York",
        yields=YieldCurveSnapshot(),
        liquidity=LiquiditySnapshot(),
        markets=MarketsSnapshot(rows=[MarketRow(symbol="^VIX", label="VIX", price=18.0)]),
    )
    empty = compute_risk(thin)
    assert empty.score is None
    assert empty.level is None


def test_yield_curve_without_history_still_draws() -> None:
    brief = _sample_brief()
    for row in brief.yields.rows:
        row.value_1w = None
        row.value_1m = None
    svg = render_yield_curve_svg(brief)
    assert "polyline" in svg
    assert "curve-1w" not in svg
