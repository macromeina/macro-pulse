"""Editorial dashboard zoning, collapse controls, and chart tooltips."""

from __future__ import annotations

from datetime import date, timedelta

from macro_pulse.gold_cycle import build_gold_cycle
from macro_pulse.html import render_brief_html
from macro_pulse.models import (
    GoldCycleLeg,
    GoldCyclePoint,
    PolymarketMarket,
    PolymarketOutcome,
    PolymarketSnapshot,
)
from tests.test_dashboard_js import _run
from tests.test_html import _sample_brief


def _ux_brief():
    brief = _sample_brief()
    history = []
    start = date(2026, 10, 1)
    for index in range(24):
        history.append(
            GoldCyclePoint(
                date=start + timedelta(days=index),
                gold=2600.0 + index * 4,
                real_yield=1.90 - index * 0.01,
                dxy=105.0 - index * 0.05,
            )
        )
    brief.gold_cycle = build_gold_cycle(
        GoldCycleLeg(
            key="gold",
            last=2692.0,
            observation_date=date(2026, 10, 24),
            change_1d=0.4,
            change_1w=1.2,
            change_1m=3.1,
            unit="usd",
            available=True,
        ),
        GoldCycleLeg(
            key="real_yield",
            last=1.67,
            observation_date=date(2026, 10, 24),
            change_1d=-2.0,
            change_1w=-6.0,
            change_1m=-18.0,
            unit="percent",
            available=True,
        ),
        GoldCycleLeg(
            key="dxy",
            last=103.85,
            observation_date=date(2026, 10, 24),
            change_1d=-0.2,
            change_1w=-0.6,
            change_1m=-1.1,
            unit="index",
            available=True,
        ),
        history,
        source="DFII10",
        warnings=[],
    )
    brief.polymarket = PolymarketSnapshot(
        markets=[
            PolymarketMarket(
                event_id="1",
                slug="fed-decision-in-january",
                title="Fed Decision in January?",
                url="https://polymarket.com/event/fed-decision-in-january",
                category="fed_decision",
                volume=28_500_000,
                outcomes=[
                    PolymarketOutcome(label="Yes", probability=0.885),
                    PolymarketOutcome(label="No", probability=0.115),
                ],
            )
        ]
    )
    return brief


def test_polymarket_branding_is_bilingual_and_sections_are_collapsible() -> None:
    html = render_brief_html(_ux_brief())
    assert "Prediction Markets · Polymarket" in html
    assert "Live real-money prediction-market probabilities from Polymarket." in html
    assert 'class="poly-mark"' in html
    assert 'data-poly-brand' in html
    assert 'data-section="polymarket"' in html
    assert 'data-section-toggle="yields"' in html
    assert 'aria-expanded="true"' in html
    assert "Expand All" in html
    assert "Collapse All" in html
    assert 'data-expand-all' in html
    assert 'class="site-nav"' in html
    assert "data-yield-curve-data" in html
    assert "data-spark-data" in html
    assert "2026-12-19" in html

    zh = render_brief_html(_ux_brief(), lang="zh")
    assert "预测市场 · Polymarket" in zh
    assert "Polymarket 上的实时真金预测市场概率。" in zh
    assert "全部展开" in zh
    assert "全部收起" in zh


def test_dashboard_scripts_cover_tooltips_collapse_and_export_isolation() -> None:
    report = _run(render_brief_html(_ux_brief()))
    ux = report["scenarios"]["ux"]
    assert ux["brand"] == "Prediction Markets · Polymarket"
    assert ux["exportWhileOpen"]["collapsed"] in {None, ""}
    assert ux["exportWhileOpen"]["expanded"] == "true"
    assert ux["collapsed"]["collapsed"] == "true"
    assert ux["collapsed"]["expanded"] == "false"
    assert "yields" in (ux["collapsed"]["stored"] or "")
    assert ux["afterExport"]["collapsed"] == "true"
    assert ux["afterExport"]["expanded"] == "false"
    assert ux["afterCollapseAll"]["yields"] == "true"
    assert ux["afterCollapseAll"]["news"] == "true"
    assert ux["afterCollapseAll"]["label"] == "Expand All"
    assert ux["afterExpandAll"]["yields"] in {None, ""}
    assert ux["afterExpandAll"]["label"] == "Collapse All"
    assert ux["yieldHover"]["hidden"] is False
    assert "Today" in ux["yieldHover"]["text"]
    assert "%" in ux["yieldHover"]["text"]
    assert "1W ago" in ux["yieldHover"]["text"]
    assert ux["yieldHover"]["tipX"] == "220"
    assert ux["yieldHover"]["tipY"] == "140"
    assert ux["yieldHover"]["left"] == "234px"
    assert ux["yieldHover"]["top"] == "156px"
    assert ux["yieldEdge"]["tipX"] == "1260"
    assert ux["yieldEdge"]["tipY"] == "780"
    edge_left = int(str(ux["yieldEdge"]["left"]).removesuffix("px"))
    edge_top = int(str(ux["yieldEdge"]["top"]).removesuffix("px"))
    assert edge_left < 1260
    assert edge_top < 780
    assert edge_left >= 8
    assert edge_top >= 8
    assert edge_left + 220 <= 1280
    assert edge_top + 80 <= 800
    assert ux["sparkHover"]["hidden"] is False
    assert "Period change" in ux["sparkHover"]["text"]
    assert ux["sparkHover"]["tipX"] == "80"
    assert ux["sparkHover"]["tipY"] == "90"
    assert ux["sparkHover"]["left"] == "94px"
    assert ux["sparkHover"]["top"] == "106px"
    assert ux["goldHover"]["present"] is True
    assert ux["goldHover"]["hidden"] is False
    assert "Indexed" in ux["goldHover"]["text"]
    assert "From start" in ux["goldHover"]["text"]
    assert ux["goldHover"]["tipX"] == "240"
    assert ux["goldHover"]["tipY"] == "150"
    assert ux["goldHover"]["left"] == "254px"
    assert ux["goldHover"]["top"] == "166px"
    assert all(item["present"] and item["expanded"] == "true" for item in ux["toggles"])
    assert ux["zh"]["brand"] == "预测市场 · Polymarket"
    assert ux["zh"]["collapsed"]["yields"] == "true"
    assert ux["zh"]["collapsed"]["label"] == "全部展开"
    assert ux["zh"]["reopened"] in {None, ""}
    assert ux["zh"]["expand"] == "全部收起"
    assert ux["zh"]["lang"] == "zh-CN"
    assert ux["rejected"] == []
    html = render_brief_html(_ux_brief())
    assert "gold-cycle-tip" not in html
    assert 'id="chart-tooltip"' in html
