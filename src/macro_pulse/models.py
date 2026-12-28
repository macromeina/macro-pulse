"""Pydantic models for snapshots, briefs, and warnings."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from macro_pulse.constants import OPENROUTER_MODELS_PAGE, POLYMARKET_HOME

CurveStatus = Literal["Normal", "Flat", "Inverted"]
OutputFormat = Literal["table", "markdown", "json", "html"]


class WarningItem(BaseModel):
    source: str
    message: str
    i18n_key: str | None = None


class YieldRow(BaseModel):
    series_id: str
    label: str
    value: float | None = None
    observation_date: date | None = None
    change_1d_bps: float | None = None
    change_5d_bps: float | None = None
    value_1w: float | None = None
    value_1m: float | None = None
    date_1w: date | None = None
    date_1m: date | None = None
    unit: str = "percent"


class YieldCurveSnapshot(BaseModel):
    rows: list[YieldRow] = Field(default_factory=list)
    curve_status: CurveStatus | None = None
    spread_10y2y: float | None = None
    spread_10y3m: float | None = None
    warnings: list[WarningItem] = Field(default_factory=list)


class LiquidityComponent(BaseModel):
    series_id: str
    label: str
    native_value: float | None = None
    native_unit: str
    value_billions: float | None = None
    value_percent: float | None = None
    observation_date: date | None = None
    display_unit: str


class LiquidityDelta(BaseModel):
    window: str
    as_of: date | None = None
    net_liquidity_billions: float | None = None
    change_billions: float | None = None
    change_percent: float | None = None


class LiquiditySnapshot(BaseModel):
    components: list[LiquidityComponent] = Field(default_factory=list)
    net_liquidity_billions: float | None = None
    net_liquidity_trillions: float | None = None
    formula: str = "WALCL - WTREGEN - RRPONTSYD"
    alignment_note: str = (
        "Each component uses its latest available observation; dates may differ by a few days."
    )
    deltas: list[LiquidityDelta] = Field(default_factory=list)
    prior_as_of: date | None = None
    prior_net_liquidity_billions: float | None = None
    prior_change_billions: float | None = None
    prior_change_percent: float | None = None
    history_billions: list[float] = Field(default_factory=list)
    history_dates: list[date] = Field(default_factory=list)
    warnings: list[WarningItem] = Field(default_factory=list)


class MarketRow(BaseModel):
    symbol: str
    label: str
    price: float | None = None
    currency: str | None = None
    as_of: datetime | None = None
    change_1d_pct: float | None = None
    change_5d_pct: float | None = None
    change_1m_pct: float | None = None
    change_ytd_pct: float | None = None
    sparkline: list[float] = Field(default_factory=list)
    sparkline_dates: list[date] = Field(default_factory=list)


class MarketsSnapshot(BaseModel):
    rows: list[MarketRow] = Field(default_factory=list)
    warnings: list[WarningItem] = Field(default_factory=list)


class FxRow(BaseModel):
    pair: str
    label: str
    symbol: str
    requested_symbol: str
    digits: int = 4
    price: float | None = None
    as_of: datetime | None = None
    change_1d_pct: float | None = None
    change_5d_pct: float | None = None
    change_1m_pct: float | None = None
    change_ytd_pct: float | None = None
    fallback_used: bool = False


class FxSnapshot(BaseModel):
    rows: list[FxRow] = Field(default_factory=list)
    warnings: list[WarningItem] = Field(default_factory=list)
    cny_fallback_used: bool = False


class CompanyProfile(BaseModel):
    """Written blurb plus optional fundamentals baked in at build time.

    Descriptions come from the repo. Numeric fields are copied only when a
    Yahoo quoteSummary payload actually includes them.
    """

    symbol: str
    kind: Literal["equity", "etf", "unknown"] = "unknown"
    description_en: str = ""
    description_zh: str = ""
    sector: str | None = None
    sector_zh: str | None = None
    industry: str | None = None
    industry_zh: str | None = None
    price_currency: str | None = None
    financial_currency: str | None = None
    market_cap: float | None = None
    revenue: float | None = None
    net_income: float | None = None
    profit_margin: float | None = None
    trailing_pe: float | None = None
    fund_family: str | None = None
    fund_assets: float | None = None
    fund_assets_currency: str | None = None
    expense_ratio: float | None = None
    fundamentals_as_of: date | None = None
    quote_as_of: datetime | None = None


class TechRow(BaseModel):
    symbol: str
    label: str
    sector: str = "tech"
    price: float | None = None
    currency: str | None = None
    as_of: datetime | None = None
    change_1d_pct: float | None = None
    change_5d_pct: float | None = None
    change_1m_pct: float | None = None
    change_ytd_pct: float | None = None
    volume: float | None = None
    avg_volume_20d: float | None = None
    rel_volume: float | None = None
    macd: float | None = None
    macd_signal: float | None = None
    macd_histogram: float | None = None
    macd_state: Literal["cross_up", "cross_down", "bull", "bear", "flat"] | None = None
    volume_price: (
        Literal[
            "price_up_vol_up",
            "price_up_vol_down",
            "price_up_vol_flat",
            "price_down_vol_up",
            "price_down_vol_down",
            "price_down_vol_flat",
            "price_flat_vol_up",
            "price_flat_vol_down",
            "price_flat_vol_flat",
        ]
        | None
    ) = None


class TechSnapshot(BaseModel):
    rows: list[TechRow] = Field(default_factory=list)
    sectors: dict[str, list[TechRow]] = Field(default_factory=dict)
    preset: str = "all"
    custom_tickers: list[str] = Field(default_factory=list)
    profiles: list[CompanyProfile] = Field(default_factory=list)
    warnings: list[WarningItem] = Field(default_factory=list)


class AiPriceRow(BaseModel):
    key: str
    group: Literal["closed", "open"]
    provider: str
    name: str
    openrouter_id: str
    input_usd_per_million: str | None = None
    output_usd_per_million: str | None = None


class AiPricesSnapshot(BaseModel):
    source: str = "OpenRouter"
    source_url: str = OPENROUTER_MODELS_PAGE
    fetched_at: datetime | None = None
    rows: list[AiPriceRow] = Field(default_factory=list)
    warnings: list[WarningItem] = Field(default_factory=list)


class HighlightItem(BaseModel):
    kind: str
    symbol: str | None = None
    label: str | None = None
    value: float | None = None
    change: float | None = None
    unit: str | None = None


class HighlightsSnapshot(BaseModel):
    items: list[HighlightItem] = Field(default_factory=list)


class NewsItem(BaseModel):
    headline: str
    summary: str
    source: str
    url: str
    published_at: datetime | None = None
    published_display: str = ""


class NewsSnapshot(BaseModel):
    items: list[NewsItem] = Field(default_factory=list)
    fetched_feeds: list[str] = Field(default_factory=list)
    failed_feeds: list[str] = Field(default_factory=list)
    incomplete: bool = False
    warnings: list[WarningItem] = Field(default_factory=list)


RiskComponentKey = Literal["vix", "hy_oas", "fear_greed"]
RiskTone = Literal["Risk-On", "Neutral", "Risk-Off"]
VixHyRegime = Literal["Calm", "Elevated", "Stress"]
FearGreedRegime = Literal["Fear", "Neutral", "Greed"]


class RiskComponent(BaseModel):
    key: RiskComponentKey
    value: float | None = None
    observation_date: date | None = None
    regime: str | None = None
    score: float | None = None
    unit: str = ""
    source: str = ""
    available: bool = False


class RiskThermometerSnapshot(BaseModel):
    components: list[RiskComponent] = Field(default_factory=list)
    composite_score: int | None = None
    tone: RiskTone | None = None
    available_count: int = 0
    warnings: list[WarningItem] = Field(default_factory=list)


GoldCycleLegKey = Literal["gold", "real_yield", "dxy"]
GoldCycleSource = Literal["DFII10", "DGS10-T10YIE", "TIP"]
GoldCycleRegime = Literal[
    "unavailable",
    "gold_up_despite_firm_yields_dxy_tailwind",
    "gold_up_despite_firm_yields",
    "gold_up_dxy_tailwind",
    "gold_down_despite_easier_yields",
    "classic_inverse",
    "decoupled_yields",
    "decoupled_dxy",
    "mixed",
]


class GoldCycleLeg(BaseModel):
    key: GoldCycleLegKey
    last: float | None = None
    observation_date: date | None = None
    change_1d: float | None = None
    change_1w: float | None = None
    change_1m: float | None = None
    unit: str = ""
    available: bool = False


class GoldCyclePoint(BaseModel):
    date: date
    gold: float | None = None
    real_yield: float | None = None
    dxy: float | None = None


class GoldCycleSnapshot(BaseModel):
    gold: GoldCycleLeg = Field(default_factory=lambda: GoldCycleLeg(key="gold", unit="usd"))
    real_yield: GoldCycleLeg = Field(
        default_factory=lambda: GoldCycleLeg(key="real_yield", unit="percent")
    )
    dxy: GoldCycleLeg = Field(default_factory=lambda: GoldCycleLeg(key="dxy", unit="index"))
    real_yield_source: GoldCycleSource | None = None
    history: list[GoldCyclePoint] = Field(default_factory=list)
    corr_gold_real_yield: float | None = None
    corr_gold_dxy: float | None = None
    corr_window: int = 60
    regime: GoldCycleRegime = "unavailable"
    warnings: list[WarningItem] = Field(default_factory=list)


PolymarketCategory = Literal[
    "fed_decision",
    "fed",
    "recession",
    "inflation",
    "tariff",
    "macro",
]


class PolymarketOutcome(BaseModel):
    label: str
    probability: float | None = None
    change_24h: float | None = None


class PolymarketMarket(BaseModel):
    event_id: str
    slug: str
    title: str
    url: str
    category: PolymarketCategory = "macro"
    volume: float | None = None
    volume_24h: float | None = None
    liquidity: float | None = None
    end_date: datetime | None = None
    updated_at: datetime | None = None
    outcomes: list[PolymarketOutcome] = Field(default_factory=list)
    us_focus: bool = False


class PolymarketSnapshot(BaseModel):
    source: str = "Polymarket"
    source_url: str = POLYMARKET_HOME
    fetched_at: datetime | None = None
    markets: list[PolymarketMarket] = Field(default_factory=list)
    warnings: list[WarningItem] = Field(default_factory=list)


class CalendarEvent(BaseModel):
    id: str
    kind: str
    title: str
    period: str | None = None
    date: date
    time: str | None = None
    timezone: str = "America/New_York"
    display_date: date | None = None
    display_time: str | None = None
    display_timezone: str | None = None
    source: str
    source_url: str = ""
    category: str = "macro"
    symbol: str | None = None
    previous: str | None = None
    consensus: str | None = None
    actual: str | None = None
    notes: str | None = None


class CalendarSnapshot(BaseModel):
    generated_at: datetime
    timezone: str
    start: date
    end: date
    events: list[CalendarEvent] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    fallback_used: bool = False
    recovered_sources: list[str] = Field(default_factory=list)
    earnings_as_of: str | None = None
    schedule_as_of: str | None = None
    warnings: list[WarningItem] = Field(default_factory=list)


class MorningBrief(BaseModel):
    generated_at: datetime
    timezone: str
    yields: YieldCurveSnapshot
    liquidity: LiquiditySnapshot
    markets: MarketsSnapshot
    fx: FxSnapshot = Field(default_factory=FxSnapshot)
    tech: TechSnapshot = Field(default_factory=TechSnapshot)
    calendar: CalendarSnapshot | None = None
    highlights: HighlightsSnapshot = Field(default_factory=HighlightsSnapshot)
    ai_prices: AiPricesSnapshot = Field(default_factory=AiPricesSnapshot)
    news: NewsSnapshot = Field(default_factory=NewsSnapshot)
    risk: RiskThermometerSnapshot = Field(default_factory=RiskThermometerSnapshot)
    gold_cycle: GoldCycleSnapshot = Field(default_factory=GoldCycleSnapshot)
    polymarket: PolymarketSnapshot = Field(default_factory=PolymarketSnapshot)
    warnings: list[WarningItem] = Field(default_factory=list)

    def all_warnings(self) -> list[WarningItem]:
        calendar_warnings = self.calendar.warnings if self.calendar is not None else []
        return [
            *self.warnings,
            *self.yields.warnings,
            *self.liquidity.warnings,
            *self.markets.warnings,
            *self.fx.warnings,
            *self.tech.warnings,
            *self.ai_prices.warnings,
            *self.risk.warnings,
            *self.gold_cycle.warnings,
            *self.polymarket.warnings,
            *calendar_warnings,
        ]


def dump_jsonable(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(mode="json")
