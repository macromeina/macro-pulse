"""HTTP retry behavior for the shared text and JSON clients."""

from __future__ import annotations

import asyncio

import pytest
import respx
from httpx import Response

from macro_pulse.constants import HTTP_RETRIES
from macro_pulse.http import FetchError, build_async_client, get_json, get_text


async def _no_sleep(*_args: object, **_kwargs: object) -> None:
    return None


def test_get_text_retries_transient_status(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("macro_pulse.http.asyncio.sleep", _no_sleep)
    calls = {"n": 0}

    def side(_request: object) -> Response:
        calls["n"] += 1
        if calls["n"] < HTTP_RETRIES + 1:
            return Response(503, text="busy")
        return Response(200, text="ok")

    with respx.mock() as router:
        router.get("https://example.test/series").mock(side_effect=side)

        async def _run() -> str:
            async with build_async_client() as client:
                return await get_text(client, "https://example.test/series")

        assert asyncio.run(_run()) == "ok"
    assert calls["n"] == HTTP_RETRIES + 1


def test_get_json_raises_after_invalid_payloads(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("macro_pulse.http.asyncio.sleep", _no_sleep)
    calls = {"n": 0}

    def side(_request: object) -> Response:
        calls["n"] += 1
        return Response(200, text="not-json")

    with respx.mock() as router:
        router.get("https://example.test/chart").mock(side_effect=side)

        async def _run() -> object:
            async with build_async_client() as client:
                return await get_json(client, "https://example.test/chart")

        with pytest.raises(FetchError, match="example.test/chart"):
            asyncio.run(_run())
    assert calls["n"] == HTTP_RETRIES + 1
