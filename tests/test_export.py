"""Dashboard export hooks, bilingual snapshots, and X-brief serialization."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from macro_pulse.export import (
    DASHBOARD_HOST,
    DASHBOARD_URL,
    EXPORT_PANELS,
    card_rows,
    export_payload,
    format_x_brief,
    panel_snapshot,
)
from macro_pulse.html import render_brief_html
from tests.test_html import _sample_brief

HARNESS = Path(__file__).parent / "js" / "run_export.mjs"
SCRIPT = Path(__file__).resolve().parents[1] / "src" / "macro_pulse" / "dashboard_export.js"


def test_html_export_hooks_on_key_panels() -> None:
    html = render_brief_html(_sample_brief())
    published = html.partition("<script>")[0]
    for panel_id in EXPORT_PANELS:
        assert f'data-export-panel="{panel_id}"' in published
        assert f'data-export-copy="{panel_id}"' in published
        assert f'data-export-png="{panel_id}"' in published
        assert f'data-export-status="{panel_id}"' in published
        assert published.index(f'id="{panel_id}"') < published.index(
            f'data-export-copy="{panel_id}"'
        )
    assert published.count('data-export-copy="') == len(EXPORT_PANELS)
    assert published.count('data-export-png="') == len(EXPORT_PANELS)
    assert 'data-i18n="export.copy"' in published
    assert ">Copy X Brief</button>" in published
    assert 'data-i18n="export.png"' in published
    assert ">Save Card PNG</button>" in published
    assert "cdn." not in html.lower()
    assert "<script src=" not in html
    assert "MacroPulseExport" in html
    assert DASHBOARD_URL in html
    assert DASHBOARD_HOST in html

    chinese = render_brief_html(_sample_brief(), lang="zh")
    zh_published = chinese.partition("<script>")[0]
    assert 'data-i18n="export.copy"' in zh_published
    assert ">复制推文摘要</button>" in zh_published
    assert 'data-i18n="export.png"' in zh_published
    assert ">导出卡片图</button>" in zh_published
    assert 'aria-label="复制本板块推文摘要"' in zh_published


def test_export_payload_and_x_brief_follow_language() -> None:
    brief = _sample_brief()
    payload = export_payload(brief)
    assert payload["url"] == DASHBOARD_URL
    assert set(payload["panels"]) == set(EXPORT_PANELS)
    assert payload["ui"]["en"]["copied"] == "Copied!"
    assert payload["ui"]["zh"]["copied"] == "已复制"

    risk_en = panel_snapshot(brief, "risk", "en")
    risk_zh = panel_snapshot(brief, "risk", "zh")
    assert risk_en["title"] == "Market Risk Thermometer"
    assert "76 / 100" in risk_en["headline"]
    assert "Risk-On" in risk_en["headline"]
    assert risk_zh["title"] == "市场风险温度计"
    assert "风险偏好" in risk_zh["headline"]
    assert risk_en["rows"][0]["value"] == "14.50"
    assert risk_en["rows"][1]["value"] == "3.55%"

    brief_en = format_x_brief(risk_en, "en")
    brief_zh = format_x_brief(risk_zh, "zh")
    assert brief_en.startswith("Macro Pulse · Market Risk Thermometer")
    assert "VIX 14.50 (Calm)" in brief_en
    assert "US HY credit spread 3.55% (Elevated)" in brief_en
    assert DASHBOARD_URL in brief_en
    assert "(ET)" in brief_en
    assert brief_zh.startswith("Macro Pulse · 市场风险温度计")
    assert "加密恐惧贪婪 62 (贪婪)" in brief_zh
    assert "（美东）" in brief_zh

    ai_en = format_x_brief(panel_snapshot(brief, "ai-prices", "en"), "en")
    assert "AI Token Prices" in ai_en
    assert "Closed-source:" in ai_en
    assert "Open-source:" in ai_en
    ai_zh = format_x_brief(panel_snapshot(brief, "ai-prices", "zh"), "zh")
    assert "AI Token 价格" in ai_zh
    assert "闭源:" in ai_zh

    tech_en = panel_snapshot(brief, "tech", "en")
    assert tech_en["rows"][0]["label"] == "NVIDIA"
    tech_brief = format_x_brief(tech_en, "en")
    assert "Sector Watchlists" in tech_brief
    assert "NVIDIA" in tech_brief
    tech_zh = format_x_brief(panel_snapshot(brief, "tech", "zh"), "zh")
    assert "板块头部股追踪" in tech_zh
    assert "英伟达" in tech_zh or "NVIDIA" in tech_zh

    yields = format_x_brief(panel_snapshot(brief, "yields", "en"), "en")
    assert "US Treasury Yield Curve" in yields
    assert "10Y" in yields
    fx = format_x_brief(panel_snapshot(brief, "fx", "zh"), "zh")
    assert "主要外汇货币对" in fx
    assert "USD/JPY" in fx
    assert "157.42" in fx

    rows = card_rows(tech_en)
    assert 1 <= len(rows) <= 12
    assert rows[0]["label"] == "NVIDIA"


def test_missing_panel_data_still_serializes() -> None:
    brief = _sample_brief(missing=True)
    risk = panel_snapshot(brief, "risk", "en")
    text = format_x_brief(risk, "en")
    assert "N/A" in text
    assert "Unavailable" in risk["headline"]
    fx = format_x_brief(panel_snapshot(brief, "fx", "zh"), "zh")
    assert "暂无" in fx
    yields = format_x_brief(panel_snapshot(brief, "yields", "en"), "en")
    assert "N/A" in yields


def test_export_payload_escapes_untrusted_labels() -> None:
    html = render_brief_html(_sample_brief(hostile=True))
    assert "<script>alert(1)</script>" not in html
    payload = export_payload(_sample_brief(hostile=True))
    encoded = json.dumps(payload, ensure_ascii=False)
    assert "NVIDIA <chip>" in encoded
    assert "\\u003c" in html or "NVIDIA \\u003cchip>" in html


def test_javascript_x_brief_matches_python_serialization() -> None:
    node = shutil.which("node")
    if node is None:
        pytest.fail("Node.js is required to execute the dashboard export script")
    brief = _sample_brief()
    payload = export_payload(brief)
    script = SCRIPT.read_text(encoding="utf-8")
    completed = subprocess.run(
        [node, str(HARNESS)],
        input=json.dumps({"script": script, "cfg": payload}),
        text=True,
        capture_output=True,
        timeout=20,
        check=False,
    )
    if not completed.stdout.strip():
        pytest.fail(completed.stderr or "export harness produced no output")
    report = json.loads(completed.stdout)
    assert report["ok"], json.dumps(report, ensure_ascii=False, indent=2)
    assert completed.returncode == 0
    assert report["langs"]["en"] == "en"
    assert report["langs"]["zh"] == "zh"
    for lang in ("en", "zh"):
        for panel_id in EXPORT_PANELS:
            expected = format_x_brief(panel_snapshot(brief, panel_id, lang), lang)
            actual = report["briefs"][lang][panel_id]
            assert actual == expected, (panel_id, lang, actual, expected)
