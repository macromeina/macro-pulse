"""US Treasury yield curve snapshot."""

from __future__ import annotations

import asyncio

import httpx

from macro_pulse.calc import bps_change, curve_status
from macro_pulse.constants import YIELD_SERIES
from macro_pulse.fred import fetch_fred_series, latest_observation, observation_n_back
from macro_pulse.http import FetchError
from macro_pulse.models import WarningItem, YieldCurveSnapshot, YieldRow


async def load_yields(client: httpx.AsyncClient) -> YieldCurveSnapshot:
    async def _one(series_id: str, label: str) -> tuple[YieldRow, WarningItem | None]:
        try:
            observations = await fetch_fred_series(client, series_id)
        except (FetchError, ValueError) as exc:
            row = YieldRow(series_id=series_id, label=label)
            warning = WarningItem(source=f"FRED:{series_id}", message=str(exc).splitlines()[0])
            return row, warning

        latest = latest_observation(observations)
        prior_1d = observation_n_back(observations, 1)
        prior_5d = observation_n_back(observations, 5)
        if latest is None:
            row = YieldRow(series_id=series_id, label=label)
            warning = WarningItem(
                source=f"FRED:{series_id}",
                message="No valid observations returned",
            )
            return row, warning

        row = YieldRow(
            series_id=series_id,
            label=label,
            value=latest.value,
            observation_date=latest.date,
            change_1d_bps=bps_change(latest.value, prior_1d.value if prior_1d else None),
            change_5d_bps=bps_change(latest.value, prior_5d.value if prior_5d else None),
        )
        return row, None

    results = await asyncio.gather(
        *[_one(series_id, label) for series_id, label in YIELD_SERIES.items()]
    )
    rows = [row for row, _ in results]
    warnings = [warning for _, warning in results if warning is not None]

    by_id = {row.series_id: row for row in rows}
    spread_10y2y = by_id["T10Y2Y"].value if "T10Y2Y" in by_id else None
    spread_10y3m = by_id["T10Y3M"].value if "T10Y3M" in by_id else None

    # Fall back to computing the 10Y-2Y spread if the dedicated series is missing.
    if spread_10y2y is None:
        ten = by_id.get("DGS10")
        two = by_id.get("DGS2")
        if ten and two and ten.value is not None and two.value is not None:
            spread_10y2y = ten.value - two.value

    return YieldCurveSnapshot(
        rows=rows,
        curve_status=curve_status(spread_10y2y),
        spread_10y2y=spread_10y2y,
        spread_10y3m=spread_10y3m,
        warnings=warnings,
    )
