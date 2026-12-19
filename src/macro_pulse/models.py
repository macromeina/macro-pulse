"""Pydantic models for snapshots, briefs, and warnings."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

CurveStatus = Literal["Normal", "Flat", "Inverted"]
OutputFormat = Literal["table", "markdown", "json", "html"]


class WarningItem(BaseModel):
    source: str
    message: str


class YieldRow(BaseModel):
    series_id: str
    label: str
    value: float | None = None
    observation_date: date | None = None
    change_1d_bps: float | None = None
    change_5d_bps: float | None = None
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


class MarketsSnapshot(BaseModel):
    rows: list[MarketRow] = Field(default_factory=list)
    warnings: list[WarningItem] = Field(default_factory=list)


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


class TechSnapshot(BaseModel):
    rows: list[TechRow] = Field(default_factory=list)
    sectors: dict[str, list[TechRow]] = Field(default_factory=dict)
    warnings: list[WarningItem] = Field(default_factory=list)


class MorningBrief(BaseModel):
    generated_at: datetime
    timezone: str
    yields: YieldCurveSnapshot
    liquidity: LiquiditySnapshot
    markets: MarketsSnapshot
    tech: TechSnapshot = Field(default_factory=TechSnapshot)
    warnings: list[WarningItem] = Field(default_factory=list)

    def all_warnings(self) -> list[WarningItem]:
        return [
            *self.warnings,
            *self.yields.warnings,
            *self.liquidity.warnings,
            *self.markets.warnings,
            *self.tech.warnings,
        ]


def dump_jsonable(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(mode="json")
