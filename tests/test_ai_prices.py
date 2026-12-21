"""AI token prices: catalog parsing, failure, and dashboard copy."""

from __future__ import annotations

import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo

import respx
from httpx import Response

from macro_pulse.ai_prices import (
    TRACKED_MODELS,
    is_base_listing,
    load_ai_prices,
    per_token_to_per_million,
    prices_from_payload,
    unavailable_prices,
)
from macro_pulse.brief import load_brief
from macro_pulse.constants import OPENROUTER_MODELS_PAGE, OPENROUTER_MODELS_URL
from macro_pulse.html import render_brief_html
from macro_pulse.http import build_async_client
from macro_pulse.models import (
    LiquiditySnapshot,
    MarketsSnapshot,
    MorningBrief,
    YieldCurveSnapshot,
)
from macro_pulse.render import render_ai_prices_markdown, render_brief_markdown
from tests.conftest import mock_all_upstreams

WHEN = datetime(2026, 12, 21, 23, 40, tzinfo=ZoneInfo("America/New_York"))

# Trimmed from the public catalog on 21 Dec 2026. Batch, TEE, and ~ alias rows
# are decoys and must not be priced.
CATALOG = {
    "data": [
        {
            "id": "anthropic/claude-opus-5.6",
            "name": "Anthropic: Claude Opus 5.6",
            "is_open_weight": False,
            "pricing": {"prompt": "0.000004", "completion": "0.00002"},
        },
        {
            "id": "anthropic/claude-opus-5.6:batch",
            "pricing": {"prompt": "0.000001", "completion": "0.000005"},
        },
        {
            "id": "anthropic/claude-fable-5.2",
            "pricing": {"prompt": "0.000008", "completion": "0.00004"},
        },
        {
            "id": "openai/gpt-6.3-astra",
            "pricing": {"prompt": "0.000008", "completion": "0.00004"},
        },
        {
            "id": "openai/gpt-6.3-astra:batch",
            "pricing": {"prompt": "0.000004", "completion": "0.00002"},
        },
        {
            "id": "anthropic/claude-sonnet-5.6",
            "pricing": {"prompt": "0.000002", "completion": "0.00001"},
        },
        {
            "id": "google/gemini-4-neon",
            "pricing": {"prompt": "0.000003", "completion": "0.000015"},
        },
        {
            "id": "~google/gemini-neon-latest",
            "pricing": {"prompt": "0.000001", "completion": "0.000001"},
        },
        {
            "id": "moonshotai/kimi-k3.1-pro",
            "is_open_weight": True,
            "hugging_face_id": "moonshotai/Kimi-K3.1-Pro",
            "pricing": {"prompt": "0.0000002298", "completion": "0.000008991"},
        },
        {
            "id": "moonshotai/kimi-k3.1-pro:tee",
            "pricing": {"prompt": "0.000004", "completion": "0.00002"},
        },
        {
            "id": "~moonshotai/kimi-pro-latest",
            "pricing": {"prompt": "0.0000001", "completion": "0.0000001"},
        },
        {
            "id": "deepseek/deepseek-v4.1-flash-1214",
            "pricing": {"prompt": "0.000000034", "completion": "0.0000006"},
        },
        {
            "id": "deepseek/deepseek-v4.1-flash",
            "pricing": {"prompt": "0.00000013", "completion": "0.00000059"},
        },
        {
            "id": "mistralai/mistral-5-flash",
            "pricing": {"prompt": "0.000000084", "completion": "0.00000024"},
        },
        {
            "id": "amazon/ergo-1.0",
            "pricing": {"prompt": "0.000001", "completion": "0.000003"},
        },
        {
            "id": "amazon/ergo-1.0:free",
            "pricing": {"prompt": "0", "completion": "0"},
        },
        {
            "id": "mistralai/mistral-5-nano",
            "pricing": {"prompt": "0.000000042", "completion": "0.00000012"},
        },
    ]
}

EXPECTED = {
    "claude-opus-5.6": ("4.00", "20.00"),
    "claude-fable-5.2": ("8.00", "40.00"),
    "gpt-6.3-astra": ("8.00", "40.00"),
    "claude-sonnet-5.6": ("2.00", "10.00"),
    "gemini-4-neon": ("3.00", "15.00"),
    "kimi-k3.1-pro": ("0.2298", "8.991"),
    "deepseek-v4.1-flash-1214": ("0.034", "0.60"),
    "mistral-5-flash": ("0.084", "0.24"),
    "amazon-ergo": ("1.00", "3.00"),
    "mistral-5-nano": ("0.042", "0.12"),
}


def test_tracked_lists_are_five_and_five() -> None:
    closed = [model for model in TRACKED_MODELS if model.group == "closed"]
    opened = [model for model in TRACKED_MODELS if model.group == "open"]
    assert len(closed) == 5
    assert len(opened) == 5
    assert len({model.openrouter_id for model in TRACKED_MODELS}) == 10
    assert all(is_base_listing(model.openrouter_id) for model in TRACKED_MODELS)


def test_base_listing_skips_variants_and_aliases() -> None:
    assert is_base_listing("openai/gpt-6.3-astra")
    assert not is_base_listing("openai/gpt-6.3-astra:batch")
    assert not is_base_listing("deepseek/deepseek-v4.1-flash-1214:tee")
    assert not is_base_listing("amazon/ergo-1.0:free")
    assert not is_base_listing("~moonshotai/kimi-pro-latest")
    assert not is_base_listing("moonshotai/~kimi-pro-latest")


def test_per_token_conversion_keeps_real_zero_and_rejects_junk() -> None:
    assert per_token_to_per_million("0") == "0.00"
    assert per_token_to_per_million("0.000004") == "4.00"
    assert per_token_to_per_million("0.0000002298") == "0.2298"
    assert per_token_to_per_million("-0.000001") is None
    assert per_token_to_per_million("nope") is None
    assert per_token_to_per_million(None) is None
    assert per_token_to_per_million("") is None
    assert per_token_to_per_million("0.0000000000000001") is None


def test_catalog_uses_base_rates_and_leaves_missing_models_blank() -> None:
    payload = {
        "data": [row for row in CATALOG["data"] if row["id"] != "mistralai/mistral-5-nano"]
    }
    snapshot = prices_from_payload(payload, fetched_at=WHEN)
    assert snapshot.warnings == []
    assert snapshot.fetched_at == WHEN
    assert snapshot.source_url == OPENROUTER_MODELS_PAGE
    by_key = {row.key: row for row in snapshot.rows}
    assert set(by_key) == set(EXPECTED)
    for key, (prompt, completion) in EXPECTED.items():
        row = by_key[key]
        if key == "mistral-5-nano":
            assert row.input_usd_per_million is None
            assert row.output_usd_per_million is None
            continue
        assert (row.input_usd_per_million, row.output_usd_per_million) == (prompt, completion)
    assert by_key["claude-opus-5.6"].group == "closed"
    assert by_key["kimi-k3.1-pro"].group == "open"
    assert by_key["deepseek-v4.1-flash-1214"].input_usd_per_million != "0.13"


def test_partial_price_is_unavailable() -> None:
    payload = {
        "data": [
            {
                "id": "anthropic/claude-opus-5.6",
                "pricing": {"prompt": "0.000004"},
            }
        ]
    }
    snapshot = prices_from_payload(payload, fetched_at=WHEN)
    opus = next(row for row in snapshot.rows if row.key == "claude-opus-5.6")
    assert opus.input_usd_per_million is None
    assert opus.output_usd_per_million is None


def test_malformed_payload_is_a_failed_fetch() -> None:
    snapshot = prices_from_payload({"error": "nope"}, fetched_at=WHEN)
    assert snapshot.fetched_at is None
    assert snapshot.warnings[0].i18n_key == "warning.ai_prices"
    assert all(row.input_usd_per_million is None for row in snapshot.rows)
    assert len(snapshot.rows) == 10


def test_load_ai_prices_from_mocked_catalog(monkeypatch) -> None:
    monkeypatch.setattr("macro_pulse.http.HTTP_RETRIES", 0)

    async def _load():
        async with build_async_client() as client:
            return await load_ai_prices(client, fetched_at=WHEN)

    with respx.mock(assert_all_called=False) as router:
        router.get(OPENROUTER_MODELS_URL).mock(return_value=Response(200, json=CATALOG))
        snapshot = asyncio.run(_load())
    kimi = next(row for row in snapshot.rows if row.key == "kimi-k3.1-pro")
    assert kimi.input_usd_per_million == "0.2298"
    assert kimi.output_usd_per_million == "8.991"


def test_load_ai_prices_http_failure_invents_nothing(monkeypatch) -> None:
    monkeypatch.setattr("macro_pulse.http.HTTP_RETRIES", 0)

    async def _load():
        async with build_async_client() as client:
            return await load_ai_prices(client, fetched_at=WHEN)

    with respx.mock(assert_all_called=False) as router:
        router.get(OPENROUTER_MODELS_URL).mock(return_value=Response(503, text="down"))
        snapshot = asyncio.run(_load())
    assert snapshot.fetched_at is None
    assert snapshot.warnings[0].source == "OpenRouter"
    assert all(row.input_usd_per_million is None for row in snapshot.rows)
    assert all(row.output_usd_per_million is None for row in snapshot.rows)


def test_brief_still_builds_when_price_fetch_fails(monkeypatch, mocked_upstreams) -> None:
    monkeypatch.setattr("macro_pulse.http.HTTP_RETRIES", 0)
    mocked_upstreams.reset()
    mock_all_upstreams(mocked_upstreams, fail_openrouter=True)

    brief = asyncio.run(load_brief(tz_name="America/New_York"))
    assert brief.yields.curve_status == "Normal"
    assert brief.liquidity.net_liquidity_billions == 5890.0
    assert brief.ai_prices.fetched_at is None
    assert brief.ai_prices.warnings[0].i18n_key == "warning.ai_prices"
    assert all(row.input_usd_per_million is None for row in brief.ai_prices.rows)

    html = render_brief_html(brief)
    section = html.split('id="ai-prices"', 1)[1].split("</section>", 1)[0]
    assert "Claude Opus 5.6" in section
    assert "Kimi K3.1 Pro" in section
    assert "$" not in section
    assert "Prices unavailable for this build." in section
    assert "HTTPStatusError" not in html
    assert "503" not in section

    zh = render_brief_html(brief, lang="zh")
    zh_section = zh.split('id="ai-prices"', 1)[1].split("</section>", 1)[0]
    assert "闭源" in zh_section
    assert "开源" in zh_section
    assert "暂无" in zh_section
    assert "本次构建未能获取价格。" in zh_section
    assert "$" not in zh_section


def _brief_with_prices() -> MorningBrief:
    snapshot = prices_from_payload(CATALOG, fetched_at=WHEN)
    return MorningBrief(
        generated_at=WHEN,
        timezone="America/New_York",
        yields=YieldCurveSnapshot(),
        liquidity=LiquiditySnapshot(),
        markets=MarketsSnapshot(),
        ai_prices=snapshot,
    )


def test_dashboard_section_is_bilingual_and_credits_openrouter() -> None:
    brief = _brief_with_prices()
    html = render_brief_html(brief)
    assert 'id="ai-prices"' in html
    assert 'data-i18n="section.ai_prices"' in html
    assert 'data-i18n="ai.group.closed">Closed-source</h3>' in html
    assert 'data-i18n="ai.group.open">Open-source</h3>' in html
    assert 'data-ai-model="claude-opus-5.6"' in html
    assert "$4.00" in html
    assert "$20.00" in html
    assert "$0.2298" in html
    assert "$8.991" in html
    assert "https://openrouter.ai/models" in html
    assert "2026-12-21 23:40" in html
    assert "Artificial Analysis Intelligence Index v5.1" in html

    zh = render_brief_html(brief, lang="zh")
    assert 'data-i18n="ai.group.closed">闭源</h3>' in zh
    assert 'data-i18n="ai.group.open">开源</h3>' in zh
    assert "输入 / 百万" in zh
    assert "输出 / 百万" in zh
    assert "$4.00" in zh
    assert "获取于" in zh


def test_markdown_and_default_unavailable_list() -> None:
    brief = _brief_with_prices()
    markdown = render_brief_markdown(brief, "en")
    assert "## AI Token Prices" in markdown
    assert "### Closed-source" in markdown
    assert "### Open-source" in markdown
    assert "| Anthropic | Claude Opus 5.6 | $4.00 | $20.00 |" in markdown
    assert "OpenRouter" in markdown
    assert "2026-12-21 23:40" in markdown

    zh = render_ai_prices_markdown(brief.ai_prices, "zh", brief.timezone)
    assert "## AI Token 价格" in zh
    assert "### 闭源" in zh
    assert "### 开源" in zh
    assert "| Moonshot AI | Kimi K3.1 Pro | $0.2298 | $8.991 |" in zh

    empty = render_ai_prices_markdown(unavailable_prices(), "en")
    assert "Prices unavailable for this build." in empty
    assert "Claude Opus 5.6" in empty
    assert "$" not in empty.split("OpenRouter", 1)[-1]
