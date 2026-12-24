"""Browser behavior of the dashboard custom-ticker script."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[1]
_SCRIPT = _REPO / "src" / "macro_pulse" / "dashboard_watchlist.js"
_HARNESS = Path(__file__).resolve().parent / "watchlist_dom_harness.js"


def test_custom_ticker_remove_and_clear_update_storage_url_and_highlights() -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is required to run the dashboard watchlist script")
    result = subprocess.run(
        [node, str(_HARNESS), str(_SCRIPT)],
        check=False,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "ok" in result.stdout
    histogram = next(
        line.removeprefix("macd-histogram ")
        for line in result.stdout.splitlines()
        if line.startswith("macd-histogram ")
    )
    from macro_pulse.indicators import compute_macd

    closes = [100 + index * 0.8 for index in range(40)]
    assert compute_macd(closes).histogram == float(histogram)
