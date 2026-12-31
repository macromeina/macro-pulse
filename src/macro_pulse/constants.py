"""Shared series IDs, tickers, units, and HTTP defaults."""

from __future__ import annotations

# Yahoo Finance expects a browser-like User-Agent.
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
# FRED's public CSV edge often challenges full browser fingerprints and then stalls.
# A simple compatible UA keeps the zero-config path reliable.
FRED_USER_AGENT = "Mozilla/5.0 (compatible; macro-pulse/0.2)"
HTTP_TIMEOUT_SECONDS = 25.0
HTTP_RETRIES = 2

FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"
FRED_CSV_FALLBACK_URL = "https://alfred.stlouisfed.org/graph/alfredgraph.csv"
FRED_API_URL = "https://api.stlouisfed.org/fred/series/observations"
YAHOO_CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
# Public model catalog. No API key. Standard prompt/completion rates live on each base id.
OPENROUTER_MODELS_URL = "https://openrouter.ai/api/v1/models"
OPENROUTER_MODELS_PAGE = "https://openrouter.ai/models"
# ICE BofA US High Yield Index option-adjusted spread, published by FRED in percent.
HY_OAS_SERIES = "BAMLH0A0HYM2"
# Alternative.me Crypto Fear & Greed Index. Public JSON, no API key.
FEAR_GREED_URL = "https://api.alternative.me/fng/"
FEAR_GREED_PAGE = "https://alternative.me/crypto/fear-and-greed-index/"
# Polymarket Gamma API. Public read-only JSON, no API key.
POLYMARKET_GAMMA_EVENTS_URL = "https://gamma-api.polymarket.com/events"
POLYMARKET_GAMMA_SEARCH_URL = "https://gamma-api.polymarket.com/public-search"
POLYMARKET_HOME = "https://polymarket.com"
POLYMARKET_EVENT_PAGE = "https://polymarket.com/event/{slug}"
# Tag ids from GET /tags/slug/{slug}: Fed, Economy, Inflation, Recession, Tariffs, Macro, CPI.
POLYMARKET_MACRO_TAGS: tuple[str, ...] = (
    "159",
    "100328",
    "702",
    "100201",
    "101758",
    "102973",
    "101701",
)
POLYMARKET_SEARCH_QUERIES: tuple[str, ...] = (
    "US recession",
    "Fed decision",
    "US CPI",
)
VIX_SYMBOL = "^VIX"
# quoteSummary is fetched only while the page is built. The chart endpoint does not
# include market cap, revenue, earnings, or fund size, and it is not called from the browser.
YAHOO_QUOTE_SUMMARY_URL = "https://query1.finance.yahoo.com/v10/finance/quoteSummary/{symbol}"
YAHOO_CRUMB_URL = "https://query1.finance.yahoo.com/v1/test/getcrumb"
YAHOO_FC_URL = "https://fc.yahoo.com"

BLS_SCHEDULE_URL = "https://www.bls.gov/schedule/"
BLS_SCHEDULE_YEAR_URL = "https://www.bls.gov/schedule/{year}/"
BLS_ICS_URL = "https://www.bls.gov/schedule/news_release/bls.ics"
FOMC_CALENDAR_URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
FOMC_CALENDAR_JSON_URL = "https://www.federalreserve.gov/json/calendar.json"
BEA_SCHEDULE_URL = "https://www.bea.gov/news/schedule/full"
BEA_SCHEDULE_NEXT_URL = "https://www.bea.gov/news/schedule/next-year"
CENSUS_CALENDAR_URL = "https://www.census.gov/economic-indicators/calendar-listview.html"
CENSUS_RETAIL_URL = "https://www.census.gov/retail/release_schedule.html"
DOL_CLAIMS_URL = "https://oui.doleta.gov/unemploy/claims_arch.asp"

DEFAULT_TZ = "America/New_York"
DEFAULT_CALENDAR_DAYS = 7

CALENDAR_SERIES: dict[str, str] = {
    "CPI": "CPIAUCSL",
    "PPI": "PPIFIS",
    "NFP": "PAYEMS",
    "CLAIMS": "ICSA",
    "PCE": "PCEPILFE",
    "GDP": "GDPC1",
    "RETAIL": "RSAFS",
}

EARNINGS_UNIVERSE: list[tuple[str, str]] = [
    ("NVDA", "NVIDIA"),
    ("AAPL", "Apple"),
    ("MSFT", "Microsoft"),
    ("AMZN", "Amazon"),
    ("GOOGL", "Alphabet"),
    ("META", "Meta"),
    ("TSLA", "Tesla"),
    ("AVGO", "Broadcom"),
    ("TSM", "TSMC"),
    ("AMD", "AMD"),
    ("PLTR", "Palantir"),
    ("ORCL", "Oracle"),
    ("LLY", "Eli Lilly"),
    ("UNH", "UnitedHealth"),
    ("JNJ", "Johnson & Johnson"),
    ("PANW", "Palo Alto Networks"),
    ("CRWD", "CrowdStrike"),
    ("FTNT", "Fortinet"),
    ("9984.T", "SoftBank Group"),
    ("000660.KS", "SK Hynix"),
]

# Yield curve
YIELD_SERIES: dict[str, str] = {
    "DGS3MO": "3M",
    "DGS2": "2Y",
    "DGS10": "10Y",
    "DGS30": "30Y",
    "T10Y2Y": "10Y-2Y",
    "T10Y3M": "10Y-3M",
}

# Liquidity / funding. Native FRED units are documented here so conversions stay explicit.
# WALCL and WTREGEN are published in millions of USD.
# RRPONTSYD is published in billions of USD.
LIQUIDITY_SERIES: dict[str, dict[str, str]] = {
    "WALCL": {
        "label": "Fed total assets",
        "native_unit": "millions_usd",
    },
    "WTREGEN": {
        "label": "Treasury General Account",
        "native_unit": "millions_usd",
    },
    "RRPONTSYD": {
        "label": "Overnight reverse repo",
        "native_unit": "billions_usd",
    },
    "SOFR": {
        "label": "SOFR",
        "native_unit": "percent",
    },
    "EFFR": {
        "label": "Effective fed funds",
        "native_unit": "percent",
    },
}

# Flat band for 10Y-2Y: inside +/- 10 bp is treated as Flat.
CURVE_FLAT_BAND_PCT = 0.10

DEFAULT_TICKERS: list[tuple[str, str]] = [
    ("DX-Y.NYB", "DXY"),
    ("GC=F", "Gold"),
    ("BTC-USD", "BTC"),
    ("^GSPC", "S&P 500"),
    ("^NDX", "Nasdaq 100"),
    ("^VIX", "VIX"),
]

TICKER_LABELS: dict[str, str] = {symbol: label for symbol, label in DEFAULT_TICKERS}

# Major FX pairs for the livestream dashboard. Yahoo quotes XXX=X as USD/XXX.
# USD/CNH prefers the offshore CNH=X series and falls back to onshore CNY=X.
FX_PAIRS: list[tuple[str, str, int]] = [
    ("JPY=X", "USD/JPY", 2),
    ("CNH=X", "USD/CNH", 4),
    ("EURUSD=X", "EUR/USD", 4),
    ("GBPUSD=X", "GBP/USD", 4),
]
FX_CNH_FALLBACK_SYMBOL = "CNY=X"
FX_CNH_FALLBACK_LABEL = "USD/CNY"
FX_PAIR_DIGITS: dict[str, int] = {label: digits for _, label, digits in FX_PAIRS}
FX_PAIR_DIGITS[FX_CNH_FALLBACK_LABEL] = 4

SPARKLINE_POINTS = 30
YIELD_LOOKBACK_1W_DAYS = 7
YIELD_LOOKBACK_1M_DAYS = 30
LIQUIDITY_HISTORY_POINTS = 40

# Gold vs real yields and the dollar. Gold and DXY reuse the Yahoo symbols
# already on the default cross-asset watchlist.
GOLD_SYMBOL = "GC=F"
DXY_SYMBOL = "DX-Y.NYB"
# Market yield on 10-year TIPS. Public FRED CSV, no API key.
REAL_YIELD_SERIES = "DFII10"
# 10-year breakeven inflation. Used with DGS10 when DFII10 is missing.
BREAKEVEN_SERIES = "T10YIE"
NOMINAL_10Y_SERIES = "DGS10"
# Last-resort real-yield proxy. TIP price is not a yield.
TIP_SYMBOL = "TIP"
GOLD_CYCLE_HISTORY_DAYS = 180
GOLD_CYCLE_CORR_WINDOW = 60
GOLD_CYCLE_CORR_MIN_POINTS = 8

# High-attention tech & AI names for the livestream watchlist.
TECH_TICKERS: list[tuple[str, str]] = [
    ("NVDA", "NVIDIA"),
    ("AAPL", "Apple"),
    ("MSFT", "Microsoft"),
    ("AMZN", "Amazon"),
    ("GOOGL", "Alphabet"),
    ("META", "Meta"),
    ("TSLA", "Tesla"),
    ("AVGO", "Broadcom"),
    ("TSM", "TSMC"),
    ("9984.T", "SoftBank Group"),
    ("000660.KS", "SK Hynix"),
    ("AMD", "AMD"),
    ("PLTR", "Palantir"),
    ("ORCL", "Oracle"),
]
TECH_TICKER_LABELS: dict[str, str] = {symbol: label for symbol, label in TECH_TICKERS}

HEALTHCARE_TICKERS: list[tuple[str, str]] = [
    ("LLY", "Eli Lilly"),
    ("UNH", "UnitedHealth"),
    ("JNJ", "Johnson & Johnson"),
]
HEALTHCARE_TICKER_LABELS: dict[str, str] = {
    symbol: label for symbol, label in HEALTHCARE_TICKERS
}

CYBER_TICKERS: list[tuple[str, str]] = [
    ("PANW", "Palo Alto Networks"),
    ("CRWD", "CrowdStrike"),
    ("FTNT", "Fortinet"),
]
CYBER_TICKER_LABELS: dict[str, str] = {symbol: label for symbol, label in CYBER_TICKERS}

# Hong Kong listings. Yahoo rejects the unpadded form (700.HK); keep the leading zero.
# Prices are HKD. The cash session closes 16:00 Asia/Hong_Kong (03:00 ET).
CHINA_TECH_TICKERS: list[tuple[str, str]] = [
    ("0700.HK", "Tencent"),
    ("9988.HK", "Alibaba"),
    ("3690.HK", "Meituan"),
    ("1810.HK", "Xiaomi"),
    ("1211.HK", "BYD"),
    ("9888.HK", "Baidu"),
    ("9618.HK", "JD.com"),
    ("9999.HK", "NetEase"),
    ("0981.HK", "SMIC"),
    ("1024.HK", "Kuaishou"),
]
CHINA_TECH_TICKER_LABELS: dict[str, str] = {
    symbol: label for symbol, label in CHINA_TECH_TICKERS
}

# US-listed single-country ETFs, priced in USD. The five best 3-year performers
# as of 2026-12-21, in the approved order.
COUNTRY_ETF_TICKERS: list[tuple[str, str]] = [
    ("EPU", "iShares MSCI Peru"),
    ("EWY", "iShares MSCI South Korea"),
    ("COLO", "Global X MSCI Colombia"),
    ("EWT", "iShares MSCI Taiwan"),
    ("GREK", "Global X MSCI Greece"),
]
COUNTRY_ETF_TICKER_LABELS: dict[str, str] = {
    symbol: label for symbol, label in COUNTRY_ETF_TICKERS
}

SECTOR_TECH = "tech"
SECTOR_HEALTHCARE = "healthcare"
SECTOR_CYBER = "cybersecurity"
SECTOR_CHINA_TECH = "china-tech"
SECTOR_COUNTRY_ETFS = "country-etfs"
SECTOR_CUSTOM = "custom"
SECTOR_ORDER: tuple[str, ...] = (
    SECTOR_TECH,
    SECTOR_HEALTHCARE,
    SECTOR_CYBER,
    SECTOR_CHINA_TECH,
    SECTOR_COUNTRY_ETFS,
)
SECTOR_DISPLAY_ORDER: tuple[str, ...] = (*SECTOR_ORDER, SECTOR_CUSTOM)

PRESET_ALL = "all"
PRESET_TECH = "tech-ai"
PRESET_HEALTHCARE = "healthcare"
PRESET_CYBER = "cybersecurity"
PRESET_CHINA_TECH = "china-tech"
PRESET_COUNTRY_ETFS = "country-etfs"
WATCHLIST_PRESETS: tuple[str, ...] = (
    PRESET_ALL,
    PRESET_TECH,
    PRESET_HEALTHCARE,
    PRESET_CYBER,
    PRESET_CHINA_TECH,
    PRESET_COUNTRY_ETFS,
)

REL_VOLUME_WINDOW = 20
REL_VOLUME_HOT = 1.3
HIGHLIGHT_MOVER_LIMIT = 3
HIGHLIGHT_REL_VOLUME_LIMIT = 5
YIELD_NOTABLE_BPS = 5.0
DXY_NOTABLE_PCT = 0.30
LIQUIDITY_NOTABLE_BILLIONS = 20.0
MAX_CUSTOM_TICKERS = 12
# Dashboard visitors can keep a longer personal list than the CLI snapshot.
MAX_DASHBOARD_CUSTOM_TICKERS = 80
PRESET_STORAGE_KEY = "macro_pulse_preset"
TICKERS_STORAGE_KEY = "macro_pulse_tickers"
TICKERS_BACKUP_KEY = "macro_pulse_tickers_backup"
TICKERS_CACHE_KEY = "macro_pulse_ticker_cache"
