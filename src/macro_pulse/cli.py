"""Typer CLI for macro-pulse."""

from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path

import typer

from macro_pulse import __version__
from macro_pulse.brief import load_brief, resolve_timezone
from macro_pulse.calendar import load_calendar
from macro_pulse.constants import DEFAULT_CALENDAR_DAYS, DEFAULT_TZ
from macro_pulse.html import publish_dashboard_avatar, render_brief_html
from macro_pulse.http import build_async_client
from macro_pulse.i18n import DEFAULT_LANG, normalize_lang, t
from macro_pulse.liquidity import load_liquidity
from macro_pulse.markets import load_markets
from macro_pulse.models import CalendarSnapshot, MorningBrief, OutputFormat
from macro_pulse.render import (
    emit,
    render_brief_markdown,
    render_brief_table,
    render_calendar_markdown,
    render_calendar_table,
    render_json,
    render_liquidity_markdown,
    render_liquidity_table,
    render_markets_markdown,
    render_markets_table,
    render_tech_markdown,
    render_tech_table,
    render_yields_markdown,
    render_yields_table,
)
from macro_pulse.tech import load_tech
from macro_pulse.watchlist import normalize_preset
from macro_pulse.yields import load_yields

app = typer.Typer(
    name="macro-pulse",
    help="Morning brief for Treasury yields, Fed net liquidity, markets, and the macro calendar.",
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
TechTickersOption = typer.Option(
    None,
    "--tech-tickers",
    help="Comma-separated tech/AI Yahoo symbols. Replaces defaults, or prefix each with + to add.",
)
HealthcareTickersOption = typer.Option(
    None,
    "--healthcare-tickers",
    help="Healthcare Yahoo symbols. Replaces defaults, or prefix each with + to add.",
)
CyberTickersOption = typer.Option(
    None,
    "--cyber-tickers",
    help="Comma-separated cybersecurity Yahoo symbols. Replaces defaults, or + to add.",
)
ChinaTickersOption = typer.Option(
    None,
    "--china-tickers",
    help="Hong Kong China-tech Yahoo symbols. Replaces defaults, or prefix each with + to add.",
)
CountryEtfTickersOption = typer.Option(
    None,
    "--country-etf-tickers",
    help="Country ETF Yahoo symbols. Replaces defaults, or prefix each with + to add.",
)
PresetOption = typer.Option(
    "all",
    "--preset",
    help=(
        "Watchlist preset: all, tech-ai, healthcare, cybersecurity, "
        "china-tech, or country-etfs."
    ),
    case_sensitive=False,
)
WatchlistTickersOption = typer.Option(
    None,
    "--watchlist-tickers",
    help="Comma-separated custom Yahoo symbols to add to the sector watchlist.",
)
TechCustomTickersOption = typer.Option(
    None,
    "--tickers",
    help="Comma-separated custom Yahoo symbols to add to the selected watchlist preset.",
)
TzOption = typer.Option(DEFAULT_TZ, "--tz", help="IANA timezone for the brief timestamp.")
LangOption = typer.Option(
    DEFAULT_LANG,
    "--lang",
    help="Language for HTML/Markdown briefs: en (default) or zh.",
    case_sensitive=False,
)
DashboardOutputOption = typer.Option(
    Path("site"),
    "--output",
    "-o",
    help="Directory for index.html, brief.json, brief.md, calendar.json, and .nojekyll.",
)
DaysOption = typer.Option(
    DEFAULT_CALENDAR_DAYS,
    "--days",
    help="Number of days to include when --from/--to are omitted (default 7).",
)
FromOption = typer.Option(None, "--from", help="Start date YYYY-MM-DD.")
ToOption = typer.Option(None, "--to", help="End date YYYY-MM-DD.")
EarningsCsvOption = typer.Option(
    None,
    "--earnings-csv",
    help="Optional CSV of verified earnings dates (symbol,date,time,timezone,name,source).",
)
VerboseOption = typer.Option(
    False,
    "--verbose",
    "-v",
    help="Show recovered live-calendar fallbacks that used the bundled official schedule.",
)


def _echo_recovered_sources(
    snapshot: CalendarSnapshot | MorningBrief,
    lang: str,
    verbose: bool,
) -> None:
    if not verbose:
        return
    calendar = snapshot.calendar if isinstance(snapshot, MorningBrief) else snapshot
    if calendar is None:
        return
    for source in calendar.recovered_sources:
        typer.echo(t(lang, "warning.calendar.recovered", source=source), err=True)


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


def _validate_lang(lang: str) -> str:
    try:
        return normalize_lang(lang)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc


def _validate_preset(preset: str) -> str:
    try:
        return normalize_preset(preset)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc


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
    tech_tickers: str | None = TechTickersOption,
    healthcare_tickers: str | None = HealthcareTickersOption,
    cyber_tickers: str | None = CyberTickersOption,
    china_tickers: str | None = ChinaTickersOption,
    country_etf_tickers: str | None = CountryEtfTickersOption,
    preset: str = PresetOption,
    watchlist_tickers: str | None = WatchlistTickersOption,
    lang: str = LangOption,
    earnings_csv: Path | None = EarningsCsvOption,
    verbose: bool = VerboseOption,
) -> None:
    """Fetch yields, liquidity, markets, and sector watchlists for a morning brief."""
    try:
        resolve_timezone(tz)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    resolved_lang = _validate_lang(lang)
    resolved_preset = _validate_preset(preset)

    snapshot = asyncio.run(
        load_brief(
            tz_name=tz,
            tickers=tickers,
            tech_tickers=tech_tickers,
            healthcare_tickers=healthcare_tickers,
            cyber_tickers=cyber_tickers,
            china_tickers=china_tickers,
            country_etf_tickers=country_etf_tickers,
            preset=resolved_preset,
            custom_tickers=watchlist_tickers,
            earnings_csv=earnings_csv,
        )
    )
    _echo_recovered_sources(snapshot, resolved_lang, verbose)
    resolved = _validate_format(fmt, allow_html=True)
    emit(
        fmt=resolved,
        table_renderer=lambda console: render_brief_table(snapshot, console),
        markdown_text=render_brief_markdown(snapshot, resolved_lang),
        json_payload=snapshot,
        output=output,
        html_text=render_brief_html(snapshot, resolved_lang) if resolved == "html" else None,
    )
    if resolved == "html" and output is not None:
        publish_dashboard_avatar(output.parent)


@app.command()
def dashboard(
    output: Path = DashboardOutputOption,
    tz: str = TzOption,
    tickers: str | None = TickersOption,
    tech_tickers: str | None = TechTickersOption,
    healthcare_tickers: str | None = HealthcareTickersOption,
    cyber_tickers: str | None = CyberTickersOption,
    china_tickers: str | None = ChinaTickersOption,
    country_etf_tickers: str | None = CountryEtfTickersOption,
    preset: str = PresetOption,
    watchlist_tickers: str | None = WatchlistTickersOption,
    lang: str = LangOption,
    earnings_csv: Path | None = EarningsCsvOption,
) -> None:
    """Write a static GitHub Pages dashboard directory from the live morning brief."""
    try:
        resolve_timezone(tz)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    resolved_lang = _validate_lang(lang)
    resolved_preset = _validate_preset(preset)

    snapshot = asyncio.run(
        load_brief(
            tz_name=tz,
            tickers=tickers,
            tech_tickers=tech_tickers,
            healthcare_tickers=healthcare_tickers,
            cyber_tickers=cyber_tickers,
            china_tickers=china_tickers,
            country_etf_tickers=country_etf_tickers,
            preset=resolved_preset,
            custom_tickers=watchlist_tickers,
            earnings_csv=earnings_csv,
        )
    )
    output.mkdir(parents=True, exist_ok=True)
    (output / "index.html").write_text(
        render_brief_html(snapshot, resolved_lang),
        encoding="utf-8",
    )
    (output / "brief.json").write_text(render_json(snapshot), encoding="utf-8")
    markdown = render_brief_markdown(snapshot, resolved_lang)
    (output / "brief.md").write_text(
        markdown if markdown.endswith("\n") else markdown + "\n",
        encoding="utf-8",
    )
    calendar_payload = snapshot.calendar if snapshot.calendar is not None else {}
    (output / "calendar.json").write_text(render_json(calendar_payload), encoding="utf-8")
    (output / ".nojekyll").write_text("", encoding="utf-8")
    publish_dashboard_avatar(output)
    typer.echo(f"Wrote dashboard to {output}")


@app.command()
def tech(
    tech_tickers: str | None = TechTickersOption,
    healthcare_tickers: str | None = HealthcareTickersOption,
    cyber_tickers: str | None = CyberTickersOption,
    china_tickers: str | None = ChinaTickersOption,
    country_etf_tickers: str | None = CountryEtfTickersOption,
    preset: str = PresetOption,
    tickers: str | None = TechCustomTickersOption,
    fmt: str = FormatOption,
    output: Path | None = OutputOption,
    lang: str = LangOption,
) -> None:
    """Show sector watchlists with price, volume, and Rel Vol."""
    resolved_lang = _validate_lang(lang)
    resolved_preset = _validate_preset(preset)
    snapshot = asyncio.run(
        _with_client(
            lambda client: load_tech(
                client,
                tickers=tech_tickers,
                healthcare_tickers=healthcare_tickers,
                cyber_tickers=cyber_tickers,
                china_tickers=china_tickers,
                country_etf_tickers=country_etf_tickers,
                preset=resolved_preset,
                custom_tickers=tickers,
            )
        )
    )
    emit(
        fmt=_validate_format(fmt),
        table_renderer=lambda console: render_tech_table(snapshot, console),
        markdown_text=render_tech_markdown(snapshot, resolved_lang),
        json_payload=snapshot,
        output=output,
    )


def _parse_cli_date(raw: str | None, flag: str) -> date | None:
    if raw is None:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise typer.BadParameter(f"{flag} must be YYYY-MM-DD") from exc


@app.command()
def calendar(
    fmt: str = FormatOption,
    output: Path | None = OutputOption,
    tz: str = TzOption,
    lang: str = LangOption,
    days: int = DaysOption,
    start: str | None = FromOption,
    end: str | None = ToOption,
    earnings_csv: Path | None = EarningsCsvOption,
    verbose: bool = VerboseOption,
) -> None:
    """List upcoming macro releases and confirmed earnings in ET by default."""
    try:
        resolve_timezone(tz)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    resolved_lang = _validate_lang(lang)
    try:
        snapshot = asyncio.run(
            load_calendar(
                tz_name=tz,
                days=days,
                start=_parse_cli_date(start, "--from"),
                end=_parse_cli_date(end, "--to"),
                earnings_csv=earnings_csv,
            )
        )
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    _echo_recovered_sources(snapshot, resolved_lang, verbose)
    emit(
        fmt=_validate_format(fmt),
        table_renderer=lambda console: render_calendar_table(snapshot, console),
        markdown_text=render_calendar_markdown(snapshot, resolved_lang),
        json_payload=snapshot,
        output=output,
    )


def run() -> None:
    app()
