"""Company profile catalog, quoteSummary parsing, and baked popup data."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest
import respx
from httpx import Response

from macro_pulse.constants import (
    CHINA_TECH_TICKERS,
    COUNTRY_ETF_TICKERS,
    CYBER_TICKERS,
    HEALTHCARE_TICKERS,
    TECH_TICKERS,
)
from macro_pulse.http import build_async_client
from macro_pulse.models import TechRow
from macro_pulse.profiles import (
    build_profile,
    dashboard_profile_map,
    load_catalog,
    load_company_profiles,
    parse_quote_summary,
)


def _equity_payload() -> dict:
    return {
        "quoteSummary": {
            "result": [
                {
                    "assetProfile": {
                        "sector": "Technology",
                        "industry": "Semiconductors",
                        "longBusinessSummary": "Ignored long blurb",
                    },
                    "financialData": {
                        "financialCurrency": "CNY",
                        "totalRevenue": {"raw": 802_950_021_120, "fmt": "802.95B"},
                        "profitMargins": {"raw": 0.2939, "fmt": "29.39%"},
                    },
                    "defaultKeyStatistics": {
                        "netIncomeToCommon": {"raw": 235_986_993_152, "fmt": "235.99B"},
                        "mostRecentQuarter": {"raw": 1792886400, "fmt": "2026-10-25"},
                        "profitMargins": {"raw": 0.1, "fmt": "10.00%"},
                    },
                    "summaryDetail": {
                        "marketCap": {"raw": 3_146_209_820_672, "fmt": "3.15T"},
                        "trailingPE": {"raw": 12.33757, "fmt": "12.34"},
                        "totalAssets": {},
                    },
                    "price": {
                        "currency": "HKD",
                        "quoteType": "EQUITY",
                        "marketCap": {"fmt": "should-not-win"},
                    },
                    "fundProfile": {},
                }
            ],
            "error": None,
        }
    }


def _etf_payload(*, assets: float | None = 458_473_344) -> dict:
    detail: dict = {"marketCap": {}, "trailingPE": {"raw": 2.49, "fmt": "2.49"}}
    if assets is not None:
        detail["totalAssets"] = {"raw": assets, "fmt": "458.47M"}
    return {
        "quoteSummary": {
            "result": [
                {
                    "assetProfile": {"longBusinessSummary": "Tracks Peru."},
                    "financialData": {},
                    "defaultKeyStatistics": {
                        "fundFamily": "iShares",
                        "totalAssets": {},
                        "trailingPE": {"raw": 99},
                    },
                    "summaryDetail": detail,
                    "price": {"currency": "USD", "quoteType": "ETF", "marketCap": {}},
                    "fundProfile": {
                        "family": "iShares",
                        "feesExpensesInvestment": {
                            "annualReportExpenseRatio": {"raw": 0.0059, "fmt": "0.59%"},
                            "totalNetAssets": {"raw": 16214.08, "fmt": "16,214.08"},
                        },
                    },
                }
            ],
            "error": None,
        }
    }


def test_catalog_covers_every_watchlist_name() -> None:
    catalog = load_catalog()
    equities = [
        symbol
        for symbol, _label in (
            *TECH_TICKERS,
            *HEALTHCARE_TICKERS,
            *CYBER_TICKERS,
            *CHINA_TECH_TICKERS,
        )
    ]
    etfs = [symbol for symbol, _label in COUNTRY_ETF_TICKERS]
    assert set(catalog) == set(equities) | set(etfs)
    for symbol in equities:
        assert catalog[symbol]["kind"] == "equity"
    for symbol in etfs:
        assert catalog[symbol]["kind"] == "etf"
    for entry in catalog.values():
        assert len(entry["en"]) > 40
        assert len(entry["zh"]) > 8
        assert entry["en"] != entry["zh"]
        assert "市值" not in entry["zh"]


def test_parse_equity_keeps_listing_and_reporting_currencies() -> None:
    facts = parse_quote_summary(_equity_payload())
    assert facts is not None
    assert facts.quote_type == "EQUITY"
    assert facts.sector == "Technology"
    assert facts.industry == "Semiconductors"
    assert facts.price_currency == "HKD"
    assert facts.financial_currency == "CNY"
    assert facts.market_cap == pytest.approx(3_146_209_820_672)
    assert facts.revenue == pytest.approx(802_950_021_120)
    assert facts.net_income == pytest.approx(235_986_993_152)
    assert facts.profit_margin == pytest.approx(0.2939)
    assert facts.trailing_pe == pytest.approx(12.33757)
    assert facts.fund_assets is None
    assert facts.fundamentals_as_of is not None
    assert facts.fundamentals_as_of.isoformat() == "2026-10-25"


def test_parse_ignores_display_strings_when_raw_is_missing() -> None:
    payload = _equity_payload()
    block = payload["quoteSummary"]["result"][0]
    block["summaryDetail"]["marketCap"] = {"fmt": "3.15T"}
    block["financialData"]["totalRevenue"] = {"fmt": "802.95B"}
    block["defaultKeyStatistics"]["netIncomeToCommon"] = {}
    block["summaryDetail"]["trailingPE"] = {}
    block["financialData"]["profitMargins"] = {}
    block["defaultKeyStatistics"]["profitMargins"] = {"fmt": "29.39%"}
    facts = parse_quote_summary(payload)
    assert facts is not None
    assert facts.market_cap is None
    assert facts.revenue is None
    assert facts.net_income is None
    assert facts.trailing_pe is None
    assert facts.profit_margin is None


def test_parse_etf_uses_total_assets_not_the_fee_table_figure() -> None:
    facts = parse_quote_summary(_etf_payload())
    assert facts is not None
    assert facts.quote_type == "ETF"
    assert facts.fund_family == "iShares"
    assert facts.fund_assets == pytest.approx(458_473_344)
    assert facts.expense_ratio == pytest.approx(0.0059)
    assert facts.market_cap is None
    assert facts.revenue is None
    assert facts.net_income is None
    assert facts.profit_margin is None
    assert facts.trailing_pe is None

    missing_assets = parse_quote_summary(_etf_payload(assets=None))
    assert missing_assets is not None
    assert missing_assets.fund_assets is None


def test_parse_empty_or_error_payload_returns_none() -> None:
    assert parse_quote_summary({}) is None
    assert parse_quote_summary({"quoteSummary": {"result": [], "error": None}}) is None
    assert (
        parse_quote_summary(
            {"quoteSummary": {"result": None, "error": {"description": "No data"}}}
        )
        is None
    )


def test_unknown_instrument_does_not_invent_equity_figures() -> None:
    payload = _equity_payload()
    payload["quoteSummary"]["result"][0]["price"]["quoteType"] = None
    facts = parse_quote_summary(payload)
    assert facts is not None
    assert facts.quote_type is None
    assert facts.market_cap is None
    assert facts.revenue is None
    profile = build_profile("EPU", load_catalog()["EPU"], facts, None)
    assert profile.kind == "etf"
    assert profile.market_cap is None
    assert profile.fund_assets is None
    assert "Peruvian" in profile.description_en


def test_dashboard_map_includes_catalog_blurbs_and_null_figures() -> None:
    payload = dashboard_profile_map([])
    nvda = payload["NVDA"]
    epu = payload["EPU"]
    assert nvda["kind"] == "equity"
    assert "graphics processors" in nvda["descriptionEn"]
    assert "英伟达" in nvda["descriptionZh"]
    assert nvda["marketCap"] is None
    assert nvda["revenue"] is None
    assert epu["kind"] == "etf"
    assert epu["fundAssets"] is None
    assert "秘鲁" in epu["descriptionZh"]


def test_load_company_profiles_reads_quote_summary() -> None:
    async def _run():
        with respx.mock(assert_all_called=False) as router:
            router.get("https://fc.yahoo.com").mock(return_value=Response(200, text="ok"))
            router.get("https://query1.finance.yahoo.com/v1/test/getcrumb").mock(
                return_value=Response(200, text="crumb")
            )
            router.get(url__regex=r".*/quoteSummary/0700\.HK.*").mock(
                return_value=Response(200, json=_equity_payload())
            )
            async with build_async_client() as client:
                return await load_company_profiles(
                    client,
                    ["0700.HK"],
                    [
                        TechRow(
                            symbol="0700.HK",
                            label="Tencent",
                            sector="china-tech",
                            as_of=datetime(2026, 12, 21, 8, 0, tzinfo=timezone.utc),
                        )
                    ],
                )

    profiles, warning = asyncio.run(_run())
    assert warning is None
    profile = profiles[0]
    assert profile.kind == "equity"
    assert profile.sector_zh == "科技"
    assert profile.industry_zh == "半导体"
    assert profile.price_currency == "HKD"
    assert profile.financial_currency == "CNY"
    assert profile.market_cap == pytest.approx(3_146_209_820_672)
    assert profile.revenue == pytest.approx(802_950_021_120)
    assert "微信" in profile.description_zh
    assert profile.quote_as_of == datetime(2026, 12, 21, 8, 0, tzinfo=timezone.utc)
    script = dashboard_profile_map(profiles)["0700.HK"]
    assert script["quoteAsOf"].startswith("2026-12-21T08:00:00")
    assert script["fundamentalsAsOf"] == "2026-10-25"
    assert script["marketCap"] == pytest.approx(3_146_209_820_672)


def test_failed_quote_summary_keeps_the_description_and_omits_figures() -> None:
    async def _run():
        with respx.mock(assert_all_called=False) as router:
            router.get("https://fc.yahoo.com").mock(return_value=Response(404, text="no"))
            router.get("https://query1.finance.yahoo.com/v1/test/getcrumb").mock(
                return_value=Response(401, text="denied")
            )
            async with build_async_client() as client:
                return await load_company_profiles(client, ["NVDA", "EPU"], [])

    profiles, warning = asyncio.run(_run())
    assert warning is not None
    assert warning.i18n_key == "warning.profiles"
    by_symbol = {profile.symbol: profile for profile in profiles}
    assert "graphics processors" in by_symbol["NVDA"].description_en
    assert "秘鲁" in by_symbol["EPU"].description_zh
    assert by_symbol["NVDA"].market_cap is None
    assert by_symbol["NVDA"].revenue is None
    assert by_symbol["NVDA"].net_income is None
    assert by_symbol["NVDA"].profit_margin is None
    assert by_symbol["NVDA"].trailing_pe is None
    assert by_symbol["EPU"].fund_assets is None
    assert by_symbol["EPU"].expense_ratio is None
