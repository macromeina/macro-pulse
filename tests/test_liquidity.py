"""Net liquidity calculation, unit normalization, and deltas."""

from __future__ import annotations

from datetime import date

from macro_pulse.calc import (
    aligned_net_liquidity,
    bps_change,
    curve_status,
    liquidity_delta,
    net_liquidity_billions,
)
from macro_pulse.fred import parse_fred_csv
from tests.conftest import LIQUIDITY_CSV


def test_net_liquidity_formula_and_units() -> None:
    # 6,740,000 M = 6,740 B; TGA 840,000 M = 840 B; RRP 10 B
    net = net_liquidity_billions(6_740_000, 840_000, 10.0)
    assert net == 5_890.0
    # Guard against a 1000x unit mistake: result must be thousands of billions, not millions.
    assert 5_000 < net < 7_000


def test_net_liquidity_none_when_component_missing() -> None:
    assert net_liquidity_billions(None, 840_000, 10.0) is None


def test_curve_status_thresholds() -> None:
    assert curve_status(-0.20) == "Inverted"
    assert curve_status(0.0) == "Flat"
    assert curve_status(0.05) == "Flat"
    assert curve_status(0.099) == "Flat"
    # The flat band is strictly below 10bp, so 10.0bp is already Normal.
    assert curve_status(0.10) == "Normal"
    assert curve_status(0.15) == "Normal"
    assert curve_status(None) is None


def test_bps_change_skips_missing_and_scales_to_basis_points() -> None:
    assert bps_change(None, 4.2) is None
    assert bps_change(4.25, None) is None
    assert bps_change(4.25, 4.20) == 5.0
    assert bps_change(4.20, 4.25) == -5.0


def test_aligned_history_and_deltas() -> None:
    walcl = parse_fred_csv(LIQUIDITY_CSV["WALCL"])
    tga = parse_fred_csv(LIQUIDITY_CSV["WTREGEN"])
    rrp = parse_fred_csv(LIQUIDITY_CSV["RRPONTSYD"])

    latest = net_liquidity_billions(6_740_000, 840_000, 10.0)
    # 1w before 2026-12-18 is 2026-12-11: WALCL 12-09 6730000, TGA 830000, RRP 12-09 50
    prior_1w = aligned_net_liquidity(walcl, tga, rrp, date(2026, 12, 11))
    assert prior_1w == 6_730.0 - 830.0 - 50.0

    change, pct = liquidity_delta(latest, prior_1w)
    assert change == latest - prior_1w
    assert pct is not None

    prior_4w = aligned_net_liquidity(walcl, tga, rrp, date(2026, 11, 20))
    assert prior_4w == 6_700.0 - 800.0 - 100.0
