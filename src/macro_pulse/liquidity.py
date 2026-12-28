"""Fed net liquidity and funding snapshot."""

from __future__ import annotations

import asyncio

import httpx

from macro_pulse.calc import (
    aligned_net_liquidity,
    liquidity_delta,
    lookback_date,
    net_liquidity_billions,
)
from macro_pulse.constants import LIQUIDITY_HISTORY_POINTS, LIQUIDITY_SERIES
from macro_pulse.fred import Observation, fetch_fred_series, latest_observation, to_billions
from macro_pulse.http import FetchError
from macro_pulse.models import LiquidityComponent, LiquidityDelta, LiquiditySnapshot, WarningItem


async def load_liquidity(client: httpx.AsyncClient) -> LiquiditySnapshot:
    async def _one(series_id: str) -> tuple[str, list[Observation], WarningItem | None]:
        try:
            observations = await fetch_fred_series(client, series_id)
            if not observations:
                return series_id, [], WarningItem(
                    source=f"FRED:{series_id}",
                    message="No valid observations returned",
                )
            return series_id, observations, None
        except (FetchError, ValueError) as exc:
            return series_id, [], WarningItem(
                source=f"FRED:{series_id}",
                message=str(exc).splitlines()[0],
            )

    fetched = await asyncio.gather(*[_one(series_id) for series_id in LIQUIDITY_SERIES])
    series_map = {series_id: observations for series_id, observations, _ in fetched}
    warnings = [warning for _, _, warning in fetched if warning is not None]

    components: list[LiquidityComponent] = []
    for series_id, meta in LIQUIDITY_SERIES.items():
        latest = latest_observation(series_map.get(series_id, []))
        native_unit = meta["native_unit"]
        component = LiquidityComponent(
            series_id=series_id,
            label=meta["label"],
            native_unit=native_unit,
            display_unit="percent" if native_unit == "percent" else "billions_usd",
        )
        if latest is not None:
            component.native_value = latest.value
            component.observation_date = latest.date
            if native_unit == "percent":
                component.value_percent = latest.value
            else:
                component.value_billions = to_billions(latest.value, native_unit)
        components.append(component)

    by_id = {item.series_id: item for item in components}
    walcl = by_id["WALCL"]
    tga = by_id["WTREGEN"]
    rrp = by_id["RRPONTSYD"]
    net = net_liquidity_billions(walcl.native_value, tga.native_value, rrp.native_value)

    as_of_candidates = [
        item.observation_date
        for item in (walcl, tga, rrp)
        if item.observation_date is not None
    ]
    as_of = max(as_of_candidates) if as_of_candidates else None

    prior_as_of = None
    prior_net = None
    prior_change = None
    prior_pct = None
    if as_of is not None:
        prior_as_of, prior_net = _prior_aligned_reading(
            series_map.get("WALCL", []),
            series_map.get("WTREGEN", []),
            series_map.get("RRPONTSYD", []),
            as_of,
        )
        prior_change, prior_pct = liquidity_delta(net, prior_net)

    deltas: list[LiquidityDelta] = []
    if as_of is not None:
        for window, days in (("1w", 7), ("4w", 28)):
            window_as_of = lookback_date(as_of, days)
            window_net = aligned_net_liquidity(
                series_map.get("WALCL", []),
                series_map.get("WTREGEN", []),
                series_map.get("RRPONTSYD", []),
                window_as_of,
            )
            change, pct = liquidity_delta(net, window_net)
            deltas.append(
                LiquidityDelta(
                    window=window,
                    as_of=window_as_of,
                    net_liquidity_billions=window_net,
                    change_billions=change,
                    change_percent=pct,
                )
            )
    else:
        deltas = [
            LiquidityDelta(window="1w"),
            LiquidityDelta(window="4w"),
        ]

    history_dates, history_values = _net_liquidity_history(
        series_map.get("WALCL", []),
        series_map.get("WTREGEN", []),
        series_map.get("RRPONTSYD", []),
    )
    return LiquiditySnapshot(
        components=components,
        net_liquidity_billions=net,
        net_liquidity_trillions=(net / 1_000.0) if net is not None else None,
        deltas=deltas,
        prior_as_of=prior_as_of,
        prior_net_liquidity_billions=prior_net,
        prior_change_billions=prior_change,
        prior_change_percent=prior_pct,
        history_dates=history_dates,
        history_billions=history_values,
        warnings=warnings,
    )


def _net_liquidity_history(walcl: list, tga: list, rrp: list) -> tuple[list, list[float]]:
    """Recent aligned net-liquidity dates and prints for the dashboard sparkline."""
    dates = sorted({obs.date for obs in rrp})
    kept_dates: list = []
    values: list[float] = []
    for as_of in dates:
        value = aligned_net_liquidity(walcl, tga, rrp, as_of)
        if value is not None:
            kept_dates.append(as_of)
            values.append(round(value, 3))
    if len(values) > LIQUIDITY_HISTORY_POINTS:
        return kept_dates[-LIQUIDITY_HISTORY_POINTS:], values[-LIQUIDITY_HISTORY_POINTS:]
    return kept_dates, values


def _prior_aligned_reading(
    walcl: list,
    tga: list,
    rrp: list,
    as_of,
) -> tuple:
    """Return the previous aligned net-liquidity reading before as_of."""
    candidate_dates = sorted(
        {
            obs.date
            for series in (walcl, tga, rrp)
            for obs in series
            if obs.date < as_of
        },
        reverse=True,
    )
    for prior_date in candidate_dates:
        value = aligned_net_liquidity(walcl, tga, rrp, prior_date)
        if value is not None:
            return prior_date, value
    return None, None
