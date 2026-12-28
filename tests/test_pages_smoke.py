"""Post-deploy smoke checks for the Pages dashboard files."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from typer.testing import CliRunner

from macro_pulse.cli import app
from macro_pulse.pages_smoke import (
    DEFAULT_ATTEMPTS,
    DEFAULT_MAX_AGE,
    DEFAULT_SITE,
    INDEX_REQUIRED,
    TransientFetch,
    check_directory,
    delay_seconds,
    evaluate,
    join_url,
    main,
    normalize_base,
    run_live,
    validate_markdown,
)

runner = CliRunner()


def _stamp(when: datetime) -> str:
    return when.strftime("%Y-%m-%d %H:%M")


def _index(when: datetime) -> str:
    hooks = "\n".join(INDEX_REQUIRED)
    return f"{hooks}\n<p>{_stamp(when)} EST</p>\n"


def _markdown() -> str:
    return "\n".join(
        [
            "# Macro Pulse Morning Brief",
            "## US Treasury Yield Curve",
            "## Fed Net Liquidity & Funding",
            "- Formula: `WALCL - WTREGEN - RRPONTSYD`",
            "## Cross-Asset Markets",
            "## Major FX Pairs",
            "## Sector Watchlists",
            "## Upcoming this week",
            "## Market Risk Thermometer",
            "## Gold & Dollar Cycle",
            "## Macro Prediction Odds (Polymarket)",
            "",
        ]
    )


def _chinese_markdown() -> str:
    return "\n".join(
        [
            "# Macro Pulse 早报",
            "## 美国国债收益率曲线",
            "## 美联储净流动性与资金面",
            "- 公式: `WALCL - WTREGEN - RRPONTSYD`",
            "## 跨资产市场",
            "## 主要外汇货币对",
            "## 板块头部股追踪",
            "## 本周关注",
            "## 市场风险温度计",
            "## 黄金与美元周期",
            "## 宏观预测概率 (Polymarket)",
            "",
        ]
    )


def _brief(when: datetime) -> str:
    return json.dumps(
        {
            "generated_at": when.isoformat(),
            "timezone": "America/New_York",
            "yields": {"rows": []},
            "liquidity": {"components": []},
            "markets": {"rows": []},
            "fx": {"rows": []},
            "tech": {"rows": []},
            "risk": {"components": []},
            "gold_cycle": {"history": []},
            "polymarket": {"markets": []},
        }
    )


def _calendar(when: datetime) -> str:
    return json.dumps(
        {
            "generated_at": when.isoformat(),
            "timezone": "America/New_York",
            "start": "2026-12-21",
            "end": "2026-12-28",
            "events": [],
        }
    )


def _bodies(when: datetime, *, markdown: str | None = None) -> dict[str, str]:
    return {
        "index": _index(when),
        "brief.json": _brief(when),
        "brief.md": markdown if markdown is not None else _markdown(),
        "calendar.json": _calendar(when),
    }


def test_pages_workflow_keeps_schedule_and_single_snapshot_build() -> None:
    workflow = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "pages.yml"
    text = workflow.read_text(encoding="utf-8")
    assert 'cron: "55 9 * * *"' in text
    assert 'cron: "15 16 * * *"' in text
    assert text.count('timezone: "America/New_York"') == 2
    assert 'cron: "0 12 * * 1-5"' not in text
    assert 'cron: "0 22 * * 1-5"' not in text
    assert 'cron: "0 14 * * 6"' not in text
    assert "cancel-in-progress: false" in text
    assert "macro-pulse dashboard --output site" in text
    assert "python -m macro_pulse.pages_smoke --local site" in text
    assert 'python -m macro_pulse.pages_smoke "${{ needs.deploy.outputs.page_url }}"' in text
    assert "macro-pulse brief --format" not in text


def test_retry_budget_covers_pages_propagation() -> None:
    waits = [delay_seconds(attempt) for attempt in range(1, DEFAULT_ATTEMPTS)]
    assert waits[:4] == [5.0, 10.0, 20.0, 30.0]
    assert waits[4:] == [45.0] * (DEFAULT_ATTEMPTS - 5)
    assert sum(waits) >= 8 * 60


def test_normalize_base_and_join_published_files() -> None:
    assert normalize_base("") == DEFAULT_SITE
    assert normalize_base("https://example.test/macro-pulse") == "https://example.test/macro-pulse/"
    base = "https://macromeina.github.io/macro-pulse"
    assert join_url(base, "") == "https://macromeina.github.io/macro-pulse/"
    assert join_url(base, "brief.json") == "https://macromeina.github.io/macro-pulse/brief.json"


def test_live_snapshot_passes_and_chinese_markdown_is_accepted() -> None:
    now = datetime(2026, 12, 21, 18, 5, tzinfo=timezone.utc)
    result = evaluate(_bodies(now), live=True, now=now)
    assert result.ok, result.errors
    chinese = evaluate(_bodies(now, markdown=_chinese_markdown()), live=True, now=now)
    assert chinese.ok, chinese.errors
    assert validate_markdown(_chinese_markdown()) == []


def test_fresh_structural_problem_is_not_retried() -> None:
    now = datetime(2026, 12, 21, 18, 5, tzinfo=timezone.utc)
    bodies = _bodies(now)
    payload = json.loads(bodies["brief.json"])
    del payload["yields"]
    bodies["brief.json"] = json.dumps(payload)
    result = evaluate(bodies, live=True, now=now)
    assert not result.ok
    assert result.retryable is False
    assert any("yields" in item for item in result.errors)

    sleeps: list[float] = []

    def fetch(url: str) -> tuple[int, str]:
        name = "index" if url.rstrip("/").endswith("macro-pulse") else url.rsplit("/", 1)[-1]
        key = "index" if name == "macro-pulse" else name
        return 200, bodies[key]

    code = run_live(
        "https://example.test/macro-pulse/",
        fetch=fetch,
        sleep=sleeps.append,
        now=lambda: now,
        attempts=5,
    )
    assert code == 1
    assert sleeps == []


def test_stale_or_failed_fetches_retry_then_pass() -> None:
    fresh_at = datetime(2026, 12, 21, 22, 5, tzinfo=timezone.utc)
    stale_at = fresh_at - timedelta(hours=12)
    fresh = _bodies(fresh_at)
    stale = _bodies(stale_at)
    state = {"n": 0}

    def fetch(url: str) -> tuple[int, str]:
        state["n"] += 1
        if state["n"] == 1:
            raise TransientFetch("timed out")
        if state["n"] == 2:
            return 404, "not yet"
        name = "index" if url.endswith("/") else url.rsplit("/", 1)[-1]
        bundle = stale if state["n"] <= 6 else fresh
        # Attempts 1 and 2 stop on the first file. Attempt 3 fetches four stale files
        # (calls 3-6). Attempt 4 fetches the fresh files.
        return 200, bundle[name if name != "macro-pulse" else "index"]

    sleeps: list[float] = []
    code = run_live(
        "https://example.test/macro-pulse/",
        fetch=fetch,
        sleep=sleeps.append,
        now=lambda: fresh_at,
        attempts=6,
        max_age=DEFAULT_MAX_AGE,
    )
    assert code == 0
    assert sleeps == [5.0, 10.0, 20.0]


def test_invalid_json_and_stamp_mismatch_stay_retryable() -> None:
    now = datetime(2026, 12, 21, 18, 5, tzinfo=timezone.utc)
    bodies = _bodies(now)
    bodies["brief.json"] = "<html>not json</html>"
    invalid = evaluate(bodies, live=True, now=now)
    assert invalid.retryable is True

    bodies = _bodies(now)
    bodies["index"] = bodies["index"].replace(_stamp(now), "1999-01-01 00:00")
    skewed = evaluate(bodies, live=True, now=now)
    assert skewed.retryable is True
    assert any("timestamp" in item for item in skewed.errors)


def test_local_dashboard_directory_matches_smoke_contract(mocked_upstreams, tmp_path: Path) -> None:
    site = tmp_path / "site"
    built = runner.invoke(app, ["dashboard", "--output", str(site)])
    assert built.exit_code == 0, built.output
    result = check_directory(site)
    assert result.ok, result.errors

    calendar_cmd = runner.invoke(app, ["calendar", "--format", "json"])
    assert calendar_cmd.exit_code == 0, calendar_cmd.output
    published = json.loads((site / "calendar.json").read_text(encoding="utf-8"))
    standalone = json.loads(calendar_cmd.output)
    assert set(published) == set(standalone)
    assert isinstance(published["events"], list)

    code = main(["--local", str(site)])
    assert code == 0
    assert main(["--local", str(tmp_path / "missing")]) == 1


def test_live_smoke_reads_a_local_server(tmp_path: Path) -> None:
    when = datetime.now(timezone.utc).replace(microsecond=0)
    files = {
        "index.html": _index(when).encode(),
        "brief.json": _brief(when).encode(),
        "brief.md": _markdown().encode(),
        "calendar.json": _calendar(when).encode(),
    }

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0]
            name = "index.html" if path in {"/", "/index.html"} else path.lstrip("/")
            body = files.get(name)
            if body is None:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        code = main([f"http://127.0.0.1:{port}/", "--attempts", "2"])
    finally:
        server.shutdown()
        thread.join(timeout=5)
    assert code == 0
