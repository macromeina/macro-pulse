"""Market risk thermometer from VIX, high-yield OAS, and crypto Fear & Greed.

Each print is mapped onto a 0-100 risk-on score. The composite is the equal-weight
average of whichever sources printed. A failed source is marked unavailable and
does not stop the rest of the brief.
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timezone
from typing import Any

import httpx

from macro_pulse.constants import FEAR_GREED_URL, HY_OAS_SERIES, VIX_SYMBOL
from macro_pulse.fred import fetch_fred_series, latest_observation
from macro_pulse.http import FetchError, get_json
from macro_pulse.models import (
    RiskComponent,
    RiskComponentKey,
    RiskThermometerSnapshot,
    RiskTone,
    WarningItem,
)
from macro_pulse.yahoo import fetch_yahoo_chart

# Score maps. Values at or beyond the calm/stress anchors clamp to 100 / 0.
VIX_CALM_ANCHOR = 12.0
VIX_STRESS_ANCHOR = 32.0
HY_OAS_CALM_ANCHOR = 2.50
HY_OAS_STRESS_ANCHOR = 7.50

VIX_CALM_BELOW = 16.0
VIX_STRESS_AT = 25.0
HY_OAS_CALM_BELOW = 3.50
HY_OAS_STRESS_AT = 5.50
FEAR_GREED_FEAR_AT = 44
FEAR_GREED_GREED_AT = 56

RISK_ON_AT = 60
RISK_OFF_BELOW = 40

COMPONENT_ORDER: tuple[RiskComponentKey, ...] = ("vix", "hy_oas", "fear_greed")


def clamp_score(value: float) -> float:
    return max(0.0, min(100.0, value))


def linear_risk_on_score(value: float, calm_anchor: float, stress_anchor: float) -> float:
    """Map a lower-is-calmer reading onto 0-100, where 100 is fully risk-on."""
    span = stress_anchor - calm_anchor
    if span <= 0:
        raise ValueError("stress anchor must be above the calm anchor")
    return clamp_score((stress_anchor - value) / span * 100.0)


def vix_score(value: float) -> float:
    return linear_risk_on_score(value, VIX_CALM_ANCHOR, VIX_STRESS_ANCHOR)


def hy_oas_score(value: float) -> float:
    return linear_risk_on_score(value, HY_OAS_CALM_ANCHOR, HY_OAS_STRESS_ANCHOR)


def fear_greed_score(value: float) -> float:
    return clamp_score(value)


def classify_vix(value: float) -> str:
    if value < VIX_CALM_BELOW:
        return "Calm"
    if value < VIX_STRESS_AT:
        return "Elevated"
    return "Stress"


def classify_hy_oas(value: float) -> str:
    if value < HY_OAS_CALM_BELOW:
        return "Calm"
    if value < HY_OAS_STRESS_AT:
        return "Elevated"
    return "Stress"


def classify_fear_greed(value: float) -> str:
    if value <= FEAR_GREED_FEAR_AT:
        return "Fear"
    if value < FEAR_GREED_GREED_AT:
        return "Neutral"
    return "Greed"


def classify_tone(score: float | None) -> RiskTone | None:
    if score is None:
        return None
    if score >= RISK_ON_AT:
        return "Risk-On"
    if score < RISK_OFF_BELOW:
        return "Risk-Off"
    return "Neutral"


def composite_score(scores: list[float]) -> int | None:
    if not scores:
        return None
    return int(round(sum(scores) / len(scores)))


def unavailable_component(key: RiskComponentKey, source: str, unit: str = "") -> RiskComponent:
    return RiskComponent(key=key, source=source, unit=unit, available=False)


def unavailable_risk(*, failed: bool = False) -> RiskThermometerSnapshot:
    warnings: list[WarningItem] = []
    if failed:
        warnings.append(
            WarningItem(
                source="risk",
                message="Market risk readings could not be loaded.",
                i18n_key="warning.risk.all",
            )
        )
    return RiskThermometerSnapshot(
        components=[
            unavailable_component("vix", "Yahoo Finance", "index"),
            unavailable_component("hy_oas", "FRED", "percent"),
            unavailable_component("fear_greed", "Alternative.me", "index"),
        ],
        warnings=warnings,
    )


def build_thermometer(components: list[RiskComponent]) -> RiskThermometerSnapshot:
    by_key = {item.key: item for item in components}
    ordered = [by_key.get(key) or unavailable_component(key, "") for key in COMPONENT_ORDER]
    scores = [item.score for item in ordered if item.available and item.score is not None]
    score = composite_score(scores)
    warnings = [
        WarningItem(
            source=_warning_source(item.key),
            message=f"{_warning_label(item.key)} could not be loaded.",
            i18n_key=f"warning.risk.{item.key}",
        )
        for item in ordered
        if not item.available
    ]
    if not scores:
        warnings.append(
            WarningItem(
                source="risk",
                message="Market risk readings could not be loaded.",
                i18n_key="warning.risk.all",
            )
        )
    return RiskThermometerSnapshot(
        components=ordered,
        composite_score=score,
        tone=classify_tone(score),
        available_count=len(scores),
        warnings=warnings,
    )


def _warning_source(key: str) -> str:
    return {
        "vix": "Yahoo:^VIX",
        "hy_oas": f"FRED:{HY_OAS_SERIES}",
        "fear_greed": "Alternative.me:fng",
    }.get(key, key)


def _warning_label(key: str) -> str:
    return {
        "vix": "VIX",
        "hy_oas": "US high-yield credit spread",
        "fear_greed": "Crypto Fear & Greed Index",
    }.get(key, key)


def parse_fear_greed(payload: Any) -> tuple[int, date]:
    if not isinstance(payload, dict):
        raise ValueError("Fear & Greed payload was not an object")
    metadata = payload.get("metadata")
    if isinstance(metadata, dict) and metadata.get("error"):
        raise ValueError(f"Fear & Greed API error: {metadata.get('error')}")
    rows = payload.get("data")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Fear & Greed payload had no readings")
    latest = rows[0]
    if not isinstance(latest, dict):
        raise ValueError("Fear & Greed reading was not an object")
    raw_value = latest.get("value")
    try:
        value = int(str(raw_value).strip())
    except (TypeError, ValueError) as exc:
        raise ValueError("Fear & Greed value was not an integer") from exc
    if value < 0 or value > 100:
        raise ValueError("Fear & Greed value was outside 0-100")
    raw_ts = latest.get("timestamp")
    try:
        stamp = int(str(raw_ts).strip())
    except (TypeError, ValueError) as exc:
        raise ValueError("Fear & Greed timestamp was missing") from exc
    observed = datetime.fromtimestamp(stamp, tz=timezone.utc).date()
    return value, observed


def _vix_component(price: float, as_of: date | None) -> RiskComponent:
    return RiskComponent(
        key="vix",
        value=price,
        observation_date=as_of,
        regime=classify_vix(price),
        score=vix_score(price),
        unit="index",
        source="Yahoo Finance",
        available=True,
    )


def _hy_component(value: float, as_of: date | None) -> RiskComponent:
    return RiskComponent(
        key="hy_oas",
        value=value,
        observation_date=as_of,
        regime=classify_hy_oas(value),
        score=hy_oas_score(value),
        unit="percent",
        source="FRED",
        available=True,
    )


def _fng_component(value: int, as_of: date | None) -> RiskComponent:
    return RiskComponent(
        key="fear_greed",
        value=float(value),
        observation_date=as_of,
        regime=classify_fear_greed(value),
        score=fear_greed_score(value),
        unit="index",
        source="Alternative.me",
        available=True,
    )


async def _load_vix(client: httpx.AsyncClient) -> RiskComponent:
    try:
        series = await fetch_yahoo_chart(client, VIX_SYMBOL)
        price = series.regular_market_price
        if price is None and series.bars:
            price = series.bars[-1].close
        if price is None:
            raise ValueError("No usable VIX price in chart payload")
        as_of = None
        if series.regular_market_time is not None:
            as_of = series.regular_market_time.date()
        elif series.bars:
            as_of = series.bars[-1].date
        return _vix_component(float(price), as_of)
    except (FetchError, ValueError, KeyError, TypeError):
        return unavailable_component("vix", "Yahoo Finance", "index")


async def _load_hy_oas(client: httpx.AsyncClient) -> RiskComponent:
    try:
        observations = await fetch_fred_series(client, HY_OAS_SERIES)
        latest = latest_observation(observations)
        if latest is None:
            raise ValueError("HY OAS series had no usable observations")
        return _hy_component(latest.value, latest.date)
    except (FetchError, ValueError, KeyError, TypeError):
        return unavailable_component("hy_oas", "FRED", "percent")


async def _load_fear_greed(client: httpx.AsyncClient) -> RiskComponent:
    try:
        payload = await get_json(client, FEAR_GREED_URL, params={"limit": "2"})
        value, observed = parse_fear_greed(payload)
        return _fng_component(value, observed)
    except (FetchError, ValueError, KeyError, TypeError):
        return unavailable_component("fear_greed", "Alternative.me", "index")


async def load_risk_thermometer(client: httpx.AsyncClient) -> RiskThermometerSnapshot:
    """Fetch the three public risk prints. One failure never raises."""
    vix, hy_oas, fear_greed = await asyncio.gather(
        _load_vix(client),
        _load_hy_oas(client),
        _load_fear_greed(client),
    )
    return build_thermometer([vix, hy_oas, fear_greed])
