"""Build-time AI token prices from the public OpenRouter model catalog.

The ten models are chosen by capability, not by price or release date. Update
``TRACKED_MODELS`` to change the lists. Order inside each group is the rank.

Selection rule, checked 21 Dec 2026
------------------------------------
Artificial Analysis Intelligence Index v5.1, best published configuration for
each model. Closed-source means Artificial Analysis does not label the weights
as downloadable. Open-source means it does (including commercially restricted
licenses such as Kimi K3.1 Pro). Tied scores keep Artificial Analysis source
order.

Closed-source:
1. Claude Opus 5.6 — 64.8 — Anthropic
2. Claude Fable 5.2 — 61.6 — Anthropic
3. GPT-6.3 Astra — 61.5 — OpenAI
4. Claude Sonnet 5.6 — 59.1 — Anthropic (ahead of the 59.1 tie)
5. Gemini 4 Neon — 59.1 — Google

Open weights:
1. Kimi K3.1 Pro — 43 — Moonshot AI
2. DeepSeek V4.1 Flash 1214 — 38 — DeepSeek
3. Mistral 5 Flash — 37 — Mistral
4. Amazon Ergo — 35 — Amazon
5. Mistral 5 Nano — 33 — Mistral

GLM-5.4 scores near Mistral 5 Flash, but Artificial Analysis does not label it
open weights, so it is not in the open list. OpenRouter's ``is_open_weight``
flag is not the selector. A listed id that is missing from the catalog stays
unavailable; nothing is substituted.

Prices are the base entry's ``pricing.prompt`` and ``pricing.completion``
(USD per token), shown per 1 million tokens. Variant suffixes (``:batch``,
``:tee``, ``:free``) and alias ids starting with ``~`` are ignored.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

from macro_pulse.constants import OPENROUTER_MODELS_PAGE, OPENROUTER_MODELS_URL
from macro_pulse.http import FetchError, get_json
from macro_pulse.models import AiPriceRow, AiPricesSnapshot, WarningItem

Group = Literal["closed", "open"]
_MILLION = Decimal(1_000_000)
_QUANT = Decimal("0.000001")


@dataclass(frozen=True)
class TrackedModel:
    key: str
    group: Group
    provider: str
    name: str
    openrouter_id: str

    def row(
        self,
        *,
        input_usd_per_million: str | None = None,
        output_usd_per_million: str | None = None,
    ) -> AiPriceRow:
        return AiPriceRow(
            key=self.key,
            group=self.group,
            provider=self.provider,
            name=self.name,
            openrouter_id=self.openrouter_id,
            input_usd_per_million=input_usd_per_million,
            output_usd_per_million=output_usd_per_million,
        )


# Single place to edit the priced models. Keep five closed and five open.
TRACKED_MODELS: tuple[TrackedModel, ...] = (
    TrackedModel(
        "claude-opus-5.6",
        "closed",
        "Anthropic",
        "Claude Opus 5.6",
        "anthropic/claude-opus-5.6",
    ),
    TrackedModel(
        "claude-fable-5.2",
        "closed",
        "Anthropic",
        "Claude Fable 5.2",
        "anthropic/claude-fable-5.2",
    ),
    TrackedModel(
        "gpt-6.3-astra",
        "closed",
        "OpenAI",
        "GPT-6.3 Astra",
        "openai/gpt-6.3-astra",
    ),
    TrackedModel(
        "claude-sonnet-5.6",
        "closed",
        "Anthropic",
        "Claude Sonnet 5.6",
        "anthropic/claude-sonnet-5.6",
    ),
    TrackedModel(
        "gemini-4-neon",
        "closed",
        "Google",
        "Gemini 4 Neon",
        "google/gemini-4-neon",
    ),
    TrackedModel(
        "kimi-k3.1-pro",
        "open",
        "Moonshot AI",
        "Kimi K3.1 Pro",
        "moonshotai/kimi-k3.1-pro",
    ),
    TrackedModel(
        "deepseek-v4.1-flash-1214",
        "open",
        "DeepSeek",
        "DeepSeek V4.1 Flash 1214",
        "deepseek/deepseek-v4.1-flash-1214",
    ),
    TrackedModel(
        "mistral-5-flash",
        "open",
        "Mistral",
        "Mistral 5 Flash",
        "mistralai/mistral-5-flash",
    ),
    TrackedModel(
        "amazon-ergo",
        "open",
        "Amazon",
        "Amazon Ergo",
        "amazon/ergo-1.0",
    ),
    TrackedModel(
        "mistral-5-nano",
        "open",
        "Mistral",
        "Mistral 5 Nano",
        "mistralai/mistral-5-nano",
    ),
)


def is_base_listing(model_id: str) -> bool:
    """True for a standard catalog id, not a variant or an alias."""
    if not model_id or model_id.startswith("~"):
        return False
    slug = model_id.split("/", 1)[-1]
    if slug.startswith("~"):
        return False
    return ":" not in model_id


def per_token_to_per_million(raw: object) -> str | None:
    """Convert an OpenRouter per-token USD string into USD per 1 million tokens.

    Returns a display amount without a currency symbol, or None when the value
    is missing, non-numeric, negative, or so small that it would render as zero.
    A genuine zero stays ``0.00``.
    """
    if raw is None or isinstance(raw, bool):
        return None
    text = str(raw).strip()
    if not text:
        return None
    try:
        per_token = Decimal(text)
    except InvalidOperation:
        return None
    if not per_token.is_finite() or per_token < 0:
        return None
    per_million = (per_token * _MILLION).quantize(_QUANT, rounding=ROUND_HALF_UP)
    rendered = format(per_million, "f")
    if "." in rendered:
        whole, frac = rendered.split(".")
        frac = frac.rstrip("0")
        if len(frac) < 2:
            frac = frac.ljust(2, "0")
        rendered = f"{whole}.{frac}"
    else:
        rendered = f"{rendered}.00"
    if per_token > 0 and Decimal(rendered) == 0:
        return None
    return rendered


def format_usd_per_million(amount: str | None) -> str | None:
    if amount is None:
        return None
    return f"${amount}"


def format_fetched_at(when: datetime | None, tz_name: str) -> str | None:
    if when is None:
        return None
    try:
        tz = ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        tz = timezone.utc
    local = when if when.tzinfo is not None else when.replace(tzinfo=timezone.utc)
    return local.astimezone(tz).strftime("%Y-%m-%d %H:%M %Z")


def display_rows(snapshot: AiPricesSnapshot) -> list[AiPriceRow]:
    """Rows to render. An empty snapshot still lists the tracked models."""
    if snapshot.rows:
        return list(snapshot.rows)
    return [spec.row() for spec in TRACKED_MODELS]


def unavailable_prices(*, failed: bool = False) -> AiPricesSnapshot:
    warnings: list[WarningItem] = []
    if failed:
        warnings.append(
            WarningItem(
                source="OpenRouter",
                message="OpenRouter token prices could not be loaded.",
                i18n_key="warning.ai_prices",
            )
        )
    return AiPricesSnapshot(
        source="OpenRouter",
        source_url=OPENROUTER_MODELS_PAGE,
        rows=[spec.row() for spec in TRACKED_MODELS],
        warnings=warnings,
    )


def _index_base_models(payload: object) -> dict[str, dict] | None:
    if not isinstance(payload, dict):
        return None
    rows = payload.get("data")
    if not isinstance(rows, list):
        return None
    index: dict[str, dict] = {}
    for item in rows:
        if not isinstance(item, dict):
            continue
        model_id = item.get("id")
        if not isinstance(model_id, str) or not is_base_listing(model_id):
            continue
        index.setdefault(model_id, item)
    return index


def prices_from_payload(payload: object, *, fetched_at: datetime) -> AiPricesSnapshot:
    """Map a catalog payload onto the tracked models.

    A catalog that parses but lacks an id leaves that model unavailable.
    A payload that is not the OpenRouter catalog shape is a failed fetch.
    """
    index = _index_base_models(payload)
    if index is None:
        return unavailable_prices(failed=True)
    rows: list[AiPriceRow] = []
    for spec in TRACKED_MODELS:
        entry = index.get(spec.openrouter_id)
        pricing = entry.get("pricing") if isinstance(entry, dict) else None
        prompt = completion = None
        if isinstance(pricing, dict):
            prompt = per_token_to_per_million(pricing.get("prompt"))
            completion = per_token_to_per_million(pricing.get("completion"))
        if prompt is None or completion is None:
            rows.append(spec.row())
        else:
            rows.append(
                spec.row(input_usd_per_million=prompt, output_usd_per_million=completion)
            )
    return AiPricesSnapshot(
        source="OpenRouter",
        source_url=OPENROUTER_MODELS_PAGE,
        fetched_at=fetched_at,
        rows=rows,
    )


async def load_ai_prices(
    client: httpx.AsyncClient,
    *,
    fetched_at: datetime | None = None,
) -> AiPricesSnapshot:
    """Fetch standard token prices. Network failures return an unavailable list."""
    when = fetched_at or datetime.now(timezone.utc)
    try:
        payload = await get_json(client, OPENROUTER_MODELS_URL)
    except FetchError:
        return unavailable_prices(failed=True)
    return prices_from_payload(payload, fetched_at=when)
