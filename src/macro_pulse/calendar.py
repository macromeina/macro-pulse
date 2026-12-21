"""Load upcoming macro releases and verified earnings dates."""

from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta
from importlib.resources import files
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

from macro_pulse.calendar_parse import (
    events_from_bundled_payload,
    parse_bea_schedule_html,
    parse_bls_ics,
    parse_bls_schedule_html,
    parse_census_retail_html,
    parse_earnings_csv,
    parse_fomc_html,
    parse_fomc_json,
)
from macro_pulse.constants import (
    BEA_SCHEDULE_NEXT_URL,
    BEA_SCHEDULE_URL,
    BLS_ICS_URL,
    BLS_SCHEDULE_YEAR_URL,
    CALENDAR_SERIES,
    CENSUS_CALENDAR_URL,
    CENSUS_RETAIL_URL,
    DEFAULT_CALENDAR_DAYS,
    DEFAULT_TZ,
    FOMC_CALENDAR_JSON_URL,
    FOMC_CALENDAR_URL,
    USER_AGENT,
)
from macro_pulse.fred import fetch_fred_series, latest_observation, observation_n_back
from macro_pulse.http import FetchError
from macro_pulse.i18n import t
from macro_pulse.models import CalendarEvent, CalendarSnapshot, WarningItem

LIVE_SOURCE_EVENT_NAMES = {
    "BLS": "BLS",
    "FOMC": "Federal Reserve",
    "BEA": "BEA",
    "Census": "Census",
}

ET = ZoneInfo("America/New_York")


def resolve_timezone(tz_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Unknown timezone: {tz_name}") from exc
BROWSER_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def _load_package_json(name: str) -> dict:
    payload = files("macro_pulse.data").joinpath(name).read_text(encoding="utf-8")
    data = json.loads(payload)
    if not isinstance(data, dict):
        raise ValueError(f"Bundled schedule {name} was not an object")
    return data


def load_bundled_macro_events() -> tuple[list[CalendarEvent], str | None]:
    payload = _load_package_json("macro_schedule_2026_2027.json")
    return events_from_bundled_payload(payload), payload.get("as_of")


def load_bundled_earnings_events() -> tuple[list[CalendarEvent], str | None]:
    payload = _load_package_json("earnings_schedule.json")
    return events_from_bundled_payload(payload), payload.get("as_of")


def resolve_window(
    *,
    days: int = DEFAULT_CALENDAR_DAYS,
    start: date | None = None,
    end: date | None = None,
    today: date | None = None,
) -> tuple[date, date]:
    if days < 1:
        raise ValueError("days must be at least 1")
    anchor = today or datetime.now(ET).date()
    if start is None and end is None:
        return anchor, anchor + timedelta(days=days - 1)
    window_start = start or anchor
    window_end = end or (window_start + timedelta(days=days - 1))
    if window_end < window_start:
        raise ValueError("end date must be on or after start date")
    return window_start, window_end


def event_datetime_et(event: CalendarEvent) -> datetime:
    clock = event.time or "00:00"
    hour, minute = (int(part) for part in clock.split(":"))
    tz = ZoneInfo(event.timezone or "America/New_York")
    return datetime.combine(event.date, time(hour, minute), tzinfo=tz).astimezone(ET)


def localize_event(event: CalendarEvent, tz_name: str) -> CalendarEvent:
    tz = resolve_timezone(tz_name)
    if event.time:
        local = event_datetime_et(event).astimezone(tz)
        display_date = local.date()
        display_time = local.strftime("%H:%M")
        label = "ET" if tz_name == DEFAULT_TZ else (local.tzname() or tz_name)
    else:
        display_date = event.date
        display_time = None
        label = "ET" if tz_name == DEFAULT_TZ else tz_name
    return event.model_copy(
        update={
            "display_date": display_date,
            "display_time": display_time,
            "display_timezone": label or tz_name,
        }
    )


def filter_events(
    events: list[CalendarEvent], start: date, end: date
) -> list[CalendarEvent]:
    selected = [item for item in events if start <= item.date <= end]
    selected.sort(key=lambda item: (item.date, item.time or "99:99", item.kind, item.id))
    return selected


def merge_events(*groups: list[CalendarEvent]) -> list[CalendarEvent]:
    merged: dict[tuple[str, str, str | None], CalendarEvent] = {}
    for group in groups:
        for event in group:
            key = (event.kind, event.date.isoformat(), event.symbol or "")
            merged[key] = event
    return list(merged.values())


async def _fetch_once(
    client: httpx.AsyncClient,
    url: str,
    *,
    as_json: bool = False,
) -> str | dict:
    """Calendar pages often 403 scripted clients; fail fast and use the bundled fallback."""
    try:
        response = await client.get(url, headers=BROWSER_HEADERS)
        response.raise_for_status()
    except (httpx.HTTPError, httpx.TimeoutException) as exc:
        raise FetchError(f"GET {url} failed: {type(exc).__name__}: {exc}") from exc
    if as_json:
        try:
            payload = response.json()
        except ValueError as exc:
            raise FetchError(f"GET {url} failed: invalid JSON") from exc
        if not isinstance(payload, dict):
            raise FetchError(f"GET {url} failed: JSON was not an object")
        return payload
    return response.text


async def _fetch_html(client: httpx.AsyncClient, url: str) -> str:
    payload = await _fetch_once(client, url)
    if not isinstance(payload, str):
        raise FetchError(f"GET {url} failed: expected HTML text")
    return payload


async def fetch_live_macro_events(
    client: httpx.AsyncClient,
    *,
    years: tuple[int, ...] = (2026, 2027),
) -> tuple[list[CalendarEvent], list[str], list[str]]:
    events: list[CalendarEvent] = []
    failed_sources: list[str] = []
    sources: list[str] = []

    bls_events: list[CalendarEvent] = []
    try:
        ics = await _fetch_html(client, BLS_ICS_URL)
        bls_events = parse_bls_ics(ics)
        sources.append(BLS_ICS_URL)
    except (FetchError, ValueError):
        for year in years:
            url = BLS_SCHEDULE_YEAR_URL.format(year=year)
            try:
                html = await _fetch_html(client, url)
                bls_events.extend(parse_bls_schedule_html(html, source_url=url))
                sources.append(url)
            except (FetchError, ValueError):
                continue
        if not bls_events:
            failed_sources.append("BLS")
    events.extend(bls_events)

    try:
        payload = await _fetch_once(client, FOMC_CALENDAR_JSON_URL, as_json=True)
        if not isinstance(payload, dict):
            raise ValueError("Fed calendar JSON was not an object")
        events.extend(parse_fomc_json(payload))
        sources.append(FOMC_CALENDAR_JSON_URL)
    except (FetchError, ValueError):
        try:
            html = await _fetch_html(client, FOMC_CALENDAR_URL)
            events.extend(parse_fomc_html(html))
            sources.append(FOMC_CALENDAR_URL)
        except (FetchError, ValueError):
            failed_sources.append("FOMC")

    bea_ok = False
    for url in (BEA_SCHEDULE_URL, BEA_SCHEDULE_NEXT_URL):
        try:
            html = await _fetch_html(client, url)
            events.extend(parse_bea_schedule_html(html, source_url=url))
            sources.append(url)
            bea_ok = True
        except (FetchError, ValueError):
            continue
    if not bea_ok:
        failed_sources.append("BEA")

    census_ok = False
    for url in (CENSUS_RETAIL_URL, CENSUS_CALENDAR_URL):
        try:
            html = await _fetch_html(client, url)
            events.extend(parse_census_retail_html(html, source_url=url))
            sources.append(url)
            census_ok = True
            break
        except (FetchError, ValueError):
            continue
    if not census_ok:
        failed_sources.append("Census")

    return events, failed_sources, sources


def calendar_warning(source: str, i18n_key: str) -> WarningItem:
    template = t("en", i18n_key)
    message = t("en", i18n_key, source=source) if "{source}" in template else template
    return WarningItem(source=source, message=message, i18n_key=i18n_key)


def source_dates_available(
    events: list[CalendarEvent],
    live_source: str,
    start: date,
    end: date,
) -> bool:
    event_source = LIVE_SOURCE_EVENT_NAMES.get(live_source, live_source)
    years_needed = set(range(start.year, end.year + 1))
    years_have = {item.date.year for item in events if item.source == event_source}
    return bool(years_have) and years_needed <= years_have


def resolve_live_source_warnings(
    failed_sources: list[str],
    combined_events: list[CalendarEvent],
    start: date,
    end: date,
) -> tuple[list[WarningItem], list[str]]:
    warnings: list[WarningItem] = []
    recovered: list[str] = []
    for source in failed_sources:
        if source_dates_available(combined_events, source, start, end):
            recovered.append(source)
            continue
        warnings.append(calendar_warning(source, "warning.calendar.missing"))
    return warnings, recovered


def _format_series_value(kind: str, value: float) -> str:
    if kind in {"NFP"}:
        return f"{value:,.0f}"
    if kind == "CLAIMS":
        return f"{value:,.0f}"
    if kind in {"CPI", "PPI", "PCE", "GDP"}:
        return f"{value:,.3f}"
    if kind == "RETAIL":
        return f"{value:,.0f}"
    return f"{value:,.2f}"


async def attach_fred_prints(
    client: httpx.AsyncClient,
    events: list[CalendarEvent],
    *,
    now: datetime,
) -> tuple[list[CalendarEvent], list[WarningItem]]:
    warnings: list[WarningItem] = []
    cache: dict[str, list] = {}
    updated: list[CalendarEvent] = []
    for event in events:
        series_id = CALENDAR_SERIES.get(event.kind)
        previous = event.previous
        actual = event.actual
        if series_id:
            if series_id not in cache:
                try:
                    cache[series_id] = await fetch_fred_series(client, series_id)
                except (FetchError, ValueError):
                    cache[series_id] = []
                    warnings.append(
                        WarningItem(
                            source=f"FRED:{series_id}",
                            message=t("en", "warning.calendar.prints"),
                            i18n_key="warning.calendar.prints",
                        )
                    )
            observations = cache[series_id]
            latest = latest_observation(observations)
            prior = observation_n_back(observations, 1)
            event_dt = event_datetime_et(event)
            released = now >= event_dt
            if released and latest is not None:
                actual = _format_series_value(event.kind, latest.value)
                if prior is not None:
                    previous = _format_series_value(event.kind, prior.value)
            elif latest is not None:
                previous = _format_series_value(event.kind, latest.value)
        updated.append(
            event.model_copy(
                update={
                    "previous": previous or "—",
                    "consensus": "—",
                    "actual": actual or "—",
                }
            )
        )
    return updated, warnings


def load_earnings_csv(path: Path) -> list[CalendarEvent]:
    text = path.read_text(encoding="utf-8")
    return parse_earnings_csv(text, source_url=str(path))


async def load_calendar(
    client: httpx.AsyncClient | None = None,
    *,
    tz_name: str = DEFAULT_TZ,
    days: int = DEFAULT_CALENDAR_DAYS,
    start: date | None = None,
    end: date | None = None,
    earnings_csv: Path | None = None,
    now: datetime | None = None,
    include_live: bool = True,
    include_prints: bool = True,
) -> CalendarSnapshot:
    tz = resolve_timezone(tz_name)
    generated = now or datetime.now(tz)
    today = generated.astimezone(ET).date()
    window_start, window_end = resolve_window(days=days, start=start, end=end, today=today)

    bundled_macro, schedule_as_of = load_bundled_macro_events()
    bundled_earnings, earnings_as_of = load_bundled_earnings_events()
    warnings: list[WarningItem] = []
    sources = [
        "bundled:macro_schedule_2026_2027.json",
        "bundled:earnings_schedule.json",
    ]
    live_events: list[CalendarEvent] = []
    failed_sources: list[str] = []
    recovered_sources: list[str] = []
    fallback_used = True

    owns_client = client is None
    http = client
    if include_live and http is None:
        from macro_pulse.http import build_async_client

        http = build_async_client()
    try:
        if include_live and http is not None:
            live_events, failed_sources, live_sources = await fetch_live_macro_events(http)
            sources.extend(live_sources)
            fallback_used = bool(failed_sources) or not live_events
        earnings = list(bundled_earnings)
        if earnings_csv is not None:
            try:
                earnings = merge_events(earnings, load_earnings_csv(earnings_csv))
                sources.append(str(earnings_csv))
            except (OSError, ValueError):
                warnings.append(calendar_warning("earnings-csv", "warning.earnings_csv"))

        combined = merge_events(bundled_macro, live_events, earnings)
        if failed_sources:
            live_warnings, recovered_sources = resolve_live_source_warnings(
                failed_sources, combined, window_start, window_end
            )
            warnings.extend(live_warnings)
            fallback_used = True
        windowed = filter_events(combined, window_start, window_end)
        if include_prints and http is not None:
            windowed, print_warnings = await attach_fred_prints(
                http, windowed, now=generated.astimezone(ET)
            )
            warnings.extend(print_warnings)
        else:
            windowed = [
                item.model_copy(update={"previous": "—", "consensus": "—", "actual": "—"})
                for item in windowed
            ]
        localized = [localize_event(item, tz_name) for item in windowed]
        return CalendarSnapshot(
            generated_at=generated,
            timezone=tz_name,
            start=window_start,
            end=window_end,
            events=localized,
            sources=sources,
            fallback_used=fallback_used,
            recovered_sources=recovered_sources,
            earnings_as_of=earnings_as_of,
            schedule_as_of=schedule_as_of,
            warnings=warnings,
        )
    finally:
        if owns_client and http is not None:
            await http.aclose()
