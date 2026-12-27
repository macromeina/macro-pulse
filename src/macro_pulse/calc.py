"""Yield-curve, liquidity, and formatting calculations."""

from __future__ import annotations

from datetime import date, timedelta

from macro_pulse.constants import CURVE_FLAT_BAND_PCT, FX_PAIR_DIGITS
from macro_pulse.fred import Observation, observation_on_or_before
from macro_pulse.models import CurveStatus


def bps_change(latest: float | None, prior: float | None) -> float | None:
    if latest is None or prior is None:
        return None
    return round((latest - prior) * 100.0, 1)


def curve_status(spread_10y2y: float | None) -> CurveStatus | None:
    if spread_10y2y is None:
        return None
    if spread_10y2y < 0:
        return "Inverted"
    if spread_10y2y < CURVE_FLAT_BAND_PCT:
        return "Flat"
    return "Normal"


def net_liquidity_billions(
    walcl_millions: float | None,
    tga_millions: float | None,
    rrp_billions: float | None,
) -> float | None:
    if walcl_millions is None or tga_millions is None or rrp_billions is None:
        return None
    walcl_billions = walcl_millions / 1_000.0
    tga_billions = tga_millions / 1_000.0
    return walcl_billions - tga_billions - rrp_billions


def aligned_net_liquidity(
    walcl: list[Observation],
    tga: list[Observation],
    rrp: list[Observation],
    as_of: date,
) -> float | None:
    walcl_obs = observation_on_or_before(walcl, as_of)
    tga_obs = observation_on_or_before(tga, as_of)
    rrp_obs = observation_on_or_before(rrp, as_of)
    if walcl_obs is None or tga_obs is None or rrp_obs is None:
        return None
    return net_liquidity_billions(walcl_obs.value, tga_obs.value, rrp_obs.value)


def liquidity_delta(
    latest: float | None,
    prior: float | None,
) -> tuple[float | None, float | None]:
    if latest is None or prior is None:
        return None, None
    change = latest - prior
    pct = None if prior == 0 else (change / prior) * 100.0
    return change, pct


def lookback_date(as_of: date, days: int) -> date:
    return as_of - timedelta(days=days)


def format_number(value: float | None, digits: int = 2, suffix: str = "") -> str:
    if value is None:
        return "N/A"
    return f"{value:,.{digits}f}{suffix}"


def fx_price_digits(label: str) -> int:
    """USD/JPY uses 2 decimals; other major pairs use 4."""
    return FX_PAIR_DIGITS.get(label, 4)


def format_fx_price(value: float | None, label: str) -> str:
    return format_number(value, fx_price_digits(label))


def format_signed(value: float | None, digits: int = 2, suffix: str = "") -> str:
    if value is None:
        return "N/A"
    return f"{value:+,.{digits}f}{suffix}"


def format_date(value: date | None) -> str:
    return value.isoformat() if value else "N/A"


def format_volume(value: float | None) -> str:
    if value is None:
        return "N/A"
    magnitude = abs(value)
    if magnitude >= 1_000_000_000:
        return f"{value / 1_000_000_000:.1f}B"
    if magnitude >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if magnitude >= 1_000:
        return f"{value / 1_000:.1f}K"
    return f"{value:.0f}"


def format_rel_volume(value: float | None) -> str:
    if value is None:
        return "N/A"
    return f"{value:.2f}x"


def format_macd(value: float | None) -> str:
    """Signed MACD histogram, with fewer decimals as the value gets larger."""
    if value is None:
        return "N/A"
    magnitude = abs(value)
    if magnitude >= 100:
        digits = 1
    elif magnitude >= 1:
        digits = 2
    else:
        digits = 3
    return f"{value:+,.{digits}f}"


def macd_histogram_pct(histogram: float | None, price: float | None) -> float | None:
    """Histogram as a percent of last price, for names at different price levels."""
    if histogram is None or price is None or price <= 0:
        return None
    return (histogram / price) * 100.0


def format_macd_hist_pct(value: float | None) -> str:
    """Signed histogram percent of price, always two decimal places."""
    if value is None:
        return "N/A"
    return f"{value:+.2f}%"


def resolve_currency(symbol: str, currency: str | None) -> str:
    if currency:
        return currency.upper()
    upper = symbol.upper()
    if upper.endswith(".T"):
        return "JPY"
    if upper.endswith(".KS"):
        return "KRW"
    if upper.endswith(".HK"):
        return "HKD"
    return "USD"


def format_listing_price(
    price: float | None,
    currency: str | None = None,
    symbol: str = "",
) -> str:
    if price is None:
        return "N/A"
    resolved = resolve_currency(symbol, currency)
    if resolved == "JPY":
        return f"¥{price:,.0f} JPY"
    if resolved == "KRW":
        return f"₩{price:,.0f} KRW"
    if resolved == "HKD":
        return f"HK${price:,.2f} HKD"
    if resolved != "USD":
        return f"{price:,.2f} {resolved}"
    return f"{price:,.2f}"
