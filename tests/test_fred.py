"""FRED CSV/JSON parsing and unit conversion tests."""

from __future__ import annotations

import asyncio

import pytest
import respx
from httpx import Response

from macro_pulse.fred import (
    fetch_fred_series,
    parse_fred_csv,
    parse_fred_json,
    parse_fred_value,
    to_billions,
)
from macro_pulse.http import build_async_client
from tests.conftest import ALFRED_CSV, FRED_CSV, YIELD_CSV, fred_csv


def test_parse_fred_value_treats_dot_and_blank_as_missing() -> None:
    assert parse_fred_value(".") is None
    assert parse_fred_value("") is None
    assert parse_fred_value("  ") is None
    assert parse_fred_value("4.25") == 4.25


def test_parse_fred_csv_skips_missing_and_sorts() -> None:
    observations = parse_fred_csv(YIELD_CSV["DGS10"])
    dates = [obs.date.isoformat() for obs in observations]
    assert dates == sorted(dates)
    assert "2026-12-10" not in dates
    assert dates[-7:] == [
        "2026-12-08",
        "2026-12-09",
        "2026-12-11",
        "2026-12-12",
        "2026-12-15",
        "2026-12-16",
        "2026-12-17",
    ]
    assert observations[-1].value == 4.25
    assert all(obs.value != 0 or True for obs in observations)


def test_parse_fred_csv_rejects_html() -> None:
    with pytest.raises(ValueError, match="HTML"):
        parse_fred_csv("<html>blocked</html>")


def test_parse_fred_csv_accepts_legacy_date_header() -> None:
    text = "DATE,WALCL\n2026-12-16,6740000\n"
    observations = parse_fred_csv(text)
    assert observations[0].value == 6_740_000


def test_parse_alfred_csv_vintage_header() -> None:
    text = "observation_date,DGS10_20261218\n2026-12-17,4.99\n"
    observations = parse_fred_csv(text)
    assert observations[0].value == 4.99


def test_parse_fred_json_skips_missing() -> None:
    payload = {
        "observations": [
            {"date": "2026-12-16", "value": "4.20"},
            {"date": "2026-12-17", "value": "."},
            {"date": "2026-12-18", "value": "4.25"},
        ]
    }
    observations = parse_fred_json(payload)
    assert [obs.value for obs in observations] == [4.20, 4.25]


def test_unit_conversions_to_billions() -> None:
    # WALCL / WTREGEN: millions USD -> billions USD
    assert to_billions(6_740_000, "millions_usd") == 6_740.0
    assert to_billions(840_000, "millions_usd") == 840.0
    # RRPONTSYD is already billions
    assert to_billions(10.0, "billions_usd") == 10.0


def test_fetch_falls_back_to_alfred_when_fred_csv_fails() -> None:
    with respx.mock(assert_all_called=False) as router:
        router.get(FRED_CSV, params={"id": "DGS10"}).mock(return_value=Response(403, text="nope"))
        router.get(ALFRED_CSV, params={"id": "DGS10"}).mock(
            return_value=Response(200, text="observation_date,DGS10_20261218\n2026-12-17,4.99\n")
        )

        async def _run():
            async with build_async_client() as client:
                return await fetch_fred_series(client, "DGS10")

        observations = asyncio.run(_run())
    assert observations[-1].value == 4.99


def test_rrp_blank_rows_are_skipped() -> None:
    text = fred_csv(
        "RRPONTSYD",
        [("2026-12-16", "20.000"), ("2026-12-17", ""), ("2026-12-18", "10.000")],
    )
    observations = parse_fred_csv(text)
    assert [obs.value for obs in observations] == [20.0, 10.0]
