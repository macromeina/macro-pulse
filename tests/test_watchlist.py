"""Watchlist presets and custom ticker parsing."""

from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from macro_pulse.cli import app
from macro_pulse.watchlist import (
    normalize_preset,
    normalize_yahoo_symbol,
    parse_custom_tickers,
    sectors_for_preset,
)

runner = CliRunner()


def test_normalize_preset_aliases_and_default() -> None:
    assert normalize_preset(None) == "all"
    assert normalize_preset("TECH") == "tech-ai"
    assert normalize_preset("tech-ai") == "tech-ai"
    assert normalize_preset("healthcare") == "healthcare"
    assert normalize_preset("cyber") == "cybersecurity"
    assert normalize_preset("china") == "china-tech"
    assert normalize_preset("HK") == "china-tech"
    assert normalize_preset("country_etfs") == "country-etfs"
    assert normalize_preset("ETFS") == "country-etfs"
    assert sectors_for_preset("healthcare") == ("healthcare",)
    assert sectors_for_preset("china-tech") == ("china-tech",)
    assert sectors_for_preset(None) == (
        "tech",
        "healthcare",
        "cybersecurity",
        "china-tech",
        "country-etfs",
    )


def test_normalize_preset_rejects_unknown() -> None:
    with pytest.raises(ValueError, match="preset must be one of"):
        normalize_preset("energy")


def test_parse_custom_tickers_valid_invalid_and_limit() -> None:
    valid, invalid = parse_custom_tickers("AMD, SMCI, !!!, AMD, 9984.t")
    assert valid == ["AMD", "SMCI", "9984.T"]
    assert invalid == ["!!!"]

    crowded = ",".join(f"T{i}" for i in range(15))
    valid, invalid = parse_custom_tickers(crowded)
    assert len(valid) == 12
    assert invalid


def test_parse_custom_tickers_caret_chinese_commas_and_futures() -> None:
    valid, invalid = parse_custom_tickers("brk.b，^vix; btc-usd、^GSPC GC=F")
    assert valid == ["BRK-B", "^VIX", "BTC-USD", "^GSPC", "GC=F"]
    assert invalid == []


def test_normalize_yahoo_share_class_keeps_exchange_suffixes() -> None:
    assert normalize_yahoo_symbol("brk.b") == "BRK-B"
    assert normalize_yahoo_symbol("BF.B") == "BF-B"
    assert normalize_yahoo_symbol("BRK-B") == "BRK-B"
    for symbol in (
        "0700.HK",
        "7203.T",
        "VOD.L",
        "SHOP.TO",
        "RY.TO",
        "BMW.DE",
        "600519.SS",
        "000001.SZ",
        "9984.T",
        "000660.KS",
    ):
        assert normalize_yahoo_symbol(symbol) == symbol

    valid, invalid = parse_custom_tickers("BRK.B, BRK-B, BF.B, 0700.HK, 7203.T, VOD.L")
    assert valid == ["BRK-B", "BF-B", "0700.HK", "7203.T", "VOD.L"]
    assert invalid == []


def test_cli_tech_preset_and_custom_tickers(mocked_upstreams) -> None:
    payload = runner.invoke(
        app,
        [
            "tech",
            "--format",
            "json",
            "--preset",
            "healthcare",
            "--tickers",
            "AMD,SMCI",
        ],
    )
    assert payload.exit_code == 0, payload.output
    data = json.loads(payload.output)
    assert data["preset"] == "healthcare"
    assert [row["symbol"] for row in data["sectors"]["healthcare"]] == ["LLY", "UNH", "JNJ"]
    assert data["sectors"]["tech"] == []
    assert data["sectors"]["cybersecurity"] == []
    assert data["sectors"]["china-tech"] == []
    assert data["sectors"]["country-etfs"] == []
    assert [row["symbol"] for row in data["sectors"]["custom"]] == ["AMD", "SMCI"]
    assert data["custom_tickers"] == ["AMD", "SMCI"]


def test_cli_brief_preset_and_watchlist_tickers(mocked_upstreams) -> None:
    payload = runner.invoke(
        app,
        [
            "brief",
            "--format",
            "json",
            "--preset",
            "cybersecurity",
            "--watchlist-tickers",
            "AMD",
        ],
    )
    assert payload.exit_code == 0, payload.output
    data = json.loads(payload.output)
    assert data["tech"]["preset"] == "cybersecurity"
    assert [row["symbol"] for row in data["tech"]["sectors"]["cybersecurity"]] == [
        "PANW",
        "CRWD",
        "FTNT",
    ]
    assert [row["symbol"] for row in data["tech"]["sectors"]["custom"]] == ["AMD"]
    assert data["highlights"]["items"]


def test_cli_invalid_preset_and_custom_ticker(mocked_upstreams) -> None:
    bad_preset = runner.invoke(app, ["tech", "--preset", "energy"])
    assert bad_preset.exit_code != 0

    payload = runner.invoke(
        app,
        ["tech", "--format", "json", "--preset", "healthcare", "--tickers", "!!!"],
    )
    assert payload.exit_code == 0, payload.output
    data = json.loads(payload.output)
    assert data["sectors"]["custom"] == []
    assert any(item["source"] == "ticker:!!!" for item in data["warnings"])


CHINA_SYMBOLS = [
    "0700.HK",
    "9988.HK",
    "3690.HK",
    "1810.HK",
    "1211.HK",
    "9888.HK",
    "9618.HK",
    "9999.HK",
    "0981.HK",
    "1024.HK",
]
COUNTRY_ETF_SYMBOLS = ["EPU", "EWY", "COLO", "EWT", "GREK"]


def test_cli_china_tech_and_country_etf_presets(mocked_upstreams) -> None:
    china = runner.invoke(app, ["tech", "--format", "json", "--preset", "hk"])
    assert china.exit_code == 0, china.output
    data = json.loads(china.output)
    assert data["preset"] == "china-tech"
    rows = data["sectors"]["china-tech"]
    assert [row["symbol"] for row in rows] == CHINA_SYMBOLS
    assert data["sectors"]["tech"] == []
    assert data["sectors"]["country-etfs"] == []
    assert all(row["currency"] == "HKD" for row in rows)
    tencent = rows[0]
    assert tencent["price"] == 349.4
    assert tencent["volume"] == 1_200_000
    assert tencent["change_1d_pct"] is not None
    assert tencent["rel_volume"] is not None

    replaced = runner.invoke(
        app,
        ["tech", "--format", "json", "--preset", "china-tech", "--china-tickers", "0700.HK"],
    )
    assert replaced.exit_code == 0, replaced.output
    narrowed = json.loads(replaced.output)
    assert [row["symbol"] for row in narrowed["sectors"]["china-tech"]] == ["0700.HK"]

    etfs = runner.invoke(app, ["tech", "--format", "json", "--preset", "etfs"])
    assert etfs.exit_code == 0, etfs.output
    etf_data = json.loads(etfs.output)
    assert etf_data["preset"] == "country-etfs"
    etf_rows = etf_data["sectors"]["country-etfs"]
    assert [row["symbol"] for row in etf_rows] == COUNTRY_ETF_SYMBOLS
    assert all(row["currency"] == "USD" for row in etf_rows)
    assert etf_data["sectors"]["china-tech"] == []

    brief = runner.invoke(
        app,
        ["brief", "--format", "json", "--china-tickers", "0700.HK"],
    )
    assert brief.exit_code == 0, brief.output
    brief_data = json.loads(brief.output)
    assert brief_data["tech"]["preset"] == "all"
    assert [row["symbol"] for row in brief_data["tech"]["sectors"]["china-tech"]] == ["0700.HK"]
    assert len(brief_data["tech"]["sectors"]["tech"]) == 14
    assert [row["symbol"] for row in brief_data["tech"]["sectors"]["country-etfs"]] == (
        COUNTRY_ETF_SYMBOLS
    )

    markdown = runner.invoke(
        app,
        ["tech", "--format", "markdown", "--lang", "zh", "--preset", "china-tech"],
    )
    assert markdown.exit_code == 0, markdown.output
    assert "中国科技" in markdown.output
    assert "腾讯" in markdown.output
    assert "HK$349.40 HKD" in markdown.output
    assert "港元" in markdown.output
