"""Watchlist presets and custom ticker parsing."""

from __future__ import annotations

import re

from macro_pulse.constants import (
    CHINA_TECH_TICKER_LABELS,
    COUNTRY_ETF_TICKER_LABELS,
    CYBER_TICKER_LABELS,
    HEALTHCARE_TICKER_LABELS,
    MAX_CUSTOM_TICKERS,
    PRESET_ALL,
    PRESET_CHINA_TECH,
    PRESET_COUNTRY_ETFS,
    PRESET_CYBER,
    PRESET_HEALTHCARE,
    PRESET_TECH,
    SECTOR_CHINA_TECH,
    SECTOR_COUNTRY_ETFS,
    SECTOR_CYBER,
    SECTOR_HEALTHCARE,
    SECTOR_ORDER,
    SECTOR_TECH,
    TECH_TICKER_LABELS,
    WATCHLIST_PRESETS,
)

PRESET_ALIASES: dict[str, str] = {
    "all": PRESET_ALL,
    "tech": PRESET_TECH,
    "tech-ai": PRESET_TECH,
    "tech_ai": PRESET_TECH,
    "ai": PRESET_TECH,
    "healthcare": PRESET_HEALTHCARE,
    "health": PRESET_HEALTHCARE,
    "cyber": PRESET_CYBER,
    "cybersecurity": PRESET_CYBER,
    "china": PRESET_CHINA_TECH,
    "china-tech": PRESET_CHINA_TECH,
    "china_tech": PRESET_CHINA_TECH,
    "hk": PRESET_CHINA_TECH,
    "hk-tech": PRESET_CHINA_TECH,
    "hk_tech": PRESET_CHINA_TECH,
    "country-etfs": PRESET_COUNTRY_ETFS,
    "country_etfs": PRESET_COUNTRY_ETFS,
    "country-etf": PRESET_COUNTRY_ETFS,
    "country_etf": PRESET_COUNTRY_ETFS,
    "etf": PRESET_COUNTRY_ETFS,
    "etfs": PRESET_COUNTRY_ETFS,
    "countries": PRESET_COUNTRY_ETFS,
}

PRESET_SECTORS: dict[str, tuple[str, ...]] = {
    PRESET_ALL: SECTOR_ORDER,
    PRESET_TECH: (SECTOR_TECH,),
    PRESET_HEALTHCARE: (SECTOR_HEALTHCARE,),
    PRESET_CYBER: (SECTOR_CYBER,),
    PRESET_CHINA_TECH: (SECTOR_CHINA_TECH,),
    PRESET_COUNTRY_ETFS: (SECTOR_COUNTRY_ETFS,),
}

KNOWN_TICKER_LABELS: dict[str, str] = {
    **TECH_TICKER_LABELS,
    **HEALTHCARE_TICKER_LABELS,
    **CYBER_TICKER_LABELS,
    **CHINA_TECH_TICKER_LABELS,
    **COUNTRY_ETF_TICKER_LABELS,
}

TICKER_PATTERN = re.compile(r"^\^?[A-Za-z0-9][A-Za-z0-9.^=-]{0,19}$")
_TICKER_SPLIT = re.compile(r"[,，、;；\s]+")
# Yahoo uses a dash for US share classes (BRK-B) and a dot for exchange suffixes.
_YAHOO_EXCHANGE_SUFFIXES = frozenset(
    {
        "AX",
        "AS",
        "AT",
        "BA",
        "BD",
        "BE",
        "BK",
        "BO",
        "BR",
        "CN",
        "CO",
        "DE",
        "DU",
        "F",
        "HA",
        "HE",
        "HK",
        "HM",
        "IL",
        "IR",
        "IS",
        "JK",
        "JO",
        "KL",
        "KQ",
        "KS",
        "L",
        "LS",
        "MC",
        "ME",
        "MI",
        "MU",
        "MX",
        "NE",
        "NS",
        "NZ",
        "OL",
        "PA",
        "PR",
        "SA",
        "SG",
        "SI",
        "SN",
        "SR",
        "SS",
        "ST",
        "SW",
        "SZ",
        "T",
        "TA",
        "TO",
        "TW",
        "TWO",
        "V",
        "VI",
        "WA",
    }
)


def normalize_preset(value: str | None) -> str:
    """Return a canonical preset name. Omitted values default to all."""
    if value is None or not str(value).strip():
        return PRESET_ALL
    token = str(value).strip().lower().replace(" ", "-")
    resolved = PRESET_ALIASES.get(token)
    if resolved is None:
        allowed = ", ".join(WATCHLIST_PRESETS)
        raise ValueError(f"preset must be one of: {allowed}")
    return resolved


def sectors_for_preset(preset: str | None) -> tuple[str, ...]:
    return PRESET_SECTORS[normalize_preset(preset)]


def is_valid_ticker(symbol: str) -> bool:
    return bool(TICKER_PATTERN.fullmatch(symbol.strip()))


def normalize_yahoo_symbol(symbol: str) -> str:
    """Map a dotted US share class to Yahoo's dash form. Keep exchange suffixes."""
    text = symbol.strip().upper()
    if "." not in text:
        return text
    base, suffix = text.rsplit(".", 1)
    if (
        base
        and 1 <= len(suffix) <= 2
        and suffix.isalpha()
        and suffix not in _YAHOO_EXCHANGE_SUFFIXES
    ):
        return f"{base}-{suffix}"
    return text


def parse_custom_tickers(
    raw: str | None,
    *,
    limit: int = MAX_CUSTOM_TICKERS,
) -> tuple[list[str], list[str]]:
    """Split a comma-separated ticker string into valid symbols and rejected tokens."""
    if not raw or not raw.strip():
        return [], []

    valid: list[str] = []
    invalid: list[str] = []
    seen: set[str] = set()
    for part in _TICKER_SPLIT.split(raw):
        token = part.strip()
        if not token:
            continue
        if token.startswith("+"):
            token = token[1:].strip()
        if not token:
            continue
        symbol = normalize_yahoo_symbol(token)
        if not is_valid_ticker(symbol):
            invalid.append(part.strip())
            continue
        if symbol in seen:
            continue
        if len(valid) >= limit:
            invalid.append(symbol)
            continue
        valid.append(symbol)
        seen.add(symbol)
    return valid, invalid


def label_for_symbol(symbol: str) -> str:
    return KNOWN_TICKER_LABELS.get(symbol, symbol)
