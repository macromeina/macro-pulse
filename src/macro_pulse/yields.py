"""US Treasury yield curve snapshot."""

from __future__ import annotations

import asyncio
from datetime import timedelta

import httpx

from macro_pulse.calc import bps_change, curve_status
from macro_pulse.constants import YIELD_LOOKBACK_1M_DAYS, YIELD_LOOKBACK_1W_DAYS, YIELD_SERIES
from macro_pulse.fred import (
    fetch_fred_series,
    latest_observation,
    observation_n_back,
    observation_on_or_before,
)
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

        lookback_1w = observation_on_or_before(
            observations, latest.date - timedelta(days=YIELD_LOOKBACK_1W_DAYS)
        )
        lookback_1m = observation_on_or_before(
            observations, latest.date - timedelta(days=YIELD_LOOKBACK_1M_DAYS)
        )
        # A lookback that lands on the latest print is not a historical comparison.
        if lookback_1w is not None and lookback_1w.date >= latest.date:
            lookback_1w = None
        if lookback_1m is not None and lookback_1m.date >= latest.date:
            lookback_1m = None

        row = YieldRow(
            series_id=series_id,
            label=label,
            value=latest.value,
            observation_date=latest.date,
            change_1d_bps=bps_change(latest.value, prior_1d.value if prior_1d else None),
            change_5d_bps=bps_change(latest.value, prior_5d.value if prior_5d else None),
            value_1w=lookback_1w.value if lookback_1w else None,
            value_1m=lookback_1m.value if lookback_1m else None,
            date_1w=lookback_1w.date if lookback_1w else None,
            date_1m=lookback_1m.date if lookback_1m else None,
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
