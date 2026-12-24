"""Yahoo Finance chart parsing and return math."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from macro_pulse.yahoo import (
    ChartSeries,
    PriceBar,
    compute_returns,
    compute_volume_stats,
    parse_yahoo_chart,
    pct_change,
)
from tests.conftest import yahoo_chart_payload


def test_pct_change_handles_missing_and_zero() -> None:
    assert pct_change(110.0, 100.0) == pytest.approx(10.0)
    assert pct_change(None, 100.0) is None
    assert pct_change(110.0, 0.0) is None


def test_parse_yahoo_chart_skips_null_closes() -> None:
    payload = yahoo_chart_payload(
        "TEST",
        [100.0, None, 102.0],
        start=date(2026, 12, 15),
        price=102.5,
    )
    series = parse_yahoo_chart(payload, "TEST")
    assert [bar.close for bar in series.bars] == [100.0, 102.0]
    assert series.regular_market_price == 102.5
    assert series.currency == "USD"
    assert series.chart_previous_close is None


def test_parse_yahoo_chart_currency_fallback_for_asian_listings() -> None:
    payload = yahoo_chart_payload("9984.T", [9420.0], price=9420.0, currency="")
    payload["chart"]["result"][0]["meta"].pop("currency")
    series = parse_yahoo_chart(payload, "9984.T")
    assert series.currency == "JPY"

    kr_payload = yahoo_chart_payload("000660.KS", [185000.0], price=185000.0, currency="")
    kr_payload["chart"]["result"][0]["meta"]["currency"] = None
    kr_series = parse_yahoo_chart(kr_payload, "000660.KS")
    assert kr_series.currency == "KRW"
    assert series.bars[0].volume == 1_200_000.0

    hk_payload = yahoo_chart_payload("0700.HK", [349.4], price=349.4, currency="")
    hk_payload["chart"]["result"][0]["meta"].pop("currency")
    hk_series = parse_yahoo_chart(hk_payload, "0700.HK")
    assert hk_series.currency == "HKD"


def test_parse_yahoo_chart_error_payload() -> None:
    payload = {"chart": {"result": None, "error": {"code": "Not Found", "description": "No data"}}}
    try:
        parse_yahoo_chart(payload, "NOPE")
    except ValueError as exc:
        assert "No data" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_hk_session_date_uses_hong_kong_bars_not_the_us_close() -> None:
    """HK cash bars are stamped at 09:30 HKT and the close is 16:00 HKT.

    Both fall on the same UTC calendar date as the Hong Kong session, which is
    the same pattern as Tokyo (.T) and Korea (.KS). 1D must use the prior HK
    session, not a 21:00 UTC US close.
    """
    prior_open = int(datetime(2026, 12, 18, 1, 30, tzinfo=timezone.utc).timestamp())
    session_open = int(datetime(2026, 12, 19, 1, 30, tzinfo=timezone.utc).timestamp())
    session_close = int(datetime(2026, 12, 19, 8, 8, tzinfo=timezone.utc).timestamp())
    payload = {
        "chart": {
            "result": [
                {
                    "meta": {
                        "currency": "HKD",
                        "symbol": "0700.HK",
                        "exchangeTimezoneName": "Asia/Hong_Kong",
                        "regularMarketPrice": 110.0,
                        "regularMarketTime": session_close,
                        "regularMarketVolume": 2_000_000,
                    },
                    "timestamp": [prior_open, session_open],
                    "indicators": {
                        "quote": [
                            {
                                "close": [100.0, 105.0],
                                "volume": [1_000_000.0, 2_000_000.0],
                            }
                        ]
                    },
                }
            ],
            "error": None,
        }
    }
    series = parse_yahoo_chart(payload, "0700.HK")
    assert series.currency == "HKD"
    assert [bar.date for bar in series.bars] == [date(2026, 12, 18), date(2026, 12, 19)]
    assert series.regular_market_time == datetime(2026, 12, 19, 8, 8, tzinfo=timezone.utc)
    stats = compute_returns(series)
    assert stats["price"] == 110.0
    assert stats["change_1d_pct"] == pct_change(110.0, 100.0)
    volume = compute_volume_stats(series, window=2)
    assert volume["volume"] == 2_000_000.0
    assert volume["rel_volume"] == round(2_000_000.0 / 1_500_000.0, 4)


def test_compute_returns_1d_5d_1m_ytd() -> None:
    # Build a deterministic path:
    # 2025-12-31 close 100 (YTD anchor)
    # then 40 sessions climbing by 1, last close 140, live price 141.
    bars = [
        PriceBar(date=date(2025, 12, 31), close=100.0, timestamp=1),
    ]
    start = date(2026, 11, 10)
    for i in range(40):
        day = date.fromordinal(start.toordinal() + i)
        bars.append(PriceBar(date=day, close=101.0 + i, timestamp=10 + i))

    series = ChartSeries(
        symbol="TEST",
        currency="USD",
        regular_market_price=141.0,
        regular_market_time=datetime(2026, 12, 19, 21, 0, tzinfo=timezone.utc),
        bars=bars,
    )
    stats = compute_returns(series)
    assert stats["price"] == 141.0
    # last bar date is 2026-12-19, so 1D uses previous close 139
    assert stats["change_1d_pct"] == pct_change(141.0, 139.0)
    # 5 observations back from last bar: last index 40, 5 back is index 35 -> close 135? 
    # bars: index 0 = 100, index 1 = 101 (i=0), ..., index 40 = 140 (i=39)
    # 5D prior is bars[-6] = index 35 = 101 + 34 = 135
    assert stats["change_5d_pct"] == pct_change(141.0, 135.0)
    # 1M lookback: latest_date - 30 days = 2026-11-19, close on that day
    assert stats["change_1m_pct"] is not None
    assert stats["change_ytd_pct"] == pct_change(141.0, 100.0)
