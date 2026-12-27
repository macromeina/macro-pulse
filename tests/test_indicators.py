"""MACD and volume-price calculations."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from macro_pulse.calc import format_macd, format_macd_hist_pct, macd_histogram_pct
from macro_pulse.i18n import STRINGS
from macro_pulse.indicators import (
    MACD_FAST,
    MACD_SIGNAL,
    MACD_SLOW,
    MACD_STATES,
    PRICE_FLAT_PCT,
    VOLUME_PRICE_STATES,
    MacdReading,
    compute_macd,
    compute_trading_indicators,
    ema,
    indicator_closes,
    macd_state,
    macd_tone,
    price_direction,
    prior_session_volume,
    volume_direction,
    volume_price_state,
    volume_price_tone,
)
from macro_pulse.yahoo import ChartSeries, PriceBar, compute_volume_stats


def test_ema_is_seeded_with_the_simple_average() -> None:
    series = ema([1, 2, 3, 4, 5], 3)
    assert series[:2] == [None, None]
    assert series[2] == 2
    assert series[3] == 3
    assert series[4] == 4
    assert ema([1, 2], 3) == [None, None]


def test_ema_rejects_a_non_positive_period() -> None:
    with pytest.raises(ValueError, match="positive"):
        ema([1.0, 2.0], 0)


def test_macd_needs_a_full_signal_window() -> None:
    short = compute_macd([float(value) for value in range(MACD_SLOW + MACD_SIGNAL - 2)])
    assert short == MacdReading()
    assert compute_macd([]) == MacdReading()


def test_macd_of_a_flat_series_is_flat() -> None:
    reading = compute_macd([50.0] * 40)
    assert reading.state == "flat"
    assert reading.macd == 0
    assert reading.signal == 0
    assert reading.histogram == 0


def test_macd_histogram_matches_line_minus_signal() -> None:
    closes = [100 + index * 0.8 + (3 if index % 7 == 0 else 0) for index in range(60)]
    reading = compute_macd(closes)
    assert reading.macd is not None
    assert reading.signal is not None
    assert reading.histogram is not None
    assert reading.state in MACD_STATES
    assert reading.histogram == round(reading.macd - reading.signal, 6)


def test_macd_cross_up_and_cross_down() -> None:
    assert macd_state(0.2, -0.1) == "cross_up"
    assert macd_state(0.2, 0.0) == "cross_up"
    assert macd_state(-0.2, 0.1) == "cross_down"
    assert macd_state(-0.2, 0.0) == "cross_down"
    assert macd_state(0.4, 0.2) == "bull"
    assert macd_state(-0.4, -0.2) == "bear"
    assert macd_state(0.0, -0.2) == "flat"
    assert macd_state(0.2, None) == "bull"


def test_macd_periods_are_the_standard_triple() -> None:
    assert (MACD_FAST, MACD_SLOW, MACD_SIGNAL) == (12, 26, 9)
    with pytest.raises(ValueError, match="MACD"):
        compute_macd([1.0] * 40, fast=26, slow=12, signal=9)


def test_price_and_volume_directions() -> None:
    assert price_direction(None) is None
    assert price_direction(0) == "flat"
    assert price_direction(PRICE_FLAT_PCT - 0.0001) == "flat"
    assert price_direction(-PRICE_FLAT_PCT + 0.0001) == "flat"
    assert price_direction(PRICE_FLAT_PCT) == "up"
    assert price_direction(-PRICE_FLAT_PCT) == "down"
    assert volume_direction(None, 1) is None
    assert volume_direction(1, None) is None
    assert volume_direction(2, 1) == "up"
    assert volume_direction(1, 2) == "down"
    assert volume_direction(2, 2) == "flat"


def test_volume_price_uses_the_same_latest_volume() -> None:
    assert volume_price_state(1.2, 200, 100) == "price_up_vol_up"
    assert volume_price_state(1.2, 50, 100) == "price_up_vol_down"
    assert volume_price_state(1.2, 100, 100) == "price_up_vol_flat"
    assert volume_price_state(-1.2, 200, 100) == "price_down_vol_up"
    assert volume_price_state(-1.2, 50, 100) == "price_down_vol_down"
    assert volume_price_state(-1.2, 100, 100) == "price_down_vol_flat"
    assert volume_price_state(0.0, 200, 100) == "price_flat_vol_up"
    assert volume_price_state(0.0, 50, 100) == "price_flat_vol_down"
    assert volume_price_state(0.0, 100, 100) == "price_flat_vol_flat"
    assert volume_price_state(None, 200, 100) is None
    assert volume_price_state(1.2, None, 100) is None
    assert volume_price_state(1.2, 200, None) is None
    assert set(VOLUME_PRICE_STATES) == {
        "price_up_vol_up",
        "price_up_vol_down",
        "price_up_vol_flat",
        "price_down_vol_up",
        "price_down_vol_down",
        "price_down_vol_flat",
        "price_flat_vol_up",
        "price_flat_vol_down",
        "price_flat_vol_flat",
    }


def test_volume_price_labels_exist_in_both_languages() -> None:
    for state in VOLUME_PRICE_STATES:
        assert STRINGS["en"][f"vp.{state}"]
        assert STRINGS["zh"][f"vp.{state}"]
    for state in MACD_STATES:
        assert STRINGS["en"][f"macd.{state}"]
        assert STRINGS["zh"][f"macd.{state}"]
    assert "量倍" in STRINGS["zh"]["tech.note"]
    assert "volume multiple" in STRINGS["en"]["tech.note"]


def test_tones_follow_confirmation_and_histogram_sign() -> None:
    assert macd_tone("bull") == "up"
    assert macd_tone("cross_up") == "up"
    assert macd_tone("bear") == "down"
    assert macd_tone("cross_down") == "down"
    assert macd_tone("flat") == "flat"
    assert macd_tone(None) == ""
    assert volume_price_tone("price_up_vol_up") == "up"
    assert volume_price_tone("price_down_vol_up") == "down"
    assert volume_price_tone("price_up_vol_down") == "flat"
    assert volume_price_tone("price_down_vol_down") == "flat"
    assert volume_price_tone(None) == ""


def test_format_macd_scales_decimals() -> None:
    assert format_macd(None) == "N/A"
    assert format_macd(0.42) == "+0.420"
    assert format_macd(-0.18) == "-0.180"
    assert format_macd(1.2) == "+1.20"
    assert format_macd(182.46) == "+182.5"
    assert format_macd(1200) == "+1,200.0"


def test_macd_histogram_pct_normalizes_by_price() -> None:
    assert macd_histogram_pct(0.42, 120.5) == pytest.approx(0.42 / 120.5 * 100)
    assert macd_histogram_pct(-0.18, 228.0) == pytest.approx(-0.18 / 228.0 * 100)
    assert macd_histogram_pct(None, 120.5) is None
    assert macd_histogram_pct(0.42, None) is None
    assert macd_histogram_pct(0.42, 0) is None
    assert macd_histogram_pct(0.42, -10) is None
    assert format_macd_hist_pct(None) == "N/A"
    assert format_macd_hist_pct(macd_histogram_pct(0.42, 120.5)) == "+0.35%"
    assert format_macd_hist_pct(macd_histogram_pct(-0.18, 228.0)) == "-0.08%"
    assert format_macd_hist_pct(2.45) == "+2.45%"
    assert format_macd_hist_pct(-2.45) == "-2.45%"


def _series(
    closes: list[float],
    volumes: list[float],
    *,
    price: float | None = None,
    market_volume: float | None = None,
    market_time: datetime | None = None,
) -> ChartSeries:
    bars = [
        PriceBar(
            date=date(2026, 1, 1) + timedelta(days=index),
            close=close,
            timestamp=index,
            volume=volume,
        )
        for index, (close, volume) in enumerate(zip(closes, volumes, strict=True))
    ]
    return ChartSeries(
        symbol="NVDA",
        currency="USD",
        regular_market_price=price if price is not None else closes[-1],
        regular_market_time=market_time,
        bars=bars,
        regular_market_volume=market_volume,
    )


def test_prior_volume_is_the_previous_session_when_today_is_in_the_bars() -> None:
    series = _series([10, 11, 12], [100, 110, 90], market_volume=90)
    assert prior_session_volume(series) == 110
    assert indicator_closes(series) == [10, 11, 12]


def test_prior_volume_is_the_last_bar_when_today_is_not_in_the_bars() -> None:
    series = _series(
        [10, 11],
        [100, 110],
        price=12,
        market_volume=40,
        market_time=datetime(2026, 1, 5, 15, tzinfo=timezone.utc),
    )
    assert prior_session_volume(series) == 110
    assert indicator_closes(series) == [10, 11, 12]


def test_trading_indicators_reuse_the_volume_stat_print() -> None:
    closes = [100.0 + index for index in range(40)]
    volumes = [1_000.0] * 39 + [2_500.0]
    series = _series(closes, volumes, price=closes[-1] + 2, market_volume=2_500.0)
    stats = compute_volume_stats(series)
    reading = compute_trading_indicators(series, change_1d_pct=1.5, latest_volume=stats["volume"])
    assert stats["volume"] == 2_500.0
    assert stats["rel_volume"] is not None
    assert reading.volume_price == "price_up_vol_up"
    direct = compute_macd(indicator_closes(series))
    assert reading.macd == direct.macd
    assert reading.macd_histogram == direct.histogram
    assert reading.macd_state == direct.state
    assert reading.macd_state in MACD_STATES
