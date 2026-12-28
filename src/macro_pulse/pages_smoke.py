"""Check a built or published macro-pulse dashboard.

The Pages workflow builds once with ``macro-pulse dashboard`` and then runs this
module against the live site. Transient network errors, non-200 responses, and a
snapshot that is not yet this deploy (stale ``generated_at`` or mismatched files)
are retried. A fresh snapshot that is missing sections or valid JSON fails
immediately so a bad publish is visible without waiting out the propagation budget.

``MACRO_PULSE_SMOKE_ATTEMPTS`` overrides the live attempt count (minimum 1).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin

DEFAULT_SITE = "https://macromeina.github.io/macro-pulse/"
DEFAULT_ATTEMPTS = 15
DEFAULT_MAX_AGE = timedelta(hours=6)
_STAMP_SKEW = timedelta(minutes=15)
_FILE_SKEW = timedelta(minutes=15)

INDEX_REQUIRED = (
    "<!DOCTYPE html>",
    "<h1>Macro Pulse</h1>",
    'class="lang-switch"',
    'data-lang="en"',
    'data-lang="zh"',
    'data-i18n="section.yields"',
    'data-i18n="section.liquidity"',
    'data-i18n="section.markets"',
    'data-i18n="section.fx"',
    'data-i18n="section.risk"',
    'data-i18n="section.gold_cycle"',
    'data-i18n="section.polymarket"',
    'id="polymarket"',
    'data-i18n="section.tech"',
    'data-i18n="section.news"',
    'id="risk"',
    'id="gold-cycle"',
    'data-i18n="th.macd"',
    'data-i18n="th.vol_price"',
    'data-i18n="th.volume"',
    'data-i18n="th.rel_vol"',
    'data-i18n="section.highlights"',
    'data-i18n="section.calendar"',
    "data-preset-select",
    "data-custom-input",
    "https://proxy.cors.dev/",
    "https://www.youtube.com/@MacroMeina",
    "https://www.youtube.com/@MacroMeinaCN",
    "https://buymeacoffee.com/macromeina",
    'class="tip-btn"',
    'data-export-copy="risk"',
    'data-export-png="ai-prices"',
    'data-export-panel="tech"',
    'target="_blank"',
    'rel="noopener noreferrer"',
    "Buy me a book",
    "给我买本书",
    "WALCL - WTREGEN - RRPONTSYD",
)

_MARKDOWN_ANY = (
    ("# Macro Pulse Morning Brief", "# Macro Pulse 早报"),
    ("## US Treasury Yield Curve", "## 美国国债收益率曲线"),
    ("## Fed Net Liquidity", "## 美联储净流动性"),
    ("## Cross-Asset Markets", "## 跨资产市场"),
    ("## Major FX Pairs", "## 主要外汇货币对"),
    ("## Sector Watchlists", "## 板块头部股追踪"),
    ("## Upcoming this week", "## 本周关注"),
    ("## Market Risk Thermometer", "## 市场风险温度计"),
    ("## Gold & Dollar Cycle", "## 黄金与美元周期"),
    ("## Macro Prediction Odds (Polymarket)", "## 宏观预测概率 (Polymarket)"),
)

_LIVE_PATHS = {
    "index": "",
    "brief.json": "brief.json",
    "brief.md": "brief.md",
    "calendar.json": "calendar.json",
}
_LOCAL_FILES = {
    "index": "index.html",
    "brief.json": "brief.json",
    "brief.md": "brief.md",
    "calendar.json": "calendar.json",
}
_BRIEF_KEYS = (
    "generated_at",
    "timezone",
    "yields",
    "liquidity",
    "markets",
    "fx",
    "tech",
    "risk",
    "gold_cycle",
    "polymarket",
)
_CALENDAR_KEYS = ("generated_at", "timezone", "start", "end", "events")


class TransientFetch(Exception):
    """A live request failed before a response body was available."""


@dataclass
class SmokeResult:
    ok: bool
    retryable: bool
    errors: list[str]


def delay_seconds(completed_attempt: int) -> float:
    """Backoff after a failed attempt. Fifteen attempts wait a little over 8 minutes."""
    schedule = (5.0, 10.0, 20.0, 30.0)
    if completed_attempt <= len(schedule):
        return schedule[completed_attempt - 1]
    return 45.0


def default_attempts() -> int:
    raw = os.environ.get("MACRO_PULSE_SMOKE_ATTEMPTS", "").strip()
    if not raw:
        return DEFAULT_ATTEMPTS
    try:
        value = int(raw)
    except ValueError:
        return DEFAULT_ATTEMPTS
    return max(1, value)


def normalize_base(raw: str | None) -> str:
    text = (raw or "").strip()
    if not text:
        return DEFAULT_SITE
    return text if text.endswith("/") else f"{text}/"


def join_url(base: str, name: str) -> str:
    root = normalize_base(base)
    if not name:
        return root
    return urljoin(root, name)


def urllib_fetch(url: str, timeout: float = 20.0) -> tuple[int, str]:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "macro-pulse-pages-smoke",
            "Accept": "text/html,application/json,text/markdown,text/plain,*/*",
            "Cache-Control": "no-cache",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
            status = int(getattr(response, "status", 200))
            return status, raw.decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        raw = exc.read() if exc.fp is not None else b""
        return int(exc.code), raw.decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise TransientFetch(str(exc)) from exc


def _parse_timestamp(raw: object) -> datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = f"{text[:-1]}+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


def _is_fresh(when: datetime, now: datetime, max_age: timedelta) -> bool:
    age = now.astimezone(timezone.utc) - when.astimezone(timezone.utc)
    return -_STAMP_SKEW <= age <= max_age


def _close(left: datetime, right: datetime) -> bool:
    delta = left.astimezone(timezone.utc) - right.astimezone(timezone.utc)
    return abs(delta) <= _FILE_SKEW


def validate_index(html: str) -> list[str]:
    errors: list[str] = []
    for snippet in INDEX_REQUIRED:
        if snippet not in html:
            errors.append(f"index is missing {snippet!r}")
    return errors


def validate_markdown(text: str) -> list[str]:
    errors: list[str] = []
    for options in _MARKDOWN_ANY:
        if not any(option in text for option in options):
            errors.append(f"brief.md is missing a heading like {options[0]!r}")
    if "WALCL - WTREGEN - RRPONTSYD" not in text:
        errors.append("brief.md is missing the net-liquidity formula")
    return errors


def _object_payload(body: str, name: str) -> tuple[dict | None, str | None]:
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        return None, f"{name} is not valid JSON"
    if not isinstance(payload, dict):
        return None, f"{name} must be a JSON object"
    return payload, None


def validate_brief(payload: dict) -> list[str]:
    errors: list[str] = []
    for key in _BRIEF_KEYS:
        if key not in payload:
            errors.append(f"brief.json is missing {key}")
    yields = payload.get("yields")
    liquidity = payload.get("liquidity")
    markets = payload.get("markets")
    fx = payload.get("fx")
    tech = payload.get("tech")
    risk = payload.get("risk")
    gold_cycle = payload.get("gold_cycle")
    if not isinstance(yields, dict) or not isinstance(yields.get("rows"), list):
        errors.append("brief.json yields.rows must be a list")
    if not isinstance(liquidity, dict) or not isinstance(liquidity.get("components"), list):
        errors.append("brief.json liquidity.components must be a list")
    if not isinstance(markets, dict) or not isinstance(markets.get("rows"), list):
        errors.append("brief.json markets.rows must be a list")
    if not isinstance(fx, dict) or not isinstance(fx.get("rows"), list):
        errors.append("brief.json fx.rows must be a list")
    if not isinstance(tech, dict) or not isinstance(tech.get("rows"), list):
        errors.append("brief.json tech.rows must be a list")
    if risk is not None and (
        not isinstance(risk, dict) or not isinstance(risk.get("components"), list)
    ):
        errors.append("brief.json risk.components must be a list")
    if gold_cycle is not None and (
        not isinstance(gold_cycle, dict) or not isinstance(gold_cycle.get("history"), list)
    ):
        errors.append("brief.json gold_cycle.history must be a list")
    polymarket = payload.get("polymarket")
    if polymarket is not None and (
        not isinstance(polymarket, dict) or not isinstance(polymarket.get("markets"), list)
    ):
        errors.append("brief.json polymarket.markets must be a list")
    return errors


def validate_calendar(payload: dict) -> list[str]:
    errors: list[str] = []
    for key in _CALENDAR_KEYS:
        if key not in payload:
            errors.append(f"calendar.json is missing {key}")
    if "events" in payload and not isinstance(payload.get("events"), list):
        errors.append("calendar.json events must be a list")
    return errors


def evaluate(
    bodies: dict[str, str],
    *,
    live: bool,
    now: datetime,
    max_age: timedelta = DEFAULT_MAX_AGE,
) -> SmokeResult:
    """Validate published file bodies. Live mode also checks that this deploy is being served."""
    structure: list[str] = []
    propagation: list[str] = []

    index = bodies.get("index", "")
    markdown = bodies.get("brief.md", "")
    structure.extend(validate_index(index))
    structure.extend(validate_markdown(markdown))

    brief, brief_problem = _object_payload(bodies.get("brief.json", ""), "brief.json")
    calendar, calendar_problem = _object_payload(bodies.get("calendar.json", ""), "calendar.json")
    if brief_problem:
        propagation.append(brief_problem)
    if calendar_problem:
        propagation.append(calendar_problem)
    if brief is not None:
        structure.extend(validate_brief(brief))
    if calendar is not None:
        structure.extend(validate_calendar(calendar))

    generated = _parse_timestamp(brief.get("generated_at")) if brief else None
    proven_brief = (
        brief is not None
        and {"yields", "liquidity", "markets", "fx", "tech", "risk"} <= set(brief)
    )
    fresh = False
    if live:
        if generated is None and proven_brief:
            structure.append("brief.json is missing a parseable generated_at")
            fresh = True
        elif generated is not None and _is_fresh(generated, now, max_age):
            fresh = True
            stamp = generated.strftime("%Y-%m-%d %H:%M")
            if stamp not in index:
                propagation.append(
                    f"index is missing brief timestamp {stamp}; files may still be propagating"
                )
            calendar_at = (
                _parse_timestamp(calendar.get("generated_at")) if calendar is not None else None
            )
            if calendar_at is not None and not _close(generated, calendar_at):
                propagation.append("calendar.json timestamp does not match brief.json")
        elif generated is not None:
            propagation.append(
                "brief.json generated_at "
                f"{generated.isoformat()} is outside the {max_age} freshness window"
            )

    errors = [*structure, *propagation]
    if not errors:
        return SmokeResult(True, False, [])
    if not live:
        return SmokeResult(False, False, errors)
    if fresh and structure:
        return SmokeResult(False, False, errors)
    return SmokeResult(False, True, errors)


def check_directory(path: Path, *, now: datetime | None = None) -> SmokeResult:
    """Validate a directory written by ``macro-pulse dashboard``."""
    bodies: dict[str, str] = {}
    missing: list[str] = []
    for key, name in _LOCAL_FILES.items():
        file = path / name
        if not file.is_file():
            missing.append(f"missing {name}")
            continue
        bodies[key] = file.read_text(encoding="utf-8")
    if missing:
        return SmokeResult(False, False, missing)
    moment = now or datetime.now(timezone.utc)
    return evaluate(bodies, live=False, now=moment)


def _attempt(
    base_url: str,
    fetch: Callable[[str], tuple[int, str]],
    *,
    now: datetime,
    max_age: timedelta,
) -> SmokeResult:
    bodies: dict[str, str] = {}
    for key, rel in _LIVE_PATHS.items():
        url = join_url(base_url, rel)
        try:
            status, body = fetch(url)
        except TransientFetch as exc:
            return SmokeResult(False, True, [f"{key} request failed: {exc}"])
        if status != 200:
            return SmokeResult(False, True, [f"{key} returned HTTP {status}"])
        if not body.strip():
            return SmokeResult(False, True, [f"{key} response was empty"])
        bodies[key] = body
    return evaluate(bodies, live=True, now=now, max_age=max_age)


def run_live(
    base_url: str,
    *,
    fetch: Callable[[str], tuple[int, str]] | None = None,
    sleep: Callable[[float], None] | None = None,
    now: Callable[[], datetime] | None = None,
    attempts: int | None = None,
    max_age: timedelta | None = None,
) -> int:
    """Fetch the live site until it looks like this deploy, or the retry budget is spent."""
    fetch_fn = fetch or urllib_fetch
    sleep_fn = sleep or time.sleep
    clock = now or (lambda: datetime.now(timezone.utc))
    total = attempts if attempts is not None else default_attempts()
    total = max(1, total)
    window = max_age if max_age is not None else DEFAULT_MAX_AGE
    base = normalize_base(base_url)
    errors: list[str] = []
    for attempt in range(1, total + 1):
        result = _attempt(base, fetch_fn, now=clock(), max_age=window)
        if result.ok:
            print(f"pages smoke: ok {base}")
            return 0
        errors = result.errors
        summary = "; ".join(errors[:3])
        if not result.retryable or attempt == total:
            print(f"pages smoke failed ({base}): {summary}", file=sys.stderr)
            for item in errors:
                print(f"- {item}", file=sys.stderr)
            return 1
        wait = delay_seconds(attempt)
        print(
            f"pages smoke: attempt {attempt}/{total} retrying in {wait:.0f}s ({summary})",
            file=sys.stderr,
        )
        sleep_fn(wait)
    print(f"pages smoke failed ({base})", file=sys.stderr)
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "target",
        nargs="?",
        default="",
        help="Live site URL, or a dashboard directory when --local is set.",
    )
    parser.add_argument(
        "--local",
        action="store_true",
        help="Validate files on disk instead of fetching the live site.",
    )
    parser.add_argument("--attempts", type=int, default=None)
    parser.add_argument(
        "--max-age-hours",
        type=float,
        default=DEFAULT_MAX_AGE.total_seconds() / 3600,
    )
    args = parser.parse_args(argv)
    if args.local:
        result = check_directory(Path(args.target or "site"))
        if result.ok:
            print(f"pages smoke: ok {args.target or 'site'}")
            return 0
        print("pages smoke failed:", file=sys.stderr)
        for item in result.errors:
            print(f"- {item}", file=sys.stderr)
        return 1
    base = normalize_base(args.target)
    if not (args.target or "").strip():
        print(f"pages smoke: no page URL provided, checking {base}", file=sys.stderr)
    return run_live(
        base,
        attempts=args.attempts,
        max_age=timedelta(hours=args.max_age_hours),
    )


if __name__ == "__main__":
    raise SystemExit(main())
