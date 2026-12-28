"""Polymarket parsing, ranking, fallback, and dashboard rendering."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import respx
from httpx import Response

from macro_pulse.brief import load_brief
from macro_pulse.constants import POLYMARKET_GAMMA_EVENTS_URL, POLYMARKET_GAMMA_SEARCH_URL
from macro_pulse.html import render_brief_html
from macro_pulse.http import build_async_client
from macro_pulse.models import (
    LiquiditySnapshot,
    MarketsSnapshot,
    MorningBrief,
    YieldCurveSnapshot,
)
from macro_pulse.polymarket import (
    classify_event,
    format_change_pp,
    format_probability,
    format_usd_volume,
    load_polymarket,
    market_from_event,
    parse_json_list,
    select_markets,
    snapshot_from_events,
    unavailable_polymarket,
)
from macro_pulse.render import render_brief_markdown, render_polymarket_markdown
from tests.conftest import POLYMARKET_EVENTS, mock_all_upstreams

NOW = datetime(2026, 12, 28, 20, 0, tzinfo=timezone.utc)


def test_parse_json_list_accepts_encoded_and_native_lists() -> None:
    assert parse_json_list('["Yes", "No"]') == ["Yes", "No"]
    assert parse_json_list(["Yes", "No"]) == ["Yes", "No"]
    assert parse_json_list("not-json") == []
    assert parse_json_list(None) == []


def test_classify_event_covers_fed_recession_inflation_and_tariffs() -> None:
    assert classify_event("Fed Decision in January?", ["fed"]) == "fed_decision"
    assert classify_event("US recession by end of 2026?", ["economy"]) == "recession"
    assert classify_event("Core CPI MoM - December 2026", ["cpi"]) == "inflation"
    assert classify_event("U.S. tariff rate on China", ["tariffs"]) == "tariff"
    assert classify_event("US x Cuba economic deal by...?", ["trade-war", "economy"]) == "macro"


def test_market_from_event_reads_bucket_probabilities_and_change() -> None:
    market = market_from_event(POLYMARKET_EVENTS[0], now=NOW)
    assert market is not None
    assert market.title == "Fed Decision in January?"
    assert market.url == "https://polymarket.com/event/fed-decision-in-january"
    assert market.category == "fed_decision"
    labels = [item.label for item in market.outcomes]
    assert labels == [
        "50+ bps decrease",
        "25 bps decrease",
        "No change",
        "25 bps increase",
        "50+ bps increase",
    ]
    hike = next(item for item in market.outcomes if item.label == "25 bps increase")
    assert hike.probability == 0.885
    assert hike.change_24h == -0.02
    hold = next(item for item in market.outcomes if item.label == "No change")
    assert hold.change_24h == 0.02


def test_binary_market_keeps_yes_and_no() -> None:
    market = market_from_event(POLYMARKET_EVENTS[1], now=NOW)
    assert market is not None
    assert [item.label for item in market.outcomes] == ["Yes", "No"]
    assert market.outcomes[0].probability == 0.01
    assert market.outcomes[1].probability == 0.99
    assert market.outcomes[0].change_24h == 0.002
    assert market.outcomes[1].change_24h == -0.002


def test_closed_thin_and_noisy_events_are_dropped() -> None:
    assert market_from_event(POLYMARKET_EVENTS[4], now=NOW) is None
    assert market_from_event(POLYMARKET_EVENTS[5], now=NOW) is None
    assert market_from_event(POLYMARKET_EVENTS[6], now=NOW) is None


def test_select_markets_prefers_fed_recession_cpi_and_tariffs() -> None:
    parsed = [
        item
        for item in (market_from_event(event, now=NOW) for event in POLYMARKET_EVENTS)
        if item is not None
    ]
    selected = select_markets(parsed)
    titles = [item.title for item in selected]
    assert titles[0] == "Fed Decision in January?"
    assert "US recession by end of 2026?" in titles
    assert "Core CPI MoM - December 2026" in titles
    assert "U.S. tariff rate on China on December 31, 2026?" in titles
    assert "Fed Decision in December?" not in titles
    assert "Japan recession in 2026?" not in titles
    assert "Lisa Cook officially out as Fed Governor by...?" not in titles
    assert 4 <= len(selected) <= 6


def test_duplicate_events_are_removed() -> None:
    parsed = [
        item
        for item in (market_from_event(event, now=NOW) for event in POLYMARKET_EVENTS[:2])
        if item is not None
    ]
    selected = select_markets([*parsed, *parsed])
    assert len(selected) == 2
    assert len({item.event_id for item in selected}) == 2


def test_empty_or_unusable_payload_is_unavailable() -> None:
    empty = snapshot_from_events([], fetched_at=NOW, now=NOW)
    assert empty.markets == []
    assert empty.warnings[0].i18n_key == "warning.polymarket"
    junk = snapshot_from_events([{"title": "No slug"}], fetched_at=NOW, now=NOW)
    assert junk.markets == []


def test_formatters() -> None:
    assert format_probability(0.885) == "88.5%"
    assert format_probability(None) == "N/A"
    assert format_change_pp(0.02) == "+2.0 pp"
    assert format_change_pp(-0.015) == "-1.5 pp"
    assert format_usd_volume(2_104_032) == "$2.1M"
    assert format_usd_volume(None) == "N/A"


def test_load_polymarket_from_mocked_gamma_api() -> None:
    async def _load():
        async with build_async_client() as client:
            return await load_polymarket(client, fetched_at=NOW, now=NOW)

    with respx.mock(assert_all_called=False) as router:
        router.get(url__regex=r"https://gamma-api\.polymarket\.com/events/?.*").mock(
            return_value=Response(200, json=POLYMARKET_EVENTS)
        )
        router.get(url__regex=r"https://gamma-api\.polymarket\.com/public-search/?.*").mock(
            return_value=Response(200, json={"events": POLYMARKET_EVENTS})
        )
        snapshot = asyncio.run(_load())
    assert snapshot.fetched_at == NOW
    assert snapshot.markets
    assert snapshot.markets[0].title == "Fed Decision in January?"
    assert snapshot.warnings == []


def test_load_polymarket_http_failure_does_not_invent_odds(monkeypatch) -> None:
    monkeypatch.setattr("macro_pulse.http.HTTP_RETRIES", 0)

    async def _load():
        async with build_async_client() as client:
            return await load_polymarket(client, fetched_at=NOW, now=NOW)

    with respx.mock(assert_all_called=False) as router:
        router.get(url__regex=r"https://gamma-api\.polymarket\.com/.*").mock(
            return_value=Response(503, json={"error": "down"})
        )
        snapshot = asyncio.run(_load())
    assert snapshot.markets == []
    assert snapshot.fetched_at is None
    assert snapshot.warnings[0].i18n_key == "warning.polymarket"


def test_brief_still_builds_when_polymarket_fails(monkeypatch, mocked_upstreams) -> None:
    monkeypatch.setattr("macro_pulse.http.HTTP_RETRIES", 0)
    mocked_upstreams.reset()
    mock_all_upstreams(mocked_upstreams, fail_polymarket=True)

    brief = asyncio.run(load_brief(tz_name="America/New_York"))
    assert brief.yields.curve_status == "Normal"
    assert brief.polymarket.markets == []
    assert brief.polymarket.warnings[0].i18n_key == "warning.polymarket"

    html = render_brief_html(brief)
    section = html.split('id="polymarket"', 1)[1].split("</section>", 1)[0]
    assert "Macro prediction odds could not be loaded." in section
    assert "HTTPStatusError" not in html
    assert "503" not in section

    zh = render_brief_html(brief, lang="zh")
    zh_section = zh.split('id="polymarket"', 1)[1].split("</section>", 1)[0]
    assert "宏观预测概率暂时无法加载。" in zh_section


def _brief_with_odds() -> MorningBrief:
    snapshot = snapshot_from_events(POLYMARKET_EVENTS, fetched_at=NOW, now=NOW)
    return MorningBrief(
        generated_at=NOW,
        timezone="America/New_York",
        yields=YieldCurveSnapshot(),
        liquidity=LiquiditySnapshot(),
        markets=MarketsSnapshot(),
        polymarket=snapshot,
    )


def test_dashboard_section_is_bilingual_with_bars_and_links() -> None:
    brief = _brief_with_odds()
    html = render_brief_html(brief)
    assert 'id="polymarket"' in html
    assert 'data-i18n="section.polymarket"' in html
    assert "Macro Prediction Odds (Polymarket)" in html
    assert "Fed Decision in January?" in html
    assert "https://polymarket.com/event/fed-decision-in-january" in html
    assert "88.5%" in html
    assert "poly-bar-fill" in html
    assert 'data-poly-explain' in html
    assert "What these odds mean" in html
    assert "not investment advice" in html
    assert "$28.5M" in html
    assert "-2.0 pp" in html

    zh = render_brief_html(brief, lang="zh")
    assert 'data-i18n="section.polymarket">宏观预测概率 (Polymarket)</h2>' in zh
    assert "这些概率代表什么" in zh
    assert "加息 25 个基点" in zh
    assert "是" in zh
    assert "否" in zh
    assert "市场标题保持 Polymarket 原文。" in zh


def test_markdown_includes_polymarket_odds_and_unavailable_copy() -> None:
    brief = _brief_with_odds()
    markdown = render_brief_markdown(brief, "en")
    assert "## Macro Prediction Odds (Polymarket)" in markdown
    assert "Fed Decision in January?" in markdown
    assert "88.5%" in markdown
    zh = render_polymarket_markdown(brief.polymarket, "zh")
    assert "## 宏观预测概率 (Polymarket)" in zh
    empty = render_polymarket_markdown(unavailable_polymarket(), "en")
    assert "Macro prediction odds could not be loaded." in empty


def test_mocked_brief_includes_selected_polymarket_markets(mocked_upstreams) -> None:
    brief = asyncio.run(load_brief(tz_name="America/New_York"))
    titles = [item.title for item in brief.polymarket.markets]
    assert "Fed Decision in January?" in titles
    assert "US recession by end of 2026?" in titles
    html = render_brief_html(brief)
    assert "Fed Decision in January?" in html
    assert POLYMARKET_GAMMA_EVENTS_URL.startswith("https://gamma-api.polymarket.com")
    assert POLYMARKET_GAMMA_SEARCH_URL.startswith("https://gamma-api.polymarket.com")
