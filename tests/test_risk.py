"""Market Risk Thermometer classification, fetch, and partial failure."""

from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path

import pytest
import respx
from typer.testing import CliRunner

from macro_pulse.brief import load_brief
from macro_pulse.cli import app
from macro_pulse.constants import FNG_URL, HY_OAS_SERIES
from macro_pulse.html import render_brief_html, render_risk_gauge_svg
from macro_pulse.http import build_async_client
from macro_pulse.models import RiskComponent
from macro_pulse.risk import (
    assemble_thermometer,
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
    vix_score,
)
from tests.conftest import FNG_PAYLOAD, mock_all_upstreams

runner = CliRunner()


def test_regime_classification_thresholds() -> None:
    assert classify_vix(14.99) == "Calm"
    assert classify_vix(15.0) == "Elevated"
    assert classify_vix(24.99) == "Elevated"
    assert classify_vix(25.0) == "Stress"
    assert classify_vix(None) is None

    assert classify_hy_oas(3.49) == "Calm"
    assert classify_hy_oas(3.50) == "Elevated"
    assert classify_hy_oas(4.99) == "Elevated"
    assert classify_hy_oas(5.00) == "Stress"

    assert classify_fear_greed(0) == "Fear"
    assert classify_fear_greed(44) == "Fear"
    assert classify_fear_greed(45) == "Neutral"
    assert classify_fear_greed(55) == "Neutral"
    assert classify_fear_greed(56) == "Greed"
    assert classify_fear_greed(100) == "Greed"


def test_component_scores_and_composite_tone() -> None:
    assert vix_score(12.0) == 0.0
    assert vix_score(35.0) == 100.0
    assert vix_score(10.0) == 0.0
    assert hy_oas_score(2.50) == 0.0
    assert hy_oas_score(8.00) == 100.0
    assert fear_greed_score(100) == 0.0
    assert fear_greed_score(0) == 100.0
    assert fear_greed_score(62) == 38.0

    assert classify_tone(34.9) == "Risk-On"
    assert classify_tone(35.0) == "Neutral"
    assert classify_tone(65.0) == "Neutral"
    assert classify_tone(65.1) == "Risk-Off"
    assert classify_tone(None) is None


def test_parse_fear_greed_reads_latest_row() -> None:
    value, as_of, official = parse_fear_greed(FNG_PAYLOAD)
    assert value == 62.0
    assert as_of == date(2026, 12, 24)
    assert official == "Greed"


def test_parse_fear_greed_rejects_bad_payloads() -> None:
    with pytest.raises(ValueError, match="not an object"):
        parse_fear_greed([])
    with pytest.raises(ValueError, match="no data"):
        parse_fear_greed({"data": []})
    with pytest.raises(ValueError, match="outside 0-100"):
        parse_fear_greed({"data": [{"value": "140", "timestamp": "1798070400"}]})
    with pytest.raises(ValueError, match="API error"):
        parse_fear_greed({"metadata": {"error": "nope"}, "data": [{"value": "10"}]})


def test_composite_uses_available_components_only() -> None:
    components = [
        RiskComponent(key="vix", value=14.5, score=10.8, available=True, regime="Calm"),
        unavailable_component("hy_oas", source="FRED:BAMLH0A0HYM2"),
        RiskComponent(key="crypto_fng", value=62, score=38.0, available=True, regime="Greed"),
    ]
    assert composite_score(components) == 24.4
    snapshot = assemble_thermometer(components)
    assert snapshot.available_count == 2
    assert snapshot.tone == "Risk-On"
    assert snapshot.warnings
    assert snapshot.warnings[0].i18n_key == "warning.risk.hy_oas"


def test_load_risk_thermometer_reads_mocked_sources(mocked_upstreams) -> None:
    async def _run():
        async with build_async_client() as client:
            return await load_risk_thermometer(client)

    snapshot = asyncio.run(_run())
    by_key = {item.key: item for item in snapshot.components}
    assert by_key["vix"].available is True
    assert by_key["vix"].value == 14.5
    assert by_key["vix"].regime == "Calm"
    assert by_key["hy_oas"].available is True
    assert by_key["hy_oas"].value == 3.20
    assert by_key["hy_oas"].as_of == date(2026, 12, 19)
    assert by_key["hy_oas"].regime == "Calm"
    assert by_key["crypto_fng"].value == 62.0
    assert by_key["crypto_fng"].regime == "Greed"
    assert snapshot.available_count == 3
    assert snapshot.tone == "Risk-On"
    assert snapshot.composite_score is not None
    assert snapshot.warnings == []


def test_partial_source_failure_keeps_other_readings(mocked_upstreams) -> None:
    mocked_upstreams.reset()
    mock_all_upstreams(mocked_upstreams, fail_hy_oas=True, fail_fng=True)

    brief = asyncio.run(load_brief())
    by_key = {item.key: item for item in brief.risk.components}
    assert by_key["vix"].available is True
    assert by_key["hy_oas"].available is False
    assert by_key["crypto_fng"].available is False
    assert brief.risk.available_count == 1
    assert brief.risk.tone is not None
    assert brief.yields.rows
    html = render_brief_html(brief)
    assert 'id="risk"' in html
    assert "Unavailable" in html
    assert "Market Risk Thermometer" in html


def test_all_risk_sources_fail_without_breaking_brief(mocked_upstreams) -> None:
    mocked_upstreams.reset()
    mock_all_upstreams(mocked_upstreams, fail_ticker="^VIX", fail_hy_oas=True, fail_fng=True)

    brief = asyncio.run(load_brief())
    assert brief.risk.available_count == 0
    assert brief.risk.tone is None
    assert brief.markets.rows
    html = render_brief_html(brief)
    assert 'data-i18n="section.risk"' in html
    assert "Fed Net Liquidity" in html


def test_html_renders_thermometer_gauge_and_methodology() -> None:
    brief = asyncio.run(_loaded_brief())
    html = render_brief_html(brief)
    assert html.index('class="kpi-grid"') < html.index('id="risk"')
    assert html.index('id="risk"') < html.index('id="highlights"')
    assert 'data-i18n="section.risk">Market Risk Thermometer</h2>' in html
    assert 'class="risk-gauge"' in html
    assert "14.50" in html
    assert "3.20%" in html
    assert ">62<" in html or ">62</p>" in html
    assert "Calm" in html
    assert "Greed" in html
    assert "Risk-On" in html
    assert "equal-weight average" in html
    svg = render_risk_gauge_svg(20.5)
    assert "risk-marker" in svg
    zh = render_brief_html(brief, lang="zh")
    assert 'data-i18n="section.risk">市场风险温度计</h2>' in zh
    assert "风险偏好" in zh
    assert "平静" in zh
    assert "贪婪" in zh
    assert 'data-i18n="risk.fng.Greed">贪婪</p>' in zh


async def _loaded_brief():
    with respx.mock(assert_all_called=False) as router:
        mock_all_upstreams(router)
        return await load_brief()


def test_dashboard_build_succeeds_when_risk_sources_fail(
    mocked_upstreams, tmp_path: Path
) -> None:
    mocked_upstreams.reset()
    mock_all_upstreams(mocked_upstreams, fail_hy_oas=True, fail_fng=True, fail_ticker="^VIX")
    out = tmp_path / "site"
    result = runner.invoke(app, ["dashboard", "--output", str(out)])
    assert result.exit_code == 0, result.output
    html = (out / "index.html").read_text(encoding="utf-8")
    assert 'id="risk"' in html
    assert "Today's top 3" in html or "Today&#x27;s top 3" in html


def test_fng_url_constant_matches_public_endpoint() -> None:
    assert FNG_URL == "https://api.alternative.me/fng/"
    assert HY_OAS_SERIES == "BAMLH0A0HYM2"
