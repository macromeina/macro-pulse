"""CLI coverage for yields, liquidity, markets, and brief."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from macro_pulse.cli import app
from tests.conftest import mock_all_upstreams

runner = CliRunner()


def test_yields_table_markdown_json(mocked_upstreams) -> None:
    table = runner.invoke(app, ["yields", "--format", "table"])
    assert table.exit_code == 0, table.output
    assert "10Y" in table.output
    assert "Curve status" in table.output

    markdown = runner.invoke(app, ["yields", "--format", "markdown"])
    assert markdown.exit_code == 0, markdown.output
    assert "## US Treasury Yield Curve" in markdown.output
    assert "4.25%" in markdown.output

    payload = runner.invoke(app, ["yields", "--format", "json"])
    assert payload.exit_code == 0, payload.output
    data = json.loads(payload.output)
    assert data["curve_status"] == "Normal"
    assert any(row["series_id"] == "DGS10" and row["value"] == 4.25 for row in data["rows"])


def test_liquidity_formats(mocked_upstreams) -> None:
    markdown = runner.invoke(app, ["liquidity", "--format", "markdown"])
    assert markdown.exit_code == 0, markdown.output
    assert "WALCL - WTREGEN - RRPONTSYD" in markdown.output
    assert "5.890 T USD" in markdown.output

    payload = runner.invoke(app, ["liquidity", "--format", "json"])
    data = json.loads(payload.output)
    assert data["net_liquidity_billions"] == 5890.0

    table = runner.invoke(app, ["liquidity", "--format", "table"])
    assert table.exit_code == 0
    assert "Net liquidity" in table.output


def test_markets_formats_and_tickers(mocked_upstreams) -> None:
    table = runner.invoke(app, ["markets", "--format", "table"])
    assert table.exit_code == 0, table.output
    assert "S&P 500" in table.output
    assert "BTC" in table.output

    markdown = runner.invoke(app, ["markets", "--format", "markdown"])
    assert "## Cross-Asset Markets" in markdown.output

    payload = runner.invoke(app, ["markets", "--format", "json", "--tickers", "AAPL"])
    data = json.loads(payload.output)
    assert [row["symbol"] for row in data["rows"]] == ["AAPL"]


def test_brief_formats_and_output_file(mocked_upstreams, tmp_path: Path) -> None:
    table = runner.invoke(app, ["brief", "--format", "table", "--tz", "America/New_York"])
    assert table.exit_code == 0, table.output
    assert "Morning Brief" in table.output
    assert "Net liquidity" in table.output

    out = tmp_path / "brief.md"
    markdown = runner.invoke(
        app,
        ["brief", "--format", "markdown", "--output", str(out), "--tz", "America/New_York"],
    )
    assert markdown.exit_code == 0, markdown.output
    assert out.exists()
    text = out.read_text(encoding="utf-8")
    assert "# Macro Pulse Morning Brief" in text
    assert "America/New_York" in text
    assert "## Sector Watchlists" in text
    assert "### Tech & AI Watchlist" in text
    assert "### Healthcare Leaders (Top 3)" in text
    assert "### Cybersecurity Leaders (Top 3)" in text
    assert "NVDA" in text
    assert "LLY" in text
    assert "CRWD" in text
    assert "Rel Vol" in text
    assert "## Upcoming this week" in text
    assert "## Comparison highlights" in text
    assert "## Major FX Pairs" in text
    assert "USD/JPY" in text
    assert "157.42" in text
    assert "1.0842" in text
    assert "## Market Risk Thermometer" in text
    assert "## Gold & Dollar Cycle" in text

    payload = runner.invoke(app, ["brief", "--format", "json"])
    data = json.loads(payload.output)
    assert data["timezone"] == "America/New_York"
    assert data["liquidity"]["net_liquidity_billions"] == 5890.0
    assert data["yields"]["curve_status"] == "Normal"
    assert len(data["markets"]["rows"]) == 6
    assert [row["label"] for row in data["fx"]["rows"]] == [
        "USD/JPY",
        "USD/CNH",
        "EUR/USD",
        "GBP/USD",
    ]
    assert data["fx"]["rows"][0]["price"] == 157.42
    assert data["fx"]["rows"][2]["price"] == 1.0842
    assert len(data["tech"]["rows"]) == 35
    tech_symbols = [row["symbol"] for row in data["tech"]["sectors"]["tech"]]
    assert "9984.T" in tech_symbols
    assert "000660.KS" in tech_symbols
    softbank = next(row for row in data["tech"]["rows"] if row["symbol"] == "9984.T")
    hynix = next(row for row in data["tech"]["rows"] if row["symbol"] == "000660.KS")
    assert softbank["currency"] == "JPY"
    assert hynix["currency"] == "KRW"
    assert data["tech"]["rows"][0]["symbol"] == "NVDA"
    assert data["tech"]["rows"][0]["volume"] == 182_400_000
    assert data["tech"]["rows"][0]["rel_volume"] > 1.3
    assert data["tech"]["rows"][0]["macd"] is not None
    assert data["tech"]["rows"][0]["volume_price"] is not None
    assert data["highlights"]["items"]
    assert data["liquidity"]["prior_change_billions"] is not None
    assert [row["symbol"] for row in data["tech"]["sectors"]["healthcare"]] == [
        "LLY",
        "UNH",
        "JNJ",
    ]
    assert [row["symbol"] for row in data["tech"]["sectors"]["cybersecurity"]] == [
        "PANW",
        "CRWD",
        "FTNT",
    ]
    assert [row["symbol"] for row in data["tech"]["sectors"]["china-tech"]][0] == "0700.HK"
    assert [row["symbol"] for row in data["tech"]["sectors"]["country-etfs"]] == [
        "EPU",
        "EWY",
        "COLO",
        "EWT",
        "GREK",
    ]
    tencent = next(row for row in data["tech"]["rows"] if row["symbol"] == "0700.HK")
    peru = next(row for row in data["tech"]["rows"] if row["symbol"] == "EPU")
    assert tencent["currency"] == "HKD"
    assert peru["currency"] == "USD"


def test_brief_partial_failure_does_not_crash(mocked_upstreams) -> None:
    mocked_upstreams.reset()
    mock_all_upstreams(mocked_upstreams, fail_series="WALCL", fail_ticker="BTC-USD")

    result = runner.invoke(app, ["brief", "--format", "markdown"])
    assert result.exit_code == 0, result.output
    assert "N/A" in result.output
    assert "Warnings" in result.output
    assert "FRED:WALCL" in result.output
    assert "Yahoo:BTC-USD" in result.output


def test_invalid_timezone() -> None:
    result = runner.invoke(app, ["brief", "--tz", "Not/AZone"])
    assert result.exit_code != 0


def test_invalid_format_is_rejected(mocked_upstreams) -> None:
    result = runner.invoke(app, ["markets", "--format", "xml"])
    assert result.exit_code != 0
    assert "format must be" in result.output
