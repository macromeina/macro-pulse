"""Parsers for official public macro calendars and optional earnings CSV files."""

from __future__ import annotations

import csv
import io
import re
from datetime import date, datetime, time
from html import unescape
from typing import Any
from zoneinfo import ZoneInfo

from macro_pulse.constants import (
    BEA_SCHEDULE_URL,
    BLS_ICS_URL,
    BLS_SCHEDULE_URL,
    CENSUS_CALENDAR_URL,
    FOMC_CALENDAR_URL,
)
from macro_pulse.models import CalendarEvent

ET = ZoneInfo("America/New_York")
MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "sept": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}

BLS_KIND_PATTERNS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    ("CPI", "CPI", re.compile(r"Consumer Price Index", re.I)),
    ("PPI", "PPI", re.compile(r"Producer Price Index", re.I)),
    ("NFP", "Employment Situation", re.compile(r"Employment Situation", re.I)),
)


def _strip_tags(html: str) -> str:
    text = re.sub(r"(?is)<script.*?>.*?</script>", " ", html)
    text = re.sub(r"(?is)<style.*?>.*?</style>", " ", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    return unescape(re.sub(r"\s+", " ", text)).strip()


def parse_clock(raw: str | None) -> str | None:
    if not raw:
        return None
    text = raw.strip().upper().replace(".", "")
    match = re.search(r"(\d{1,2}):(\d{2})\s*(AM|PM)?", text)
    if not match:
        return None
    hour = int(match.group(1))
    minute = int(match.group(2))
    ampm = match.group(3)
    if ampm == "PM" and hour != 12:
        hour += 12
    if ampm == "AM" and hour == 12:
        hour = 0
    return f"{hour:02d}:{minute:02d}"


def parse_iso_date(raw: str) -> date:
    return datetime.strptime(raw.strip()[:10], "%Y-%m-%d").date()


def _event(
    *,
    event_id: str,
    kind: str,
    title: str,
    day: date,
    clock: str | None,
    source: str,
    source_url: str,
    period: str | None = None,
    category: str = "macro",
    symbol: str | None = None,
    notes: str | None = None,
    timezone_name: str = "America/New_York",
) -> CalendarEvent:
    return CalendarEvent(
        id=event_id,
        kind=kind,
        title=title,
        period=period,
        date=day,
        time=clock,
        timezone=timezone_name,
        source=source,
        source_url=source_url,
        category=category,
        symbol=symbol,
        notes=notes,
    )


def parse_bls_schedule_html(
    html: str, *, source_url: str = BLS_SCHEDULE_URL
) -> list[CalendarEvent]:
    """Parse a BLS yearly or monthly selected-releases page."""
    if not html or "<" not in html:
        raise ValueError("BLS schedule response was empty or not HTML")
    events: list[CalendarEvent] = []
    seen: set[str] = set()
    # Year pages use rows like: Friday, December 04, 2026 | 08:30 AM | Employment Situation ...
    row_re = re.compile(
        r"(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday),\s+"
        r"([A-Za-z]+)\s+(\d{1,2}),\s+(\d{4})"
        r".{0,80}?(08:30 AM|10:00 AM)?"
        r".{0,40}?(Consumer Price Index|Producer Price Index|Employment Situation)"
        r"(?:\s+for\s+([^|<]+))?",
        re.I | re.S,
    )
    for match in row_re.finditer(html):
        month = MONTHS.get(match.group(2).lower())
        if not month:
            continue
        day = date(int(match.group(4)), month, int(match.group(3)))
        clock = parse_clock(match.group(5) or "08:30 AM")
        label = match.group(6)
        period = (match.group(7) or "").strip(" .")
        kind = "CPI"
        title_prefix = "CPI"
        for candidate, prefix, pattern in BLS_KIND_PATTERNS:
            if pattern.search(label):
                kind = candidate
                title_prefix = prefix if candidate != "NFP" else "Employment Situation"
                break
        event_id = f"{kind.lower()}-{day.isoformat()}"
        if event_id in seen:
            continue
        seen.add(event_id)
        title = f"{title_prefix} ({period})" if period else title_prefix
        events.append(
            _event(
                event_id=event_id,
                kind=kind,
                title=title,
                day=day,
                clock=clock,
                source="BLS",
                source_url=source_url,
                period=period or None,
            )
        )
    if not events:
        # Month grid pages omit the weekday+year on each cell; fall back to stripped text.
        text = _strip_tags(html)
        year_match = re.search(r"(January|February|March|April|May|June|July|August|"
                               r"September|October|November|December)\s+(\d{4})", text)
        year = int(year_match.group(2)) if year_match else None
        month = MONTHS.get(year_match.group(1).lower()) if year_match else None
        if year and month:
            cell_re = re.compile(
                r"\b(\d{1,2})\b.{0,40}?(08:30 AM).{0,20}?"
                r"(Consumer Price Index|Producer Price Index|Employment Situation)"
                r"(?:\s+([A-Za-z]+\s+\d{4}))?",
                re.I,
            )
            for match in cell_re.finditer(text):
                day = date(year, month, int(match.group(1)))
                label = match.group(3)
                period = (match.group(4) or "").strip()
                kind = "CPI"
                title_prefix = "CPI"
                for candidate, prefix, pattern in BLS_KIND_PATTERNS:
                    if pattern.search(label):
                        kind = candidate
                        title_prefix = prefix if candidate != "NFP" else "Employment Situation"
                        break
                event_id = f"{kind.lower()}-{day.isoformat()}"
                if event_id in seen:
                    continue
                seen.add(event_id)
                title = f"{title_prefix} ({period})" if period else title_prefix
                events.append(
                    _event(
                        event_id=event_id,
                        kind=kind,
                        title=title,
                        day=day,
                        clock="08:30",
                        source="BLS",
                        source_url=source_url,
                        period=period or None,
                    )
                )
    if not events:
        raise ValueError("BLS schedule HTML did not contain CPI, PPI, or Employment Situation rows")
    events.sort(key=lambda item: (item.date, item.time or "", item.kind))
    return events


def parse_bls_ics(text: str, *, source_url: str = BLS_ICS_URL) -> list[CalendarEvent]:
    if "BEGIN:VCALENDAR" not in text:
        raise ValueError("BLS ICS payload was not a calendar")
    events: list[CalendarEvent] = []
    blocks = re.split(r"BEGIN:VEVENT", text)[1:]
    for block in blocks:
        summary_match = re.search(r"SUMMARY:(.+)", block)
        start_match = re.search(r"DTSTART(?:;[^:]*)?:(\d{8})(?:T(\d{6}))?", block)
        if not summary_match or not start_match:
            continue
        summary = summary_match.group(1).strip()
        kind = None
        title_prefix = None
        for candidate, prefix, pattern in BLS_KIND_PATTERNS:
            if pattern.search(summary):
                kind = candidate
                title_prefix = prefix if candidate != "NFP" else "Employment Situation"
                break
        if kind is None:
            continue
        raw_day = start_match.group(1)
        day = date(int(raw_day[:4]), int(raw_day[4:6]), int(raw_day[6:8]))
        clock = None
        if start_match.group(2):
            clock = f"{start_match.group(2)[:2]}:{start_match.group(2)[2:4]}"
        period_match = re.search(r"for ([A-Za-z]+ \d{4})", summary)
        period = period_match.group(1) if period_match else None
        title = f"{title_prefix} ({period})" if period else (title_prefix or summary)
        events.append(
            _event(
                event_id=f"{kind.lower()}-{day.isoformat()}",
                kind=kind,
                title=title,
                day=day,
                clock=clock or "08:30",
                source="BLS",
                source_url=source_url,
                period=period,
            )
        )
    if not events:
        raise ValueError("BLS ICS calendar had no CPI, PPI, or Employment Situation events")
    events.sort(key=lambda item: (item.date, item.time or "", item.kind))
    return events


def parse_fomc_html(html: str, *, source_url: str = FOMC_CALENDAR_URL) -> list[CalendarEvent]:
    if "FOMC" not in html and "Federal Open Market Committee" not in html:
        raise ValueError("FOMC calendar HTML was not recognized")
    events: list[CalendarEvent] = []
    year_blocks = re.split(r"(\d{4}) FOMC Meetings", html)
    # split keeps delimiters: [pre, year, body, year, body, ...]
    pairs: list[tuple[int, str]] = []
    for index in range(1, len(year_blocks), 2):
        pairs.append((int(year_blocks[index]), year_blocks[index + 1]))
    if not pairs:
        raise ValueError("FOMC calendar HTML had no yearly meeting sections")

    month_re = re.compile(
        r"(January|February|March|April|May|June|July|August|September|October|"
        r"November|December|Jan/Feb|Apr/May|Oct/Nov)\s+"
        r"(\d{1,2})-(\d{1,2})(\*)?",
        re.I,
    )
    for year, body in pairs:
        if year < 2026:
            continue
        # Drop minutes lines and the following-year note so they are not treated as meetings.
        cleaned = re.sub(r"Released\s+[A-Za-z]+\s+\d{1,2},\s+\d{4}", " ", body)
        cleaned = re.sub(
            r"A two-day meeting is scheduled for [^.]+\.",
            " ",
            cleaned,
            flags=re.I,
        )
        text = _strip_tags(cleaned)
        matches = list(month_re.finditer(text))
        for index, match in enumerate(matches):
            month_token = match.group(1)
            start_day = int(match.group(2))
            end_day = int(match.group(3))
            month_name = month_token.split("/")[-1]
            month = MONTHS.get(month_name.lower())
            if not month:
                continue
            try:
                day = date(year, month, end_day)
            except ValueError:
                continue
            next_start = matches[index + 1].start() if index + 1 < len(matches) else len(text)
            window = text[match.end() : next_start]
            is_strategy = "Monetary Policy Strategy Meeting" in window
            sep = bool(match.group(4))
            meeting = f"{month_name} {start_day}-{end_day}"
            if is_strategy:
                events.append(
                    _event(
                        event_id=f"fomc-strategy-{day.isoformat()}",
                        kind="FOMC",
                        title=f"FOMC monetary policy strategy meeting ({meeting})",
                        day=day,
                        clock=None,
                        source="Federal Reserve",
                        source_url=source_url,
                        period=meeting,
                        notes="Listed as a strategy meeting, not a scheduled rate decision.",
                    )
                )
                continue
            title = f"FOMC decision ({meeting})" + (" + SEP" if sep else "")
            events.append(
                _event(
                    event_id=f"fomc-{day.isoformat()}",
                    kind="FOMC",
                    title=title,
                    day=day,
                    clock="14:00",
                    source="Federal Reserve",
                    source_url=source_url,
                    period=meeting,
                    notes="Policy statement at 2:00 p.m. ET on the second day of the meeting.",
                )
            )
    # Deduplicate by id, keep first.
    unique: dict[str, CalendarEvent] = {}
    for item in events:
        unique.setdefault(item.id, item)
    parsed = list(unique.values())
    if not parsed:
        raise ValueError("FOMC calendar HTML had no 2026-2027 meetings")
    parsed.sort(key=lambda item: (item.date, item.time or "", item.id))
    return parsed


def parse_fomc_json(
    payload: dict[str, Any], *, source_url: str = FOMC_CALENDAR_URL
) -> list[CalendarEvent]:
    events_raw = payload.get("events")
    if not isinstance(events_raw, list):
        raise ValueError("Fed calendar JSON had no events list")
    events: list[CalendarEvent] = []
    for item in events_raw:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "")
        if title.strip() != "FOMC Meeting":
            continue
        month = str(item.get("month") or "")
        days = str(item.get("days") or "")
        if not re.fullmatch(r"\d{4}-\d{2}", month) or not days.isdigit():
            continue
        year, month_num = (int(part) for part in month.split("-"))
        day = date(year, month_num, int(days))
        description = _strip_tags(str(item.get("description") or ""))
        clock = parse_clock(str(item.get("time") or "2:00 p.m.")) or "14:00"
        events.append(
            _event(
                event_id=f"fomc-{day.isoformat()}",
                kind="FOMC",
                title=f"FOMC decision ({description or day.isoformat()})",
                day=day,
                clock=clock,
                source="Federal Reserve",
                source_url=source_url,
                period=description or None,
                notes="Policy statement time from the Federal Reserve calendar JSON.",
            )
        )
    if not events:
        raise ValueError("Fed calendar JSON had no FOMC Meeting events")
    events.sort(key=lambda item: item.date)
    return events


def parse_bea_schedule_html(
    html: str, *, source_url: str = BEA_SCHEDULE_URL
) -> list[CalendarEvent]:
    if "Release Schedule" not in html and "Personal Income and Outlays" not in html:
        raise ValueError("BEA schedule HTML was not recognized")
    text = _strip_tags(html)
    year_match = re.search(r"Year\s+(20\d{2})", text)
    default_year = int(year_match.group(1)) if year_match else None
    events: list[CalendarEvent] = []
    pattern = re.compile(
        r"(January|February|March|April|May|June|July|August|September|October|"
        r"November|December)\s+(\d{1,2})\s+"
        r"(\d{1,2}:\d{2}\s*[AP]M)\s+"
        r"(?:N\s*ews\s+)?"
        r"((?:GDP|Gross Domestic Product|Personal Income and Outlays).*?)"
        r"(?=(?:January|February|March|April|May|June|July|August|September|"
        r"October|November|December)\s+\d{1,2}\s+\d{1,2}:\d{2}|Additional Formats|$)",
        re.I,
    )
    seen: set[str] = set()
    for match in pattern.finditer(text):
        month = MONTHS[match.group(1).lower()]
        day_num = int(match.group(2))
        clock = parse_clock(match.group(3))
        title = re.sub(r"\s+", " ", match.group(4)).strip(" |")
        title = re.sub(r"\s+View$", "", title).strip()
        title = title.split(" Quick Links")[0].strip()
        lowered = title.lower()
        if "by state" in lowered or "by county" in lowered:
            continue
        year = default_year
        year_in_title = re.search(r"(20\d{2})", title)
        # Prefer the schedule year heading; titles also contain the data year.
        if year is None and year_in_title:
            year = int(year_in_title.group(1))
        if year is None:
            continue
        try:
            day = date(year, month, day_num)
        except ValueError:
            continue
        if title.lower().startswith("personal income"):
            kind = "PCE"
        elif "gdp" in title.lower() or title.lower().startswith("gross domestic"):
            kind = "GDP"
        else:
            continue
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower())[:40]
        event_id = f"{kind.lower()}-{day.isoformat()}-{slug}"
        if event_id in seen:
            continue
        seen.add(event_id)
        period_match = re.search(
            r"((?:January|February|March|April|May|June|July|August|September|"
            r"October|November|December)(?: and (?:January|February|March|April|"
            r"May|June|July|August|September|October|November|December))? \d{4}"
            r"|(?:[1-4](?:st|nd|rd|th) Quarter(?: and Year)? \d{4})"
            r"|Q[1-4] \d{4})",
            title,
        )
        events.append(
            _event(
                event_id=event_id,
                kind=kind,
                title=title,
                day=day,
                clock=clock,
                source="BEA",
                source_url=source_url,
                period=period_match.group(1) if period_match else None,
            )
        )
    if not events:
        raise ValueError("BEA schedule HTML had no GDP or Personal Income rows")
    events.sort(key=lambda item: (item.date, item.time or "", item.kind))
    return events


def parse_census_retail_html(
    html: str, *, source_url: str = CENSUS_CALENDAR_URL
) -> list[CalendarEvent]:
    if "Advance Monthly" not in html and "Retail" not in html:
        raise ValueError("Census retail schedule HTML was not recognized")
    events: list[CalendarEvent] = []
    seen: set[str] = set()
    # List-view rows: Advance Monthly Sales ... | January 15, 2027 | 8:30 AM | December 2026
    row_re = re.compile(
        r"Advance Monthly Sales for Retail and Food Services\s*\|\s*"
        r"([A-Za-z]+ \d{1,2}, \d{4})\s*\|\s*"
        r"(\d{1,2}:\d{2} [AP]M)\s*\|\s*"
        r"([^|]+)",
        re.I,
    )
    text_rows = html
    for match in row_re.finditer(_strip_tags(html).replace("  ", " ")):
        day = datetime.strptime(match.group(1), "%B %d, %Y").date()
        period = match.group(3).strip()
        event_id = f"retail-{day.isoformat()}"
        if event_id in seen:
            continue
        seen.add(event_id)
        events.append(
            _event(
                event_id=event_id,
                kind="RETAIL",
                title=f"Advance retail sales ({period})",
                day=day,
                clock=parse_clock(match.group(2)),
                source="Census",
                source_url=source_url,
                period=period,
            )
        )
    if not events:
        # Census list-view tables lose the pipe separators after tags are stripped.
        stripped_re = re.compile(
            r"Advance Monthly Sales for Retail and Food Services\s+"
            r"([A-Za-z]+ \d{1,2}, \d{4})\s+"
            r"(\d{1,2}:\d{2} [AP]M)\s+"
            r"([A-Za-z]+ \d{4})",
            re.I,
        )
        for match in stripped_re.finditer(_strip_tags(html)):
            day = datetime.strptime(match.group(1), "%B %d, %Y").date()
            period = match.group(3).strip()
            event_id = f"retail-{day.isoformat()}"
            if event_id in seen:
                continue
            seen.add(event_id)
            events.append(
                _event(
                    event_id=event_id,
                    kind="RETAIL",
                    title=f"Advance retail sales ({period})",
                    day=day,
                    clock=parse_clock(match.group(2)),
                    source="Census",
                    source_url=source_url,
                    period=period,
                )
            )
    if not events:
        # Retail trade schedule tables: Data Month | Release Date
        pair_re = re.compile(
            r"(January|February|March|April|May|June|July|August|September|"
            r"October|November|December)\s+(\d{4})\s+"
            r"(January|February|March|April|May|June|July|August|September|"
            r"October|November|December)\s+(\d{1,2}),\s+(\d{4})",
            re.I,
        )
        for match in pair_re.finditer(_strip_tags(text_rows)):
            period = f"{match.group(1)} {match.group(2)}"
            day = datetime.strptime(
                f"{match.group(3)} {match.group(4)}, {match.group(5)}",
                "%B %d, %Y",
            ).date()
            event_id = f"retail-{day.isoformat()}"
            if event_id in seen:
                continue
            seen.add(event_id)
            events.append(
                _event(
                    event_id=event_id,
                    kind="RETAIL",
                    title=f"Advance retail sales ({period})",
                    day=day,
                    clock="08:30",
                    source="Census",
                    source_url=source_url,
                    period=period,
                )
            )
    if not events:
        raise ValueError("Census HTML had no advance retail sales dates")
    events.sort(key=lambda item: item.date)
    return events


def parse_earnings_csv(text: str, *, source_url: str = "earnings-csv") -> list[CalendarEvent]:
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("Earnings CSV had no header")
    fields = {name.strip().lower(): name for name in reader.fieldnames if name}
    if "symbol" not in fields or "date" not in fields:
        raise ValueError("Earnings CSV must include symbol and date columns")
    events: list[CalendarEvent] = []
    for index, row in enumerate(reader, start=2):
        symbol = (row.get(fields["symbol"]) or "").strip()
        raw_date = (row.get(fields["date"]) or "").strip()
        if not symbol or not raw_date:
            continue
        day = parse_iso_date(raw_date)
        raw_time = (row.get(fields["time"]) or "").strip() if "time" in fields else ""
        tz_name = (
            (row.get(fields["timezone"]) or "").strip()
            if "timezone" in fields
            else "America/New_York"
        ) or "America/New_York"
        name = (row.get(fields["name"]) or "").strip() if "name" in fields else symbol
        source = (
            (row.get(fields["source"]) or "").strip() if "source" in fields else "earnings-csv"
        ) or "earnings-csv"
        clock = parse_clock(raw_time) if raw_time else None
        local_tz = ZoneInfo(tz_name)
        if clock:
            hour, minute = (int(part) for part in clock.split(":"))
            local_dt = datetime.combine(day, time(hour, minute), tzinfo=local_tz)
            et_dt = local_dt.astimezone(ET)
            day = et_dt.date()
            clock = et_dt.strftime("%H:%M")
        events.append(
            _event(
                event_id=f"earn-{symbol}-{day.isoformat()}-{index}",
                kind="EARNINGS",
                title=f"{name} earnings",
                day=day,
                clock=clock,
                source=source,
                source_url=source_url,
                category="earnings",
                symbol=symbol,
                timezone_name="America/New_York",
                notes=f"Converted from {tz_name}" if tz_name != "America/New_York" else None,
            )
        )
    if not events:
        raise ValueError("Earnings CSV had no usable rows")
    return events


def events_from_bundled_payload(payload: dict[str, Any]) -> list[CalendarEvent]:
    events: list[CalendarEvent] = []
    for item in payload.get("events", []):
        events.append(
            CalendarEvent(
                id=item["id"],
                kind=item["kind"],
                title=item["title"],
                period=item.get("period"),
                date=parse_iso_date(item["date"]),
                time=item.get("time"),
                timezone=item.get("timezone") or "America/New_York",
                source=item.get("source") or "bundled",
                source_url=item.get("source_url") or "",
                category=item.get("category") or "macro",
                symbol=item.get("symbol"),
                notes=item.get("notes"),
            )
        )
    return events
