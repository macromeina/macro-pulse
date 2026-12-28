"""Gold versus US 10Y real yields and the dollar cycle.

Gold (`GC=F`) and DXY (`DX-Y.NYB`) reuse the Yahoo chart series already fetched
for the cross-asset snapshot. The preferred real-yield print is FRED `DFII10`.
If that series is missing, the panel falls back to `DGS10 - T10YIE`, then to the
TIP ETF price as a labeled proxy. A failed source is marked unavailable and does
not stop the rest of the brief.
"""

from __future__ import annotations

import asyncio
from datetime import date, timedelta

import httpx

from macro_pulse.calc import bps_change
from macro_pulse.constants import (
    BREAKEVEN_SERIES,
    DXY_SYMBOL,
    GOLD_CYCLE_CORR_MIN_POINTS,
    GOLD_CYCLE_CORR_WINDOW,
    GOLD_CYCLE_HISTORY_DAYS,
    GOLD_SYMBOL,
    NOMINAL_10Y_SERIES,
    REAL_YIELD_SERIES,
    TIP_SYMBOL,
    YIELD_LOOKBACK_1M_DAYS,
    YIELD_LOOKBACK_1W_DAYS,
)
from macro_pulse.fred import (
    Observation,
    fetch_fred_series,
    latest_observation,
    observation_n_back,
    observation_on_or_before,
)
from macro_pulse.http import FetchError
from macro_pulse.models import (
    GoldCycleLeg,
    GoldCycleLegKey,
    GoldCyclePoint,
    GoldCycleRegime,
    GoldCycleSnapshot,
    GoldCycleSource,
    WarningItem,
)
from macro_pulse.yahoo import (
    ChartSeries,
    PriceBar,
    YahooChartCache,
    close_on_or_before,
    fetch_yahoo_chart,
    pct_change,
)

GOLD_MOVE_PCT = 1.0
DXY_MOVE_PCT = 0.50
YIELD_MOVE_BPS = 10.0
TIP_MOVE_PCT = 1.0
CORR_INVERSE = -0.25
CORR_WEAK = 0.20


def unavailable_leg(key: GoldCycleLegKey, unit: str) -> GoldCycleLeg:
    return GoldCycleLeg(key=key, unit=unit, available=False)


def unavailable_gold_cycle(*, failed: bool = False) -> GoldCycleSnapshot:
    warnings: list[WarningItem] = []
    if failed:
        warnings.append(
            WarningItem(
                source="gold_cycle",
                message="Gold, real-yield, and dollar readings could not be loaded.",
                i18n_key="warning.gold.all",
            )
        )
    return GoldCycleSnapshot(
        gold=unavailable_leg("gold", "usd"),
        real_yield=unavailable_leg("real_yield", "percent"),
        dxy=unavailable_leg("dxy", "index"),
        warnings=warnings,
    )


def pearson(xs: list[float], ys: list[float]) -> float | None:
    """Sample Pearson correlation. Short or flat series return None."""
    if len(xs) != len(ys) or len(xs) < GOLD_CYCLE_CORR_MIN_POINTS:
        return None
    n = float(len(xs))
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True))
    den_x = sum((x - mean_x) ** 2 for x in xs) ** 0.5
    den_y = sum((y - mean_y) ** 2 for y in ys) ** 0.5
    if den_x == 0.0 or den_y == 0.0:
        return None
    return round(num / (den_x * den_y), 3)


def _latest_bar_date(series: ChartSeries) -> date | None:
    if series.regular_market_time is not None:
        return series.regular_market_time.date()
    if series.bars:
        return series.bars[-1].date
    return None


def _latest_price(series: ChartSeries) -> float | None:
    if series.regular_market_price is not None:
        return series.regular_market_price
    if series.bars:
        return series.bars[-1].close
    return None


def _prior_close(series: ChartSeries, as_of: date) -> float | None:
    return close_on_or_before(series.bars, as_of)


def price_leg_from_series(key: GoldCycleLegKey, series: ChartSeries, unit: str) -> GoldCycleLeg:
    last = _latest_price(series)
    as_of = _latest_bar_date(series)
    if last is None or as_of is None:
        return unavailable_leg(key, unit)

    prior_1d = None
    bars = series.bars
    if bars:
        last_bar_is_today = (
            series.regular_market_time is not None
            and bars[-1].date == series.regular_market_time.date()
        )
        if last_bar_is_today and len(bars) >= 2:
            prior_1d = bars[-2].close
        elif not last_bar_is_today:
            prior_1d = bars[-1].close
        elif len(bars) >= 2:
            prior_1d = bars[-2].close

    prior_1w = None
    prior_1m = None
    if _has_lookback(bars, as_of, YIELD_LOOKBACK_1W_DAYS):
        prior_1w = _prior_close(series, as_of - timedelta(days=YIELD_LOOKBACK_1W_DAYS))
    if _has_lookback(bars, as_of, YIELD_LOOKBACK_1M_DAYS):
        prior_1m = _prior_close(series, as_of - timedelta(days=YIELD_LOOKBACK_1M_DAYS))
    return GoldCycleLeg(
        key=key,
        last=last,
        observation_date=as_of,
        change_1d=pct_change(last, prior_1d),
        change_1w=pct_change(last, prior_1w),
        change_1m=pct_change(last, prior_1m),
        unit=unit,
        available=True,
    )


def _has_lookback(bars: list[PriceBar], as_of: date, days: int) -> bool:
    target = as_of - timedelta(days=days)
    return any(bar.date <= target for bar in bars)


def yield_leg_from_observations(observations: list[Observation]) -> GoldCycleLeg:
    latest = latest_observation(observations)
    if latest is None:
        return unavailable_leg("real_yield", "percent")
    prior_1d = observation_n_back(observations, 1)
    prior_1w = observation_on_or_before(
        observations, latest.date - timedelta(days=YIELD_LOOKBACK_1W_DAYS)
    )
    prior_1m = observation_on_or_before(
        observations, latest.date - timedelta(days=YIELD_LOOKBACK_1M_DAYS)
    )
    if prior_1w is not None and prior_1w.date >= latest.date:
        prior_1w = None
    if prior_1m is not None and prior_1m.date >= latest.date:
        prior_1m = None
    return GoldCycleLeg(
        key="real_yield",
        last=latest.value,
        observation_date=latest.date,
        change_1d=bps_change(latest.value, prior_1d.value if prior_1d else None),
        change_1w=bps_change(latest.value, prior_1w.value if prior_1w else None),
        change_1m=bps_change(latest.value, prior_1m.value if prior_1m else None),
        unit="percent",
        available=True,
    )


def implied_real_yield(
    nominal: list[Observation],
    breakeven: list[Observation],
) -> list[Observation]:
    """DGS10 minus T10YIE on dates where both series printed."""
    be_by_date = {item.date: item.value for item in breakeven}
    implied: list[Observation] = []
    for item in nominal:
        other = be_by_date.get(item.date)
        if other is None:
            prior = observation_on_or_before(breakeven, item.date)
            if prior is None:
                continue
            other = prior.value
        implied.append(Observation(date=item.date, value=round(item.value - other, 4)))
    implied.sort(key=lambda row: row.date)
    return implied


def align_history(
    gold: ChartSeries | None,
    dxy: ChartSeries | None,
    real_yield: list[Observation] | None,
    tip: ChartSeries | None,
    *,
    lookback_days: int = GOLD_CYCLE_HISTORY_DAYS,
) -> list[GoldCyclePoint]:
    if gold is None or not gold.bars:
        return []
    latest = gold.bars[-1].date
    cutoff = latest - timedelta(days=lookback_days)
    points: list[GoldCyclePoint] = []
    for bar in gold.bars:
        if bar.date < cutoff:
            continue
        dxy_close = close_on_or_before(dxy.bars, bar.date) if dxy and dxy.bars else None
        yield_value = None
        if real_yield:
            obs = observation_on_or_before(real_yield, bar.date)
            yield_value = obs.value if obs is not None else None
        elif tip and tip.bars:
            yield_value = close_on_or_before(tip.bars, bar.date)
        points.append(
            GoldCyclePoint(
                date=bar.date,
                gold=bar.close,
                real_yield=yield_value,
                dxy=dxy_close,
            )
        )
    return points


def _paired_changes(
    history: list[GoldCyclePoint],
    left: str,
    right: str,
    *,
    right_is_yield: bool,
    window: int = GOLD_CYCLE_CORR_WINDOW,
) -> tuple[list[float], list[float]]:
    xs: list[float] = []
    ys: list[float] = []
    prev_left: float | None = None
    prev_right: float | None = None
    for point in history:
        left_value = getattr(point, left)
        right_value = getattr(point, right)
        if left_value is None or right_value is None:
            prev_left = left_value
            prev_right = right_value
            continue
        if prev_left not in {None, 0} and prev_right is not None:
            left_chg = (left_value / prev_left - 1.0) * 100.0
            if right_is_yield:
                right_chg = right_value - prev_right
            elif prev_right == 0:
                prev_left = left_value
                prev_right = right_value
                continue
            else:
                right_chg = (right_value / prev_right - 1.0) * 100.0
            xs.append(left_chg)
            ys.append(right_chg)
        prev_left = left_value
        prev_right = right_value
    if window > 0 and len(xs) > window:
        return xs[-window:], ys[-window:]
    return xs, ys


def rolling_correlations(
    history: list[GoldCyclePoint],
    *,
    yield_is_tip: bool,
) -> tuple[float | None, float | None]:
    gold_y, yield_y = _paired_changes(
        history, "gold", "real_yield", right_is_yield=not yield_is_tip
    )
    gold_d, dxy_d = _paired_changes(history, "gold", "dxy", right_is_yield=False)
    return pearson(gold_y, yield_y), pearson(gold_d, dxy_d)


def _yields_firm(leg: GoldCycleLeg, source: GoldCycleSource | None) -> bool:
    if not leg.available or leg.change_1m is None:
        return False
    if source == "TIP":
        return leg.change_1m <= -TIP_MOVE_PCT
    return leg.change_1m >= YIELD_MOVE_BPS


def _yields_easier(leg: GoldCycleLeg, source: GoldCycleSource | None) -> bool:
    if not leg.available or leg.change_1m is None:
        return False
    if source == "TIP":
        return leg.change_1m >= TIP_MOVE_PCT
    return leg.change_1m <= -YIELD_MOVE_BPS


def classify_regime(snapshot: GoldCycleSnapshot) -> GoldCycleRegime:
    gold = snapshot.gold
    real_yield = snapshot.real_yield
    dxy = snapshot.dxy
    if not gold.available or gold.change_1m is None:
        return "unavailable"
    if not real_yield.available and not dxy.available:
        return "unavailable"

    gold_up = gold.change_1m >= GOLD_MOVE_PCT
    gold_down = gold.change_1m <= -GOLD_MOVE_PCT
    dxy_down = dxy.available and dxy.change_1m is not None and dxy.change_1m <= -DXY_MOVE_PCT
    yields_firm = _yields_firm(real_yield, snapshot.real_yield_source)
    yields_easier = _yields_easier(real_yield, snapshot.real_yield_source)

    if gold_up and yields_firm and dxy_down:
        return "gold_up_despite_firm_yields_dxy_tailwind"
    if gold_up and yields_firm:
        return "gold_up_despite_firm_yields"
    if gold_up and dxy_down:
        return "gold_up_dxy_tailwind"
    if gold_down and yields_easier:
        return "gold_down_despite_easier_yields"

    corr_y = snapshot.corr_gold_real_yield
    corr_d = snapshot.corr_gold_dxy
    yield_inverse = corr_y is not None and (
        corr_y <= CORR_INVERSE
        if snapshot.real_yield_source != "TIP"
        else corr_y >= -CORR_INVERSE
    )
    dxy_inverse = corr_d is not None and corr_d <= CORR_INVERSE
    if yield_inverse and dxy_inverse:
        return "classic_inverse"
    if corr_y is not None and abs(corr_y) < CORR_WEAK:
        return "decoupled_yields"
    if corr_d is not None and abs(corr_d) < CORR_WEAK:
        return "decoupled_dxy"
    return "mixed"


def _warning(source: str, key: str, message: str) -> WarningItem:
    return WarningItem(source=source, message=message, i18n_key=key)


async def _yahoo_series(
    client: httpx.AsyncClient,
    symbol: str,
    cache: YahooChartCache | None,
) -> ChartSeries:
    if cache is not None:
        return await cache.get(client, symbol)
    return await fetch_yahoo_chart(client, symbol)


async def _load_price_leg(
    client: httpx.AsyncClient,
    symbol: str,
    key: GoldCycleLegKey,
    unit: str,
    cache: YahooChartCache | None,
) -> tuple[GoldCycleLeg, ChartSeries | None, WarningItem | None]:
    try:
        series = await _yahoo_series(client, symbol, cache)
        leg = price_leg_from_series(key, series, unit)
        if not leg.available:
            return (
                leg,
                series,
                _warning(f"Yahoo:{symbol}", f"warning.gold.{key}", f"{symbol} had no usable price"),
            )
        return leg, series, None
    except (FetchError, ValueError, KeyError, TypeError) as exc:
        return (
            unavailable_leg(key, unit),
            None,
            _warning(f"Yahoo:{symbol}", f"warning.gold.{key}", str(exc).splitlines()[0]),
        )


async def _load_real_yield(
    client: httpx.AsyncClient,
    cache: YahooChartCache | None,
) -> tuple[
    GoldCycleLeg,
    list[Observation] | None,
    ChartSeries | None,
    GoldCycleSource | None,
    list[WarningItem],
]:
    warnings: list[WarningItem] = []
    try:
        observations = await fetch_fred_series(client, REAL_YIELD_SERIES)
        leg = yield_leg_from_observations(observations)
        if leg.available:
            return leg, observations, None, "DFII10", warnings
        warnings.append(
            _warning(
                f"FRED:{REAL_YIELD_SERIES}",
                "warning.gold.real_yield",
                "DFII10 had no usable observations",
            )
        )
    except (FetchError, ValueError, KeyError, TypeError) as exc:
        warnings.append(
            _warning(
                f"FRED:{REAL_YIELD_SERIES}",
                "warning.gold.dfii10",
                str(exc).splitlines()[0],
            )
        )

    try:
        nominal = await fetch_fred_series(client, NOMINAL_10Y_SERIES)
        breakeven = await fetch_fred_series(client, BREAKEVEN_SERIES)
        implied = implied_real_yield(nominal, breakeven)
        leg = yield_leg_from_observations(implied)
        if leg.available:
            warnings.append(
                _warning(
                    "FRED:DGS10-T10YIE",
                    "warning.gold.breakeven_fallback",
                    "DFII10 was unavailable; using 10Y Treasury minus 10Y breakeven.",
                )
            )
            return leg, implied, None, "DGS10-T10YIE", warnings
    except (FetchError, ValueError, KeyError, TypeError) as exc:
        warnings.append(
            _warning(
                "FRED:DGS10-T10YIE",
                "warning.gold.breakeven",
                str(exc).splitlines()[0],
            )
        )

    try:
        tip = await _yahoo_series(client, TIP_SYMBOL, cache)
        leg = price_leg_from_series("real_yield", tip, "usd")
        if leg.available:
            warnings.append(
                _warning(
                    f"Yahoo:{TIP_SYMBOL}",
                    "warning.gold.tip_fallback",
                    "TIPS yields were unavailable; using the TIP ETF price as a proxy.",
                )
            )
            return leg, None, tip, "TIP", warnings
    except (FetchError, ValueError, KeyError, TypeError) as exc:
        warnings.append(
            _warning(
                f"Yahoo:{TIP_SYMBOL}",
                "warning.gold.tip",
                str(exc).splitlines()[0],
            )
        )

    warnings.append(
        _warning(
            "gold_cycle",
            "warning.gold.real_yield",
            "US 10Y real yield could not be loaded.",
        )
    )
    return unavailable_leg("real_yield", "percent"), None, None, None, warnings


def build_gold_cycle(
    gold: GoldCycleLeg,
    real_yield: GoldCycleLeg,
    dxy: GoldCycleLeg,
    history: list[GoldCyclePoint],
    *,
    source: GoldCycleSource | None,
    warnings: list[WarningItem],
) -> GoldCycleSnapshot:
    snapshot = GoldCycleSnapshot(
        gold=gold,
        real_yield=real_yield,
        dxy=dxy,
        real_yield_source=source,
        history=history,
        corr_window=GOLD_CYCLE_CORR_WINDOW,
        warnings=warnings,
    )
    corr_y, corr_d = rolling_correlations(history, yield_is_tip=source == "TIP")
    snapshot.corr_gold_real_yield = corr_y
    snapshot.corr_gold_dxy = corr_d
    snapshot.regime = classify_regime(snapshot)
    if not gold.available and not real_yield.available and not dxy.available:
        snapshot.warnings.append(
            _warning(
                "gold_cycle",
                "warning.gold.all",
                "Gold, real-yield, and dollar readings could not be loaded.",
            )
        )
    return snapshot


async def load_gold_cycle(
    client: httpx.AsyncClient,
    cache: YahooChartCache | None = None,
) -> GoldCycleSnapshot:
    """Fetch gold, real yields, and DXY. One failure never raises."""
    gold_task = _load_price_leg(client, GOLD_SYMBOL, "gold", "usd", cache)
    dxy_task = _load_price_leg(client, DXY_SYMBOL, "dxy", "index", cache)
    yield_task = _load_real_yield(client, cache)
    (gold_leg, gold_series, gold_warn), (dxy_leg, dxy_series, dxy_warn), yield_result = (
        await asyncio.gather(gold_task, dxy_task, yield_task)
    )
    yield_leg, yield_obs, tip_series, source, yield_warnings = yield_result
    warnings = [item for item in (gold_warn, dxy_warn) if item is not None]
    warnings.extend(yield_warnings)
    history = align_history(gold_series, dxy_series, yield_obs, tip_series)
    return build_gold_cycle(
        gold_leg,
        yield_leg,
        dxy_leg,
        history,
        source=source,
        warnings=warnings,
    )
