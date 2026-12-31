"""Execute the dashboard language, preset, and custom-ticker scripts."""

from __future__ import annotations

import json
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

from macro_pulse.html import render_brief_html
from tests.test_html import _sample_brief

HARNESS = Path(__file__).parent / "js" / "run_dashboard.mjs"
PROXY = "https://proxy.cors.dev/https://query1.finance.yahoo.com/v8/finance/chart/"


class _DomBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root: dict = {"tag": "#document", "attrs": {}, "children": []}
        self.stack: list[dict] = [self.root]
        self.scripts: list[str] = []
        self._capture: list[str] | None = None
        self._skip_style = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = {
            "tag": tag,
            "attrs": {key: "" if value is None else value for key, value in attrs},
            "children": [],
        }
        self.stack[-1]["children"].append(node)
        self.stack.append(node)
        if tag == "script":
            script_type = ""
            for key, value in attrs:
                if key == "type" and value:
                    script_type = value
            self._capture = [] if script_type in {"", "text/javascript"} else None
        elif tag == "style":
            self._skip_style += 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._capture is not None:
            self.scripts.append("".join(self._capture))
            self._capture = None
        if tag == "style" and self._skip_style:
            self._skip_style -= 1
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index]["tag"] == tag:
                del self.stack[index:]
                break

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = {
            "tag": tag,
            "attrs": {key: "" if value is None else value for key, value in attrs},
            "children": [],
        }
        self.stack[-1]["children"].append(node)

    def handle_data(self, data: str) -> None:
        if self._capture is not None:
            self._capture.append(data)
            return
        if self._skip_style or not data:
            return
        self.stack[-1]["children"].append(data)


def _payload(html: str) -> dict:
    parser = _DomBuilder()
    parser.feed(html)
    parser.close()
    assert len(parser.scripts) == 5
    assert "macro_pulse_lang" in parser.scripts[0]
    assert "data-yield-curve-data" in parser.scripts[1]
    assert "macro_pulse_sections" in parser.scripts[2]
    assert "https://proxy.cors.dev/" in parser.scripts[3]
    assert "MacroPulseExport" in parser.scripts[4]
    return {"tree": parser.root, "scripts": parser.scripts}


def _run(html: str) -> dict:
    node = shutil.which("node")
    if node is None:
        pytest.fail("Node.js is required to execute the dashboard scripts")
    completed = subprocess.run(
        [node, str(HARNESS)],
        input=json.dumps(_payload(html)),
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
    if not completed.stdout.strip():
        pytest.fail(completed.stderr or "dashboard harness produced no output")
    report = json.loads(completed.stdout)
    assert report["ok"], json.dumps(
        {"errors": report.get("errors"), "stderr": completed.stderr},
        ensure_ascii=False,
        indent=2,
    )
    assert completed.returncode == 0
    return report


def _urls(snapshot: dict) -> list[str]:
    return [item["url"] for item in snapshot["fetches"]]


def _stored_tickers(raw: str | None) -> list[str]:
    if not raw:
        return []
    if raw.startswith("{") or raw.startswith("["):
        payload = json.loads(raw)
        if isinstance(payload, dict):
            return [str(item) for item in payload.get("tickers") or []]
        return [str(item) for item in payload]
    return [part for part in raw.split(",") if part]


def test_dashboard_scripts_toggle_language_presets_and_custom_tickers() -> None:
    report = _run(render_brief_html(_sample_brief()))
    interactive = report["scenarios"]["interactive"]
    initial = interactive["initial"]
    assert initial["lang"] == "en"
    assert initial["yields"] == "US Treasury Yield Curve"
    assert initial["tip"] == "Buy me a book"
    assert initial["tipAria"] == "Buy me a book"
    assert initial["tipHref"] == "https://buymeacoffee.com/macromeina"
    assert initial["tipTarget"] == "_blank"
    assert initial["tipRel"] == "noopener noreferrer"
    assert initial["preset"] == "all"
    assert initial["channelLead"] == "en"
    assert initial["techHidden"] is False
    assert initial["customHidden"] is True
    assert "NVIDIA" in initial["highlights"]
    assert initial["fetches"] == []
    assert interactive["rejected"] == []

    healthcare = interactive["healthcare"]
    assert healthcare["preset"] == "healthcare"
    assert healthcare["techHidden"] is True
    assert healthcare["healthcareHidden"] is False
    assert healthcare["cyberHidden"] is True
    assert "NVIDIA" not in healthcare["highlights"]
    assert "+5.0 bps" in healthcare["highlights"]
    assert "preset=healthcare" in healthcare["search"]

    chinese = interactive["chinese"]
    assert chinese["lang"] == "zh-CN"
    assert chinese["yields"] == "美国国债收益率曲线"
    assert chinese["tip"] == "给我买本书"
    assert chinese["tipAria"] == "给我买本书"
    assert chinese["tipHref"] == "https://buymeacoffee.com/macromeina"
    assert chinese["tipTarget"] == "_blank"
    assert chinese["tipRel"] == "noopener noreferrer"
    assert "每日宏观" in chinese["title"]
    assert chinese["zhPressed"] == "true"
    assert chinese["enPressed"] == "false"
    assert chinese["zhActive"] is True
    assert chinese["channelLead"] == "zh"
    assert chinese["storedLang"] == "zh"
    assert "lang=zh" in chinese["search"]
    assert chinese["preset"] == "healthcare"
    assert "收益率" in chinese["highlights"]

    custom = interactive["custom"]
    assert custom["status"] == "无效代码：bad!"
    assert "&lt;b&gt;AMD&lt;/b&gt;" in custom["table"]
    assert "150.00" in custom["table"]
    assert "量比" in custom["table"]
    assert 'data-col-tip="macd"' in custom["table"]
    assert 'data-col-tip="rel_vol"' in custom["table"]
    assert 'data-col-tip="vol_price"' in custom["table"]
    assert "data-macd-hist-pct=" in custom["table"]
    assert 'data-macd-tip="1"' in custom["table"]
    assert "bad!" in custom["table"]
    assert "仍会保存" in custom["table"]
    assert custom["customHidden"] is False
    assert custom["fetches"][0]["credentials"] == "omit"
    assert _urls(custom) == [f"{PROXY}AMD?range=1y&interval=1d"]
    assert "tickers=AMD" in custom["search"]
    assert "bad%21" in custom["search"] or "bad!" in custom["search"]
    assert _stored_tickers(custom["storedTickers"]) == ["AMD", "bad!"]

    query = report["scenarios"]["query"]
    assert query["lang"] == "zh-CN"
    assert query["tip"] == "给我买本书"
    assert query["preset"] == "cybersecurity"
    assert query["techHidden"] is True
    assert query["cyberHidden"] is False
    assert query["yields"] == "美国国债收益率曲线"
    assert "42.50" in query["table"]
    assert query["status"].startswith("自定义代码从公开的 Yahoo Finance")
    assert "都会保存在这个浏览器里" in query["status"]
    assert not query["status"].startswith("无效代码：")
    assert _urls(query) == [f"{PROXY}SMCI?range=1y&interval=1d"]
    assert query["rejected"] == []

    stored = report["scenarios"]["storage"]
    assert stored["preset"] == "healthcare"
    assert "preset=healthcare" in stored["search"]
    assert "tickers=AMD" in stored["search"]
    assert _urls(stored) == [f"{PROXY}AMD?range=1y&interval=1d"]

    failed = report["scenarios"]["fetchError"]
    assert failed["status"] == "Could not load AMD from Yahoo Finance."
    assert "AMD" in failed["table"]
    assert "N/A" in failed["table"]
    assert _urls(failed) == [f"{PROXY}AMD?range=1y&interval=1d"]
    assert failed["rejected"] == []

    blocked = report["scenarios"]["storageBlocked"]
    assert blocked["lang"] == "zh-CN"
    assert blocked["yields"] == "美国国债收益率曲线"
    assert blocked["storedLang"] is None
    assert blocked["fetches"] == []
    assert blocked["rejected"] == []
