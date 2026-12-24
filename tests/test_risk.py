"""Market risk thermometer classification, fetch, degradation, and rendering."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timezone

import respx
from httpx import Response

from macro_pulse.brief import load_brief
from macro_pulse.constants import FEAR_GREED_URL, HY_OAS_SERIES
from macro_pulse.html import render_brief_html
from macro_pulse.http import build_async_client
from macro_pulse.models import (
    LiquiditySnapshot,
    MarketsSnapshot,
    MorningBrief,
    RiskComponent,
    RiskThermometerSnapshot,
    YieldCurveSnapshot,
)
from macro_pulse.render import render_brief_markdown, render_risk_markdown
from macro_pulse.risk import (
    build_thermometer,
    classify_fear_greed,
    classify_hy_oas,
    classify_tone,
    classify_vix,
    composite_score,
    fear_greed_score,
    hy_oas_score,
    load_risk_thermometer,
    parse_fear_greed,
    unavailable_component,
    unavailable_risk,
    vix_score,
)
from tests.conftest import (
    FEAR_GREED_PAYLOAD,
    FRED_CSV,
    HY_OAS_CSV,
    mock_all_upstreams,
)


def test_regime_classification_thresholds() -> None:
    assert classify_vix(15.99) == "Calm"
    assert classify_vix(16.0) == "Elevated"
    assert classify_vix(24.99) == "Elevated"
    assert classify_vix(25.0) == "Stress"
    assert classify_hy_oas(3.49) == "Calm"
    assert classify_hy_oas(3.50) == "Elevated"
    assert classify_hy_oas(5.49) == "Elevated"
    assert classify_hy_oas(5.50) == "Stress"
    assert classify_fear_greed(44) == "Fear"
    assert classify_fear_greed(45) == "Neutral"
    assert classify_fear_greed(55) == "Neutral"
    assert classify_fear_greed(56) == "Greed"


def test_scores_clamp_and_composite_tone() -> None:
    assert vix_score(12.0) == 100.0
    assert vix_score(32.0) == 0.0
    assert vix_score(8.0) == 100.0
    assert vix_score(40.0) == 0.0
    assert hy_oas_score(2.50) == 100.0
    assert hy_oas_score(7.50) == 0.0
    assert fear_greed_score(62) == 62.0
    assert composite_score([87.5, 79.0, 62.0]) == 76
    assert classify_tone(76) == "Risk-On"
    assert classify_tone(60) == "Risk-On"
    assert classify_tone(59) == "Neutral"
    assert classify_tone(40) == "Neutral"
    assert classify_tone(39) == "Risk-Off"
    assert classify_tone(None) is None
    assert composite_score([]) is None


def test_parse_fear_greed_reads_latest_print() -> None:
    value, observed = parse_fear_greed(FEAR_GREED_PAYLOAD)
    assert value == 62
    assert observed == datetime.fromtimestamp(1798070400, tz=timezone.utc).date()


def test_parse_fear_greed_rejects_bad_payloads() -> None:
    try:
        parse_fear_greed({"data": []})
        raise AssertionError("expected ValueError")
    except ValueError:
        pass
    try:
        parse_fear_greed({"data": [{"value": "140", "timestamp": "1798070400"}]})
        raise AssertionError("expected ValueError")
    except ValueError:
        pass


def test_partial_failure_drops_missing_source_from_average() -> None:
    snapshot = build_thermometer(
        [
            RiskComponent(
                key="vix",
                value=14.5,
                observation_date=date(2026, 12, 23),
                regime="Calm",
                score=87.5,
                available=True,
            ),
            unavailable_component("hy_oas", "FRED", "percent"),
            RiskComponent(
                key="fear_greed",
                value=62,
                observation_date=date(2026, 12, 24),
                regime="Greed",
                score=62.0,
                available=True,
            ),
        ]
    )
    assert snapshot.available_count == 2
    assert snapshot.composite_score == 75
    assert snapshot.tone == "Risk-On"
    assert any(item.i18n_key == "warning.risk.hy_oas" for item in snapshot.warnings)
    assert all(item.i18n_key != "warning.risk.all" for item in snapshot.warnings)


def test_total_failure_marks_thermometer_unavailable() -> None:
    snapshot = unavailable_risk(failed=True)
    assert snapshot.available_count == 0
    assert snapshot.composite_score is None
    assert snapshot.tone is None
    assert snapshot.warnings[0].i18n_key == "warning.risk.all"


def test_load_risk_thermometer_from_mocked_sources() -> None:
    async def _run():
        with respx.mock(assert_all_called=False) as router:
            mock_all_upstreams(router)
            async with build_async_client() as client:
                return await load_risk_thermometer(client)

    snapshot = asyncio.run(_run())
    by_key = {item.key: item for item in snapshot.components}
    assert by_key["vix"].available
    assert by_key["vix"].value == 14.5
    assert by_key["vix"].regime == "Calm"
    assert by_key["hy_oas"].available
    assert by_key["hy_oas"].value == 3.55
    assert by_key["hy_oas"].regime == "Elevated"
    assert by_key["fear_greed"].available
    assert by_key["fear_greed"].value == 62
    assert by_key["fear_greed"].regime == "Greed"
    assert snapshot.available_count == 3
    assert snapshot.tone == "Risk-On"
    assert snapshot.composite_score is not None


def test_load_risk_thermometer_survives_partial_and_total_failure() -> None:
    async def _partial():
        with respx.mock(assert_all_called=False) as router:
            mock_all_upstreams(router, fail_hy_oas=True, fail_fear_greed=True)
            async with build_async_client() as client:
                return await load_risk_thermometer(client)

    partial = asyncio.run(_partial())
    by_key = {item.key: item for item in partial.components}
    assert by_key["vix"].available
    assert not by_key["hy_oas"].available
    assert not by_key["fear_greed"].available
    assert partial.available_count == 1
    assert partial.composite_score is not None

    async def _total():
        with respx.mock(assert_all_called=False) as router:
            mock_all_upstreams(router, fail_ticker="^VIX", fail_hy_oas=True, fail_fear_greed=True)
            router.get(FRED_CSV, params={"id": HY_OAS_SERIES}).mock(
                return_value=Response(500, text="nope")
            )
            async with build_async_client() as client:
                return await load_risk_thermometer(client)

    total = asyncio.run(_total())
    assert total.available_count == 0
    assert total.tone is None
    assert any(item.i18n_key == "warning.risk.all" for item in total.warnings)


def test_load_brief_keeps_dashboard_when_risk_sources_fail(mocked_upstreams) -> None:
    mocked_upstreams.reset()
    mock_all_upstreams(mocked_upstreams, fail_hy_oas=True, fail_fear_greed=True)
    brief = asyncio.run(load_brief())
    assert brief.yields.rows
    assert brief.risk.available_count == 1
    html = render_brief_html(brief)
    assert 'id="risk"' in html
    assert "Unavailable" in html or "暂无" in html
    assert "Fed Net Liquidity" in html


def test_html_and_markdown_render_thermometer_in_both_languages() -> None:
    snapshot = build_thermometer(
        [
            RiskComponent(
                key="vix",
                value=14.5,
                observation_date=date(2026, 12, 23),
                regime="Calm",
                score=87.5,
                unit="index",
                source="Yahoo Finance",
                available=True,
            ),
            RiskComponent(
                key="hy_oas",
                value=3.55,
                observation_date=date(2026, 12, 23),
                regime="Elevated",
                score=79.0,
                unit="percent",
                source="FRED",
                available=True,
            ),
            RiskComponent(
                key="fear_greed",
                value=62,
                observation_date=date(2026, 12, 24),
                regime="Greed",
                score=62.0,
                unit="index",
                source="Alternative.me",
                available=True,
            ),
        ]
    )
    brief = MorningBrief(
        generated_at=datetime(2026, 12, 24, 10, 0, tzinfo=timezone.utc),
        timezone="America/New_York",
        yields=YieldCurveSnapshot(),
        liquidity=LiquiditySnapshot(),
        markets=MarketsSnapshot(),
        risk=snapshot,
    )
    html = render_brief_html(brief)
    assert 'id="risk"' in html
    assert "Market Risk Thermometer" in html
    assert "14.50" in html
    assert "3.55%" in html
    assert ">62<" in html
    assert "Calm" in html
    assert "Elevated" in html
    assert "Greed" in html
    assert "How this is computed" in html
    assert "BAMLH0A0HYM2" in html
    zh = render_brief_html(brief, lang="zh")
    assert "市场风险温度计" in zh
    assert "风险偏好" in zh
    assert "平静" in zh
    assert "升温" in zh
    assert "贪婪" in zh
    markdown = render_brief_markdown(brief)
    assert "## Market Risk Thermometer" in markdown
    assert "Risk-On" in markdown
    zh_md = render_risk_markdown(snapshot, "zh")
    assert "## 市场风险温度计" in zh_md
    empty = render_risk_markdown(RiskThermometerSnapshot(), "en")
    assert "could not be loaded" in empty


def test_fear_greed_endpoint_is_public_and_keyless() -> None:
    assert FEAR_GREED_URL == "https://api.alternative.me/fng/"
    assert HY_OAS_CSV.startswith("observation_date,BAMLH0A0HYM2")
