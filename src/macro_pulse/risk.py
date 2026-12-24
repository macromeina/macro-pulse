"""Market Risk Thermometer from VIX, HY OAS, and Crypto Fear & Greed.

Each available component is mapped onto a 0-100 risk-off score. The composite
is the equal-weight average of the scores that printed. A missing source is
marked unavailable and does not stop the rest of the brief.
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timezone

import httpx

from macro_pulse.constants import (
    FNG_FEAR_MAX,
    FNG_GREED_MIN,
    FNG_PAGE,
    FNG_URL,
    HY_OAS_CALM_BELOW,
    HY_OAS_SCORE_HIGH,
    HY_OAS_SCORE_LOW,
    HY_OAS_SERIES,
    HY_OAS_STRESS_AT,
    RISK_OFF_ABOVE,
    RISK_ON_BELOW,
    VIX_CALM_BELOW,
    VIX_SCORE_HIGH,
    VIX_SCORE_LOW,
    VIX_STRESS_AT,
    VIX_SYMBOL,
)
from macro_pulse.fred import fetch_fred_series, latest_observation
from macro_pulse.http import FetchError, get_json
from macro_pulse.models import (
    RiskComponent,
    RiskComponentKey,
    RiskRegime,
    RiskThermometerSnapshot,
    RiskTone,
    WarningItem,
)
from macro_pulse.yahoo import fetch_yahoo_chart

COMPONENT_ORDER: tuple[RiskComponentKey, ...] = ("vix", "hy_oas", "crypto_fng")


def clamp_score(value: float) -> float:
    return max(0.0, min(100.0, value))


def linear_score(value: float, low: float, high: float) -> float:
    if high <= low:
        raise ValueError("score high must be greater than score low")
    return round(clamp_score((value - low) / (high - low) * 100.0), 1)


def classify_vix(value: float | None) -> RiskRegime | None:
    if value is None:
        return None
    if value < VIX_CALM_BELOW:
        return "Calm"
    if value >= VIX_STRESS_AT:
        return "Stress"
    return "Elevated"


def classify_hy_oas(value: float | None) -> RiskRegime | None:
    if value is None:
        return None
    if value < HY_OAS_CALM_BELOW:
        return "Calm"
    if value >= HY_OAS_STRESS_AT:
        return "Stress"
    return "Elevated"


def classify_fear_greed(value: float | None) -> RiskRegime | None:
    if value is None:
        return None
    if value <= FNG_FEAR_MAX:
        return "Fear"
    if value >= FNG_GREED_MIN:
        return "Greed"
    return "Neutral"


def vix_score(value: float) -> float:
    return linear_score(value, VIX_SCORE_LOW, VIX_SCORE_HIGH)


def hy_oas_score(value: float) -> float:
    return linear_score(value, HY_OAS_SCORE_LOW, HY_OAS_SCORE_HIGH)


def fear_greed_score(value: float) -> float:
    """High greed is risk-on (low score). High fear is risk-off (high score)."""
    return round(clamp_score(100.0 - value), 1)


def classify_tone(score: float | None) -> RiskTone | None:
    if score is None:
        return None
    if score < RISK_ON_BELOW:
        return "Risk-On"
    if score > RISK_OFF_ABOVE:
        return "Risk-Off"
    return "Neutral"


def composite_score(components: list[RiskComponent]) -> float | None:
    scores = [item.score for item in components if item.available and item.score is not None]
    if not scores:
        return None
    return round(sum(scores) / len(scores), 1)


def unavailable_component(
    key: RiskComponentKey,
    *,
    source: str,
    source_url: str = "",
) -> RiskComponent:
    unit = {"vix": "index", "hy_oas": "percent", "crypto_fng": "index"}[key]
    return RiskComponent(
        key=key,
        unit=unit,
        available=False,
        source=source,
        source_url=source_url,
    )


def unavailable_thermometer(*, failed: bool = False) -> RiskThermometerSnapshot:
    warnings: list[WarningItem] = []
    if failed:
        warnings.append(
            WarningItem(
                source="risk",
                message="Market risk readings could not be loaded.",
                i18n_key="warning.risk",
            )
        )
    return RiskThermometerSnapshot(
        components=[
            unavailable_component("vix", source="Yahoo:^VIX"),
            unavailable_component("hy_oas", source=f"FRED:{HY_OAS_SERIES}"),
            unavailable_component("crypto_fng", source="Alternative.me", source_url=FNG_PAGE),
        ],
        warnings=warnings,
    )


def parse_fear_greed(payload: object) -> tuple[float, date, str | None]:
    if not isinstance(payload, dict):
        raise ValueError("Fear & Greed payload was not an object")
    metadata = payload.get("metadata")
    if isinstance(metadata, dict) and metadata.get("error"):
        raise ValueError(f"Fear & Greed API error: {metadata.get('error')}")
    rows = payload.get("data")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Fear & Greed payload had no data")
    latest = rows[0]
    if not isinstance(latest, dict):
        raise ValueError("Fear & Greed latest row was not an object")
    raw_value = latest.get("value")
    try:
        value = float(str(raw_value).strip())
    except (TypeError, ValueError) as exc:
        raise ValueError("Fear & Greed value was not numeric") from exc
    if not 0.0 <= value <= 100.0:
        raise ValueError("Fear & Greed value was outside 0-100")
    raw_ts = latest.get("timestamp")
    try:
        stamp = datetime.fromtimestamp(int(str(raw_ts).strip()), tz=timezone.utc)
    except (TypeError, ValueError, OSError) as exc:
        raise ValueError("Fear & Greed timestamp was invalid") from exc
    official = latest.get("value_classification")
    label = str(official).strip() if official else None
    return value, stamp.date(), label or None


def _vix_component(value: float, as_of: date | None) -> RiskComponent:
    return RiskComponent(
        key="vix",
        value=value,
        unit="index",
        as_of=as_of,
        regime=classify_vix(value),
        score=vix_score(value),
        available=True,
        source="Yahoo:^VIX",
        source_url="https://finance.yahoo.com/quote/%5EVIX",
    )


def _hy_component(value: float, as_of: date | None) -> RiskComponent:
    return RiskComponent(
        key="hy_oas",
        value=value,
        unit="percent",
        as_of=as_of,
        regime=classify_hy_oas(value),
        score=hy_oas_score(value),
        available=True,
        source=f"FRED:{HY_OAS_SERIES}",
        source_url=f"https://fred.stlouisfed.org/series/{HY_OAS_SERIES}",
    )


def _fng_component(value: float, as_of: date | None, official: str | None) -> RiskComponent:
    return RiskComponent(
        key="crypto_fng",
        value=value,
        unit="index",
        as_of=as_of,
        regime=classify_fear_greed(value),
        official_label=official,
        score=fear_greed_score(value),
        available=True,
        source="Alternative.me",
        source_url=FNG_PAGE,
    )


def assemble_thermometer(components: list[RiskComponent]) -> RiskThermometerSnapshot:
    by_key = {item.key: item for item in components}
    ordered = [
        by_key.get(key) or unavailable_component(key, source=key) for key in COMPONENT_ORDER
    ]
    score = composite_score(ordered)
    warnings = [
        WarningItem(
            source=item.source or item.key,
            message=f"{item.key} reading could not be loaded.",
            i18n_key=f"warning.risk.{item.key}",
        )
        for item in ordered
        if not item.available
    ]
    return RiskThermometerSnapshot(
        components=ordered,
        composite_score=score,
        tone=classify_tone(score),
        available_count=sum(1 for item in ordered if item.available),
        warnings=warnings,
    )


async def _load_vix(client: httpx.AsyncClient) -> RiskComponent:
    try:
        series = await fetch_yahoo_chart(client, VIX_SYMBOL)
        value = series.regular_market_price
        as_of = series.regular_market_time.date() if series.regular_market_time else None
        if value is None and series.bars:
            value = series.bars[-1].close
            as_of = as_of or series.bars[-1].date
        if value is None:
            raise ValueError("No usable VIX price in chart payload")
        return _vix_component(float(value), as_of)
    except (FetchError, ValueError, KeyError, TypeError):
        return unavailable_component("vix", source="Yahoo:^VIX")


async def _load_hy_oas(client: httpx.AsyncClient) -> RiskComponent:
    try:
        observations = await fetch_fred_series(client, HY_OAS_SERIES)
        latest = latest_observation(observations)
        if latest is None:
            raise ValueError("HY OAS series had no valid observations")
        return _hy_component(latest.value, latest.date)
    except (FetchError, ValueError, KeyError, TypeError):
        return unavailable_component("hy_oas", source=f"FRED:{HY_OAS_SERIES}")


async def _load_fear_greed(client: httpx.AsyncClient) -> RiskComponent:
    try:
        payload = await get_json(client, FNG_URL, params={"limit": "2"})
        value, as_of, official = parse_fear_greed(payload)
        return _fng_component(value, as_of, official)
    except (FetchError, ValueError, KeyError, TypeError):
        return unavailable_component(
            "crypto_fng",
            source="Alternative.me",
            source_url=FNG_PAGE,
        )


async def load_risk_thermometer(client: httpx.AsyncClient) -> RiskThermometerSnapshot:
    """Fetch the three public risk signals. One failure leaves the others intact."""
    try:
        vix, hy_oas, fear_greed = await asyncio.gather(
            _load_vix(client),
            _load_hy_oas(client),
            _load_fear_greed(client),
        )
    except Exception:
        return unavailable_thermometer(failed=True)
    return assemble_thermometer([vix, hy_oas, fear_greed])
