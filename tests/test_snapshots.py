"""Yield and liquidity loaders with mocked FRED HTTP."""

from __future__ import annotations

import asyncio

import pytest

from macro_pulse.http import build_async_client
from macro_pulse.liquidity import load_liquidity
from macro_pulse.yields import load_yields
from tests.conftest import mock_all_upstreams


def _run(coro):
    return asyncio.run(coro)


def test_load_yields_computes_bps_and_curve_status(mocked_upstreams) -> None:
    async def _load():
        async with build_async_client() as client:
            return await load_yields(client)

    snapshot = _run(_load())

    ten = next(row for row in snapshot.rows if row.series_id == "DGS10")
    assert ten.value == 4.25
    assert ten.observation_date.isoformat() == "2026-12-17"
    # Prior valid print is 4.20 on 12-16 after skipping '.'
    assert ten.change_1d_bps == pytest.approx(5.0)
    assert snapshot.curve_status == "Normal"
    assert snapshot.warnings == []


def test_load_yields_partial_failure(mocked_upstreams) -> None:
    mocked_upstreams.reset()
    mock_all_upstreams(mocked_upstreams, fail_series="DGS30")

    async def _load():
        async with build_async_client() as client:
            return await load_yields(client)

    snapshot = _run(_load())

    thirty = next(row for row in snapshot.rows if row.series_id == "DGS30")
    ten = next(row for row in snapshot.rows if row.series_id == "DGS10")
    assert thirty.value is None
    assert ten.value == 4.25
    assert any(w.source == "FRED:DGS30" for w in snapshot.warnings)


def test_load_liquidity_normalizes_units_and_deltas(mocked_upstreams) -> None:
    async def _load():
        async with build_async_client() as client:
            return await load_liquidity(client)

    snapshot = _run(_load())

    by_id = {item.series_id: item for item in snapshot.components}
    assert by_id["WALCL"].value_billions == 6_740.0
    assert by_id["WTREGEN"].value_billions == 840.0
    assert by_id["RRPONTSYD"].value_billions == 10.0
    assert snapshot.net_liquidity_billions == 5_890.0
    assert snapshot.net_liquidity_trillions == pytest.approx(5.89)
    assert {delta.window for delta in snapshot.deltas} == {"1w", "4w"}
    assert snapshot.deltas[0].change_billions is not None
    assert snapshot.prior_as_of is not None
    assert snapshot.prior_net_liquidity_billions is not None
    assert snapshot.prior_change_billions is not None
