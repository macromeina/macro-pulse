"""English / Chinese copy for the HTML dashboard and Markdown brief."""

from __future__ import annotations

import re
from typing import Literal

Lang = Literal["en", "zh"]
SUPPORTED_LANGS: tuple[Lang, ...] = ("en", "zh")
DEFAULT_LANG: Lang = "en"
STORAGE_KEY = "macro_pulse_lang"

# Canonical English labels used in snapshots, mapped to dictionary keys.
COMPONENT_KEYS: dict[str, str] = {
    "WALCL": "component.WALCL",
    "WTREGEN": "component.WTREGEN",
    "RRPONTSYD": "component.RRPONTSYD",
    "SOFR": "component.SOFR",
    "EFFR": "component.EFFR",
}
MARKET_KEYS: dict[str, str] = {
    "DXY": "market.DXY",
    "Gold": "market.Gold",
    "BTC": "market.BTC",
    "S&P 500": "market.SPX",
    "Nasdaq 100": "market.NDX",
    "VIX": "market.VIX",
}
STATUS_KEYS: dict[str, str] = {
    "Normal": "status.Normal",
    "Flat": "status.Flat",
    "Inverted": "status.Inverted",
}
CHANNEL_KEYS: dict[str, str] = {
    "YouTube": "channel.youtube",
    "YouTube CN": "channel.youtube_cn",
    "X": "channel.x",
    "Instagram": "channel.instagram",
    "More": "channel.more",
    "GitHub": "channel.github",
}
TECH_KEYS: dict[str, str] = {
    "NVIDIA": "tech.NVDA",
    "Apple": "tech.AAPL",
    "Microsoft": "tech.MSFT",
    "Amazon": "tech.AMZN",
    "Alphabet": "tech.GOOGL",
    "Meta": "tech.META",
    "Tesla": "tech.TSLA",
    "Broadcom": "tech.AVGO",
    "TSMC": "tech.TSM",
    "SoftBank Group": "tech.9984T",
    "SK Hynix": "tech.000660KS",
    "AMD": "tech.AMD",
    "Palantir": "tech.PLTR",
    "Oracle": "tech.ORCL",
    "Eli Lilly": "tech.LLY",
    "UnitedHealth": "tech.UNH",
    "Johnson & Johnson": "tech.JNJ",
    "Palo Alto Networks": "tech.PANW",
    "CrowdStrike": "tech.CRWD",
    "Fortinet": "tech.FTNT",
    "Tencent": "tech.0700HK",
    "Alibaba": "tech.9988HK",
    "Meituan": "tech.3690HK",
    "Xiaomi": "tech.1810HK",
    "BYD": "tech.1211HK",
    "Baidu": "tech.9888HK",
    "JD.com": "tech.9618HK",
    "NetEase": "tech.9999HK",
    "SMIC": "tech.0981HK",
    "Kuaishou": "tech.1024HK",
    "iShares MSCI Peru": "tech.EPU",
    "iShares MSCI South Korea": "tech.EWY",
    "Global X MSCI Colombia": "tech.COLO",
    "iShares MSCI Taiwan": "tech.EWT",
    "Global X MSCI Greece": "tech.GREK",
}

STRINGS: dict[Lang, dict[str, str]] = {
    "en": {
        "title": "Macro Pulse — MacroMeina Daily Macro Dashboard",
        "description": (
            "Daily macro and AI stocks dashboard from the MacroMeina YouTube livestream."
        ),
        "byline": "Built by MacroMeina · Developer",
        "avatar_link": "MacroMeina on GitHub",
        "about.title": "About MacroMeina",
        "about.body": (
            "MacroMeina hosts livestreams about AI, stocks, crypto, and the global macro economy. "
            "She is the developer, author, and maintainer of macro-pulse."
        ),
        "about.links": "MacroMeina links",
        "about.link.youtube": "YouTube @MacroMeina",
        "about.link.youtube_cn": "YouTube @MacroMeinaCN",
        "about.link.x": "X @MacroMeina",
        "about.link.github": "GitHub @macromeina",
        "tip.coffee": "Buy me a book",
        "lede": "Daily macro & AI stocks dashboard from the MacroMeina YouTube livestream",
        "last_updated": "Last Updated",
        "et_suffix": "(ET)",
        "lang_switch": "Language",
        "channels": "MacroMeina channels",
        "kpi_region": "Key macro readings",
        "kpi.liquidity": "Fed Net Liquidity",
        "kpi.ten_year": "US 10Y Treasury",
        "kpi.spread": "10Y–2Y Spread",
        "kpi.dxy": "DXY",
        "section.yields": "US Treasury Yield Curve",
        "section.liquidity": "Fed Net Liquidity & Funding",
        "section.markets": "Cross-Asset Market Snapshot",
        "section.fx": "Major FX Pairs",
        "fx.note": (
            "Quote direction: a higher USD/JPY or USD/CNH means a stronger US dollar "
            "and a weaker yen or offshore yuan. A higher EUR/USD or GBP/USD means a "
            "stronger euro or pound against the dollar."
        ),
        "fx.fallback_note": (
            "Yahoo Finance did not return USD/CNH (CNH=X) for this build, "
            "so the table shows USD/CNY from CNY=X."
        ),
        "fx.unavailable": "FX quotes unavailable for this build.",
        "th.pair": "Pair",
        "section.tech": "Sector Watchlists",
        "section.ai_prices": "AI Token Prices",
        "ai.group.closed": "Closed-source",
        "ai.group.open": "Open-source",
        "ai.rank_note": (
            "Top models by the Artificial Analysis Intelligence Index v5.1 "
            "(best published score for each model, 21 Dec 2026). "
            "Open-source means downloadable weights. "
            "Figures are USD per 1 million tokens from OpenRouter's standard rates."
        ),
        "ai.source_label": "Source",
        "ai.fetched": "Fetched",
        "ai.fetch_failed": "Prices unavailable for this build.",
        "ai.unavailable": "Unavailable",
        "th.provider": "Provider",
        "th.model": "Model",
        "th.input_per_m": "Input / 1M",
        "th.output_per_m": "Output / 1M",
        "sector.all": "All",
        "sector.tech": "Tech & AI",
        "sector.healthcare": "Healthcare Leaders",
        "sector.cybersecurity": "Cybersecurity Leaders",
        "sector.china-tech": "China Tech Leaders",
        "sector.country-etfs": "Country ETFs",
        "sector.china-tech.note": (
            "Prices are in HKD. Hong Kong closes at 16:00 HKT (03:00 ET); "
            "1D, 5D, 1M, and YTD use that session's daily bars. "
            "Volume is shares, and Rel Vol is versus the name's own 20-day average."
        ),
        "sector.country-etfs.note": (
            "US-listed country ETFs priced in USD. "
            "The five best 3-year performers as of 2026-12-21."
        ),
        "tech.note": (
            "Volume is share volume. Rel Vol is the volume multiple: "
            "latest volume divided by that name's 20-day average. "
            "1.30x or higher is highlighted. "
            "MACD is the 12/26/9 histogram. Bull means the histogram is above zero; "
            "cross up is the session it turns positive. "
            "Vol/Price pairs the 1-day price move with volume versus the prior session. "
            "A session still in progress can make volume look light. "
            "Hover, focus, or tap a name for a short profile. "
            "Hover, focus, or tap Rel Vol, MACD, or Vol/Price for a short definition, "
            "or a MACD cell for that row's numbers."
        ),
        "th.volume": "Volume",
        "th.rel_vol": "Rel Vol",
        "th.macd": "MACD",
        "th.vol_price": "Vol/Price",
        "macd.cross_up": "Cross up",
        "macd.cross_down": "Cross down",
        "macd.bull": "Bull",
        "macd.bear": "Bear",
        "macd.flat": "Flat",
        "tip.rel_vol": (
            "Rel Vol is the volume multiple: latest session volume divided by "
            "this name's 20-day average volume."
        ),
        "tip.macd": (
            "Daily MACD(12, 26, 9) histogram (MACD line minus signal line) shows "
            "short-term momentum. Cross up: just flipped from ≤0 to >0. "
            "Cross down: just flipped from ≥0 to <0. Bull: above 0. Bear: below 0. "
            "Flat: about 0. The table number is in price points; hovering or tapping "
            "any MACD cell also shows % of price for comparing momentum across stocks "
            "at different price levels."
        ),
        "tip.vol_price": (
            "Vol/Price pairs the 1-day price move with latest volume versus the prior session."
        ),
        "tip.macd.cross_up": "Cross up: the histogram just flipped from ≤0 to >0.",
        "tip.macd.cross_down": "Cross down: the histogram just flipped from ≥0 to <0.",
        "tip.macd.bull": "Bull: the histogram is above 0, so short-term momentum is positive.",
        "tip.macd.bear": "Bear: the histogram is below 0, so short-term momentum is negative.",
        "tip.macd.flat": "Flat: the histogram is about 0.",
        "tip.macd.line": "MACD",
        "tip.macd.signal": "Signal",
        "tip.macd.hist": "Histogram",
        "tip.macd.hist_pct": "Histogram (% of price):",
        "tip.rel_vol_aria": "Explain Rel Vol",
        "tip.macd_aria": "Explain MACD",
        "tip.vol_price_aria": "Explain Vol/Price",
        "tip.macd_cell_aria": "Show this row's MACD, signal, and histogram",
        "tech.legend_summary": "How to read Rel Vol, MACD, and Vol/Price",
        "tech.legend.macd": (
            "The MACD number is the daily MACD(12, 26, 9) histogram: MACD line minus "
            "signal line. Cross up means it just flipped from ≤0 to >0. Cross down means "
            "it just flipped from ≥0 to <0. Bull means the histogram is above 0. Bear means "
            "it is below 0. Flat means it is about 0. The table number is in price points; "
            "hovering or tapping any MACD cell also shows % of price for comparing momentum "
            "across stocks at different price levels."
        ),
        "tech.legend.rel_vol": (
            "Rel Vol is latest session volume divided by the 20-day average volume."
        ),
        "tech.legend.vol_price": (
            "Vol/Price pairs the 1-day price move with latest volume versus the prior session."
        ),
        "vp.price_up_vol_up": "Price up, vol up",
        "vp.price_up_vol_down": "Price up, vol down",
        "vp.price_up_vol_flat": "Price up, vol flat",
        "vp.price_down_vol_up": "Price down, vol up",
        "vp.price_down_vol_down": "Price down, vol down",
        "vp.price_down_vol_flat": "Price down, vol flat",
        "vp.price_flat_vol_up": "Price flat, vol up",
        "vp.price_flat_vol_down": "Price flat, vol down",
        "vp.price_flat_vol_flat": "Price flat, vol flat",
        "curve_status": "Curve status",
        "curve_note": (
            "Curve status uses the 10Y–2Y spread: Inverted below 0, "
            "Flat below 10 bp, otherwise Normal."
        ),
        "th.tenor": "Tenor",
        "th.yield": "Yield",
        "th.date": "Date",
        "th.1d_bps": "1D bps",
        "th.5d_bps": "5D bps",
        "th.component": "Component",
        "th.series": "Series",
        "th.native": "Native",
        "th.normalized": "Normalized",
        "th.asset": "Asset",
        "th.symbol": "Symbol",
        "th.last": "Last",
        "th.1d": "1D",
        "th.5d": "5D",
        "th.1m": "1M",
        "th.ytd": "YTD",
        "window.1w": "1w",
        "window.4w": "4w",
        "change": "change",
        "vs": "vs",
        "unit.millions": "M USD",
        "unit.billions": "B USD",
        "unit.billions_short": "B",
        "alignment_note": (
            "Each component uses its latest available observation; "
            "dates may differ by a few days."
        ),
        "conversion_note": (
            "WALCL and WTREGEN convert from millions to billions USD. "
            "RRPONTSYD is already in billions USD."
        ),
        "warnings": "Partial data warnings",
        "warning.calendar.missing": "{source} release dates are missing.",
        "warning.calendar.prints": (
            "Some calendar previous or actual values could not be loaded from FRED."
        ),
        "warning.earnings_csv": "The earnings CSV could not be read.",
        "warning.calendar.recovered": (
            "The live {source} calendar was unavailable; bundled schedule dates were used."
        ),
        "warning.unreadable": "{source} data could not be loaded.",
        "warning.ai_prices": "OpenRouter token prices could not be loaded.",
        "warning.fx.cny_fallback": (
            "USD/CNH (CNH=X) was unavailable; showing USD/CNY from CNY=X instead."
        ),
        "warning.profiles": (
            "Company fundamentals could not be loaded from Yahoo Finance. "
            "Profiles still include the written description; figures are omitted."
        ),
        "profile.close": "Close",
        "chart_unavailable": "Yield curve chart unavailable until at least two tenors print.",
        "chart_unavailable_aria": "Yield curve unavailable",
        "chart_aria": "US Treasury yield curve with 1-week and 1-month comparison",
        "chart.latest": "Latest",
        "chart.1w": "1 week ago",
        "chart.1m": "1 month ago",
        "chart.legend": "Yield curve legend",
        "sparkline_aria": "{label} recent trend",
        "footer": (
            "Curated by MacroMeina · Open-source under MIT · "
            "Data from FRED, Yahoo Finance, official release calendars, "
            "public news feeds, OpenRouter, Alternative.me, and Polymarket"
        ),
        "status.Normal": "Normal",
        "status.Flat": "Flat",
        "status.Inverted": "Inverted",
        "component.WALCL": "Fed total assets",
        "component.WTREGEN": "Treasury General Account",
        "component.RRPONTSYD": "Overnight reverse repo",
        "component.SOFR": "SOFR",
        "component.EFFR": "Effective fed funds",
        "market.DXY": "DXY",
        "market.Gold": "Gold",
        "market.BTC": "BTC",
        "market.SPX": "S&P 500",
        "market.NDX": "Nasdaq 100",
        "market.VIX": "VIX",
        "channel.youtube": "YouTube @MacroMeina",
        "channel.youtube_cn": "中文频道 @MacroMeinaCN",
        "tech.NVDA": "NVIDIA",
        "tech.AAPL": "Apple",
        "tech.MSFT": "Microsoft",
        "tech.AMZN": "Amazon",
        "tech.GOOGL": "Alphabet",
        "tech.META": "Meta",
        "tech.TSLA": "Tesla",
        "tech.AVGO": "Broadcom",
        "tech.TSM": "TSMC",
        "tech.9984T": "SoftBank Group",
        "tech.000660KS": "SK Hynix",
        "tech.AMD": "AMD",
        "tech.PLTR": "Palantir",
        "tech.ORCL": "Oracle",
        "tech.LLY": "Eli Lilly",
        "tech.UNH": "UnitedHealth",
        "tech.JNJ": "Johnson & Johnson",
        "tech.PANW": "Palo Alto Networks",
        "tech.CRWD": "CrowdStrike",
        "tech.FTNT": "Fortinet",
        "tech.0700HK": "Tencent",
        "tech.9988HK": "Alibaba",
        "tech.3690HK": "Meituan",
        "tech.1810HK": "Xiaomi",
        "tech.1211HK": "BYD",
        "tech.9888HK": "Baidu",
        "tech.9618HK": "JD.com",
        "tech.9999HK": "NetEase",
        "tech.0981HK": "SMIC",
        "tech.1024HK": "Kuaishou",
        "tech.EPU": "iShares MSCI Peru",
        "tech.EWY": "iShares MSCI South Korea",
        "tech.COLO": "Global X MSCI Colombia",
        "tech.EWT": "iShares MSCI Taiwan",
        "tech.GREK": "Global X MSCI Greece",
        "channel.x": "X",
        "channel.instagram": "Instagram",
        "channel.more": "More",
        "channel.github": "GitHub",
        "md.title": "Macro Pulse Morning Brief",
        "md.generated": "Generated {stamp} ({tz}) for MacroMeina livestream prep.",
        "md.yields": "US Treasury Yield Curve",
        "md.curve_status": "Curve status",
        "md.th.tenor": "Tenor",
        "md.th.yield": "Yield",
        "md.th.date": "Date",
        "md.th.1d_bps": "1D (bps)",
        "md.th.5d_bps": "5D (bps)",
        "md.curve_note": (
            "Curve status uses the 10Y-2Y spread: Inverted < 0, Flat < 10 bp, otherwise Normal."
        ),
        "md.liquidity": "Fed Net Liquidity & Funding",
        "md.formula": "Formula",
        "md.net_liquidity": "Net liquidity",
        "md.alignment": "Alignment",
        "md.th.component": "Component",
        "md.th.series": "Series",
        "md.th.native": "Native",
        "md.th.normalized": "Normalized",
        "md.th.window": "Window",
        "md.th.prior_date": "Prior date",
        "md.th.prior_net": "Prior net liquidity",
        "md.th.change": "Change",
        "md.th.change_pct": "Change %",
        "md.conversion_note": (
            "WALCL and WTREGEN are converted from millions to billions USD (`value / 1,000`). "
            "RRPONTSYD is already in billions USD."
        ),
        "md.markets": "Cross-Asset Markets",
        "md.fx": "Major FX Pairs",
        "md.fx_note": (
            "Quote direction: a higher USD/JPY or USD/CNH means a stronger US dollar "
            "and a weaker yen or offshore yuan. A higher EUR/USD or GBP/USD means a "
            "stronger euro or pound against the dollar."
        ),
        "md.th.pair": "Pair",
        "md.tech": "Sector Watchlists",
        "md.ai_prices": "AI Token Prices",
        "md.ai_closed": "Closed-source",
        "md.ai_open": "Open-source",
        "md.ai_fetched": "Source: [OpenRouter]({url}). Fetched {stamp}.",
        "md.ai_fetch_failed": (
            "Source: [OpenRouter]({url}). Prices unavailable for this build."
        ),
        "md.sector.tech": "Tech & AI Watchlist",
        "md.sector.healthcare": "Healthcare Leaders (Top 3)",
        "md.sector.cybersecurity": "Cybersecurity Leaders (Top 3)",
        "md.sector.china-tech": "China Tech Leaders",
        "md.sector.country-etfs": "Country ETFs",
        "md.th.asset": "Asset",
        "md.th.symbol": "Symbol",
        "md.th.last": "Last",
        "md.th.volume": "Volume",
        "md.th.rel_vol": "Rel Vol",
        "md.tech_note": (
            "Volume is share volume. Rel Vol (the volume multiple) = "
            "latest volume / 20-day average volume. "
            "Readings at or above 1.30x are elevated. "
            "MACD is the 12/26/9 histogram. "
            "Vol/Price compares the 1-day price move with volume versus the prior session."
        ),
        "md.warnings": "Warnings",
        "section.calendar": "Upcoming Macro & Earnings Calendar",
        "md.calendar": "Upcoming this week",
        "calendar.note": (
            "Times are shown in the selected timezone (default ET). "
            "Consensus is omitted when no free official figure exists. "
            "Earnings dates appear only when a company has confirmed them."
        ),
        "calendar.empty": "No scheduled macro releases or confirmed earnings in this window.",
        "calendar.source": "Source",
        "th.when": "When",
        "th.event": "Event",
        "th.previous": "Previous",
        "th.consensus": "Consensus",
        "th.actual": "Actual",
        "th.source": "Source",
        "event.CPI": "CPI",
        "event.PPI": "PPI",
        "event.NFP": "Nonfarm payrolls",
        "event.FOMC": "FOMC",
        "event.PCE": "PCE / personal income",
        "event.GDP": "GDP",
        "event.RETAIL": "Retail sales",
        "event.CLAIMS": "Jobless claims",
        "event.EARNINGS": "Earnings",
        "md.th.when": "When",
        "md.th.event": "Event",
        "md.th.previous": "Previous",
        "md.th.consensus": "Consensus",
        "md.th.actual": "Actual",
        "md.th.source": "Source",
        "md.calendar_note": (
            "Times default to America/New_York (ET). Consensus is shown as — "
            "when a free official figure is unavailable. Earnings dates are listed "
            "only when confirmed by the company."
        ),
        "section.risk": "Market Risk Thermometer",
        "risk.lede": (
            "A 3-second read of today's risk-on versus risk-off tone, "
            "from VIX, US high-yield credit spreads, and crypto Fear & Greed."
        ),
        "risk.composite": "Composite",
        "risk.tone.risk_on": "Risk-On",
        "risk.tone.neutral": "Neutral",
        "risk.tone.risk_off": "Risk-Off",
        "risk.tone.unavailable": "Unavailable",
        "risk.vix": "VIX",
        "risk.hy_oas": "US HY credit spread",
        "risk.fear_greed": "Crypto Fear & Greed",
        "risk.regime.calm": "Calm",
        "risk.regime.elevated": "Elevated",
        "risk.regime.stress": "Stress",
        "risk.regime.fear": "Fear",
        "risk.regime.neutral": "Neutral",
        "risk.regime.greed": "Greed",
        "risk.unavailable": "Unavailable",
        "risk.as_of": "As of",
        "risk.method_summary": "How this is computed",
        "risk.method": (
            "Each source is mapped to a 0–100 risk-on score. "
            "VIX maps 12 to 100 and 32 to 0. "
            "The US high-yield OAS (FRED BAMLH0A0HYM2) maps 2.50% to 100 and 7.50% to 0. "
            "Crypto Fear & Greed uses the published 0–100 index, where higher is greed. "
            "The composite is the equal-weight average of the sources that printed. "
            "60 or higher is Risk-On, below 40 is Risk-Off, otherwise Neutral. "
            "VIX below 16 is Calm, 16 to 25 is Elevated, and 25 or higher is Stress. "
            "HY OAS below 3.50% is Calm, 3.50% to 5.50% is Elevated, "
            "and 5.50% or higher is Stress. "
            "Fear & Greed at 44 or below is Fear, 45 to 55 is Neutral, and 56 or higher is Greed. "
            "A missing source is dropped from the average."
        ),
        "risk.scale.off": "Risk-Off",
        "risk.scale.neutral": "Neutral",
        "risk.scale.on": "Risk-On",
        "risk.partial": "The composite uses the sources that printed. A missing source is omitted.",
        "risk.gauge_aria": "Market risk gauge from Risk-Off to Risk-On",
        "risk.source.vix": "Yahoo Finance ^VIX",
        "risk.source.hy_oas": "FRED BAMLH0A0HYM2",
        "risk.source.fear_greed": "Alternative.me Fear & Greed",
        "warning.risk.vix": "VIX could not be loaded.",
        "warning.risk.hy_oas": "The US high-yield credit spread could not be loaded.",
        "warning.risk.fear_greed": "The Crypto Fear & Greed Index could not be loaded.",
        "warning.risk.all": "Market risk readings could not be loaded.",
        "md.risk": "Market Risk Thermometer",
        "section.polymarket": "Macro Prediction Odds (Polymarket)",
        "poly.lede": (
            "Live prediction-market probabilities for the next Fed decision, "
            "US recession risk, inflation, and other high-volume macro events."
        ),
        "poly.explain": "What these odds mean",
        "poly.explain_aria": "Explain Polymarket prediction-market odds",
        "poly.explain_body": (
            "Each percentage is the market-implied probability of that outcome, "
            "taken from Polymarket prices. It is a crowd forecast, not a guarantee "
            "and not investment advice. Volume is traded USD notional. "
            "A 24h change is the move in that probability, in percentage points."
        ),
        "poly.volume": "Volume",
        "poly.volume_24h": "24h volume",
        "poly.updated": "Updated",
        "poly.change_24h": "24h",
        "poly.open": "View on Polymarket",
        "poly.unavailable": "Macro prediction odds could not be loaded.",
        "poly.note": (
            "Market titles stay in Polymarket's original language. "
            "Odds are baked in at build time from the public Gamma API."
        ),
        "poly.source": "Source",
        "poly.yes": "Yes",
        "poly.no": "No",
        "poly.fed.hold": "No change",
        "poly.fed.cut25": "25 bps decrease",
        "poly.fed.cut50": "50+ bps decrease",
        "poly.fed.hike25": "25 bps increase",
        "poly.fed.hike50": "50+ bps increase",
        "poly.cat.fed_decision": "Fed decision",
        "poly.cat.fed": "Fed",
        "poly.cat.recession": "Recession",
        "poly.cat.inflation": "Inflation",
        "poly.cat.tariff": "Tariffs",
        "poly.cat.macro": "Macro",
        "warning.polymarket": "Polymarket macro odds could not be loaded.",
        "md.polymarket": "Macro Prediction Odds (Polymarket)",
        "section.news": "Today's top 3",
        "news.note": (
            "The day's most important global markets events: central banks, rates, "
            "inflation, currencies, commodities, and major moves in the US, China, "
            "Europe, and Asia. Each line says what happened. Links go to the original reports."
        ),
        "news.source": "Source",
        "news.published": "Published",
        "news.open": "Original story",
        "news.unavailable": "Today's top stories could not be loaded.",
        "news.incomplete": "Fewer than three market stories were available.",
        "news.original_language": (
            "Headlines and summaries stay in the source language so the wording is not changed."
        ),
        "section.highlights": "Comparison highlights",
        "md.highlights": "Comparison highlights",
        "highlights.note": (
            "Highlights use only fetched prints versus the prior reading. "
            "Gainers and losers are ranked by percent change, so a price in HKD "
            "is not compared with a price in USD. Missing data is omitted."
        ),
        "highlight.gainer": "1-day gainer: {label} ({symbol}) {change}",
        "highlight.loser": "1-day loser: {label} ({symbol}) {change}",
        "highlight.rel_volume": "Unusual relative volume: {label} ({symbol}) {rel}",
        "highlight.yield": "{label} yield {change} vs prior reading",
        "highlight.liquidity": "Fed net liquidity {change} vs prior reading",
        "highlight.dxy": "DXY {change} vs prior reading",
        "watchlist.preset": "Watchlist preset",
        "watchlist.custom": "Custom tickers",
        "watchlist.placeholder": "Add tickers, e.g. AMD, SMCI, 0700.HK",
        "watchlist.add": "Add",
        "watchlist.note": (
            "Custom tickers load from the public Yahoo Finance chart endpoint. "
            "Invalid symbols are skipped. Non-USD listings keep their own currency."
        ),
        "watchlist.loading": "Loading custom tickers from Yahoo Finance…",
        "watchlist.invalid": "Invalid ticker: {symbol}",
        "watchlist.fetch_error": "Could not load {symbol} from Yahoo Finance.",
        "watchlist.limit": "Custom ticker limit reached.",
        "watchlist.saved_local": "Saved only in your own browser.",
        "watchlist.remove": "Remove",
        "watchlist.remove_aria": "Remove {symbol}",
        "watchlist.clear": "Clear all",
        "watchlist.clear_aria": "Clear all custom tickers",
        "sector.custom": "Custom tickers",
        "preset.all": "All",
        "preset.tech-ai": "Tech & AI",
        "preset.healthcare": "Healthcare",
        "preset.cybersecurity": "Cybersecurity",
        "preset.china-tech": "China Tech Leaders",
        "preset.country-etfs": "Country ETFs",
        "md.sector.custom": "Custom tickers",
    },
    "zh": {
        "title": "Macro Pulse — MacroMeina 每日宏观仪表盘",
        "description": "MacroMeina YouTube 每日直播同款宏观与 AI 科技股看板。",
        "byline": "开发者：MacroMeina",
        "avatar_link": "MacroMeina 的 GitHub",
        "about.title": "关于 MacroMeina",
        "about.body": (
            "MacroMeina 直播人工智能、股票、加密货币与全球宏观经济。"
            "她是 macro-pulse 的开发者、作者与维护者。"
        ),
        "about.links": "MacroMeina 链接",
        "about.link.youtube": "YouTube @MacroMeina",
        "about.link.youtube_cn": "中文频道 @MacroMeinaCN",
        "about.link.x": "X @MacroMeina",
        "about.link.github": "GitHub @macromeina",
        "tip.coffee": "给我买本书",
        "lede": "MacroMeina YouTube 每日直播同款宏观与 AI 科技股看板",
        "last_updated": "最近更新",
        "et_suffix": "（美东）",
        "lang_switch": "语言",
        "channels": "MacroMeina 频道",
        "kpi_region": "关键宏观读数",
        "kpi.liquidity": "美联储净流动性",
        "kpi.ten_year": "美国 10 年期国债",
        "kpi.spread": "10年–2年利差",
        "kpi.dxy": "DXY",
        "section.yields": "美国国债收益率曲线",
        "section.liquidity": "美联储净流动性与资金面",
        "section.markets": "跨资产市场快照",
        "section.fx": "主要外汇货币对",
        "fx.note": (
            "报价方向：USD/JPY 或 USD/CNH 上升，表示美元走强、日元或离岸人民币走弱。"
            "EUR/USD 或 GBP/USD 上升，表示欧元或英镑相对美元走强。"
        ),
        "fx.fallback_note": (
            "本次构建未能从 Yahoo Finance 取得 USD/CNH（CNH=X），表中改用 CNY=X 的 USD/CNY。"
        ),
        "fx.unavailable": "本次构建未能获取外汇报价。",
        "th.pair": "货币对",
        "section.tech": "板块头部股追踪",
        "section.ai_prices": "AI Token 价格",
        "ai.group.closed": "闭源",
        "ai.group.open": "开源",
        "ai.rank_note": (
            "按 Artificial Analysis Intelligence Index v5.1 排列"
            "（截至 2026-12-21，每个模型取已公布最高分）。"
            "开源指权重可下载。数字为每百万 token 的美元价格，取自 OpenRouter 标准费率。"
        ),
        "ai.source_label": "来源",
        "ai.fetched": "获取于",
        "ai.fetch_failed": "本次构建未能获取价格。",
        "ai.unavailable": "暂无",
        "th.provider": "厂商",
        "th.model": "模型",
        "th.input_per_m": "输入 / 百万",
        "th.output_per_m": "输出 / 百万",
        "sector.all": "全部",
        "sector.tech": "热门 AI 与科技股",
        "sector.healthcare": "医疗健康头部股",
        "sector.cybersecurity": "网络安全头部股",
        "sector.china-tech": "中国科技",
        "sector.country-etfs": "国家 ETF",
        "sector.china-tech.note": (
            "价格为港元。港股 16:00（香港时间，美东 03:00）收盘；"
            "1日、5日、1月和年初至今涨跌幅使用该交易日的日线。"
            "成交量是股数，量比相对该股票自身的 20 日均量。"
        ),
        "sector.country-etfs.note": (
            "在美国上市的国家 ETF，以美元计价。"
            "这是截至 2026-12-21 的五只 3 年表现最好的国家 ETF。"
        ),
        "tech.note": (
            "成交量是股数。量比就是量倍：最新成交量除以该股自己的 20 日均量。"
            "达到或超过 1.30x 时高亮显示。"
            "MACD 是 12/26/9 柱状值。多头表示柱在零轴上方，金叉是柱由非正转正的那个交易日。"
            "量价把 1 日涨跌和相对上一交易日的成交量放在一起看。"
            "交易尚未收盘时，成交量会显得偏低。"
            "将指针悬停、聚焦或点按名称可查看简短简介。"
            "将指针悬停、聚焦或点按量比、MACD 或量价可查看简短说明；"
            "点按某一行的 MACD 可查看该股数字。"
        ),
        "th.volume": "成交量",
        "th.rel_vol": "量比",
        "th.macd": "MACD",
        "th.vol_price": "量价",
        "macd.cross_up": "金叉",
        "macd.cross_down": "死叉",
        "macd.bull": "多头",
        "macd.bear": "空头",
        "macd.flat": "持平",
        "tip.rel_vol": "量比：最新一个交易日的成交量除以该股自己的 20 日均量。",
        "tip.macd": (
            "日线 MACD(12, 26, 9) 柱状值（MACD 线减去信号线）用来看短期动能方向。"
            "金叉：柱刚由 ≤0 转为 >0（金叉上穿）。死叉：柱刚由 ≥0 转为 <0（死叉下穿）。"
            "多头：柱 >0（偏多）。空头：柱 <0（偏空）。持平：柱 ≈0。"
            "表格数字以价格点计；悬停或点按任一 MACD 单元格还会显示占股价百分比，"
            "便于比较不同价位股票的动能。"
        ),
        "tip.vol_price": "量价关系：把 1 日涨跌和最新成交量相对上一交易日的变化放在一起看。",
        "tip.macd.cross_up": "金叉上穿：柱刚由 ≤0 转为 >0。",
        "tip.macd.cross_down": "死叉下穿：柱刚由 ≥0 转为 <0。",
        "tip.macd.bull": "偏多：柱在零轴上方（>0）。",
        "tip.macd.bear": "偏空：柱在零轴下方（<0）。",
        "tip.macd.flat": "持平：柱接近 0（≈0）。",
        "tip.macd.line": "MACD",
        "tip.macd.signal": "信号线",
        "tip.macd.hist": "柱状值",
        "tip.macd.hist_pct": "柱状图占股价:",
        "tip.rel_vol_aria": "解释量比",
        "tip.macd_aria": "解释 MACD",
        "tip.vol_price_aria": "解释量价",
        "tip.macd_cell_aria": "查看本行的 MACD、信号线和柱状值",
        "tech.legend_summary": "如何阅读量比、MACD 与量价",
        "tech.legend.macd": (
            "MACD 数字是日线 MACD(12, 26, 9) 柱状值：MACD 线减去信号线。"
            "金叉表示柱刚由 ≤0 转为 >0（金叉上穿）。死叉表示柱刚由 ≥0 转为 <0（死叉下穿）。"
            "多头表示柱在零轴上方（偏多）。空头表示柱在零轴下方（偏空）。持平表示柱接近 0。"
            "表格数字以价格点计；悬停或点按任一 MACD 单元格还会显示占股价百分比，"
            "便于比较不同价位股票的动能。"
        ),
        "tech.legend.rel_vol": "量比是最新一个交易日的成交量除以 20 日均量。",
        "tech.legend.vol_price": "量价把 1 日涨跌和最新成交量相对上一交易日的变化放在一起看。",
        "vp.price_up_vol_up": "价涨量增",
        "vp.price_up_vol_down": "价涨量缩",
        "vp.price_up_vol_flat": "价涨量平",
        "vp.price_down_vol_up": "价跌量增",
        "vp.price_down_vol_down": "价跌量缩",
        "vp.price_down_vol_flat": "价跌量平",
        "vp.price_flat_vol_up": "价平量增",
        "vp.price_flat_vol_down": "价平量缩",
        "vp.price_flat_vol_flat": "价平量平",
        "curve_status": "曲线状态",
        "curve_note": (
            "曲线状态依据 10年–2年利差：低于 0 为倒挂，低于 10 个基点为平坦，否则为正常。"
        ),
        "th.tenor": "期限",
        "th.yield": "收益率",
        "th.date": "日期",
        "th.1d_bps": "1日 基点",
        "th.5d_bps": "5日 基点",
        "th.component": "项目",
        "th.series": "序列",
        "th.native": "原始值",
        "th.normalized": "标准化",
        "th.asset": "资产",
        "th.symbol": "代码",
        "th.last": "最新",
        "th.1d": "1日",
        "th.5d": "5日",
        "th.1m": "1月",
        "th.ytd": "年初至今",
        "window.1w": "1周",
        "window.4w": "4周",
        "change": "变动",
        "vs": "对比",
        "unit.millions": "百万美元",
        "unit.billions": "十亿美元",
        "unit.billions_short": "十亿",
        "alignment_note": "各项目使用各自最新观测值；日期可能相差数日。",
        "conversion_note": (
            "WALCL 与 WTREGEN 由百万美元换算为十亿美元。RRPONTSYD 本身已是十亿美元。"
        ),
        "warnings": "部分数据警告",
        "warning.calendar.missing": "{source} 发布日期缺失。",
        "warning.calendar.prints": "部分日历前值或实际值未能从 FRED 加载。",
        "warning.earnings_csv": "无法读取财报 CSV。",
        "warning.calendar.recovered": "实时 {source} 日历不可用；已使用内置官方日程。",
        "warning.unreadable": "无法加载 {source} 数据。",
        "warning.ai_prices": "无法加载 OpenRouter 的 token 价格。",
        "warning.fx.cny_fallback": "未能取得 USD/CNH（CNH=X）；已改用 CNY=X 的 USD/CNY。",
        "warning.profiles": (
            "未能从 Yahoo Finance 加载公司基本面。简介文字仍会显示，相关数字已省略。"
        ),
        "profile.close": "关闭",
        "chart_unavailable": "至少两个期限有数据后才能绘制收益率曲线。",
        "chart_unavailable_aria": "收益率曲线暂不可用",
        "chart_aria": "美国国债收益率曲线，含一周前与一月前对比",
        "chart.latest": "最新",
        "chart.1w": "一周前",
        "chart.1m": "一月前",
        "chart.legend": "收益率曲线图例",
        "sparkline_aria": "{label} 近期走势",
        "footer": (
            "MacroMeina 整理 · MIT 开源 · "
            "数据来自 FRED、Yahoo Finance、官方发布日历、公开新闻源、"
            "OpenRouter、Alternative.me 与 Polymarket"
        ),
        "status.Normal": "正常",
        "status.Flat": "平坦",
        "status.Inverted": "倒挂",
        "component.WALCL": "美联储总资产",
        "component.WTREGEN": "财政部 TGA 账户",
        "component.RRPONTSYD": "隔夜逆回购",
        "component.SOFR": "SOFR",
        "component.EFFR": "有效联邦基金利率",
        "market.DXY": "DXY",
        "market.Gold": "黄金",
        "market.BTC": "BTC",
        "market.SPX": "标普 500",
        "market.NDX": "纳斯达克 100",
        "market.VIX": "VIX",
        "channel.youtube": "YouTube @MacroMeina",
        "channel.youtube_cn": "中文频道 @MacroMeinaCN",
        "tech.NVDA": "英伟达",
        "tech.AAPL": "苹果",
        "tech.MSFT": "微软",
        "tech.AMZN": "亚马逊",
        "tech.GOOGL": "谷歌",
        "tech.META": "Meta",
        "tech.TSLA": "特斯拉",
        "tech.AVGO": "博通",
        "tech.TSM": "台积电",
        "tech.9984T": "软银集团",
        "tech.000660KS": "SK 海力士",
        "tech.AMD": "AMD",
        "tech.PLTR": "Palantir",
        "tech.ORCL": "甲骨文",
        "tech.LLY": "礼来",
        "tech.UNH": "联合健康",
        "tech.JNJ": "强生",
        "tech.PANW": "帕洛阿尔托网络",
        "tech.CRWD": "众击",
        "tech.FTNT": "飞塔",
        "tech.0700HK": "腾讯",
        "tech.9988HK": "阿里巴巴",
        "tech.3690HK": "美团",
        "tech.1810HK": "小米",
        "tech.1211HK": "比亚迪",
        "tech.9888HK": "百度",
        "tech.9618HK": "京东",
        "tech.9999HK": "网易",
        "tech.0981HK": "中芯国际",
        "tech.1024HK": "快手",
        "tech.EPU": "iShares MSCI 秘鲁",
        "tech.EWY": "iShares MSCI 韩国",
        "tech.COLO": "Global X MSCI 哥伦比亚",
        "tech.EWT": "iShares MSCI 台湾",
        "tech.GREK": "Global X MSCI 希腊",
        "channel.x": "X",
        "channel.instagram": "Instagram",
        "channel.more": "更多",
        "channel.github": "GitHub",
        "md.title": "Macro Pulse 早报",
        "md.generated": "生成于 {stamp}（{tz}），供 MacroMeina 直播准备。",
        "md.yields": "美国国债收益率曲线",
        "md.curve_status": "曲线状态",
        "md.th.tenor": "期限",
        "md.th.yield": "收益率",
        "md.th.date": "日期",
        "md.th.1d_bps": "1日（基点）",
        "md.th.5d_bps": "5日（基点）",
        "md.curve_note": "曲线状态依据 10Y-2Y 利差：倒挂 < 0，平坦 < 10 个基点，否则为正常。",
        "md.liquidity": "美联储净流动性与资金面",
        "md.formula": "公式",
        "md.net_liquidity": "净流动性",
        "md.alignment": "对齐说明",
        "md.th.component": "项目",
        "md.th.series": "序列",
        "md.th.native": "原始值",
        "md.th.normalized": "标准化",
        "md.th.window": "窗口",
        "md.th.prior_date": "对比日期",
        "md.th.prior_net": "对比净流动性",
        "md.th.change": "变动",
        "md.th.change_pct": "变动 %",
        "md.conversion_note": (
            "WALCL 与 WTREGEN 由百万美元换算为十亿美元（`数值 / 1,000`）。"
            "RRPONTSYD 本身已是十亿美元。"
        ),
        "md.markets": "跨资产市场",
        "md.fx": "主要外汇货币对",
        "md.fx_note": (
            "报价方向：USD/JPY 或 USD/CNH 上升，表示美元走强、日元或离岸人民币走弱。"
            "EUR/USD 或 GBP/USD 上升，表示欧元或英镑相对美元走强。"
        ),
        "md.th.pair": "货币对",
        "md.tech": "板块头部股追踪",
        "md.ai_prices": "AI Token 价格",
        "md.ai_closed": "闭源",
        "md.ai_open": "开源",
        "md.ai_fetched": "来源：[OpenRouter]({url})。获取于 {stamp}。",
        "md.ai_fetch_failed": "来源：[OpenRouter]({url})。本次构建未能获取价格。",
        "md.sector.tech": "热门 AI 与科技股追踪",
        "md.sector.healthcare": "医疗健康头部股（前三）",
        "md.sector.cybersecurity": "网络安全头部股（前三）",
        "md.sector.china-tech": "中国科技",
        "md.sector.country-etfs": "国家 ETF",
        "md.th.asset": "资产",
        "md.th.symbol": "代码",
        "md.th.last": "最新",
        "md.th.volume": "成交量",
        "md.th.rel_vol": "量比",
        "md.tech_note": (
            "成交量是股数。量比（量倍）= 最新成交量 / 20 日均量。达到或超过 1.30x 视为放量。"
            "MACD 为 12/26/9 柱。量价比较 1 日涨跌与相对上一交易日的成交量。"
        ),
        "md.warnings": "警告",
        "section.calendar": "本周宏观与财报日历",
        "md.calendar": "本周关注",
        "calendar.note": (
            "时间按所选时区显示（默认美东）。没有免费官方一致预期时显示 —。"
            "财报日期仅在公司确认后列出。"
        ),
        "calendar.empty": "该时间窗口内暂无已公布的宏观数据或已确认的财报。",
        "calendar.source": "来源",
        "th.when": "时间",
        "th.event": "事件",
        "th.previous": "前值",
        "th.consensus": "预期",
        "th.actual": "实际",
        "th.source": "来源",
        "event.CPI": "CPI",
        "event.PPI": "PPI",
        "event.NFP": "非农就业",
        "event.FOMC": "FOMC",
        "event.PCE": "PCE / 个人收入",
        "event.GDP": "GDP",
        "event.RETAIL": "零售销售",
        "event.CLAIMS": "初请失业金",
        "event.EARNINGS": "财报",
        "md.th.when": "时间",
        "md.th.event": "事件",
        "md.th.previous": "前值",
        "md.th.consensus": "预期",
        "md.th.actual": "实际",
        "md.th.source": "来源",
        "md.calendar_note": (
            "时间默认 America/New_York（美东）。没有免费官方一致预期时显示 —。"
            "财报日期仅在公司确认后列出。"
        ),
        "section.risk": "市场风险温度计",
        "risk.lede": (
            "用三秒看清当天偏风险偏好还是偏避险："
            "综合 VIX、美国高收益债信用利差和加密恐惧贪婪指数。"
        ),
        "risk.composite": "综合读数",
        "risk.tone.risk_on": "风险偏好",
        "risk.tone.neutral": "中性",
        "risk.tone.risk_off": "风险规避",
        "risk.tone.unavailable": "暂无",
        "risk.vix": "VIX",
        "risk.hy_oas": "美国高收益债利差",
        "risk.fear_greed": "加密恐惧贪婪",
        "risk.regime.calm": "平静",
        "risk.regime.elevated": "升温",
        "risk.regime.stress": "承压",
        "risk.regime.fear": "恐惧",
        "risk.regime.neutral": "中性",
        "risk.regime.greed": "贪婪",
        "risk.unavailable": "暂无",
        "risk.as_of": "截至",
        "risk.method_summary": "如何计算",
        "risk.method": (
            "每个来源先映射到 0–100 的风险偏好分数。"
            "VIX 从 12 对应 100、32 对应 0。"
            "美国高收益债期权调整利差（FRED BAMLH0A0HYM2）从 2.50% 对应 100、7.50% 对应 0。"
            "加密恐惧贪婪指数直接使用公布的 0–100 读数，越高越偏贪婪。"
            "综合读数是已成功获取来源的等权平均。"
            "60 及以上为风险偏好，低于 40 为风险规避，其余为中性。"
            "VIX 低于 16 为平静，16 至 25 为升温，25 及以上为承压。"
            "高收益债利差低于 3.50% 为平静，3.50% 至 5.50% 为升温，5.50% 及以上为承压。"
            "恐惧贪婪指数 44 及以下为恐惧，45 至 55 为中性，56 及以上为贪婪。"
            "缺失的来源不计入平均。"
        ),
        "risk.scale.off": "风险规避",
        "risk.scale.neutral": "中性",
        "risk.scale.on": "风险偏好",
        "risk.partial": "综合读数只使用已获取的来源，缺失项会省略。",
        "risk.gauge_aria": "从风险规避到风险偏好的市场风险刻度",
        "risk.source.vix": "Yahoo Finance ^VIX",
        "risk.source.hy_oas": "FRED BAMLH0A0HYM2",
        "risk.source.fear_greed": "Alternative.me 恐惧贪婪指数",
        "warning.risk.vix": "无法加载 VIX。",
        "warning.risk.hy_oas": "无法加载美国高收益债信用利差。",
        "warning.risk.fear_greed": "无法加载加密恐惧贪婪指数。",
        "warning.risk.all": "无法加载市场风险读数。",
        "md.risk": "市场风险温度计",
        "section.polymarket": "宏观预测概率 (Polymarket)",
        "poly.lede": (
            "Polymarket 上关于下次美联储决议、美国衰退风险、通胀及其他高成交宏观事件的即时概率。"
        ),
        "poly.explain": "这些概率代表什么",
        "poly.explain_aria": "说明 Polymarket 预测市场概率",
        "poly.explain_body": (
            "每个百分比是该结果的市场隐含概率，取自 Polymarket 价格。"
            "这是群体预测，不是保证，也不是投资建议。"
            "成交量是美元名义成交额。24 小时变动是该概率的百分点变化。"
        ),
        "poly.volume": "成交量",
        "poly.volume_24h": "24小时成交量",
        "poly.updated": "更新于",
        "poly.change_24h": "24小时",
        "poly.open": "在 Polymarket 查看",
        "poly.unavailable": "宏观预测概率暂时无法加载。",
        "poly.note": (
            "市场标题保持 Polymarket 原文。"
            "概率在构建页面时从公开 Gamma API 写入。"
        ),
        "poly.source": "来源",
        "poly.yes": "是",
        "poly.no": "否",
        "poly.fed.hold": "维持不变",
        "poly.fed.cut25": "降息 25 个基点",
        "poly.fed.cut50": "降息 50 个基点以上",
        "poly.fed.hike25": "加息 25 个基点",
        "poly.fed.hike50": "加息 50 个基点以上",
        "poly.cat.fed_decision": "美联储决议",
        "poly.cat.fed": "美联储",
        "poly.cat.recession": "衰退",
        "poly.cat.inflation": "通胀",
        "poly.cat.tariff": "关税",
        "poly.cat.macro": "宏观",
        "warning.polymarket": "无法加载 Polymarket 宏观预测概率。",
        "md.polymarket": "宏观预测概率 (Polymarket)",
        "section.news": "今日三大要闻",
        "news.note": (
            "当天最重要的全球市场事件：央行、利率、通胀、汇率、大宗商品，"
            "以及美国、中国、欧洲和亚洲的重大市场波动。"
            "每条用一句话说明发生了什么，并链到原始报道。"
        ),
        "news.source": "来源",
        "news.published": "发布时间",
        "news.open": "原文",
        "news.unavailable": "今日要闻暂时无法加载。",
        "news.incomplete": "今日可用的市场要闻不足三条。",
        "news.original_language": "标题和摘要保持原文，避免翻译改动原意。",
        "section.highlights": "对比要点",
        "md.highlights": "对比要点",
        "highlights.note": (
            "要点仅使用已拉取数据，并与上一笔读数对比。"
            "涨跌幅按百分比排序，港元价格不会和美元价格直接比较。缺失数据会省略。"
        ),
        "highlight.gainer": "1日涨幅居前：{label}（{symbol}）{change}",
        "highlight.loser": "1日跌幅居前：{label}（{symbol}）{change}",
        "highlight.rel_volume": "量比异常：{label}（{symbol}）{rel}",
        "highlight.yield": "{label} 收益率 {change}，对比上一笔读数",
        "highlight.liquidity": "美联储净流动性 {change}，对比上一笔读数",
        "highlight.dxy": "DXY {change}，对比上一笔读数",
        "watchlist.preset": "观察名单预设",
        "watchlist.custom": "自定义代码",
        "watchlist.placeholder": "添加代码，例如 AMD, SMCI, 0700.HK",
        "watchlist.add": "添加",
        "watchlist.note": (
            "自定义代码从公开的 Yahoo Finance 图表接口加载。无效代码会被跳过。"
            "非美元上市代码保留其交易货币。"
        ),
        "watchlist.loading": "正在从 Yahoo Finance 加载自定义代码…",
        "watchlist.invalid": "无效代码：{symbol}",
        "watchlist.fetch_error": "无法从 Yahoo Finance 加载 {symbol}。",
        "watchlist.limit": "已达到自定义代码数量上限。",
        "watchlist.saved_local": "只保存在你自己的浏览器里。",
        "watchlist.remove": "移除",
        "watchlist.remove_aria": "移除 {symbol}",
        "watchlist.clear": "全部清除",
        "watchlist.clear_aria": "清除全部自定义代码",
        "sector.custom": "自定义代码",
        "preset.all": "全部",
        "preset.tech-ai": "热门 AI 与科技股",
        "preset.healthcare": "医疗健康",
        "preset.cybersecurity": "网络安全",
        "preset.china-tech": "中国科技",
        "preset.country-etfs": "国家 ETF",
        "md.sector.custom": "自定义代码",
    },
}


def normalize_lang(value: str | None) -> Lang:
    """Return a supported language code, defaulting to English."""
    if value is None:
        return DEFAULT_LANG
    token = value.strip().lower().replace("_", "-")
    if token in {"zh", "zh-cn", "zh-hans", "cn", "chinese"}:
        return "zh"
    if token in {"en", "en-us", "en-gb", "english"}:
        return "en"
    raise ValueError("lang must be en or zh")


def html_lang_attr(lang: Lang) -> str:
    return "zh-CN" if lang == "zh" else "en"


def t(lang: Lang, key: str, **kwargs: str) -> str:
    catalog = STRINGS.get(lang) or STRINGS[DEFAULT_LANG]
    text = catalog.get(key) or STRINGS[DEFAULT_LANG].get(key) or key
    return text.format(**kwargs) if kwargs else text


_MOZILLA_STATUS_LINK = re.compile(
    r"\s*For more information check:\s*https://developer\.mozilla\.org/\S+",
    re.IGNORECASE,
)
_EXCEPTIONISH = re.compile(
    r"(HTTPStatusError|ConnectError|TimeoutException|Traceback|Client error|"
    r"developer\.mozilla\.org|GET https?://)",
    re.IGNORECASE,
)


def readable_warning_text(message: str, source: str = "") -> str:
    """Turn raw fetch/exception dumps into a short visitor-facing sentence."""
    text = _MOZILLA_STATUS_LINK.sub("", message or "").strip()
    first = text.splitlines()[0].strip() if text else ""
    if not first or _EXCEPTIONISH.search(first):
        if source:
            return t(DEFAULT_LANG, "warning.unreadable", source=source)
        return "Some data could not be loaded."
    return first


def format_warning(lang: Lang, item: object) -> str:
    """Return a localized warning sentence for dashboards and CLI output."""
    source = str(getattr(item, "source", "") or "")
    i18n_key = getattr(item, "i18n_key", None)
    message = str(getattr(item, "message", "") or "")
    if i18n_key:
        catalog = STRINGS.get(lang) or STRINGS[DEFAULT_LANG]
        template = catalog.get(i18n_key) or STRINGS[DEFAULT_LANG].get(i18n_key) or ""
        if "{source}" in template:
            return t(lang, i18n_key, source=source)
        return t(lang, i18n_key)
    cleaned = readable_warning_text(message, source)
    english_fallback = (
        t("en", "warning.unreadable", source=source) if source else "Some data could not be loaded."
    )
    if lang == "zh" and cleaned == english_fallback:
        return t("zh", "warning.unreadable", source=source or "来源")
    return cleaned


def translate_status(lang: Lang, status: str | None) -> str:
    if not status:
        return "N/A"
    key = STATUS_KEYS.get(status)
    return t(lang, key) if key else status


def translate_component(lang: Lang, series_id: str, fallback: str) -> str:
    key = COMPONENT_KEYS.get(series_id)
    return t(lang, key) if key else fallback


def translate_market(lang: Lang, label: str) -> str:
    key = MARKET_KEYS.get(label)
    return t(lang, key) if key else label


def translate_tech(lang: Lang, label: str) -> str:
    key = TECH_KEYS.get(label)
    return t(lang, key) if key else label


def component_i18n_key(series_id: str) -> str | None:
    return COMPONENT_KEYS.get(series_id)


def market_i18n_key(label: str) -> str | None:
    return MARKET_KEYS.get(label)


def tech_i18n_key(label: str) -> str | None:
    return TECH_KEYS.get(label)


def status_i18n_key(status: str | None) -> str | None:
    if not status:
        return None
    return STATUS_KEYS.get(status)


def event_i18n_key(kind: str) -> str | None:
    key = f"event.{kind}"
    if key in STRINGS[DEFAULT_LANG]:
        return key
    return None


def translate_event_kind(lang: Lang, kind: str) -> str:
    key = event_i18n_key(kind)
    return t(lang, key) if key else kind


def calendar_event_label(lang: Lang, kind: str, title: str, period: str | None) -> str:
    label = translate_event_kind(lang, kind)
    if kind == "EARNINGS":
        return title if lang == "en" else f"{label} · {title}"
    if lang == "zh":
        if kind == "CLAIMS":
            return label
        if period:
            return f"{label}（{period}）"
        return label
    if period and kind in {"CPI", "PPI", "NFP", "GDP", "PCE", "RETAIL", "FOMC", "CLAIMS"}:
        return f"{label} ({period})"
    return title if kind != "CLAIMS" else label
