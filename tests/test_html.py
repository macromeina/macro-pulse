"""HTML dashboard rendering, escaping, SVG, and CLI output."""

from __future__ import annotations

from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

from typer.testing import CliRunner

from macro_pulse.cli import app
from macro_pulse.html import (
    avatar_asset_path,
    publish_dashboard_avatar,
    render_brief_html,
    render_yield_curve_svg,
)
from macro_pulse.models import (
    CompanyProfile,
    FxRow,
    FxSnapshot,
    LiquidityComponent,
    LiquidityDelta,
    LiquiditySnapshot,
    MarketRow,
    MarketsSnapshot,
    MorningBrief,
    NewsItem,
    NewsSnapshot,
    RiskComponent,
    RiskThermometerSnapshot,
    TechRow,
    TechSnapshot,
    WarningItem,
    YieldCurveSnapshot,
    YieldRow,
)

runner = CliRunner()


class _TagCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append(tag)


class _TipButtonParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.buttons: list[dict[str, str]] = []
        self._depth = 0
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {key: "" if value is None else value for key, value in attrs}
        if self._depth == 0 and tag == "a" and "tip-btn" in attr.get("class", "").split():
            self._depth = 1
            self._parts = []
            self.buttons.append(attr)
            return
        if self._depth:
            self._depth += 1
            if tag == "svg":
                self.buttons[-1]["svg"] = "1"

    def handle_endtag(self, tag: str) -> None:
        if not self._depth:
            return
        self._depth -= 1
        if self._depth == 0:
            self.buttons[-1]["text"] = "".join(self._parts).strip()

    def handle_data(self, data: str) -> None:
        if self._depth:
            self._parts.append(data)


def _tip_buttons(html: str) -> list[dict[str, str]]:
    parser = _TipButtonParser()
    parser.feed(html)
    parser.close()
    return parser.buttons


def _sample_brief(*, missing: bool = False, hostile: bool = False) -> MorningBrief:
    warning_message = "<script>alert(1)</script> & boom" if hostile else "series unavailable"
    yields = YieldCurveSnapshot(
        rows=[
            YieldRow(
                series_id="DGS3MO",
                label="3M",
                value=None if missing else 4.20,
                change_1d_bps=None if missing else 1.0,
                value_1w=None if missing else 4.18,
                value_1m=None if missing else 4.12,
            ),
            YieldRow(
                series_id="DGS2",
                label="2Y",
                value=None if missing else 4.10,
                change_1d_bps=None if missing else -2.0,
                value_1w=None if missing else 4.08,
                value_1m=None if missing else 4.02,
            ),
            YieldRow(
                series_id="DGS10",
                label="10Y & long",
                value=None if missing else 4.25,
                change_1d_bps=None if missing else 5.0,
                change_5d_bps=None if missing else 8.0,
                value_1w=None if missing else 4.16,
                value_1m=None if missing else 4.05,
            ),
            YieldRow(
                series_id="DGS30",
                label="30Y",
                value=None if missing else 4.50,
                change_1d_bps=None if missing else 3.0,
                value_1w=None if missing else 4.44,
                value_1m=None if missing else 4.30,
            ),
            YieldRow(series_id="T10Y2Y", label="10Y-2Y", value=None if missing else 0.15),
            YieldRow(series_id="T10Y3M", label="10Y-3M", value=None if missing else 0.05),
        ],
        curve_status=None if missing else "Normal",
        spread_10y2y=None if missing else 0.15,
        spread_10y3m=None if missing else 0.05,
        warnings=[WarningItem(source="FRED:DGS30", message=warning_message)] if missing else [],
    )
    liquidity = LiquiditySnapshot(
        components=[
            LiquidityComponent(
                series_id="WALCL",
                label="Fed total assets",
                native_value=None if missing else 6_740_000,
                native_unit="millions_usd",
                value_billions=None if missing else 6_740.0,
                display_unit="billions_usd",
            ),
            LiquidityComponent(
                series_id="WTREGEN",
                label="Treasury General Account",
                native_value=None if missing else 840_000,
                native_unit="millions_usd",
                value_billions=None if missing else 840.0,
                display_unit="billions_usd",
            ),
            LiquidityComponent(
                series_id="RRPONTSYD",
                label="Overnight reverse repo",
                native_value=None if missing else 10.0,
                native_unit="billions_usd",
                value_billions=None if missing else 10.0,
                display_unit="billions_usd",
            ),
            LiquidityComponent(
                series_id="SOFR",
                label="SOFR",
                native_value=None if missing else 4.31,
                native_unit="percent",
                value_percent=None if missing else 4.31,
                display_unit="percent",
            ),
            LiquidityComponent(
                series_id="EFFR",
                label="Effective fed funds",
                native_value=None if missing else 4.33,
                native_unit="percent",
                value_percent=None if missing else 4.33,
                display_unit="percent",
            ),
        ],
        net_liquidity_billions=None if missing else 5_890.0,
        net_liquidity_trillions=None if missing else 5.89,
        history_billions=[] if missing else [5800.0, 5820.0, 5855.0, 5890.0],
        history_dates=[]
        if missing
        else [date(2026, 12, 16), date(2026, 12, 17), date(2026, 12, 18), date(2026, 12, 19)],
        deltas=[
            LiquidityDelta(
                window="1w",
                change_billions=None if missing else 12.4,
                change_percent=None if missing else 0.21,
            ),
            LiquidityDelta(
                window="4w",
                change_billions=None if missing else -8.1,
                change_percent=None if missing else -0.14,
            ),
        ],
        warnings=[WarningItem(source="FRED:WALCL", message=warning_message)] if missing else [],
    )
    markets = MarketsSnapshot(
        rows=[
            MarketRow(
                symbol="DX-Y.NYB",
                label="DXY",
                price=None if missing else 106.44,
                change_1d_pct=None if missing else 0.37,
                sparkline=[] if missing else [105.1, 105.4, 105.8, 106.2, 106.44],
                sparkline_dates=[]
                if missing
                else [
                    date(2026, 12, 15),
                    date(2026, 12, 16),
                    date(2026, 12, 17),
                    date(2026, 12, 18),
                    date(2026, 12, 19),
                ],
            ),
            MarketRow(
                symbol="GC=F",
                label="Gold",
                price=None if missing else 3677.90,
                change_1d_pct=None if missing else -1.52,
            ),
            MarketRow(
                symbol="BTC-USD",
                label="BTC <spot>" if hostile else "BTC",
                price=None if missing else 98000.0,
                change_1d_pct=None if missing else 3.20,
                sparkline=[] if missing else [95000.0, 96200.0, 97100.0, 98000.0],
            ),
            MarketRow(
                symbol="^GSPC",
                label="S&P 500",
                price=None if missing else 7301.33,
                change_1d_pct=None if missing else 1.46,
                change_5d_pct=None if missing else 3.33,
                change_1m_pct=None if missing else -0.30,
                change_ytd_pct=None if missing else 6.66,
            ),
        ],
        warnings=[WarningItem(source="Yahoo:BTC-USD", message=warning_message)] if missing else [],
    )
    fx = FxSnapshot(
        rows=[
            FxRow(
                pair="USD/JPY",
                label="USD/JPY",
                symbol="JPY=X",
                requested_symbol="JPY=X",
                digits=2,
                price=None if missing else 157.42,
                change_1d_pct=None if missing else 0.21,
                change_5d_pct=None if missing else -0.44,
                change_1m_pct=None if missing else 1.12,
                change_ytd_pct=None if missing else 3.05,
            ),
            FxRow(
                pair="USD/CNH",
                label="USD/CNH",
                symbol="CNH=X",
                requested_symbol="CNH=X",
                digits=4,
                price=None if missing else 7.2841,
                change_1d_pct=None if missing else -0.08,
            ),
            FxRow(
                pair="EUR/USD",
                label="EUR/USD",
                symbol="EURUSD=X",
                requested_symbol="EURUSD=X",
                digits=4,
                price=None if missing else 1.0842,
                change_1d_pct=None if missing else 0.15,
            ),
            FxRow(
                pair="GBP/USD",
                label="GBP/USD",
                symbol="GBPUSD=X",
                requested_symbol="GBPUSD=X",
                digits=4,
                price=None if missing else 1.2735,
                change_1d_pct=None if missing else -0.11,
            ),
        ],
        warnings=[WarningItem(source="Yahoo:JPY=X", message=warning_message)] if missing else [],
    )
    tech = TechSnapshot(
        rows=[
            TechRow(
                symbol="NVDA",
                label="NVIDIA <chip>" if hostile else "NVIDIA",
                sector="tech",
                price=None if missing else 120.5,
                change_1d_pct=None if missing else 1.25,
                change_5d_pct=None if missing else 3.10,
                change_1m_pct=None if missing else -2.40,
                change_ytd_pct=None if missing else 18.60,
                volume=None if missing else 182_400_000,
                avg_volume_20d=None if missing else 128_450_000,
                rel_volume=None if missing else 1.42,
                macd=None if missing else 1.24,
                macd_signal=None if missing else 0.82,
                macd_histogram=None if missing else 0.42,
                macd_state=None if missing else "bull",
                volume_price=None if missing else "price_up_vol_up",
            ),
            TechRow(
                symbol="AAPL",
                label="Apple",
                sector="tech",
                price=None if missing else 228.0,
                change_1d_pct=None if missing else -0.4,
                volume=None if missing else 55_000_000,
                rel_volume=None if missing else 0.98,
                macd=None if missing else -0.5,
                macd_signal=None if missing else -0.32,
                macd_histogram=None if missing else -0.18,
                macd_state=None if missing else "bear",
                volume_price=None if missing else "price_down_vol_up",
            ),
            TechRow(
                symbol="LLY",
                label="Eli Lilly",
                sector="healthcare",
                price=None if missing else 780.0,
                volume=None if missing else 3_200_000,
                rel_volume=None if missing else 1.11,
            ),
            TechRow(
                symbol="PANW",
                label="Palo Alto Networks",
                sector="cybersecurity",
                price=None if missing else 190.0,
                volume=None if missing else 4_800_000,
                rel_volume=None if missing else 1.35,
            ),
            TechRow(
                symbol="9984.T",
                label="SoftBank Group",
                sector="tech",
                currency="JPY",
                price=None if missing else 9420.0,
                volume=None if missing else 8_100_000,
                rel_volume=None if missing else 1.05,
            ),
            TechRow(
                symbol="000660.KS",
                label="SK Hynix",
                sector="tech",
                currency="KRW",
                price=None if missing else 185000.0,
                volume=None if missing else 3_400_000,
                rel_volume=None if missing else 1.22,
            ),
            TechRow(
                symbol="0700.HK",
                label="Tencent",
                sector="china-tech",
                currency="HKD",
                price=None if missing else 349.4,
                change_1d_pct=None if missing else 1.1,
                volume=None if missing else 23_621_470,
                rel_volume=None if missing else 1.08,
            ),
            TechRow(
                symbol="EPU",
                label="iShares MSCI Peru",
                sector="country-etfs",
                currency="USD",
                price=None if missing else 73.41,
                change_1d_pct=None if missing else 0.4,
                volume=None if missing else 17_180,
                rel_volume=None if missing else 0.8,
            ),
        ],
        warnings=[WarningItem(source="Yahoo:NVDA", message=warning_message)] if missing else [],
    )
    risk = RiskThermometerSnapshot(
        components=[
            RiskComponent(
                key="vix",
                value=None if missing else 14.50,
                observation_date=None if missing else date(2026, 12, 23),
                regime=None if missing else "Calm",
                score=None if missing else 87.5,
                unit="index",
                source="Yahoo Finance",
                available=not missing,
            ),
            RiskComponent(
                key="hy_oas",
                value=None if missing else 3.55,
                observation_date=None if missing else date(2026, 12, 23),
                regime=None if missing else "Elevated",
                score=None if missing else 79.0,
                unit="percent",
                source="FRED",
                available=not missing,
            ),
            RiskComponent(
                key="fear_greed",
                value=None if missing else 62,
                observation_date=None if missing else date(2026, 12, 24),
                regime=None if missing else "Greed",
                score=None if missing else 62.0,
                unit="index",
                source="Alternative.me",
                available=not missing,
            ),
        ],
        composite_score=None if missing else 76,
        tone=None if missing else "Risk-On",
        available_count=0 if missing else 3,
    )
    news = NewsSnapshot(
        items=[
            NewsItem(
                headline="Chip stocks fall after export-control bill"
                if not hostile
                else "Chip <stocks> fall & rally",
                summary="A House bill tightening AI chip export controls hit semiconductor shares.",
                source="CNBC",
                url="https://www.cnbc.com/example/chip-export-controls.html",
                published_display="2026-12-19 10:04 ET",
            ),
            NewsItem(
                headline="Dollar steadies ahead of US inflation data",
                summary="The dollar held steady as traders waited for the next inflation report.",
                source="Reuters",
                url="https://www.reuters.com/example/dollar-inflation.html",
                published_display="2026-12-19 08:21 ET",
            ),
            NewsItem(
                headline="Tankers hit in latest Gulf escalation",
                summary=(
                    "Attacks on tankers near Iraq and the UAE raised concern "
                    "for Gulf oil shipping."
                ),
                source="Investing.com",
                url="https://www.investing.com/example/gulf-tankers.html",
                published_display="2026-12-19 09:42 ET",
            ),
        ]
    )
    return MorningBrief(
        generated_at=datetime(2026, 12, 19, 16, 37, tzinfo=ZoneInfo("America/New_York")),
        timezone="America/New_York",
        yields=yields,
        liquidity=liquidity,
        markets=markets,
        fx=fx,
        tech=tech,
        news=news,
        risk=risk,
    )


def test_html_has_valid_structure_and_dashboard_sections() -> None:
    html = render_brief_html(_sample_brief())
    parser = _TagCollector()
    parser.feed(html)
    parser.close()

    assert html.startswith("<!DOCTYPE html>")
    assert "<html lang=\"en\">" in html
    assert "<title>Macro Pulse — MacroMeina Daily Macro Dashboard</title>" in html
    assert "MACROMEINA" in html
    assert 'data-i18n="byline">Built by MacroMeina · Developer</p>' in html
    assert "Daily macro &amp; AI stocks dashboard from the MacroMeina YouTube livestream" in html
    assert "YouTube @MacroMeina" in html
    assert "中文频道 @MacroMeinaCN" in html
    assert 'class="yt-icon"' in html
    assert "Sector Watchlists" in html
    assert "Tech &amp; AI" in html
    assert "Healthcare Leaders" in html
    assert "Cybersecurity Leaders" in html
    assert "China Tech Leaders" in html
    assert "Country ETFs" in html
    assert 'data-sector-tab="china-tech"' in html
    assert 'data-sector-tab="country-etfs"' in html
    assert 'value="china-tech"' in html
    assert 'value="country-etfs"' in html
    assert "HK$349.40 HKD" in html
    assert "23.6M" in html
    assert "17.2K" in html
    assert "Prices are in HKD" in html
    assert "0700.HK" in html
    assert 'return "china-tech"' in html
    assert 'return "country-etfs"' in html
    assert 'sym.slice(-3) === ".HK"' in html
    assert "NVIDIA" in html
    assert "Eli Lilly" in html
    assert "Palo Alto Networks" in html
    assert "SoftBank Group" in html
    assert "SK Hynix" in html
    assert "¥9,420 JPY" in html
    assert "₩185,000 KRW" in html
    assert 'data-sector-tab="healthcare"' in html
    assert "182.4M" in html
    assert "1.42x" in html
    assert "rel-hot" in html
    assert "Last Updated" in html
    assert "Fed Net Liquidity" in html
    assert "US Treasury Yield Curve" in html
    assert "Cross-Asset Market Snapshot" in html
    assert "Major FX Pairs" in html
    assert 'id="fx"' in html
    assert 'data-i18n="section.fx"' in html
    assert "USD/JPY" in html
    assert "157.42" in html
    assert "1.0842" in html
    assert "1.2735" in html
    assert "7.2841" in html
    assert "Quote direction:" in html
    assert html.index('id="markets"') < html.index('id="fx"')
    assert html.index('id="fx"') < html.index('id="tech"')
    assert "https://www.youtube.com/@MacroMeina" in html
    assert "https://www.youtube.com/@MacroMeinaCN" in html
    assert "https://x.com/MacroMeina" in html
    assert "https://www.instagram.com/macromeina" in html
    assert "https://linktr.ee/macromeina" in html
    assert "https://github.com/macromeina/macro-pulse" in html
    footer = (
        "Curated by MacroMeina · Open-source under MIT · "
        "Data from FRED, Yahoo Finance, official release calendars, "
        "public news feeds, OpenRouter, Alternative.me, and Polymarket"
    )
    assert footer in html
    assert "Upcoming Macro &amp; Earnings Calendar" in html
    assert 'data-i18n="section.calendar"' in html
    assert "Comparison highlights" in html
    assert 'data-i18n="section.highlights"' in html
    assert "Today&#x27;s top 3" in html or "Today's top 3" in html
    assert 'data-i18n="section.news"' in html
    assert 'id="news"' in html
    assert html.index('id="about"') < html.index('id="news"')
    assert html.index('id="news"') < html.index('class="kpi-grid"')
    assert html.index('class="kpi-grid"') < html.index('id="risk"')
    assert html.index('id="risk"') < html.index('id="gold-cycle"')
    assert html.index('id="gold-cycle"') < html.index('id="polymarket"')
    assert html.index('id="polymarket"') < html.index('id="highlights"')
    assert 'data-i18n="section.risk"' in html
    assert 'data-i18n="section.gold_cycle"' in html
    assert "Gold &amp; Dollar Cycle" in html or "Gold & Dollar Cycle" in html
    assert 'data-i18n="section.polymarket"' in html
    assert "Macro Prediction Odds (Polymarket)" in html
    assert "Market Risk Thermometer" in html
    assert "Risk-On" in html
    assert "3.55%" in html
    assert 'data-risk-component="vix"' in html
    assert 'data-risk-component="hy_oas"' in html
    assert 'data-risk-component="fear_greed"' in html
    assert "How this is computed" in html
    assert "Chip stocks fall after export-control bill" in html
    assert "Dollar steadies ahead of US inflation data" in html
    assert "Tankers hit in latest Gulf escalation" in html
    assert html.count('class="news-item"') == 3
    assert "data-preset-select" in html
    assert "data-custom-input" in html
    assert "macro_pulse_preset" in html
    assert "macro_pulse_tickers" in html
    assert "macro_pulse_tickers_backup" in html
    assert "macro_pulse_ticker_cache" in html
    assert "query1.finance.yahoo.com/v8/finance/chart/" in html
    assert "proxy.cors.dev" in html
    assert r"/\{(\w+)\}/g" in html
    expected_tags = {"html", "head", "body", "header", "section", "table", "svg", "footer"}
    assert expected_tags <= set(parser.tags)
    assert "$5.890T" in html
    assert "4.25%" in html
    assert "Normal" in html


def test_html_escapes_untrusted_strings() -> None:
    html = render_brief_html(_sample_brief(missing=True, hostile=True))
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "BTC &lt;spot&gt;" in html
    assert "S&amp;P 500" in html
    assert "NVIDIA &lt;chip&gt;" in html
    assert "10Y &amp; long" in html
    assert "Chip &lt;stocks&gt; fall &amp; rally" in html
    assert "Chip <stocks> fall & rally" not in html


def test_svg_yield_curve_renders_points_and_handles_missing_series() -> None:
    full = render_yield_curve_svg(_sample_brief())
    assert '<svg class="yield-chart"' in full
    assert "polyline" in full
    assert "curve-1w" in full
    assert "curve-1m" in full
    assert "1 week ago" in full
    assert "1 month ago" in full
    assert "3M" in full and "30Y" in full
    assert "4.25%" not in full

    partial_brief = _sample_brief()
    thirty = next(row for row in partial_brief.yields.rows if row.series_id == "DGS30")
    thirty.value = None
    partial = render_yield_curve_svg(partial_brief)
    assert '<svg class="yield-chart"' in partial
    assert "N/A" in partial
    assert "polyline" in partial

    empty = render_yield_curve_svg(_sample_brief(missing=True))
    assert "Yield curve chart unavailable" in empty
    assert "<svg" not in empty

    no_history = _sample_brief()
    for row in no_history.yields.rows:
        row.value_1w = None
        row.value_1m = None
    latest_only = render_yield_curve_svg(no_history)
    assert '<svg class="yield-chart"' in latest_only
    assert "curve-1w" not in latest_only
    assert "curve-1m" not in latest_only
    assert "Latest" in latest_only


def test_html_missing_series_keeps_layout_and_na() -> None:
    html = render_brief_html(_sample_brief(missing=True))
    assert "N/A" in html
    assert "Partial data warnings" in html
    assert "FRED:WALCL" in html
    assert "Yield curve chart unavailable" in html
    assert "WALCL - WTREGEN - RRPONTSYD" in html


def test_cli_brief_html_output(mocked_upstreams, tmp_path: Path) -> None:
    out = tmp_path / "nested" / "index.html"
    result = runner.invoke(
        app,
        ["brief", "--format", "html", "--output", str(out), "--tz", "America/New_York"],
    )
    assert result.exit_code == 0, result.output
    html = out.read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in html
    assert "Macro Pulse" in html
    assert '<svg class="yield-chart"' in html
    assert "America/New_York" in html
    avatar = out.parent / "macromeina-avatar.webp"
    assert avatar.is_file()
    assert 'src="macromeina-avatar.webp"' in html


def test_cli_dashboard_writes_site_directory(mocked_upstreams, tmp_path: Path) -> None:
    site = tmp_path / "site"
    result = runner.invoke(app, ["dashboard", "--output", str(site)])
    assert result.exit_code == 0, result.output
    assert (site / "index.html").exists()
    assert (site / "brief.json").exists()
    assert (site / "brief.md").exists()
    assert (site / "calendar.json").exists()
    assert (site / ".nojekyll").exists()
    assert (site / "macromeina-avatar.webp").is_file()
    assert (site / "favicon.ico").is_file()
    assert (site / "favicon-32.png").is_file()
    assert (site / "apple-touch-icon.png").is_file()
    index = (site / "index.html").read_text(encoding="utf-8")
    assert "Macro Pulse" in index
    assert 'src="macromeina-avatar.webp"' in index
    assert 'href="favicon.ico"' in index
    assert "0700.HK" in index
    assert "EPU" in index
    assert 'id="fx"' in index
    assert "USD/JPY" in index
    assert "EUR/USD" in index
    assert "proxy.cors.dev" in index
    assert 'value="china-tech"' in index
    calendar = (site / "calendar.json").read_text(encoding="utf-8")
    assert "America/New_York" in calendar


def test_html_format_rejected_for_yields(mocked_upstreams) -> None:
    result = runner.invoke(app, ["yields", "--format", "html"])
    assert result.exit_code != 0


def test_html_shows_macromeina_avatar_and_about_before_kpis() -> None:
    html = render_brief_html(_sample_brief())
    assert 'class="avatar"' in html
    assert 'src="macromeina-avatar.webp"' in html
    assert 'alt="MacroMeina"' in html
    assert 'href="https://github.com/macromeina"' in html
    assert 'id="about"' in html
    assert 'data-i18n="about.title">About MacroMeina</h2>' in html
    assert (
        "MacroMeina hosts livestreams about AI, stocks, crypto, and the global macro economy. "
        "She is the developer, author, and maintainer of macro-pulse."
    ) in html
    assert 'data-i18n="about.link.youtube">YouTube @MacroMeina</a>' in html
    assert 'data-i18n="about.link.youtube_cn">YouTube @MacroMeinaCN</a>' in html
    assert 'data-i18n="about.link.x">X @MacroMeina</a>' in html
    assert 'data-i18n="about.link.github">GitHub @macromeina</a>' in html
    assert "https://www.youtube.com/@MacroMeina" in html
    assert "https://www.youtube.com/@MacroMeinaCN" in html
    assert "https://x.com/MacroMeina" in html
    assert html.index('id="about"') < html.index('id="news"')
    assert html.index('id="news"') < html.index('class="kpi-grid"')
    assert html.index('class="kpi-grid"') < html.index('id="risk"')
    assert "发开者" not in html


def test_html_tip_button_links_to_buy_me_a_coffee() -> None:
    url = "https://buymeacoffee.com/macromeina"
    html = render_brief_html(_sample_brief())
    buttons = _tip_buttons(html)
    assert len(buttons) == 1
    button = buttons[0]
    assert button["href"] == url
    assert button["target"] == "_blank"
    assert button["rel"] == "noopener noreferrer"
    assert button["text"] == "Buy me a book"
    assert button["aria-label"] == "Buy me a book"
    assert button.get("data-i18n-aria") == "tip.coffee"
    assert button.get("svg") == "1"
    assert 'data-i18n="tip.coffee">Buy me a book</span>' in html
    assert html.count(url) == 1
    assert html.index('class="tip-btn"') > html.index('id="about"')
    assert html.index('class="tip-btn"') < html.index('class="about-links"')
    assert html.index('class="tip-btn"') < html.index('class="kpi-grid"')
    assert "stripe.com" not in html.lower()
    assert "cdn.buymeacoffee.com" not in html
    assert "buymeacoffee.com/widget" not in html
    assert "<script src=" not in html
    assert '"tip.coffee": "Buy me a book"' in html
    assert '"tip.coffee": "给我买本书"' in html
    assert "background: #d4a017; color: #fff;" in html
    assert ".tip-btn:hover { border-color: #9a7209; background: #c4920a; color: #fff;" in html
    assert ".tip-icon { display: block; flex: 0 0 auto; color: #fff; }" in html

    chinese = _tip_buttons(render_brief_html(_sample_brief(), lang="zh"))
    assert len(chinese) == 1
    assert chinese[0]["href"] == url
    assert chinese[0]["target"] == "_blank"
    assert chinese[0]["rel"] == "noopener noreferrer"
    assert chinese[0]["text"] == "给我买本书"
    assert chinese[0]["aria-label"] == "给我买本书"


def test_html_publishes_avatar_beside_output(tmp_path: Path) -> None:
    destination = publish_dashboard_avatar(tmp_path)
    assert destination == tmp_path / "macromeina-avatar.webp"
    assert destination.read_bytes() == avatar_asset_path().read_bytes()
    assert len(destination.read_bytes()) < 20_000


def _png_size(data: bytes) -> tuple[int, int]:
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    assert data[12:16] == b"IHDR"
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    return width, height


def test_html_links_favicon_and_writes_icons_to_site_output(tmp_path: Path) -> None:
    html = render_brief_html(_sample_brief())
    assert 'rel="icon" href="favicon.ico"' in html
    assert 'rel="icon" type="image/png" href="favicon-32.png" sizes="32x32"' in html
    assert 'rel="apple-touch-icon" href="apple-touch-icon.png" sizes="180x180"' in html
    assert 'href="/favicon' not in html
    assert html.index('rel="icon"') < html.index("<style>")

    site = tmp_path / "site"
    publish_dashboard_avatar(site)
    ico = (site / "favicon.ico").read_bytes()
    png32 = (site / "favicon-32.png").read_bytes()
    touch = (site / "apple-touch-icon.png").read_bytes()
    assets = avatar_asset_path().parent
    assert ico == (assets / "favicon.ico").read_bytes()
    assert png32 == (assets / "favicon-32.png").read_bytes()
    assert touch == (assets / "apple-touch-icon.png").read_bytes()
    assert ico[:4] == b"\x00\x00\x01\x00"
    count = int.from_bytes(ico[4:6], "little")
    assert count == 3
    widths = [ico[6 + index * 16] for index in range(count)]
    assert sorted(widths) == [16, 32, 48]
    assert _png_size(png32) == (32, 32)
    assert _png_size(touch) == (180, 180)


def test_html_includes_language_toggle_and_i18n_runtime() -> None:
    html = render_brief_html(_sample_brief())
    assert 'class="lang-switch"' in html
    assert 'data-lang="en"' in html
    assert 'data-lang="zh"' in html
    assert ">EN</button>" in html
    assert ">中文</button>" in html
    assert 'data-i18n="kpi.liquidity"' in html
    assert 'data-i18n="component.WALCL"' in html
    assert 'data-i18n="status.Normal"' in html
    assert "macro_pulse_lang" in html
    assert "URLSearchParams" in html
    assert "history.replaceState" in html
    assert "localStorage" in html
    assert "美联储总资产" in html
    assert "财政部 TGA 账户" in html
    assert "隔夜逆回购" in html
    assert "有效联邦基金利率" in html
    assert "黄金" in html
    assert "标普 500" in html
    assert "纳斯达克 100" in html
    assert "板块头部股追踪" in html
    assert "医疗健康头部股" in html
    assert "网络安全头部股" in html
    assert "量比" in html
    assert "量价" in html
    assert "价涨量增" in html
    assert 'data-i18n="th.macd"' in html
    assert 'data-i18n="th.vol_price">Vol/Price</span>' in html
    assert 'data-i18n="th.volume">Volume</th>' in html
    assert 'data-i18n="th.rel_vol">Rel Vol</span>' in html
    assert "+0.420" in html
    assert 'data-i18n="macd.bull">Bull</span>' in html
    assert 'data-i18n="vp.price_up_vol_up">Price up, vol up</td>' in html
    assert 'data-i18n="vp.price_down_vol_up">Price down, vol up</td>' in html
    assert "本周宏观与财报日历" in html
    assert "对比要点" in html
    assert "观察名单预设" in html
    assert "初请失业金" in html
    assert "data-channel-nav" in html
    assert '"status.Normal": "正常"' in html or '"status.Normal":"正常"' in html
    assert '"status.Flat": "平坦"' in html or '"status.Flat":"平坦"' in html
    assert '"status.Inverted": "倒挂"' in html or '"status.Inverted":"倒挂"' in html


def test_html_lang_zh_bakes_chinese_default_and_keeps_toggle() -> None:
    html = render_brief_html(_sample_brief(), lang="zh")
    assert '<html lang="zh-CN">' in html
    assert "<title>Macro Pulse — MacroMeina 每日宏观仪表盘</title>" in html
    assert 'data-i18n="section.liquidity">美联储净流动性与资金面</h2>' in html
    assert 'data-i18n="component.WALCL">美联储总资产</td>' in html
    assert 'data-i18n="component.WTREGEN">财政部 TGA 账户</td>' in html
    assert 'data-i18n="component.RRPONTSYD">隔夜逆回购</td>' in html
    assert 'data-i18n="component.EFFR">有效联邦基金利率</td>' in html
    assert 'data-i18n="market.Gold">黄金</span>' in html
    assert 'data-i18n="market.SPX">标普 500</span>' in html
    assert 'data-i18n="section.tech">板块头部股追踪</h2>' in html
    assert 'data-i18n="section.calendar">本周宏观与财报日历</h2>' in html
    assert 'data-i18n="section.highlights">对比要点</h2>' in html
    assert 'data-i18n="section.news">今日三大要闻</h2>' in html
    assert 'data-i18n="section.risk">市场风险温度计</h2>' in html
    assert 'data-i18n="section.gold_cycle">黄金与美元周期</h2>' in html
    assert 'data-i18n="section.polymarket">宏观预测概率 (Polymarket)</h2>' in html
    assert 'data-i18n="risk.tone.risk_on">风险偏好</span>' in html
    assert "如何计算" in html
    assert "标题和摘要保持原文，避免翻译改动原意。" in html
    assert 'data-i18n="watchlist.preset">观察名单预设</span>' in html
    assert 'data-i18n="tech.NVDA">英伟达</span>' in html
    assert 'data-i18n="tech.LLY">礼来</span>' in html
    assert 'data-i18n="tech.PANW">帕洛阿尔托网络</span>' in html
    assert 'data-i18n="tech.9984T">软银集团</span>' in html
    assert 'data-i18n="tech.000660KS">SK 海力士</span>' in html
    assert 'data-i18n="tech.0700HK">腾讯</span>' in html
    assert 'data-i18n="tech.EPU">iShares MSCI 秘鲁</span>' in html
    assert 'data-i18n="sector.china-tech">中国科技</h3>' in html
    assert 'data-i18n="sector.country-etfs">国家 ETF</h3>' in html
    assert 'data-i18n="preset.china-tech">中国科技</option>' in html
    assert "HK$349.40 HKD" in html
    assert 'data-i18n="th.macd">MACD</span>' in html
    assert 'data-i18n="th.vol_price">量价</span>' in html
    assert 'data-i18n="macd.bull">多头</span>' in html
    assert 'data-i18n="vp.price_up_vol_up">价涨量增</td>' in html
    assert 'data-i18n="vp.price_down_vol_up">价跌量增</td>' in html
    assert "医疗健康头部股" in html
    assert "网络安全头部股" in html
    assert "MacroMeina YouTube 每日直播同款宏观与 AI 科技股看板" in html
    assert 'data-i18n="byline">开发者：MacroMeina</p>' in html
    assert 'data-i18n="about.title">关于 MacroMeina</h2>' in html
    assert "她是 macro-pulse 的开发者、作者与维护者。" in html
    assert 'data-i18n="about.link.youtube_cn">中文频道 @MacroMeinaCN</a>' in html
    assert "发开者" not in html
    assert 'data-channel="zh"' in html
    assert 'data-i18n="status.Normal">正常</span>' in html
    assert 'data-lang="zh"' in html
    assert "Fed total assets" in html
    assert "WALCL" in html
    assert "$5.890T" in html
    assert "4.25%" in html


def test_custom_ticker_note_and_removal_controls() -> None:
    html = render_brief_html(_sample_brief())
    published, script_tag, _script = html.partition("<script>")
    assert script_tag == "<script>"
    assert 'id="custom-tickers-privacy"' in published
    assert 'aria-describedby="custom-tickers-privacy"' in published
    assert 'aria-labelledby="custom-tickers-label"' in published
    assert 'data-i18n="watchlist.saved_local"' in published
    assert "Saved only in your own browser." in published
    assert 'data-custom-clear' in published
    assert "data-custom-export" in published
    assert "data-custom-import" in published
    assert "data-custom-count" in published
    assert "0 / 80 saved" in published
    assert 'type="button" class="custom-clear"' in published
    assert 'data-i18n="watchlist.clear"' in published
    assert 'data-i18n-aria="watchlist.clear_aria"' in published
    assert 'aria-label="Clear all custom tickers"' in published
    assert ">Clear all</button>" in published
    assert "data-remove-ticker" not in published
    assert 'data-remove-ticker="' in html
    assert 'remove: "Remove"' in html
    assert 'removeAria: "Remove {symbol}"' in html
    assert 'clear: "Clear all"' in html
    assert 'clearAria: "Clear all custom tickers"' in html
    assert 'remove: "移除"' in html
    assert 'clear: "全部清除"' in html

    zh = render_brief_html(_sample_brief(), lang="zh")
    zh_published = zh.partition("<script>")[0]
    assert "只保存在你自己的浏览器里。" in zh_published
    assert ">全部清除</button>" in zh_published
    assert 'aria-label="清除全部自定义代码"' in zh_published
    assert "data-remove-ticker" not in zh_published
    assert 'data-i18n="watchlist.saved_local">只保存在你自己的浏览器里。</p>' in zh_published


def test_html_zh_escapes_untrusted_strings() -> None:
    html = render_brief_html(_sample_brief(missing=True, hostile=True), lang="zh")
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "BTC &lt;spot&gt;" in html
    assert "S&amp;P 500" not in html
    assert "标普 500" in html
    assert "10Y &amp; long" in html
    assert "部分数据警告" in html
    assert '<html lang="zh-CN">' in html


def test_cli_brief_html_lang_zh(mocked_upstreams, tmp_path: Path) -> None:
    out = tmp_path / "index.html"
    result = runner.invoke(
        app,
        ["brief", "--format", "html", "--lang", "zh", "--output", str(out)],
    )
    assert result.exit_code == 0, result.output
    html = out.read_text(encoding="utf-8")
    assert '<html lang="zh-CN">' in html
    assert "美联储总资产" in html
    assert 'class="lang-switch"' in html
    assert "history.replaceState" in html


def test_cli_brief_markdown_lang_zh(mocked_upstreams) -> None:
    result = runner.invoke(app, ["brief", "--format", "markdown", "--lang", "zh"])
    assert result.exit_code == 0, result.output
    assert "# Macro Pulse 早报" in result.output
    assert "## 美国国债收益率曲线" in result.output
    assert "曲线状态: **正常**" in result.output
    assert "美联储总资产" in result.output
    assert "财政部 TGA 账户" in result.output
    assert "黄金" in result.output
    assert "标普 500" in result.output
    assert "WALCL" in result.output
    assert "## 板块头部股追踪" in result.output
    assert "### 热门 AI 与科技股追踪" in result.output
    assert "### 医疗健康头部股（前三）" in result.output
    assert "### 网络安全头部股（前三）" in result.output
    assert "英伟达" in result.output
    assert "礼来" in result.output
    assert "众击" in result.output
    assert "量比" in result.output
    assert "## 本周关注" in result.output
    assert "## 对比要点" in result.output


def test_cli_invalid_lang_rejected(mocked_upstreams) -> None:
    result = runner.invoke(app, ["brief", "--format", "markdown", "--lang", "fr"])
    assert result.exit_code != 0


def test_watchlist_indicator_tooltips_and_legend() -> None:
    html = render_brief_html(_sample_brief())
    published = html.partition("<script>")[0]
    assert 'id="indicator-popover"' in html
    assert 'data-col-tip="rel_vol"' in published
    assert 'data-col-tip="macd"' in published
    assert 'data-col-tip="vol_price"' in published
    assert 'class="col-tip"' in published
    legend = 'data-i18n="tech.legend_summary">How to read Rel Vol, MACD, and Vol/Price'
    assert f"{legend}</summary>" in html
    assert "MACD line minus signal line" in html
    assert "MACD 线减去信号线" in html
    assert 'data-macd-tip="1"' in published
    assert 'data-macd-state="bull"' in published
    assert 'data-macd="+1.24"' in published
    assert 'data-macd-signal="+0.820"' in published
    assert 'data-macd-histogram="+0.420"' in published
    assert 'data-macd-hist-pct="+0.35%"' in published
    assert 'data-macd-hist-pct="-0.08%"' in published
    assert "+0.420" in published
    assert 'title="MACD ' not in published
    assert "just flipped from ≤0 to >0" in html
    assert "Histogram (% of price):" in html
    assert "柱状图占股价:" in html
    assert "% of price" in html
    assert "占股价百分比" in html
    assert "金叉上穿" in html
    assert "死叉下穿" in html

    zh = render_brief_html(_sample_brief(), lang="zh")
    assert 'data-i18n="tech.legend_summary">如何阅读量比、MACD 与量价</summary>' in zh
    assert 'aria-label="解释 MACD"' in zh
    assert 'aria-label="查看本行的 MACD、信号线和柱状值"' in zh
    assert "量价关系" in zh
    assert "柱状图占股价:" in zh
    assert 'data-macd-hist-pct="+0.35%"' in zh


def test_macd_hist_pct_is_na_when_price_is_missing_or_zero() -> None:
    brief = _sample_brief()
    brief.tech.rows[0].price = None
    brief.tech.rows[1].price = 0
    html = render_brief_html(brief)
    published = html.partition("<script>")[0]
    assert 'data-macd-histogram="+0.420"' in published
    assert 'data-macd-hist-pct="N/A"' in published
    assert "NaN" not in published
    nvda = published.split('data-symbol="NVDA"', 1)[1].split("</tr>", 1)[0]
    aapl = published.split('data-symbol="AAPL"', 1)[1].split("</tr>", 1)[0]
    assert 'data-macd-hist-pct="N/A"' in nvda
    assert 'data-macd-hist-pct="N/A"' in aapl
    assert "+0.420" in nvda
    assert "-0.180" in aapl


def test_watchlist_names_open_a_profile_popover() -> None:
    html = render_brief_html(_sample_brief())
    assert 'class="name-tip"' in html
    assert 'data-symbol="NVDA"' in html
    assert 'data-symbol="0700.HK"' in html
    assert 'data-symbol="EPU"' in html
    assert 'aria-haspopup="dialog"' in html
    assert 'id="company-popover"' in html
    assert 'role="dialog"' in html
    assert "graphics processors and AI computing systems" in html
    assert "英伟达设计图形处理器和人工智能计算系统" in html
    assert "Peruvian equities" in html
    assert "秘鲁股票指数" in html
    assert "腾讯运营微信" in html
    assert "Hover, focus, or tap a name" in html
    assert "将指针悬停、聚焦或点按名称" in html


def test_profile_popup_escapes_external_text_and_keeps_missing_figures_null() -> None:
    brief = _sample_brief(hostile=True)
    brief.tech.profiles = [
        CompanyProfile(
            symbol="NVDA",
            kind="equity",
            description_en="Designs chips",
            description_zh="设计芯片",
            sector="<script>alert(1)</script>",
            industry="Semiconductors",
            price_currency="USD",
            financial_currency="USD",
            market_cap=1234.0,
            revenue=None,
            net_income=None,
            profit_margin=0.5,
            trailing_pe=None,
        )
    ]
    html = render_brief_html(brief)
    assert "<script>alert(1)</script>" not in html
    assert "\\u003cscript>alert(1)\\u003c/script>" in html
    assert '"marketCap": 1234.0' in html
    assert '"revenue": null' in html
    assert '"netIncome": null' in html
    assert '"trailingPe": null' in html
    assert "NVIDIA &lt;chip&gt;" in html
