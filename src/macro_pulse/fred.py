"""FRED CSV (default) and optional JSON API fetch/parse helpers."""

from __future__ import annotations

import csv
import io
import os
from dataclasses import dataclass
from datetime import date, datetime

import httpx

from macro_pulse.constants import (
    FRED_API_URL,
    FRED_CSV_FALLBACK_URL,
    FRED_CSV_URL,
    FRED_USER_AGENT,
)
from macro_pulse.http import FetchError, get_json, get_text


@dataclass(frozen=True)
class Observation:
    date: date
    value: float


def parse_fred_date(raw: str) -> date:
    return datetime.strptime(raw.strip(), "%Y-%m-%d").date()


def parse_fred_value(raw: str | None) -> float | None:
    """FRED marks missing observations as '.' or an empty field."""
    if raw is None:
        return None
    text = raw.strip()
    if text in {"", ".", "NA", "n/a", "NaN"}:
        return None
    return float(text)


def parse_fred_csv(text: str) -> list[Observation]:
    """Parse a FRED graph CSV payload into chronological valid observations."""
    stripped = text.lstrip()
    if not stripped or stripped.startswith("<"):
        raise ValueError("FRED CSV response was empty or HTML, not a time series")

    reader = csv.reader(io.StringIO(text))
    try:
        header = next(reader)
    except StopIteration as exc:
        raise ValueError("FRED CSV response had no header") from exc

    if len(header) < 2:
        raise ValueError(f"Unexpected FRED CSV header: {header!r}")

    observations: list[Observation] = []
    for row in reader:
        if not row or not row[0].strip():
            continue
        raw_value = row[1] if len(row) > 1 else ""
        value = parse_fred_value(raw_value)
        if value is None:
            continue
        observations.append(Observation(date=parse_fred_date(row[0]), value=value))
    observations.sort(key=lambda item: item.date)
    return observations


def parse_fred_json(payload: dict) -> list[Observation]:
    observations: list[Observation] = []
    for item in payload.get("observations", []):
        value = parse_fred_value(item.get("value"))
        if value is None:
            continue
        observations.append(Observation(date=parse_fred_date(item["date"]), value=value))
    observations.sort(key=lambda item: item.date)
    return observations


def fred_api_key() -> str | None:
    key = os.environ.get("FRED_API_KEY", "").strip()
    return key or None


async def fetch_fred_series(client: httpx.AsyncClient, series_id: str) -> list[Observation]:
    """Fetch one FRED series. Uses the public CSV endpoint unless FRED_API_KEY is set."""
    api_key = fred_api_key()
    if api_key:
        payload = await get_json(
            client,
            FRED_API_URL,
            params={
                "series_id": series_id,
                "api_key": api_key,
                "file_type": "json",
                "sort_order": "asc",
            },
            headers={"User-Agent": FRED_USER_AGENT, "Accept": "application/json"},
        )
        if not isinstance(payload, dict):
            raise FetchError(f"FRED JSON API returned a non-object payload for {series_id}")
        return parse_fred_json(payload)

    headers = {"User-Agent": FRED_USER_AGENT, "Accept": "text/csv,*/*"}
    try:
        text = await get_text(
            client,
            FRED_CSV_URL,
            params={"id": series_id},
            headers=headers,
        )
        return parse_fred_csv(text)
    except (FetchError, ValueError):
        # FRED's public graph edge sometimes challenges or 403s scripted clients.
        # ALFRED serves the same St. Louis Fed series as a public CSV.
        text = await get_text(
            client,
            FRED_CSV_FALLBACK_URL,
            params={"id": series_id},
            headers=headers,
        )
        return parse_fred_csv(text)


def latest_observation(observations: list[Observation]) -> Observation | None:
    return observations[-1] if observations else None


def observation_on_or_before(observations: list[Observation], as_of: date) -> Observation | None:
    chosen: Observation | None = None
    for item in observations:
        if item.date <= as_of:
            chosen = item
        else:
            break
    return chosen


def observation_n_back(observations: list[Observation], n: int) -> Observation | None:
    """Return the observation n steps before the latest valid print (n=1 is prior day)."""
    if n < 0 or len(observations) <= n:
        return None
    return observations[-(n + 1)]


def to_billions(value: float, native_unit: str) -> float:
    if native_unit == "millions_usd":
        return value / 1_000.0
    if native_unit == "billions_usd":
        return value
    raise ValueError(f"Cannot convert unit {native_unit!r} to billions USD")
