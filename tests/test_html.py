"""HTML dashboard rendering, escaping, SVG, and CLI output."""

from __future__ import annotations

from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

from typer.testing import CliRunner

from macro_pulse.cli import app
from macro_pulse.html import render_brief_html, render_yield_curve_svg
from macro_pulse.models import (
    LiquidityComponent,
    LiquidityDelta,
    LiquiditySnapshot,
    MarketRow,
    MarketsSnapshot,
    MorningBrief,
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


def _sample_brief(*, missing: bool = False, hostile: bool = False) -> MorningBrief:
    warning_message = "<script>alert(1)</script> & boom" if hostile else "series unavailable"
    yields = YieldCurveSnapshot(
        rows=[
            YieldRow(
                series_id="DGS3MO",
                label="3M",
                value=None if missing else 4.20,
                change_1d_bps=None if missing else 1.0,
            ),
            YieldRow(
                series_id="DGS2",
                label="2Y",
                value=None if missing else 4.10,
                change_1d_bps=None if missing else -2.0,
            ),
            YieldRow(
                series_id="DGS10",
                label="10Y & long",
                value=None if missing else 4.25,
                change_1d_bps=None if missing else 5.0,
                change_5d_bps=None if missing else 8.0,
            ),
            YieldRow(
                series_id="DGS30",
                label="30Y",
                value=None if missing else 4.50,
                change_1d_bps=None if missing else 3.0,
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
    return MorningBrief(
        generated_at=datetime(2026, 12, 19, 16, 37, tzinfo=ZoneInfo("America/New_York")),
        timezone="America/New_York",
        yields=yields,
        liquidity=liquidity,
        markets=markets,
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
    assert "by MacroMeina" in html
    assert "Daily macro liquidity, yields &amp; cross-asset dashboard" in html
    assert "Last Updated" in html
    assert "Fed Net Liquidity" in html
    assert "US Treasury Yield Curve" in html
    assert "Cross-Asset Market Snapshot" in html
    assert "https://www.youtube.com/@MacroMeina" in html
    assert "https://www.youtube.com/@MacroMeinaCN" in html
    assert "https://x.com/MacroMeina" in html
    assert "https://www.instagram.com/macromeina" in html
    assert "https://linktr.ee/macromeina" in html
    assert "https://github.com/macromeina/macro-pulse" in html
    footer = "Curated by MacroMeina · Open-source under MIT · Data from FRED &amp; Yahoo Finance"
    assert footer in html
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
    assert "10Y &amp; long" in html


def test_svg_yield_curve_renders_points_and_handles_missing_series() -> None:
    full = render_yield_curve_svg(_sample_brief())
    assert '<svg class="yield-chart"' in full
    assert "polyline" in full
    assert "4.25%" in full
    assert "3M" in full and "30Y" in full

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


def test_cli_dashboard_writes_site_directory(mocked_upstreams, tmp_path: Path) -> None:
    site = tmp_path / "site"
    result = runner.invoke(app, ["dashboard", "--output", str(site)])
    assert result.exit_code == 0, result.output
    assert (site / "index.html").exists()
    assert (site / "brief.json").exists()
    assert (site / "brief.md").exists()
    assert (site / ".nojekyll").exists()
    assert "Macro Pulse" in (site / "index.html").read_text(encoding="utf-8")


def test_html_format_rejected_for_yields(mocked_upstreams) -> None:
    result = runner.invoke(app, ["yields", "--format", "html"])
    assert result.exit_code != 0
