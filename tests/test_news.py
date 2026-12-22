"""Parsing, ranking, and failure handling for the daily top-3 markets stories."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path

import respx
from httpx import Response
from typer.testing import CliRunner

from macro_pulse.brief import load_brief
from macro_pulse.cli import app
from macro_pulse.html import render_brief_html
from macro_pulse.http import build_async_client
from macro_pulse.models import NewsSnapshot
from macro_pulse.news import (
    NEWS_FEEDS,
    RawStory,
    happened_sentence,
    load_news,
    parse_rss,
    select_top_stories,
    story_score,
)
from tests.conftest import NEWS_FEED_RE, news_rss_xml
from tests.test_html import _sample_brief

runner = CliRunner()
FIXTURE = Path(__file__).parent / "fixtures" / "news_sample.xml"
NOW = datetime(2026, 12, 22, 16, 0, tzinfo=timezone.utc)


def _stories() -> list[RawStory]:
    return parse_rss(FIXTURE.read_text(encoding="utf-8"), "Fixture")


def test_parse_rss_reads_headline_summary_source_and_time() -> None:
    stories = _stories()
    assert len(stories) == 5
    first = stories[0]
    assert first.headline == (
        "Chip stocks fall after House passes bill tightening AI export controls"
    )
    assert first.source == "CNBC"
    assert first.url.startswith("https://www.cnbc.com/")
    assert "ASML warned" in first.summary
    assert "U.S. inflation report" in next(
        item.summary for item in stories if "Dollar steadies" in item.headline
    )
    assert first.published_at == datetime(2026, 12, 22, 15, 4, 8, tzinfo=timezone.utc)
    investing = next(item for item in stories if item.source == "Investing.com")
    assert investing.published_at == datetime(2026, 12, 22, 14, 42, 45, tzinfo=timezone.utc)


def test_select_top_stories_prefers_global_markets_and_dedupes() -> None:
    chosen = select_top_stories(_stories(), NOW)
    headlines = [item.headline for item in chosen]
    assert len(chosen) == 3
    assert any("export" in title.lower() or "chip stocks" in title.lower() for title in headlines)
    assert any("dollar" in title.lower() or "inflation" in title.lower() for title in headlines)
    assert any("tanker" in title.lower() or "gulf" in title.lower() for title in headlines)
    assert all("subscriptions" not in title.lower() for title in headlines)
    export_hits = [title for title in headlines if "export" in title.lower()]
    assert len(export_hits) == 1


def test_google_news_blurb_does_not_repeat_the_headline_and_source() -> None:
    sentence = happened_sentence(
        "Dollar steadies ahead of this week's US inflation data",
        "Dollar steadies ahead of this week's US inflation data Reuters",
        "Reuters",
    )
    assert sentence == "Dollar steadies ahead of this week's US inflation data."
    assert "Reuters" not in sentence


def test_lifestyle_story_scores_below_market_story() -> None:
    stories = {item.headline: item for item in _stories()}
    market = stories["Dollar steadies ahead of this week's US inflation data"]
    lifestyle = stories["You could have over $400 in unused perks hiding in your subscriptions"]
    assert story_score(market, NOW) > story_score(lifestyle, NOW)


def test_html_news_failure_keeps_dashboard_and_shows_note() -> None:
    brief = _sample_brief()
    brief.news = NewsSnapshot(incomplete=True)
    html = render_brief_html(brief)
    assert 'id="news"' in html
    assert "Today's top stories could not be loaded." in html
    assert "US Treasury Yield Curve" in html
    assert "Buy me a coffee" in html
    chinese = render_brief_html(brief, lang="zh")
    assert "今日要闻暂时无法加载。" in chinese
    assert "请我喝杯咖啡" in chinese


def test_load_news_reads_public_feeds() -> None:
    async def _run() -> NewsSnapshot:
        async with build_async_client() as client:
            return await load_news(client, now=datetime.now(timezone.utc))

    with respx.mock(assert_all_called=False) as router:
        router.get(url__regex=NEWS_FEED_RE).mock(return_value=Response(200, text=news_rss_xml()))
        snapshot = asyncio.run(_run())
    assert len(snapshot.items) == 3
    assert snapshot.incomplete is False
    assert snapshot.fetched_feeds
    assert all(item.url.startswith("https://") for item in snapshot.items)
    assert all(item.summary for item in snapshot.items)


def test_load_news_survives_total_feed_failure() -> None:
    async def _run() -> NewsSnapshot:
        async with build_async_client() as client:
            return await load_news(client, now=NOW)

    with respx.mock(assert_all_called=False) as router:
        router.get(url__regex=NEWS_FEED_RE).mock(return_value=Response(500, text="nope"))
        snapshot = asyncio.run(_run())
    assert snapshot.items == []
    assert snapshot.incomplete is True
    assert snapshot.failed_feeds
    assert snapshot.warnings
    assert snapshot.warnings[0].i18n_key == "news.unavailable"


def test_load_brief_keeps_other_sections_when_news_fails(mocked_upstreams) -> None:
    mocked_upstreams.get(url__regex=NEWS_FEED_RE).mock(return_value=Response(503, text="down"))
    brief = asyncio.run(load_brief())
    assert brief.news.items == []
    assert brief.yields.rows
    assert brief.markets.rows
    html = render_brief_html(brief)
    assert "Today's top stories could not be loaded." in html
    assert "WALCL - WTREGEN - RRPONTSYD" in html


def test_dashboard_build_succeeds_when_news_feeds_fail(mocked_upstreams, tmp_path: Path) -> None:
    mocked_upstreams.get(url__regex=NEWS_FEED_RE).mock(return_value=Response(500, text="down"))
    site = tmp_path / "site"
    result = runner.invoke(app, ["dashboard", "--output", str(site)])
    assert result.exit_code == 0, result.output
    html = (site / "index.html").read_text(encoding="utf-8")
    assert 'data-i18n="section.news"' in html
    assert "Today's top stories could not be loaded." in html
    assert (site / "brief.json").exists()


def test_mocked_dashboard_includes_three_news_items(mocked_upstreams, tmp_path: Path) -> None:
    site = tmp_path / "site"
    result = runner.invoke(app, ["dashboard", "--output", str(site)])
    assert result.exit_code == 0, result.output
    html = (site / "index.html").read_text(encoding="utf-8")
    assert html.count('class="news-item"') == 3
    assert "Chip stocks fall after House passes bill tightening AI export controls" in html
    assert "Dollar steadies ahead of this week" in html
    assert "US inflation data" in html
    assert "Several tankers hit off Iraq and UAE in latest Gulf escalation" in html
    assert "unused perks" not in html


def test_news_feeds_are_public_and_keyless() -> None:
    assert NEWS_FEEDS
    for _name, url in NEWS_FEEDS:
        assert url.startswith("https://")
        assert "api_key" not in url.lower()
        assert "apikey" not in url.lower()


def test_parse_rss_rejects_broken_xml() -> None:
    assert parse_rss("<rss><channel>", "Broken") == []
