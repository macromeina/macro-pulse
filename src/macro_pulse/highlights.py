"""Comparison highlights computed only from fetched snapshot values."""

from __future__ import annotations

from macro_pulse.constants import (
    DXY_NOTABLE_PCT,
    HIGHLIGHT_MOVER_LIMIT,
    HIGHLIGHT_REL_VOLUME_LIMIT,
    LIQUIDITY_NOTABLE_BILLIONS,
    REL_VOLUME_HOT,
    YIELD_NOTABLE_BPS,
)
from macro_pulse.models import HighlightItem, HighlightsSnapshot, MorningBrief, TechRow


def _watchlist_rows(brief: MorningBrief) -> list[TechRow]:
    return [row for row in brief.tech.rows if row.price is not None]


def compute_highlights(brief: MorningBrief) -> HighlightsSnapshot:
    """Build a short comparison section. Missing inputs omit that highlight."""
    items: list[HighlightItem] = []
    rows = _watchlist_rows(brief)

    movers = [row for row in rows if row.change_1d_pct is not None]
    if movers:
        gainers = sorted(movers, key=lambda row: row.change_1d_pct or 0.0, reverse=True)
        losers = sorted(movers, key=lambda row: row.change_1d_pct or 0.0)
        for row in gainers[:HIGHLIGHT_MOVER_LIMIT]:
            if row.change_1d_pct is None or row.change_1d_pct <= 0:
                continue
            items.append(
                HighlightItem(
                    kind="gainer",
                    symbol=row.symbol,
                    label=row.label,
                    change=row.change_1d_pct,
                    unit="pct",
                )
            )
        for row in losers[:HIGHLIGHT_MOVER_LIMIT]:
            if row.change_1d_pct is None or row.change_1d_pct >= 0:
                continue
            items.append(
                HighlightItem(
                    kind="loser",
                    symbol=row.symbol,
                    label=row.label,
                    change=row.change_1d_pct,
                    unit="pct",
                )
            )

    hot = [
        row
        for row in rows
        if row.rel_volume is not None and row.rel_volume >= REL_VOLUME_HOT
    ]
    hot.sort(key=lambda row: row.rel_volume or 0.0, reverse=True)
    for row in hot[:HIGHLIGHT_REL_VOLUME_LIMIT]:
        items.append(
            HighlightItem(
                kind="rel_volume",
                symbol=row.symbol,
                label=row.label,
                value=row.rel_volume,
                unit="rel",
            )
        )

    for row in brief.yields.rows:
        if row.series_id not in {"DGS2", "DGS10", "DGS30"}:
            continue
        if row.change_1d_bps is None:
            continue
        if abs(row.change_1d_bps) < YIELD_NOTABLE_BPS:
            continue
        items.append(
            HighlightItem(
                kind="yield",
                symbol=row.series_id,
                label=row.label,
                value=row.value,
                change=row.change_1d_bps,
                unit="bps",
            )
        )

    prior = brief.liquidity.prior_change_billions
    if prior is not None and abs(prior) >= LIQUIDITY_NOTABLE_BILLIONS:
        items.append(
            HighlightItem(
                kind="liquidity",
                label="Fed net liquidity",
                value=brief.liquidity.net_liquidity_billions,
                change=prior,
                unit="billions",
            )
        )

    dxy = next((row for row in brief.markets.rows if row.label == "DXY"), None)
    if dxy is not None and dxy.change_1d_pct is not None:
        if abs(dxy.change_1d_pct) >= DXY_NOTABLE_PCT:
            items.append(
                HighlightItem(
                    kind="dxy",
                    symbol=dxy.symbol,
                    label="DXY",
                    value=dxy.price,
                    change=dxy.change_1d_pct,
                    unit="pct",
                )
            )

    return HighlightsSnapshot(items=items)


def highlights_for(brief: MorningBrief) -> HighlightsSnapshot:
    if brief.highlights.items:
        return brief.highlights
    return compute_highlights(brief)
