"""Daily top global-markets stories from public RSS feeds.

The Pages dashboard is static, so stories are fetched while the page is built.
No API key is required. A failed feed is skipped; the rest of the brief still
loads. Headlines and summaries stay in the source language because free
machine translation of market headlines is not reliable enough to publish.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse
from xml.etree import ElementTree
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

from macro_pulse.constants import DEFAULT_TZ
from macro_pulse.http import FetchError, get_text
from macro_pulse.models import NewsItem, NewsSnapshot, WarningItem

TOP_STORY_COUNT = 3
PRIMARY_WINDOW = timedelta(hours=36)
FALLBACK_WINDOW = timedelta(hours=48)
MIN_SCORE = 6.0

GOOGLE_NEWS_MARKETS_URL = (
    "https://news.google.com/rss/search?"
    "q=when:1d+(Federal+Reserve+OR+ECB+OR+PBOC+OR+inflation+OR+Treasury+"
    "OR+oil+OR+yuan+OR+tariff+OR+%22stock+market%22+OR+%22central+bank%22)"
    "&hl=en-US&gl=US&ceid=US:en"
)

# Public RSS only. Reuters and AP no longer publish stable public feeds, so
# Google News search is used to surface those outlets when they lead a story.
NEWS_FEEDS: tuple[tuple[str, str], ...] = (
    ("BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ("CNBC World", "https://www.cnbc.com/id/100727362/device/rss/rss.html"),
    (
        "CNBC Economy",
        "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=20910258",
    ),
    (
        "CNBC Top News",
        "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114",
    ),
    ("Google News", GOOGLE_NEWS_MARKETS_URL),
    ("Investing.com", "https://www.investing.com/rss/news.rss"),
    ("Federal Reserve", "https://www.federalreserve.gov/feeds/press_all.xml"),
    ("ECB", "https://www.ecb.europa.eu/rss/press.html"),
)

_TAG_RE = re.compile(r"<[^>]+>")
_SPACE_RE = re.compile(r"\s+")
_SOURCE_SUFFIX_RE = re.compile(r"\s+[-–|]\s+[^-–|]{2,40}$")
_ABBREV_RE = re.compile(
    r"(?:\b(?:U\.S|U\.K|U\.N|E\.U|Mr|Mrs|Ms|Dr|Inc|Ltd|Jr|St|vs|approx))$",
    re.IGNORECASE,
)
_NON_WORD_RE = re.compile(r"[^a-z0-9\u4e00-\u9fff]+")

_HIGH_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bfederal reserve\b",
        r"\bfomc\b",
        r"\becb\b",
        r"\bboj\b",
        r"\bpboc\b",
        r"\bbank of england\b",
        r"\bcentral banks?\b",
        r"\binterest rates?\b",
        r"\brate (hike|hikes|cut|cuts|hold|decision)s?\b",
        r"\binflation\b",
        r"\bcpi\b",
        r"\bpce\b",
        r"\bgdp\b",
        r"\bpayrolls?\b",
        r"\bjobs report\b",
        r"\bunemployment\b",
        r"\btreasury\b",
        r"\byields?\b",
        r"\bbonds?\b",
        r"\bdollar\b",
        r"\bdxy\b",
        r"\byuan\b",
        r"\byen\b",
        r"\beuro\b",
        r"\bcurrenc(?:y|ies)\b",
        r"\bforex\b",
        r"\boil\b",
        r"\bcrude\b",
        r"\bbrent\b",
        r"\bopec\b",
        r"\bgold\b",
        r"\bcopper\b",
        r"\bstock markets?\b",
        r"\bs&p\b",
        r"\bnasdaq\b",
        r"\bdow\b",
        r"\bhang seng\b",
        r"\bnikkei\b",
        r"\bshanghai\b",
        r"\bstoxx\b",
        r"\bequit(?:y|ies)\b",
        r"\bsell[- ]?off\b",
        r"\btariffs?\b",
        r"\bsanctions?\b",
        r"\bexport controls?\b",
        r"\bchip stocks?\b",
        r"\bwall street\b",
        r"\bmarkets?\b",
    )
)
_REGION_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bchina\b",
        r"\bbeijing\b",
        r"\beurope\b",
        r"\beurozone\b",
        r"\basia\b",
        r"\bjapan\b",
        r"\bgermany\b",
        r"\bunited states\b",
        r"\bu\.s\.\b",
        r"\buk\b",
        r"\bbritain\b",
    )
)
_GEO_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\btankers?\b",
        r"\bstrait\b",
        r"\bgulf\b",
        r"\bshipping\b",
        r"\bwar\b",
        r"\bmissile\b",
        r"\battack(?:s|ed)?\b",
        r"\bgeopolit",
    )
)
_MARKET_MOVE_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bstocks?\b",
        r"\bshares\b",
        r"\bmarkets?\b",
        r"\boil\b",
        r"\bcrude\b",
        r"\bgold\b",
        r"\byields?\b",
        r"\bdollar\b",
        r"\bfutures\b",
        r"\bindex\b",
        r"\bindices\b",
    )
)
_DOWNRANK_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bhow to\b",
        r"\bshould i\b",
        r"\bmy friend\b",
        r"\bpersonal finance\b",
        r"\bmortgage\b",
        r"\bchristmas\b",
        r"\brecipe\b",
        r"\bcelebrity\b",
        r"\bsports?\b",
        r"\banalyst (?:call|rating)s?\b",
        r"\breiterat",
        r"\bdowngrades?\b",
        r"\bupgrades? stock\b",
        r"\benforcement action\b",
        r"\binvites comment\b",
        r"\bchild safety\b",
        r"\bhack(?:ing|ed)?\b",
        r"\bopinion\b",
        r"\bpodcast\b",
        r"\bsupermarket\b",
        r"\bromance",
        r"\bscam\b",
        r"\bworkplace\b",
        r"\bfestive\b",
        r"\bstock market today\b",
        r"\bfutures dip\b",
        r"\blive updates\b",
    )
)
_FEED_SOURCE = {
    "BBC Business": "BBC",
    "CNBC World": "CNBC",
    "CNBC Economy": "CNBC",
    "CNBC Top News": "CNBC",
    "Google News": "Google News",
    "Investing.com": "Investing.com",
    "Federal Reserve": "Federal Reserve",
    "ECB": "ECB",
}
_TOPIC_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("trade", re.compile(r"export controls?|tariffs?|chip stocks?|semiconductor", re.I)),
    (
        "commodities",
        re.compile(r"\bgold\b|\bsilver\b|(?<!non-)\boil\b|\bcrude\b|\bbrent\b|\bcopper\b", re.I),
    ),
    ("geopolitics", re.compile(r"tankers?|strait|gulf|shipping|sanction", re.I)),
    ("rates", re.compile(r"yields?|treasury|inflation|\bcpi\b|\bfed\b|central bank|rates?", re.I)),
    ("fx", re.compile(r"\bdollar\b|\byuan\b|\byen\b|\beuro\b|currenc", re.I)),
    ("china", re.compile(r"\bchina\b|\bbeijing\b|\bpboc\b", re.I)),
    ("equities", re.compile(r"s&p|nasdaq|stock market|hang seng|nikkei|equit", re.I)),
)
_NARROW_COMPANY_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bearnings\b",
        r"\bpartnership\b",
        r"\bproduct launch\b",
        r"\bshares? (?:rise|rises|fall|falls|jump|jumps)\b",
        r"\bstock (?:rise|rises|fall|falls|jump|jumps)\b",
    )
)
_BROAD_MARKET_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bstock markets?\b",
        r"\bs&p\b",
        r"\bnasdaq\b",
        r"\bdow\b",
        r"\bchip stocks?\b",
        r"\bsector\b",
        r"\bwall street\b",
        r"\bglobal\b",
        r"\bexport controls?\b",
        r"\btariffs?\b",
        r"\bcentral banks?\b",
        r"\bfederal reserve\b",
        r"\binflation\b",
        r"\byields?\b",
    )
)
_OFFICIAL_KEEP_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bfomc\b",
        r"\bmonetary policy\b",
        r"\binterest rates?\b",
        r"\brate decision\b",
        r"\binflation\b",
        r"\bdiscount rate\b",
        r"\bquantitative\b",
        r"\bbalance sheet\b",
        r"\bfinancial stability\b",
    )
)
_SOURCE_WEIGHTS = {
    "reuters": 8.0,
    "ap": 7.0,
    "ap news": 7.0,
    "associated press": 7.0,
    "bbc": 6.0,
    "bbc business": 6.0,
    "bbc news": 6.0,
    "cnbc": 5.0,
    "cnbc world": 5.0,
    "cnbc economy": 5.5,
    "cnbc top news": 4.5,
    "wsj": 6.0,
    "wall street journal": 6.0,
    "financial times": 6.0,
    "ft": 6.0,
    "bloomberg": 6.0,
    "federal reserve": 7.0,
    "ecb": 7.0,
    "investing.com": 3.5,
    "google news": 3.0,
    "yahoo finance": 3.5,
    "marketwatch": 3.0,
}


@dataclass(frozen=True)
class RawStory:
    headline: str
    summary: str
    source: str
    url: str
    published_at: datetime | None
    feed_name: str


def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child_text(element: ElementTree.Element, name: str) -> str:
    for child in list(element):
        if _local_tag(child.tag) == name:
            text = "".join(child.itertext()).strip()
            if text:
                return text
            href = child.attrib.get("href", "").strip()
            if href:
                return href
    return ""


def strip_html(value: str) -> str:
    text = html.unescape(_TAG_RE.sub(" ", value or ""))
    return _SPACE_RE.sub(" ", text).strip()


def clean_headline(value: str, source: str = "") -> str:
    text = strip_html(value)
    if source:
        suffix = f" - {source}"
        if text.endswith(suffix):
            text = text[: -len(suffix)].strip()
    stripped = _SOURCE_SUFFIX_RE.sub("", text).strip()
    return stripped or text


def first_sentence(value: str, *, limit: int = 220) -> str:
    text = strip_html(value)
    if not text:
        return ""
    sentence = text
    for index, char in enumerate(text):
        if char not in ".!?。！？":
            continue
        nxt = text[index + 1] if index + 1 < len(text) else ""
        if nxt and not nxt.isspace():
            continue
        if char == "." and _ABBREV_RE.search(text[:index]):
            continue
        sentence = text[: index + 1].strip()
        break
    sentence = sentence.strip()
    if len(sentence) > limit:
        clipped = sentence[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:")
        sentence = f"{clipped}…" if clipped else sentence[:limit]
    if sentence and sentence[-1] not in ".!?。！？…":
        sentence += "."
    return sentence


def _headline_echo(summary: str, headline: str, source: str = "") -> bool:
    cleaned = strip_html(summary).rstrip(".!?").lower()
    head = strip_html(headline).rstrip(".!?").lower()
    if not cleaned or not head:
        return True
    if cleaned == head:
        return True
    if cleaned.startswith(head):
        rest = cleaned[len(head) :].strip(" -–|:;")
        source_key = source.strip().lower()
        if not rest or rest == source_key or len(rest) <= max(12, len(source_key) + 2):
            return True
        if source_key and source_key in rest and len(rest) < 48:
            return True
    return False


def happened_sentence(headline: str, description: str, source: str = "") -> str:
    """Return one short factual sentence from the feed, without extra reporting."""
    summary = first_sentence(description)
    if (
        summary
        and not _headline_echo(summary, headline, source)
        and "google news" not in summary.lower()
        and len(summary) >= 24
    ):
        return summary
    sentence = strip_html(headline).strip()
    if sentence and sentence[-1] not in ".!?。！？":
        sentence += "."
    return sentence


def parse_published(value: str) -> datetime | None:
    text = (value or "").strip()
    if not text:
        return None
    try:
        parsed = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        parsed = None
    if parsed is None:
        iso = text.replace("Z", "+00:00")
        try:
            parsed = datetime.fromisoformat(iso)
        except ValueError:
            try:
                parsed = datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _safe_url(value: str) -> str:
    text = (value or "").strip()
    parsed = urlparse(text)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return text
    return ""


def parse_rss(xml_text: str, feed_name: str) -> list[RawStory]:
    try:
        root = ElementTree.fromstring(xml_text)
    except ElementTree.ParseError:
        return []
    stories: list[RawStory] = []
    for item in root.iter():
        if _local_tag(item.tag) != "item":
            continue
        source_el = None
        for child in list(item):
            if _local_tag(child.tag) == "source":
                source_el = child
                break
        source = ""
        if source_el is not None:
            source = strip_html("".join(source_el.itertext()))
        source = source or _FEED_SOURCE.get(feed_name, feed_name)
        headline = clean_headline(_child_text(item, "title"), source)
        url = _safe_url(_child_text(item, "link") or _child_text(item, "guid"))
        if not headline or not url:
            continue
        description = _child_text(item, "description") or _child_text(item, "summary")
        published = parse_published(
            _child_text(item, "pubDate")
            or _child_text(item, "published")
            or _child_text(item, "updated")
            or _child_text(item, "date")
        )
        stories.append(
            RawStory(
                headline=headline,
                summary=happened_sentence(headline, description, source),
                source=source,
                url=url,
                published_at=published,
                feed_name=feed_name,
            )
        )
    return stories


def _blob(story: RawStory) -> str:
    return f"{story.headline} {story.summary}"


def _count_matches(text: str, patterns: tuple[re.Pattern[str], ...]) -> int:
    return sum(1 for pattern in patterns if pattern.search(text))


def story_score(story: RawStory, now: datetime) -> float:
    text = _blob(story)
    score = 0.0
    score += min(12.0, 3.0 * _count_matches(text, _HIGH_PATTERNS))
    score += 1.2 * _count_matches(text, _REGION_PATTERNS)
    geo_hits = _count_matches(text, _GEO_PATTERNS)
    if geo_hits and _count_matches(text, _MARKET_MOVE_PATTERNS):
        score += 3.5 * geo_hits
    elif geo_hits:
        score += 1.0 * geo_hits
    score -= 4.0 * _count_matches(text, _DOWNRANK_PATTERNS)
    if _count_matches(text, _NARROW_COMPANY_PATTERNS) and not _count_matches(
        text, _BROAD_MARKET_PATTERNS
    ):
        score -= 5.0
    if story.feed_name in {"Federal Reserve", "ECB"} and not _count_matches(
        text, _OFFICIAL_KEEP_PATTERNS
    ):
        score -= 8.0
    source_key = story.source.strip().lower()
    score += _SOURCE_WEIGHTS.get(source_key, _SOURCE_WEIGHTS.get(story.feed_name.lower(), 2.0))
    if story.published_at is not None:
        age_hours = max(0.0, (now - story.published_at).total_seconds() / 3600.0)
        score += max(0.0, 10.0 - age_hours / 3.0)
        if story.published_at.astimezone(now.tzinfo).date() == now.date():
            score += 2.0
    if story.summary and story.summary.rstrip(".") != story.headline.rstrip("."):
        score += 2.5
    if "news.google.com" in story.url:
        score -= 1.5
    return score


def story_topic(story: RawStory) -> str:
    text = _blob(story)
    for name, pattern in _TOPIC_PATTERNS:
        if pattern.search(text):
            return name
    return "other"


def _tokens(text: str) -> set[str]:
    return {token for token in _NON_WORD_RE.split(text.lower()) if len(token) > 2}


def _summary_is_echo(story: RawStory) -> bool:
    return _headline_echo(story.summary, story.headline, story.source)


def prefer_richer_story(
    chosen: RawStory,
    pool: list[RawStory],
    *,
    taken_urls: set[str] | None = None,
) -> RawStory:
    """Keep the same event, but use a report that actually says what happened."""
    if not _summary_is_echo(chosen):
        return chosen
    blocked = taken_urls or set()
    richer = [
        story
        for story in pool
        if story.url not in blocked
        and not _summary_is_echo(story)
        and similar_stories(chosen, story)
    ]
    if not richer:
        return chosen
    richer.sort(
        key=lambda story: (
            0 if "news.google.com" in story.url else 1,
            len(story.summary),
        ),
        reverse=True,
    )
    return richer[0]


def similar_stories(left: RawStory, right: RawStory) -> bool:
    if left.url.rstrip("/") == right.url.rstrip("/"):
        return True
    left_tokens = _tokens(left.headline)
    right_tokens = _tokens(right.headline)
    if not left_tokens or not right_tokens:
        return left.headline.lower() == right.headline.lower()
    overlap = len(left_tokens & right_tokens)
    union = len(left_tokens | right_tokens)
    return (overlap / union) >= 0.45 or overlap >= 4


def _in_window(story: RawStory, now: datetime, window: timedelta) -> bool:
    if story.published_at is None:
        return True
    age = now - story.published_at
    return timedelta(hours=-2) <= age <= window


def select_top_stories(
    stories: list[RawStory],
    now: datetime,
    *,
    limit: int = TOP_STORY_COUNT,
) -> list[RawStory]:
    ranked_pool = [story for story in stories if _in_window(story, now, PRIMARY_WINDOW)]
    if len(ranked_pool) < limit:
        ranked_pool = [story for story in stories if _in_window(story, now, FALLBACK_WINDOW)]
    scored = sorted(
        ranked_pool,
        key=lambda story: (
            story_score(story, now),
            story.published_at or datetime.min.replace(tzinfo=timezone.utc),
        ),
        reverse=True,
    )
    chosen: list[RawStory] = []

    def _consider(candidates: list[RawStory], *, require_min: bool) -> None:
        for story in candidates:
            if len(chosen) >= limit:
                return
            if require_min and story_score(story, now) < MIN_SCORE:
                continue
            if any(similar_stories(story, existing) for existing in chosen):
                continue
            topic = story_topic(story)
            if topic != "other" and any(story_topic(existing) == topic for existing in chosen):
                continue
            chosen.append(story)

    _consider(scored, require_min=True)
    if len(chosen) < limit:
        _consider(scored, require_min=False)
    if len(chosen) < limit:
        for story in scored:
            if len(chosen) >= limit:
                break
            if any(similar_stories(story, existing) for existing in chosen):
                continue
            if story in chosen:
                continue
            chosen.append(story)
    resolved: list[RawStory] = []
    taken: set[str] = set()
    for story in chosen[:limit]:
        picked = prefer_richer_story(story, ranked_pool, taken_urls=taken)
        resolved.append(picked)
        taken.add(picked.url)
        taken.add(story.url)
    return resolved


def format_published(when: datetime | None, tz_name: str = DEFAULT_TZ) -> str:
    if when is None:
        return ""
    try:
        tz = ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        tz = timezone.utc
        tz_name = "UTC"
    local = when.astimezone(tz)
    suffix = "ET" if tz_name == "America/New_York" else local.tzname() or tz_name
    return f"{local.strftime('%Y-%m-%d %H:%M')} {suffix}"


def snapshot_from_stories(
    stories: list[RawStory],
    *,
    now: datetime,
    tz_name: str,
    fetched_feeds: list[str],
    failed_feeds: list[str],
) -> NewsSnapshot:
    chosen = select_top_stories(stories, now)
    items = [
        NewsItem(
            headline=story.headline,
            summary=story.summary,
            source=story.source,
            url=story.url,
            published_at=story.published_at,
            published_display=format_published(story.published_at, tz_name),
        )
        for story in chosen
    ]
    warnings: list[WarningItem] = []
    incomplete = len(items) < TOP_STORY_COUNT
    if not items:
        warnings.append(
            WarningItem(
                source="news",
                message="Today's top stories could not be loaded.",
                i18n_key="news.unavailable",
            )
        )
    elif incomplete:
        warnings.append(
            WarningItem(
                source="news",
                message="Fewer than three market stories were available.",
                i18n_key="news.incomplete",
            )
        )
    return NewsSnapshot(
        items=items,
        fetched_feeds=fetched_feeds,
        failed_feeds=failed_feeds,
        incomplete=incomplete,
        warnings=warnings,
    )


async def load_news(
    client: httpx.AsyncClient,
    *,
    now: datetime | None = None,
    tz_name: str = DEFAULT_TZ,
) -> NewsSnapshot:
    generated = now or datetime.now(timezone.utc)
    if generated.tzinfo is None:
        generated = generated.replace(tzinfo=timezone.utc)
    stories: list[RawStory] = []
    fetched: list[str] = []
    failed: list[str] = []
    for feed_name, url in NEWS_FEEDS:
        try:
            xml_text = await get_text(
                client,
                url,
                headers={"Accept": "application/rss+xml,application/xml,text/xml,*/*"},
            )
        except FetchError:
            failed.append(feed_name)
            continue
        parsed = parse_rss(xml_text, feed_name)
        if not parsed:
            failed.append(feed_name)
            continue
        fetched.append(feed_name)
        stories.extend(parsed)
    return snapshot_from_stories(
        stories,
        now=generated,
        tz_name=tz_name,
        fetched_feeds=fetched,
        failed_feeds=failed,
    )
