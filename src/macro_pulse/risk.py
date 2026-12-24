"""Market risk thermometer from already-fetched dashboard prints."""

from __future__ import annotations

from macro_pulse.models import MorningBrief, RiskComponent, RiskLevel, RiskSnapshot


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def _lerp(value: float, start: float, end: float, out_start: float, out_end: float) -> float:
    if end == start:
        return out_end
    ratio = (value - start) / (end - start)
    return out_start + ratio * (out_end - out_start)


def vix_score(vix: float | None) -> float | None:
    if vix is None:
        return None
    if vix <= 12:
        return 0.0
    if vix <= 20:
        return round(_lerp(vix, 12, 20, 0, 20), 1)
    if vix <= 30:
        return round(_lerp(vix, 20, 30, 20, 35), 1)
    if vix >= 40:
        return 40.0
    return round(_lerp(vix, 30, 40, 35, 40), 1)


def curve_score(spread_10y2y: float | None) -> float | None:
    if spread_10y2y is None:
        return None
    if spread_10y2y < 0:
        return 20.0
    if spread_10y2y < 0.10:
        return 10.0
    return 0.0


def equity_score(change_5d_pct: float | None) -> float | None:
    if change_5d_pct is None:
        return None
    if change_5d_pct >= 0:
        return 0.0
    if change_5d_pct <= -3.0:
        return 15.0
    if change_5d_pct <= -1.5:
        return round(_lerp(change_5d_pct, -1.5, -3.0, 8, 15), 1)
    return round(_lerp(change_5d_pct, 0.0, -1.5, 0, 8), 1)


def dollar_score(change_5d_pct: float | None) -> float | None:
    if change_5d_pct is None:
        return None
    if change_5d_pct <= 0:
        return 0.0
    if change_5d_pct >= 2.0:
        return 10.0
    if change_5d_pct >= 1.0:
        return round(_lerp(change_5d_pct, 1.0, 2.0, 5, 10), 1)
    return round(_lerp(change_5d_pct, 0.0, 1.0, 0, 5), 1)


def liquidity_score(change_billions: float | None) -> float | None:
    if change_billions is None:
        return None
    if change_billions >= 0:
        return 0.0
    if change_billions <= -50:
        return 15.0
    if change_billions <= -25:
        return round(_lerp(change_billions, -25, -50, 8, 15), 1)
    return round(_lerp(change_billions, 0.0, -25.0, 0, 8), 1)


def risk_level(score: float | None) -> RiskLevel | None:
    if score is None:
        return None
    if score < 25:
        return "Calm"
    if score < 50:
        return "Watch"
    if score < 75:
        return "Elevated"
    return "Stress"


def compute_risk(brief: MorningBrief) -> RiskSnapshot:
    """Build a 0-100 risk reading. Missing inputs are omitted, never invented."""
    vix = next((row for row in brief.markets.rows if row.label == "VIX"), None)
    spx = next((row for row in brief.markets.rows if row.label == "S&P 500"), None)
    dxy = next((row for row in brief.markets.rows if row.label == "DXY"), None)
    liq_1w = next((item for item in brief.liquidity.deltas if item.window == "1w"), None)

    components = [
        RiskComponent(
            key="vix",
            score=vix_score(vix.price if vix else None),
            weight=40.0,
            detail=None if vix is None or vix.price is None else f"{vix.price:.2f}",
        ),
        RiskComponent(
            key="curve",
            score=curve_score(brief.yields.spread_10y2y),
            weight=20.0,
            detail=(
                None
                if brief.yields.spread_10y2y is None
                else f"{brief.yields.spread_10y2y:.2f}%"
            ),
        ),
        RiskComponent(
            key="equity",
            score=equity_score(spx.change_5d_pct if spx else None),
            weight=15.0,
            detail=(
                None
                if spx is None or spx.change_5d_pct is None
                else f"{spx.change_5d_pct:+.2f}%"
            ),
        ),
        RiskComponent(
            key="dollar",
            score=dollar_score(dxy.change_5d_pct if dxy else None),
            weight=10.0,
            detail=(
                None
                if dxy is None or dxy.change_5d_pct is None
                else f"{dxy.change_5d_pct:+.2f}%"
            ),
        ),
        RiskComponent(
            key="liquidity",
            score=liquidity_score(liq_1w.change_billions if liq_1w else None),
            weight=15.0,
            detail=(
                None
                if liq_1w is None or liq_1w.change_billions is None
                else f"{liq_1w.change_billions:+.1f} B"
            ),
        ),
    ]
    scored = [item for item in components if item.score is not None]
    if len(scored) < 2:
        return RiskSnapshot(components=components)

    raw = sum((item.score or 0.0) for item in scored)
    # Component scores already use their own caps; rescale if some inputs are missing.
    max_raw = sum(item.weight for item in scored)
    score = round(_clamp((raw / max_raw) * 100.0 if max_raw else 0.0), 1)
    return RiskSnapshot(score=score, level=risk_level(score), components=components)
