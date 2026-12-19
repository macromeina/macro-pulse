"""Self-contained HTML dashboard renderer for the morning brief."""

from __future__ import annotations

from html import escape

from macro_pulse.calc import format_date, format_number, format_signed
from macro_pulse.models import (
    LiquidityComponent,
    LiquidityDelta,
    MarketRow,
    MorningBrief,
    WarningItem,
    YieldRow,
)

GITHUB_URL = "https://github.com/macromeina/macro-pulse"
YOUTUBE_EN_URL = "https://www.youtube.com/@MacroMeina"
YOUTUBE_CN_URL = "https://www.youtube.com/@MacroMeinaCN"
X_URL = "https://x.com/MacroMeina"
INSTAGRAM_URL = "https://www.instagram.com/macromeina"
LINKTREE_URL = "https://linktr.ee/macromeina"
CURVE_TENORS = ("DGS3MO", "DGS2", "DGS10", "DGS30")
CHANNEL_LINKS = (
    ("YouTube", YOUTUBE_EN_URL),
    ("YouTube CN", YOUTUBE_CN_URL),
    ("X", X_URL),
    ("Instagram", INSTAGRAM_URL),
    ("More", LINKTREE_URL),
    ("GitHub", GITHUB_URL),
)


def _e(value: object) -> str:
    return escape("" if value is None else str(value), quote=True)


def _delta_class(value: float | None) -> str:
    if value is None or value == 0:
        return "flat"
    return "up" if value > 0 else "down"


def _find_yield(brief: MorningBrief, series_id: str) -> YieldRow | None:
    return next((row for row in brief.yields.rows if row.series_id == series_id), None)


def _find_market(brief: MorningBrief, label: str) -> MarketRow | None:
    return next((row for row in brief.markets.rows if row.label == label), None)


def _find_delta(brief: MorningBrief, window: str) -> LiquidityDelta | None:
    return next((item for item in brief.liquidity.deltas if item.window == window), None)


def _money(value: float | None, digits: int = 2) -> str:
    if value is None:
        return "N/A"
    return f"${value:,.{digits}f}"


def _trillions(value: float | None) -> str:
    if value is None:
        return "N/A"
    return f"${value:,.3f}T"


def _pct(value: float | None, digits: int = 2) -> str:
    return format_number(value, digits, "%")


def _hero_price(row: MarketRow | None) -> str:
    if row is None or row.price is None:
        return "N/A"
    if row.label in {"BTC", "Gold"}:
        digits = 0 if row.price >= 1000 else 2
        return _money(row.price, digits)
    if row.label == "DXY":
        return format_number(row.price, 2)
    return format_number(row.price, 2)


def _component_normalized(item: LiquidityComponent) -> str:
    if item.native_unit == "percent":
        return format_number(item.value_percent, 2, "%")
    if item.native_unit == "millions_usd":
        return format_number(item.value_billions, 1, " B USD")
    return format_number(item.value_billions, 3, " B USD")


def _component_native(item: LiquidityComponent) -> str:
    if item.native_unit == "percent":
        return format_number(item.native_value, 2, "%")
    if item.native_unit == "millions_usd":
        return format_number(item.native_value, 0, " M USD")
    return format_number(item.native_value, 3, " B USD")


def _status_badge(status: str | None) -> str:
    label = status or "N/A"
    css = {
        "Normal": "badge-normal",
        "Flat": "badge-flat",
        "Inverted": "badge-inverted",
    }.get(label, "badge-na")
    return f'<span class="badge {css}">{_e(label)}</span>'


def _channel_pills() -> str:
    links = "".join(
        f'<a href="{_e(url)}" rel="noopener noreferrer">{_e(label)}</a>'
        for label, url in CHANNEL_LINKS
    )
    return f'<nav class="channels" aria-label="MacroMeina channels">{links}</nav>'


def _warnings_html(warnings: list[WarningItem]) -> str:
    if not warnings:
        return ""
    items = "".join(
        f"<li><strong>{_e(item.source)}</strong>: {_e(item.message)}</li>" for item in warnings
    )
    return (
        '<section class="warnings" role="status">'
        "<h2>Partial data warnings</h2>"
        f"<ul>{items}</ul>"
        "</section>"
    )


def render_yield_curve_svg(brief: MorningBrief) -> str:
    """Plot 3M/2Y/10Y/30Y. Missing points are skipped so SVG math stays valid."""
    by_id = {row.series_id: row for row in brief.yields.rows}
    slots: list[tuple[str, str, float | None]] = []
    for series_id in CURVE_TENORS:
        row = by_id.get(series_id)
        label = row.label if row is not None else series_id
        value = row.value if row is not None else None
        slots.append((series_id, label, value))

    plotted = [(label, value) for _, label, value in slots if value is not None]
    if len(plotted) < 2:
        return (
            '<div class="chart-empty" role="img" aria-label="Yield curve unavailable">'
            "Yield curve chart unavailable until at least two tenors print."
            "</div>"
        )

    width, height = 640.0, 280.0
    left, right, top, bottom = 52.0, 24.0, 28.0, 44.0
    plot_w = width - left - right
    plot_h = height - top - bottom
    values = [value for _, value in plotted]
    ymin = min(values)
    ymax = max(values)
    pad = max((ymax - ymin) * 0.18, 0.08)
    ymin -= pad
    ymax += pad
    span = ymax - ymin if ymax > ymin else 1.0

    def x_at(index: int) -> float:
        if len(slots) == 1:
            return left + plot_w / 2.0
        return left + (plot_w * index / (len(slots) - 1))

    def y_at(value: float) -> float:
        return top + plot_h * (1.0 - ((value - ymin) / span))

    grid_lines = []
    for step in range(5):
        gy = top + plot_h * step / 4.0
        tick = ymax - span * step / 4.0
        grid_lines.append(
            f'<line class="grid" x1="{left:.1f}" y1="{gy:.1f}" '
            f'x2="{width - right:.1f}" y2="{gy:.1f}" />'
            f'<text class="axis" x="{left - 8:.1f}" y="{gy + 4:.1f}" text-anchor="end">'
            f"{tick:.2f}%</text>"
        )

    points: list[str] = []
    markers: list[str] = []
    labels: list[str] = []
    for index, (_series_id, label, value) in enumerate(slots):
        x = x_at(index)
        labels.append(
            f'<text class="tenor" x="{x:.1f}" y="{height - 16:.1f}" text-anchor="middle">'
            f"{_e(label)}</text>"
        )
        if value is None:
            labels.append(
                f'<text class="missing" x="{x:.1f}" y="{top + plot_h / 2:.1f}" '
                f'text-anchor="middle">N/A</text>'
            )
            continue
        y = y_at(value)
        points.append(f"{x:.1f},{y:.1f}")
        markers.append(
            f'<circle class="pt" cx="{x:.1f}" cy="{y:.1f}" r="5" />'
            f'<text class="pt-label" x="{x:.1f}" y="{y - 12:.1f}" text-anchor="middle">'
            f"{value:.2f}%</text>"
        )

    polyline = ""
    if len(points) >= 2:
        polyline = f'<polyline class="curve" fill="none" points="{" ".join(points)}" />'

    return (
        f'<svg class="yield-chart" viewBox="0 0 {width:.0f} {height:.0f}" '
        'role="img" aria-label="US Treasury yield curve">'
        f"{''.join(grid_lines)}{polyline}{''.join(markers)}{''.join(labels)}"
        "</svg>"
    )


def _kpi_card(title: str, value: str, detail_html: str) -> str:
    return (
        '<article class="kpi">'
        f'<p class="kpi-label">{_e(title)}</p>'
        f'<p class="kpi-value">{_e(value)}</p>'
        f'<div class="kpi-detail">{detail_html}</div>'
        "</article>"
    )


def _signed_span(text: str, value: float | None) -> str:
    return f'<span class="{_delta_class(value)}">{_e(text)}</span>'


def _delta_td(value: float | None, digits: int, suffix: str = "") -> str:
    rendered = format_signed(value, digits, suffix)
    return f'<td class="num {_delta_class(value)}">{_e(rendered)}</td>'


def _kpi_strip(brief: MorningBrief) -> str:
    ten = _find_yield(brief, "DGS10")
    dxy = _find_market(brief, "DXY")
    btc = _find_market(brief, "BTC")
    gold = _find_market(brief, "Gold")
    fifth = btc if btc is not None and btc.price is not None else gold
    fifth_title = "BTC" if fifth is btc else "Gold"
    delta_1w = _find_delta(brief, "1w")
    delta_4w = _find_delta(brief, "4w")

    chg_1w = delta_1w.change_billions if delta_1w else None
    chg_4w = delta_4w.change_billions if delta_4w else None
    liq_detail = (
        f"1w {_signed_span(format_signed(chg_1w, 1, ' B'), chg_1w)}"
        f" · 4w {_signed_span(format_signed(chg_4w, 1, ' B'), chg_4w)}"
    )
    ten_detail = _signed_span(
        f"1D {format_signed(ten.change_1d_bps if ten else None, 1, ' bps')}",
        ten.change_1d_bps if ten else None,
    )
    spread_detail = _status_badge(brief.yields.curve_status)
    dxy_detail = _signed_span(
        f"1D {format_signed(dxy.change_1d_pct if dxy else None, 2, '%')}",
        dxy.change_1d_pct if dxy else None,
    )
    fifth_detail = _signed_span(
        f"1D {format_signed(fifth.change_1d_pct if fifth else None, 2, '%')}",
        fifth.change_1d_pct if fifth else None,
    )

    cards = [
        _kpi_card(
            "Fed Net Liquidity",
            _trillions(brief.liquidity.net_liquidity_trillions),
            liq_detail,
        ),
        _kpi_card("US 10Y Treasury", _pct(ten.value if ten else None), ten_detail),
        _kpi_card("10Y–2Y Spread", _pct(brief.yields.spread_10y2y), spread_detail),
        _kpi_card("DXY", _hero_price(dxy), dxy_detail),
        _kpi_card(fifth_title, _hero_price(fifth), fifth_detail),
    ]
    return f'<section class="kpi-grid" aria-label="Key macro readings">{"".join(cards)}</section>'


def _yields_section(brief: MorningBrief) -> str:
    rows = []
    for row in brief.yields.rows:
        rows.append(
            "<tr>"
            f"<td>{_e(row.label)}</td>"
            f'<td class="num">{_e(_pct(row.value))}</td>'
            f"<td>{_e(format_date(row.observation_date))}</td>"
            f"{_delta_td(row.change_1d_bps, 1)}"
            f"{_delta_td(row.change_5d_bps, 1)}"
            "</tr>"
        )
    table = (
        '<div class="table-wrap"><table>'
        "<thead><tr><th>Tenor</th><th>Yield</th><th>Date</th>"
        "<th>1D bps</th><th>5D bps</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table></div>"
    )
    spreads = (
        '<p class="meta">'
        f"10Y–2Y {_e(_pct(brief.yields.spread_10y2y))} · "
        f"10Y–3M {_e(_pct(brief.yields.spread_10y3m))} · "
        f"Curve status {_status_badge(brief.yields.curve_status)}"
        "</p>"
        '<p class="note">Curve status uses the 10Y–2Y spread: Inverted below 0, '
        "Flat below 10 bp, otherwise Normal.</p>"
    )
    return (
        '<section class="card" id="yields">'
        "<h2>US Treasury Yield Curve</h2>"
        f'<div class="split"><div class="chart-panel">{render_yield_curve_svg(brief)}</div>'
        f"<div>{spreads}{table}</div></div>"
        "</section>"
    )


def _liquidity_section(brief: MorningBrief) -> str:
    snap = brief.liquidity
    component_rows = []
    for item in snap.components:
        component_rows.append(
            "<tr>"
            f"<td>{_e(item.label)}</td>"
            f"<td><code>{_e(item.series_id)}</code></td>"
            f'<td class="num">{_e(_component_native(item))}</td>'
            f'<td class="num">{_e(_component_normalized(item))}</td>'
            f"<td>{_e(format_date(item.observation_date))}</td>"
            "</tr>"
        )
    delta_cards = []
    for delta in snap.deltas:
        delta_cards.append(
            '<article class="delta-card">'
            f'<p class="kpi-label">{_e(delta.window)} change</p>'
            f'<p class="kpi-value {_delta_class(delta.change_billions)}">'
            f"{_e(format_signed(delta.change_billions, 1, ' B'))}</p>"
            f'<p class="meta">{_e(format_signed(delta.change_percent, 2, "%"))} vs '
            f"{_e(format_date(delta.as_of))}</p>"
            "</article>"
        )
    return (
        '<section class="card" id="liquidity">'
        "<h2>Fed Net Liquidity &amp; Funding</h2>"
        '<div class="formula">'
        f"<code>{_e(snap.formula)}</code>"
        f'<p class="hero-inline">{_e(_trillions(snap.net_liquidity_trillions))} '
        f"<span>({_e(format_number(snap.net_liquidity_billions, 1, ' B USD'))})</span></p>"
        f'<p class="note">{_e(snap.alignment_note)}</p>'
        "</div>"
        f'<div class="delta-grid">{"".join(delta_cards)}</div>'
        '<div class="table-wrap"><table>'
        "<thead><tr><th>Component</th><th>Series</th><th>Native</th>"
        "<th>Normalized</th><th>Date</th></tr></thead>"
        f"<tbody>{''.join(component_rows)}</tbody></table></div>"
        '<p class="note">WALCL and WTREGEN convert from millions to billions USD. '
        "RRPONTSYD is already in billions USD.</p>"
        "</section>"
    )


def _markets_section(brief: MorningBrief) -> str:
    rows = []
    for row in brief.markets.rows:
        price = format_number(row.price, 2)
        rows.append(
            "<tr>"
            f"<td>{_e(row.label)}</td>"
            f"<td><code>{_e(row.symbol)}</code></td>"
            f'<td class="num">{_e(price)}</td>'
            f"{_delta_td(row.change_1d_pct, 2, '%')}"
            f"{_delta_td(row.change_5d_pct, 2, '%')}"
            f"{_delta_td(row.change_1m_pct, 2, '%')}"
            f"{_delta_td(row.change_ytd_pct, 2, '%')}"
            "</tr>"
        )
    return (
        '<section class="card" id="markets">'
        "<h2>Cross-Asset Market Snapshot</h2>"
        '<div class="table-wrap"><table>'
        "<thead><tr><th>Asset</th><th>Symbol</th><th>Last</th>"
        "<th>1D</th><th>5D</th><th>1M</th><th>YTD</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table></div>"
        "</section>"
    )


_CSS = """
:root {
  color-scheme: dark light;
  --bg: #0b1220;
  --bg-elev: #121a2b;
  --card: #162033;
  --line: #2a3a55;
  --text: #e8eef8;
  --muted: #93a4bf;
  --accent: #7dd3fc;
  --up: #34d399;
  --down: #f87171;
  --flat: #cbd5e1;
  --warn-bg: #3b2a12;
  --warn-line: #d97706;
  --badge-normal: #065f46;
  --badge-flat: #854d0e;
  --badge-inverted: #9f1239;
  --shadow: 0 10px 30px rgba(0, 0, 0, 0.28);
  --font: "Segoe UI", "Helvetica Neue", Arial, sans-serif;
}
@media (prefers-color-scheme: light) {
  :root {
    --bg: #f4f7fb;
    --bg-elev: #ffffff;
    --card: #ffffff;
    --line: #d7e0ee;
    --text: #122033;
    --muted: #5b6b82;
    --accent: #0369a1;
    --up: #047857;
    --down: #b91c1c;
    --flat: #475569;
    --warn-bg: #fff7ed;
    --warn-line: #c2410c;
    --badge-normal: #047857;
    --badge-flat: #a16207;
    --badge-inverted: #be123c;
    --shadow: 0 8px 24px rgba(15, 23, 42, 0.08);
  }
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body {
  font-family: var(--font);
  background: radial-gradient(1200px 500px at 10% -10%, rgba(56, 189, 248, 0.12), transparent),
              var(--bg);
  color: var(--text);
  line-height: 1.5;
}
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.wrap { max-width: 1120px; margin: 0 auto; padding: 28px 18px 48px; min-width: 0; }
header.hero {
  display: flex; justify-content: space-between; gap: 18px; flex-wrap: wrap;
  align-items: flex-start; margin-bottom: 22px;
}
.eyebrow {
  display: inline-block; margin: 0 0 8px; padding: 3px 9px;
  border: 1px solid var(--line); border-radius: 999px;
  color: var(--accent); font-size: 0.68rem; font-weight: 700;
  letter-spacing: 0.16em;
}
.brand h1 { margin: 0; font-size: 2rem; letter-spacing: -0.03em; }
.byline { margin: 4px 0 8px; color: var(--muted); font-size: 0.92rem; }
.lede { margin: 0 0 12px; color: var(--muted); max-width: 40rem; }
.channels { display: flex; flex-wrap: wrap; gap: 6px; }
.channels a {
  border: 1px solid var(--line); border-radius: 999px; padding: 3px 10px;
  background: var(--bg-elev); color: var(--muted); font-size: 0.78rem;
}
.channels a:hover { color: var(--text); border-color: var(--accent); text-decoration: none; }
.stamp {
  background: var(--bg-elev); border: 1px solid var(--line); border-radius: 14px;
  padding: 12px 16px; min-width: 220px; box-shadow: var(--shadow);
}
.stamp .label {
  color: var(--muted); font-size: 0.78rem; text-transform: uppercase;
  letter-spacing: 0.08em;
}
.stamp .value { font-size: 1.05rem; font-weight: 650; }
.kpi-grid {
  display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 12px; margin-bottom: 18px;
}
.kpi, .card, .delta-card, .warnings {
  background: var(--card); border: 1px solid var(--line); border-radius: 16px;
  box-shadow: var(--shadow);
}
.kpi { padding: 14px 14px 12px; }
.kpi-label {
  margin: 0; color: var(--muted); font-size: 0.78rem; text-transform: uppercase;
  letter-spacing: 0.06em;
}
.kpi-value {
  margin: 6px 0 4px; font-size: 1.45rem; font-weight: 700; letter-spacing: -0.03em;
}
.kpi-detail { color: var(--muted); font-size: 0.88rem; }
.card { padding: 18px; margin-bottom: 16px; min-width: 0; max-width: 100%; }
.card h2 { margin: 0 0 12px; font-size: 1.15rem; }
.split { display: grid; grid-template-columns: 1.05fr 1fr; gap: 16px; align-items: start; }
.split > * { min-width: 0; max-width: 100%; }
.chart-panel {
  background: var(--bg-elev); border: 1px solid var(--line);
  border-radius: 14px; padding: 8px; min-width: 0; overflow: hidden;
}
.yield-chart { width: 100%; max-width: 100%; height: auto; display: block; }
.yield-chart .grid { stroke: var(--line); stroke-width: 1; }
.yield-chart .axis, .yield-chart .tenor, .yield-chart .missing {
  fill: var(--muted); font-size: 11px;
}
.yield-chart .curve { stroke: var(--accent); stroke-width: 2.5; }
.yield-chart .pt { fill: var(--bg-elev); stroke: var(--accent); stroke-width: 2.5; }
.yield-chart .pt-label { fill: var(--text); font-size: 11px; font-weight: 650; }
.chart-empty { color: var(--muted); padding: 48px 16px; text-align: center; }
.table-wrap { overflow-x: auto; max-width: 100%; -webkit-overflow-scrolling: touch; }
table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
th, td {
  padding: 8px 10px; border-bottom: 1px solid var(--line);
  text-align: left; white-space: nowrap;
}
th {
  color: var(--muted); font-size: 0.78rem; text-transform: uppercase;
  letter-spacing: 0.05em;
}
td.num, th:nth-child(n+3) { text-align: right; }
.up { color: var(--up); font-weight: 650; }
.down { color: var(--down); font-weight: 650; }
.flat { color: var(--flat); }
.badge {
  display: inline-block; border-radius: 999px; padding: 2px 8px; color: #fff;
  font-size: 0.75rem; font-weight: 700; letter-spacing: 0.04em;
}
.badge-normal { background: var(--badge-normal); }
.badge-flat { background: var(--badge-flat); }
.badge-inverted { background: var(--badge-inverted); }
.badge-na { background: #475569; }
.formula {
  background: var(--bg-elev); border: 1px dashed var(--line); border-radius: 12px;
  padding: 12px 14px; margin-bottom: 12px;
}
.hero-inline { margin: 8px 0 0; font-size: 1.4rem; font-weight: 700; }
.hero-inline span { color: var(--muted); font-size: 0.95rem; font-weight: 500; }
.delta-grid {
  display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px; margin-bottom: 12px;
}
.delta-card { padding: 12px 14px; }
.meta, .note { color: var(--muted); font-size: 0.9rem; }
.note { margin: 10px 0 0; }
.warnings {
  padding: 14px 16px; margin-bottom: 16px;
  background: var(--warn-bg); border-color: var(--warn-line);
}
.warnings h2 { margin: 0 0 8px; font-size: 1rem; }
.warnings ul { margin: 0; padding-left: 18px; }
footer {
  margin-top: 22px; color: var(--muted); font-size: 0.88rem;
  display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap;
}
code { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.9em; }
@media (max-width: 980px) {
  .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .split { grid-template-columns: 1fr; }
}
@media (max-width: 560px) {
  .wrap { padding: 20px 12px 36px; }
  .kpi-grid, .delta-grid { grid-template-columns: 1fr; }
  .brand h1 { font-size: 1.6rem; }
  .card { padding: 14px; }
}
""".strip()


def render_brief_html(brief: MorningBrief) -> str:
    stamp = brief.generated_at.strftime("%Y-%m-%d %H:%M %Z")
    warnings = brief.all_warnings()
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Macro Pulse — MacroMeina Daily Macro Dashboard</title>
  <meta name="description"
        content="Daily MacroMeina livestream dashboard for liquidity, yields, and markets." />
  <style>{_CSS}</style>
</head>
<body>
  <div class="wrap">
    <header class="hero">
      <div class="brand">
        <p class="eyebrow">MACROMEINA</p>
        <h1>Macro Pulse</h1>
        <p class="byline">by MacroMeina</p>
        <p class="lede">
          Daily macro liquidity, yields &amp; cross-asset dashboard used on the
          MacroMeina livestream.
        </p>
        {_channel_pills()}
      </div>
      <div class="stamp">
        <div class="label">Last Updated</div>
        <div class="value">{_e(stamp)}</div>
        <div class="meta">{_e(brief.timezone)} (ET)</div>
      </div>
    </header>
    {_warnings_html(warnings)}
    {_kpi_strip(brief)}
    {_yields_section(brief)}
    {_liquidity_section(brief)}
    {_markets_section(brief)}
    <footer>
      <div>Curated by MacroMeina · Open-source under MIT · Data from FRED &amp; Yahoo Finance</div>
      {_channel_pills()}
    </footer>
  </div>
</body>
</html>
"""
