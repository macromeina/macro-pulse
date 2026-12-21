"""Comparison highlights from fetched snapshot values only."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from macro_pulse.highlights import compute_highlights
from macro_pulse.models import (
    LiquiditySnapshot,
    MarketRow,
    MarketsSnapshot,
    MorningBrief,
    TechRow,
    TechSnapshot,
    YieldCurveSnapshot,
    YieldRow,
)


def _brief(**kwargs) -> MorningBrief:
    defaults = dict(
        generated_at=datetime(2026, 12, 21, 8, 0, tzinfo=ZoneInfo("America/New_York")),
        timezone="America/New_York",
        yields=YieldCurveSnapshot(
            rows=[
                YieldRow(series_id="DGS10", label="10Y", value=4.25, change_1d_bps=6.0),
                YieldRow(series_id="DGS2", label="2Y", value=4.10, change_1d_bps=1.0),
            ]
        ),
        liquidity=LiquiditySnapshot(
            net_liquidity_billions=5890.0,
            prior_change_billions=-35.0,
        ),
        markets=MarketsSnapshot(
            rows=[MarketRow(symbol="DX-Y.NYB", label="DXY", price=106.4, change_1d_pct=0.42)]
        ),
        tech=TechSnapshot(
            rows=[
                TechRow(
                    symbol="NVDA",
                    label="NVIDIA",
                    price=120.5,
                    change_1d_pct=2.4,
                    rel_volume=1.55,
                ),
                TechRow(
                    symbol="AAPL",
                    label="Apple",
                    price=228.0,
                    change_1d_pct=-1.8,
                    rel_volume=0.9,
                ),
                TechRow(symbol="MSFT", label="Microsoft", price=None, change_1d_pct=9.9),
            ]
        ),
    )
    defaults.update(kwargs)
    return MorningBrief(**defaults)


def test_highlights_use_real_moves_and_skip_missing_prices() -> None:
    snapshot = compute_highlights(_brief())
    kinds = [item.kind for item in snapshot.items]
    assert "gainer" in kinds
    assert "loser" in kinds
    assert "rel_volume" in kinds
    assert "yield" in kinds
    assert "liquidity" in kinds
    assert "dxy" in kinds
    symbols = {item.symbol for item in snapshot.items if item.symbol}
    assert "MSFT" not in symbols
    ten = next(item for item in snapshot.items if item.kind == "yield")
    assert ten.change == 6.0
    assert ten.symbol == "DGS10"


def test_highlights_omit_missing_or_quiet_macro_prints() -> None:
    quiet = _brief(
        yields=YieldCurveSnapshot(
            rows=[YieldRow(series_id="DGS10", label="10Y", value=4.25, change_1d_bps=1.0)]
        ),
        liquidity=LiquiditySnapshot(net_liquidity_billions=5890.0, prior_change_billions=None),
        markets=MarketsSnapshot(
            rows=[MarketRow(symbol="DX-Y.NYB", label="DXY", price=106.4, change_1d_pct=0.05)]
        ),
        tech=TechSnapshot(
            rows=[TechRow(symbol="NVDA", label="NVIDIA", price=120.5, change_1d_pct=None)]
        ),
    )
    snapshot = compute_highlights(quiet)
    assert snapshot.items == []
