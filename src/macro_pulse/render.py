"""Render snapshots as Rich tables, Markdown, JSON, or HTML."""

from __future__ import annotations

import json
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from macro_pulse.ai_prices import (
    display_rows,
    format_fetched_at,
    format_usd_per_million,
)
from macro_pulse.calc import (
    format_date,
    format_fx_price,
    format_listing_price,
    format_macd,
    format_number,
    format_rel_volume,
    format_signed,
    format_volume,
)
from macro_pulse.constants import REL_VOLUME_HOT, SECTOR_DISPLAY_ORDER
from macro_pulse.highlights import highlights_for
from macro_pulse.i18n import (
    DEFAULT_LANG,
    STRINGS,
    Lang,
    calendar_event_label,
    format_warning,
    normalize_lang,
    t,
    translate_component,
    translate_market,
    translate_status,
    translate_tech,
)
from macro_pulse.indicators import macd_tone
from macro_pulse.models import (
    AiPriceRow,
    AiPricesSnapshot,
    CalendarEvent,
    CalendarSnapshot,
    FxSnapshot,
    GoldCycleLeg,
    GoldCycleSnapshot,
    HighlightItem,
    LiquiditySnapshot,
    MarketsSnapshot,
    MorningBrief,
    OutputFormat,
    PolymarketSnapshot,
    RiskThermometerSnapshot,
    TechSnapshot,
    WarningItem,
    YieldCurveSnapshot,
    dump_jsonable,
)
from macro_pulse.polymarket import (
    format_change_pp,
    format_probability,
    format_usd_volume,
    outcome_i18n_key,
)
from macro_pulse.tech import group_rows_by_sector


def _warnings_markdown(warnings: list[WarningItem], lang: Lang = DEFAULT_LANG) -> str:
    if not warnings:
        return ""
    lines = ["", f"## {t(lang, 'md.warnings')}", ""]
    for item in warnings:
        lines.append(f"- **{item.source}**: {format_warning(lang, item)}")
    return "\n".join(lines) + "\n"


def render_yields_markdown(snapshot: YieldCurveSnapshot, lang: str = DEFAULT_LANG) -> str:
    resolved = normalize_lang(lang)
    status = translate_status(resolved, snapshot.curve_status)
    lines = [
        f"## {t(resolved, 'md.yields')}",
        "",
        f"- {t(resolved, 'md.curve_status')}: **{status}**",
        f"- 10Y-2Y: {format_number(snapshot.spread_10y2y, 2, '%')}",
        f"- 10Y-3M: {format_number(snapshot.spread_10y3m, 2, '%')}",
        "",
        (
            f"| {t(resolved, 'md.th.tenor')} | {t(resolved, 'md.th.yield')} | "
            f"{t(resolved, 'md.th.date')} | {t(resolved, 'md.th.1d_bps')} | "
            f"{t(resolved, 'md.th.5d_bps')} |"
        ),
        "| --- | ---: | --- | ---: | ---: |",
    ]
    for row in snapshot.rows:
        lines.append(
            "| {label} | {value} | {date} | {d1} | {d5} |".format(
                label=row.label,
                value=format_number(row.value, 2, "%"),
                date=format_date(row.observation_date),
                d1=format_signed(row.change_1d_bps, 1),
                d5=format_signed(row.change_5d_bps, 1),
            )
        )
    lines.append("")
    lines.append(f"_{t(resolved, 'md.curve_note')}_")
    return "\n".join(lines) + "\n" + _warnings_markdown(snapshot.warnings, resolved)


def render_liquidity_markdown(snapshot: LiquiditySnapshot, lang: str = DEFAULT_LANG) -> str:
    resolved = normalize_lang(lang)
    alignment = (
        t(resolved, "alignment_note")
        if snapshot.alignment_note
        == "Each component uses its latest available observation; dates may differ by a few days."
        else snapshot.alignment_note
    )
    lines = [
        f"## {t(resolved, 'md.liquidity')}",
        "",
        f"- {t(resolved, 'md.formula')}: `{snapshot.formula}`",
        f"- {t(resolved, 'md.net_liquidity')}: "
        f"**{format_number(snapshot.net_liquidity_trillions, 3, ' T USD')}**"
        f" ({format_number(snapshot.net_liquidity_billions, 1, ' B USD')})",
        f"- {t(resolved, 'md.alignment')}: {alignment}",
        "",
        (
            f"| {t(resolved, 'md.th.component')} | {t(resolved, 'md.th.series')} | "
            f"{t(resolved, 'md.th.native')} | {t(resolved, 'md.th.normalized')} | "
            f"{t(resolved, 'md.th.date')} |"
        ),
        "| --- | --- | ---: | ---: | --- |",
    ]
    for item in snapshot.components:
        if item.native_unit == "percent":
            native = format_number(item.native_value, 2, "%")
            normalized = format_number(item.value_percent, 2, "%")
        elif item.native_unit == "millions_usd":
            native = format_number(item.native_value, 0, " M USD")
            normalized = format_number(item.value_billions, 1, " B USD")
        else:
            native = format_number(item.native_value, 3, " B USD")
            normalized = format_number(item.value_billions, 3, " B USD")
        stamp = format_date(item.observation_date)
        label = translate_component(resolved, item.series_id, item.label)
        lines.append(
            f"| {label} | `{item.series_id}` | {native} | {normalized} | {stamp} |"
        )

    lines.extend(
        [
            "",
            (
                f"| {t(resolved, 'md.th.window')} | {t(resolved, 'md.th.prior_date')} | "
                f"{t(resolved, 'md.th.prior_net')} | {t(resolved, 'md.th.change')} | "
                f"{t(resolved, 'md.th.change_pct')} |"
            ),
            "| --- | --- | ---: | ---: | ---: |",
        ]
    )
    for delta in snapshot.deltas:
        lines.append(
            "| {window} | {date} | {prior} | {chg} | {pct} |".format(
                window=delta.window,
                date=format_date(delta.as_of),
                prior=format_number(delta.net_liquidity_billions, 1, " B USD"),
                chg=format_signed(delta.change_billions, 1, " B USD"),
                pct=format_signed(delta.change_percent, 2, "%"),
            )
        )
    lines.append("")
    lines.append(f"_{t(resolved, 'md.conversion_note')}_")
    return "\n".join(lines) + "\n" + _warnings_markdown(snapshot.warnings, resolved)


def render_markets_markdown(snapshot: MarketsSnapshot, lang: str = DEFAULT_LANG) -> str:
    resolved = normalize_lang(lang)
    lines = [
        f"## {t(resolved, 'md.markets')}",
        "",
        (
            f"| {t(resolved, 'md.th.asset')} | {t(resolved, 'md.th.symbol')} | "
            f"{t(resolved, 'md.th.last')} | {t(resolved, 'th.1d')} | {t(resolved, 'th.5d')} | "
            f"{t(resolved, 'th.1m')} | {t(resolved, 'th.ytd')} |"
        ),
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in snapshot.rows:
        lines.append(
            "| {label} | `{symbol}` | {price} | {d1} | {d5} | {m1} | {ytd} |".format(
                label=translate_market(resolved, row.label),
                symbol=row.symbol,
                price=format_number(row.price, 2),
                d1=format_signed(row.change_1d_pct, 2, "%"),
                d5=format_signed(row.change_5d_pct, 2, "%"),
                m1=format_signed(row.change_1m_pct, 2, "%"),
                ytd=format_signed(row.change_ytd_pct, 2, "%"),
            )
        )
    return "\n".join(lines) + "\n" + _warnings_markdown(snapshot.warnings, resolved)


def render_fx_markdown(snapshot: FxSnapshot, lang: str = DEFAULT_LANG) -> str:
    resolved = normalize_lang(lang)
    lines = [
        f"## {t(resolved, 'md.fx')}",
        "",
        (
            f"| {t(resolved, 'md.th.pair')} | {t(resolved, 'md.th.symbol')} | "
            f"{t(resolved, 'md.th.last')} | {t(resolved, 'th.1d')} | {t(resolved, 'th.5d')} | "
            f"{t(resolved, 'th.1m')} | {t(resolved, 'th.ytd')} |"
        ),
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    if snapshot.rows:
        for row in snapshot.rows:
            lines.append(
                "| {label} | `{symbol}` | {price} | {d1} | {d5} | {m1} | {ytd} |".format(
                    label=row.label,
                    symbol=row.symbol,
                    price=format_fx_price(row.price, row.label),
                    d1=format_signed(row.change_1d_pct, 2, "%"),
                    d5=format_signed(row.change_5d_pct, 2, "%"),
                    m1=format_signed(row.change_1m_pct, 2, "%"),
                    ytd=format_signed(row.change_ytd_pct, 2, "%"),
                )
            )
    else:
        lines.append(f"| {t(resolved, 'fx.unavailable')} |  |  |  |  |  |  |")
    lines.append("")
    lines.append(f"_{t(resolved, 'md.fx_note')}_")
    if snapshot.cny_fallback_used:
        lines.append("")
        lines.append(f"_{t(resolved, 'fx.fallback_note')}_")
    return "\n".join(lines) + "\n" + _warnings_markdown(snapshot.warnings, resolved)


def _macd_label(row, lang: Lang) -> str:
    if row.macd_histogram is None or row.macd_state is None:
        return "N/A"
    return f"{format_macd(row.macd_histogram)} {t(lang, f'macd.{row.macd_state}')}"


def _volume_price_label(row, lang: Lang) -> str:
    if not row.volume_price:
        return "N/A"
    return t(lang, f"vp.{row.volume_price}")


def _tech_markdown_table(rows: list, lang: Lang) -> list[str]:
    lines = [
        (
            f"| {t(lang, 'md.th.asset')} | {t(lang, 'md.th.symbol')} | "
            f"{t(lang, 'md.th.last')} | {t(lang, 'th.1d')} | {t(lang, 'th.5d')} | "
            f"{t(lang, 'th.1m')} | {t(lang, 'th.ytd')} | "
            f"{t(lang, 'md.th.volume')} | {t(lang, 'md.th.rel_vol')} | "
            f"{t(lang, 'th.macd')} | {t(lang, 'th.vol_price')} |"
        ),
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in rows:
        rel = format_rel_volume(row.rel_volume)
        if row.rel_volume is not None and row.rel_volume >= REL_VOLUME_HOT:
            rel = f"**{rel}**"
        lines.append(
            (
                "| {label} | `{symbol}` | {price} | {d1} | {d5} | {m1} | "
                "{ytd} | {vol} | {rel} | {macd} | {vol_price} |"
            ).format(
                label=translate_tech(lang, row.label),
                symbol=row.symbol,
                price=format_listing_price(row.price, row.currency, row.symbol),
                d1=format_signed(row.change_1d_pct, 2, "%"),
                d5=format_signed(row.change_5d_pct, 2, "%"),
                m1=format_signed(row.change_1m_pct, 2, "%"),
                ytd=format_signed(row.change_ytd_pct, 2, "%"),
                vol=format_volume(row.volume),
                rel=rel,
                macd=_macd_label(row, lang),
                vol_price=_volume_price_label(row, lang),
            )
        )
    return lines


def format_highlight_item(item: HighlightItem, lang: Lang) -> str:
    label = item.label or item.symbol or ""
    if item.kind in {"gainer", "loser", "dxy"}:
        change = format_signed(item.change, 2, "%")
    elif item.kind == "yield":
        change = format_signed(item.change, 1, " bps")
    elif item.kind == "liquidity":
        change = format_signed(item.change, 1, " B")
    else:
        change = format_signed(item.change, 2)
    rel = format_rel_volume(item.value)
    key = f"highlight.{item.kind}"
    return t(
        lang,
        key,
        label=translate_tech(lang, label) if item.kind != "yield" else label,
        symbol=item.symbol or "",
        change=change,
        rel=rel,
    )


def render_news_markdown(brief: MorningBrief, lang: str = DEFAULT_LANG) -> str:
    resolved = normalize_lang(lang)
    snapshot = brief.news
    lines = [f"## {t(resolved, 'section.news')}", ""]
    if not snapshot.items:
        lines.append(t(resolved, "news.unavailable"))
        lines.append("")
        return "\n".join(lines)
    for index, item in enumerate(snapshot.items, start=1):
        stamp = f" · {item.published_display}" if item.published_display else ""
        lines.append(f"{index}. **{item.headline}**")
        lines.append(f"   {item.summary}")
        lines.append(f"   {item.source}{stamp} · {item.url}")
        lines.append("")
    if snapshot.incomplete or len(snapshot.items) < 3:
        lines.append(f"_{t(resolved, 'news.incomplete')}_")
        lines.append("")
    lines.append(f"_{t(resolved, 'news.original_language')}_")
    lines.append("")
    return "\n".join(lines)


def _risk_tone_label(lang: Lang, tone: str | None) -> str:
    key = {
        "Risk-On": "risk.tone.risk_on",
        "Neutral": "risk.tone.neutral",
        "Risk-Off": "risk.tone.risk_off",
    }.get(tone or "", "risk.tone.unavailable")
    return t(lang, key)


def _risk_regime_label(lang: Lang, regime: str | None) -> str:
    key = {
        "Calm": "risk.regime.calm",
        "Elevated": "risk.regime.elevated",
        "Stress": "risk.regime.stress",
        "Fear": "risk.regime.fear",
        "Neutral": "risk.regime.neutral",
        "Greed": "risk.regime.greed",
    }.get(regime or "")
    return t(lang, key) if key else t(lang, "risk.unavailable")


def _risk_component_label(lang: Lang, key: str) -> str:
    return t(
        lang,
        {"vix": "risk.vix", "hy_oas": "risk.hy_oas", "fear_greed": "risk.fear_greed"}.get(
            key, "risk.unavailable"
        ),
    )


def _risk_value_text(component) -> str:
    if not component.available or component.value is None:
        return "N/A"
    if component.key == "hy_oas":
        return format_number(component.value, 2, "%")
    if component.key == "fear_greed":
        return format_number(component.value, 0)
    return format_number(component.value, 2)


def render_risk_markdown(snapshot: RiskThermometerSnapshot, lang: str = DEFAULT_LANG) -> str:
    resolved = normalize_lang(lang)
    score = "N/A" if snapshot.composite_score is None else str(snapshot.composite_score)
    lines = [
        f"## {t(resolved, 'md.risk')}",
        "",
        f"- {t(resolved, 'risk.composite')}: **{_risk_tone_label(resolved, snapshot.tone)}** "
        f"({score} / 100)",
        "",
    ]
    for component in snapshot.components:
        regime = (
            _risk_regime_label(resolved, component.regime)
            if component.available
            else t(resolved, "risk.unavailable")
        )
        lines.append(
            f"- {_risk_component_label(resolved, component.key)}: "
            f"{_risk_value_text(component)} ({format_date(component.observation_date)}) — {regime}"
        )
    if 0 < snapshot.available_count < 3:
        lines.extend(["", f"_{t(resolved, 'risk.partial')}_"])
    if snapshot.available_count == 0:
        lines.extend(["", t(resolved, "warning.risk.all")])
    lines.extend(["", f"_{t(resolved, 'risk.method')}_"])
    return "\n".join(lines) + "\n" + _warnings_markdown(snapshot.warnings, resolved)


def _poly_outcome_label(label: str, lang: Lang) -> str:
    key = outcome_i18n_key(label)
    return t(lang, key) if key else label


def render_polymarket_markdown(
    snapshot: PolymarketSnapshot, lang: str = DEFAULT_LANG
) -> str:
    resolved = normalize_lang(lang)
    lines = [f"## {t(resolved, 'md.polymarket')}", ""]
    if not snapshot.markets:
        lines.append(t(resolved, "poly.unavailable"))
        lines.append("")
        return "\n".join(lines) + _warnings_markdown(snapshot.warnings, resolved)
    lines.append(t(resolved, "poly.lede"))
    lines.append("")
    for market in snapshot.markets:
        lines.append(f"### {market.title}")
        lines.append("")
        lines.append(
            f"- {t(resolved, 'poly.volume')}: {format_usd_volume(market.volume)}"
            + (
                f" · {t(resolved, 'poly.volume_24h')}: {format_usd_volume(market.volume_24h)}"
                if market.volume_24h is not None
                else ""
            )
        )
        for outcome in market.outcomes:
            change = format_change_pp(outcome.change_24h)
            change_text = f" ({change})" if change else ""
            lines.append(
                f"- {_poly_outcome_label(outcome.label, resolved)}: "
                f"{format_probability(outcome.probability)}{change_text}"
            )
        lines.append(f"- {market.url}")
        lines.append("")
    lines.append(f"_{t(resolved, 'poly.note')}_")
    lines.append("")
    lines.append(f"_{t(resolved, 'poly.explain_body')}_")
    return "\n".join(lines) + "\n" + _warnings_markdown(snapshot.warnings, resolved)


def _gold_leg_last(leg: GoldCycleLeg) -> str:
    if not leg.available or leg.last is None:
        return "N/A"
    if leg.key == "gold":
        digits = 0 if leg.last >= 1000 else 2
        return format_number(leg.last, digits)
    if leg.key == "real_yield" and leg.unit == "percent":
        return format_number(leg.last, 2, "%")
    return format_number(leg.last, 2)


def _gold_leg_change(leg: GoldCycleLeg, window: str) -> str:
    value = {"1d": leg.change_1d, "1w": leg.change_1w, "1m": leg.change_1m}[window]
    if not leg.available:
        return "N/A"
    if leg.key == "real_yield" and leg.unit == "percent":
        return format_signed(value, 1, " bps")
    return format_signed(value, 2, "%")


def render_gold_cycle_markdown(snapshot: GoldCycleSnapshot, lang: str = DEFAULT_LANG) -> str:
    resolved = normalize_lang(lang)
    source_key = (
        f"gold.source.{snapshot.real_yield_source}"
        if snapshot.real_yield_source
        else "gold.source.missing"
    )
    takeaway_key = f"gold.takeaway.{snapshot.regime}"
    corr_yield = (
        "N/A"
        if snapshot.corr_gold_real_yield is None
        else f"{snapshot.corr_gold_real_yield:+.2f}"
    )
    corr_dxy = "N/A" if snapshot.corr_gold_dxy is None else f"{snapshot.corr_gold_dxy:+.2f}"
    corr_label = (
        t(resolved, "gold.corr.tip")
        if snapshot.real_yield_source == "TIP"
        else t(resolved, "gold.corr.yields")
    )
    lines = [
        f"## {t(resolved, 'md.gold_cycle')}",
        "",
        f"- {t(resolved, 'gold.kpi.gold')}: {_gold_leg_last(snapshot.gold)} "
        f"({format_date(snapshot.gold.observation_date)}) · "
        f"{t(resolved, 'th.1d')} {_gold_leg_change(snapshot.gold, '1d')} · "
        f"{t(resolved, 'gold.1w')} {_gold_leg_change(snapshot.gold, '1w')} · "
        f"{t(resolved, 'th.1m')} {_gold_leg_change(snapshot.gold, '1m')}",
        f"- {t(resolved, 'gold.kpi.real_yield')}: {_gold_leg_last(snapshot.real_yield)} "
        f"({format_date(snapshot.real_yield.observation_date)}) · "
        f"{t(resolved, 'th.1d')} {_gold_leg_change(snapshot.real_yield, '1d')} · "
        f"{t(resolved, 'gold.1w')} {_gold_leg_change(snapshot.real_yield, '1w')} · "
        f"{t(resolved, 'th.1m')} {_gold_leg_change(snapshot.real_yield, '1m')}",
        f"- {t(resolved, 'gold.kpi.dxy')}: {_gold_leg_last(snapshot.dxy)} "
        f"({format_date(snapshot.dxy.observation_date)}) · "
        f"{t(resolved, 'th.1d')} {_gold_leg_change(snapshot.dxy, '1d')} · "
        f"{t(resolved, 'gold.1w')} {_gold_leg_change(snapshot.dxy, '1w')} · "
        f"{t(resolved, 'th.1m')} {_gold_leg_change(snapshot.dxy, '1m')}",
        f"- {corr_label}: {corr_yield}",
        f"- {t(resolved, 'gold.corr.dxy')}: {corr_dxy}",
        f"- {t(resolved, source_key)}",
        "",
        t(resolved, takeaway_key),
        "",
        f"_{t(resolved, 'gold.method')}_",
    ]
    return "\n".join(lines) + "\n" + _warnings_markdown(snapshot.warnings, resolved)


def render_highlights_markdown(brief: MorningBrief, lang: str = DEFAULT_LANG) -> str:
    resolved = normalize_lang(lang)
    snapshot = highlights_for(brief)
    if not snapshot.items:
        return ""
    lines = [f"## {t(resolved, 'md.highlights')}", ""]
    for item in snapshot.items:
        lines.append(f"- {format_highlight_item(item, resolved)}")
    lines.append("")
    lines.append(f"_{t(resolved, 'highlights.note')}_")
    return "\n".join(lines) + "\n"


def render_tech_markdown(snapshot: TechSnapshot, lang: str = DEFAULT_LANG) -> str:
    resolved = normalize_lang(lang)
    grouped = snapshot.sectors or group_rows_by_sector(snapshot.rows)
    lines = [f"## {t(resolved, 'md.tech')}", ""]
    for sector in SECTOR_DISPLAY_ORDER:
        rows = grouped.get(sector) or []
        if not rows:
            continue
        lines.append(f"### {t(resolved, f'md.sector.{sector}')}")
        lines.append("")
        note_key = f"sector.{sector}.note"
        if note_key in STRINGS[DEFAULT_LANG]:
            lines.append(t(resolved, note_key))
            lines.append("")
        lines.extend(_tech_markdown_table(rows, resolved))
        lines.append("")
    lines.append(f"_{t(resolved, 'md.tech_note')}_")
    return "\n".join(lines) + "\n" + _warnings_markdown(snapshot.warnings, resolved)


def _calendar_when(event: CalendarEvent) -> str:
    day = event.display_date or event.date
    clock = event.display_time or event.time
    tz_label = event.display_timezone or "ET"
    if clock:
        return f"{day.isoformat()} {clock} {tz_label}"
    return f"{day.isoformat()} {tz_label}"


def render_calendar_markdown(snapshot: CalendarSnapshot, lang: str = DEFAULT_LANG) -> str:
    resolved = normalize_lang(lang)
    lines = [
        f"## {t(resolved, 'md.calendar')}",
        "",
        f"- {snapshot.start.isoformat()} → {snapshot.end.isoformat()} ({snapshot.timezone})",
        "",
    ]
    if not snapshot.events:
        lines.append(t(resolved, "calendar.empty"))
        lines.append("")
        lines.append(f"_{t(resolved, 'md.calendar_note')}_")
        return "\n".join(lines) + "\n" + _warnings_markdown(snapshot.warnings, resolved)

    lines.extend(
        [
            (
                f"| {t(resolved, 'md.th.when')} | {t(resolved, 'md.th.event')} | "
                f"{t(resolved, 'md.th.previous')} | {t(resolved, 'md.th.consensus')} | "
                f"{t(resolved, 'md.th.actual')} | {t(resolved, 'md.th.source')} |"
            ),
            "| --- | --- | ---: | ---: | ---: | --- |",
        ]
    )
    for event in snapshot.events:
        title = calendar_event_label(resolved, event.kind, event.title, event.period)
        source = event.source
        if event.source_url:
            source = f"[{event.source}]({event.source_url})"
        lines.append(
            "| {when} | {title} | {prev} | {cons} | {act} | {source} |".format(
                when=_calendar_when(event),
                title=title,
                prev=event.previous or "—",
                cons=event.consensus or "—",
                act=event.actual or "—",
                source=source,
            )
        )
    lines.append("")
    lines.append(f"_{t(resolved, 'md.calendar_note')}_")
    if snapshot.schedule_as_of:
        lines.append(f"_Schedule as of {snapshot.schedule_as_of}._")
    return "\n".join(lines) + "\n" + _warnings_markdown(snapshot.warnings, resolved)


def _ai_price_markdown_cell(amount: str | None, lang: Lang) -> str:
    shown = format_usd_per_million(amount)
    if shown is None:
        return t(lang, "ai.unavailable")
    return shown


def _ai_price_markdown_table(rows: list[AiPriceRow], lang: Lang) -> list[str]:
    lines = [
        (
            f"| {t(lang, 'th.provider')} | {t(lang, 'th.model')} | "
            f"{t(lang, 'th.input_per_m')} | {t(lang, 'th.output_per_m')} |"
        ),
        "| --- | --- | ---: | ---: |",
    ]
    for row in rows:
        input_price = _ai_price_markdown_cell(row.input_usd_per_million, lang)
        output_price = _ai_price_markdown_cell(row.output_usd_per_million, lang)
        lines.append(f"| {row.provider} | {row.name} | {input_price} | {output_price} |")
    return lines


def render_ai_prices_markdown(
    snapshot: AiPricesSnapshot,
    lang: str = DEFAULT_LANG,
    tz_name: str = "UTC",
) -> str:
    resolved = normalize_lang(lang)
    rows = display_rows(snapshot)
    lines = [
        f"## {t(resolved, 'md.ai_prices')}",
        "",
        f"_{t(resolved, 'ai.rank_note')}_",
        "",
        f"### {t(resolved, 'md.ai_closed')}",
        "",
        *_ai_price_markdown_table([row for row in rows if row.group == "closed"], resolved),
        "",
        f"### {t(resolved, 'md.ai_open')}",
        "",
        *_ai_price_markdown_table([row for row in rows if row.group == "open"], resolved),
        "",
    ]
    fetched = format_fetched_at(snapshot.fetched_at, tz_name)
    if fetched is None:
        lines.append(t(resolved, "md.ai_fetch_failed", url=snapshot.source_url))
    else:
        lines.append(t(resolved, "md.ai_fetched", url=snapshot.source_url, stamp=fetched))
    return "\n".join(lines) + "\n" + _warnings_markdown(snapshot.warnings, resolved)


def render_brief_markdown(brief: MorningBrief, lang: str = DEFAULT_LANG) -> str:
    resolved = normalize_lang(lang)
    stamp = brief.generated_at.strftime("%Y-%m-%d %H:%M %Z")
    parts = [
        f"# {t(resolved, 'md.title')}",
        "",
        f"_{t(resolved, 'md.generated', stamp=stamp, tz=brief.timezone)}_",
        "",
    ]
    news_md = render_news_markdown(brief, resolved).rstrip()
    if news_md:
        parts.extend([news_md, ""])
    parts.extend([render_risk_markdown(brief.risk, resolved).rstrip(), ""])
    parts.extend([render_gold_cycle_markdown(brief.gold_cycle, resolved).rstrip(), ""])
    parts.extend([render_polymarket_markdown(brief.polymarket, resolved).rstrip(), ""])
    highlights_md = render_highlights_markdown(brief, resolved).rstrip()
    if highlights_md:
        parts.extend([highlights_md, ""])
    parts.extend(
        [
            render_yields_markdown(brief.yields, resolved).rstrip(),
            "",
            render_liquidity_markdown(brief.liquidity, resolved).rstrip(),
            "",
            render_markets_markdown(brief.markets, resolved).rstrip(),
            "",
            render_fx_markdown(brief.fx, resolved).rstrip(),
            "",
            render_tech_markdown(brief.tech, resolved).rstrip(),
            "",
            render_ai_prices_markdown(brief.ai_prices, resolved, brief.timezone).rstrip(),
        ]
    )
    if brief.calendar is not None:
        parts.extend(["", render_calendar_markdown(brief.calendar, resolved).rstrip()])
    extra = [w for w in brief.warnings]
    if extra:
        parts.append(_warnings_markdown(extra, resolved).rstrip())
    parts.append("")
    return "\n".join(parts)


def _print_warnings(console: Console, warnings: list[WarningItem]) -> None:
    if not warnings:
        return
    body = "\n".join(f"• {item.source}: {format_warning('en', item)}" for item in warnings)
    console.print(Panel(body, title="Warnings", border_style="yellow"))


def render_yields_table(snapshot: YieldCurveSnapshot, console: Console) -> None:
    table = Table(title="US Treasury Yield Curve", show_lines=False)
    table.add_column("Tenor")
    table.add_column("Yield", justify="right")
    table.add_column("Date")
    table.add_column("1D (bps)", justify="right")
    table.add_column("5D (bps)", justify="right")
    for row in snapshot.rows:
        table.add_row(
            row.label,
            format_number(row.value, 2, "%"),
            format_date(row.observation_date),
            format_signed(row.change_1d_bps, 1),
            format_signed(row.change_5d_bps, 1),
        )
    status = snapshot.curve_status or "N/A"
    console.print(table)
    console.print(
        Text.assemble(
            ("Curve status: ", "bold"),
            (status, "cyan"),
            ("   10Y-2Y ", "dim"),
            (format_number(snapshot.spread_10y2y, 2, "%"), ""),
            ("   10Y-3M ", "dim"),
            (format_number(snapshot.spread_10y3m, 2, "%"), ""),
        )
    )
    _print_warnings(console, snapshot.warnings)


def render_liquidity_table(snapshot: LiquiditySnapshot, console: Console) -> None:
    table = Table(title="Fed Net Liquidity & Funding")
    table.add_column("Component")
    table.add_column("Series")
    table.add_column("Native", justify="right")
    table.add_column("Normalized", justify="right")
    table.add_column("Date")
    for item in snapshot.components:
        if item.native_unit == "percent":
            native = format_number(item.native_value, 2, "%")
            normalized = format_number(item.value_percent, 2, "%")
        elif item.native_unit == "millions_usd":
            native = format_number(item.native_value, 0, " M")
            normalized = format_number(item.value_billions, 1, " B")
        else:
            native = format_number(item.native_value, 3, " B")
            normalized = format_number(item.value_billions, 3, " B")
        table.add_row(
            item.label,
            item.series_id,
            native,
            normalized,
            format_date(item.observation_date),
        )
    console.print(table)
    console.print(
        Panel(
            (
                f"{snapshot.formula}\n"
                f"Net liquidity: {format_number(snapshot.net_liquidity_trillions, 3, ' T USD')} "
                f"({format_number(snapshot.net_liquidity_billions, 1, ' B USD')})\n"
                f"{snapshot.alignment_note}"
            ),
            title="Fed Net Liquidity",
            border_style="green",
        )
    )
    delta_table = Table(title="Net Liquidity Deltas")
    delta_table.add_column("Window")
    delta_table.add_column("Prior date")
    delta_table.add_column("Prior", justify="right")
    delta_table.add_column("Change", justify="right")
    delta_table.add_column("Change %", justify="right")
    for delta in snapshot.deltas:
        delta_table.add_row(
            delta.window,
            format_date(delta.as_of),
            format_number(delta.net_liquidity_billions, 1, " B"),
            format_signed(delta.change_billions, 1, " B"),
            format_signed(delta.change_percent, 2, "%"),
        )
    console.print(delta_table)
    _print_warnings(console, snapshot.warnings)


def render_fx_table(snapshot: FxSnapshot, console: Console) -> None:
    table = Table(title="Major FX Pairs")
    table.add_column("Pair")
    table.add_column("Symbol")
    table.add_column("Last", justify="right")
    table.add_column("1D", justify="right")
    table.add_column("5D", justify="right")
    table.add_column("1M", justify="right")
    table.add_column("YTD", justify="right")
    for row in snapshot.rows:
        table.add_row(
            row.label,
            row.symbol,
            format_fx_price(row.price, row.label),
            format_signed(row.change_1d_pct, 2, "%"),
            format_signed(row.change_5d_pct, 2, "%"),
            format_signed(row.change_1m_pct, 2, "%"),
            format_signed(row.change_ytd_pct, 2, "%"),
        )
    console.print(table)
    if snapshot.cny_fallback_used:
        console.print("USD/CNH (CNH=X) was unavailable; showing USD/CNY from CNY=X instead.")
    _print_warnings(console, snapshot.warnings)


def render_markets_table(snapshot: MarketsSnapshot, console: Console) -> None:
    table = Table(title="Cross-Asset Markets")
    table.add_column("Asset")
    table.add_column("Symbol")
    table.add_column("Last", justify="right")
    table.add_column("1D", justify="right")
    table.add_column("5D", justify="right")
    table.add_column("1M", justify="right")
    table.add_column("YTD", justify="right")
    for row in snapshot.rows:
        table.add_row(
            row.label,
            row.symbol,
            format_number(row.price, 2),
            format_signed(row.change_1d_pct, 2, "%"),
            format_signed(row.change_5d_pct, 2, "%"),
            format_signed(row.change_1m_pct, 2, "%"),
            format_signed(row.change_ytd_pct, 2, "%"),
        )
    console.print(table)
    _print_warnings(console, snapshot.warnings)


def render_tech_table(snapshot: TechSnapshot, console: Console) -> None:
    grouped = snapshot.sectors or group_rows_by_sector(snapshot.rows)
    titles = {
        "tech": "Tech & AI Watchlist",
        "healthcare": "Healthcare Leaders",
        "cybersecurity": "Cybersecurity Leaders",
        "china-tech": "China Tech Leaders",
        "country-etfs": "Country ETFs",
        "custom": "Custom tickers",
    }
    captions = {
        "china-tech": "Prices in HKD. Hong Kong closes 16:00 HKT (03:00 ET). Volume is shares.",
        "country-etfs": "US-listed ETFs priced in USD.",
    }
    for sector in SECTOR_DISPLAY_ORDER:
        rows = grouped.get(sector) or []
        if not rows:
            continue
        table = Table(title=titles.get(sector, sector), caption=captions.get(sector))
        table.add_column("Name")
        table.add_column("Symbol")
        table.add_column("Last", justify="right")
        table.add_column("1D", justify="right")
        table.add_column("5D", justify="right")
        table.add_column("1M", justify="right")
        table.add_column("YTD", justify="right")
        table.add_column("Volume", justify="right")
        table.add_column("Rel Vol", justify="right")
        table.add_column("MACD", justify="right")
        table.add_column("Vol/Price")
        for row in rows:
            rel = format_rel_volume(row.rel_volume)
            hot = row.rel_volume is not None and row.rel_volume >= REL_VOLUME_HOT
            rel_style = "bold cyan" if hot else ""
            macd_style = {"up": "green", "down": "red"}.get(macd_tone(row.macd_state), "")
            macd = _macd_label(row, "en")
            table.add_row(
                row.label,
                row.symbol,
                format_listing_price(row.price, row.currency, row.symbol),
                format_signed(row.change_1d_pct, 2, "%"),
                format_signed(row.change_5d_pct, 2, "%"),
                format_signed(row.change_1m_pct, 2, "%"),
                format_signed(row.change_ytd_pct, 2, "%"),
                format_volume(row.volume),
                f"[{rel_style}]{rel}[/{rel_style}]" if rel_style else rel,
                f"[{macd_style}]{macd}[/{macd_style}]" if macd_style else macd,
                _volume_price_label(row, "en"),
            )
        console.print(table)
    _print_warnings(console, snapshot.warnings)


def render_ai_prices_table(
    snapshot: AiPricesSnapshot,
    console: Console,
    tz_name: str = "UTC",
) -> None:
    rows = display_rows(snapshot)
    titles = {"closed": "Closed-source", "open": "Open-source"}
    for group in ("closed", "open"):
        table = Table(title=f"AI Token Prices — {titles[group]}")
        table.add_column("Provider")
        table.add_column("Model")
        table.add_column("Input / 1M", justify="right")
        table.add_column("Output / 1M", justify="right")
        for row in rows:
            if row.group != group:
                continue
            table.add_row(
                row.provider,
                row.name,
                format_usd_per_million(row.input_usd_per_million) or "Unavailable",
                format_usd_per_million(row.output_usd_per_million) or "Unavailable",
            )
        console.print(table)
    fetched = format_fetched_at(snapshot.fetched_at, tz_name)
    if fetched is None:
        credit = "Source: OpenRouter. Prices unavailable for this build."
    else:
        credit = f"Source: OpenRouter. Fetched {fetched}."
    console.print(credit)
    _print_warnings(console, snapshot.warnings)


def render_calendar_table(snapshot: CalendarSnapshot, console: Console) -> None:
    table = Table(title="Upcoming Macro & Earnings Calendar")
    table.add_column("When")
    table.add_column("Event")
    table.add_column("Previous", justify="right")
    table.add_column("Consensus", justify="right")
    table.add_column("Actual", justify="right")
    table.add_column("Source")
    if not snapshot.events:
        console.print("No scheduled macro releases or confirmed earnings in this window.")
    for event in snapshot.events:
        table.add_row(
            _calendar_when(event),
            calendar_event_label("en", event.kind, event.title, event.period),
            event.previous or "—",
            event.consensus or "—",
            event.actual or "—",
            event.source,
        )
    console.print(table)
    console.print(
        f"Window {snapshot.start.isoformat()} → {snapshot.end.isoformat()} "
        f"({snapshot.timezone}). Consensus is — when no free official figure exists."
    )
    _print_warnings(console, snapshot.warnings)


def render_risk_table(snapshot: RiskThermometerSnapshot, console: Console) -> None:
    table = Table(title="Market Risk Thermometer", show_header=True, header_style="bold")
    table.add_column("Signal")
    table.add_column("Last", justify="right")
    table.add_column("Date")
    table.add_column("Regime")
    for component in snapshot.components:
        table.add_row(
            _risk_component_label("en", component.key),
            _risk_value_text(component),
            format_date(component.observation_date),
            (
                _risk_regime_label("en", component.regime)
                if component.available
                else "Unavailable"
            ),
        )
    console.print(table)
    score = "N/A" if snapshot.composite_score is None else str(snapshot.composite_score)
    tone = snapshot.tone or "Unavailable"
    console.print(f"Composite: {tone} ({score} / 100)")
    _print_warnings(console, snapshot.warnings)


def render_gold_cycle_table(snapshot: GoldCycleSnapshot, console: Console) -> None:
    table = Table(title="Gold & Dollar Cycle", show_header=True, header_style="bold")
    table.add_column("Series")
    table.add_column("Last", justify="right")
    table.add_column("Date")
    table.add_column("1D", justify="right")
    table.add_column("1W", justify="right")
    table.add_column("1M", justify="right")
    for leg, label in (
        (snapshot.gold, "Gold"),
        (snapshot.real_yield, "US 10Y real yield"),
        (snapshot.dxy, "DXY"),
    ):
        table.add_row(
            label,
            _gold_leg_last(leg),
            format_date(leg.observation_date),
            _gold_leg_change(leg, "1d"),
            _gold_leg_change(leg, "1w"),
            _gold_leg_change(leg, "1m"),
        )
    console.print(table)
    corr_y = (
        "N/A"
        if snapshot.corr_gold_real_yield is None
        else f"{snapshot.corr_gold_real_yield:+.2f}"
    )
    corr_d = "N/A" if snapshot.corr_gold_dxy is None else f"{snapshot.corr_gold_dxy:+.2f}"
    console.print(f"60-day corr. gold vs real yields: {corr_y}   gold vs DXY: {corr_d}")
    console.print(t("en", f"gold.takeaway.{snapshot.regime}"))
    _print_warnings(console, snapshot.warnings)


def render_brief_table(brief: MorningBrief, console: Console) -> None:
    stamp = brief.generated_at.strftime("%Y-%m-%d %H:%M %Z")
    console.print(
        Panel(
            f"Generated {stamp} ({brief.timezone})\nMacroMeina livestream prep",
            title="Macro Pulse Morning Brief",
            border_style="blue",
        )
    )
    highlights = highlights_for(brief)
    if highlights.items:
        body = "\n".join(f"• {format_highlight_item(item, 'en')}" for item in highlights.items)
        console.print(Panel(body, title="Comparison highlights", border_style="cyan"))
    render_risk_table(brief.risk, console)
    render_gold_cycle_table(brief.gold_cycle, console)
    render_yields_table(brief.yields, console)
    render_liquidity_table(brief.liquidity, console)
    render_markets_table(brief.markets, console)
    render_fx_table(brief.fx, console)
    render_tech_table(brief.tech, console)
    render_ai_prices_table(brief.ai_prices, console, brief.timezone)
    if brief.calendar is not None:
        render_calendar_table(brief.calendar, console)
    _print_warnings(console, brief.warnings)


def render_json(payload: object) -> str:
    if hasattr(payload, "model_dump"):
        data = dump_jsonable(payload)  # type: ignore[arg-type]
    else:
        data = payload
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def emit(
    *,
    fmt: OutputFormat,
    table_renderer,
    markdown_text: str,
    json_payload: object,
    output: Path | None = None,
    html_text: str | None = None,
) -> str:
    if fmt == "json":
        text = render_json(json_payload)
    elif fmt == "markdown":
        text = markdown_text if markdown_text.endswith("\n") else markdown_text + "\n"
    elif fmt == "html":
        if html_text is None:
            raise ValueError("html output is only supported for the morning brief")
        text = html_text if html_text.endswith("\n") else html_text + "\n"
    else:
        console = Console()
        table_renderer(console)
        text = ""

    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        if fmt == "table":
            # Persist a paste-friendly Markdown copy when the on-screen view is a table.
            payload = markdown_text if markdown_text.endswith("\n") else markdown_text + "\n"
            output.write_text(payload, encoding="utf-8")
        else:
            output.write_text(text, encoding="utf-8")
    elif fmt != "table":
        print(text, end="")
    return text
