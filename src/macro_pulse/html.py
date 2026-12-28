"""Self-contained HTML dashboard renderer for the morning brief."""

from __future__ import annotations

import json
import shutil
from html import escape
from pathlib import Path

from macro_pulse.ai_prices import display_rows, format_fetched_at, format_usd_per_million
from macro_pulse.calc import (
    format_date,
    format_fx_price,
    format_listing_price,
    format_macd,
    format_macd_hist_pct,
    format_number,
    format_rel_volume,
    format_signed,
    format_volume,
    macd_histogram_pct,
)
from macro_pulse.constants import (
    MAX_CUSTOM_TICKERS,
    OPENROUTER_MODELS_PAGE,
    POLYMARKET_HOME,
    PRESET_ALL,
    PRESET_CHINA_TECH,
    PRESET_COUNTRY_ETFS,
    PRESET_CYBER,
    PRESET_HEALTHCARE,
    PRESET_STORAGE_KEY,
    PRESET_TECH,
    REL_VOLUME_HOT,
    SECTOR_CHINA_TECH,
    SECTOR_COUNTRY_ETFS,
    SECTOR_ORDER,
    TICKERS_STORAGE_KEY,
    YAHOO_CHART_URL,
)
from macro_pulse.export import EXPORT_PANELS, export_payload
from macro_pulse.highlights import highlights_for
from macro_pulse.i18n import (
    CHANNEL_KEYS,
    DEFAULT_LANG,
    STORAGE_KEY,
    STRINGS,
    Lang,
    calendar_event_label,
    component_i18n_key,
    event_i18n_key,
    format_warning,
    html_lang_attr,
    market_i18n_key,
    normalize_lang,
    status_i18n_key,
    t,
    tech_i18n_key,
    translate_component,
    translate_market,
    translate_status,
    translate_tech,
)
from macro_pulse.indicators import macd_tone, volume_price_tone
from macro_pulse.models import (
    AiPriceRow,
    GoldCycleLeg,
    GoldCycleSnapshot,
    LiquidityComponent,
    LiquidityDelta,
    MarketRow,
    MorningBrief,
    PolymarketMarket,
    PolymarketOutcome,
    RiskComponent,
    WarningItem,
    YieldRow,
)
from macro_pulse.polymarket import (
    format_change_pp,
    format_probability,
    format_usd_volume,
    outcome_i18n_key,
)
from macro_pulse.profiles import dashboard_profile_map
from macro_pulse.render import format_highlight_item
from macro_pulse.tech import group_rows_by_sector

GITHUB_URL = "https://github.com/macromeina/macro-pulse"
GITHUB_PROFILE_URL = "https://github.com/macromeina"
AVATAR_FILENAME = "macromeina-avatar.webp"
FAVICON_FILES = (
    "favicon.ico",
    "favicon-32.png",
    "apple-touch-icon.png",
)
FAVICON_LINKS = (
    '<link rel="icon" href="favicon.ico" sizes="16x16 32x32 48x48" />\n'
    '  <link rel="icon" type="image/png" href="favicon-32.png" sizes="32x32" />\n'
    '  <link rel="apple-touch-icon" href="apple-touch-icon.png" sizes="180x180" />'
)
YOUTUBE_EN_URL = "https://www.youtube.com/@MacroMeina"
YOUTUBE_CN_URL = "https://www.youtube.com/@MacroMeinaCN"
X_URL = "https://x.com/MacroMeina"
INSTAGRAM_URL = "https://www.instagram.com/macromeina"
LINKTREE_URL = "https://linktr.ee/macromeina"
BUY_ME_A_COFFEE_URL = "https://buymeacoffee.com/macromeina"
CURVE_TENORS = ("DGS3MO", "DGS2", "DGS10", "DGS30")
CHANNEL_LINKS = (
    ("YouTube", YOUTUBE_EN_URL),
    ("YouTube CN", YOUTUBE_CN_URL),
    ("X", X_URL),
    ("Instagram", INSTAGRAM_URL),
    ("More", LINKTREE_URL),
    ("GitHub", GITHUB_URL),
)
YOUTUBE_ICON = (
    '<svg class="yt-icon" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">'
    '<path fill="#FF0000" d="M23.5 6.2a3 3 0 0 0-2.1-2.1C19.5 3.6 12 3.6 12 3.6s-7.5 0-9.4.5'
    'A3 3 0 0 0 .5 6.2 31.5 31.5 0 0 0 0 12a31.5 31.5 0 0 0 .5 5.8 3 3 0 0 0 2.1 2.1c1.9.5 9.4.5 '
    '9.4.5s7.5 0 9.4-.5a3 3 0 0 0 2.1-2.1A31.5 31.5 0 0 0 24 12a31.5 31.5 0 0 0-.5-5.8z"/>'
    '<path fill="#fff" d="M9.75 15.5v-7l6.5 3.5-6.5 3.5z"/>'
    "</svg>"
)
COFFEE_ICON = (
    '<svg class="tip-icon" viewBox="0 0 24 24" width="16" height="16" '
    'aria-hidden="true" focusable="false">'
    '<path fill="none" stroke="currentColor" stroke-width="1.8" '
    'stroke-linecap="round" stroke-linejoin="round" d="M6 3.2v2.1M10 2.6v2.1M14 3.2v2.1"/>'
    '<path fill="none" stroke="currentColor" stroke-width="1.8" '
    'stroke-linecap="round" stroke-linejoin="round" '
    'd="M4.5 8.2h12.2v6.1a3.6 3.6 0 0 1-3.6 3.6H8.1a3.6 3.6 0 0 1-3.6-3.6z"/>'
    '<path fill="none" stroke="currentColor" stroke-width="1.8" '
    'stroke-linecap="round" stroke-linejoin="round" d="M16.7 9.6h1.2a2.4 2.4 0 0 1 0 4.8h-1.2"/>'
    "</svg>"
)


def dashboard_asset_path(filename: str) -> Path:
    return Path(__file__).resolve().parent / "assets" / filename


def avatar_asset_path() -> Path:
    return dashboard_asset_path(AVATAR_FILENAME)


def publish_dashboard_avatar(directory: Path) -> Path:
    """Copy the avatar and favicons next to a generated dashboard.

    Relative URLs then resolve on GitHub Pages, including the project site at
    /macro-pulse/.
    """
    directory.mkdir(parents=True, exist_ok=True)
    avatar_destination: Path | None = None
    for name in (AVATAR_FILENAME, *FAVICON_FILES):
        source = dashboard_asset_path(name)
        if not source.is_file():
            raise FileNotFoundError(f"Dashboard asset is missing: {source}")
        destination = directory / name
        shutil.copyfile(source, destination)
        if name == AVATAR_FILENAME:
            avatar_destination = destination
    if avatar_destination is None:
        raise FileNotFoundError(f"Dashboard avatar is missing: {AVATAR_FILENAME}")
    return avatar_destination


def _e(value: object) -> str:
    return escape("" if value is None else str(value), quote=True)


def _i18n_attr(key: str | None) -> str:
    return f' data-i18n="{_e(key)}"' if key else ""


def _i18n_aria(key: str | None) -> str:
    return f' data-i18n-aria="{_e(key)}"' if key else ""


def _export_bar(panel_id: str, lang: Lang) -> str:
    if panel_id not in EXPORT_PANELS:
        return ""
    return (
        f'<div class="export-bar" data-export-bar="{_e(panel_id)}">'
        f'<button type="button" class="export-btn" data-export-copy="{_e(panel_id)}"'
        f'{_i18n_attr("export.copy")}{_i18n_aria("export.copy_aria")}'
        f' aria-label="{_e(t(lang, "export.copy_aria"))}">'
        f'{_e(t(lang, "export.copy"))}</button>'
        f'<button type="button" class="export-btn" data-export-png="{_e(panel_id)}"'
        f'{_i18n_attr("export.png")}{_i18n_aria("export.png_aria")}'
        f' aria-label="{_e(t(lang, "export.png_aria"))}">'
        f'{_e(t(lang, "export.png"))}</button>'
        f'<span class="export-status" data-export-status="{_e(panel_id)}" '
        'aria-live="polite"></span>'
        "</div>"
    )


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


def _status_badge(status: str | None, lang: Lang) -> str:
    label = translate_status(lang, status)
    css = {
        "Normal": "badge-normal",
        "Flat": "badge-flat",
        "Inverted": "badge-inverted",
    }.get(status or "", "badge-na")
    return f'<span class="badge {css}"{_i18n_attr(status_i18n_key(status))}>{_e(label)}</span>'


def _channel_anchor(
    label: str,
    url: str,
    lang: Lang,
    *,
    channel: str | None = None,
    lead: bool = False,
) -> str:
    key = CHANNEL_KEYS.get(label)
    text = t(lang, key) if key else label
    classes = ["channel-lead"] if lead else []
    class_attr = f' class="{" ".join(classes)}"' if classes else ""
    channel_attr = f' data-channel="{_e(channel)}"' if channel else ""
    return (
        f'<a href="{_e(url)}" rel="noopener noreferrer"{class_attr}{channel_attr}'
        f"{_i18n_attr(key)}>{_e(text)}</a>"
    )


def _channel_pills(lang: Lang) -> str:
    lead_zh = lang == "zh"
    youtube = [
        _channel_anchor(
            "YouTube",
            YOUTUBE_EN_URL,
            lang,
            channel="en",
            lead=not lead_zh,
        ),
        _channel_anchor(
            "YouTube CN",
            YOUTUBE_CN_URL,
            lang,
            channel="zh",
            lead=lead_zh,
        ),
    ]
    if lead_zh:
        youtube.reverse()
    others = [
        _channel_anchor(label, url, lang)
        for label, url in CHANNEL_LINKS
        if label not in {"YouTube", "YouTube CN"}
    ]
    joined = "".join([*youtube, *others])
    return (
        '<div class="creator-strip">'
        f"{YOUTUBE_ICON}"
        f'<nav class="channels" data-channel-nav{_i18n_aria("channels")} '
        f'aria-label="{_e(t(lang, "channels"))}">{joined}</nav>'
        "</div>"
    )


def _avatar_link(lang: Lang) -> str:
    label = t(lang, "avatar_link")
    return (
        f'<a class="avatar-link" href="{_e(GITHUB_PROFILE_URL)}" rel="noopener noreferrer"'
        f'{_i18n_aria("avatar_link")} aria-label="{_e(label)}">'
        f'<img class="avatar" src="{AVATAR_FILENAME}" width="84" height="84" alt="MacroMeina" />'
        "</a>"
    )


def _tip_button(lang: Lang) -> str:
    label = t(lang, "tip.coffee")
    return (
        f'<a class="tip-btn" href="{_e(BUY_ME_A_COFFEE_URL)}" target="_blank" '
        f'rel="noopener noreferrer"{_i18n_aria("tip.coffee")} '
        f'aria-label="{_e(label)}">'
        f"{COFFEE_ICON}"
        f"<span{_i18n_attr('tip.coffee')}>{_e(label)}</span>"
        "</a>"
    )


def _about_section(lang: Lang) -> str:
    links = (
        ("about.link.youtube", YOUTUBE_EN_URL),
        ("about.link.youtube_cn", YOUTUBE_CN_URL),
        ("about.link.x", X_URL),
        ("about.link.github", GITHUB_PROFILE_URL),
    )
    anchors = "".join(
        f'<a href="{_e(url)}" rel="noopener noreferrer"{_i18n_attr(key)}>{_e(t(lang, key))}</a>'
        for key, url in links
    )
    return (
        f'<section class="card about" id="about"{_i18n_aria("about.title")} '
        f'aria-label="{_e(t(lang, "about.title"))}">'
        '<div class="about-head">'
        f'<h2{_i18n_attr("about.title")}>{_e(t(lang, "about.title"))}</h2>'
        f"{_tip_button(lang)}"
        "</div>"
        f'<p{_i18n_attr("about.body")}>{_e(t(lang, "about.body"))}</p>'
        f'<nav class="about-links"{_i18n_aria("about.links")} '
        f'aria-label="{_e(t(lang, "about.links"))}">{anchors}</nav>'
        "</section>"
    )


def _lang_switch(lang: Lang) -> str:
    en_pressed = "true" if lang == "en" else "false"
    zh_pressed = "true" if lang == "zh" else "false"
    en_active = " active" if lang == "en" else ""
    zh_active = " active" if lang == "zh" else ""
    return (
        f'<div class="lang-switch" role="group"{_i18n_aria("lang_switch")} '
        f'aria-label="{_e(t(lang, "lang_switch"))}">'
        f'<button type="button" data-lang="en" class="lang-btn{en_active}" '
        f'aria-pressed="{en_pressed}">EN</button>'
        '<span class="lang-sep" aria-hidden="true">|</span>'
        f'<button type="button" data-lang="zh" class="lang-btn{zh_active}" '
        f'aria-pressed="{zh_pressed}">中文</button>'
        "</div>"
    )


def _warnings_html(warnings: list[WarningItem], lang: Lang) -> str:
    if not warnings:
        return ""
    rendered = []
    for item in warnings:
        message = format_warning(lang, item)
        if item.i18n_key:
            message_html = (
                f'<span{_i18n_attr(item.i18n_key)} data-i18n-source="{_e(item.source)}">'
                f"{_e(message)}</span>"
            )
        else:
            message_html = _e(message)
        rendered.append(f"<li><strong>{_e(item.source)}</strong>: {message_html}</li>")
    items = "".join(rendered)
    return (
        '<section class="warnings" role="status">'
        f'<h2{_i18n_attr("warnings")}>{_e(t(lang, "warnings"))}</h2>'
        f"<ul>{items}</ul>"
        "</section>"
    )


def _curve_slots(brief: MorningBrief, attr: str) -> list[tuple[str, str, float | None]]:
    by_id = {row.series_id: row for row in brief.yields.rows}
    slots: list[tuple[str, str, float | None]] = []
    for series_id in CURVE_TENORS:
        row = by_id.get(series_id)
        label = row.label if row is not None else series_id
        value = getattr(row, attr) if row is not None else None
        slots.append((series_id, label, value))
    return slots


def _curve_polyline(
    slots: list[tuple[str, str, float | None]],
    x_at,
    y_at,
    css_class: str,
) -> str:
    points: list[str] = []
    for index, (_series_id, _label, value) in enumerate(slots):
        if value is None:
            continue
        points.append(f"{x_at(index):.1f},{y_at(value):.1f}")
    if len(points) < 2:
        return ""
    return f'<polyline class="{css_class}" fill="none" points="{" ".join(points)}" />'


def render_yield_curve_svg(brief: MorningBrief, lang: str = DEFAULT_LANG) -> str:
    """Plot 3M/2Y/10Y/30Y with optional 1-week and 1-month comparison curves."""
    resolved = normalize_lang(lang)
    latest_slots = _curve_slots(brief, "value")
    week_slots = _curve_slots(brief, "value_1w")
    month_slots = _curve_slots(brief, "value_1m")

    plotted = [value for _, _, value in latest_slots if value is not None]
    if len(plotted) < 2:
        return (
            f'<div class="chart-empty" role="img"{_i18n_aria("chart_unavailable_aria")} '
            f'aria-label="{_e(t(resolved, "chart_unavailable_aria"))}">'
            f'<span{_i18n_attr("chart_unavailable")}>{_e(t(resolved, "chart_unavailable"))}</span>'
            "</div>"
        )

    history_values = [
        value
        for slots in (week_slots, month_slots)
        for _, _, value in slots
        if value is not None
    ]
    width, height = 640.0, 292.0
    left, right, top, bottom = 58.0, 22.0, 22.0, 42.0
    plot_w = width - left - right
    plot_h = height - top - bottom
    values = [*plotted, *history_values]
    ymin = min(values)
    ymax = max(values)
    pad = max((ymax - ymin) * 0.22, 0.10)
    ymin -= pad
    ymax += pad
    span = ymax - ymin if ymax > ymin else 1.0

    def x_at(index: int) -> float:
        if len(latest_slots) == 1:
            return left + plot_w / 2.0
        return left + (plot_w * index / (len(latest_slots) - 1))

    def y_at(value: float) -> float:
        return top + plot_h * (1.0 - ((value - ymin) / span))

    grid_lines = []
    for step in range(4):
        gy = top + plot_h * step / 3.0
        tick = ymax - span * step / 3.0
        grid_lines.append(
            f'<line class="grid" x1="{left:.1f}" y1="{gy:.1f}" '
            f'x2="{width - right:.1f}" y2="{gy:.1f}" />'
            f'<text class="axis" x="{left - 8:.1f}" y="{gy + 4:.1f}" text-anchor="end">'
            f"{tick:.2f}%</text>"
        )

    markers: list[str] = []
    labels: list[str] = []
    for index, (_series_id, label, value) in enumerate(latest_slots):
        x = x_at(index)
        labels.append(
            f'<text class="tenor" x="{x:.1f}" y="{height - 14:.1f}" text-anchor="middle">'
            f"{_e(label)}</text>"
        )
        if value is None:
            labels.append(
                f'<text class="missing" x="{x:.1f}" y="{top + plot_h / 2:.1f}" '
                f'text-anchor="middle">N/A</text>'
            )
            continue
        y = y_at(value)
        markers.append(f'<circle class="pt" cx="{x:.1f}" cy="{y:.1f}" r="4.5" />')

    month_line = _curve_polyline(month_slots, x_at, y_at, "curve-1m")
    week_line = _curve_polyline(week_slots, x_at, y_at, "curve-1w")
    latest_line = _curve_polyline(latest_slots, x_at, y_at, "curve")
    has_week = bool(week_line)
    has_month = bool(month_line)
    legend_items = [
        '<span class="legend-item legend-latest">'
        f'<span{_i18n_attr("chart.latest")}>{_e(t(resolved, "chart.latest"))}</span>'
        "</span>"
    ]
    if has_week:
        legend_items.append(
            '<span class="legend-item legend-1w">'
            f'<span{_i18n_attr("chart.1w")}>{_e(t(resolved, "chart.1w"))}</span>'
            "</span>"
        )
    if has_month:
        legend_items.append(
            '<span class="legend-item legend-1m">'
            f'<span{_i18n_attr("chart.1m")}>{_e(t(resolved, "chart.1m"))}</span>'
            "</span>"
        )
    legend = (
        f'<div class="chart-legend"{_i18n_aria("chart.legend")} '
        f'aria-label="{_e(t(resolved, "chart.legend"))}">{"".join(legend_items)}</div>'
    )

    svg = (
        f'<svg class="yield-chart" viewBox="0 0 {width:.0f} {height:.0f}" '
        f'role="img"{_i18n_aria("chart_aria")} aria-label="{_e(t(resolved, "chart_aria"))}">'
        f"{''.join(grid_lines)}{month_line}{week_line}{latest_line}"
        f"{''.join(markers)}{''.join(labels)}"
        "</svg>"
    )
    return f"{svg}{legend}"


def render_sparkline(
    values: list[float] | None,
    *,
    label: str,
    lang: Lang,
    css_class: str = "sparkline",
) -> str:
    """Compact inline SVG sparkline. Omit the graphic when the series is too short."""
    series = [float(value) for value in (values or []) if value is not None]
    if len(series) < 2:
        return ""
    width, height = 92.0, 28.0
    pad_x, pad_y = 2.0, 3.0
    ymin = min(series)
    ymax = max(series)
    span = ymax - ymin if ymax > ymin else 1.0
    plot_w = width - pad_x * 2
    plot_h = height - pad_y * 2
    points: list[str] = []
    last_x = pad_x
    last_y = pad_y + plot_h / 2.0
    for index, value in enumerate(series):
        x = pad_x + (plot_w * index / (len(series) - 1))
        y = pad_y + plot_h * (1.0 - ((value - ymin) / span))
        points.append(f"{x:.1f},{y:.1f}")
        last_x, last_y = x, y
    tone = "up" if series[-1] >= series[0] else "down"
    aria = t(lang, "sparkline_aria", label=label)
    return (
        f'<svg class="{css_class} {tone}" viewBox="0 0 {width:.0f} {height:.0f}" '
        f'role="img" aria-label="{_e(aria)}">'
        f'<polyline fill="none" points="{" ".join(points)}" />'
        f'<circle cx="{last_x:.1f}" cy="{last_y:.1f}" r="2.1" />'
        "</svg>"
    )


def _rebase_index(values: list[float | None]) -> list[float | None]:
    base = next((value for value in values if value not in {None, 0}), None)
    if base is None:
        return [None] * len(values)
    return [None if value is None else 100.0 * value / base for value in values]


def _invert_index(values: list[float | None]) -> list[float | None]:
    return [None if value is None else 200.0 - value for value in values]


def _polyline_indexed(
    values: list[float | None],
    x_at,
    y_at,
    css_class: str,
) -> str:
    points: list[str] = []
    chunks: list[str] = []
    for index, value in enumerate(values):
        if value is None:
            if len(points) >= 2:
                chunks.append(
                    f'<polyline class="{css_class}" fill="none" points="{" ".join(points)}" />'
                )
            points = []
            continue
        points.append(f"{x_at(index):.1f},{y_at(value):.1f}")
    if len(points) >= 2:
        chunks.append(f'<polyline class="{css_class}" fill="none" points="{" ".join(points)}" />')
    return "".join(chunks)


def render_gold_cycle_svg(snapshot: GoldCycleSnapshot, lang: str = DEFAULT_LANG) -> str:
    """Indexed gold, inverted real yield (or TIP), and DXY on one shared scale."""
    resolved = normalize_lang(lang)
    history = [point for point in snapshot.history if point.gold is not None]
    if len(history) < 2:
        return (
            f'<div class="chart-empty" role="img"{_i18n_aria("gold.chart_unavailable")} '
            f'aria-label="{_e(t(resolved, "gold.chart_unavailable"))}">'
            f'<span{_i18n_attr("gold.chart_unavailable")}>'
            f"{_e(t(resolved, 'gold.chart_unavailable'))}</span>"
            "</div>"
        )

    gold_idx = _rebase_index([point.gold for point in history])
    dxy_idx = _rebase_index([point.dxy for point in history])
    yield_raw = _rebase_index([point.real_yield for point in history])
    tip_proxy = snapshot.real_yield_source == "TIP"
    yield_idx = yield_raw if tip_proxy else _invert_index(yield_raw)
    plotted = [
        value
        for series in (gold_idx, yield_idx, dxy_idx)
        for value in series
        if value is not None
    ]
    if len(plotted) < 2:
        return (
            f'<div class="chart-empty" role="img"{_i18n_aria("gold.chart_unavailable")} '
            f'aria-label="{_e(t(resolved, "gold.chart_unavailable"))}">'
            f'<span{_i18n_attr("gold.chart_unavailable")}>'
            f"{_e(t(resolved, 'gold.chart_unavailable'))}</span>"
            "</div>"
        )

    width, height = 720.0, 308.0
    left, right, top, bottom = 64.0, 18.0, 20.0, 44.0
    plot_w = width - left - right
    plot_h = height - top - bottom
    ymin = min(plotted)
    ymax = max(plotted)
    pad = max((ymax - ymin) * 0.16, 2.0)
    ymin -= pad
    ymax += pad
    span = ymax - ymin if ymax > ymin else 1.0

    def x_at(index: int) -> float:
        if len(history) == 1:
            return left + plot_w / 2.0
        return left + (plot_w * index / (len(history) - 1))

    def y_at(value: float) -> float:
        return top + plot_h * (1.0 - ((value - ymin) / span))

    grid_lines = []
    for step in range(4):
        gy = top + plot_h * step / 3.0
        tick = ymax - span * step / 3.0
        grid_lines.append(
            f'<line class="grid" x1="{left:.1f}" y1="{gy:.1f}" '
            f'x2="{width - right:.1f}" y2="{gy:.1f}" />'
            f'<text class="axis" x="{left - 8:.1f}" y="{gy + 4:.1f}" text-anchor="end">'
            f"{tick:.0f}</text>"
        )

    label_indexes = sorted({0, len(history) // 2, len(history) - 1})
    date_labels = []
    for index in label_indexes:
        stamp = history[index].date.isoformat()[5:]
        anchor = "start" if index == 0 else "end" if index == len(history) - 1 else "middle"
        date_labels.append(
            f'<text class="axis" x="{x_at(index):.1f}" y="{height - 12:.1f}" '
            f'text-anchor="{anchor}">{_e(stamp)}</text>'
        )

    gold_line = _polyline_indexed(gold_idx, x_at, y_at, "gold-line")
    yield_line = _polyline_indexed(yield_idx, x_at, y_at, "yield-line")
    dxy_line = _polyline_indexed(dxy_idx, x_at, y_at, "dxy-line")
    yield_legend_key = "gold.legend.tip" if tip_proxy else "gold.legend.real_yield"
    legend = (
        f'<div class="chart-legend gold-cycle-legend"{_i18n_aria("gold.chart_aria")} '
        f'aria-label="{_e(t(resolved, "gold.chart_aria"))}">'
        '<span class="legend-item legend-gold">'
        f'<span{_i18n_attr("gold.legend.gold")}>{_e(t(resolved, "gold.legend.gold"))}</span>'
        "</span>"
        '<span class="legend-item legend-yield">'
        f'<span{_i18n_attr(yield_legend_key)}>{_e(t(resolved, yield_legend_key))}</span>'
        "</span>"
        '<span class="legend-item legend-dxy">'
        f'<span{_i18n_attr("gold.legend.dxy")}>{_e(t(resolved, "gold.legend.dxy"))}</span>'
        "</span>"
        "</div>"
    )
    svg = (
        f'<svg class="gold-cycle-chart" viewBox="0 0 {width:.0f} {height:.0f}" '
        f'role="img"{_i18n_aria("gold.chart_aria")} '
        f'aria-label="{_e(t(resolved, "gold.chart_aria"))}">'
        f"{''.join(grid_lines)}{gold_line}{yield_line}{dxy_line}{''.join(date_labels)}"
        '<line class="gold-cycle-crosshair" x1="0" y1="0" x2="0" y2="0" hidden />'
        "</svg>"
    )
    return f"{svg}{legend}"


def _kpi_card(
    title: str,
    value: str,
    detail_html: str,
    i18n_key: str | None = None,
    spark_html: str = "",
) -> str:
    spark = f'<div class="kpi-spark">{spark_html}</div>' if spark_html else ""
    return (
        '<article class="kpi">'
        f'<p class="kpi-label"{_i18n_attr(i18n_key)}>{_e(title)}</p>'
        f'<p class="kpi-value">{_e(value)}</p>'
        f"{spark}"
        f'<div class="kpi-detail">{detail_html}</div>'
        "</article>"
    )


def _signed_span(text: str, value: float | None) -> str:
    return f'<span class="{_delta_class(value)}">{_e(text)}</span>'


def _delta_td(value: float | None, digits: int, suffix: str = "") -> str:
    rendered = format_signed(value, digits, suffix)
    return f'<td class="num {_delta_class(value)}">{_e(rendered)}</td>'


def _period_delta(period_key: str, lang: Lang, signed_text: str, value: float | None) -> str:
    return (
        f'<span{_i18n_attr(period_key)}>{_e(t(lang, period_key))}</span> '
        f"{_signed_span(signed_text, value)}"
    )


def _kpi_strip(brief: MorningBrief, lang: Lang) -> str:
    ten = _find_yield(brief, "DGS10")
    dxy = _find_market(brief, "DXY")
    btc = _find_market(brief, "BTC")
    gold = _find_market(brief, "Gold")
    fifth = btc if btc is not None and btc.price is not None else gold
    fifth_label = "BTC" if fifth is btc else "Gold"
    fifth_title = translate_market(lang, fifth_label)
    fifth_key = market_i18n_key(fifth_label)
    delta_1w = _find_delta(brief, "1w")
    delta_4w = _find_delta(brief, "4w")

    chg_1w = delta_1w.change_billions if delta_1w else None
    chg_4w = delta_4w.change_billions if delta_4w else None
    liq_detail = (
        f'<span{_i18n_attr("window.1w")}>{_e(t(lang, "window.1w"))}</span> '
        f"{_signed_span(format_signed(chg_1w, 1, ' B'), chg_1w)}"
        f' · <span{_i18n_attr("window.4w")}>{_e(t(lang, "window.4w"))}</span> '
        f"{_signed_span(format_signed(chg_4w, 1, ' B'), chg_4w)}"
    )
    ten_detail = _period_delta(
        "th.1d",
        lang,
        format_signed(ten.change_1d_bps if ten else None, 1, " bps"),
        ten.change_1d_bps if ten else None,
    )
    spread_detail = _status_badge(brief.yields.curve_status, lang)
    dxy_detail = _period_delta(
        "th.1d",
        lang,
        format_signed(dxy.change_1d_pct if dxy else None, 2, "%"),
        dxy.change_1d_pct if dxy else None,
    )
    fifth_detail = _period_delta(
        "th.1d",
        lang,
        format_signed(fifth.change_1d_pct if fifth else None, 2, "%"),
        fifth.change_1d_pct if fifth else None,
    )

    cards = [
        _kpi_card(
            t(lang, "kpi.liquidity"),
            _trillions(brief.liquidity.net_liquidity_trillions),
            liq_detail,
            "kpi.liquidity",
            render_sparkline(
                brief.liquidity.history_billions,
                label=t(lang, "kpi.liquidity"),
                lang=lang,
            ),
        ),
        _kpi_card(
            t(lang, "kpi.ten_year"),
            _pct(ten.value if ten else None),
            ten_detail,
            "kpi.ten_year",
        ),
        _kpi_card(
            t(lang, "kpi.spread"),
            _pct(brief.yields.spread_10y2y),
            spread_detail,
            "kpi.spread",
        ),
        _kpi_card(
            t(lang, "kpi.dxy"),
            _hero_price(dxy),
            dxy_detail,
            "kpi.dxy",
            render_sparkline(
                dxy.sparkline if dxy else None,
                label=t(lang, "kpi.dxy"),
                lang=lang,
            ),
        ),
        _kpi_card(
            fifth_title,
            _hero_price(fifth),
            fifth_detail,
            fifth_key,
            render_sparkline(
                fifth.sparkline if fifth else None,
                label=fifth_title,
                lang=lang,
            ),
        ),
    ]
    return (
        f'<section class="kpi-grid"{_i18n_aria("kpi_region")} '
        f'aria-label="{_e(t(lang, "kpi_region"))}">{"".join(cards)}</section>'
    )


def _yields_section(brief: MorningBrief, lang: Lang) -> str:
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
        "<thead><tr>"
        f'<th{_i18n_attr("th.tenor")}>{_e(t(lang, "th.tenor"))}</th>'
        f'<th{_i18n_attr("th.yield")}>{_e(t(lang, "th.yield"))}</th>'
        f'<th{_i18n_attr("th.date")}>{_e(t(lang, "th.date"))}</th>'
        f'<th{_i18n_attr("th.1d_bps")}>{_e(t(lang, "th.1d_bps"))}</th>'
        f'<th{_i18n_attr("th.5d_bps")}>{_e(t(lang, "th.5d_bps"))}</th>'
        "</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table></div>"
    )
    spreads = (
        '<p class="meta">'
        f"10Y–2Y {_e(_pct(brief.yields.spread_10y2y))} · "
        f"10Y–3M {_e(_pct(brief.yields.spread_10y3m))} · "
        f'<span{_i18n_attr("curve_status")}>{_e(t(lang, "curve_status"))}</span> '
        f"{_status_badge(brief.yields.curve_status, lang)}"
        "</p>"
        f'<p class="note"{_i18n_attr("curve_note")}>{_e(t(lang, "curve_note"))}</p>'
    )
    return (
        '<section class="card" id="yields" data-export-panel="yields">'
        f'<h2{_i18n_attr("section.yields")}>{_e(t(lang, "section.yields"))}</h2>'
        f"{_export_bar('yields', lang)}"
        f'<div class="split"><div class="chart-panel">{render_yield_curve_svg(brief, lang)}</div>'
        f"<div>{spreads}{table}</div></div>"
        "</section>"
    )


def _liquidity_section(brief: MorningBrief, lang: Lang) -> str:
    snap = brief.liquidity
    component_rows = []
    for item in snap.components:
        key = component_i18n_key(item.series_id)
        label = translate_component(lang, item.series_id, item.label)
        component_rows.append(
            "<tr>"
            f"<td{_i18n_attr(key)}>{_e(label)}</td>"
            f"<td><code>{_e(item.series_id)}</code></td>"
            f'<td class="num">{_e(_component_native(item))}</td>'
            f'<td class="num">{_e(_component_normalized(item))}</td>'
            f"<td>{_e(format_date(item.observation_date))}</td>"
            "</tr>"
        )
    delta_cards = []
    for delta in snap.deltas:
        window_key = f"window.{delta.window}" if delta.window in {"1w", "4w"} else None
        window_label = t(lang, window_key) if window_key else delta.window
        delta_cards.append(
            '<article class="delta-card">'
            f'<p class="kpi-label"><span{_i18n_attr(window_key)}>{_e(window_label)}</span> '
            f'<span{_i18n_attr("change")}>{_e(t(lang, "change"))}</span></p>'
            f'<p class="kpi-value {_delta_class(delta.change_billions)}">'
            f"{_e(format_signed(delta.change_billions, 1, ' B'))}</p>"
            f'<p class="meta">{_e(format_signed(delta.change_percent, 2, "%"))} '
            f'<span{_i18n_attr("vs")}>{_e(t(lang, "vs"))}</span> '
            f"{_e(format_date(delta.as_of))}</p>"
            "</article>"
        )
    alignment = t(lang, "alignment_note")
    return (
        '<section class="card" id="liquidity">'
        f'<h2{_i18n_attr("section.liquidity")}>{_e(t(lang, "section.liquidity"))}</h2>'
        '<div class="formula">'
        f"<code>{_e(snap.formula)}</code>"
        f'<p class="hero-inline">{_e(_trillions(snap.net_liquidity_trillions))} '
        f"<span>({_e(format_number(snap.net_liquidity_billions, 1, ' B USD'))})</span></p>"
        + render_sparkline(
            snap.history_billions,
            label=t(lang, "kpi.liquidity"),
            lang=lang,
            css_class="sparkline sparkline-wide",
        )
        +
        f'<p class="note"{_i18n_attr("alignment_note")}>{_e(alignment)}</p>'
        "</div>"
        f'<div class="delta-grid">{"".join(delta_cards)}</div>'
        '<div class="table-wrap"><table>'
        "<thead><tr>"
        f'<th{_i18n_attr("th.component")}>{_e(t(lang, "th.component"))}</th>'
        f'<th{_i18n_attr("th.series")}>{_e(t(lang, "th.series"))}</th>'
        f'<th{_i18n_attr("th.native")}>{_e(t(lang, "th.native"))}</th>'
        f'<th{_i18n_attr("th.normalized")}>{_e(t(lang, "th.normalized"))}</th>'
        f'<th{_i18n_attr("th.date")}>{_e(t(lang, "th.date"))}</th>'
        "</tr></thead>"
        f"<tbody>{''.join(component_rows)}</tbody></table></div>"
        f'<p class="note"{_i18n_attr("conversion_note")}>{_e(t(lang, "conversion_note"))}</p>'
        "</section>"
    )


def _asset_cell(label_html: str, spark_html: str) -> str:
    spark = f'<div class="asset-spark">{spark_html}</div>' if spark_html else ""
    return f"<td>{label_html}{spark}</td>"


def _quote_table(rows_html: str, lang: Lang) -> str:
    return (
        '<div class="table-wrap"><table>'
        "<thead><tr>"
        f'<th{_i18n_attr("th.asset")}>{_e(t(lang, "th.asset"))}</th>'
        f'<th{_i18n_attr("th.symbol")}>{_e(t(lang, "th.symbol"))}</th>'
        f'<th{_i18n_attr("th.last")}>{_e(t(lang, "th.last"))}</th>'
        f'<th{_i18n_attr("th.1d")}>{_e(t(lang, "th.1d"))}</th>'
        f'<th{_i18n_attr("th.5d")}>{_e(t(lang, "th.5d"))}</th>'
        f'<th{_i18n_attr("th.1m")}>{_e(t(lang, "th.1m"))}</th>'
        f'<th{_i18n_attr("th.ytd")}>{_e(t(lang, "th.ytd"))}</th>'
        "</tr></thead>"
        f"<tbody>{rows_html}</tbody></table></div>"
    )


def _markets_section(brief: MorningBrief, lang: Lang) -> str:
    rows = []
    for row in brief.markets.rows:
        price = format_number(row.price, 2)
        key = market_i18n_key(row.label)
        label = translate_market(lang, row.label)
        spark = render_sparkline(row.sparkline, label=label, lang=lang)
        rows.append(
            "<tr>"
            f"{_asset_cell(f'<span{_i18n_attr(key)}>{_e(label)}</span>', spark)}"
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
        f'<h2{_i18n_attr("section.markets")}>{_e(t(lang, "section.markets"))}</h2>'
        f"{_quote_table(''.join(rows), lang)}"
        "</section>"
    )


def _fx_section(brief: MorningBrief, lang: Lang) -> str:
    rows = []
    for row in brief.fx.rows:
        price = format_fx_price(row.price, row.label)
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
    body = (
        '<div class="table-wrap"><table>'
        "<thead><tr>"
        f'<th{_i18n_attr("th.pair")}>{_e(t(lang, "th.pair"))}</th>'
        f'<th{_i18n_attr("th.symbol")}>{_e(t(lang, "th.symbol"))}</th>'
        f'<th{_i18n_attr("th.last")}>{_e(t(lang, "th.last"))}</th>'
        f'<th{_i18n_attr("th.1d")}>{_e(t(lang, "th.1d"))}</th>'
        f'<th{_i18n_attr("th.5d")}>{_e(t(lang, "th.5d"))}</th>'
        f'<th{_i18n_attr("th.1m")}>{_e(t(lang, "th.1m"))}</th>'
        f'<th{_i18n_attr("th.ytd")}>{_e(t(lang, "th.ytd"))}</th>'
        "</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table></div>"
        if rows
        else f'<p class="note"{_i18n_attr("fx.unavailable")}>{_e(t(lang, "fx.unavailable"))}</p>'
    )
    fallback = ""
    if brief.fx.cny_fallback_used:
        fallback = (
            f'<p class="note"{_i18n_attr("fx.fallback_note")}>'
            f"{_e(t(lang, 'fx.fallback_note'))}</p>"
        )
    return (
        '<section class="card" id="fx" data-export-panel="fx">'
        f'<h2{_i18n_attr("section.fx")}>{_e(t(lang, "section.fx"))}</h2>'
        f"{_export_bar('fx', lang)}"
        f"{body}"
        f'<p class="note"{_i18n_attr("fx.note")}>{_e(t(lang, "fx.note"))}</p>'
        f"{fallback}"
        "</section>"
    )


def _profile_button(symbol: str, i18n_key: str | None, label_html: str, as_of) -> str:
    stamp = "" if as_of is None else as_of.isoformat()
    return (
        f'<button type="button" class="name-tip" data-symbol="{_e(symbol)}"'
        f' data-quote-as-of="{_e(stamp)}"'
        ' aria-haspopup="dialog" aria-expanded="false" aria-controls="company-popover">'
        f"<span{_i18n_attr(i18n_key)}>{label_html}</span></button>"
    )


def _col_tip_th(i18n_key: str, tip_kind: str, lang: Lang) -> str:
    aria_key = f"tip.{tip_kind}_aria"
    return (
        "<th>"
        f'<button type="button" class="col-tip" data-col-tip="{_e(tip_kind)}"'
        ' aria-haspopup="dialog" aria-expanded="false" aria-controls="indicator-popover"'
        f'{_i18n_aria(aria_key)} aria-label="{_e(t(lang, aria_key))}">'
        f"<span{_i18n_attr(i18n_key)}>{_e(t(lang, i18n_key))}</span>"
        "</button></th>"
    )


def _macd_cell(row, lang: Lang) -> str:
    state = row.macd_state
    if row.macd_histogram is None or state is None:
        return '<td class="num">N/A</td>'
    tone = macd_tone(state)
    key = f"macd.{state}"
    hist_pct = format_macd_hist_pct(macd_histogram_pct(row.macd_histogram, row.price))
    return (
        f'<td class="num {tone} ind" tabindex="0" data-macd-tip="1"'
        f' data-macd-state="{_e(state)}"'
        f' data-macd="{_e(format_macd(row.macd))}"'
        f' data-macd-signal="{_e(format_macd(row.macd_signal))}"'
        f' data-macd-histogram="{_e(format_macd(row.macd_histogram))}"'
        f' data-macd-hist-pct="{_e(hist_pct)}"'
        ' aria-haspopup="dialog" aria-expanded="false" aria-controls="indicator-popover"'
        f'{_i18n_aria("tip.macd_cell_aria")} aria-label="{_e(t(lang, "tip.macd_cell_aria"))}">'
        f"{_e(format_macd(row.macd_histogram))}"
        f'<span class="ind-tag"{_i18n_attr(key)}>{_e(t(lang, key))}</span>'
        "</td>"
    )


def _volume_price_cell(row, lang: Lang) -> str:
    state = row.volume_price
    if not state:
        return '<td class="num">N/A</td>'
    key = f"vp.{state}"
    tone = volume_price_tone(state)
    return (
        f'<td class="num {tone} vp"{_i18n_attr(key)}>{_e(t(lang, key))}</td>'
    )


def _tech_table(rows: list, lang: Lang) -> str:
    body = []
    for row in rows:
        key = tech_i18n_key(row.label)
        label = translate_tech(lang, row.label)
        hot = row.rel_volume is not None and row.rel_volume >= REL_VOLUME_HOT
        rel_class = "num rel-hot" if hot else "num"
        change_attr = "" if row.change_1d_pct is None else f"{row.change_1d_pct:.4f}"
        rel_attr = "" if row.rel_volume is None else f"{row.rel_volume:.4f}"
        body.append(
            "<tr"
            f' data-watch-row="1" data-sector="{_e(row.sector)}"'
            f' data-symbol="{_e(row.symbol)}" data-label="{_e(row.label)}"'
            f' data-change-1d="{_e(change_attr)}" data-rel-volume="{_e(rel_attr)}">'
            f"<td>{_profile_button(row.symbol, key, _e(label), row.as_of)}</td>"
            f"<td><code>{_e(row.symbol)}</code></td>"
            f'<td class="num">{_e(format_listing_price(row.price, row.currency, row.symbol))}</td>'
            f"{_delta_td(row.change_1d_pct, 2, '%')}"
            f"{_delta_td(row.change_5d_pct, 2, '%')}"
            f"{_delta_td(row.change_1m_pct, 2, '%')}"
            f"{_delta_td(row.change_ytd_pct, 2, '%')}"
            f'<td class="num">{_e(format_volume(row.volume))}</td>'
            f'<td class="{rel_class}">{_e(format_rel_volume(row.rel_volume))}</td>'
            f"{_macd_cell(row, lang)}"
            f"{_volume_price_cell(row, lang)}"
            "</tr>"
        )
    return (
        '<div class="table-wrap"><table>'
        "<thead><tr>"
        f'<th{_i18n_attr("th.asset")}>{_e(t(lang, "th.asset"))}</th>'
        f'<th{_i18n_attr("th.symbol")}>{_e(t(lang, "th.symbol"))}</th>'
        f'<th{_i18n_attr("th.last")}>{_e(t(lang, "th.last"))}</th>'
        f'<th{_i18n_attr("th.1d")}>{_e(t(lang, "th.1d"))}</th>'
        f'<th{_i18n_attr("th.5d")}>{_e(t(lang, "th.5d"))}</th>'
        f'<th{_i18n_attr("th.1m")}>{_e(t(lang, "th.1m"))}</th>'
        f'<th{_i18n_attr("th.ytd")}>{_e(t(lang, "th.ytd"))}</th>'
        f'<th{_i18n_attr("th.volume")}>{_e(t(lang, "th.volume"))}</th>'
        f"{_col_tip_th('th.rel_vol', 'rel_vol', lang)}"
        f"{_col_tip_th('th.macd', 'macd', lang)}"
        f"{_col_tip_th('th.vol_price', 'vol_price', lang)}"
        "</tr></thead>"
        f"<tbody>{''.join(body)}</tbody></table></div>"
    )


def _calendar_when(event) -> str:
    day = event.display_date or event.date
    clock = event.display_time or event.time
    tz_label = event.display_timezone or "ET"
    if clock:
        return f"{day.isoformat()} {clock} {tz_label}"
    return f"{day.isoformat()} {tz_label}"


def _calendar_section(brief: MorningBrief, lang: Lang) -> str:
    snapshot = brief.calendar
    if snapshot is None:
        body = f'<p class="note"{_i18n_attr("calendar.empty")}>{_e(t(lang, "calendar.empty"))}</p>'
        note = ""
    elif not snapshot.events:
        body = f'<p class="note"{_i18n_attr("calendar.empty")}>{_e(t(lang, "calendar.empty"))}</p>'
        note = f'<p class="note"{_i18n_attr("calendar.note")}>{_e(t(lang, "calendar.note"))}</p>'
    else:
        rows = []
        for event in snapshot.events:
            key = event_i18n_key(event.kind)
            if event.kind == "EARNINGS":
                event_cell = _e(calendar_event_label(lang, event.kind, event.title, event.period))
            else:
                kind = t(lang, key) if key else event.kind
                show_period = event.period if event.kind != "CLAIMS" else None
                period = f" ({show_period})" if show_period else ""
                event_cell = f"<span{_i18n_attr(key)}>{_e(kind)}</span>{_e(period)}"
            source = _e(event.source)
            if event.source_url:
                source = (
                    f'<a href="{_e(event.source_url)}" rel="noopener noreferrer">'
                    f"{_e(event.source)}</a>"
                )
            rows.append(
                "<tr>"
                f"<td>{_e(_calendar_when(event))}</td>"
                f"<td>{event_cell}</td>"
                f'<td class="num">{_e(event.previous or "—")}</td>'
                f'<td class="num">{_e(event.consensus or "—")}</td>'
                f'<td class="num">{_e(event.actual or "—")}</td>'
                f"<td>{source}</td>"
                "</tr>"
            )
        body = (
            '<div class="table-wrap"><table>'
            "<thead><tr>"
            f'<th{_i18n_attr("th.when")}>{_e(t(lang, "th.when"))}</th>'
            f'<th{_i18n_attr("th.event")}>{_e(t(lang, "th.event"))}</th>'
            f'<th{_i18n_attr("th.previous")}>{_e(t(lang, "th.previous"))}</th>'
            f'<th{_i18n_attr("th.consensus")}>{_e(t(lang, "th.consensus"))}</th>'
            f'<th{_i18n_attr("th.actual")}>{_e(t(lang, "th.actual"))}</th>'
            f'<th{_i18n_attr("th.source")}>{_e(t(lang, "th.source"))}</th>'
            "</tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table></div>"
        )
        note = f'<p class="note"{_i18n_attr("calendar.note")}>{_e(t(lang, "calendar.note"))}</p>'
    return (
        '<section class="card" id="calendar">'
        f'<h2{_i18n_attr("section.calendar")}>{_e(t(lang, "section.calendar"))}</h2>'
        f"{body}{note}"
        "</section>"
    )


def _news_section(brief: MorningBrief, lang: Lang) -> str:
    snapshot = brief.news
    items_html = []
    for index, item in enumerate(snapshot.items, start=1):
        stamp = item.published_display or ""
        items_html.append(
            '<li class="news-item">'
            f'<p class="news-rank">{index}</p>'
            '<div class="news-copy">'
            f'<h3 class="news-headline"><a href="{_e(item.url)}" rel="noopener noreferrer" '
            f'target="_blank">{_e(item.headline)}</a></h3>'
            f'<p class="news-summary">{_e(item.summary)}</p>'
            '<p class="news-meta">'
            f'<span{_i18n_attr("news.source")}>{_e(t(lang, "news.source"))}</span> '
            f"{_e(item.source)}"
            + (
                f' · <span{_i18n_attr("news.published")}>{_e(t(lang, "news.published"))}</span> '
                f"{_e(stamp)}"
                if stamp
                else ""
            )
            + f' · <a class="news-open" href="{_e(item.url)}" rel="noopener noreferrer" '
            f'target="_blank"{_i18n_attr("news.open")}>{_e(t(lang, "news.open"))}</a>'
            "</p></div></li>"
        )
    notes = [
        f'<p class="note"{_i18n_attr("news.note")}>{_e(t(lang, "news.note"))}</p>',
        (
            f'<p class="note"{_i18n_attr("news.original_language")}>'
            f'{_e(t(lang, "news.original_language"))}</p>'
        ),
    ]
    if not snapshot.items:
        notes.append(
            f'<p class="note news-status"{_i18n_attr("news.unavailable")}>'
            f'{_e(t(lang, "news.unavailable"))}</p>'
        )
    elif snapshot.incomplete or len(snapshot.items) < 3:
        notes.append(
            f'<p class="note news-status"{_i18n_attr("news.incomplete")}>'
            f'{_e(t(lang, "news.incomplete"))}</p>'
        )
    body = (
        f'<ol class="news-list">{"".join(items_html)}</ol>' if items_html else ""
    )
    return (
        '<section class="card" id="news">'
        f'<h2{_i18n_attr("section.news")}>{_e(t(lang, "section.news"))}</h2>'
        f"{body}"
        f"{''.join(notes)}"
        "</section>"
    )


def _risk_tone_key(tone: str | None) -> str:
    return {
        "Risk-On": "risk.tone.risk_on",
        "Neutral": "risk.tone.neutral",
        "Risk-Off": "risk.tone.risk_off",
    }.get(tone or "", "risk.tone.unavailable")


def _risk_regime_key(regime: str | None) -> str | None:
    return {
        "Calm": "risk.regime.calm",
        "Elevated": "risk.regime.elevated",
        "Stress": "risk.regime.stress",
        "Fear": "risk.regime.fear",
        "Neutral": "risk.regime.neutral",
        "Greed": "risk.regime.greed",
    }.get(regime or "")


def _risk_tone_class(tone: str | None) -> str:
    return {
        "Risk-On": "risk-tone-on",
        "Neutral": "risk-tone-neutral",
        "Risk-Off": "risk-tone-off",
    }.get(tone or "", "risk-tone-na")


def _risk_regime_class(regime: str | None) -> str:
    return {
        "Calm": "risk-regime-calm",
        "Elevated": "risk-regime-elevated",
        "Stress": "risk-regime-stress",
        "Fear": "risk-regime-fear",
        "Neutral": "risk-regime-neutral",
        "Greed": "risk-regime-greed",
    }.get(regime or "", "risk-regime-na")


def _risk_component_label_key(key: str) -> str:
    return {
        "vix": "risk.vix",
        "hy_oas": "risk.hy_oas",
        "fear_greed": "risk.fear_greed",
    }.get(key, "risk.unavailable")


def _risk_source_key(key: str) -> str:
    return {
        "vix": "risk.source.vix",
        "hy_oas": "risk.source.hy_oas",
        "fear_greed": "risk.source.fear_greed",
    }.get(key, "risk.unavailable")


def _risk_value_text(component: RiskComponent) -> str:
    if not component.available or component.value is None:
        return "N/A"
    if component.key == "hy_oas":
        return format_number(component.value, 2, "%")
    if component.key == "fear_greed":
        return format_number(component.value, 0)
    return format_number(component.value, 2)


def _risk_marker_left(score: int | None) -> str:
    if score is None:
        return "50%"
    clamped = max(0, min(100, score))
    return f"clamp(10px, {clamped}%, calc(100% - 10px))"


def _risk_component_card(component: RiskComponent, lang: Lang) -> str:
    label_key = _risk_component_label_key(component.key)
    source_key = _risk_source_key(component.key)
    value = _risk_value_text(component)
    date_text = format_date(component.observation_date)
    if component.available and component.regime:
        regime_key = _risk_regime_key(component.regime)
        regime_html = (
            f'<span class="risk-regime {_risk_regime_class(component.regime)}"'
            f"{_i18n_attr(regime_key)}>{_e(t(lang, regime_key or 'risk.unavailable'))}</span>"
        )
    else:
        regime_html = (
            f'<span class="risk-regime risk-regime-na"{_i18n_attr("risk.unavailable")}>'
            f"{_e(t(lang, 'risk.unavailable'))}</span>"
        )
    value_class = "risk-card-value" if component.available else "risk-card-value na"
    return (
        f'<article class="risk-card" data-risk-component="{_e(component.key)}">'
        f'<p class="risk-card-label"{_i18n_attr(label_key)}>{_e(t(lang, label_key))}</p>'
        f'<p class="{value_class}">{_e(value)}</p>'
        f'<p class="risk-card-regime">{regime_html}</p>'
        f'<p class="risk-card-meta">'
        f'<span{_i18n_attr("risk.as_of")}>{_e(t(lang, "risk.as_of"))}</span> '
        f"{_e(date_text)}"
        f"</p>"
        f'<p class="risk-card-source"{_i18n_attr(source_key)}>{_e(t(lang, source_key))}</p>'
        "</article>"
    )


def _risk_section(brief: MorningBrief, lang: Lang) -> str:
    snapshot = brief.risk
    tone_key = _risk_tone_key(snapshot.tone)
    tone_label = t(lang, tone_key)
    score_text = "N/A" if snapshot.composite_score is None else str(snapshot.composite_score)
    marker = ""
    if snapshot.composite_score is not None:
        marker = (
            '<span class="risk-gauge-marker" '
            f'style="left: {_risk_marker_left(snapshot.composite_score)}" '
            'aria-hidden="true"></span>'
        )
    cards = "".join(_risk_component_card(item, lang) for item in snapshot.components)
    if not cards:
        cards = "".join(
            _risk_component_card(RiskComponent(key=key), lang)
            for key in ("vix", "hy_oas", "fear_greed")
        )
    partial = ""
    if 0 < snapshot.available_count < 3:
        partial = (
            f'<p class="note risk-partial"{_i18n_attr("risk.partial")}>'
            f"{_e(t(lang, 'risk.partial'))}</p>"
        )
    unavailable = ""
    if snapshot.available_count == 0:
        unavailable = (
            f'<p class="note risk-status"{_i18n_attr("warning.risk.all")}>'
            f"{_e(t(lang, 'warning.risk.all'))}</p>"
        )
    return (
        f'<section class="card risk" id="risk" data-export-panel="risk"'
        f'{_i18n_aria("section.risk")} '
        f'aria-label="{_e(t(lang, "section.risk"))}">'
        '<div class="risk-head">'
        f'<h2{_i18n_attr("section.risk")}>{_e(t(lang, "section.risk"))}</h2>'
        f'<span class="risk-tone {_risk_tone_class(snapshot.tone)}"{_i18n_attr(tone_key)}>'
        f"{_e(tone_label)}</span>"
        "</div>"
        f"{_export_bar('risk', lang)}"
        f'<p class="risk-lede"{_i18n_attr("risk.lede")}>{_e(t(lang, "risk.lede"))}</p>'
        '<div class="risk-composite">'
        f'<p class="risk-composite-label"{_i18n_attr("risk.composite")}>'
        f"{_e(t(lang, 'risk.composite'))}</p>"
        f'<p class="risk-composite-score">{_e(score_text)}'
        '<span class="risk-composite-max"> / 100</span></p>'
        "</div>"
        f'<div class="risk-gauge" role="img"{_i18n_aria("risk.gauge_aria")} '
        f'aria-label="{_e(t(lang, "risk.gauge_aria"))}">'
        f'<div class="risk-gauge-track">{marker}</div>'
        "</div>"
        '<div class="risk-scale">'
        f'<span{_i18n_attr("risk.scale.off")}>{_e(t(lang, "risk.scale.off"))}</span>'
        f'<span{_i18n_attr("risk.scale.neutral")}>{_e(t(lang, "risk.scale.neutral"))}</span>'
        f'<span{_i18n_attr("risk.scale.on")}>{_e(t(lang, "risk.scale.on"))}</span>'
        "</div>"
        f"{unavailable}{partial}"
        f'<div class="risk-grid">{cards}</div>'
        '<details class="risk-method">'
        f"<summary{_i18n_attr('risk.method_summary')}>"
        f"{_e(t(lang, 'risk.method_summary'))}</summary>"
        f'<p{_i18n_attr("risk.method")}>{_e(t(lang, "risk.method"))}</p>'
        "</details>"
        "</section>"
    )


def _poly_category_key(category: str) -> str:
    return {
        "fed_decision": "poly.cat.fed_decision",
        "fed": "poly.cat.fed",
        "recession": "poly.cat.recession",
        "inflation": "poly.cat.inflation",
        "tariff": "poly.cat.tariff",
        "macro": "poly.cat.macro",
    }.get(category, "poly.cat.macro")


def _poly_outcome_label(outcome: PolymarketOutcome, lang: Lang) -> tuple[str, str | None]:
    key = outcome_i18n_key(outcome.label)
    if key:
        return t(lang, key), key
    return outcome.label, None


def _poly_bar_width(probability: float | None) -> str:
    if probability is None:
        return "0%"
    clamped = max(0.0, min(1.0, probability))
    return f"{clamped * 100:.1f}%"


def _poly_outcome_row(outcome: PolymarketOutcome, lang: Lang) -> str:
    label, key = _poly_outcome_label(outcome, lang)
    change = format_change_pp(outcome.change_24h)
    change_html = ""
    if change is not None:
        tone = "flat"
        if outcome.change_24h is not None and outcome.change_24h > 0:
            tone = "up"
        elif outcome.change_24h is not None and outcome.change_24h < 0:
            tone = "down"
        change_html = (
            f'<span class="poly-change {tone}">'
            f'<span{_i18n_attr("poly.change_24h")}>{_e(t(lang, "poly.change_24h"))}</span> '
            f"{_e(change)}</span>"
        )
    return (
        '<div class="poly-outcome">'
        '<div class="poly-outcome-row">'
        f'<span class="poly-outcome-label"{_i18n_attr(key)}>{_e(label)}</span>'
        f'<span class="poly-outcome-pct">{_e(format_probability(outcome.probability))}</span>'
        f"{change_html}"
        "</div>"
        '<div class="poly-bar" aria-hidden="true">'
        f'<span class="poly-bar-fill" style="width: {_poly_bar_width(outcome.probability)}"></span>'
        "</div>"
        "</div>"
    )


def _poly_market_card(market: PolymarketMarket, lang: Lang, tz_name: str) -> str:
    cat_key = _poly_category_key(market.category)
    meta_bits = [
        (
            f'<span{_i18n_attr("poly.volume")}>{_e(t(lang, "poly.volume"))}</span> '
            f"{_e(format_usd_volume(market.volume))}"
        )
    ]
    if market.volume_24h is not None:
        meta_bits.append(
            f'<span{_i18n_attr("poly.volume_24h")}>{_e(t(lang, "poly.volume_24h"))}</span> '
            f"{_e(format_usd_volume(market.volume_24h))}"
        )
    stamp = format_fetched_at(market.updated_at, tz_name)
    if stamp:
        meta_bits.append(
            f'<span{_i18n_attr("poly.updated")}>{_e(t(lang, "poly.updated"))}</span> '
            f"{_e(stamp)}"
        )
    outcomes = "".join(_poly_outcome_row(item, lang) for item in market.outcomes)
    return (
        f'<article class="poly-card" data-poly-event="{_e(market.slug)}">'
        '<div class="poly-card-head">'
        f'<h3 class="poly-title"><a href="{_e(market.url)}" rel="noopener noreferrer" '
        f'target="_blank">{_e(market.title)}</a></h3>'
        f'<span class="poly-cat"{_i18n_attr(cat_key)}>{_e(t(lang, cat_key))}</span>'
        "</div>"
        f'<p class="poly-meta">{" · ".join(meta_bits)}</p>'
        f'<div class="poly-outcomes">{outcomes}</div>'
        f'<p class="poly-open"><a href="{_e(market.url)}" rel="noopener noreferrer" '
        f'target="_blank"{_i18n_attr("poly.open")}>{_e(t(lang, "poly.open"))}</a></p>'
        "</article>"
    )


def _polymarket_section(brief: MorningBrief, lang: Lang) -> str:
    snapshot = brief.polymarket
    explain = (
        '<button type="button" class="poly-explain" data-poly-explain'
        ' aria-expanded="false" aria-controls="odds-explain"'
        f'{_i18n_aria("poly.explain_aria")} aria-label="{_e(t(lang, "poly.explain_aria"))}">'
        f'<span{_i18n_attr("poly.explain")}>{_e(t(lang, "poly.explain"))}</span>'
        "</button>"
    )
    if snapshot.markets:
        cards = "".join(
            _poly_market_card(item, lang, brief.timezone) for item in snapshot.markets
        )
        body = f'<div class="poly-grid">{cards}</div>'
        status = ""
    else:
        body = ""
        status = (
            f'<p class="note poly-status"{_i18n_attr("poly.unavailable")}>'
            f"{_e(t(lang, 'poly.unavailable'))}</p>"
        )
    fetched = format_fetched_at(snapshot.fetched_at, brief.timezone)
    source_url = snapshot.source_url or POLYMARKET_HOME
    if fetched and snapshot.fetched_at is not None:
        credit = (
            f'<p class="note poly-source">'
            f'<span{_i18n_attr("poly.source")}>{_e(t(lang, "poly.source"))}</span>: '
            f'<a href="{_e(source_url)}" rel="noopener noreferrer" target="_blank">Polymarket</a>. '
            f'<span{_i18n_attr("poly.updated")}>{_e(t(lang, "poly.updated"))}</span> '
            f'<time datetime="{_e(snapshot.fetched_at.isoformat())}">{_e(fetched)}</time>.'
            "</p>"
        )
    else:
        credit = (
            f'<p class="note poly-source">'
            f'<span{_i18n_attr("poly.source")}>{_e(t(lang, "poly.source"))}</span>: '
            f'<a href="{_e(source_url)}" rel="noopener noreferrer" target="_blank">Polymarket</a>.'
            "</p>"
        )
    return (
        f'<section class="card polymarket" id="polymarket"{_i18n_aria("section.polymarket")} '
        f'aria-label="{_e(t(lang, "section.polymarket"))}">'
        '<div class="poly-head">'
        f'<h2{_i18n_attr("section.polymarket")}>{_e(t(lang, "section.polymarket"))}</h2>'
        f"{explain}"
        "</div>"
        '<div class="poly-explain-panel" id="odds-explain" hidden>'
        f'<p{_i18n_attr("poly.explain_body")}>{_e(t(lang, "poly.explain_body"))}</p>'
        "</div>"
        f'<p class="poly-lede"{_i18n_attr("poly.lede")}>{_e(t(lang, "poly.lede"))}</p>'
        f"{body}{status}"
        f'<p class="note"{_i18n_attr("poly.note")}>{_e(t(lang, "poly.note"))}</p>'
        f"{credit}"
        "</section>"
    )


def _gold_last(leg: GoldCycleLeg) -> str:
    if not leg.available or leg.last is None:
        return "N/A"
    if leg.key == "gold":
        digits = 0 if leg.last >= 1000 else 2
        return _money(leg.last, digits)
    if leg.key == "real_yield" and leg.unit == "percent":
        return _pct(leg.last)
    return format_number(leg.last, 2)


def _gold_change(leg: GoldCycleLeg, window: str) -> tuple[str, float | None]:
    value = {"1d": leg.change_1d, "1w": leg.change_1w, "1m": leg.change_1m}[window]
    if not leg.available:
        return "N/A", None
    if leg.key == "real_yield" and leg.unit == "percent":
        return format_signed(value, 1, " bps"), value
    return format_signed(value, 2, "%"), value


def _gold_corr(value: float | None) -> str:
    if value is None:
        return "N/A"
    return f"{value:+.2f}"


def _gold_kpi_card(leg: GoldCycleLeg, lang: Lang) -> str:
    label_key = {
        "gold": "gold.kpi.gold",
        "real_yield": "gold.kpi.real_yield",
        "dxy": "gold.kpi.dxy",
    }[leg.key]
    value = _gold_last(leg) if leg.available else t(lang, "gold.unavailable")
    value_class = "gold-kpi-value" if leg.available else "gold-kpi-value na"
    d1, v1 = _gold_change(leg, "1d")
    w1, vw = _gold_change(leg, "1w")
    m1, vm = _gold_change(leg, "1m")
    date_text = format_date(leg.observation_date) if leg.available else "N/A"
    return (
        f'<article class="gold-kpi" data-gold-leg="{_e(leg.key)}">'
        f'<p class="gold-kpi-label"{_i18n_attr(label_key)}>{_e(t(lang, label_key))}</p>'
        f'<p class="{value_class}">{_e(value)}</p>'
        '<p class="gold-kpi-changes">'
        f'<span{_i18n_attr("th.1d")}>{_e(t(lang, "th.1d"))}</span> {_signed_span(d1, v1)}'
        f' · <span{_i18n_attr("gold.1w")}>{_e(t(lang, "gold.1w"))}</span> {_signed_span(w1, vw)}'
        f' · <span{_i18n_attr("th.1m")}>{_e(t(lang, "th.1m"))}</span> {_signed_span(m1, vm)}'
        "</p>"
        f'<p class="gold-kpi-meta"><span{_i18n_attr("gold.as_of")}>'
        f'{_e(t(lang, "gold.as_of"))}</span> {_e(date_text)}</p>'
        "</article>"
    )


def _gold_cycle_payload(snapshot: GoldCycleSnapshot) -> str:
    points = [
        {
            "d": point.date.isoformat(),
            "g": point.gold,
            "y": point.real_yield,
            "x": point.dxy,
        }
        for point in snapshot.history
        if point.gold is not None
    ]
    payload = {
        "tip": snapshot.real_yield_source == "TIP",
        "points": points,
        "labels": {
            "en": {
                "gold": t("en", "gold.tooltip.gold"),
                "yield": t("en", "gold.tooltip.tip")
                if snapshot.real_yield_source == "TIP"
                else t("en", "gold.tooltip.real_yield"),
                "dxy": t("en", "gold.tooltip.dxy"),
            },
            "zh": {
                "gold": t("zh", "gold.tooltip.gold"),
                "yield": t("zh", "gold.tooltip.tip")
                if snapshot.real_yield_source == "TIP"
                else t("zh", "gold.tooltip.real_yield"),
                "dxy": t("zh", "gold.tooltip.dxy"),
            },
        },
    }
    return json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")


def _gold_cycle_section(brief: MorningBrief, lang: Lang) -> str:
    snapshot = brief.gold_cycle
    takeaway_key = f"gold.takeaway.{snapshot.regime}"
    source_key = (
        f"gold.source.{snapshot.real_yield_source}"
        if snapshot.real_yield_source
        else "gold.source.missing"
    )
    fallback = ""
    if snapshot.real_yield_source == "DGS10-T10YIE":
        fallback = (
            f'<p class="note gold-fallback"{_i18n_attr("gold.fallback.breakeven")}>'
            f"{_e(t(lang, 'gold.fallback.breakeven'))}</p>"
        )
    elif snapshot.real_yield_source == "TIP":
        fallback = (
            f'<p class="note gold-fallback"{_i18n_attr("gold.fallback.tip")}>'
            f"{_e(t(lang, 'gold.fallback.tip'))}</p>"
        )
    note_key = "gold.chart_note.tip" if snapshot.real_yield_source == "TIP" else "gold.chart_note"
    corr_yield_key = "gold.corr.tip" if snapshot.real_yield_source == "TIP" else "gold.corr.yields"
    chart = render_gold_cycle_svg(snapshot, lang)
    payload = _gold_cycle_payload(snapshot)
    kpis = "".join(
        _gold_kpi_card(leg, lang) for leg in (snapshot.gold, snapshot.real_yield, snapshot.dxy)
    )
    return (
        f'<section class="card gold-cycle" id="gold-cycle"{_i18n_aria("section.gold_cycle")} '
        f'aria-label="{_e(t(lang, "section.gold_cycle"))}">'
        f'<h2{_i18n_attr("section.gold_cycle")}>{_e(t(lang, "section.gold_cycle"))}</h2>'
        f'<p class="gold-lede"{_i18n_attr("gold.lede")}>{_e(t(lang, "gold.lede"))}</p>'
        f'<div class="gold-kpi-grid">{kpis}</div>'
        f'<p class="gold-takeaway"{_i18n_attr(takeaway_key)}>{_e(t(lang, takeaway_key))}</p>'
        '<div class="gold-corr-row">'
        f'<p><span{_i18n_attr(corr_yield_key)}>{_e(t(lang, corr_yield_key))}</span> '
        f'<strong>{_e(_gold_corr(snapshot.corr_gold_real_yield))}</strong></p>'
        f'<p><span{_i18n_attr("gold.corr.dxy")}>{_e(t(lang, "gold.corr.dxy"))}</span> '
        f'<strong>{_e(_gold_corr(snapshot.corr_gold_dxy))}</strong></p>'
        "</div>"
        '<div class="chart-panel gold-cycle-panel">'
        f"{chart}"
        '<div class="gold-cycle-tip" hidden></div>'
        f'<script type="application/json" data-gold-cycle-data>{payload}</script>'
        "</div>"
        f'<p class="note"{_i18n_attr(note_key)}>{_e(t(lang, note_key))}</p>'
        f"{fallback}"
        f'<p class="note gold-source"{_i18n_attr(source_key)}>{_e(t(lang, source_key))}</p>'
        '<details class="gold-method">'
        f"<summary{_i18n_attr('gold.method_summary')}>"
        f"{_e(t(lang, 'gold.method_summary'))}</summary>"
        f'<p{_i18n_attr("gold.method")}>{_e(t(lang, "gold.method"))}</p>'
        "</details>"
        "</section>"
    )


def _highlights_section(brief: MorningBrief, lang: Lang) -> str:
    snapshot = highlights_for(brief)
    if not snapshot.items:
        return (
            '<section class="card" id="highlights" hidden>'
            f'<h2{_i18n_attr("section.highlights")}>{_e(t(lang, "section.highlights"))}</h2>'
            '<ul class="highlight-list" data-highlight-list></ul>'
            f'<p class="note"{_i18n_attr("highlights.note")}>{_e(t(lang, "highlights.note"))}</p>'
            "</section>"
        )
    items = "".join(
        f'<li data-highlight-kind="{_e(item.kind)}">{_e(format_highlight_item(item, lang))}</li>'
        for item in snapshot.items
    )
    return (
        '<section class="card" id="highlights">'
        f'<h2{_i18n_attr("section.highlights")}>{_e(t(lang, "section.highlights"))}</h2>'
        f'<ul class="highlight-list" data-highlight-list>{items}</ul>'
        f'<p class="note"{_i18n_attr("highlights.note")}>{_e(t(lang, "highlights.note"))}</p>'
        "</section>"
    )


def _watchlist_controls(lang: Lang) -> str:
    options = []
    for value, key in (
        (PRESET_ALL, "preset.all"),
        (PRESET_TECH, "preset.tech-ai"),
        (PRESET_HEALTHCARE, "preset.healthcare"),
        (PRESET_CYBER, "preset.cybersecurity"),
        (PRESET_CHINA_TECH, "preset.china-tech"),
        (PRESET_COUNTRY_ETFS, "preset.country-etfs"),
    ):
        options.append(
            f'<option value="{_e(value)}"{_i18n_attr(key)}>{_e(t(lang, key))}</option>'
        )
    return (
        '<div class="watchlist-controls">'
        f'<label class="watchlist-field"><span{_i18n_attr("watchlist.preset")}>'
        f'{_e(t(lang, "watchlist.preset"))}</span>'
        f'<select data-preset-select aria-label="{_e(t(lang, "watchlist.preset"))}">'
        f"{''.join(options)}</select></label>"
        '<form class="watchlist-field custom-form" data-custom-form>'
        f'<span id="custom-tickers-label"{_i18n_attr("watchlist.custom")}>'
        f'{_e(t(lang, "watchlist.custom"))}</span>'
        '<div class="custom-entry">'
        '<div class="custom-row">'
        '<input type="text" id="custom-tickers-input" data-custom-input '
        'aria-labelledby="custom-tickers-label" aria-describedby="custom-tickers-privacy" '
        'data-i18n-placeholder="watchlist.placeholder" '
        f'placeholder="{_e(t(lang, "watchlist.placeholder"))}" autocomplete="off" />'
        f'<button type="submit"{_i18n_attr("watchlist.add")}>'
        f'{_e(t(lang, "watchlist.add"))}</button>'
        '<button type="button" class="custom-clear" data-custom-clear disabled'
        f'{_i18n_attr("watchlist.clear")}{_i18n_aria("watchlist.clear_aria")}'
        f' aria-label="{_e(t(lang, "watchlist.clear_aria"))}">'
        f'{_e(t(lang, "watchlist.clear"))}</button>'
        "</div>"
        '<p id="custom-tickers-privacy" class="custom-privacy"'
        f'{_i18n_attr("watchlist.saved_local")}>'
        f'{_e(t(lang, "watchlist.saved_local"))}</p>'
        "</div></form>"
        f'<p class="note" data-custom-status{_i18n_attr("watchlist.note")}>'
        f'{_e(t(lang, "watchlist.note"))}</p>'
        "</div>"
    )


_SECTOR_NOTE_KEYS = {
    SECTOR_CHINA_TECH: "sector.china-tech.note",
    SECTOR_COUNTRY_ETFS: "sector.country-etfs.note",
}


def _tech_section(brief: MorningBrief, lang: Lang) -> str:
    grouped = brief.tech.sectors or group_rows_by_sector(brief.tech.rows)
    tabs = [
        '<button type="button" class="sector-tab active" data-sector-tab="all" '
        f'{_i18n_attr("sector.all")}>{_e(t(lang, "sector.all"))}</button>'
    ]
    panels = []
    for sector in SECTOR_ORDER:
        rows = grouped.get(sector) or []
        key = f"sector.{sector}"
        tabs.append(
            f'<button type="button" class="sector-tab" data-sector-tab="{_e(sector)}"'
            f'{_i18n_attr(key)}>{_e(t(lang, key))}</button>'
        )
        note_key = _SECTOR_NOTE_KEYS.get(sector)
        note = ""
        if note_key:
            note = f'<p class="note"{_i18n_attr(note_key)}>{_e(t(lang, note_key))}</p>'
        panels.append(
            f'<div class="sector-panel" data-sector-panel="{_e(sector)}">'
            f'<h3{_i18n_attr(key)}>{_e(t(lang, key))}</h3>'
            f"{note}"
            f"{_tech_table(rows, lang)}"
            "</div>"
        )
    custom_rows = grouped.get("custom") or []
    custom_hidden = "" if custom_rows else ' hidden="hidden"'
    panels.append(
        f'<div class="sector-panel" data-sector-panel="custom"{custom_hidden}>'
        f'<h3{_i18n_attr("sector.custom")}>{_e(t(lang, "sector.custom"))}</h3>'
        f'<div data-custom-table>{_tech_table(custom_rows, lang)}</div>'
        "</div>"
    )
    return (
        '<section class="card" id="tech" data-export-panel="tech">'
        f'<h2{_i18n_attr("section.tech")}>{_e(t(lang, "section.tech"))}</h2>'
        f"{_export_bar('tech', lang)}"
        f"{_watchlist_controls(lang)}"
        f'<div class="sector-tabs" role="tablist">{"".join(tabs)}</div>'
        f"{''.join(panels)}"
        f'<p class="note"{_i18n_attr("tech.note")}>{_e(t(lang, "tech.note"))}</p>'
        f"{_tech_legend(lang)}"
        f"{_indicator_tip_copy(lang)}"
        "</section>"
    )


def _tech_legend(lang: Lang) -> str:
    return (
        '<details class="tech-legend">'
        f"<summary{_i18n_attr('tech.legend_summary')}>"
        f"{_e(t(lang, 'tech.legend_summary'))}</summary>"
        f'<p{_i18n_attr("tech.legend.macd")}>{_e(t(lang, "tech.legend.macd"))}</p>'
        f'<p{_i18n_attr("tech.legend.rel_vol")}>{_e(t(lang, "tech.legend.rel_vol"))}</p>'
        f'<p{_i18n_attr("tech.legend.vol_price")}>{_e(t(lang, "tech.legend.vol_price"))}</p>'
        "</details>"
    )


def _indicator_tip_copy(lang: Lang) -> str:
    keys = (
        "tip.rel_vol",
        "tip.macd",
        "tip.vol_price",
        "tip.macd.cross_up",
        "tip.macd.cross_down",
        "tip.macd.bull",
        "tip.macd.bear",
        "tip.macd.flat",
        "tip.macd.line",
        "tip.macd.signal",
        "tip.macd.hist",
        "tip.macd.hist_pct",
        "macd.cross_up",
        "macd.cross_down",
        "macd.bull",
        "macd.bear",
        "macd.flat",
    )
    parts = [
        f'<span data-tip-copy="{_e(key)}"{_i18n_attr(key)}>{_e(t(lang, key))}</span>'
        for key in keys
    ]
    return f'<div class="tip-copy" hidden>{"".join(parts)}</div>'


def _price_value(amount: str | None, lang: Lang) -> str:
    shown = format_usd_per_million(amount)
    if shown is None:
        return (
            f'<span class="num na"{_i18n_attr("ai.unavailable")}>'
            f"{_e(t(lang, 'ai.unavailable'))}</span>"
        )
    return f'<span class="num">{_e(shown)}</span>'


def _ai_price_table(rows: list[AiPriceRow], lang: Lang) -> str:
    head = (
        '<div class="ai-head">'
        f'<span{_i18n_attr("th.provider")}>{_e(t(lang, "th.provider"))}</span>'
        f'<span{_i18n_attr("th.model")}>{_e(t(lang, "th.model"))}</span>'
        f'<span{_i18n_attr("th.input_per_m")}>{_e(t(lang, "th.input_per_m"))}</span>'
        f'<span{_i18n_attr("th.output_per_m")}>{_e(t(lang, "th.output_per_m"))}</span>'
        "</div>"
    )
    body = []
    for row in rows:
        body.append(
            '<div class="ai-line"'
            f' data-ai-model="{_e(row.key)}"'
            f' data-ai-group="{_e(row.group)}">'
            f'<span class="ai-provider">{_e(row.provider)}</span>'
            f'<span class="ai-name">{_e(row.name)}</span>'
            '<span class="ai-rate ai-in">'
            f'<span class="ai-rate-label"{_i18n_attr("th.input_per_m")}>'
            f"{_e(t(lang, 'th.input_per_m'))}</span>"
            f"{_price_value(row.input_usd_per_million, lang)}"
            "</span>"
            '<span class="ai-rate ai-out">'
            f'<span class="ai-rate-label"{_i18n_attr("th.output_per_m")}>'
            f"{_e(t(lang, 'th.output_per_m'))}</span>"
            f"{_price_value(row.output_usd_per_million, lang)}"
            "</span>"
            "</div>"
        )
    return f'<div class="ai-grid">{head}{"".join(body)}</div>'


def _ai_prices_section(brief: MorningBrief, lang: Lang) -> str:
    rows = display_rows(brief.ai_prices)
    groups = []
    for group, key in (("closed", "ai.group.closed"), ("open", "ai.group.open")):
        grouped = [row for row in rows if row.group == group]
        groups.append(
            '<div class="ai-group">'
            f'<h3{_i18n_attr(key)}>{_e(t(lang, key))}</h3>'
            f"{_ai_price_table(grouped, lang)}"
            "</div>"
        )
    fetched_at = brief.ai_prices.fetched_at
    fetched = format_fetched_at(fetched_at, brief.timezone)
    if fetched is None or fetched_at is None:
        credit = (
            f'<p class="note ai-source">'
            f'<span{_i18n_attr("ai.source_label")}>{_e(t(lang, "ai.source_label"))}</span>: '
            f'<a href="{_e(OPENROUTER_MODELS_PAGE)}" rel="noopener noreferrer">OpenRouter</a>. '
            f'<span{_i18n_attr("ai.fetch_failed")}>{_e(t(lang, "ai.fetch_failed"))}</span>'
            "</p>"
        )
    else:
        credit = (
            f'<p class="note ai-source">'
            f'<span{_i18n_attr("ai.source_label")}>{_e(t(lang, "ai.source_label"))}</span>: '
            f'<a href="{_e(brief.ai_prices.source_url or OPENROUTER_MODELS_PAGE)}" '
            f'rel="noopener noreferrer">OpenRouter</a>. '
            f'<span{_i18n_attr("ai.fetched")}>{_e(t(lang, "ai.fetched"))}</span> '
            f'<time datetime="{_e(fetched_at.isoformat())}">{_e(fetched)}</time>.'
            "</p>"
        )
    return (
        '<section class="card" id="ai-prices" data-export-panel="ai-prices">'
        f'<h2{_i18n_attr("section.ai_prices")}>{_e(t(lang, "section.ai_prices"))}</h2>'
        f"{_export_bar('ai-prices', lang)}"
        f'<p class="note"{_i18n_attr("ai.rank_note")}>{_e(t(lang, "ai.rank_note"))}</p>'
        f"{''.join(groups)}"
        f"{credit}"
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
  --font: "Segoe UI", "PingFang SC", "Noto Sans SC", "Microsoft YaHei",
          "Helvetica Neue", Arial, sans-serif;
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
.brand-lockup { display: flex; align-items: center; gap: 14px; min-width: 0; }
.brand-copy { min-width: 0; }
.avatar-link {
  flex: 0 0 auto; display: block; border-radius: 18px; line-height: 0;
}
.avatar-link:hover { text-decoration: none; }
.avatar {
  width: 84px; height: 84px; border-radius: 18px; object-fit: cover; display: block;
  background: #0b1220;
  box-shadow: 0 0 0 2px rgba(212, 175, 55, 0.9), 0 8px 22px rgba(0, 0, 0, 0.28);
}
.brand h1 { margin: 0; font-size: 2rem; letter-spacing: -0.03em; }
.byline { margin: 4px 0 0; color: var(--text); font-size: 0.95rem; font-weight: 650; }
.lede { margin: 0 0 12px; color: var(--muted); max-width: 40rem; }
.brand-lockup + .lede { margin-top: 12px; }
.creator-strip { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.yt-icon { flex: 0 0 auto; display: block; }
.channels { display: flex; flex-wrap: wrap; gap: 6px; }
.channels a {
  border: 1px solid var(--line); border-radius: 999px; padding: 3px 10px;
  background: var(--bg-elev); color: var(--muted); font-size: 0.78rem;
}
.channels a:hover { color: var(--text); border-color: var(--accent); text-decoration: none; }
.channels a.channel-lead {
  color: var(--text); border-color: #ef4444;
}
.header-aside {
  display: flex; flex-direction: column; align-items: flex-end; gap: 10px;
}
.lang-switch {
  display: inline-flex; align-items: center; gap: 0;
  border: 1px solid var(--line); border-radius: 999px;
  background: var(--bg-elev); padding: 2px;
}
.lang-switch .lang-btn {
  appearance: none; border: 0; background: transparent; color: var(--muted);
  font: inherit; font-size: 0.78rem; font-weight: 650; letter-spacing: 0.02em;
  padding: 4px 10px; border-radius: 999px; cursor: pointer;
}
.lang-switch .lang-btn:hover { color: var(--text); }
.lang-switch .lang-btn.active,
.lang-switch .lang-btn[aria-pressed="true"] {
  background: var(--card); color: var(--text);
}
.lang-switch .lang-sep { color: var(--line); font-size: 0.75rem; padding: 0 1px; }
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
.export-bar {
  display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px;
  margin: -4px 0 12px; min-width: 0;
}
.export-btn {
  appearance: none; border: 1px solid var(--line); background: var(--bg-elev);
  color: var(--muted); font: inherit; font-size: 0.75rem; font-weight: 650;
  line-height: 1.2; padding: 5px 10px; border-radius: 999px; cursor: pointer;
  white-space: nowrap; max-width: 100%;
}
.export-btn:hover { color: var(--text); border-color: var(--accent); }
.export-btn:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.export-status {
  color: var(--accent); font-size: 0.75rem; font-weight: 650; min-height: 1em;
}
.about-head {
  display: flex; align-items: center; justify-content: space-between;
  gap: 10px 14px; flex-wrap: wrap; margin: 0 0 12px;
}
.about-head h2 { margin: 0; }
.about p { margin: 0; max-width: 46rem; }
.tip-btn {
  display: inline-flex; align-items: center; gap: 7px; flex: 0 0 auto;
  min-height: 36px; border: 1px solid #b8860b; border-radius: 999px;
  padding: 6px 13px 6px 11px; background: #d4a017; color: #fff;
  font-size: 0.84rem; font-weight: 700; line-height: 1.2; white-space: nowrap;
}
.tip-btn:hover { border-color: #9a7209; background: #c4920a; color: #fff; text-decoration: none; }
.tip-btn:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.tip-icon { display: block; flex: 0 0 auto; color: #fff; }
.about-links { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; }
.about-links a {
  border: 1px solid var(--line); border-radius: 999px; padding: 4px 12px;
  background: var(--bg-elev); color: var(--text); font-size: 0.84rem; font-weight: 650;
}
.about-links a:hover { color: var(--text); border-color: var(--accent); text-decoration: none; }
.split { display: grid; grid-template-columns: 1.05fr 1fr; gap: 16px; align-items: start; }
.split > * { min-width: 0; max-width: 100%; }
.chart-panel {
  background: var(--bg-elev); border: 1px solid var(--line);
  border-radius: 14px; padding: 8px; min-width: 0; overflow: hidden;
}
.yield-chart { width: 100%; max-width: 100%; height: auto; display: block; }
.yield-chart .grid { stroke: var(--line); stroke-width: 1; }
.yield-chart .axis, .yield-chart .tenor, .yield-chart .missing {
  fill: var(--muted); font-size: 12px;
}
.yield-chart .curve { stroke: var(--accent); stroke-width: 2.6; }
.yield-chart .curve-1w {
  stroke: var(--muted); stroke-width: 1.8; stroke-dasharray: 6 4;
}
.yield-chart .curve-1m {
  stroke: #94a3b8; stroke-width: 1.6; stroke-dasharray: 2 5; opacity: 0.9;
}
.yield-chart .pt { fill: var(--bg-elev); stroke: var(--accent); stroke-width: 2.5; }
.yield-chart .pt-label { fill: var(--text); font-size: 12px; font-weight: 650; }
.chart-legend {
  display: flex; flex-wrap: wrap; gap: 8px 16px; margin: 8px 4px 2px;
  color: var(--muted); font-size: 0.82rem;
}
.legend-item { display: inline-flex; align-items: center; gap: 7px; }
.legend-item::before {
  content: ""; width: 22px; height: 0; border-top: 2.5px solid var(--accent);
}
.legend-1w::before { border-top: 2px dashed var(--muted); }
.legend-1m::before { border-top: 2px dotted #94a3b8; }
.chart-empty { color: var(--muted); padding: 48px 16px; text-align: center; }
.sparkline { width: 92px; height: 28px; display: block; }
.sparkline polyline { fill: none; stroke-width: 1.8; }
.sparkline.up polyline, .sparkline.up circle { stroke: var(--up); }
.sparkline.down polyline, .sparkline.down circle { stroke: var(--down); }
.sparkline.up circle { fill: var(--up); }
.sparkline.down circle { fill: var(--down); }
.sparkline-wide { width: min(220px, 100%); height: 36px; margin: 8px 0 4px; }
.kpi-spark { margin: 2px 0 6px; min-height: 28px; }
.asset-spark { margin-top: 4px; }
.asset-spark .sparkline { width: 84px; height: 24px; }
.table-wrap { overflow-x: auto; max-width: 100%; -webkit-overflow-scrolling: touch; }
table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
#fx .note, #markets .note {
  white-space: normal; overflow-wrap: anywhere; word-break: break-word;
}
#fx table { min-width: 34rem; }
th, td {
  padding: 8px 10px; border-bottom: 1px solid var(--line);
  text-align: left; white-space: nowrap;
}
th {
  color: var(--muted); font-size: 0.78rem; text-transform: uppercase;
  letter-spacing: 0.05em;
}
td.num, th:nth-child(n+3) { text-align: right; }
#tech th, #tech td { padding-left: 7px; padding-right: 7px; }
.name-tip {
  appearance: none; background: none; border: 0; padding: 0; margin: 0;
  color: inherit; font: inherit; text-align: left; cursor: pointer;
  text-decoration: underline dotted; text-underline-offset: 3px;
  text-decoration-color: var(--muted);
}
.name-tip:hover, .name-tip:focus-visible {
  color: var(--accent); text-decoration-color: var(--accent);
}
.name-tip:focus-visible {
  outline: 2px solid var(--accent); outline-offset: 2px; border-radius: 4px;
}
.company-pop {
  position: fixed; z-index: 80; box-sizing: border-box;
  width: min(520px, calc(100vw - 16px));
  max-height: min(70vh, 520px);
  overflow-x: hidden; overflow-y: auto;
  background-color: var(--card); color: var(--text); opacity: 1;
  border: 1px solid var(--line); border-radius: 14px;
  box-shadow: var(--shadow); padding: 14px 16px 16px;
  white-space: normal; overflow-wrap: anywhere; word-break: break-word;
}
.company-pop[hidden] { display: none; }
.company-pop-head {
  display: flex; justify-content: space-between; gap: 8px; align-items: flex-start;
}
.company-pop-title {
  margin: 0; font-weight: 700; line-height: 1.3;
  min-width: 0; white-space: normal; overflow-wrap: anywhere;
}
.company-pop-close {
  flex: 0 0 auto;
  border: 1px solid var(--line); background-color: var(--card); color: var(--text);
  border-radius: 8px; min-width: 32px; min-height: 32px; cursor: pointer; font: inherit;
}
.company-pop-desc {
  margin: 8px 0 10px; line-height: 1.45;
  white-space: normal; overflow-wrap: anywhere; word-break: break-word;
}
.company-pop-facts {
  display: grid; grid-template-columns: minmax(0, max-content) minmax(0, 1fr);
  gap: 6px 12px; margin: 0; min-width: 0;
}
.company-pop-facts dt {
  margin: 0; color: var(--muted); white-space: normal; overflow-wrap: anywhere;
}
.company-pop-facts dd {
  margin: 0; min-width: 0; text-align: right;
  white-space: normal; overflow-wrap: anywhere; word-break: break-word;
  font-variant-numeric: tabular-nums;
}
.company-pop-note {
  margin: 10px 0 0; line-height: 1.4;
  white-space: normal; overflow-wrap: anywhere; word-break: break-word;
}
#calendar td, #calendar th { white-space: normal; }
#calendar td:nth-child(2) { min-width: 12rem; }
.up { color: var(--up); font-weight: 650; }
.down { color: var(--down); font-weight: 650; }
.flat { color: var(--flat); }
.rel-hot { color: var(--accent); font-weight: 700; }
.ind-tag { margin-left: 0.4em; font-size: 0.78rem; font-weight: 650; }
.col-tip {
  appearance: none; background: none; border: 0; padding: 0; margin: 0;
  color: inherit; font: inherit; letter-spacing: inherit; text-transform: inherit;
  cursor: pointer; text-align: inherit;
  text-decoration: underline dotted; text-underline-offset: 3px;
  text-decoration-color: var(--muted);
}
.col-tip:hover, .col-tip:focus-visible,
td.ind[data-macd-tip]:hover, td.ind[data-macd-tip]:focus-visible {
  color: var(--accent); text-decoration-color: var(--accent);
}
.col-tip:focus-visible, td.ind[data-macd-tip]:focus-visible {
  outline: 2px solid var(--accent); outline-offset: 2px; border-radius: 4px;
}
td.ind[data-macd-tip] {
  cursor: pointer;
  text-decoration: underline dotted; text-underline-offset: 3px;
  text-decoration-color: var(--muted);
}
.indicator-pop {
  position: fixed; z-index: 81; box-sizing: border-box;
  width: min(360px, calc(100vw - 16px));
  max-height: min(50vh, 320px);
  overflow-x: hidden; overflow-y: auto;
  background-color: var(--card); color: var(--text); opacity: 1;
  border: 1px solid var(--line); border-radius: 12px;
  box-shadow: var(--shadow); padding: 10px 12px;
  white-space: pre-line; overflow-wrap: anywhere; word-break: break-word;
  font-size: 0.86rem; line-height: 1.45; text-align: left; text-transform: none;
  letter-spacing: 0; font-weight: 450;
}
.indicator-pop[hidden] { display: none; }
.tech-legend { margin: 10px 0 0; }
.tech-legend summary {
  cursor: pointer; color: var(--accent); font-weight: 650; font-size: 0.9rem;
}
.tech-legend summary:focus-visible {
  outline: 2px solid var(--accent); outline-offset: 2px; border-radius: 4px;
}
.tech-legend p {
  margin: 8px 0 0; color: var(--muted); font-size: 0.88rem; line-height: 1.45;
  overflow-wrap: anywhere;
}
td.vp { font-size: 0.82rem; font-weight: 650; }
.watchlist-controls {
  display: grid; grid-template-columns: minmax(180px, 240px) 1fr; gap: 12px;
  margin: 0 0 14px; align-items: end;
}
.watchlist-field {
  display: flex; flex-direction: column; gap: 6px;
  color: var(--muted); font-size: 0.82rem; min-width: 0;
}
.watchlist-field select, .watchlist-field input {
  font: inherit; color: var(--text); background: var(--bg-elev);
  border: 1px solid var(--line); border-radius: 10px; padding: 7px 10px;
}
.custom-entry {
  display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px; min-width: 0;
}
.custom-row {
  display: flex; flex-wrap: wrap; gap: 8px; align-items: center;
  flex: 1 1 16rem; min-width: 0;
}
.custom-row input { flex: 1 1 8rem; min-width: 0; width: auto; }
.custom-row button {
  appearance: none; border: 1px solid var(--accent); background: var(--card);
  color: var(--text); font: inherit; font-weight: 650; border-radius: 10px;
  padding: 7px 12px; cursor: pointer; white-space: nowrap;
}
.custom-row button.custom-clear {
  border-color: var(--line); background: transparent; color: var(--muted); font-weight: 600;
}
.custom-row button.custom-clear:hover:not(:disabled) {
  color: var(--text); border-color: var(--down);
}
.custom-row button.custom-clear:disabled { opacity: 0.45; cursor: not-allowed; }
.custom-privacy {
  flex: 1 1 14rem; min-width: 0; margin: 0;
  color: var(--muted); font-size: 0.75rem; line-height: 1.35;
}
.custom-row button:focus-visible,
.row-remove:focus-visible {
  outline: 2px solid var(--accent); outline-offset: 2px;
}
.row-remove {
  appearance: none; border: 1px solid var(--line); background: transparent;
  color: var(--muted); font: inherit; font-size: 0.72rem; font-weight: 650;
  line-height: 1.2; border-radius: 999px; padding: 3px 8px; cursor: pointer;
  white-space: nowrap;
}
.row-remove:hover { color: var(--down); border-color: var(--down); }
td.custom-asset { white-space: normal; }
td.custom-asset .row-remove { margin-left: 8px; vertical-align: middle; }
.watchlist-controls .note { grid-column: 1 / -1; margin: 0; }
.highlight-list { margin: 0; padding-left: 18px; }
.highlight-list li { margin: 0 0 6px; }
.news-list { list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; }
.news-item {
  display: grid; grid-template-columns: 2rem minmax(0, 1fr); gap: 10px;
  padding: 10px 0 2px; border-top: 1px solid var(--line);
}
.news-item:first-child { border-top: 0; padding-top: 0; }
.news-rank {
  margin: 0; color: var(--accent); font-weight: 750; font-size: 1.05rem; line-height: 1.3;
}
.news-copy { min-width: 0; }
.news-headline { margin: 0 0 6px; font-size: 1.02rem; line-height: 1.35; }
.news-headline a { color: var(--text); }
.news-headline a:hover { color: var(--accent); }
.news-summary { margin: 0 0 6px; }
.news-meta { margin: 0; color: var(--muted); font-size: 0.86rem; }
.news-open { white-space: nowrap; }
.news-status { color: var(--text); }
.gold-cycle { overflow: hidden; }
.gold-lede { margin: 0 0 12px; color: var(--muted); }
.gold-kpi-grid {
  display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px; margin: 0 0 12px;
}
.gold-kpi {
  background: var(--bg-elev); border: 1px solid var(--line);
  border-radius: 14px; padding: 12px 14px; min-width: 0;
}
.gold-kpi-label {
  margin: 0; color: var(--muted); font-size: 0.78rem; text-transform: uppercase;
  letter-spacing: 0.06em;
}
.gold-kpi-value {
  margin: 6px 0 4px; font-size: 1.35rem; font-weight: 700; letter-spacing: -0.03em;
}
.gold-kpi-value.na { color: var(--muted); font-weight: 500; }
.gold-kpi-changes, .gold-kpi-meta { margin: 0; color: var(--muted); font-size: 0.84rem; }
.gold-kpi-changes { overflow-wrap: anywhere; }
.gold-takeaway {
  margin: 0 0 10px; font-size: 1.02rem; font-weight: 650; line-height: 1.4;
}
.gold-corr-row {
  display: flex; flex-wrap: wrap; gap: 8px 18px; margin: 0 0 12px;
  color: var(--muted); font-size: 0.88rem;
}
.gold-corr-row p { margin: 0; }
.gold-corr-row strong { color: var(--text); font-variant-numeric: tabular-nums; }
.gold-cycle-panel { position: relative; }
.gold-cycle-chart { width: 100%; max-width: 100%; height: auto; display: block; }
.gold-cycle-chart .grid { stroke: var(--line); stroke-width: 1; }
.gold-cycle-chart .axis { fill: var(--muted); font-size: 13px; }
.gold-cycle-chart .gold-line { stroke: #d4a017; stroke-width: 2.6; }
.gold-cycle-chart .yield-line { stroke: var(--accent); stroke-width: 2.2; }
.gold-cycle-chart .dxy-line { stroke: #a78bfa; stroke-width: 2.0; stroke-dasharray: 5 4; }
.gold-cycle-chart .gold-cycle-crosshair {
  stroke: var(--muted); stroke-width: 1; stroke-dasharray: 3 3;
}
.gold-cycle-legend .legend-gold::before { border-top-color: #d4a017; }
.gold-cycle-legend .legend-yield::before { border-top-color: var(--accent); }
.gold-cycle-legend .legend-dxy::before { border-top: 2px dashed #a78bfa; }
.gold-cycle-tip {
  position: static; z-index: 1; display: block; width: 100%;
  margin: 8px 0 0; box-sizing: border-box;
  background: var(--card); color: var(--text); border: 1px solid var(--line);
  border-radius: 10px; padding: 8px 10px; font-size: 0.8rem; line-height: 1.35;
  pointer-events: none;
}
.gold-cycle-tip[hidden] { display: none; }
.gold-cycle-tip strong { display: block; margin-bottom: 4px; }
.gold-method { margin-top: 10px; }
.gold-method summary { cursor: pointer; color: var(--muted); }
.risk { overflow: hidden; }
.risk-head {
  display: flex; align-items: flex-start; justify-content: space-between;
  gap: 10px 14px; flex-wrap: wrap; margin: 0 0 8px;
}
.risk-head h2 { margin: 0; min-width: 0; flex: 1 1 12rem; }
.risk-tone {
  display: inline-flex; align-items: center; justify-content: center;
  flex: 0 0 auto; max-width: 100%;
  border-radius: 999px; padding: 4px 12px;
  font-size: 0.82rem; font-weight: 750; letter-spacing: 0.03em;
  line-height: 1.3; white-space: nowrap;
}
.risk-tone-on { background: #065f46; color: #ecfdf5; }
.risk-tone-neutral { background: #854d0e; color: #fffbeb; }
.risk-tone-off { background: #9f1239; color: #fff1f2; }
.risk-tone-na { background: #475569; color: #f8fafc; }
.risk-lede { margin: 0 0 14px; color: var(--muted); max-width: 46rem; }
.risk-composite {
  display: flex; align-items: baseline; justify-content: space-between;
  gap: 8px 16px; flex-wrap: wrap; margin: 0 0 10px;
}
.risk-composite-label {
  margin: 0; color: var(--muted); font-size: 0.78rem; font-weight: 650;
  text-transform: uppercase; letter-spacing: 0.06em;
}
.risk-composite-score {
  margin: 0; font-size: 1.55rem; font-weight: 750; letter-spacing: -0.03em;
  font-variant-numeric: tabular-nums;
}
.risk-composite-max { color: var(--muted); font-size: 0.95rem; font-weight: 550; }
.risk-gauge { margin: 0; padding: 8px 0 2px; }
.risk-gauge-track {
  position: relative; height: 14px; border-radius: 999px;
  background: linear-gradient(90deg, #e11d48 0%, #f59e0b 50%, #10b981 100%);
}
.risk-gauge-marker {
  position: absolute; top: 50%; width: 18px; height: 18px;
  border-radius: 50%; background: #f8fafc; border: 3px solid #0b1220;
  box-shadow: 0 0 0 1px rgba(248, 250, 252, 0.55);
  transform: translate(-50%, -50%);
}
.risk-scale {
  display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) minmax(0, 1fr);
  gap: 8px; margin: 8px 0 0; color: var(--muted); font-size: 0.78rem; font-weight: 650;
}
.risk-scale span { min-width: 0; overflow-wrap: anywhere; line-height: 1.3; }
.risk-scale span:nth-child(1) { text-align: left; }
.risk-scale span:nth-child(2) { text-align: center; }
.risk-scale span:nth-child(3) { text-align: right; }
.risk-grid {
  display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px; margin: 16px 0 0;
}
.risk-card {
  min-width: 0; background: var(--bg-elev); border: 1px solid var(--line);
  border-radius: 14px; padding: 12px 14px;
}
.risk-card-label {
  margin: 0; color: var(--muted); font-size: 0.78rem; font-weight: 650;
  letter-spacing: 0.04em; overflow-wrap: anywhere;
}
.risk-card-value {
  margin: 6px 0 8px; font-size: 1.35rem; font-weight: 750;
  letter-spacing: -0.03em; font-variant-numeric: tabular-nums;
}
.risk-card-value.na { color: var(--muted); font-weight: 600; }
.risk-card-regime { margin: 0 0 8px; }
.risk-regime {
  display: inline-block; max-width: 100%;
  border-radius: 999px; padding: 2px 8px;
  font-size: 0.75rem; font-weight: 700; letter-spacing: 0.03em;
  line-height: 1.35; overflow-wrap: anywhere;
}
.risk-regime-calm, .risk-regime-greed { background: #065f46; color: #ecfdf5; }
.risk-regime-elevated, .risk-regime-neutral { background: #854d0e; color: #fffbeb; }
.risk-regime-stress, .risk-regime-fear { background: #9f1239; color: #fff1f2; }
.risk-regime-na { background: #475569; color: #f8fafc; }
.risk-card-meta, .risk-card-source {
  margin: 0; color: var(--muted); font-size: 0.8rem; line-height: 1.35;
  overflow-wrap: anywhere;
}
.risk-card-source { margin-top: 2px; }
.risk-partial, .risk-status { margin-top: 12px; }
.risk-method { margin: 14px 0 0; }
.risk-method summary {
  cursor: pointer; color: var(--accent); font-weight: 650; font-size: 0.9rem;
}
.risk-method summary:focus-visible {
  outline: 2px solid var(--accent); outline-offset: 2px; border-radius: 4px;
}
.risk-method p {
  margin: 8px 0 0; color: var(--muted); font-size: 0.88rem; line-height: 1.45;
  overflow-wrap: anywhere;
}
@media (prefers-color-scheme: light) {
  .risk-tone-on, .risk-regime-calm, .risk-regime-greed { background: #047857; }
  .risk-tone-neutral, .risk-regime-elevated, .risk-regime-neutral { background: #a16207; }
  .risk-tone-off, .risk-regime-stress, .risk-regime-fear { background: #be123c; }
  .risk-gauge-marker { background: #122033; border-color: #ffffff; }
}
.sector-tabs { display: flex; flex-wrap: wrap; gap: 6px; margin: 0 0 14px; }
.sector-tab {
  appearance: none; border: 1px solid var(--line); background: var(--bg-elev);
  color: var(--muted); font: inherit; font-size: 0.78rem; font-weight: 650;
  padding: 4px 10px; border-radius: 999px; cursor: pointer;
}
.sector-tab:hover { color: var(--text); border-color: var(--accent); }
.sector-tab.active { color: var(--text); border-color: var(--accent); background: var(--card); }
.sector-panel { margin-bottom: 14px; }
.sector-panel h3 { margin: 0 0 8px; font-size: 0.98rem; color: var(--muted); }
#ai-prices h3 { margin: 14px 0 8px; font-size: 0.98rem; color: var(--muted); }
#ai-prices .ai-group + .ai-group { margin-top: 8px; }
.ai-head, .ai-line {
  display: grid;
  grid-template-columns: minmax(6.5rem, 0.8fr) minmax(0, 1.5fr) 6.2rem 6.2rem;
  column-gap: 12px; align-items: baseline;
  border-bottom: 1px solid var(--line); padding: 8px 0;
}
.ai-head {
  color: var(--muted); font-size: 0.78rem; font-weight: 650;
  text-transform: uppercase; letter-spacing: 0.05em;
}
.ai-head span:nth-child(n+3), .ai-rate { text-align: right; }
.ai-rate-label { display: none; }
.num { font-variant-numeric: tabular-nums; }
.num.na { color: var(--muted); font-weight: 500; }
@media (max-width: 560px) {
  #ai-prices .ai-head { display: none; }
  #ai-prices .ai-line {
    grid-template-columns: minmax(0, 1fr) auto auto;
    column-gap: 10px; row-gap: 2px; align-items: center;
  }
  #ai-prices .ai-provider {
    grid-column: 1; grid-row: 1; color: var(--muted); font-size: 0.78rem;
  }
  #ai-prices .ai-name { grid-column: 1; grid-row: 2; min-width: 0; }
  #ai-prices .ai-in { grid-column: 2; grid-row: 1 / span 2; }
  #ai-prices .ai-out { grid-column: 3; grid-row: 1 / span 2; }
  #ai-prices .ai-rate-label {
    display: block; color: var(--muted); font-size: 0.68rem; font-weight: 650;
    text-transform: uppercase; letter-spacing: 0.04em;
  }
}
.polymarket { overflow: hidden; }
.poly-head {
  display: flex; align-items: flex-start; justify-content: space-between;
  gap: 10px 14px; flex-wrap: wrap; margin: 0 0 8px;
}
.poly-head h2 { margin: 0; min-width: 0; flex: 1 1 12rem; }
.poly-explain {
  appearance: none; flex: 0 0 auto; max-width: 100%;
  border: 1px solid var(--line); background: var(--bg-elev); color: var(--accent);
  font: inherit; font-size: 0.78rem; font-weight: 650; line-height: 1.3;
  border-radius: 999px; padding: 4px 10px; cursor: pointer;
  white-space: normal; text-align: left;
}
.poly-explain:hover, .poly-explain:focus-visible {
  border-color: var(--accent); color: var(--text);
}
.poly-explain:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.poly-explain-panel {
  margin: 0 0 12px; padding: 10px 12px;
  border: 1px solid var(--line); border-radius: 12px;
  background: var(--bg-elev); color: var(--text);
  font-size: 0.86rem; line-height: 1.45;
  overflow-wrap: anywhere;
}
.poly-explain-panel[hidden] { display: none; }
.poly-explain-panel p { margin: 0; }
.poly-lede { margin: 0 0 14px; color: var(--muted); max-width: 46rem; }
.poly-grid { display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; }
.poly-card {
  background: var(--bg-elev); border: 1px solid var(--line); border-radius: 14px;
  padding: 12px 14px; min-width: 0;
}
.poly-card-head {
  display: flex; align-items: flex-start; justify-content: space-between;
  gap: 8px 12px; flex-wrap: wrap;
}
.poly-title {
  margin: 0; font-size: 1.02rem; line-height: 1.35; min-width: 0; flex: 1 1 12rem;
  overflow-wrap: anywhere;
}
.poly-title a { color: var(--text); }
.poly-title a:hover { color: var(--accent); }
.poly-cat {
  flex: 0 0 auto; border: 1px solid var(--line); border-radius: 999px;
  padding: 2px 8px; color: var(--muted); font-size: 0.72rem; font-weight: 700;
  letter-spacing: 0.04em; text-transform: uppercase; white-space: nowrap;
}
.poly-meta { margin: 6px 0 10px; color: var(--muted); font-size: 0.84rem; overflow-wrap: anywhere; }
.poly-outcomes { display: grid; gap: 8px; }
.poly-outcome { min-width: 0; }
.poly-outcome-row {
  display: grid; grid-template-columns: minmax(0, 1fr) auto auto;
  gap: 6px 10px; align-items: baseline;
}
.poly-outcome-label { min-width: 0; overflow-wrap: anywhere; }
.poly-outcome-pct {
  font-variant-numeric: tabular-nums; font-weight: 700; white-space: nowrap;
}
.poly-change {
  font-variant-numeric: tabular-nums; font-size: 0.78rem; white-space: nowrap;
}
.poly-bar {
  margin-top: 4px; height: 8px; border-radius: 999px; background: var(--line);
  overflow: hidden;
}
.poly-bar-fill {
  display: block; height: 100%; border-radius: 999px; background: var(--accent);
  max-width: 100%;
}
.poly-open { margin: 10px 0 0; font-size: 0.84rem; }
.poly-status { color: var(--text); }
.sector-panel[hidden] { display: none; }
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
  .risk-grid { grid-template-columns: 1fr; }
  .gold-kpi-grid { grid-template-columns: 1fr; }
}
@media (max-width: 560px) {
  .gold-cycle-chart .axis { font-size: 22px; }
  .company-pop { width: calc(100vw - 16px); max-height: min(60vh, 420px); }
  .indicator-pop { width: calc(100vw - 16px); max-height: min(50vh, 280px); }
  .poly-outcome-row { grid-template-columns: minmax(0, 1fr) auto; }
  .poly-change { grid-column: 1 / -1; }
  .poly-cat { white-space: normal; }
  .wrap { padding: 20px 12px 36px; }
  .kpi-grid, .delta-grid, .risk-grid { grid-template-columns: 1fr; }
  .sparkline { width: 76px; height: 24px; }
  .brand h1 { font-size: 1.6rem; }
  .risk-tone { white-space: normal; }
  .risk-scale { font-size: 0.72rem; }
  .avatar { width: 64px; height: 64px; }
  .card { padding: 14px; }
  .header-aside { align-items: stretch; width: 100%; }
  .lang-switch { align-self: flex-end; }
  .about-head { align-items: flex-start; }
  .watchlist-controls { grid-template-columns: 1fr; }
  .export-bar { margin-top: 0; }
  .custom-row, .custom-privacy { flex-basis: 100%; }
  .custom-row input { flex-basis: 100%; }
  td.custom-asset { max-width: 8.5rem; }
  td.custom-asset .row-remove { display: block; margin: 4px 0 0; }
}
""".strip()


def _i18n_script(default_lang: Lang) -> str:
    payload = {
        "defaultLang": default_lang,
        "storageKey": STORAGE_KEY,
        "htmlLang": {"en": "en", "zh": "zh-CN"},
        "strings": STRINGS,
    }
    encoded = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    return f"""
(function () {{
  var cfg = {encoded};
  function normalize(value) {{
    if (!value) return null;
    var token = String(value).trim().toLowerCase().replace(/_/g, "-");
    if (token === "zh" || token === "zh-cn" || token === "zh-hans" || token === "cn") return "zh";
    if (token === "en" || token === "en-us" || token === "en-gb") return "en";
    return null;
  }}
  function queryLang() {{
    try {{
      return normalize(new URLSearchParams(window.location.search).get("lang"));
    }} catch (err) {{
      return null;
    }}
  }}
  function storedLang() {{
    try {{
      return normalize(window.localStorage.getItem(cfg.storageKey));
    }} catch (err) {{
      return null;
    }}
  }}
  function detect() {{
    return queryLang() || storedLang() || cfg.defaultLang || "en";
  }}
  function apply(lang) {{
    var dict = cfg.strings[lang] || cfg.strings.en;
    document.documentElement.lang = cfg.htmlLang[lang] || "en";
    if (dict.title) document.title = dict.title;
    var meta = document.querySelector('meta[name="description"]');
    if (meta && dict.description) meta.setAttribute("content", dict.description);
    var nodes = document.querySelectorAll("[data-i18n]");
    for (var i = 0; i < nodes.length; i++) {{
      var key = nodes[i].getAttribute("data-i18n");
      if (key && dict[key] != null) {{
        var text = dict[key];
        var src = nodes[i].getAttribute("data-i18n-source");
        if (src) text = text.split("{{source}}").join(src);
        nodes[i].textContent = text;
      }}
    }}
    var ariaNodes = document.querySelectorAll("[data-i18n-aria]");
    for (var j = 0; j < ariaNodes.length; j++) {{
      var ariaKey = ariaNodes[j].getAttribute("data-i18n-aria");
      if (ariaKey && dict[ariaKey] != null) ariaNodes[j].setAttribute("aria-label", dict[ariaKey]);
    }}
    var placeholderNodes = document.querySelectorAll("[data-i18n-placeholder]");
    for (var ph = 0; ph < placeholderNodes.length; ph++) {{
      var phKey = placeholderNodes[ph].getAttribute("data-i18n-placeholder");
      if (phKey && dict[phKey] != null) {{
        placeholderNodes[ph].setAttribute("placeholder", dict[phKey]);
      }}
    }}
    var buttons = document.querySelectorAll(".lang-switch [data-lang]");
    for (var k = 0; k < buttons.length; k++) {{
      var active = buttons[k].getAttribute("data-lang") === lang;
      buttons[k].setAttribute("aria-pressed", active ? "true" : "false");
      if (active) buttons[k].classList.add("active");
      else buttons[k].classList.remove("active");
    }}
    var navs = document.querySelectorAll("[data-channel-nav]");
    for (var n = 0; n < navs.length; n++) {{
      var nav = navs[n];
      var en = nav.querySelector('[data-channel="en"]');
      var zh = nav.querySelector('[data-channel="zh"]');
      if (!en || !zh) continue;
      var others = [];
      var links = nav.querySelectorAll("a");
      for (var p = 0; p < links.length; p++) {{
        if (!links[p].getAttribute("data-channel")) others.push(links[p]);
      }}
      while (nav.firstChild) nav.removeChild(nav.firstChild);
      if (lang === "zh") {{
        nav.appendChild(zh);
        nav.appendChild(en);
        zh.classList.add("channel-lead");
        en.classList.remove("channel-lead");
      }} else {{
        nav.appendChild(en);
        nav.appendChild(zh);
        en.classList.add("channel-lead");
        zh.classList.remove("channel-lead");
      }}
      for (var q = 0; q < others.length; q++) nav.appendChild(others[q]);
    }}
  }}
  function persist(lang) {{
    try {{ window.localStorage.setItem(cfg.storageKey, lang); }} catch (err) {{}}
    try {{
      var url = new URL(window.location.href);
      url.searchParams.set("lang", lang);
      var next = url.pathname + url.search + url.hash;
      history.replaceState(null, "", next);
    }} catch (err) {{}}
  }}
  function setLang(lang, save) {{
    lang = normalize(lang) || cfg.defaultLang || "en";
    apply(lang);
    if (save) persist(lang);
  }}
  function setSector(sector) {{
    var tabs = document.querySelectorAll("[data-sector-tab]");
    for (var i = 0; i < tabs.length; i++) {{
      var active = tabs[i].getAttribute("data-sector-tab") === sector;
      if (active) tabs[i].classList.add("active");
      else tabs[i].classList.remove("active");
    }}
    var panels = document.querySelectorAll("[data-sector-panel]");
    for (var j = 0; j < panels.length; j++) {{
      var show = sector === "all" || panels[j].getAttribute("data-sector-panel") === sector;
      if (show) panels[j].removeAttribute("hidden");
      else panels[j].setAttribute("hidden", "hidden");
    }}
  }}
  var buttons = document.querySelectorAll(".lang-switch [data-lang]");
  for (var n = 0; n < buttons.length; n++) {{
    buttons[n].addEventListener("click", function (event) {{
      setLang(event.currentTarget.getAttribute("data-lang"), true);
    }});
  }}
  var sectorTabs = document.querySelectorAll("[data-sector-tab]");
  for (var s = 0; s < sectorTabs.length; s++) {{
    sectorTabs[s].addEventListener("click", function (event) {{
      setSector(event.currentTarget.getAttribute("data-sector-tab"));
    }});
  }}
  setSector("all");
  setLang(detect(), false);
  var oddsTrigger = document.querySelector("[data-poly-explain]");
  var oddsPanel = document.getElementById("odds-explain");
  if (oddsTrigger && oddsPanel) {{
    var oddsPinned = false;
    function showOdds() {{
      oddsPanel.hidden = false;
      oddsTrigger.setAttribute("aria-expanded", "true");
    }}
    function hideOdds() {{
      if (oddsPinned) return;
      oddsPanel.hidden = true;
      oddsTrigger.setAttribute("aria-expanded", "false");
    }}
    oddsTrigger.addEventListener("mouseenter", showOdds);
    oddsTrigger.addEventListener("focus", showOdds);
    oddsTrigger.addEventListener("click", function (event) {{
      event.preventDefault();
      oddsPinned = !oddsPinned;
      if (oddsPinned) showOdds();
      else {{
        oddsPanel.hidden = true;
        oddsTrigger.setAttribute("aria-expanded", "false");
      }}
    }});
    oddsTrigger.addEventListener("mouseleave", hideOdds);
    oddsTrigger.addEventListener("blur", hideOdds);
  }}
}})();
""".strip()


def _gold_cycle_script() -> str:
    return """
(function () {
  var panel = document.querySelector("#gold-cycle .gold-cycle-panel");
  if (!panel) return;
  var svg = panel.querySelector("svg.gold-cycle-chart");
  var tip = panel.querySelector(".gold-cycle-tip");
  var dataNode = panel.querySelector("[data-gold-cycle-data]");
  if (!svg || !tip || !dataNode) return;
  var payload;
  try {
    payload = JSON.parse(dataNode.textContent || "{}");
  } catch (err) {
    return;
  }
  var points = payload.points || [];
  if (points.length < 2) return;
  var cross = svg.querySelector(".gold-cycle-crosshair");
  var view = svg.viewBox && svg.viewBox.baseVal ? svg.viewBox.baseVal : { width: 720, height: 308 };
  var left = 64;
  var right = 18;
  var top = 20;
  var bottom = 44;
  var plotW = view.width - left - right;
  var plotH = view.height - top - bottom;

  function lang() {
    var token = (document.documentElement.lang || "en").toLowerCase();
    return token.indexOf("zh") === 0 ? "zh" : "en";
  }
  function labels() {
    var pack = payload.labels || {};
    return pack[lang()] || pack.en || { gold: "Gold", yield: "Real yield", dxy: "DXY" };
  }
  function fmt(value, digits, suffix) {
    if (value == null || value === "") return "N/A";
    var num = Number(value);
    if (!isFinite(num)) return "N/A";
    return num.toFixed(digits) + (suffix || "");
  }
  function hide() {
    tip.setAttribute("hidden", "hidden");
    if (cross) cross.setAttribute("hidden", "hidden");
  }
  function show(index, clientX) {
    var point = points[index];
    if (!point) return;
    var copy = labels();
    var yieldText = payload.tip ? fmt(point.y, 2, "") : fmt(point.y, 2, "%");
    tip.innerHTML = "<strong>" + point.d + "</strong>"
      + copy.gold + ": " + fmt(point.g, 2, "") + "<br>"
      + copy.yield + ": " + yieldText + "<br>"
      + copy.dxy + ": " + fmt(point.x, 2, "");
    tip.removeAttribute("hidden");
    if (cross) {
      var svgBox = svg.getBoundingClientRect();
      var ratio = svgBox.width ? view.width / svgBox.width : 1;
      var localX = (clientX - svgBox.left) * ratio;
      if (localX < left) localX = left;
      if (localX > left + plotW) localX = left + plotW;
      cross.setAttribute("x1", localX.toFixed(1));
      cross.setAttribute("x2", localX.toFixed(1));
      cross.setAttribute("y1", String(top));
      cross.setAttribute("y2", String(top + plotH));
      cross.removeAttribute("hidden");
    }
  }
  function indexFromEvent(event) {
    var svgBox = svg.getBoundingClientRect();
    if (!svgBox.width) return 0;
    var ratio = view.width / svgBox.width;
    var localX = (event.clientX - svgBox.left) * ratio;
    var t = (localX - left) / plotW;
    if (t < 0) t = 0;
    if (t > 1) t = 1;
    return Math.round(t * (points.length - 1));
  }
  function onMove(event) {
    show(indexFromEvent(event), event.clientX);
  }
  svg.addEventListener("mousemove", onMove);
  svg.addEventListener("mouseleave", hide);
  svg.addEventListener("click", onMove);
  svg.addEventListener("touchstart", function (event) {
    if (!event.touches || !event.touches[0]) return;
    var touch = event.touches[0];
    show(indexFromEvent(touch), touch.clientX);
  }, { passive: true });
})();
""".strip()


def _watchlist_script(brief: MorningBrief) -> str:
    baked_rows = [
        {
            "symbol": row.symbol,
            "label": row.label,
            "sector": row.sector,
            "change_1d_pct": row.change_1d_pct,
            "rel_volume": row.rel_volume,
            "price": row.price,
        }
        for row in brief.tech.rows
    ]
    payload = {
        "yahooChartUrl": YAHOO_CHART_URL,
        "presetKey": PRESET_STORAGE_KEY,
        "tickersKey": TICKERS_STORAGE_KEY,
        "maxCustom": MAX_CUSTOM_TICKERS,
        "relHot": REL_VOLUME_HOT,
        "bakedRows": baked_rows,
        "profiles": dashboard_profile_map(brief.tech.profiles),
        "macroHighlights": [
            item.model_dump(mode="json")
            for item in highlights_for(brief).items
            if item.kind in {"yield", "liquidity", "dxy"}
        ],
    }
    encoded = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    script = Path(__file__).with_name("dashboard_watchlist.js").read_text(encoding="utf-8")
    return script.replace("__MACRO_PULSE_WATCHLIST_CFG__", encoded).strip()


def _export_script(brief: MorningBrief) -> str:
    encoded = json.dumps(export_payload(brief), ensure_ascii=False).replace("<", "\\u003c")
    script = Path(__file__).with_name("dashboard_export.js").read_text(encoding="utf-8")
    return script.replace("__MACRO_PULSE_EXPORT_CFG__", encoded).strip()


def render_brief_html(brief: MorningBrief, lang: str = DEFAULT_LANG) -> str:
    resolved = normalize_lang(lang)
    stamp = brief.generated_at.strftime("%Y-%m-%d %H:%M %Z")
    warnings = brief.all_warnings()
    return f"""<!DOCTYPE html>
<html lang="{html_lang_attr(resolved)}">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  {FAVICON_LINKS}
  <title>{_e(t(resolved, "title"))}</title>
  <meta name="description"
        content="{_e(t(resolved, "description"))}" />
  <style>{_CSS}</style>
</head>
<body>
  <div class="wrap">
    <header class="hero">
      <div class="brand">
        <div class="brand-lockup">
          {_avatar_link(resolved)}
          <div class="brand-copy">
            <p class="eyebrow">MACROMEINA</p>
            <h1>Macro Pulse</h1>
            <p class="byline"{_i18n_attr("byline")}>{_e(t(resolved, "byline"))}</p>
          </div>
        </div>
        <p class="lede"{_i18n_attr("lede")}>{_e(t(resolved, "lede"))}</p>
        {_channel_pills(resolved)}
      </div>
      <div class="header-aside">
        {_lang_switch(resolved)}
        <div class="stamp">
          <div class="label"{_i18n_attr("last_updated")}>{_e(t(resolved, "last_updated"))}</div>
          <div class="value">{_e(stamp)}</div>
          <div class="meta">{_e(brief.timezone)} <span{_i18n_attr("et_suffix")}>{
            _e(t(resolved, "et_suffix"))
          }</span></div>
        </div>
      </div>
    </header>
    {_about_section(resolved)}
    {_warnings_html(warnings, resolved)}
    {_news_section(brief, resolved)}
    {_kpi_strip(brief, resolved)}
    {_risk_section(brief, resolved)}
    {_gold_cycle_section(brief, resolved)}
    {_polymarket_section(brief, resolved)}
    {_highlights_section(brief, resolved)}
    {_yields_section(brief, resolved)}
    {_liquidity_section(brief, resolved)}
    {_markets_section(brief, resolved)}
    {_fx_section(brief, resolved)}
    {_tech_section(brief, resolved)}
    {_ai_prices_section(brief, resolved)}
    {_calendar_section(brief, resolved)}
    <footer>
      <div{_i18n_attr("footer")}>{_e(t(resolved, "footer"))}</div>
      {_channel_pills(resolved)}
    </footer>
  </div>
  <div id="company-popover" class="company-pop" role="dialog" aria-modal="false" hidden
       aria-labelledby="company-popover-title">
    <div class="company-pop-head">
      <p id="company-popover-title" class="company-pop-title"></p>
      <button type="button" class="company-pop-close" data-pop-close
              {_i18n_aria("profile.close")}
              aria-label="{_e(t(resolved, "profile.close"))}">×</button>
    </div>
    <p class="company-pop-desc" data-pop-desc></p>
    <dl class="company-pop-facts" data-pop-facts></dl>
    <p class="company-pop-note note" data-pop-note></p>
  </div>
  <div id="indicator-popover" class="indicator-pop" role="dialog" aria-modal="false" hidden
       aria-live="polite">
    <p class="indicator-pop-body" data-indicator-body></p>
  </div>
  <script>{_i18n_script(resolved)}</script>
  <script>{_gold_cycle_script()}</script>
  <script>{_watchlist_script(brief)}</script>
  <script>{_export_script(brief)}</script>
</body>
</html>
"""
