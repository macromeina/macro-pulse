"""Company and ETF blurbs, plus Yahoo quoteSummary fundamentals.

The public chart endpoint used for prices does not include market cap, revenue,
earnings, profit margin, P/E, or fund size. Those figures come from Yahoo's
quoteSummary endpoint while the dashboard is built, then they are saved into
the static page. A missing field stays null. Descriptions are maintained in
``data/company_profiles.json`` so the popup does not depend on Yahoo prose or
a browser CORS proxy.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

from macro_pulse.constants import YAHOO_CRUMB_URL, YAHOO_FC_URL, YAHOO_QUOTE_SUMMARY_URL
from macro_pulse.http import FetchError
from macro_pulse.models import CompanyProfile, TechRow, WarningItem

QUOTE_SUMMARY_MODULES = (
    "assetProfile,financialData,defaultKeyStatistics,summaryDetail,price,fundProfile"
)
_CATALOG_PATH = Path(__file__).with_name("data") / "company_profiles.json"
_FETCH_CONCURRENCY = 6

SECTOR_ZH: dict[str, str] = {
    "Technology": "科技",
    "Communication Services": "通信服务",
    "Consumer Cyclical": "可选消费",
    "Healthcare": "医疗保健",
}
INDUSTRY_ZH: dict[str, str] = {
    "Semiconductors": "半导体",
    "Consumer Electronics": "消费电子",
    "Software - Infrastructure": "基础设施软件",
    "Internet Retail": "互联网零售",
    "Internet Content & Information": "互联网内容与信息服务",
    "Auto Manufacturers": "汽车制造",
    "Telecom Services": "电信服务",
    "Drug Manufacturers - General": "药品制造",
    "Healthcare Plans": "医疗保险",
    "Electronic Gaming & Multimedia": "电子游戏与多媒体",
}


@dataclass(frozen=True)
class QuoteFacts:
    quote_type: str | None = None
    sector: str | None = None
    industry: str | None = None
    price_currency: str | None = None
    financial_currency: str | None = None
    market_cap: float | None = None
    revenue: float | None = None
    net_income: float | None = None
    profit_margin: float | None = None
    trailing_pe: float | None = None
    fund_family: str | None = None
    fund_assets: float | None = None
    expense_ratio: float | None = None
    fundamentals_as_of: date | None = None


def load_catalog() -> dict[str, dict[str, str]]:
    """Return the maintained description for every watchlist symbol."""
    raw = json.loads(_CATALOG_PATH.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("company profile catalog must be an object")
    catalog: dict[str, dict[str, str]] = {}
    for symbol, entry in raw.items():
        if not isinstance(entry, dict):
            raise ValueError(f"company profile for {symbol} must be an object")
        kind = entry.get("kind")
        english = entry.get("en")
        chinese = entry.get("zh")
        if kind not in {"equity", "etf"}:
            raise ValueError(f"company profile for {symbol} needs kind equity or etf")
        if not isinstance(english, str) or not english.strip():
            raise ValueError(f"company profile for {symbol} needs an English description")
        if not isinstance(chinese, str) or not chinese.strip():
            raise ValueError(f"company profile for {symbol} needs a Chinese description")
        catalog[str(symbol)] = {
            "kind": kind,
            "en": " ".join(english.split()),
            "zh": " ".join(chinese.split()),
        }
    return catalog


def _clean_label(value: Any, limit: int = 80) -> str | None:
    if not isinstance(value, str):
        return None
    text = " ".join(value.replace("\x00", "").split())
    if not text:
        return None
    return text[:limit]


def _raw_number(node: Any) -> float | None:
    """Read Yahoo's ``raw`` number. Display strings and empty objects are ignored."""
    if isinstance(node, dict):
        if "raw" not in node:
            return None
        node = node.get("raw")
    if isinstance(node, bool) or node is None:
        return None
    if isinstance(node, (int, float)):
        number = float(node)
        if number != number or number in {float("inf"), float("-inf")}:
            return None
        return number
    return None


def _currency(value: Any) -> str | None:
    text = _clean_label(value, 8)
    return text.upper() if text else None


def _unix_date(node: Any) -> date | None:
    raw = _raw_number(node)
    if raw is None:
        return None
    try:
        return datetime.fromtimestamp(int(raw), tz=timezone.utc).date()
    except (OverflowError, OSError, ValueError):
        return None


def _block(result: dict[str, Any], key: str) -> dict[str, Any]:
    value = result.get(key)
    return value if isinstance(value, dict) else {}


def parse_quote_summary(payload: dict[str, Any]) -> QuoteFacts | None:
    """Pull fundamentals from one quoteSummary payload.

    ETF fund size uses ``summaryDetail.totalAssets`` (or the same field on
    ``defaultKeyStatistics``). The fee table's ``totalNetAssets`` is a different
    and much smaller number, so it is never used as fund size. Equity P/E,
    revenue, and profit fields are omitted for ETFs.
    """
    summary = payload.get("quoteSummary") if isinstance(payload, dict) else None
    if not isinstance(summary, dict) or summary.get("error"):
        return None
    results = summary.get("result") or []
    if not results or not isinstance(results[0], dict):
        return None
    result = results[0]
    profile = _block(result, "assetProfile")
    financial = _block(result, "financialData")
    stats = _block(result, "defaultKeyStatistics")
    detail = _block(result, "summaryDetail")
    price = _block(result, "price")
    fund = _block(result, "fundProfile")
    quote_type = _currency(price.get("quoteType"))
    price_currency = _currency(price.get("currency"))
    fees = fund.get("feesExpensesInvestment")
    fee_block = fees if isinstance(fees, dict) else {}
    family = _clean_label(stats.get("fundFamily") or fund.get("family"), 80)
    if quote_type == "ETF":
        assets = _raw_number(detail.get("totalAssets"))
        if assets is None:
            assets = _raw_number(stats.get("totalAssets"))
        return QuoteFacts(
            quote_type="ETF",
            price_currency=price_currency,
            fund_family=family,
            fund_assets=assets,
            expense_ratio=_raw_number(fee_block.get("annualReportExpenseRatio")),
        )
    if quote_type != "EQUITY":
        # Without an instrument type, leave the catalog classification alone and
        # do not copy numbers that might belong to a fund.
        return QuoteFacts(quote_type=None, price_currency=price_currency)

    margin = _raw_number(financial.get("profitMargins"))
    if margin is None:
        margin = _raw_number(stats.get("profitMargins"))
    market_cap = _raw_number(detail.get("marketCap"))
    if market_cap is None:
        market_cap = _raw_number(price.get("marketCap"))
    trailing_pe = _raw_number(detail.get("trailingPE"))
    if trailing_pe is None:
        trailing_pe = _raw_number(stats.get("trailingPE"))
    return QuoteFacts(
        quote_type="EQUITY",
        sector=_clean_label(profile.get("sector")),
        industry=_clean_label(profile.get("industry")),
        price_currency=price_currency,
        financial_currency=_currency(financial.get("financialCurrency")),
        market_cap=market_cap,
        revenue=_raw_number(financial.get("totalRevenue")),
        net_income=_raw_number(stats.get("netIncomeToCommon")),
        profit_margin=margin,
        trailing_pe=trailing_pe,
        fundamentals_as_of=_unix_date(stats.get("mostRecentQuarter")),
    )


def build_profile(
    symbol: str,
    entry: dict[str, str] | None,
    facts: QuoteFacts | None,
    quote_as_of: datetime | None,
) -> CompanyProfile:
    """Merge a maintained blurb with whatever figures Yahoo actually returned."""
    catalog_kind = (entry or {}).get("kind") or "unknown"
    if catalog_kind not in {"equity", "etf"}:
        catalog_kind = "unknown"
    kind = catalog_kind
    if facts is not None and facts.quote_type == "ETF":
        kind = "etf"
    elif facts is not None and facts.quote_type:
        kind = "equity"
    equity = facts if facts is not None and kind == "equity" else None
    etf = facts if facts is not None and kind == "etf" else None
    sector = equity.sector if equity else None
    industry = equity.industry if equity else None
    return CompanyProfile(
        symbol=symbol,
        kind=kind,  # type: ignore[arg-type]
        description_en=(entry or {}).get("en") or "",
        description_zh=(entry or {}).get("zh") or "",
        sector=sector,
        sector_zh=SECTOR_ZH.get(sector) if sector else None,
        industry=industry,
        industry_zh=INDUSTRY_ZH.get(industry) if industry else None,
        price_currency=facts.price_currency if facts else None,
        financial_currency=equity.financial_currency if equity else None,
        market_cap=equity.market_cap if equity else None,
        revenue=equity.revenue if equity else None,
        net_income=equity.net_income if equity else None,
        profit_margin=equity.profit_margin if equity else None,
        trailing_pe=equity.trailing_pe if equity else None,
        fund_family=etf.fund_family if etf else None,
        fund_assets=etf.fund_assets if etf else None,
        fund_assets_currency=(
            etf.price_currency if etf is not None and etf.fund_assets is not None else None
        ),
        expense_ratio=etf.expense_ratio if etf else None,
        fundamentals_as_of=equity.fundamentals_as_of if equity else None,
        quote_as_of=quote_as_of,
    )


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def script_profile(profile: CompanyProfile) -> dict[str, Any]:
    """JSON object embedded in the dashboard for the name popup."""
    return {
        "kind": profile.kind,
        "descriptionEn": profile.description_en,
        "descriptionZh": profile.description_zh,
        "sector": profile.sector,
        "sectorZh": profile.sector_zh,
        "industry": profile.industry,
        "industryZh": profile.industry_zh,
        "priceCurrency": profile.price_currency,
        "financialCurrency": profile.financial_currency,
        "marketCap": profile.market_cap,
        "revenue": profile.revenue,
        "netIncome": profile.net_income,
        "profitMargin": profile.profit_margin,
        "trailingPe": profile.trailing_pe,
        "fundFamily": profile.fund_family,
        "fundAssets": profile.fund_assets,
        "fundAssetsCurrency": profile.fund_assets_currency,
        "expenseRatio": profile.expense_ratio,
        "fundamentalsAsOf": (
            profile.fundamentals_as_of.isoformat() if profile.fundamentals_as_of else None
        ),
        "quoteAsOf": _iso(profile.quote_as_of),
    }


def dashboard_profile_map(profiles: list[CompanyProfile]) -> dict[str, Any]:
    """Catalog blurbs for every known ticker, with fetched figures where present."""
    provided = {item.symbol: item for item in profiles}
    catalog = load_catalog()
    payload: dict[str, Any] = {}
    for symbol in sorted(set(catalog) | set(provided)):
        item = provided.get(symbol)
        if item is None:
            item = build_profile(symbol, catalog[symbol], None, None)
        payload[symbol] = script_profile(item)
    return payload


async def _fetch_crumb(client: httpx.AsyncClient) -> str:
    try:
        await client.get(YAHOO_FC_URL)
    except httpx.HTTPError:
        pass
    try:
        response = await client.get(YAHOO_CRUMB_URL, headers={"Accept": "text/plain,*/*"})
    except httpx.HTTPError as exc:
        raise FetchError(f"Yahoo crumb request failed: {exc}") from exc
    if response.status_code >= 400:
        raise FetchError(f"Yahoo crumb request failed: HTTP {response.status_code}")
    crumb = response.text.strip()
    if not crumb or "<" in crumb or len(crumb) > 128:
        raise FetchError("Yahoo crumb response was not usable")
    return crumb


async def _fetch_summary(
    client: httpx.AsyncClient,
    symbol: str,
    crumb: str,
) -> dict[str, Any] | None:
    url = YAHOO_QUOTE_SUMMARY_URL.format(symbol=quote(symbol, safe=""))
    try:
        response = await client.get(
            url,
            params={"modules": QUOTE_SUMMARY_MODULES, "crumb": crumb},
            headers={"Accept": "application/json"},
        )
    except httpx.HTTPError:
        return None
    if response.status_code >= 400:
        return None
    try:
        payload = response.json()
    except ValueError:
        return None
    return payload if isinstance(payload, dict) else None


async def _fetch_facts(
    client: httpx.AsyncClient,
    symbols: list[str],
) -> dict[str, QuoteFacts]:
    crumb = await _fetch_crumb(client)
    semaphore = asyncio.Semaphore(_FETCH_CONCURRENCY)

    async def one(symbol: str) -> tuple[str, QuoteFacts | None]:
        async with semaphore:
            payload = await _fetch_summary(client, symbol, crumb)
        if payload is None:
            return symbol, None
        return symbol, parse_quote_summary(payload)

    pairs = await asyncio.gather(*[one(symbol) for symbol in symbols])
    return {symbol: facts for symbol, facts in pairs if facts is not None}


def _profiles_warning(exc: Exception | None = None) -> WarningItem:
    if exc is None:
        message = "Yahoo quoteSummary returned no fundamentals"
    else:
        message = str(exc).splitlines()[0].strip() or type(exc).__name__
    return WarningItem(
        source="Yahoo:quoteSummary",
        message=message[:240],
        i18n_key="warning.profiles",
    )


async def load_company_profiles(
    client: httpx.AsyncClient,
    symbols: list[str],
    rows: list[TechRow],
) -> tuple[list[CompanyProfile], WarningItem | None]:
    """Build one profile per symbol. A failed fetch keeps the written blurb."""
    catalog = load_catalog()
    ordered: list[str] = []
    seen: set[str] = set()
    for symbol in symbols:
        if symbol in seen:
            continue
        seen.add(symbol)
        ordered.append(symbol)
    quote_as_of: dict[str, datetime | None] = {}
    for row in rows:
        quote_as_of.setdefault(row.symbol, row.as_of)

    facts: dict[str, QuoteFacts] = {}
    warning: WarningItem | None = None
    if ordered:
        try:
            facts = await _fetch_facts(client, ordered)
        except Exception as exc:
            warning = _profiles_warning(exc)
        else:
            if not facts:
                warning = _profiles_warning()
    profiles = [
        build_profile(symbol, catalog.get(symbol), facts.get(symbol), quote_as_of.get(symbol))
        for symbol in ordered
    ]
    return profiles, warning
