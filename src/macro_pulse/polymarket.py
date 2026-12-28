"""Build-time Polymarket macro odds from the public Gamma API.

No API key is required. Events come from ``https://gamma-api.polymarket.com``.
Closed, expired, noisy, and thin markets are dropped. The dashboard keeps a
short curated list: the next Fed decision, US recession odds, inflation/CPI,
tariff or trade policy, then other high-volume macro events.
"""

from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

import httpx

from macro_pulse.constants import (
    POLYMARKET_EVENT_PAGE,
    POLYMARKET_GAMMA_EVENTS_URL,
    POLYMARKET_GAMMA_SEARCH_URL,
    POLYMARKET_HOME,
    POLYMARKET_MACRO_TAGS,
    POLYMARKET_SEARCH_QUERIES,
)
from macro_pulse.http import FetchError, get_json
from macro_pulse.models import (
    PolymarketMarket,
    PolymarketOutcome,
    PolymarketSnapshot,
    WarningItem,
)

Category = Literal["fed_decision", "fed", "recession", "inflation", "tariff", "macro"]

MAX_MARKETS = 6
MAX_OUTCOMES = 5
MIN_VOLUME = 8_000.0
MIN_LIQUIDITY = 2_000.0
MIN_VOLUME_24H = 1_000.0
EVENT_FETCH_LIMIT = "25"
EXPIRED_GRACE = timedelta(hours=12)

MACRO_TAGS = {
    "fed",
    "fomc",
    "fed-rates",
    "economic-policy",
    "inflation",
    "recession",
    "tariffs",
    "cpi",
    "us-cpi",
    "core-cpi",
    "pce",
    "core-pce",
    "ppi",
    "macro",
    "macro-indicators",
    "macro-graph",
    "gdp",
    "global-rates",
}

NOISE_PATTERNS = (
    re.compile(r"\binsult", re.I),
    re.compile(r"officially out", re.I),
    re.compile(r"largest company", re.I),
    re.compile(r"\bparlay", re.I),
    re.compile(r"fed decisions\b", re.I),
    re.compile(r"hike-pause", re.I),
    re.compile(r"governor by", re.I),
    re.compile(r"\bipo\b", re.I),
    re.compile(r"\bsweep\b", re.I),
    re.compile(r"\s&\s"),
)

CATEGORY_PRIORITY: dict[Category, int] = {
    "fed_decision": 100,
    "recession": 90,
    "inflation": 80,
    "tariff": 70,
    "fed": 60,
    "macro": 50,
}

OUTCOME_I18N: dict[str, str] = {
    "Yes": "poly.yes",
    "No": "poly.no",
    "No change": "poly.fed.hold",
    "25 bps decrease": "poly.fed.cut25",
    "50+ bps decrease": "poly.fed.cut50",
    "25 bps increase": "poly.fed.hike25",
    "50+ bps increase": "poly.fed.hike50",
}


def unavailable_polymarket(*, failed: bool = False) -> PolymarketSnapshot:
    warnings: list[WarningItem] = []
    if failed:
        warnings.append(
            WarningItem(
                source="Polymarket",
                message="Polymarket macro odds could not be loaded.",
                i18n_key="warning.polymarket",
            )
        )
    return PolymarketSnapshot(
        source="Polymarket",
        source_url=POLYMARKET_HOME,
        warnings=warnings,
    )


def parse_json_list(raw: object) -> list[Any]:
    if isinstance(raw, list):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return []
        return parsed if isinstance(parsed, list) else []
    return []


def as_float(raw: object) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        value = float(raw)
        return value if value == value else None  # NaN check
    text = str(raw).strip()
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        return None
    return value if value == value else None


def parse_datetime(raw: object) -> datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = raw.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def event_tags(event: dict[str, Any]) -> list[str]:
    tags: list[str] = []
    for item in event.get("tags") or []:
        if isinstance(item, dict):
            slug = item.get("slug") or item.get("label")
            if isinstance(slug, str) and slug.strip():
                tags.append(slug.strip().lower())
        elif isinstance(item, str) and item.strip():
            tags.append(item.strip().lower())
    return tags


def is_truthy_flag(raw: object) -> bool:
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        return raw.strip().lower() in {"true", "1", "yes"}
    return bool(raw)


def is_noise_title(title: str) -> bool:
    return any(pattern.search(title) for pattern in NOISE_PATTERNS)


def looks_macro(title: str, tags: list[str]) -> bool:
    tagset = set(tags)
    if tagset & MACRO_TAGS:
        return True
    lowered = title.lower()
    keywords = (
        "fed ",
        "fomc",
        "recession",
        "inflation",
        "cpi",
        "pce",
        "ppi",
        "tariff",
        "gdp",
        "rate cut",
        "rate hike",
        "treasury yield",
        "interest rate",
    )
    return any(token in lowered for token in keywords)


def classify_event(title: str, tags: list[str]) -> Category:
    lowered = title.lower()
    tagset = set(tags)
    if "fed decision" in lowered or (
        "decision" in lowered and tagset & {"fed", "fomc", "fed-rates"}
    ):
        return "fed_decision"
    if "recession" in lowered:
        return "recession"
    if any(token in lowered for token in ("cpi", "pce", "ppi", "inflation")) or tagset & {
        "cpi",
        "us-cpi",
        "pce",
        "core-pce",
        "ppi",
        "inflation",
    }:
        return "inflation"
    if "tariff" in lowered or tagset & {"tariffs"}:
        return "tariff"
    if any(token in lowered for token in ("trade deal", "trade deficit")):
        return "tariff"
    if tagset & {"fed", "fomc", "fed-rates"} or "fed " in lowered or lowered.startswith("fed"):
        return "fed"
    return "macro"


def is_us_focus(title: str, tags: list[str]) -> bool:
    lowered = f" {title.lower()} "
    tagset = set(tags)
    if any(token in lowered for token in (" us ", " u.s.", " united states ", " america ")):
        return True
    if title.lower().startswith(("us ", "u.s.", "united states")):
        return True
    if any(token in title.lower() for token in ("core cpi", "core pce")):
        return True
    if "ppi" in title.lower() and "china" not in title.lower():
        return True
    return bool(tagset & {"us-cpi"})


def liquidity_ok(
    *,
    volume: float | None,
    liquidity: float | None,
    volume_24h: float | None,
) -> bool:
    if volume is not None and volume >= MIN_VOLUME:
        return True
    if liquidity is not None and liquidity >= MIN_LIQUIDITY:
        return True
    if volume_24h is not None and volume_24h >= MIN_VOLUME_24H:
        return True
    return False


def event_is_open(event: dict[str, Any], *, now: datetime) -> bool:
    if is_truthy_flag(event.get("closed")) or is_truthy_flag(event.get("archived")):
        return False
    if "active" in event and not is_truthy_flag(event.get("active")):
        return False
    end_at = parse_datetime(event.get("endDate") or event.get("endDateIso"))
    if end_at is not None and end_at + EXPIRED_GRACE < now:
        return False
    return True


def market_is_open(market: dict[str, Any], *, now: datetime) -> bool:
    if is_truthy_flag(market.get("closed")) or is_truthy_flag(market.get("archived")):
        return False
    if "active" in market and not is_truthy_flag(market.get("active")):
        return False
    end_at = parse_datetime(market.get("endDate") or market.get("endDateIso"))
    if end_at is not None and end_at + EXPIRED_GRACE < now:
        return False
    return True


def _yes_index(outcomes: list[Any]) -> int | None:
    for index, label in enumerate(outcomes):
        if str(label).strip().lower() == "yes":
            return index
    return 0 if outcomes else None


def _probability_at(prices: list[Any], index: int | None) -> float | None:
    if index is None or index < 0 or index >= len(prices):
        return None
    value = as_float(prices[index])
    if value is None:
        return None
    if value > 1.0 and value <= 100.0:
        value = value / 100.0
    if value < 0.0 or value > 1.0:
        return None
    return value


def outcomes_from_event(event: dict[str, Any], *, now: datetime) -> list[PolymarketOutcome]:
    markets = [item for item in (event.get("markets") or []) if isinstance(item, dict)]
    open_markets = [item for item in markets if market_is_open(item, now=now)]
    if not open_markets:
        return []

    if len(open_markets) == 1:
        market = open_markets[0]
        labels = [str(item) for item in parse_json_list(market.get("outcomes"))]
        prices = parse_json_list(market.get("outcomePrices"))
        change = as_float(market.get("oneDayPriceChange"))
        rows: list[PolymarketOutcome] = []
        for index, label in enumerate(labels):
            probability = _probability_at(prices, index)
            outcome_change = None
            if change is not None:
                if label.strip().lower() == "yes" or index == 0:
                    outcome_change = change
                elif label.strip().lower() == "no":
                    outcome_change = -change
            rows.append(
                PolymarketOutcome(
                    label=label.strip() or f"Outcome {index + 1}",
                    probability=probability,
                    change_24h=outcome_change,
                )
            )
        return [row for row in rows if row.probability is not None]

    rows = []
    for market in open_markets:
        labels = [str(item) for item in parse_json_list(market.get("outcomes"))]
        prices = parse_json_list(market.get("outcomePrices"))
        yes_index = _yes_index(labels)
        probability = _probability_at(prices, yes_index)
        if probability is None:
            continue
        group = market.get("groupItemTitle")
        question = market.get("question")
        label = ""
        if isinstance(group, str) and group.strip():
            label = group.strip()
        elif isinstance(question, str) and question.strip():
            label = question.strip()
        else:
            label = str(market.get("slug") or "Outcome")
        rows.append(
            PolymarketOutcome(
                label=label,
                probability=probability,
                change_24h=as_float(market.get("oneDayPriceChange")),
            )
        )
    return rows


def trim_outcomes(outcomes: list[PolymarketOutcome], category: Category) -> list[PolymarketOutcome]:
    if category == "fed_decision" or len(outcomes) <= MAX_OUTCOMES:
        return outcomes
    ranked = sorted(
        outcomes,
        key=lambda item: item.probability if item.probability is not None else -1.0,
        reverse=True,
    )
    return ranked[:MAX_OUTCOMES]


def event_url(slug: str) -> str:
    return POLYMARKET_EVENT_PAGE.format(slug=slug)


def market_from_event(event: dict[str, Any], *, now: datetime) -> PolymarketMarket | None:
    title = str(event.get("title") or "").strip()
    slug = str(event.get("slug") or "").strip()
    event_id = str(event.get("id") or slug).strip()
    if not title or not slug or not event_id:
        return None
    if not event_is_open(event, now=now):
        return None
    if is_noise_title(title):
        return None
    tags = event_tags(event)
    if not looks_macro(title, tags):
        return None
    volume = as_float(event.get("volume") or event.get("volumeNum"))
    volume_24h = as_float(event.get("volume24hr"))
    liquidity = as_float(event.get("liquidity") or event.get("liquidityNum"))
    if not liquidity_ok(volume=volume, liquidity=liquidity, volume_24h=volume_24h):
        return None
    category = classify_event(title, tags)
    outcomes = trim_outcomes(outcomes_from_event(event, now=now), category)
    if not outcomes:
        return None
    return PolymarketMarket(
        event_id=event_id,
        slug=slug,
        title=title,
        url=event_url(slug),
        category=category,
        volume=volume,
        volume_24h=volume_24h,
        liquidity=liquidity,
        end_date=parse_datetime(event.get("endDate") or event.get("endDateIso")),
        updated_at=parse_datetime(event.get("updatedAt")),
        outcomes=outcomes,
        us_focus=is_us_focus(title, tags),
    )


def _dedupe_key(market: PolymarketMarket) -> str:
    return market.event_id or market.slug


def dedupe_markets(markets: list[PolymarketMarket]) -> list[PolymarketMarket]:
    seen: set[str] = set()
    unique: list[PolymarketMarket] = []
    for market in markets:
        key = _dedupe_key(market)
        slug_key = f"slug:{market.slug}"
        if key in seen or slug_key in seen:
            continue
        seen.add(key)
        seen.add(slug_key)
        unique.append(market)
    return unique


def _rank_tuple(market: PolymarketMarket) -> tuple:
    us_boost = 1 if market.us_focus else 0
    volume_24h = market.volume_24h or 0.0
    volume = market.volume or 0.0
    liquidity = market.liquidity or 0.0
    return (CATEGORY_PRIORITY.get(market.category, 0), us_boost, volume_24h, volume, liquidity)


def _pick_best(
    markets: list[PolymarketMarket],
    *,
    category: Category | None = None,
    prefer_us: bool = False,
    soonest: bool = False,
) -> PolymarketMarket | None:
    pool = [item for item in markets if category is None or item.category == category]
    if prefer_us:
        us_pool = [item for item in pool if item.us_focus]
        if us_pool:
            pool = us_pool
    if not pool:
        return None
    if soonest:
        dated = [item for item in pool if item.end_date is not None]
        if dated:
            dated.sort(
                key=lambda item: (
                    item.end_date,
                    -(_rank_tuple(item)[2]),
                    -_rank_tuple(item)[3],
                )
            )
            return dated[0]
    pool.sort(key=_rank_tuple, reverse=True)
    return pool[0]


def select_markets(
    markets: list[PolymarketMarket], *, limit: int = MAX_MARKETS
) -> list[PolymarketMarket]:
    remaining = dedupe_markets(markets)
    chosen: list[PolymarketMarket] = []
    chosen_ids: set[str] = set()

    def take(candidate: PolymarketMarket | None) -> None:
        if candidate is None:
            return
        key = _dedupe_key(candidate)
        if key in chosen_ids:
            return
        chosen.append(candidate)
        chosen_ids.add(key)

    take(_pick_best(remaining, category="fed_decision", soonest=True))
    take(_pick_best(remaining, category="recession", prefer_us=True))
    inflation = [item for item in remaining if item.category == "inflation"]
    inflation.sort(
        key=lambda item: (
            1 if item.us_focus else 0,
            2 if "cpi" in item.title.lower() else 1 if "pce" in item.title.lower() else 0,
            item.volume_24h or 0.0,
            item.volume or 0.0,
        ),
        reverse=True,
    )
    take(inflation[0] if inflation else None)
    tariffs = [item for item in remaining if item.category == "tariff"]
    tariffs.sort(
        key=lambda item: (
            1 if item.us_focus else 0,
            1 if "tariff" in item.title.lower() else 0,
            item.volume_24h or 0.0,
            item.volume or 0.0,
        ),
        reverse=True,
    )
    take(tariffs[0] if tariffs else None)

    leftovers = [item for item in remaining if _dedupe_key(item) not in chosen_ids]
    leftovers.sort(key=_rank_tuple, reverse=True)
    used_categories = {item.category for item in chosen}
    for item in leftovers:
        if len(chosen) >= limit:
            break
        if item.category in used_categories and len(chosen) >= 4:
            continue
        take(item)
        used_categories.add(item.category)
    if len(chosen) < min(4, limit):
        for item in leftovers:
            if len(chosen) >= limit:
                break
            take(item)
    return chosen[:limit]


def events_from_payload(payload: object) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for key in ("events", "data", "markets"):
            rows = payload.get(key)
            if isinstance(rows, list):
                return [item for item in rows if isinstance(item, dict)]
    return []


def snapshot_from_events(
    events: list[dict[str, Any]],
    *,
    fetched_at: datetime,
    now: datetime | None = None,
) -> PolymarketSnapshot:
    clock = now or fetched_at
    parsed: list[PolymarketMarket] = []
    for event in events:
        market = market_from_event(event, now=clock)
        if market is not None:
            parsed.append(market)
    selected = select_markets(parsed)
    if not selected:
        return unavailable_polymarket(failed=True)
    return PolymarketSnapshot(
        source="Polymarket",
        source_url=POLYMARKET_HOME,
        fetched_at=fetched_at,
        markets=selected,
    )


def format_probability(value: float | None) -> str:
    if value is None:
        return "N/A"
    return f"{value * 100:.1f}%"


def format_change_pp(value: float | None) -> str | None:
    if value is None:
        return None
    points = value * 100.0
    sign = "+" if points > 0 else ""
    return f"{sign}{points:.1f} pp"


def format_usd_volume(value: float | None) -> str:
    if value is None:
        return "N/A"
    magnitude = abs(value)
    if magnitude >= 1_000_000_000:
        return f"${value / 1_000_000_000:.1f}B"
    if magnitude >= 1_000_000:
        return f"${value / 1_000_000:.1f}M"
    if magnitude >= 1_000:
        return f"${value / 1_000:.1f}K"
    return f"${value:.0f}"


def outcome_i18n_key(label: str) -> str | None:
    return OUTCOME_I18N.get(label)


async def _fetch_tag_events(client: httpx.AsyncClient, tag_id: str) -> list[dict[str, Any]]:
    payload = await get_json(
        client,
        POLYMARKET_GAMMA_EVENTS_URL,
        params={
            "tag_id": tag_id,
            "closed": "false",
            "active": "true",
            "limit": EVENT_FETCH_LIMIT,
            "order": "volume24hr",
            "ascending": "false",
        },
    )
    return events_from_payload(payload)


async def _fetch_search_events(client: httpx.AsyncClient, query: str) -> list[dict[str, Any]]:
    payload = await get_json(
        client,
        POLYMARKET_GAMMA_SEARCH_URL,
        params={"q": query},
    )
    return events_from_payload(payload)


async def _hydrate_event(client: httpx.AsyncClient, event: dict[str, Any]) -> dict[str, Any]:
    markets = event.get("markets")
    if isinstance(markets, list) and markets:
        return event
    slug = event.get("slug")
    if not isinstance(slug, str) or not slug:
        return event
    try:
        payload = await get_json(
            client,
            POLYMARKET_GAMMA_EVENTS_URL,
            params={"slug": slug},
        )
    except FetchError:
        return event
    rows = events_from_payload(payload)
    return rows[0] if rows else event


async def load_polymarket(
    client: httpx.AsyncClient,
    *,
    fetched_at: datetime | None = None,
    now: datetime | None = None,
) -> PolymarketSnapshot:
    """Fetch curated macro odds. Network failures return an unavailable snapshot."""
    when = fetched_at or datetime.now(timezone.utc)
    clock = now or when
    tasks = [_fetch_tag_events(client, tag_id) for tag_id in POLYMARKET_MACRO_TAGS]
    tasks.extend(_fetch_search_events(client, query) for query in POLYMARKET_SEARCH_QUERIES)
    results = await asyncio.gather(*tasks, return_exceptions=True)

    collected: list[dict[str, Any]] = []
    successes = 0
    for result in results:
        if isinstance(result, Exception):
            continue
        successes += 1
        collected.extend(result)

    if successes == 0:
        return unavailable_polymarket(failed=True)

    hydrated: list[dict[str, Any]] = []
    seen: set[str] = set()
    pending: list[dict[str, Any]] = []
    for event in collected:
        key = str(event.get("id") or event.get("slug") or "")
        if not key or key in seen:
            continue
        seen.add(key)
        pending.append(event)

    hydrate_results = await asyncio.gather(
        *[_hydrate_event(client, event) for event in pending],
        return_exceptions=True,
    )
    for item in hydrate_results:
        if isinstance(item, dict):
            hydrated.append(item)

    snapshot = snapshot_from_events(hydrated, fetched_at=when, now=clock)
    if not snapshot.markets:
        return unavailable_polymarket(failed=True)
    return snapshot
