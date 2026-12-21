"""Watchlist presets and custom ticker parsing."""

from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from macro_pulse.cli import app
from macro_pulse.watchlist import (
    normalize_preset,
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
    assert sectors_for_preset("healthcare") == ("healthcare",)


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
