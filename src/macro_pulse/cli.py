"""Typer CLI for macro-pulse."""

from __future__ import annotations

import asyncio
from pathlib import Path

import typer

from macro_pulse import __version__
from macro_pulse.brief import load_brief, resolve_timezone
from macro_pulse.constants import DEFAULT_TZ
from macro_pulse.html import render_brief_html
from macro_pulse.http import build_async_client
from macro_pulse.liquidity import load_liquidity
from macro_pulse.markets import load_markets
from macro_pulse.models import OutputFormat
from macro_pulse.render import (
    emit,
    render_brief_markdown,
    render_brief_table,
    render_json,
    render_liquidity_markdown,
    render_liquidity_table,
    render_markets_markdown,
    render_markets_table,
    render_yields_markdown,
    render_yields_table,
)
from macro_pulse.yields import load_yields

app = typer.Typer(
    name="macro-pulse",
    help="Morning brief for Treasury yields, Fed net liquidity, and cross-asset markets.",
    no_args_is_help=True,
    add_completion=False,
)

FormatOption = typer.Option(
    "table",
    "--format",
    "-f",
    help="Output format: table, markdown, json, or html (brief only).",
    case_sensitive=False,
)
OutputOption = typer.Option(
    None,
    "--output",
    "-o",
    help="Write Markdown, JSON, or HTML (or Markdown when --format table) to this path.",
)
TickersOption = typer.Option(
    None,
    "--tickers",
    help="Comma-separated Yahoo symbols. Replaces defaults, or prefix each with + to add.",
)
TzOption = typer.Option(DEFAULT_TZ, "--tz", help="IANA timezone for the brief timestamp.")
DashboardOutputOption = typer.Option(
    Path("site"),
    "--output",
    "-o",
    help="Directory for index.html, brief.json, brief.md, and .nojekyll.",
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"macro-pulse {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool | None = typer.Option(
        None,
        "--version",
        callback=_version_callback,
        is_eager=True,
        help="Show version and exit.",
    ),
) -> None:
    """Macro Pulse CLI."""


def _validate_format(fmt: str, *, allow_html: bool = False) -> OutputFormat:
    normalized = fmt.lower().strip()
    allowed = {"table", "markdown", "json"}
    if allow_html:
        allowed.add("html")
    if normalized not in allowed:
        expected = "table, markdown, json, or html" if allow_html else "table, markdown, or json"
        raise typer.BadParameter(f"format must be {expected}")
    return normalized  # type: ignore[return-value]


async def _with_client(coro_factory):
    async with build_async_client() as client:
        return await coro_factory(client)


@app.command()
def yields(
    fmt: str = FormatOption,
    output: Path | None = OutputOption,
) -> None:
    """Show the US Treasury yield curve and recent changes."""
    snapshot = asyncio.run(_with_client(load_yields))
    emit(
        fmt=_validate_format(fmt),
        table_renderer=lambda console: render_yields_table(snapshot, console),
        markdown_text=render_yields_markdown(snapshot),
        json_payload=snapshot,
        output=output,
    )


@app.command()
def liquidity(
    fmt: str = FormatOption,
    output: Path | None = OutputOption,
) -> None:
    """Show Fed net liquidity, TGA, reverse repo, SOFR, and EFFR."""
    snapshot = asyncio.run(_with_client(load_liquidity))
    emit(
        fmt=_validate_format(fmt),
        table_renderer=lambda console: render_liquidity_table(snapshot, console),
        markdown_text=render_liquidity_markdown(snapshot),
        json_payload=snapshot,
        output=output,
    )


@app.command()
def markets(
    tickers: str | None = TickersOption,
    fmt: str = FormatOption,
    output: Path | None = OutputOption,
) -> None:
    """Show a cross-asset market snapshot with 1D/5D/1M/YTD changes."""
    snapshot = asyncio.run(_with_client(lambda client: load_markets(client, tickers=tickers)))
    emit(
        fmt=_validate_format(fmt),
        table_renderer=lambda console: render_markets_table(snapshot, console),
        markdown_text=render_markets_markdown(snapshot),
        json_payload=snapshot,
        output=output,
    )


@app.command()
def brief(
    fmt: str = FormatOption,
    output: Path | None = OutputOption,
    tz: str = TzOption,
    tickers: str | None = TickersOption,
) -> None:
    """Fetch yields, liquidity, and markets concurrently and print a morning brief."""
    try:
        resolve_timezone(tz)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc

    snapshot = asyncio.run(load_brief(tz_name=tz, tickers=tickers))
    resolved = _validate_format(fmt, allow_html=True)
    emit(
        fmt=resolved,
        table_renderer=lambda console: render_brief_table(snapshot, console),
        markdown_text=render_brief_markdown(snapshot),
        json_payload=snapshot,
        output=output,
        html_text=render_brief_html(snapshot) if resolved == "html" else None,
    )


@app.command()
def dashboard(
    output: Path = DashboardOutputOption,
    tz: str = TzOption,
    tickers: str | None = TickersOption,
) -> None:
    """Write a static GitHub Pages dashboard directory from the live morning brief."""
    try:
        resolve_timezone(tz)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc

    snapshot = asyncio.run(load_brief(tz_name=tz, tickers=tickers))
    output.mkdir(parents=True, exist_ok=True)
    (output / "index.html").write_text(render_brief_html(snapshot), encoding="utf-8")
    (output / "brief.json").write_text(render_json(snapshot), encoding="utf-8")
    markdown = render_brief_markdown(snapshot)
    (output / "brief.md").write_text(
        markdown if markdown.endswith("\n") else markdown + "\n",
        encoding="utf-8",
    )
    (output / ".nojekyll").write_text("", encoding="utf-8")
    typer.echo(f"Wrote dashboard to {output}")


def run() -> None:
    app()
