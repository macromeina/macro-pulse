"""MACD and volume-price readings from the daily bars already used for returns.

Volume and 20-day relative volume stay in ``yahoo.compute_volume_stats``.
Relative volume is the volume multiple (量比 / 量倍). This module does not
recalculate it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from macro_pulse.yahoo import ChartSeries

MacdState = Literal["cross_up", "cross_down", "bull", "bear", "flat"]
VolumePriceState = Literal[
    "price_up_vol_up",
    "price_up_vol_down",
    "price_up_vol_flat",
    "price_down_vol_up",
    "price_down_vol_down",
    "price_down_vol_flat",
    "price_flat_vol_up",
    "price_flat_vol_down",
    "price_flat_vol_flat",
]

MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9
# A 1-day move smaller than this is flat, matching a 0.00% print at two decimals.
PRICE_FLAT_PCT = 0.005
_HISTOGRAM_FLAT = 1e-12

MACD_STATES = ("cross_up", "cross_down", "bull", "bear", "flat")
VOLUME_PRICE_STATES = (
    "price_up_vol_up",
    "price_up_vol_down",
    "price_up_vol_flat",
    "price_down_vol_up",
    "price_down_vol_down",
    "price_down_vol_flat",
    "price_flat_vol_up",
    "price_flat_vol_down",
    "price_flat_vol_flat",
)


def ema(values: list[float], period: int) -> list[float | None]:
    """EMA seeded with the SMA of the first ``period`` values.

    Leading entries are ``None`` until the seed exists. ``period`` is the
    standard 2 / (period + 1) smoothing constant used by MACD(12, 26, 9).
    """
    if period < 1:
        raise ValueError("period must be positive")
    out: list[float | None] = [None] * len(values)
    if len(values) < period:
        return out
    smoothing = 2.0 / (period + 1.0)
    previous = sum(values[:period]) / period
    out[period - 1] = previous
    for index in range(period, len(values)):
        previous = values[index] * smoothing + previous * (1.0 - smoothing)
        out[index] = previous
    return out


def macd_state(histogram: float, previous: float | None) -> MacdState:
    """Bullish or bearish histogram, with a cross on the bar the sign flips."""
    if abs(histogram) < _HISTOGRAM_FLAT:
        return "flat"
    if previous is not None and previous <= 0 < histogram:
        return "cross_up"
    if previous is not None and previous >= 0 > histogram:
        return "cross_down"
    if histogram > 0:
        return "bull"
    return "bear"


@dataclass(frozen=True)
class MacdReading:
    macd: float | None = None
    signal: float | None = None
    histogram: float | None = None
    state: MacdState | None = None


def compute_macd(
    closes: list[float],
    fast: int = MACD_FAST,
    slow: int = MACD_SLOW,
    signal: int = MACD_SIGNAL,
) -> MacdReading:
    """Latest MACD line, signal line, histogram, and state.

    Returns nulls when there are not enough closes for a signal value.
    MACD(12, 26, 9) needs 34 closes because each EMA is seeded with an SMA.
    """
    if fast < 1 or slow <= fast or signal < 1:
        raise ValueError("MACD requires 1 <= fast < slow and a positive signal")
    if len(closes) < slow:
        return MacdReading()
    fast_ema = ema(closes, fast)
    slow_ema = ema(closes, slow)
    macd_line = [
        fast_value - slow_value
        for fast_value, slow_value in zip(fast_ema, slow_ema, strict=True)
        if fast_value is not None and slow_value is not None
    ]
    if len(macd_line) < signal:
        return MacdReading()
    signal_line = ema(macd_line, signal)
    last = len(macd_line) - 1
    signal_value = signal_line[last]
    if signal_value is None:
        return MacdReading()
    histogram = macd_line[last] - signal_value
    previous_histogram = None
    previous_signal = signal_line[last - 1] if last else None
    if previous_signal is not None:
        previous_histogram = macd_line[last - 1] - previous_signal
    return MacdReading(
        macd=round(macd_line[last], 6),
        signal=round(signal_value, 6),
        histogram=round(histogram, 6),
        state=macd_state(histogram, previous_histogram),
    )


def price_direction(change_1d_pct: float | None) -> Literal["up", "down", "flat"] | None:
    if change_1d_pct is None:
        return None
    if abs(change_1d_pct) < PRICE_FLAT_PCT:
        return "flat"
    if change_1d_pct > 0:
        return "up"
    return "down"


def volume_direction(
    latest: float | None, prior: float | None
) -> Literal["up", "down", "flat"] | None:
    if latest is None or prior is None:
        return None
    if latest > prior:
        return "up"
    if latest < prior:
        return "down"
    return "flat"


def volume_price_state(
    change_1d_pct: float | None,
    latest_volume: float | None,
    prior_volume: float | None,
) -> VolumePriceState | None:
    """Pair the 1-day price move with volume versus the prior session.

    This is the 量价 reading. It uses the latest volume already chosen for the
    volume column and does not invent a second volume series.
    """
    price = price_direction(change_1d_pct)
    volume = volume_direction(latest_volume, prior_volume)
    if price is None or volume is None:
        return None
    return f"price_{price}_vol_{volume}"


def _last_bar_is_current_session(series: ChartSeries) -> bool:
    if not series.bars:
        return False
    if series.regular_market_time is None:
        return True
    return series.bars[-1].date == series.regular_market_time.date()


def indicator_closes(series: ChartSeries) -> list[float]:
    """Daily closes, with the latest print replacing or extending the last bar."""
    closes = [bar.close for bar in series.bars]
    price = series.regular_market_price
    if price is None:
        return closes
    if not closes:
        return [price]
    if _last_bar_is_current_session(series):
        closes[-1] = price
        return closes
    closes.append(price)
    return closes


def prior_session_volume(series: ChartSeries) -> float | None:
    """Volume of the session before the one that supplied the latest volume."""
    if not series.bars:
        return None
    if _last_bar_is_current_session(series):
        earlier = series.bars[:-1]
    else:
        earlier = series.bars
    for bar in reversed(earlier):
        if bar.volume is not None:
            return bar.volume
    return None


@dataclass(frozen=True)
class TradingIndicators:
    macd: float | None = None
    macd_signal: float | None = None
    macd_histogram: float | None = None
    macd_state: MacdState | None = None
    volume_price: VolumePriceState | None = None


def compute_trading_indicators(
    series: ChartSeries,
    change_1d_pct: float | None,
    latest_volume: float | None,
) -> TradingIndicators:
    """MACD and volume-price for one chart.

    ``latest_volume`` is the value from ``compute_volume_stats`` so the
    volume-price reading uses the same print as the volume column.
    """
    reading = compute_macd(indicator_closes(series))
    return TradingIndicators(
        macd=reading.macd,
        macd_signal=reading.signal,
        macd_histogram=reading.histogram,
        macd_state=reading.state,
        volume_price=volume_price_state(
            change_1d_pct,
            latest_volume,
            prior_session_volume(series),
        ),
    )


def macd_tone(state: str | None) -> str:
    if state in {"cross_up", "bull"}:
        return "up"
    if state in {"cross_down", "bear"}:
        return "down"
    if state == "flat":
        return "flat"
    return ""


def volume_price_tone(state: str | None) -> str:
    if state == "price_up_vol_up":
        return "up"
    if state == "price_down_vol_up":
        return "down"
    if state in VOLUME_PRICE_STATES:
        return "flat"
    return ""
