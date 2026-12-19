"""Shared HTTP helpers with a browser-like User-Agent and light retries."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

from macro_pulse.constants import HTTP_RETRIES, HTTP_TIMEOUT_SECONDS, USER_AGENT


class FetchError(Exception):
    """Raised when an upstream request fails after retries."""


def _format_error(exc: Exception) -> str:
    detail = str(exc).strip()
    if detail:
        return f"{type(exc).__name__}: {detail}"
    return type(exc).__name__


def default_headers() -> dict[str, str]:
    return {
        "User-Agent": USER_AGENT,
        "Accept": "application/json,text/csv,text/plain,*/*",
    }


def build_async_client(**kwargs: Any) -> httpx.AsyncClient:
    timeout = kwargs.pop("timeout", HTTP_TIMEOUT_SECONDS)
    headers = {**default_headers(), **kwargs.pop("headers", {})}
    return httpx.AsyncClient(
        timeout=timeout,
        headers=headers,
        follow_redirects=True,
        **kwargs,
    )


async def get_text(
    client: httpx.AsyncClient,
    url: str,
    *,
    params: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
) -> str:
    last_error: Exception | None = None
    for attempt in range(HTTP_RETRIES + 1):
        try:
            response = await client.get(url, params=params, headers=headers)
            response.raise_for_status()
            return response.text
        except (httpx.HTTPError, httpx.TimeoutException) as exc:
            last_error = exc
            if attempt < HTTP_RETRIES:
                await asyncio.sleep(0.4 * (attempt + 1))
    message = _format_error(last_error) if last_error else "unknown error"
    raise FetchError(f"GET {url} failed: {message}") from last_error


async def get_json(
    client: httpx.AsyncClient,
    url: str,
    *,
    params: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
) -> Any:
    last_error: Exception | None = None
    for attempt in range(HTTP_RETRIES + 1):
        try:
            response = await client.get(url, params=params, headers=headers)
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, httpx.TimeoutException, ValueError) as exc:
            last_error = exc
            if attempt < HTTP_RETRIES:
                await asyncio.sleep(0.4 * (attempt + 1))
    message = _format_error(last_error) if last_error else "unknown error"
    raise FetchError(f"GET {url} failed: {message}") from last_error
