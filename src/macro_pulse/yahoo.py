"""Yahoo Finance public chart endpoint parser and return math."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote

import httpx

from macro_pulse.constants import USER_AGENT, YAHOO_CHART_URL
from macro_pulse.http import FetchError, get_json


class YahooChartCache:
    """Deduplicate in-flight Yahoo chart fetches for one brief build."""

    def __init__(self) -> None:
        self._tasks: dict[str, asyncio.Task[ChartSeries]] = {}

    async def get(self, client: httpx.AsyncClient, symbol: str) -> ChartSeries:
        task = self._tasks.get(symbol)
        if task is None:
            task = asyncio.create_task(fetch_yahoo_chart(client, symbol))
            self._tasks[symbol] = task
        return await task


@dataclass(frozen=True)
class PriceBar:
    date: date
    close: float
    timestamp: int
    volume: float | None = None


@dataclass(frozen=True)
class ChartSeries:
    symbol: str
    currency: str | None
    regular_market_price: float | None
    regular_market_time: datetime | None
    bars: list[PriceBar]
    regular_market_volume: float | None = None
    chart_previous_close: float | None = None


def parse_yahoo_chart(payload: dict[str, Any], symbol: str) -> ChartSeries:
    chart = payload.get("chart") if isinstance(payload, dict) else None
    if not isinstance(chart, dict):
        raise ValueError(f"Yahoo chart payload for {symbol} was not an object")

    error = chart.get("error")
    if error:
        description = error.get("description") if isinstance(error, dict) else str(error)
        raise ValueError(f"Yahoo chart error for {symbol}: {description}")

    results = chart.get("result") or []
    if not results:
        raise ValueError(f"Yahoo chart returned no result for {symbol}")

    result = results[0]
    meta = result.get("meta") or {}
    timestamps = result.get("timestamp") or []
    quote = ((result.get("indicators") or {}).get("quote") or [{}])[0]
    closes = quote.get("close") or []
    volumes = quote.get("volume") or []

    bars: list[PriceBar] = []
    for index, (ts, close) in enumerate(zip(timestamps, closes, strict=False)):
        if close is None:
            continue
        volume = None
        if index < len(volumes) and volumes[index] is not None:
            volume = float(volumes[index])
        bar_dt = datetime.fromtimestamp(int(ts), tz=timezone.utc)
        bars.append(
            PriceBar(
                date=bar_dt.date(),
                close=float(close),
                timestamp=int(ts),
                volume=volume,
            )
        )

    market_time = None
    raw_time = meta.get("regularMarketTime")
    if raw_time is not None:
        market_time = datetime.fromtimestamp(int(raw_time), tz=timezone.utc)

    price = meta.get("regularMarketPrice")
    raw_volume = meta.get("regularMarketVolume")
    raw_previous = meta.get("chartPreviousClose")
    if raw_previous is None:
        raw_previous = meta.get("previousClose")
    resolved_symbol = str(meta.get("symbol") or symbol)
    raw_currency = meta.get("currency")
    currency = str(raw_currency).upper() if raw_currency else None
    if not currency:
        candidates = (resolved_symbol.upper(), symbol.upper())
        if any(item.endswith(".T") for item in candidates):
            currency = "JPY"
        elif any(item.endswith(".KS") for item in candidates):
            currency = "KRW"
        elif any(item.endswith(".HK") for item in candidates):
            currency = "HKD"
        else:
            currency = "USD"
    return ChartSeries(
        symbol=resolved_symbol,
        currency=currency,
        regular_market_price=float(price) if price is not None else None,
        regular_market_time=market_time,
        bars=bars,
        regular_market_volume=float(raw_volume) if raw_volume is not None else None,
        chart_previous_close=float(raw_previous) if raw_previous is not None else None,
    )


async def fetch_yahoo_chart(client: httpx.AsyncClient, symbol: str) -> ChartSeries:
    encoded = quote(symbol, safe="")
    url = YAHOO_CHART_URL.format(symbol=encoded)
    payload = await get_json(
        client,
        url,
        params={"range": "1y", "interval": "1d"},
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    if not isinstance(payload, dict):
        raise FetchError(f"Yahoo chart returned a non-object payload for {symbol}")
    return parse_yahoo_chart(payload, symbol)


def pct_change(latest: float | None, prior: float | None) -> float | None:
    if latest is None or prior is None or prior == 0:
        return None
    return round((latest / prior - 1.0) * 100.0, 4)


def close_on_or_before(bars: list[PriceBar], as_of: date) -> float | None:
    chosen: float | None = None
    for bar in bars:
        if bar.date <= as_of:
            chosen = bar.close
        else:
            break
    return chosen


def compute_returns(series: ChartSeries) -> dict[str, float | None]:
    """Compute 1D / 5D / 1M / YTD percent changes from daily closes."""
    bars = series.bars
    latest_price = series.regular_market_price
    if latest_price is None and bars:
        latest_price = bars[-1].close

    latest_date = bars[-1].date if bars else None
    if series.regular_market_time is not None:
        latest_date = series.regular_market_time.date()

    prior_1d = None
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

    prior_5d = bars[-6].close if len(bars) >= 6 else None

    prior_1m = None
    prior_ytd = None
    if latest_date is not None:
        prior_1m = close_on_or_before(bars, latest_date - timedelta(days=30))
        year_end = date(latest_date.year - 1, 12, 31)
        prior_ytd = close_on_or_before(bars, year_end)

    return {
        "price": latest_price,
        "change_1d_pct": pct_change(latest_price, prior_1d),
        "change_5d_pct": pct_change(latest_price, prior_5d),
        "change_1m_pct": pct_change(latest_price, prior_1m),
        "change_ytd_pct": pct_change(latest_price, prior_ytd),
    }


def sparkline_series(
    series: ChartSeries, points: int = 30
) -> tuple[list[date], list[float]]:
    """Return aligned sparkline dates and closes. Short series stay short."""
    dates = [bar.date for bar in series.bars]
    closes = [bar.close for bar in series.bars]
    if series.regular_market_price is not None:
        if not closes or closes[-1] != series.regular_market_price:
            stamp = (
                series.regular_market_time.date()
                if series.regular_market_time is not None
                else (dates[-1] if dates else date.today())
            )
            dates.append(stamp)
            closes.append(series.regular_market_price)
    if points > 0 and len(closes) > points:
        return dates[-points:], closes[-points:]
    return dates, closes


def sparkline_closes(series: ChartSeries, points: int = 30) -> list[float]:
    """Return the latest daily closes for a compact sparkline. Short series stay short."""
    return sparkline_series(series, points)[1]


def compute_volume_stats(series: ChartSeries, window: int = 20) -> dict[str, float | None]:
    """Latest daily volume, 20-day average volume, and relative volume."""
    volumes = [bar.volume for bar in series.bars if bar.volume is not None]
    latest = series.regular_market_volume
    if latest is None and series.bars:
        latest = series.bars[-1].volume
    if latest is None and volumes:
        latest = volumes[-1]

    average = None
    rel_volume = None
    if len(volumes) >= window:
        sample = volumes[-window:]
        average = sum(sample) / float(window)
        if latest is not None and average:
            rel_volume = round(latest / average, 4)
    return {
        "volume": latest,
        "avg_volume_20d": average,
        "rel_volume": rel_volume,
    }
