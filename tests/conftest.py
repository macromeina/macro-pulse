"""Shared fixtures and HTTP mocks for macro-pulse tests."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest
import respx
from httpx import Response

from macro_pulse.constants import (
    BREAKEVEN_SERIES,
    HY_OAS_SERIES,
    OPENROUTER_MODELS_URL,
    REAL_YIELD_SERIES,
)

FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv"
ALFRED_CSV = "https://alfred.stlouisfed.org/graph/alfredgraph.csv"
YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart/"
BLS_ICS = "https://www.bls.gov/schedule/news_release/bls.ics"
FOMC_JSON = "https://www.federalreserve.gov/json/calendar.json"
FOMC_HTML = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
BEA_FULL = "https://www.bea.gov/news/schedule/full"
BEA_NEXT = "https://www.bea.gov/news/schedule/next-year"
CENSUS_LIST = "https://www.census.gov/economic-indicators/calendar-listview.html"
CENSUS_RETAIL = "https://www.census.gov/retail/release_schedule.html"
NEWS_FEED_RE = (
    r"https://("
    r"feeds\.bbci\.co\.uk/news/business/rss\.xml|"
    r"www\.cnbc\.com/id/100727362/device/rss/rss\.html|"
    r"search\.cnbc\.com/rs/search/combinedcms/view\.xml\?.*|"
    r"news\.google\.com/rss/search\?.*|"
    r"www\.investing\.com/rss/news\.rss|"
    r"www\.federalreserve\.gov/feeds/press_all\.xml|"
    r"www\.ecb\.europa\.eu/rss/press\.html"
    r")"
)


def news_rss_xml(*, published: str | None = None) -> str:
    stamp = published or datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT")
    items = (
        (
            "Chip stocks fall after House passes bill tightening AI export controls",
            "ASML warned US legislation could limit chip-tool servicing in China.",
            "https://www.cnbc.com/example/chip-export-controls.html",
            "CNBC",
        ),
        (
            "Dollar steadies ahead of this week's US inflation data",
            "The dollar held steady as traders waited for the next U.S. inflation report.",
            "https://www.reuters.com/example/dollar-inflation.html",
            "Reuters",
        ),
        (
            "Several tankers hit off Iraq and UAE in latest Gulf escalation",
            "Attacks on tankers near Iraq and the UAE raised fresh concerns for Gulf oil shipping.",
            "https://www.investing.com/example/gulf-tankers.html",
            "Investing.com",
        ),
        (
            "You could have over $400 in unused perks hiding in your subscriptions",
            "Time to check whether those recurring charges are worth it.",
            "https://www.marketwatch.com/example/perks.html",
            "MarketWatch",
        ),
    )
    body = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        "<rss version=\"2.0\"><channel><title>Fixture markets</title>",
    ]
    for title, desc, link, source in items:
        body.append(
            "<item>"
            f"<title>{title}</title>"
            f"<description>{desc}</description>"
            f"<link>{link}</link>"
            f"<pubDate>{stamp}</pubDate>"
            f"<source>{source}</source>"
            "</item>"
        )
    body.append("</channel></rss>")
    return "".join(body)


def fred_csv(series_id: str, rows: list[tuple[str, str]]) -> str:
    lines = [f"observation_date,{series_id}"]
    lines.extend(f"{day},{value}" for day, value in rows)
    return "\n".join(lines) + "\n"


CALENDAR_FRED = {
    "CPIAUCSL": fred_csv("CPIAUCSL", [("2026-10-01", "320.1"), ("2026-11-01", "321.2")]),
    "PPIFIS": fred_csv("PPIFIS", [("2026-10-01", "150.0"), ("2026-11-01", "151.0")]),
    "PAYEMS": fred_csv("PAYEMS", [("2026-10-01", "159000"), ("2026-11-01", "159209")]),
    "ICSA": fred_csv("ICSA", [("2026-12-05", "220000"), ("2026-12-12", "181000")]),
    "PCEPILFE": fred_csv("PCEPILFE", [("2026-09-01", "130.1"), ("2026-10-01", "131.3")]),
    "GDPC1": fred_csv("GDPC1", [("2026-04-01", "24000"), ("2026-07-01", "24665")]),
    "RSAFS": fred_csv("RSAFS", [("2026-10-01", "740000"), ("2026-11-01", "748738")]),
}


def yield_rows(latest: float, days: int = 45) -> list[tuple[str, str]]:
    end = date(2026, 12, 15)
    start = end - timedelta(days=days - 1)
    rows: list[tuple[str, str]] = []
    for i in range(days):
        day = start + timedelta(days=i)
        # Skip a weekend-like gap by still emitting calendar dates; tests only need order.
        value = latest - (days - 1 - i) * 0.01
        rows.append((day.isoformat(), f"{value:.2f}"))
    return rows


YIELD_CSV = {
    "DGS3MO": fred_csv("DGS3MO", yield_rows(4.20)),
    "DGS2": fred_csv("DGS2", yield_rows(4.10)),
    "DGS10": fred_csv(
        "DGS10",
        [
            *[row for row in yield_rows(4.09, days=40) if row[0] < "2026-12-08"],
            ("2026-12-08", "4.10"),
            ("2026-12-09", "4.12"),
            ("2026-12-10", "."),
            ("2026-12-11", "4.15"),
            ("2026-12-12", "4.16"),
            ("2026-12-15", "4.18"),
            ("2026-12-16", "4.20"),
            ("2026-12-17", "4.25"),
        ],
    ),
    "DGS30": fred_csv("DGS30", yield_rows(4.50)),
    "T10Y2Y": fred_csv("T10Y2Y", yield_rows(0.15)),
    "T10Y3M": fred_csv("T10Y3M", yield_rows(0.05)),
}

def real_yield_rows(
    latest: float, days: int = 50, start: date = date(2025, 12, 30)
) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    for i in range(days):
        day = start + timedelta(days=i)
        value = latest - (days - 1 - i) * 0.01
        rows.append((day.isoformat(), f"{value:.2f}"))
    return rows


DFII10_CSV = fred_csv(REAL_YIELD_SERIES, real_yield_rows(1.85))
T10YIE_CSV = fred_csv(BREAKEVEN_SERIES, real_yield_rows(2.30))

HY_OAS_CSV = fred_csv(
    HY_OAS_SERIES,
    [
        ("2026-12-18", "3.71"),
        ("2026-12-21", "3.57"),
        ("2026-12-22", "3.58"),
        ("2026-12-23", "3.55"),
    ],
)

FEAR_GREED_PAYLOAD = {
    "name": "Fear and Greed Index",
    "data": [
        {
            "value": "62",
            "value_classification": "Greed",
            "timestamp": "1798070400",
            "time_until_update": "6205",
        },
        {
            "value": "58",
            "value_classification": "Greed",
            "timestamp": "1797984000",
        },
    ],
    "metadata": {"error": None},
}


LIQUIDITY_CSV = {
    "WALCL": fred_csv(
        "WALCL",
        [
            ("2026-11-18", "6700000"),
            ("2026-11-25", "6710000"),
            ("2026-12-02", "6720000"),
            ("2026-12-09", "6730000"),
            ("2026-12-16", "6740000"),
        ],
    ),
    "WTREGEN": fred_csv(
        "WTREGEN",
        [
            ("2026-11-18", "800000"),
            ("2026-11-25", "810000"),
            ("2026-12-02", "820000"),
            ("2026-12-09", "830000"),
            ("2026-12-16", "840000"),
        ],
    ),
    "RRPONTSYD": fred_csv(
        "RRPONTSYD",
        [
            ("2026-11-18", "100.000"),
            ("2026-11-25", ""),
            ("2026-12-02", "80.000"),
            ("2026-12-09", "50.000"),
            ("2026-12-16", "20.000"),
            ("2026-12-18", "10.000"),
        ],
    ),
    "SOFR": fred_csv("SOFR", [("2026-12-16", "4.30"), ("2026-12-17", "4.31")]),
    "EFFR": fred_csv("EFFR", [("2026-12-16", "4.33"), ("2026-12-17", "4.33")]),
}


def yahoo_chart_payload(
    symbol: str,
    closes: list[float | None],
    start: date = date(2025, 12, 30),
    price: float | None = None,
    volumes: list[float | None] | None = None,
    market_volume: float | None = None,
    currency: str = "USD",
) -> dict:
    timestamps: list[int] = []
    day = start
    for _ in closes:
        ts = int(datetime(day.year, day.month, day.day, 21, 0, tzinfo=timezone.utc).timestamp())
        timestamps.append(ts)
        day += timedelta(days=1)
    last_close = next((c for c in reversed(closes) if c is not None), None)
    market_price = price if price is not None else last_close
    market_time = timestamps[-1] if timestamps else None
    if volumes is None:
        volumes = [1_200_000.0] * len(closes)
    last_volume = next((v for v in reversed(volumes) if v is not None), None)
    return {
        "chart": {
            "result": [
                {
                    "meta": {
                        "currency": currency,
                        "symbol": symbol,
                        "regularMarketPrice": market_price,
                        "regularMarketTime": market_time,
                        "regularMarketVolume": (
                            market_volume if market_volume is not None else last_volume
                        ),
                    },
                    "timestamp": timestamps,
                    "indicators": {"quote": [{"close": closes, "volume": volumes}]},
                }
            ],
            "error": None,
        }
    }


def default_market_closes() -> list[float | None]:
    # 2025-12-30 .. enough sessions for 1M/YTD. Include a null close to test skipping.
    closes: list[float | None] = [100.0]  # 2025-12-30 year-end anchor
    # 40 daily points through early Feb, then jump to Dec 2026 via explicit later fixture use.
    price = 100.0
    for i in range(1, 50):
        price += 0.5
        closes.append(None if i == 10 else price)
    return closes


MARKET_PAYLOADS = {
    "DX-Y.NYB": yahoo_chart_payload("DX-Y.NYB", default_market_closes(), price=106.0),
    "GC=F": yahoo_chart_payload("GC=F", default_market_closes(), price=2650.0),
    "BTC-USD": yahoo_chart_payload("BTC-USD", default_market_closes(), price=98000.0),
    "^GSPC": yahoo_chart_payload("^GSPC", default_market_closes(), price=7300.0),
    "^NDX": yahoo_chart_payload("^NDX", default_market_closes(), price=25000.0),
    "^VIX": yahoo_chart_payload("^VIX", default_market_closes(), price=14.5),
}

FX_PAYLOADS = {
    "JPY=X": yahoo_chart_payload("JPY=X", default_market_closes(), price=157.42, currency="JPY"),
    "CNH=X": yahoo_chart_payload("CNH=X", default_market_closes(), price=7.2841, currency="CNH"),
    "CNY=X": yahoo_chart_payload("CNY=X", default_market_closes(), price=7.2510, currency="CNY"),
    "EURUSD=X": yahoo_chart_payload(
        "EURUSD=X", default_market_closes(), price=1.0842, currency="USD"
    ),
    "GBPUSD=X": yahoo_chart_payload(
        "GBPUSD=X", default_market_closes(), price=1.2735, currency="USD"
    ),
}


def _tech_volumes(*, hot: bool = False) -> list[float]:
    volumes = [100_000_000.0] * 50
    if hot:
        volumes[-1] = 182_400_000.0
    return volumes


TECH_PAYLOADS = {
    "NVDA": yahoo_chart_payload(
        "NVDA",
        default_market_closes(),
        price=120.5,
        volumes=_tech_volumes(hot=True),
        market_volume=182_400_000.0,
    ),
    "AAPL": yahoo_chart_payload("AAPL", default_market_closes(), price=228.0),
    "MSFT": yahoo_chart_payload("MSFT", default_market_closes(), price=430.0),
    "AMZN": yahoo_chart_payload("AMZN", default_market_closes(), price=190.0),
    "GOOGL": yahoo_chart_payload("GOOGL", default_market_closes(), price=175.0),
    "META": yahoo_chart_payload("META", default_market_closes(), price=510.0),
    "TSLA": yahoo_chart_payload("TSLA", default_market_closes(), price=250.0),
    "AVGO": yahoo_chart_payload("AVGO", default_market_closes(), price=180.0),
    "TSM": yahoo_chart_payload("TSM", default_market_closes(), price=160.0),
    "9984.T": yahoo_chart_payload(
        "9984.T", default_market_closes(), price=9420.0, currency="JPY"
    ),
    "000660.KS": yahoo_chart_payload(
        "000660.KS", default_market_closes(), price=185000.0, currency="KRW"
    ),
    "AMD": yahoo_chart_payload("AMD", default_market_closes(), price=140.0),
    "PLTR": yahoo_chart_payload("PLTR", default_market_closes(), price=70.0),
    "ORCL": yahoo_chart_payload("ORCL", default_market_closes(), price=155.0),
    "LLY": yahoo_chart_payload("LLY", default_market_closes(), price=780.0),
    "UNH": yahoo_chart_payload("UNH", default_market_closes(), price=520.0),
    "JNJ": yahoo_chart_payload("JNJ", default_market_closes(), price=155.0),
    "PANW": yahoo_chart_payload("PANW", default_market_closes(), price=190.0),
    "CRWD": yahoo_chart_payload("CRWD", default_market_closes(), price=340.0),
    "FTNT": yahoo_chart_payload("FTNT", default_market_closes(), price=95.0),
}

_CHINA_FIXTURE_PRICES = {
    "0700.HK": 349.4,
    "9988.HK": 84.45,
    "3690.HK": 69.25,
    "1810.HK": 24.7,
    "1211.HK": 56.3,
    "9888.HK": 62.75,
    "9618.HK": 104.7,
    "9999.HK": 168.1,
    "0981.HK": 49.18,
    "1024.HK": 23.96,
}
for _symbol, _price in _CHINA_FIXTURE_PRICES.items():
    TECH_PAYLOADS[_symbol] = yahoo_chart_payload(
        _symbol,
        default_market_closes(),
        price=_price,
        currency="HKD",
    )

_COUNTRY_ETF_FIXTURE_PRICES = {
    "EPU": 73.41,
    "EWY": 127.41,
    "COLO": 42.5,
    "EWT": 79.14,
    "GREK": 73.15,
}
for _symbol, _price in _COUNTRY_ETF_FIXTURE_PRICES.items():
    TECH_PAYLOADS[_symbol] = yahoo_chart_payload(
        _symbol,
        default_market_closes(),
        price=_price,
        currency="USD",
    )


def mock_all_upstreams(
    router: respx.MockRouter,
    *,
    fail_series: str | None = None,
    fail_ticker: str | None = None,
    fail_openrouter: bool = False,
    fail_tickers: set[str] | None = None,
    fail_hy_oas: bool = False,
    fail_fear_greed: bool = False,
    fail_dfii10: bool = False,
    fail_breakeven: bool = False,
) -> None:
    for series_id, body in {
        **YIELD_CSV,
        **LIQUIDITY_CSV,
        **CALENDAR_FRED,
        HY_OAS_SERIES: HY_OAS_CSV,
        REAL_YIELD_SERIES: DFII10_CSV,
        BREAKEVEN_SERIES: T10YIE_CSV,
    }.items():
        failed = (
            series_id == fail_series
            or (fail_hy_oas and series_id == HY_OAS_SERIES)
            or (fail_dfii10 and series_id == REAL_YIELD_SERIES)
            or (fail_breakeven and series_id == BREAKEVEN_SERIES)
        )
        status = 500 if failed else 200
        text = "nope" if failed else body
        router.get(FRED_CSV, params={"id": series_id}).mock(
            return_value=Response(status, text=text)
        )
        router.get(ALFRED_CSV, params={"id": series_id}).mock(
            return_value=Response(status, text=text)
        )

    for symbol, payload in MARKET_PAYLOADS.items():
        route = router.get(url__regex=rf"{YAHOO_CHART}.*")
        # Register a catch-all below; keep per-symbol success via side effect.
        _ = symbol, payload, fail_ticker, route

    def yahoo_side_effect(request):
        path = request.url.path
        raw_symbol = path.rsplit("/", 1)[-1]
        from urllib.parse import unquote

        symbol = unquote(raw_symbol)
        blocked = set(fail_tickers or ())
        if fail_ticker:
            blocked.add(fail_ticker)
        if symbol in blocked:
            return Response(500, json={"error": "boom"})
        payload = (
            MARKET_PAYLOADS.get(symbol) or FX_PAYLOADS.get(symbol) or TECH_PAYLOADS.get(symbol)
        )
        if payload is None:
            payload = yahoo_chart_payload(symbol, default_market_closes(), price=50.0)
        return Response(200, json=payload)

    router.get(url__regex=rf"{YAHOO_CHART}.*").mock(side_effect=yahoo_side_effect)

    openrouter_status = 500 if fail_openrouter else 200
    openrouter_body = {"error": "unavailable"} if fail_openrouter else {"data": []}
    router.get(OPENROUTER_MODELS_URL).mock(
        return_value=Response(openrouter_status, json=openrouter_body)
    )

    def quote_summary_side_effect(request):
        from urllib.parse import unquote

        symbol = unquote(request.url.path.rsplit("/", 1)[-1])
        etf = symbol in {"EPU", "EWY", "COLO", "EWT", "GREK"}
        if etf:
            body = {
                "assetProfile": {},
                "financialData": {},
                "defaultKeyStatistics": {"fundFamily": "Fixture Fund"},
                "summaryDetail": {"totalAssets": {"raw": 1_000_000_000}},
                "price": {"currency": "USD", "quoteType": "ETF", "marketCap": {}},
                "fundProfile": {
                    "family": "Fixture Fund",
                    "feesExpensesInvestment": {
                        "annualReportExpenseRatio": {"raw": 0.0059},
                        "totalNetAssets": {"raw": 16214.08},
                    },
                },
            }
        else:
            body = {
                "assetProfile": {"sector": "Technology", "industry": "Semiconductors"},
                "financialData": {
                    "financialCurrency": "USD",
                    "totalRevenue": {"raw": 10_000_000_000},
                    "profitMargins": {"raw": 0.25},
                },
                "defaultKeyStatistics": {
                    "netIncomeToCommon": {"raw": 2_000_000_000},
                    "mostRecentQuarter": {"raw": 1792886400},
                },
                "summaryDetail": {
                    "marketCap": {"raw": 50_000_000_000},
                    "trailingPE": {"raw": 25.5},
                },
                "price": {"currency": "USD", "quoteType": "EQUITY"},
                "fundProfile": {},
            }
        return Response(200, json={"quoteSummary": {"result": [body], "error": None}})

    router.get("https://fc.yahoo.com").mock(return_value=Response(200, text="ok"))
    router.get("https://query1.finance.yahoo.com/v1/test/getcrumb").mock(
        return_value=Response(200, text="test-crumb")
    )
    router.get(
        url__regex=r"https://query1\.finance\.yahoo\.com/v10/finance/quoteSummary/.*"
    ).mock(side_effect=quote_summary_side_effect)

    blocked = Response(403, text="blocked")
    router.get(BLS_ICS).mock(return_value=blocked)
    router.get(url__regex=r"https://www\.bls\.gov/schedule/.*").mock(return_value=blocked)
    router.get(FOMC_JSON).mock(return_value=blocked)
    router.get(FOMC_HTML).mock(return_value=blocked)
    router.get(BEA_FULL).mock(return_value=blocked)
    router.get(BEA_NEXT).mock(return_value=blocked)
    router.get(CENSUS_LIST).mock(return_value=blocked)
    router.get(CENSUS_RETAIL).mock(return_value=blocked)
    router.get(url__regex=NEWS_FEED_RE).mock(
        return_value=Response(200, text=news_rss_xml())
    )
    fng_status = 500 if fail_fear_greed else 200
    fng_body = {"error": "unavailable"} if fail_fear_greed else FEAR_GREED_PAYLOAD
    router.get(url__regex=r"https://api\.alternative\.me/fng/?.*").mock(
        return_value=Response(fng_status, json=fng_body)
    )


@pytest.fixture
def mocked_upstreams():
    with respx.mock(assert_all_called=False) as router:
        mock_all_upstreams(router)
        yield router
