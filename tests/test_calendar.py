"""Calendar parsing, timezone conversion, fallbacks, and CLI output."""

from __future__ import annotations

import asyncio
import json
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
from typer.testing import CliRunner

from macro_pulse.calendar import (
    filter_events,
    load_bundled_earnings_events,
    load_bundled_macro_events,
    load_calendar,
    localize_event,
    resolve_window,
)
from macro_pulse.calendar_parse import (
    parse_bea_schedule_html,
    parse_bls_ics,
    parse_bls_schedule_html,
    parse_census_retail_html,
    parse_earnings_csv,
    parse_fomc_html,
)
from macro_pulse.cli import app
from macro_pulse.http import build_async_client
from macro_pulse.models import CalendarEvent

runner = CliRunner()
FIXTURES = Path(__file__).parent / "fixtures"


def _read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_parse_bls_html_and_ics_extract_cpi_ppi_nfp() -> None:
    html_events = parse_bls_schedule_html(_read("bls_2026_sample.html"))
    ics_events = parse_bls_ics(_read("bls_sample.ics"))
    assert {(item.kind, item.date.isoformat(), item.time) for item in html_events} == {
        ("NFP", "2026-12-04", "08:30"),
        ("CPI", "2026-12-10", "08:30"),
        ("PPI", "2026-12-15", "08:30"),
    }
    assert {(item.kind, item.date.isoformat()) for item in ics_events} == {
        ("NFP", "2026-12-04"),
        ("CPI", "2026-12-10"),
        ("PPI", "2026-12-15"),
    }
    assert all(item.source_url.startswith("https://www.bls.gov/") for item in html_events)


def test_parse_fomc_bea_and_census_fixtures() -> None:
    fomc = parse_fomc_html(_read("fomc_sample.html"))
    assert any(item.date.isoformat() == "2026-12-09" and item.time == "14:00" for item in fomc)
    assert any("strategy meeting" in item.title for item in fomc)
    assert all("February 18" not in item.title for item in fomc)

    bea = parse_bea_schedule_html(_read("bea_sample.html"))
    assert {item.kind for item in bea} == {"GDP", "PCE"}
    assert all(item.date.isoformat() == "2026-12-23" for item in bea)

    census = parse_census_retail_html(_read("census_sample.html"))
    assert [item.date.isoformat() for item in census] == ["2026-12-16", "2027-01-15"]


def test_earnings_csv_converts_tokyo_time_to_et() -> None:
    events = parse_earnings_csv(_read("earnings_sample.csv"))
    softbank = next(item for item in events if item.symbol == "9984.T")
    # 15:00 JST on 2026-12-23 is 01:00 ET the same calendar day.
    assert softbank.date.isoformat() == "2026-12-23"
    assert softbank.time == "01:00"
    jnj = next(item for item in events if item.symbol == "JNJ")
    assert jnj.time == "08:30"


def test_localize_event_converts_et_to_requested_timezone() -> None:
    event = CalendarEvent(
        id="cpi-2026-12-10",
        kind="CPI",
        title="CPI",
        date=date(2026, 12, 10),
        time="08:30",
        source="BLS",
        source_url="https://www.bls.gov/schedule/2026/",
    )
    localized = localize_event(event, "Asia/Tokyo")
    assert localized.display_time == "22:30"
    assert localized.display_timezone in {"JST", "Japan Standard Time"}
    et = localize_event(event, "America/New_York")
    assert et.display_time == "08:30"
    assert et.display_timezone == "ET"


def test_bundled_schedule_contains_verified_december_2026_events() -> None:
    events, as_of = load_bundled_macro_events()
    earnings, earnings_as_of = load_bundled_earnings_events()
    assert as_of == "2026-12-20"
    assert earnings_as_of == "2026-12-20"
    by_id = {item.id: item for item in events}
    assert by_id["cpi-2026-12-10"].source_url == "https://www.bls.gov/schedule/2026/"
    assert by_id["nfp-2027-01-08"].source == "BLS"
    assert by_id["fomc-2026-12-09"].time == "14:00"
    assert by_id["claims-2026-12-23"].source == "DOL"
    assert by_id["gdp-2026-12-23-q3-2026-third"].kind == "GDP"
    assert any(item.symbol == "JNJ" and item.date.isoformat() == "2027-01-26" for item in earnings)
    # Unconfirmed vendor estimates must not be bundled.
    assert all(item.symbol == "JNJ" for item in earnings)


def test_resolve_window_and_filter() -> None:
    start, end = resolve_window(days=7, today=date(2026, 12, 20))
    assert start == date(2026, 12, 20)
    assert end == date(2026, 12, 26)
    events, _ = load_bundled_macro_events()
    windowed = filter_events(events, start, end)
    kinds = {item.kind for item in windowed}
    assert {"CLAIMS", "GDP", "PCE"} <= kinds


def test_load_calendar_falls_back_when_live_sources_fail(mocked_upstreams) -> None:
    async def _load():
        async with build_async_client() as client:
            return await load_calendar(
                client,
                tz_name="America/New_York",
                days=7,
                now=datetime(2026, 12, 20, 9, 0, tzinfo=ZoneInfo("America/New_York")),
            )

    snapshot = asyncio.run(_load())
    assert snapshot.fallback_used is True
    assert snapshot.events
    assert any(item.kind == "GDP" for item in snapshot.events)
    assert all(item.consensus == "—" for item in snapshot.events)
    assert any(warning.source == "calendar" for warning in snapshot.warnings)
    gdp = next(item for item in snapshot.events if item.kind == "GDP")
    assert gdp.previous not in {None, ""}
    assert gdp.source_url.startswith("https://www.bea.gov/")


def test_load_calendar_uses_live_fomc_html_when_available(mocked_upstreams) -> None:
    mocked_upstreams.get("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm").mock(
        return_value=httpx.Response(200, text=_read("fomc_sample.html"))
    )

    async def _load():
        async with build_async_client() as client:
            return await load_calendar(
                client,
                tz_name="America/New_York",
                start=date(2026, 12, 9),
                end=date(2026, 12, 9),
                now=datetime(2026, 12, 9, 9, 0, tzinfo=ZoneInfo("America/New_York")),
                include_prints=False,
            )

    snapshot = asyncio.run(_load())
    assert any(
        item.kind == "FOMC" and item.date.isoformat() == "2026-12-09" for item in snapshot.events
    )
    assert "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm" in snapshot.sources


def test_cli_calendar_formats_and_window(mocked_upstreams) -> None:
    table = runner.invoke(
        app,
        ["calendar", "--format", "table", "--from", "2026-12-20", "--to", "2026-12-26"],
    )
    assert table.exit_code == 0, table.output
    assert "Upcoming Macro & Earnings Calendar" in table.output

    markdown = runner.invoke(
        app,
        ["calendar", "--format", "markdown", "--from", "2026-12-20", "--to", "2026-12-26"],
    )
    assert markdown.exit_code == 0, markdown.output
    assert "## Upcoming this week" in markdown.output
    assert "GDP" in markdown.output
    assert "—" in markdown.output

    payload = runner.invoke(app, ["calendar", "--format", "json", "--days", "14"])
    data = json.loads(payload.output)
    assert data["timezone"] == "America/New_York"
    assert data["events"]
    assert all(item["consensus"] == "—" for item in data["events"])


def test_cli_calendar_zh_markdown_and_csv(mocked_upstreams, tmp_path: Path) -> None:
    csv_path = tmp_path / "earnings.csv"
    csv_path.write_text(_read("earnings_sample.csv"), encoding="utf-8")
    result = runner.invoke(
        app,
        [
            "calendar",
            "--format",
            "markdown",
            "--lang",
            "zh",
            "--from",
            "2026-12-23",
            "--to",
            "2026-12-23",
            "--earnings-csv",
            str(csv_path),
        ],
    )
    assert result.exit_code == 0, result.output
    assert "## 本周关注" in result.output
    assert "前值" in result.output
    assert "预期" in result.output
    assert "SoftBank" in result.output
    assert "财报" in result.output


def test_cli_brief_includes_upcoming_calendar(mocked_upstreams) -> None:
    markdown = runner.invoke(app, ["brief", "--format", "markdown"])
    assert markdown.exit_code == 0, markdown.output
    assert "## Upcoming this week" in markdown.output

    payload = runner.invoke(app, ["brief", "--format", "json"])
    data = json.loads(payload.output)
    assert "calendar" in data
    assert data["calendar"]["timezone"] == "America/New_York"


def test_invalid_calendar_dates() -> None:
    result = runner.invoke(app, ["calendar", "--from", "12/20/2026"])
    assert result.exit_code != 0
