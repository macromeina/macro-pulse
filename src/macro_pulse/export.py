"""Bilingual panel snapshots and X-brief text for the dashboard export controls."""

from __future__ import annotations

from typing import Any

from macro_pulse.ai_prices import display_rows, format_usd_per_million
from macro_pulse.calc import (
    format_date,
    format_fx_price,
    format_listing_price,
    format_number,
    format_signed,
)
from macro_pulse.constants import SECTOR_ORDER
from macro_pulse.i18n import Lang, normalize_lang, t, translate_status, translate_tech
from macro_pulse.models import MorningBrief, RiskComponent, TechRow
from macro_pulse.tech import group_rows_by_sector

DASHBOARD_URL = "https://macromeina.github.io/macro-pulse/"
DASHBOARD_HOST = "macromeina.github.io/macro-pulse"
EXPORT_PANELS: tuple[str, ...] = ("risk", "ai-prices", "tech", "yields", "fx")
TECH_BRIEF_LIMIT = 8
TECH_CARD_LIMIT = 12

_RISK_LABEL_KEYS = {
    "vix": "risk.vix",
    "hy_oas": "risk.hy_oas",
    "fear_greed": "risk.fear_greed",
}
_RISK_REGIME_KEYS = {
    "Calm": "risk.regime.calm",
    "Elevated": "risk.regime.elevated",
    "Stress": "risk.regime.stress",
    "Fear": "risk.regime.fear",
    "Neutral": "risk.regime.neutral",
    "Greed": "risk.regime.greed",
}
_RISK_TONE_KEYS = {
    "Risk-On": "risk.tone.risk_on",
    "Neutral": "risk.tone.neutral",
    "Risk-Off": "risk.tone.risk_off",
}


def export_payload(brief: MorningBrief) -> dict[str, Any]:
    """JSON-serializable bilingual snapshots baked into the dashboard."""
    stamp = brief.generated_at.strftime("%Y-%m-%d %H:%M %Z")
    panels: dict[str, dict[str, Any]] = {}
    for panel_id in EXPORT_PANELS:
        panels[panel_id] = {
            "en": panel_snapshot(brief, panel_id, "en"),
            "zh": panel_snapshot(brief, panel_id, "zh"),
        }
    return {
        "url": DASHBOARD_URL,
        "host": DASHBOARD_HOST,
        "stamp": stamp,
        "timezone": brief.timezone,
        "panels": panels,
        "ui": {
            "en": {
                "copied": t("en", "export.copied"),
                "saved": t("en", "export.saved"),
                "failed": t("en", "export.failed"),
            },
            "zh": {
                "copied": t("zh", "export.copied"),
                "saved": t("zh", "export.saved"),
                "failed": t("zh", "export.failed"),
            },
        },
    }


def panel_snapshot(brief: MorningBrief, panel_id: str, lang: str) -> dict[str, Any]:
    resolved = normalize_lang(lang)
    builders = {
        "risk": _risk_snapshot,
        "ai-prices": _ai_snapshot,
        "tech": _tech_snapshot,
        "yields": _yields_snapshot,
        "fx": _fx_snapshot,
    }
    builder = builders.get(panel_id)
    if builder is None:
        raise ValueError(f"unknown export panel: {panel_id}")
    snapshot = builder(brief, resolved)
    snapshot["id"] = panel_id
    snapshot["stamp"] = brief.generated_at.strftime("%Y-%m-%d %H:%M %Z")
    snapshot["timezone"] = brief.timezone
    return snapshot


def format_x_brief(snapshot: dict[str, Any], lang: str, *, url: str = DASHBOARD_URL) -> str:
    """Plain-text summary ready to paste into an X post."""
    resolved = normalize_lang(lang)
    lines = [f"Macro Pulse · {snapshot.get('title') or ''}".rstrip(" ·")]
    headline = str(snapshot.get("headline") or "").strip()
    if headline:
        lines.append(headline)
    body = _brief_lines(snapshot)
    lines.extend(body)
    stamp = str(snapshot.get("stamp") or "").strip()
    if stamp:
        suffix = t(resolved, "et_suffix")
        lines.append(f"{stamp} {suffix}".strip())
    lines.append(url)
    return "\n".join(line for line in lines if line)


def card_rows(snapshot: dict[str, Any]) -> list[dict[str, str]]:
    """Rows drawn on the PNG card, capped so the image stays shareable."""
    rows = list(snapshot.get("rows") or [])
    limit = TECH_CARD_LIMIT if snapshot.get("id") == "tech" else 12
    clipped = rows[:limit]
    return [
        {
            "label": str(item.get("label") or ""),
            "value": str(item.get("value") or ""),
            "detail": str(item.get("detail") or ""),
        }
        for item in clipped
    ]


def _brief_lines(snapshot: dict[str, Any]) -> list[str]:
    groups = snapshot.get("groups")
    if groups:
        lines = []
        for group in groups:
            bits = [_row_bit(row) for row in group.get("rows") or []]
            bits = [bit for bit in bits if bit]
            if not bits:
                continue
            title = str(group.get("title") or "").strip()
            joined = " · ".join(bits)
            lines.append(f"{title}: {joined}" if title else joined)
        return lines
    bits = [_row_bit(row) for row in snapshot.get("rows") or []]
    bits = [bit for bit in bits if bit]
    if not bits:
        return []
    if snapshot.get("id") == "tech":
        return [" · ".join(bits[:TECH_BRIEF_LIMIT])]
    return [" · ".join(bits)]


def _row_bit(row: dict[str, Any]) -> str:
    label = str(row.get("label") or "").strip()
    value = str(row.get("value") or "").strip()
    detail = str(row.get("detail") or "").strip()
    if not label and not value:
        return ""
    core = f"{label} {value}".strip()
    if detail:
        return f"{core} ({detail})"
    return core


def _na(lang: Lang) -> str:
    return "暂无" if lang == "zh" else "N/A"


def _risk_value(component: RiskComponent, lang: Lang) -> str:
    if not component.available or component.value is None:
        return _na(lang)
    if component.key == "hy_oas":
        return format_number(component.value, 2, "%")
    if component.key == "fear_greed":
        return format_number(component.value, 0)
    return format_number(component.value, 2)


def _risk_snapshot(brief: MorningBrief, lang: Lang) -> dict[str, Any]:
    snapshot = brief.risk
    tone_key = _RISK_TONE_KEYS.get(snapshot.tone or "", "risk.tone.unavailable")
    tone = t(lang, tone_key)
    score = _na(lang) if snapshot.composite_score is None else str(snapshot.composite_score)
    rows = []
    components = snapshot.components or [
        RiskComponent(key=key) for key in ("vix", "hy_oas", "fear_greed")
    ]
    for item in components:
        regime = ""
        if item.available and item.regime:
            regime_key = _RISK_REGIME_KEYS.get(item.regime)
            regime = t(lang, regime_key) if regime_key else item.regime
        elif not item.available:
            regime = t(lang, "risk.unavailable")
        rows.append(
            {
                "label": t(lang, _RISK_LABEL_KEYS.get(item.key, "risk.unavailable")),
                "value": _risk_value(item, lang),
                "detail": regime,
                "as_of": format_date(item.observation_date),
            }
        )
    composite_label = t(lang, "risk.composite")
    return {
        "title": t(lang, "section.risk"),
        "headline": f"{composite_label} {score} / 100 · {tone}",
        "rows": rows,
    }


def _ai_price(amount: str | None, lang: Lang) -> str:
    shown = format_usd_per_million(amount)
    return shown if shown is not None else t(lang, "ai.unavailable")


def _ai_snapshot(brief: MorningBrief, lang: Lang) -> dict[str, Any]:
    rows = display_rows(brief.ai_prices)
    groups = []
    flat = []
    for group, key in (("closed", "ai.group.closed"), ("open", "ai.group.open")):
        grouped_rows = []
        for row in rows:
            if row.group != group:
                continue
            item = {
                "label": row.name,
                "value": (
                    f"{_ai_price(row.input_usd_per_million, lang)} / "
                    f"{_ai_price(row.output_usd_per_million, lang)}"
                ),
                "detail": row.provider,
            }
            grouped_rows.append(item)
            flat.append(item)
        groups.append({"title": t(lang, key), "rows": grouped_rows})
    unit = t(lang, "export.ai_unit")
    return {
        "title": t(lang, "section.ai_prices"),
        "headline": unit,
        "rows": flat,
        "groups": groups,
    }


def _tech_row_item(row: TechRow, lang: Lang) -> dict[str, str]:
    return {
        "label": translate_tech(lang, row.label),
        "value": format_listing_price(row.price, row.currency, row.symbol),
        "detail": format_signed(row.change_1d_pct, 2, "%"),
        "symbol": row.symbol,
        "sector": row.sector,
    }


def _tech_snapshot(brief: MorningBrief, lang: Lang) -> dict[str, Any]:
    grouped = brief.tech.sectors or group_rows_by_sector(brief.tech.rows)
    groups = []
    flat = []
    for sector in SECTOR_ORDER:
        rows = grouped.get(sector) or []
        items = [_tech_row_item(row, lang) for row in rows]
        if not items:
            continue
        groups.append({"title": t(lang, f"sector.{sector}"), "rows": items})
        flat.extend(items)
    custom = grouped.get("custom") or []
    if custom:
        items = [_tech_row_item(row, lang) for row in custom]
        groups.append({"title": t(lang, "sector.custom"), "rows": items})
        flat.extend(items)
    preset = brief.tech.preset or "all"
    preset_key = {
        "all": "preset.all",
        "tech-ai": "preset.tech-ai",
        "healthcare": "preset.healthcare",
        "cybersecurity": "preset.cybersecurity",
        "china-tech": "preset.china-tech",
        "country-etfs": "preset.country-etfs",
    }.get(preset, "preset.all")
    return {
        "title": t(lang, "section.tech"),
        "headline": t(lang, preset_key),
        "rows": flat,
        "groups": groups,
    }


def _pct(value: float | None, lang: Lang) -> str:
    if value is None:
        return _na(lang)
    return format_number(value, 2, "%")


def _yields_snapshot(brief: MorningBrief, lang: Lang) -> dict[str, Any]:
    rows = []
    for row in brief.yields.rows:
        if row.series_id in {"T10Y2Y", "T10Y3M"}:
            continue
        rows.append(
            {
                "label": row.label,
                "value": _pct(row.value, lang),
                "detail": format_signed(row.change_1d_bps, 1, " bp"),
            }
        )
    status = brief.yields.curve_status
    status_text = translate_status(lang, status) if status else _na(lang)
    spread = brief.yields.spread_10y2y
    spread_text = _na(lang) if spread is None else f"{spread:+.2f}%"
    headline = (
        f"10Y–2Y {spread_text} · {t(lang, 'curve_status')} {status_text}"
    )
    return {
        "title": t(lang, "section.yields"),
        "headline": headline,
        "rows": rows,
    }


def _fx_snapshot(brief: MorningBrief, lang: Lang) -> dict[str, Any]:
    rows = []
    for row in brief.fx.rows:
        price = format_fx_price(row.price, row.label) if row.price is not None else _na(lang)
        rows.append(
            {
                "label": row.label,
                "value": price,
                "detail": format_signed(row.change_1d_pct, 2, "%"),
            }
        )
    headline = t(lang, "export.fx_headline")
    if not rows:
        headline = t(lang, "fx.unavailable")
    return {
        "title": t(lang, "section.fx"),
        "headline": headline,
        "rows": rows,
    }
