"""Render snapshots as Rich tables, Markdown, JSON, or HTML."""

from __future__ import annotations

import json
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from macro_pulse.calc import format_date, format_number, format_signed
from macro_pulse.models import (
    LiquiditySnapshot,
    MarketsSnapshot,
    MorningBrief,
    OutputFormat,
    WarningItem,
    YieldCurveSnapshot,
    dump_jsonable,
)


def _warnings_markdown(warnings: list[WarningItem]) -> str:
    if not warnings:
        return ""
    lines = ["", "## Warnings", ""]
    for item in warnings:
        lines.append(f"- **{item.source}**: {item.message}")
    return "\n".join(lines) + "\n"


def render_yields_markdown(snapshot: YieldCurveSnapshot) -> str:
    lines = [
        "## US Treasury Yield Curve",
        "",
        f"- Curve status: **{snapshot.curve_status or 'N/A'}**",
        f"- 10Y-2Y: {format_number(snapshot.spread_10y2y, 2, '%')}",
        f"- 10Y-3M: {format_number(snapshot.spread_10y3m, 2, '%')}",
        "",
        "| Tenor | Yield | Date | 1D (bps) | 5D (bps) |",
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
    lines.append(
        "_Curve status uses the 10Y-2Y spread: Inverted < 0, Flat < 10 bp, otherwise Normal._"
    )
    return "\n".join(lines) + "\n" + _warnings_markdown(snapshot.warnings)


def render_liquidity_markdown(snapshot: LiquiditySnapshot) -> str:
    lines = [
        "## Fed Net Liquidity & Funding",
        "",
        f"- Formula: `{snapshot.formula}`",
        f"- Net liquidity: **{format_number(snapshot.net_liquidity_trillions, 3, ' T USD')}**"
        f" ({format_number(snapshot.net_liquidity_billions, 1, ' B USD')})",
        f"- Alignment: {snapshot.alignment_note}",
        "",
        "| Component | Series | Native | Normalized | Date |",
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
        lines.append(
            f"| {item.label} | `{item.series_id}` | {native} | {normalized} | {stamp} |"
        )

    lines.extend(
        [
            "",
            "| Window | Prior date | Prior net liquidity | Change | Change % |",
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
    lines.append(
        "_WALCL and WTREGEN are converted from millions to billions USD (`value / 1,000`). "
        "RRPONTSYD is already in billions USD._"
    )
    return "\n".join(lines) + "\n" + _warnings_markdown(snapshot.warnings)


def render_markets_markdown(snapshot: MarketsSnapshot) -> str:
    lines = [
        "## Cross-Asset Markets",
        "",
        "| Asset | Symbol | Last | 1D | 5D | 1M | YTD |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in snapshot.rows:
        lines.append(
            "| {label} | `{symbol}` | {price} | {d1} | {d5} | {m1} | {ytd} |".format(
                label=row.label,
                symbol=row.symbol,
                price=format_number(row.price, 2),
                d1=format_signed(row.change_1d_pct, 2, "%"),
                d5=format_signed(row.change_5d_pct, 2, "%"),
                m1=format_signed(row.change_1m_pct, 2, "%"),
                ytd=format_signed(row.change_ytd_pct, 2, "%"),
            )
        )
    return "\n".join(lines) + "\n" + _warnings_markdown(snapshot.warnings)


def render_brief_markdown(brief: MorningBrief) -> str:
    stamp = brief.generated_at.strftime("%Y-%m-%d %H:%M %Z")
    parts = [
        "# Macro Pulse Morning Brief",
        "",
        f"_Generated {stamp} ({brief.timezone}) for MacroMeina livestream prep._",
        "",
        render_yields_markdown(brief.yields).rstrip(),
        "",
        render_liquidity_markdown(brief.liquidity).rstrip(),
        "",
        render_markets_markdown(brief.markets).rstrip(),
    ]
    extra = [w for w in brief.warnings]
    if extra:
        parts.append(_warnings_markdown(extra).rstrip())
    parts.append("")
    return "\n".join(parts)


def _print_warnings(console: Console, warnings: list[WarningItem]) -> None:
    if not warnings:
        return
    body = "\n".join(f"• {item.source}: {item.message}" for item in warnings)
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


def render_brief_table(brief: MorningBrief, console: Console) -> None:
    stamp = brief.generated_at.strftime("%Y-%m-%d %H:%M %Z")
    console.print(
        Panel(
            f"Generated {stamp} ({brief.timezone})\nMacroMeina livestream prep",
            title="Macro Pulse Morning Brief",
            border_style="blue",
        )
    )
    render_yields_table(brief.yields, console)
    render_liquidity_table(brief.liquidity, console)
    render_markets_table(brief.markets, console)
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
