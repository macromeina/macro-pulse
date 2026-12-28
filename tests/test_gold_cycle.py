"""Gold vs real yields and DXY: parsing, fallbacks, regime, and rendering."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta, timezone

import respx
from httpx import Response

from macro_pulse.brief import load_brief
from macro_pulse.fred import Observation, parse_fred_csv
from macro_pulse.gold_cycle import (
    align_history,
    build_gold_cycle,
    classify_regime,
    implied_real_yield,
    load_gold_cycle,
    pearson,
    price_leg_from_series,
    rolling_correlations,
    unavailable_gold_cycle,
    yield_leg_from_observations,
)
from macro_pulse.html import render_brief_html, render_gold_cycle_svg
from macro_pulse.http import build_async_client
from macro_pulse.models import GoldCycleLeg, GoldCyclePoint, GoldCycleSnapshot
from macro_pulse.render import render_brief_markdown, render_gold_cycle_markdown
from macro_pulse.yahoo import ChartSeries, PriceBar, YahooChartCache, parse_yahoo_chart
from tests.conftest import (
    DFII10_CSV,
    FRED_CSV,
    MARKET_PAYLOADS,
    mock_all_upstreams,
    yahoo_chart_payload,
)
from tests.test_html import _sample_brief


def _series(symbol: str, closes: list[float], start: date = date(2026, 9, 1)) -> ChartSeries:
    bars = [
        PriceBar(
            date=start + timedelta(days=index),
            close=close,
            timestamp=index + 1,
        )
        for index, close in enumerate(closes)
    ]
    last = bars[-1]
    return ChartSeries(
        symbol=symbol,
        currency="USD",
        regular_market_price=last.close,
        regular_market_time=datetime(
            last.date.year, last.date.month, last.date.day, 21, 0, tzinfo=timezone.utc
        ),
        bars=bars,
    )


def test_parse_dfii10_csv_skips_missing_prints() -> None:
    observations = parse_fred_csv(
        "observation_date,DFII10\n2026-12-15,1.82\n2026-12-16,.\n2026-12-17,1.85\n"
    )
    assert [item.value for item in observations] == [1.82, 1.85]
    leg = yield_leg_from_observations(observations)
    assert leg.available is True
    assert leg.last == 1.85
    assert leg.change_1d == 3.0


def test_implied_real_yield_subtracts_breakeven() -> None:
    nominal = [
        Observation(date=date(2026, 12, 16), value=4.20),
        Observation(date=date(2026, 12, 17), value=4.25),
    ]
    breakeven = [
        Observation(date=date(2026, 12, 16), value=2.30),
        Observation(date=date(2026, 12, 17), value=2.31),
    ]
    implied = implied_real_yield(nominal, breakeven)
    assert [round(item.value, 2) for item in implied] == [1.90, 1.94]


def test_price_leg_computes_1d_1w_1m() -> None:
    closes = [100.0 + i for i in range(40)]
    series = _series("GC=F", closes, start=date(2026, 11, 8))
    leg = price_leg_from_series("gold", series, "usd")
    assert leg.available is True
    assert leg.last == 139.0
    assert leg.change_1d is not None
    assert leg.change_1w is not None
    assert leg.change_1m is not None
    assert leg.change_1m > 0


def test_pearson_and_rolling_correlation_detect_inverse_moves() -> None:
    xs = [float(i) for i in range(12)]
    ys = [float(12 - i) for i in range(12)]
    assert pearson(xs, ys) == -1.0
    assert pearson([1.0, 1.0, 1.0], [2.0, 3.0, 4.0]) is None

    history = []
    gold = 2600.0
    real_yield = 1.80
    dxy = 104.0
    start = date(2026, 10, 1)
    gold_steps = [12.0, -4.0, 9.0, 6.0, -3.0, 11.0, 5.0, -2.0, 8.0, 7.0]
    yield_steps = [-0.04, 0.02, -0.03, -0.01, 0.015, -0.035, -0.02, 0.01, -0.025, -0.03]
    dxy_steps = [-0.25, 0.10, -0.18, -0.12, 0.08, -0.22, -0.09, 0.06, -0.16, -0.14]
    for index in range(20):
        step = index % 10
        gold += gold_steps[step]
        real_yield += yield_steps[step]
        dxy += dxy_steps[step]
        history.append(
            GoldCyclePoint(
                date=start + timedelta(days=index),
                gold=gold,
                real_yield=real_yield,
                dxy=dxy,
            )
        )
    corr_y, corr_d = rolling_correlations(history, yield_is_tip=False)
    assert corr_y is not None and corr_y < -0.9
    assert corr_d is not None and corr_d < -0.9


def test_regime_gold_rising_despite_firm_yields_and_weaker_dollar() -> None:
    snapshot = GoldCycleSnapshot(
        gold=GoldCycleLeg(key="gold", last=2700, change_1m=3.2, unit="usd", available=True),
        real_yield=GoldCycleLeg(
            key="real_yield", last=1.95, change_1m=18.0, unit="percent", available=True
        ),
        dxy=GoldCycleLeg(key="dxy", last=103.2, change_1m=-1.1, unit="index", available=True),
        real_yield_source="DFII10",
    )
    assert classify_regime(snapshot) == "gold_up_despite_firm_yields_dxy_tailwind"


def test_regime_classic_inverse_from_correlations() -> None:
    snapshot = GoldCycleSnapshot(
        gold=GoldCycleLeg(key="gold", last=2700, change_1m=0.2, unit="usd", available=True),
        real_yield=GoldCycleLeg(
            key="real_yield", last=1.90, change_1m=2.0, unit="percent", available=True
        ),
        dxy=GoldCycleLeg(key="dxy", last=104.0, change_1m=0.1, unit="index", available=True),
        real_yield_source="DFII10",
        corr_gold_real_yield=-0.62,
        corr_gold_dxy=-0.55,
    )
    assert classify_regime(snapshot) == "classic_inverse"


def test_align_history_uses_on_or_before_yields() -> None:
    gold = _series("GC=F", [2600.0, 2610.0, 2620.0], start=date(2026, 12, 15))
    dxy = _series("DX-Y.NYB", [104.0, 104.2, 104.1], start=date(2026, 12, 15))
    yields = [
        Observation(date=date(2026, 12, 15), value=1.80),
        Observation(date=date(2026, 12, 17), value=1.84),
    ]
    points = align_history(gold, dxy, yields, None, lookback_days=30)
    assert len(points) == 3
    assert points[1].real_yield == 1.80
    assert points[2].real_yield == 1.84
    assert points[2].dxy == 104.1


def test_load_gold_cycle_reads_dfii10_and_reuses_yahoo_cache(mocked_upstreams) -> None:
    async def _run():
        cache = YahooChartCache()
        async with build_async_client() as client:
            first = await cache.get(client, "GC=F")
            snapshot = await load_gold_cycle(client, cache=cache)
            second = await cache.get(client, "GC=F")
            return first, second, snapshot

    first, second, snapshot = asyncio.run(_run())
    assert first is second
    assert snapshot.real_yield_source == "DFII10"
    assert snapshot.gold.available is True
    assert snapshot.dxy.available is True
    assert snapshot.real_yield.available is True
    assert snapshot.real_yield.last == 1.85
    assert len(snapshot.history) >= 2
    assert snapshot.regime != "unavailable"


def test_load_gold_cycle_falls_back_to_breakeven_then_tip(mocked_upstreams) -> None:
    mocked_upstreams.reset()
    mock_all_upstreams(mocked_upstreams, fail_dfii10=True)

    async def _breakeven():
        async with build_async_client() as client:
            return await load_gold_cycle(client)

    snapshot = asyncio.run(_breakeven())
    assert snapshot.real_yield_source == "DGS10-T10YIE"
    assert snapshot.real_yield.available is True
    assert any(item.i18n_key == "warning.gold.breakeven_fallback" for item in snapshot.warnings)

    mocked_upstreams.reset()
    mock_all_upstreams(mocked_upstreams, fail_dfii10=True, fail_breakeven=True)

    async def _tip():
        async with build_async_client() as client:
            return await load_gold_cycle(client)

    tip_snap = asyncio.run(_tip())
    assert tip_snap.real_yield_source == "TIP"
    assert tip_snap.real_yield.available is True
    assert tip_snap.real_yield.unit == "usd"
    assert any(item.i18n_key == "warning.gold.tip_fallback" for item in tip_snap.warnings)


def test_load_gold_cycle_never_raises_when_all_sources_fail(mocked_upstreams) -> None:
    mocked_upstreams.reset()
    mock_all_upstreams(
        mocked_upstreams,
        fail_dfii10=True,
        fail_breakeven=True,
        fail_series="DGS10",
        fail_tickers={"GC=F", "DX-Y.NYB", "TIP"},
    )

    async def _run():
        async with build_async_client() as client:
            return await load_gold_cycle(client)

    snapshot = asyncio.run(_run())
    assert snapshot.gold.available is False
    assert snapshot.dxy.available is False
    assert snapshot.real_yield.available is False
    assert snapshot.regime == "unavailable"
    html = render_brief_html(_sample_brief())
    assert 'id="gold-cycle"' in html


def test_load_brief_keeps_dashboard_when_gold_cycle_fails(mocked_upstreams) -> None:
    mocked_upstreams.reset()
    mock_all_upstreams(
        mocked_upstreams,
        fail_tickers={"GC=F"},
        fail_dfii10=True,
        fail_breakeven=True,
    )

    brief = asyncio.run(load_brief())
    assert brief.markets.rows
    html = render_brief_html(brief)
    assert "Gold &amp; Dollar Cycle" in html or "Gold & Dollar Cycle" in html
    assert "US Treasury Yield Curve" in html
    markdown = render_brief_markdown(brief)
    assert "## Gold & Dollar Cycle" in markdown


def test_html_renders_bilingual_panel_chart_and_takeaway() -> None:
    brief = _sample_brief()
    history = []
    start = date(2026, 10, 1)
    for index in range(24):
        history.append(
            GoldCyclePoint(
                date=start + timedelta(days=index),
                gold=2600.0 + index * 4,
                real_yield=1.90 - index * 0.01,
                dxy=105.0 - index * 0.05,
            )
        )
    brief.gold_cycle = build_gold_cycle(
        GoldCycleLeg(
            key="gold",
            last=2692.0,
            observation_date=date(2026, 10, 24),
            change_1d=0.4,
            change_1w=1.2,
            change_1m=3.1,
            unit="usd",
            available=True,
        ),
        GoldCycleLeg(
            key="real_yield",
            last=1.67,
            observation_date=date(2026, 10, 24),
            change_1d=-2.0,
            change_1w=-6.0,
            change_1m=-18.0,
            unit="percent",
            available=True,
        ),
        GoldCycleLeg(
            key="dxy",
            last=103.85,
            observation_date=date(2026, 10, 24),
            change_1d=-0.2,
            change_1w=-0.6,
            change_1m=-1.1,
            unit="index",
            available=True,
        ),
        history,
        source="DFII10",
        warnings=[],
    )
    html = render_brief_html(brief)
    assert 'id="gold-cycle"' in html
    assert 'data-i18n="section.gold_cycle"' in html
    assert "Gold &amp; Dollar Cycle" in html or "Gold & Dollar Cycle" in html
    assert 'class="gold-cycle-chart"' in html
    assert "Real yield (inverted)" in html
    assert "data-gold-cycle-data" in html
    assert html.index('id="risk"') < html.index('id="gold-cycle"')
    assert html.index('id="gold-cycle"') < html.index('id="highlights"')
    zh = render_brief_html(brief, lang="zh")
    assert 'data-i18n="section.gold_cycle">黄金与美元周期</h2>' in zh
    assert "实际利率（反向）" in zh
    svg = render_gold_cycle_svg(brief.gold_cycle)
    assert "gold-line" in svg
    markdown = render_gold_cycle_markdown(brief.gold_cycle)
    assert "## Gold & Dollar Cycle" in markdown
    assert "FRED DFII10" in markdown


def test_unavailable_snapshot_renders_without_chart() -> None:
    snapshot = unavailable_gold_cycle(failed=True)
    html = render_gold_cycle_svg(snapshot)
    assert "cycle chart" in html
    brief = _sample_brief()
    brief.gold_cycle = snapshot
    page = render_brief_html(brief)
    assert 'id="gold-cycle"' in page
    assert "Gold, real-yield, or dollar history is incomplete" in page


def test_yahoo_gold_fixture_parses() -> None:
    series = parse_yahoo_chart(MARKET_PAYLOADS["GC=F"], "GC=F")
    assert series.bars
    observations = parse_fred_csv(DFII10_CSV)
    assert observations[-1].value == 1.85


@respx.mock
def test_cached_yahoo_fetch_is_not_repeated() -> None:
    payload = yahoo_chart_payload("GC=F", [2600.0, 2610.0, 2625.0], price=2625.0)
    route = respx.get(url__regex=r"https://query1.finance.yahoo.com/v8/finance/chart/GC.*").mock(
        return_value=Response(200, json=payload)
    )

    async def _run():
        cache = YahooChartCache()
        async with build_async_client() as client:
            await cache.get(client, "GC=F")
            await cache.get(client, "GC=F")

    asyncio.run(_run())
    assert route.call_count == 1
    _ = FRED_CSV
